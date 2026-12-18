<!--
[INPUT]: the a446->b156 per-binary diff for CalendarFoundation, and the
         CalendarFoundation binaries extracted from the 24A446 and 24B156
         dyld shared caches (`ipsw dyld extract --objc`).
[OUTPUT]: a silent (no public PoC) calendar-attachment unzip hardening on the
          target axis: the pre-fix path extracts with BOMCopier and no
          per-entry containment; the fix adds per-entry hooks + lstat/realpath.
          On-device: the sink is live/callable in-process; a one-shot symlink
          ZIP-slip aborts the process, and the write-out escape is two-stage
          (pre-existing symlink in the destination).
[POS]: per-lead write-up for the sandbox-escape lane. Does NOT touch the
       kernel-R/W verdict in ../BUG_INVENTORY_2026-11-27.md.
-->

# CalendarFoundation attachment unzip — ZIP-slip containment (24A446 vulnerable → 24B156 fixed)

**Status: sink LIVE on the target (`24A446`), callable in-process; the ONE-SHOT
symlink ZIP-slip does NOT escape and instead aborts the process — the write-out
escape is TWO-STAGE (needs a pre-existing symlink in the destination).** Static,
on-disk matched, and now measured on-device (§6). See §2a for the correction to
the original one-shot claim.

## 1. The differential [O]

CalendarFoundation is a framework linked by the calendar processes. Between
`24A446` (27.0.1) and `24B156` (27.2.1) its attachment-unzip path is rewritten
with a **destination-containment** layer. Every signal is `0` on `24A446` and
present on `24B156`:

| signal | 24A446 | 24B156 |
|---|---|---|
| `_UnzipArchiveWithLimits` | absent | present |
| `_CalUnzipRemoveEscapingSymlinks`, `_CalUnzipParentIsContained`, `_CalUnzipEntryDestinationPath`, `_CalUnzipTrackTopLevelPath` | absent | present |
| `+[CalAttachmentUtils URL:isContainedInDirectory:]`, `+[CalAttachmentUtils isSymbolicLinkAtURL:]` | absent | present |
| `_BOMCopierSetCopyFileStartedHandler` / `…FinishedHandler` / `…UpdateHandler` / `_BOMCopierCancelCopy` / `_BOMCopierUserData` | absent | present |
| `_lstat`, `_realpath$DARWIN_EXTSN`, `_unlink`, `_strcmp`, `_strncmp` | absent | present |
| string `"Archive entry's parent directory escapes destination (likely via an earlier symlink entry); canceling extraction."` | absent | present |
| strings `"Archive entry resolves outside destination…"`, `"Archive contains a symlink pointing outside destination; removing it."`, `"Could not resolve destination %@: %d; refusing to extract."`, `"Failed to enumerate extracted archive contents at %@: %@; treating as unsafe."` | absent | present |
| string `".."` (reject component) | absent | present |
| `enforceDestinationEncapsulation`, `enforceDestinationLocation` | absent | present |
| size/item-limit strings (`"Archive exceeds total size limit…"`, `"…item count limit…"`) | absent | present |

Binary identities:

| build | sha256 | UUID | source version |
|---|---|---|---|
| `24A446` | `8f70bb3ba00aa870a0dd18bd3f8a87c463187e515f40f2f79be070f78cea6777` | `8D6DDF77-EB36-3835-98A5-32035EFEE71D` | `1636.0.100.0.0` |
| `24B156` | `77c7c4b4d2926ebe08844e5539f484d44b348f7eef5fd8a78494fb074567de73` | `7CD88055-B6C1-38D5-9D97-447120D30483` | `1636.2.2.0.0` |

## 2. The bug [I]

`24A446` extracts a calendar attachment archive with `BOMCopier` configured
**only** with fatal-error handlers:

```
24A446 imports: BOMCopierNew, BOMCopierCopyWithOptions, BOMCopierSetUserData,
                BOMCopierSetFatalErrorHandler, BOMCopierSetFatalFileErrorHandler
```

No per-entry handler is installed, so nothing inspects each extracted entry's
resolved destination. A ZIP entry that is a **symlink to a parent-relative
path** (or carries `..` components) is followed by the filesystem during
extraction, and the write lands **outside the intended attachment directory** —
classic ZIP-slip. `24B156` adds the per-entry `CopyFileStarted/Update/Finished`
handlers together with `lstat`/`realpath`/`strcmp`/`unlink`, removes escaping
symlinks, rejects `..`, resolves and contains each destination, and cancels
extraction on any escape.

This is the **same primitive class** as `airlift` (archive symlink escapes the
destination) and the classic `worse_query`/`bad_query` story: a naive prefix /
string position check that a symlink or `..` defeats. The lab is not
re-inventing a technique — it is applying the known ZIP-slip primitive to a
component the lab has not touched.

## 2a. Correction to the original one-shot claim [O] (2026-12-13)

The §2 wording above ("a symlink/`..` ZIP entry escapes the destination") was
written from the import/string differential alone. Direct measurement against
the real `BOMCopier` (§6) shows the mechanics are narrower:

- a **single** archive whose symlink entry is followed by a file *under* that
  symlink does **not** escape — BOMCopier materialises the parent as a real
  directory (or a 6-byte regular file holding the link target) and the nested
  write fails (`rc=2`), and on iOS it **aborts** the process;
- leading-`..` entry names are **sanitised** (`../ddesc/canary.txt` →
  `<dst>/ddesc/canary.txt`);
- the write-out escape fires only when the symlink **already exists in the
  destination** at extract time — i.e. it is **two-stage**.

