# iOS-side symbols for 24A446 and the reachability walk — what is measurable

<!--
[INPUT]: host arm64e kernel.release.t8142 nlist; the pinned 24A446 image;
         lab/kc/sym_transfer_macos.py (exact transfer), sym_fuzzy_names.py
         (fuzzy transfer), endpoint_anchor_probe.py, copy_sink_scan.py,
         cross_branch_patch_match.ios_align (A->B pairing).
[OUTPUT]: name coverage of the 426 changed core-kernel functions (75 addresses,
         48 distinct names), an endpoint anchoring probe (1 of 5 usable), and a
         measured reason the openable-dispatch reachability walk cannot be
         anchored by a branch scan.
[POS]: round-4 answer to "get iOS-side symbols, name the 426 changed functions,
       walk to copyout/uiomove". Names: partial. Walk: blocked twice, measured.
-->

Date: 2026-11-27
Target: `iPhone14,6`, iOS 27.0.1 `24A446` (comparison `24B119`)

## 1. iOS-side symbols do not exist for this build

Three sources were checked:

| source | result |
|---|---|
| Apple symbol server / KDK dSYM for iOS `kernel.release` | not present; the KDK bundles extracted here have an **empty** `Contents/Resources/DWARF` (0 B, verified) |
| matching arm64e iOS KDK | not installed; `/Library/Developer/KDKs` does not exist, and no iOS KDK is downloadable without an authenticated developer session |
| the image itself | `com.apple.kernel` keeps `nsyms=0`; no `LC_SYMTAB` |

So the only name source is the host's macOS 27.2.1 arm64e kernel
(`/System/Library/Kernels/kernel.release.t8142`, `xnu-13432.41.4~25`, 6,014 nlist
symbols in `__TEXT_EXEC`). Everything below measures how far that source reaches.

## 2. Naming the 426 changed functions

Two transfer tiers, both keyed against macOS:

| tier | rule | 24A446 | 24B119 |
|---|---|---|---|
| exact | identical mnemonic multiset, unique name | 1,103 | 1,135 |
| fuzzy | cosine(mnemonic hist) × operand-shape similarity, ≥0.92, margin 0.03 | 1,671 | — |
| union | exact wins on conflict | **2,324** | — |

Against the 426 changed A→B pairs:

```text
changed pairs: 426
named by the union: 75 addresses -> 48 distinct names
names landing on more than one address: 12
```

The duplicate names are the accuracy warning. Ten of them are the same generic
`*_Invoke` / `MetaClass::Dispatch` thunks that every IOKit class emits, and a
matcher cannot tell them apart. Example of the class of match that is *usable*:

```text
0xfffffff00a9161e0  _ZN12IOUserClient8DispatchE5IORPC          (A) -> 0xfffffff00a95a0ac (B)
0xfffffff00a995b0c  _ZN25IOGeneralMemoryDescriptor11wireVirtualEj (A) -> 0xfffffff00a9d9c00 (B)
0xfffffff00a90e4c4  _ZN8OSObject23SetDispatchQueue_InvokeE5IORPC (A) -> 0xfffffff00a9522b0 (B)
```

Honest status: **48 distinct names on 426 changed functions is 11% coverage**,
and roughly a sixth of the transferred names are demonstrably duplicated. This
is a usable index for orientation, not a symbolized kernel.

## 3. Anchoring the copy endpoints (the walk needs them)

`lab/kc/endpoint_anchor_probe.py` asks, per endpoint: does the macOS body still
match an iOS body? Histogram cosine alone is not evidence; the operand-shape
similarity is the discriminator.

```text
copyout     mac 930 insns  -> best cosine 0.975, shape 0.054   UNMATCHED
copyin      mac 1268 insns -> no candidate above cosine 0.95   UNMATCHED
copyinstr   mac 176 insns  -> best cosine 0.973, shape 0.338   UNMATCHED
copyoutstr  mac  46 insns  -> cosine 0.998, shape 0.936        ANCHORED 0xfffffff00a8b1ea0
uiomove     mac   2 insns  -> 1.0/1.0 but the macOS symbol is a 2-instruction
                              thunk; the anchor is vacuous, not an endpoint
```

