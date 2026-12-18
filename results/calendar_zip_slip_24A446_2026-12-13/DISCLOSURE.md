<!--
[INPUT]: on-disk observations from the 24A446 vs 24B156 dyld-shared-cache
         extraction of CalendarFoundation (symbols, imports, cstrings), and
         the 27.2 security-content advisory snapshot.
[OUTPUT]: a vulnerability-disclosure write-up intended for Apple Security
          Research (product-security@apple.com / security.apple.com). Contains
          NO trigger, NO PoC, and NO exploit procedure.
[POS]: disclosure record for the sandbox-escape lane. It documents an
       unfixed-in-24A446 containment hardening as a report, and does NOT
       build or demonstrate an escape.
-->

# Disclosure draft — CalendarFoundation attachment-archive containment (ZIP-slip class)

**Status:** DRAFT, not yet submitted. Prepared for Apple Security Research.
**Scope:** `CalendarFoundation` on iOS 27.0.1 (`24A446`) vs iOS 27.2.1 (`24B156`).
**Explicitly excluded:** no trigger, no PoC, no exploit steps, no reachability weaponization.

## 1. Summary

Between iOS 27.0.1 (`24A446`) and 27.2.1 (`24B156`) the calendar
attachment-archive extraction path in `CalendarFoundation` gains a
destination-containment layer consistent with a ZIP-slip / archive-entry
containment fix. The pre-fix build extracts archives through `BOMCopier`
configured with fatal-error handlers only; nothing in the extraction path
resolves each entry's destination against the intended root. The fix adds
per-entry inspection. Reported here as an unfixed-in-`24A446` defect.

## 2. Build identification

| build | sha256 | UUID | LC_SOURCE_VERSION |
|---|---|---|---|
| `24A446` (iOS 27.0.1) | `8f70bb3ba00aa870a0dd18bd3f8a87c463187e515f40f2f79be070f78cea6777` | `8D6DDF77-EB36-3835-98A5-32035EFEE71D` | `1636.0.100.0.0` |
| `24B156` (iOS 27.2.1) | `77c7c4b4d2926ebe08844e5539f484d44b348f7eef5fd8a78494fb074567de73` | `7CD88055-B6C1-38D5-9D97-447120D30483` | `1636.2.2.0.0` |

Source of each: dyld shared cache (`arm64e`), path
`/System/Library/PrivateFrameworks/CalendarFoundation.framework/CalendarFoundation`.

## 3. Observed differential (on-disk; symbol + import + cstring)

Signals present in `24B156` and absent in `24A446`:

- Text symbols: `_UnzipArchiveWithLimits`, `__CalUnzipCopyFileStarted`,
  `__CalUnzipCopyFileFinished`, `__CalUnzipCopyFileUpdate`,
  `__CalUnzipEntryDestinationPath`, `__CalUnzipParentIsContained`,
  `__CalUnzipTrackTopLevelPath`, `____CalUnzipRemoveEscapingSymlinks_block_invoke`.
- ObjC: `+[CalAttachmentUtils URL:isContainedInDirectory:]`,
  `+[CalAttachmentUtils isSymbolicLinkAtURL:]`.
- `BOMCopier` imports added: `_BOMCopierSetCopyFileStartedHandler`,
  `_BOMCopierSetCopyFileUpdateHandler`, `_BOMCopierSetCopyFileFinishedHandler`,
  `_BOMCopierCancelCopy`, `_BOMCopierUserData`.
- libc imports added: `_lstat`, `_realpath$DARWIN_EXTSN`, `_unlink`, `_strcmp`,
  `_strncmp`.
- C strings added: `".."` (component reject), and messages including
  `"Archive entry's parent directory escapes destination (likely via an earlier symlink entry); canceling extraction."`,
  `"Archive entry resolves outside destination; canceling extraction."`,
  `"Archive contains a symlink pointing outside destination; removing it."`,
  `"Could not resolve destination %@: %d; refusing to extract."`,
  `"Failed to enumerate extracted archive contents at %@: %@; treating as unsafe."`,
  plus size/item-limit messages (`"Archive exceeds total size limit…"`, `"…item count limit…"`).

On `24A446`, imports in the extraction path are limited to
`_BOMCopierNew`, `_BOMCopierCopyWithOptions`, `_BOMCopierSetUserData`,
`_BOMCopierSetFatalErrorHandler`, `_BOMCopierSetFatalFileErrorHandler` — i.e.
no per-entry (`CopyFileStarted/Update/Finished`) hook is installed. The
`extractPKZip` string exists on both builds.

## 4. Interpretation

The added symbols/imports/strings implement per-entry destination
containment: resolve each entry target (`realpath`), verify it is inside the
destination (`isContainedInDirectory`), reject `..`, and strip/refuse
symlinks that point outside the destination, with size and item caps. Their
absence on `24A446` is consistent with an archive-extraction containment gap
of the ZIP-slip class on that build.

This is a static differential only. The in-process caller, the minimal
input, and any reachability/impact claim are **not** established here and are
intentionally omitted.

## 5. Possible advisory correspondence (unconfirmed)

The 27.2 security-content snapshot lists a Calendar entry matching the shape:
`CVE-2026-112678`, *"An app may be able to access sensitive user data"*,
*"A permissions issue was addressed with additional restrictions."*
This is a **hypothesis**, not proof, that `112678` corresponds to this
hardening. The 27.2 `libarchive` entry (`CVE-2026-112522`, OOB write) is a
different issue and does not cover this.

## 6. Requested action

Apple Security Research: confirm whether the `24A446` extraction path lacks
the per-entry containment now present in `24B156`, and whether the
`24A446` build requires an out-of-band fix or is only reachable via a path
already covered by another CVE. Reporter can supply the two binaries'
hash/UUID above for build matching.

## 7. Non-inclusion statement

Per responsible-disclosure practice and reporter policy, this document omits
any trigger, crafted input, or reproduction that would turn the observed
differential into a working escape. The reporter requests credit under the
usual Apple Security Research program if the issue is accepted.