The `24B156` fix (`_CalUnzipParentIsContained`, `_CalUnzipRemoveEscapingSymlinks`,
`realpath`/`lstat`, and the `"…parent directory escapes destination… canceling
extraction"` string) is consistent with this two-stage shape: it guards an entry
whose **parent** was already turned into a symlink by an earlier entry/extract,
which is exactly the pre-existing-symlink condition.

## 3. Reachability / trigger [U]

`CalAttachmentUtils` / `extractPKZip` / `com.apple.iCal.SavedAttachment` /
`CalAccountPropertyCalDAVAttachmentDownloadHasTakenPlace` place this on the
calendar **attachment** path (CalDAV attachment download and `PKZip`
extraction). The exact in-process caller of `_UnzipArchiveWithLimits` and the
minimal trigger (malicious CalDAV attachment vs. a crafted calendar invite) are
**not yet pinned**. On-device confirmation needs the device.

## 4. Attribution [U]

The 27.2 advisory has one Calendar entry that matches the shape:
`CVE-2026-112678` — *"An app may be able to access sensitive user data"* /
*"A permissions issue was addressed with additional restrictions."* (added
restrictions = the containment + size/item limits). It has **no public PoC**.
The 27.2 `libarchive` entry (`CVE-2026-112522`, OOB write) is a **different**
bug and does not cover this. Whether `112678` is exactly this unzip hardening is
unproven.

## 5. Disposition

| Field | Value |
|---|---|
| Class | filesystem containment bypass (ZIP-slip) in the calendar attachment unzip path — **two-stage** (pre-existing symlink), one-shot form aborts |
| Status | `found` (sink live on target; callable in-process `[O]`) — one-shot escape **not** demonstrated; on-device `[O]` for the abort |
| Sink | CalendarFoundation `_UnzipArchive` (`24A446`, addr `0x1e0208b40` runtime) → `_UnzipArchiveWithLimits` (`24B156`) |
| Fix | `24B156` per-entry BOMCopier handlers + `lstat`/`realpath` containment |
| Already in lab? | No |
| Public PoC? | None found |
| Kernel R/W | No (unchanged: `NONE`) |

## 6. On-device test (2026-12-13) [O]

Device: iPhone 16e (`iPhone17,5`), UDID `<DEVICE_UDID_16E>`, iOS 27.0.1 /
`24A446`. Probe: the `calzip` builtin added to `JBApp/CalendarZipProbe.swift`
(dlopen `CalendarFoundation`, `dlsym "UnzipArchive"`, call the live
`(src, dst) -> BOOL` sink). App `com.sptm-lab.SPBYHelper2`, `app-sandbox=false`.
Host harness: a direct `clang` C shim over `BOMCopierCopyWithOptions` with the
same option dict the calendar code uses (`extractPKZip`, `sequesterResources`,
`copyResources`).

**Sink resolution (on-device):** `loaded=YES symbol=UnzipArchive
addr=0x1e0208b40` (runtime VA, per-launch ASLR) — the private framework loads and
the exported symbol resolves and is callable.

| arm | archive | `_UnzipArchive` | outcome |
|---|---|---|---|
| control | one regular `hello.txt` | YES | extracted into `dst` — the live sink works |
| relative-symlink slip | symlink `pivot -> ../atk_escaped` + `pivot/canary.txt` | — | **process abort (SIGABRT)** |
| literal `../` name | `../dotd_escaped/canary.txt` | — | (host: sanitised inside `dst`) |

Crash (arm `atk`) — faulting thread `spby.ssh.builtin`, exception
`EXC_CRASH / SIGABRT / Abort trap: 6`:

```
libsystem_c        abort
Bom                _defaultHandler
Bom                _BOMExceptionHandlerCall
Bom                BOMStreamReadUInt16
Bom                BOMPKZipReadLocalHeader
Bom                _copyFromPKZip
Bom                _BOMCopierCopyFromPKZip
Bom                BOMCopierCopyWithOptions
CalendarFoundation UnzipArchive
VTDraw             CalendarZip.arm(_:zipName:dstName:build:escaped:)
```

`Bom/Storage/BOMStream.c:631 "buffer overflow!"` is raised by the
nested-entry-under-a-symlink case and routed to Bom's **fatal** handler, which the
`24A446` calendar code installs → `abort()`. Reproduced identically off-device:
the macOS harness prints the same `buffer overflow!` diagnostic (on macOS it is a
warning and the copy returns `rc=2`; the iOS fatal handler turns it into a crash).

**What the containment bypass actually requires (host harness, `[O]`):**

1. single archive, symlink then a file *under* it → **no escape**; parent becomes
   a real directory (or a regular file holding the link target), nested write
   `rc=2`, iOS aborts;
2. leading-`..` entry name → **sanitised** into `dst`;
3. two-step (symlink-only archive extracted first, then a second archive whose
   only entry is `pivot/c.txt`) → `<dst>/pivot` resolves through the pre-existing
   link and the file lands **outside** `dst` (`esc/c.txt`, content verified).

So the write-out escape is real but needs a symlink already present in the target
directory. A single `_UnzipArchive` call does not place that symlink in the same
call: the one-shot "malicious attachment escapes" form is **not** reproduced — the
one-shot `[O]` outcome is a crash (DoS), and the escape is **two-stage**.

Scope limit: `calzip` calls the sink **in-process**, inside the helper app's own
sandbox. It demonstrates the containment gap in the library, not a cross-sandbox
write. The cross-process calendar trigger (`com.apple.iCal.SavedAttachment` /
CalDAV attachment download) remains `[U]`; `xpcsend` to that service returned
`Connection invalid`, and no calendar service is reachable from the app.
