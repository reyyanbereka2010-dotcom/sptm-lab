<!--
[INPUT]: the per-build ContainerManagerCommon and com.apple.security.sandbox
         diffs under `.analysis/27.2.1_24B156/diff/` and `diff-out/`
         (a446_to_b156, b5099f_to_b156, c5037i_to_b156,
         27_0_1_24A446_vs_27_2_24B5099f), the two MCM binaries
         `.analysis/sbx_mcm/24A446|24B156/ContainerManagerCommon`, and the
         static root-cause receipt
         `results/sbx_mcm_class7_rootcause_2026-12-11.md`.
[OUTPUT]: the patch status of the MCM class-7 sandbox-extension escape across
           iOS 27.0.1, 27.2, 27.2.1 and 27.3: unpatched through 27.2.1 on
           binary-level evidence, no evidence of a patch in 27.3 (symbol-level
           only; the 27.3 MCM body is not on disk).
[POS]: answers "is the sand escape patched on 27.0.1+" and closes the 27.3 gap
       at the symbol level; leaves the 27.3 MCM body unverified.
-->

# Is the MCM class-7 sandbox escape patched on 27.0.1+ ? (2026-12-11)

Host-only static. No device was contacted. Build -> component versions below are
the versions printed by the per-component diffs.

| iOS | build | ContainerManagerCommon | com.apple.security.sandbox |
|---|---|---|---|
| 27.0.1 (device) | `24A446` | `833.0.8.0.1` | `3051.0.52.0.0` |
| 27.2 | `24B5099f` | `833.40.18.0.1` | `3051.40.81.0.0` |
| 27.2.1 | `24B156` | `833.40.18.0.1` | `3051.40.81.0.0` |
| 27.3 | `24C5037i` | `833.60.4.0.1` | `3051.60.20.0.0` |

## The escape, one line [O]

The daemon mints a class-7 sandbox extension for a **part** subpath by pure
string composition (`urlForPart:partDomain:error:` + `_container_paths_copy_part_subpath`)
and gates only the container **root** (`_checkIfSecureContainers:error:`). The
part is never canonicalized, so a symlink inside the caller's own app-group
container that points at a victim path is minted verbatim, and the kernel sandbox
resolves it at consume time. The missing check is the part-level containment test
`realPathForURL:ifChildOfURL:`.

## Verdict per build

**27.0.1 (24A446) — unpatched [O].** This is the device build the escape was
observed on; the escape exists here by construction.

**27.2 (24B5099f) and 27.2.1 (24B156) — unpatched [O].** Two independent lines:
- The `b5099f -> b156` MCM diff is **build strings only** (cstring timestamps and
  `MobileContainerManager-833.40.18.0.1~NN`), so 27.2 and 27.2.1 are the same
  logic. Entitlement layer unchanged.
- `results/sbx_mcm_class7_rootcause_2026-12-11.md` §7/Q3 reads the 24B156 binary
  directly and finds `urlForPart:`, `_container_paths_copy_part_subpath`,
  `_checkIfSecureContainers:`, `_checkIfSecureURL:`, `_finalizeWithContainers:`,
  `_compileContainerDataForIndex:`, `_tokenForContainerPath:` all **SAME-LOGIC**;
  the empty-`partDomain` class-7 mint still composes `<own
  group>/Library/Caches` and issues a token for that literal string.
- The 27.0.1 -> 27.2.1 sandbox kext change is **mount telemetry only**: the
  added/removed CStrings are `set rootless flags` format and `register/unregister
  disk image backing store / sync root` error strings; `libsandbox.1.dylib`
  `__text` is byte-identical (only a version UUID cstring differs). No change to
  extension consumption.