So of the six endpoints the walk needs, exactly **one** (`copyoutstr`) is
addressable by name transfer. `copyout` — the one that matters — is a different
function on iOS: 704 instructions against 930, with a shape similarity of 0.054.
The divergence is expected (different xnu revision, different mitigation
configuration), but it means a macOS-derived name cannot anchor it.

## 4. Why a branch scan cannot walk the dispatch tables either

`lab/kc/copy_sink_scan.py` matches 14 of 256 kernelcache filesets to the kext
families that own the 21 app-openable classes, then scans their `__TEXT_EXEC`
for direct calls into an endpoint. Result:

```text
branch instructions in openable-kext text: 91,684
of those, targets outside the same kext:        0
direct calls into copyoutstr/vm_map_copyout:    0
```

Every branch in every openable kext targets that kext's own text. This is the
arm64e kext model: kexts reach core-kernel symbols through fixup-resolved stubs
and `blr`, never through a direct `bl` into `com.apple.kernel`. A `bl`-target
scan therefore **cannot observe** a kext→kernel call at all, so the negative it
reports about copy endpoints is a property of the scan, not of the code.

Measured consequences for the requested walk:

1. The endpoint side is unanchored for `copyout`/`copyin`/`uiomove`.
2. The caller side is invisible to a direct-branch scan, by construction.

Doing the walk properly needs indirect-call resolution through the kext stub
tables plus chained-fixup binding — machinery this repo does not have.

## 5. What this round adds to the repo

| file | role |
|---|---|
| `lab/kc/sym_fuzzy_names.py` | third-tier fuzzy name transfer; produces `lab/tmp_work/sym_fuzzy_24A446.json` |
| `lab/tmp_work/sym_union_24A446.json` | merged map, 2,324 names with per-entry `mode` = exact/fuzzy |
| `lab/kc/endpoint_anchor_probe.py` | endpoint anchoring test with cosine **and** shape, refusing 2-insn thunks |
| `lab/kc/copy_sink_scan.py` | openable-kext sink scan; fileset parsing fixed (`LC_FILESET_ENTRY` = `0x80000035`) |
| `lab/tmp_work/endpoint_anchor_24A446.json` | probe result rows |
| `lab/tmp_work/copy_sink_24A446.json` | scan result (endpoints, filesets, hits) |

## 6. Verdict

- **Achieved**: 2,324 names on 24A446 (11% of the kernel, exported API plus fuzzy
  matches), 75 of the 426 changed functions named with 48 distinct names, and two
  measured reasons the reachability walk cannot be anchored from this data.
- **Not achieved**: `kread`/`kwrite` remain `NONE`; `address_select` is absent;
  `read64`/`write64` still return `E_NOSYS` (exit 3). No backend was registered
  because no reachable caller-controlled path to a copy endpoint was found — and
  the two structural blockers above explain why this method cannot find one.
- **Not claimed**: that no such path exists. The absence is a property of the
  available instruments, not a proof about the kernel.

## 7. Reproduce

```sh
~/pwnenv/bin/python lab/kc/sym_fuzzy_names.py \
    --mac /System/Library/Kernels/kernel.release.t8142 \
    --ios lab/kc/kernel-24A446.decompressed --json lab/tmp_work/sym_fuzzy_24A446.json
~/pwnenv/bin/python lab/kc/endpoint_anchor_probe.py \
    --json lab/tmp_work/endpoint_anchor_24A446.json
~/pwnenv/bin/python lab/kc/copy_sink_scan.py \
    --anchors lab/tmp_work/endpoint_anchor_24A446.json \
    --json lab/tmp_work/copy_sink_24A446.json
```
