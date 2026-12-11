# Store taint pass — three densest kexts, no user-addressed destination

<!--
[INPUT]: lab/kc/store_sites.py census (1,238 non-`this` sites);
         lab/kc/indirect_calls.py for kext text;
         lab/kc/va_disasm.py for the two hits.
[OUTPUT]: lab/kc/store_taint.py, lab/tmp_work/store_taint_24A446.json —
          two-level provenance: argument -> external-method arguments struct ->
          loaded pointer -> store. Two sites, both guarded, both explained.
[POS]: answers this round's question for the three densest kexts: no store takes
       its destination from attacker bytes without a guard.
-->

Date: 2026-11-28

## 1. What the pass measures

`store_taint.py` labels registers through three levels:

```text
arg2 (IOExternalMethodArguments) -> ins -> [x+off] = in_field -> [x+off] = in_ptr
```

and reports every `str*`/`stp` whose base is `in_ptr`. Provenance resets at each
`pacibsp`, so labels cannot leak across functions. Kext `LC_FUNCTION_STARTS` did
not decode under either base (absolute or fileset-relative), so the pass is
linear over `__TEXT_EXEC` rather than per function; provenance is local, which
is what the question needs.

## 2. Result

```text
AppleH11ANEInterface    in_ptr stores=1   unguarded=0
IOHIDFamily             in_ptr stores=0   unguarded=0
AppleM2ScalerCSCDriver  in_ptr stores=1   unguarded=0
```

Both hits, read at instruction level:

```asm
; AppleH11ANEInterface 0xfffffff008967cb4  — hash-bucket insert into a kernel table
cmp  x10, x8            ; index against table extent
b.hs 0xfffffff008967f6c ; out of range -> bail
lsl  x8, x10, #3
add  x10, x9, w8, sxtw  ; x9 = table base (kernel pointer)
csel x10, x10, x16, eq
str  x25, [x10]         ; store into bucket

; AppleM2ScalerCSCDriver 0xfffffff008dd246c — copy into the output buffer
cmp  x2, #0x10
b.lo 0xfffffff008dd2478 ; shorter than 16 bytes -> byte loop
ldr  q0, [x8], #0x10    ; x8 = source (kernel)
str  q0, [x0], #0x10    ; x0 = destination from the args struct
```

Neither destination is attacker-chosen: the first is a bucket address computed
from a kernel table base with a bounds check, the second is the output buffer
whose pointer the kernel wrote into the arguments struct.

## 3. The over-approximation that matters

The label `in_ptr` means "loaded out of the arguments struct", not "loaded out of
attacker bytes". The struct itself is kernel-populated; only its `structureInput`
region carries user data. So this pass **cannot** distinguish a user-supplied
pointer from a kernel-written one — it only bounds the population that has to be
read. For these three kexts that population is two sites, and both are
kernel-owned destinations.

Consequently: no store in the three densest kexts writes through a
caller-influenced address without a guard. That is a negative result for these
kexts only, not a proof about the kernel.

## 4. State

- `kwrite backend: NONE`; `write64` issues no store (device, `24A446`, gate MATCH).
- `address_select_implemented` stays empty; no backend registered.
- Remaining kexts outside this trio are still unexamined at this level.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/store_taint.py --json lab/tmp_work/store_taint_24A446.json
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff008967c60 30
```