**27.3 (24C5037i) — no evidence of a patch; body unverified [O]/[I].**
- MCM 27.3 vs 27.2.1 (symbol-level): the only added/removed symbols are the
  `creator` field and its validation on `MCMContainerCacheEntry` and the
  container **identity record** -- new CStrings `"Identity record creator is not
  valid UTF-8"`, `"Identity record creator is not acceptable "`, `"Identity
  record creator field is unterminated"`, and `initWithIdentifier:...creator:...`.
  This is container-identity-record hardening, **not** the part-path mint bug.
- None of the escape-critical methods (`urlForPart:`, `_checkIfSecureContainers:`,
  `realPathForURL:ifChildOfURL:`, `_compileContainerDataForIndex:`,
  `tokenForPart:partDomain:error:`, `_container_sandbox_issue_custom_extension`)
  appear as added, removed or renamed in the 27.3 diff -- they persist unchanged
  at the symbol level.
- Sandbox kext 27.3 vs 27.2.1: `__TEXT_EXEC.__text` is the **same size**
  (`0x39aac`) and the change is in `__TEXT.__const` (`0x1f1b29 -> 0x1f5ca1`),
  i.e. additional **sandbox profile rules**, not new kernel code.
- Gap: no 27.3 MCM/`libsandbox` binary or dyld shared cache is on disk, so the
  27.3 MCM **body** was not decoded. A 27.3 profile rule in the grown `__const`
  blob is the one mechanism that could refuse the minted extension at consume
  time, and it is not ruled out here.

## Bottom line

The escape is **not patched** on 27.0.1, 27.2 or 27.2.1 on binary-level evidence,
and there is **no symbol-level sign of a fix** in 27.3. To close 27.3 the one
missing input is a 27.3 `ContainerManagerCommon` image (extract from a
`24C5037i` dyld shared cache) to read `urlForPart:` / the mint path and to
inspect the grown sandbox `__const` profile.

## Addendum 2026-12-14 — 27.3 row tightened with code-identity evidence

Full receipt: `results/sbx_mcm_27.3beta_kext_identity_2026-12-14.md`. New tool:
`lab/kc/kext_insn_identity.py`. Everything below is [O].

- **Sign convention of the `c5037i_to_b156` tree fixed empirically:** the tree's
  `+` side is 27.2.1 and `-` side is 27.3 — the on-disk 24B156 body's real
  `__TEXT.__text` is `0x10b69c`, which is the tree's `+0x10b69c`. (The 2026-12-11
  `creator` reading stands: 27.3 **adds** `MCMContainerCacheEntry._creator`,
  `creator`/`setCreator:`/`adoptCreatorFromMetadata:` and the creator-aware init;
  the raw 24A446 and 24B156 bodies have **no** `MCMContainerCacheEntry._creator`
  and **no** `adoptCreatorFromMetadata:` — confirmed by raw-string scan.)
- **Kernel sandbox kext is control-flow-identical, not merely same-size:**
  `kext_insn_identity.py` shows all **658** `com.apple.security.sandbox`
  functions have an identical mnemonic sequence on 27.2.1 vs 27.3b (24C5037i);
  the only non-relocation differences are **3 `mov` immediates** in one
  init/registration function. No consume-side branch changed.
- **Userspace consume half unchanged:** `libsystem_sandbox.dylib` is absent from
  the tree's `Dylibs.Updated.md` (1810 entries) → byte-identical; `libsandbox.1.dylib`
  is code-identical (only a per-build UUID cstring changed); `libsystem_containermanager.dylib`
  is code-identical (only the build banner changed).
- **Two 27.3 betas differ — do not conflate:** `24C5037i` (xnu-13432.60.57) has the
  code-identity above; the **newer `24C5058a`** (xnu-13432.62.1) regenerates the
  sandbox kext (`__text` `0x39aac → 0x39ff8`, 658 → 661 functions, 106
  mnemonic-hash-new functions). That is a whole-kext rebuild, not a targeted
  extension-consume fix, and is **not** the 24C5037i result.
- **Mint-half body still [U]** for want of a 27.3 `ContainerManagerCommon` image.
