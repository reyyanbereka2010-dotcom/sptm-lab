# Copy-endpoint anchors reconciled — copyin/copyout/copyinstr hold; uiomove unnamed

<!--
[INPUT]: STATUS.md §349.1 (behaviour pins), lab/kc/va_disasm.py (re-verification),
         lab/kc/indirect_calls.py Image/segments/slots (kext import counts),
         lab/kc/uiomove_anchor.py (new), lab/tmp_work/kdk_* (on-disk KDK kits).
[OUTPUT]: this receipt; kern rw/krw_pin.json symbol_map.endpoint_anchor corrected;
          lab/kc/uiomove_anchor.py.
[POS]: corrects the round-5..8 claim that the copy endpoints are unanchored on
       24A446, and records why an on-disk KDK cannot be the iOS symbol source.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`. No device operation for this receipt.

## 1. The pin was stale, not the anchor [O]

Rounds 5–8 recorded `copyout: UNMATCHED (shape 0.054)` and treated `copyin`/`uiomove`
as unanchored. STATUS.md §349.1 had already pinned the wrappers by behaviour:
`copyin 0xfffffff00a3acec0`, `copyout 0xfffffff00a3ada3c`, `copyinstr 0xfffffff00a3ad8b0`.
Re-verified today on three independent properties:

| property | copyin | copyout | copyinstr |
|---|---|---|---|
| wrapper prologue (disassembly): `x19/x21/x20` = user/kernel/len, thread map at `[tpidr_el1+0x418]` loaded with `autda`, length rejected above `0x4000000` | `0xa3acec0` ✓ | `0xa3ada3c` ✓ | not re-read |
| direct `bl` callers in kernel `__TEXT_EXEC` | 256 functions | 313 functions | — |
| kexts importing the address through a GOT slot (all 256 filesets decoded) | 12 | 14 | 3 |
| importing kexts (sample) | AppleMobileFileIntegrity, apfs, lifs | AGXG14P, AppleMobileFileIntegrity, RTBuddy | apfs, AppleImage4, sandbox |

Export plus import is the property the shape-based rounds could not supply: a kext
binds `copyout` because the kernel exports it, and the GOT slot holds exactly this
address. The `lab/kc/copy_anchor.py` candidate list (`0xa73866c`, `0xa34120c`,
`0xa4ee148`, …) was wrong; those functions are not imported by any kext.

Engines (`copyin 0xa1f49e0`, `copyout 0xa1f4bb4`, `copyinstr 0xa1f4ca8`) are quoted
from STATUS.md §349.1 and were **not** re-run today.

## 2. uiomove — measured negative [O]

macOS `_uiomove` is a one-instruction `b` into `_uiomove64`, which itself tail-calls
an unnamed internal body. On iOS:

- **99** kernel functions `bl` both `copyin` and `copyout` — "calls both" is not a
  discriminator.
- The pair with the most internal callers, `0xfffffff00a3b0f90` (`b`) → `0xfffffff00a3b0f94`
  (18 `bl` callers, 0x3e8 bytes), is imported by **0** kexts, so it is not an exported
  entry and not `uiomove`.
- `lab/kc/uiomove_anchor.py`: among **2,142** kext-imported targets, **no** one-instruction
  `b` thunk enters any of the 99 → `uiomove: NO CANDIDATE` (exit 2).

Either the iOS `uiomove` body reaches the copy wrappers through internal helpers, or its
thunk is not a single `b`. The name stays unassigned; nothing is registered on a guess.

## 3. What the anchors do and do not give

- They name kernel copy helpers. They do **not** select a kernel address for a caller.
- Write-side use of `copyin`: the destination census already exists and is clean —
  420 call sites (STATUS.md §139, §231: 290 stack, 83 register, 34 register-defined,
  7 unknown). Not repeated.
- `address_select_implemented` stays `[]`.

## 4. On-disk KDKs are not an iOS symbol source [O]

`lab/tmp_work/kdk_2672`, `kdk_270`, `kdk_272` are macOS Kernel Debug Kits mirrored
from `dortania/KdkSupportPkg` (GitHub releases). They contain dSYM directories for
`t8103…t8152` only; **no `t8110` kernel exists in any of them**; and in `kdk_270` the
`kernel.release.t8112.dSYM` directory holds 0 bytes and the `kernel.release.t8112`
binary is absent, so the kit is not even a usable macOS donor in its current state.
A macOS kit could never name an iOS-only kext function such as
`0xfffffff0082f2548` (AppleARMPMU) in any case. The ARMPMU lead therefore still needs
an iOS-side symbol source or a runtime observation; neither is on this machine.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a3ada3c 34
~/pwnenv/bin/python lab/kc/uiomove_anchor.py
```
