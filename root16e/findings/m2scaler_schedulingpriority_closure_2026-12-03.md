<!--
[INPUT]: the two iPhone17,5 kernelcaches under lab/kc/ (23E254 target,
         26.5/23F77); lab/kext_callers.py:kext_regions/is_executable_section;
         the new-string set from the whole-kernelcache byte diff.
[OUTPUT]: the resolution of the newly-added AppleM2ScalerCSCDriver
          `schedulingPriority` validation: what changed, where it lives, and
          why it is a trace-argument clamp and not a kernel OOB write.
[POS]: closes a candidate that the 23E254->23F77 new-string sweep surfaced in
       the same kext as the selector-11 bounded read. It claims no primitive.
-->

# M2Scaler `schedulingPriority` new validation - closure

Date: 2026-12-03
Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1`, build `23E254`.
Reference build: 26.5 `23F77`.

## What the sweep found

A whole-kernelcache string diff (`23E254` set minus `23F77` set) reports a
string that does **not** exist on the target:

```
schedulingPriority (%u) out of range [0, %u)
```

`kext_regions` attributes it to `com.apple.driver.AppleM2ScalerCSCDriver`
[`__cstring`] at VA `0xfffffff00754055e` (file `0x53c55e`). The owning assert
thunk is in M2Scaler `__text` at `0xfffffff008e5309c`; its only caller is
`0xfffffff008db486c`.

## The delta (selector-10 property setter)

The handler at `0xfffffff008db0500` (23E254) / `0xfffffff008db489c` (23F77)
takes an `0x18`-byte input (`cmp x2, #0x18`) and stores:

```text
23E254  0xfffffff008db0508  cmp  x2, #0x18
        0xfffffff008db050c  b.ne <bad-size>
        0xfffffff008db0510  mov  w19, #0
        0xfffffff008db0514  ldr  w8, [x1]        ; schedulingPriority, UNBOUNDED
        0xfffffff008db0518  str  w8, [x0, #0x158]
        0xfffffff008db051c  ldur q0, [x1, #8]
        0xfffffff008db0520  str  q0, [x0, #0x160] ; 16-byte blob

23F77   0xfffffff008db489c  ldr  w8, [x1]
        0xfffffff008db48a0  cmp  w8, #4          ; <-- NEW validation
        0xfffffff008db48a4  b.lo <store>
        (else) assert "schedulingPriority (%u) out of range [0, %u)"
        0xfffffff008db48a0  str  w8, [x0, #0x158]
        0xfffffff008db48a4  ldur q0, [x20, #8]
        0xfffffff008db48a8  str  q0, [x0, #0x160]
```

So 26.5 clamps `schedulingPriority` into `[0, 4)`. On `23E254` the setter
stores the raw `u32` with no bound. This is a genuine, app-reachable
input-validation addition in the kext we already probe.

## Why it is not an OOB write (the consumer)

`client_obj+0x158` is read in exactly one meaningful place - the selector-1
submit entry `0xfffffff008dafaac` (23E254):

```text
0xfffffff008dafad8  ldr  w1, [x0, #0x158]      ; w1 = schedulingPriority
0xfffffff008dafadc  mov  w0, #0xd0
0xfffffff008dafae0  movk w0, #0x31b0, lsl #16  ; w0 = 0x31b000d0 (trace code)
0xfffffff008dafaf4  bl   #0xfffffff00ab689c0
```

`0xfffffff00ab689c0` is a kdebug/kperf trace wrapper: it reads the current
tracing context via `tpidr_el1`, checks the enable mask for the given code,
takes a lock (`0xa6e3280`/`0xa6e32f4`), and tail-forwards to the trace sink
`0xa83b984` with the code in `w0` and the value (`schedulingPriority`) in
`w1`. The value is a **trace argument**, not an index or a length.

The real submit body `0xfffffff008daf570` (reached by tail-call from the
entry) never reads `+0x158` or `+0x160`. This matches the earlier device
observation (leads row 9) that the field lands as a packed trace argument.

## Verdict

**Closed - no kernel read/write.** The 23F77 clamp bounds a tracing argument.
An out-of-range `schedulingPriority` cannot index or size a kernel access
here; it can at most emit an out-of-range trace code argument. The clamp is
defensive hardening of the trace path, not a memory-safety fix. There is no
target action to take on this field.

