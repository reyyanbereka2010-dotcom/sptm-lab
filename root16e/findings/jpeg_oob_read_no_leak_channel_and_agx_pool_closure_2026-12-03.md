<!--
[INPUT]: depends on the flat 23E254 iPhone17,5 kernelcache, the
         lab/kext_callers.py section mapper, and capstone (skipdata linear
         disassembly of the full com.apple.driver.AppleJPEGDriver __text and
         com.apple.AGXG17P __text).
[OUTPUT]: two closure refinements for existing leads: (1) AppleJPEGDriver
          selector-5/7 OOB-read vector reaches NO caller output on either the
          sync or async handler (it is a panic/OOB-read oracle, not a
          disclosure); (2) the AGXG17P kick-buffer pool slot's +0xb0
          (priority_type) has no writer in the kext, so the slot-17 index
          guard stays deprioritized.
[POS]: detail page for leads.md rows 2 (AGX) and 9 (app-openable sweep,
       AppleJPEGDriver). It claims no primitive and supersedes the "possible
       leak" wording in applejpegdriver_selector_audit_2026-12-03.md §Unresolved.
-->

# AppleJPEGDriver OOB read has no leak channel; AGX pool slot +0xb0 has no writer

Date: 2026-12-03
Target: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1`, build `23E254`.
Method: host-only static. Full `__text` linear disassembly with
`capstone` `skipdata=True` (a plain `disasm` stops at the first undecodable
byte after ~7 KB, which is why earlier scans saw only part of a section).


## 1. AppleJPEGDriver selector 5 / 7 — the OOB vector never reaches the caller

`applejpegdriver_selector_audit_2026-12-03.md` established a length-controlled
OOB read: `memmove(structInput + 0x84, vector, LEN & ~3)` with `LEN = in[0x7c]`
unbounded. Its §Unresolved left open whether the copied bytes can be driven back
to the app. The full handler bodies answer it: **no.**

### Selector 5 (`startDecoderExt`, `0xfffffff008d3671c`, sync)

The work object `x21` is built, the vector at `x21+0x3d8` is filled by the OOB
`memmove` at `0x8d368bc`, and then the delegate virtual method is invoked:

```text
0x8d36a44  ldr  x0, [x22, #0xb8]      ; delegate vtable
0x8d36a8c  blraa x9, x17              ; delegate(work = x21)
0x8d36a90  mov  x23, x0               ; return code
0x8d36a94  ldr  x8, [x19, #0x30]      ; reload in[0x30]
0x8d36a98  cbz  x8, 0x8d36ad8         ; in[0x30]==0 -> only branch that stores out
```

The **only** stores to `structureOutput` (`x20`) are the 8 bytes in the
`in[0x30]==0` branch (the *non*-copy / raw-pointer branch):

```text
0x8d36ad8  cbz  x20, 0x8d36ae4
0x8d36adc  ldr  d0, [x21, #0x330]     ; work[0x330] (delegate-filled result)
0x8d36ae0  stur d0, [x20, #0x4c]      ; structureOutput + 0x4c  (8 bytes)
```

When `in[0x30] != 0` — the branch that runs the OOB `memmove` — the code falls to
`0x8d36aa0` (a kdebug trace of the return code) and `0x8d36b1c` (an assert path);
structureOutput is not written. The `LEN`-sized vector `x21+0x3d8` is passed to
the delegate and never read back by the handler.

`[x21+0x330]` is written by the delegate, not by an uninitialized read: a
kext-wide scan reports exactly one store to any `+0x330` (a `w`-store to a
different object at `0x8d55560`), so the 8-byte copyout is a legitimate decoder
result field, not a stale-heap disclosure.

### Selector 7 (`startDecoder2024`, `0xfffffff008d37670`, async)

Byte-for-byte the same shape: `LEN = in[0x7c]` at `0x8d377b4`, `memmove` at
`0x8d37810`, delegate call after `0x8d37868`. The async completion writes the
same `work+0x330` field to `structureOutput+0x4c`, not the vector.

### Verdict

Selector 5/7 is a **fixed-source, length-controlled kernel OOB read with no
disclosure channel**. It can read adjacent kernel heap into the work vector and
crash (panic) for large `LEN`, but the bytes are not returned to the app.
**Not a `kread` primitive**, and there is no write. Lead stays a panic/OOB-read
oracle only. (Consistent with the campaign verdict that no app-reachable
candidate in the sweep is a kernel R/W.)

## 2. AGXG17P kick-buffer pool slot +0xb0 — no writer in the kext

The slot-17 guard (`0x82aa038`, fixed 26.5) indexes with
`idx = priority_type * R + context_id`, where `priority_type = descriptor[0x10]`
and `descriptor = [channel + i*0x720 + 0x7a0] = [accelerator+0x440] + i*0x720 + 0xa0`
(a kernel pool slot). `descriptor+0x10` is therefore pool slot `+0xb0`. The lead
was deprioritized because no writer of that field was found. Three checks this
pass keep it deprioritized:

- **The pool allocator does not seed slot contents.** `0xfffffff0082db8c0` is a
  free-list pop — it reads a busy byte map at `+0x17e8`, pops `+0x17fc`, and
  returns `[+0x17e0] + index*[+0x17f0]`. It writes no slot field.
- **No pool-slot `+0xb0` store exists in `com.apple.AGXG17P`.** A full
  `__text` scan for any mnemonic touching `#0xb0` lists many site, but every
  store is to a stack slot, a distinct object (`x19`/`x20`/`x8` other than the
  pool slot), or a global (`0xfffffff00b36a*`). The channel's `+0x7a0` fields
  are explicitly **zeroed** at `0x82ac658` (`str q0,[x0,#0x7a0]`, then
  `str wzr,[x0,#0x7b0]`), i.e. the descriptor pointers start zero and are set
  only to the pool address by the binder `0x8530658`.
- **The only `+0x7a0` slot-pointer writers** are the binder (`0x8530658`) and two
  global-table writers (`0x8285504`, `0x82fafc4`, both storing an `OSSymbol`
  into a `0xfffffff00b36a*` global). None writes pool-slot `+0xb0`.

With `priority_type` neither app-supplied nor written by the kext, the slot-17
guard is integer-overflow hardening of the index arithmetic, not a bound on an
unbounded input. **Lead row 2 stays deprioritized.**

## Evidence and reproduction

```text
tool   python3 + capstone (CS_ARCH_ARM64, skipdata=True)
image  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
sel5   handler 0xfffffff008d3671c   OOB memmove 0xfffffff008d368bc
sel7   handler 0xfffffff008d37670   OOB memmove 0xfffffff008d37810
AGX    pool allocator 0xfffffff0082db8c0   binder 0xfffffff008305570
       channel-zero 0xfffffff0082ac658
```

Host-only; no device operation, no trigger sent.

