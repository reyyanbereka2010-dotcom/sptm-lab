# The missing KDK was on disk — 27.0.1 kit recovered, and it names functions

<!--
[INPUT]: /path/to/sptm-resources/lab/tmp_work/kdk_270/Kernel_Debug_Kit_27.0.1_build_26A434.dmg
         (mounted, expanded with `pkgutil --expand-full`), lab/kc/name_from_kdk.py (new).
[OUTPUT]: this receipt; a correct earlier claim; the KDK is now a usable name source.
[POS]: answers kindmops' "find the missing kdk" — it existed but had only ever been
       half-expanded, which is why every earlier check saw 0-byte dSYMs.
-->

Date: 2026-11-28
No device operation.

## 1. Correction of an earlier verdict [O]

Earlier rounds concluded "the on-disk KDKs are macOS-only and their dSYMs are 0 bytes".
The first half is right, the second was an artifact: the kits had been expanded with
`pkgutil --expand`, which writes only the package *skeleton*; the payload was never
extracted. A full expansion produces real files:

```text
/tmp/kdk270full/KDK.pkg/Payload/System/Library/Kernels/kernel.release.t8142.dSYM/…/DWARF/kernel.release.t8142
    81,027,792 B   UUID 8E93DE39-E3F1-35B4-BF19-CD45DDB63361 (arm64e)
kernel.release.t8142  (plain)   strings → root:xnu-13432.1.9~1
```

Symbols: **44,243 code symbols** in the dSYM (29,250 inside `__TEXT_EXEC`), versus 6,947
exports in the plain kernel.

Kits available on disk: `Kernel_Debug_Kit_27.0.1_build_26A434.dmg` (xnu-13432.1.9~1),
`…27.2_build_26B123.dmg`, `…26.7.2_build_25G332.dmg`. **None contains a `t8110` kernel** —
they are macOS kits — so the device's own kernel still has no dSYM. What they do contain is
the *same XNU train* as the device: device `xnu-13432.2.10~2` vs kit `xnu-13432.1.9~1`,
one minor revision apart.

## 2. Naming instrument [O]

`lab/kc/name_from_kdk.py`: names from the dSYM (**symbol-only** Mach-O — `__TEXT_EXEC` has
file size 0), instructions from the plain kernel (same UUID), ranked by mnemonic-histogram
cosine with an instruction-count prefilter. Exact histogram equality is reported separately.

Results on the three ipc functions of this session:

| iOS VA | insns | best macOS name | score | verdict |
|---|---|---|---|---|
| `0xa21d968` | 612 | `_ipc_right_copyin` (604 insns) | **1.000 exact** | strong — same instruction multiset |
| `0xa214eac` | 156 | `_ipc_entry_alloc` / `_ipc_right_lookup_read` | 0.899 / 0.891 | ambiguous — not claimed |
| `0xa20b788` | 1044 | `_uipc_send` (844) / `_kevent_register` (977) | 0.967 / 0.966 | ambiguous — not claimed |

The `1.000` transfer proves the method works at this train distance; the other two scores are
not decisive and are recorded as unnamed. Callee-structure check for the big one: in macOS
the only out-of-line caller of `_ipc_right_copyin` is `_ipc_object_copyin`, so the iOS
1044-insn caller is not resolved by that route either — it needs the gated callee-graph
comparison, which is now possible because full macOS names exist.

## 3. What this changes

- The session's "no symbols available" blocker is **narrowed, not removed**: the device kernel
  itself is still stripped, but a same-train KDK now provides ~29k named code functions to
  transfer from, including the ipc cluster.
- The two unnamed functions (`0xa214eac` free path, `0xa20b788` caller) can now be attacked
  with the project's gated callee-graph (score ≥ 0.80, margin ≥ 0.10) instead of body shape.
- Nothing about the device state changed: `address_select_implemented` stays `[]`, no store.

## 4. Reproduce

```sh
hdiutil attach -noverify -readonly -mountpoint /tmp/kdk270mnt \
  /path/to/sptm-resources/lab/tmp_work/kdk_270/Kernel_Debug_Kit_27.0.1_build_26A434.dmg
pkgutil --expand-full /tmp/kdk270mnt/KernelDebugKit.pkg /tmp/kdk270full
~/pwnenv/bin/python lab/kc/name_from_kdk.py --dsym /tmp/kdk270full/…/DWARF/kernel.release.t8142 0xfffffff00a21d968
```
