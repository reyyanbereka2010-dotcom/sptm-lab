# External PoC cross-reference — CVE-2026-112621 and the Cinder27 lab (2026-11-01)

**Purpose.** Two external sources were reviewed against this lab's device
(iPhone14,6, A15 / t8110, iOS 27.0.1 / 24A446) and its exploit-core chain
(`exploit_core.py` S1–S5):

1. `github.com/Xplo8E/CVE-2026-112621-oob-write-poc` — public PoC for the
   LinkPresentation animated-HEIC out-of-bounds write (Appknox write-up,
   fixed in iOS/iPadOS 27.2, macOS Golden Gate 27.2, Safari 27.2).
2. `git.jbjflab.top/admin/cinder27` — a 31-folder per-CVE iOS 17.0–27.1
   verification lab, including 112611, 112621 and 112706 (bugs this lab
   independently found or confirmed live), and a kernel R/W assessment.

Everything below is **[I]** (source-derived, not measured on our device)
unless marked **[O]**.

## CVE-2026-112621 — what the PoC actually shows

**Root cause [I].** `-[LPAnimatedImageTranscoder _transcodeWithCompletionHandler:]`
sizes its pooled pixel buffer from **frame 0** of a multi-frame container
(256 × 4 B × 16 rows = 16,384 B), then draws each later frame using the
**current frame's height**. `CGContextClearRect` for a 256×48 second frame
writes rows 16..47 past the pool: **32,768 B past a 16,384-B allocation**.

**Attacker control [I].** Linear heap overflow, geometry fully chosen
(width fixed by the pool row stride, height arbitrary → overflow length
arbitrary) and content fully chosen (solid-fill pixel bytes). Cleaner
corruption primitive than the 112611 shading bug: no in-range-float
encoding constraint on payload bytes.

**Delivery [I].** Public PoC: two-frame HEIC served as `og:image` on a web
page, decoded by the Messages link-preview pipeline. Cinder27 Swift twin
shows the app-reachable delivery: `LPMetadataProvider` fetching a loopback
page; TIFF-as-image/gif fallback passes the MIME allowlist.

## Application to this lab — the one check, run honestly

> Does the work happen outside my process?

**The app-reachable trigger likely fails the check [I].**
`LPMetadataProvider` runs the fetch + transcode inside the calling process.
Cinder27 splitting the module into probe/fire supports this reading: the
fire module endangers the calling app itself. For JBApp, an lp.heic module
corrupts our own process = self-crash = worthless as an escape. The
decisive on-device measurement is a single `dyld` image-list check after
one LPMetadataProvider call (same probe that exposed the in-process Metal
compiler). If LinkPresentation appears in our image list, the route is
closed for escape purposes.

**The out-of-process variant is not app-reachable [I].** The
Messages-link-preview path requires a remote sender; an unentitled app
cannot inject a preview into another principal's session, and even then
the result is a crash (DoS), not controllable execution.

## What Cinder27's kernel assessment adds

`docs/KERNEL-RW-ASSESSMENT.md` bottom line [I]: of six kernel-reachable
entries, none supplies both address and value control. Maximum safe
capability demonstrated there:

- repeatable kernel heap **leak** with pointer classification (113910);
- read-width model for the GPT scan (112554 — the same IOStorageFamily
  OOB read this lab found in finding 3);
- race-window harness with receipts (112507 — closed on their device:
  12,288 registrations, 0 armed, all -300 MIG_TYPE_ERROR);
- honest negatives for the write entries.

**One actionable lead [I→D]:** CVE-2026-113910 (decmpfs chunked zlib,
`produce=0` promises 64 KiB/chunk and writes none) is a **file/xattr**
path, plausibly reachable from an unentitled app reading its own
compressed file. On 27.0.1 it would be a bounded kernel heap read = the
KASLR step this lab lacks. Read-only; the write side does not exist there.
Proposed next experiment: replicate their 8-configuration chunk sweep
against a compressed file in the app container, classify every 8-byte
aligned value (kernel-text / kernel-data / kernel-other / user), never
dereference candidates, journal every stage before firing.

## SPTM cross-check

Cinder27 `docs/SPTM-MIE-27.2.md` independently confirms this lab's SPTM
diff [I]: SPTM-820.0.22 -> 820.40.24, +64 KiB all in `__LATE_CONST`, new
strings `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`, `Failed to verify TLBI`,
`gmmu-tlbi-verification-reg/bit`, `relaxed_rw_protections and
allow_pte_remap are not supported together`. The 27.2 function at
`0xfffffff0270c7aac` (369 instr) matches a 264-instruction function at
`0xfffffff0270b7a90` in 27.0.1 (similarity 0.90) with an added
completion-check block: reads DAIF, masks interrupts, computes a
CNTVCTSS_EL0 deadline (timeout 0x3d40 = 15680 units), polls the GMMU TLBI
verification register before continuing. 27.0.1 issues the invalidation
and proceeds with no wait. This is exactly the 27.2 retype-drain hardening
this lab's BYPASS_DESIGN describes — their Variant W / flag_0x80 analysis
matches our `issue-gmmu-tlbis-at-retype` DT-knob finding. Their proposed
hardware validation (GPU write in flight across unmap, canary check on
fresh page P) matches our 4B/4E design; their target device differs
(iPhone19,7 vs our iPhone14,6).

MTE/MTE tag-storage check is unchanged between builds; a bypass there
would be a new bug, not a 27.2 regression. No user-influenced PA path is
exposed by the 27.2 diff.

## Claim boundary

Nothing here runs against a device. 112621 via LPMetadataProvider is
assessed in-process pending one dyld measurement; even if fired, it is a
crash, not code execution. 113910 is a read-only leak candidate, not
verified on this device. Cinder27's own assessment concurs: no arbitrary
kernel R/W, no privilege escalation from their 31 PoCs. **No exploit
chain, no privilege escalation demonstrated by anything in this
session.**

## Addendum 2026-11-01 (later session): 113910 verified on-device

The proposed experiment above was executed on MiPhone 27.0.1 (24A446):
8-config chunk sweep via SPBYHelper (setxattr decmpfs/rfork + truncate(0) +
chflags(UF_COMPRESSED) recipe), every qword classified, then 10x repeat
runs with raw read-back capture. Fingerprint test (Cinder27's own
methodology, per its IPA strings): hole content differs on every decode of
the same file (0/9 runs identical, 32k-56k byte-diffs per pair),
kernel-range qword counts vary per run with no stable offset, and the
byte-deterministic controls stay identical across runs. **CVE-2026-113910
is a real, repeatable kernel heap info leak on this device.** Boundary
update, honest scope: still read-only — no write primitive, and no usable
kernel pointer form (0xfffffff0xxxxxxxx) observed in the leaked qwords yet
(they are mostly sign-extended -1 residue), so the KASLR step is a
heap-grooming follow-up, not a demonstrated capability. No exploit chain,
no privilege escalation demonstrated. Raw reads:
`results/decmpfs_reads/`; journal: `results/decmpfs_results_2026-11-01.log`;
details: `STATUS.md` 2026-11-01 items 4-5.
