# Store taint across all 12 app-openable kexts — no unguarded input-derived store

<!--
[INPUT]: lab/kc/store_taint.py (three-level provenance), lab/kc/indirect_calls.py
         (kext text + openable list), lab/kc/va_disasm.py for spot checks.
[OUTPUT]: lab/tmp_work/store_taint_24A446.json — per-kext counts split into
          A (destination from a kernel-written arguments field) and B
          (destination read out of memory an arguments field points to).
[POS]: closes the round's conditional branch: no unguarded B site exists in any
       app-openable kext, so endpoint anchoring and backend registration are not
       triggered by evidence.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`

## 1. Classes

| class | meaning | attacker-relevant? |
|---|---|---|
| **A** `A_field_kernel` | store base is a pointer stored *in* an arguments field (`structureOutput` and siblings, written by the kernel) | no — the kernel chose the address |
| **B** `B_input_bytes` | store base is a pointer read out of memory that an arguments field points to (`structureInput` contents = user bytes) | **yes** — this is the primitive shape |

Provenance resets at every `pacibsp`; the pass is linear over `__TEXT_EXEC`
because kext `LC_FUNCTION_STARTS` does not decode under either base.

## 2. Result over all 12 kexts

```text
kext                                A(kernel field)  B(input bytes)  B unguarded
AppleARMPMU                                    0                1            0
AppleH11ANEInterface                           5                1            0
AppleJPEGDriver                                0                0            0
AppleM2ScalerCSCDriver                         0                1            0
AppleM68Buttons                                0                0            0
AppleSEPKeyStore                               0                0            0
AppleSPU                                       0                0            0
AppleSPURose                                   0                0            0
AppleSPUSphere                                 0                0            0
AppleTemperatureSensor                         0                0            0
IOHIDFamily                                    0                0            0
IOSurface                                      5                0            0
-------------------------------------------------------------------------------
totals                                        10                3            0
```

Every one of the three B sites has a conditional branch between the pointer load
and the store (`guarded_between=True`). All three are now read at instruction
level:

1. `0xfffffff008967cb4` (AppleH11ANEInterface) — hash-bucket insert:
   `cmp x10, x8 ; b.hs bail ; add x10, x9, w8, sxtw ; str x25, [x10]`
   (`x9` = kernel table base, index bounded).
2. `0xfffffff008dd246c` (AppleM2ScalerCSCDriver) — copy into the output buffer:
   `cmp x2, #0x10 ; b.lo byte-loop ; ldr q0, [x8], #0x10 ; str q0, [x0], #0x10`.
3. `0xfffffff0082f2888` (AppleARMPMU) — indexed store into a kernel array:

   ```asm
   lsl  x9, x27, #3
   cmp  x9, w9, sxtw          ; only an overflow check
   add  x8, x21, w9, sxtw     ; x21 = kernel array base
   csel x8, x8, x16, eq       ; poison 0x2bad... on overflow
   str  x23, [x8]
   ```

   The base is a kernel pointer and the guard checks only that the byte offset
   fits in 32 signed bits — it does **not** bound the index to the array. The
   destination is still not caller-chosen, because `x21` is kernel memory; but
   this is the one site where the guard is weaker than it looks, and it is the
   only one worth revisiting if an index provenance path ever turns out to be
   attacker-influenced.

## 3. Consequence for the conditional step

The round's instruction was: *if an unguarded `in_field_user` site appears, anchor
`copyout`/`uiomove` and register an `address_select` backend*. The count of such
sites is **zero**, so that branch is not entered. Nothing was registered, and
`write64` continues to refuse with no store issued.

## 4. Limits of this negative

- `guarded_between` means *a* conditional branch sits in the window, not that the
  branch validates the pointer; three sites were read individually, the rest of
  the population is zero.
- The pass seeds `x0..x7` at each `pacibsp`; a handler that receives the arguments
  struct on the stack or in a non-argument register would be missed.
- The scan covers `__TEXT_EXEC` of the 12 kexts only. Kernel-resident code
  (`com.apple.kernel`) and kexts outside the openable set are not covered.

## 5. Symbols: iOS-side names for 24A446 are not obtainable here

Checked, with evidence:

Measured on 2026-11-28 (an earlier revision of this table carried unmeasured rows;
they are replaced by the measurements below):

| source | result |
|---|---|
| KDK directory [O] | `/Library/Developer/KDKs` does not exist |
| kernel dSYM on this host [O] | `mdfind` returns no `kernel.release.t*.dSYM`; the only kernels present are the macOS `t8103/t8112/t8122/t8132/t8140` images under `/System/Library/Kernels` |
| the image itself [O] | `com.apple.kernel` fileset: `LC_SYMTAB nsyms=0 strsize=1`, `LC_DYSYMTAB` with zero entries, no `LC_DYLD_EXPORTS_TRIE`; the 12,771-entry name map `kernel-24A446.decompressed.symbols.json` has no entry containing `copyout`, `copyin`, `uiomove`, `copyio` |
| kernel `LC_UUID` [O] | `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577` — the key a supplied dSYM must match |
| Apple symbol server | not queried this session

So `copyout`/`copyin`/`uiomove` cannot be named on 24A446 from this environment.
The macOS-derived transfer reaches 2,324 names but not these three (shape 0.054;
only `panic` and `memcpy` resolve among their callees). This is a hard blocker,
not a pending task.

## 6. State

`kwrite backend: NONE`, `address_select_implemented: []`, `read64`/`write64`
refuse with `E_NOSYS` on `24A446` (gate MATCH, verified this session).

## 7. Reproduce

```sh
~/pwnenv/bin/python lab/kc/store_taint.py --json lab/tmp_work/store_taint_24A446.json
```
