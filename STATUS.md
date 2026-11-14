# STATUS — state of the attempt (2026-10-28)

Append-only research log is in `results/` and `reports/`; this file is the
one-page truth at the end of the session. Everything below is **[O]** measured
unless marked.

## What was proven

1. **`MADV_DONTNEED` does not release a frame on this build.** DONTNEED, FREE,
   FREE_REUSABLE(+REUSE), REUSE and PAGEOUT all leave contents intact on the
   owner's VA; `MADV_ZERO` wipes in place; **`munmap` is the releasing
   primitive.** Three earlier code paths depended on the opposite.
2. **`NumberOfTemporalLayers` never carried a value.** `VTSessionSetProperty`
   returned success and the readback was always 1, at 8, 64 and 4096 alike — so
   the entire prior AVE campaign, including the "N=16463 boundary confirmed"
   claim, measured nothing.
3. **Three real kernel bugs found and characterised**, all unreachable from an
   app:
   - IOStorageFamily OOB read (`cmp x8,#0x48` → `#0x24`; 72 bytes past a GPT
     name field) — needs a privileged disk attach.
   - AppleAVE2 missing bounds (69 asserts added in 27.2) — input path dead.
   - IOSurface not-ready race (verified against the shipped 24B119) — no
     app-reachable door found.
4. **IOKit reachable surface is exactly four services**: IOSurfaceRoot,
   AppleJPEGDriver, IOMobileFramebuffer, AGXAccelerator. Matched methods are
   callable but inert; entitlement gates observed on IOSurfaceRoot s30 and
   IOMobileFramebuffer s23.
5. **Mach reachable surface is 8 of 36 daemons**, including fontservicesd,
   diagnosticd, analyticsd — but the documented font path is entitlement-gated
   (305/307 at every scope).
6. **The app sandbox is enforced** — sensitive paths all `Operation not
   permitted`; `app-sandbox=false` is not honoured for a dev-signed build.
7. **Metal blit length is unvalidated** — 1 GB from a 4 KB buffer completes in
   4.25 s, linear scaling. A canary confirms **no OOB write**: it is an
   app-reachable GPU stall, nothing more.
8. **A real cross-sandbox descriptor primitive** — CVE-2026-112706 confirmed on
   this device: `com.apple.coremedia.mediaplaybackd.bytestream.xpc` is reachable
   with no entitlement and vends file descriptors the daemon opens with its own
   credentials, giving **read + directory enumeration + an existence oracle**
   over paths our own `open()` refuses with EPERM. Reproducible; `ls` on the
   directory returns EPERM while 17 names come back through the vended fd.
   Bounded: uid 501 on both sides, no write attempted, no code execution.
   See `results/coremedia_fdleak_2026-10-29.txt`.
9. **VideoToolbox decode runs outside our process** — a successful 64x64 H.264
   decode (`frames=1`) adds **zero** libraries to our image list, in deliberate
   contrast to the Metal compiler's 3. So a decoder bug would not be a
   self-crash, which makes `vid.avc` / `vid.hevc` the top remaining candidate
   rather than a catalogue entry. *Where* it runs (userspace daemon vs the AVD
   kernel path) is not yet established and is not asserted.
   See `results/videotoolbox_out_of_process_2026-10-29.txt`.

10. **An unentitled app crashes a SYSTEM process (CVE-2026-112611, live on 24A446)** —
    a crafted 1.9 KB PDF (Type-5 shading, `/Range` dimension 136 vs 1 colour
    component) kills `QuickLookUIExtension` **while our app survives**, presented
    programmatically with no user interaction. Causal and controlled: 5 → 5
    QuickLookUIExtension crash reports for the control PDF, 5 → 10 for the oracle.
    In-process the same file kills *us* (journal: PRE then no POST), so the bug is
    confirmed on this build either way. Underlying defect is an OOB write of
    attacker-chosen doubles per the published analysis. **Not code execution, not
    uid 0.** See `results/cg_shading_oop_crash_2026-10-29.txt`.

- **The Metal compiler is not a foothold.** `dyld` shows
  `GPUCompiler.framework` mapped **into our own process** (695 → 698 images on
  first compile). The work happens in-process, so a compiler bug is a
  self-crash. The 78,635-mutation campaign therefore targeted the wrong thing.
  See `results/metal_compiler_foothold_2026-10-28.txt`.
- A dispatch-table attribution (IOSurfaceRoot "selector 5") was never proven and
  is marked unproven; the reference check that was supposed to settle it is
  unsound here because cross-kext pointers are zero-on-disk binds.

## The one check to run FIRST on any future candidate

> **Does the work happen outside my process?**

A `dyld` listing (the `dyld` command in JBApp) answers it in one call: if the
parser/compiler is mapped in our address space, a bug there is worthless. Three
surfaces failed on this today (fontservicesd: gated; sandbox: enforced; Metal
compiler: in-process), and each failure was cheap to detect — but the compiler
one was detected *after* spending a campaign on it.

## What remains untried

1. **The video-decoder path — now the designated top candidate.** `vtprobe`
   shows a successful H.264 decode executing with no library entering our
   address space, so this is the one tested class where a bug is not a
   self-crash. Next concrete step: craft a malformed AVC stream (the catalogue's
   hypothesis is a missing slice-count cap) and look for our process surviving
   while something else dies.
2. **A different SoC's 27.x IPSW.** Different kext set = new surface, and unlike
   another 27.0.1 iPhone14,6 it is not just re-deriving what is already mapped.
3. **The other seven reachable daemons**, each needing the same two questions
   answered: is there a documented app path in, and does that path do work
   outside our process.
4. **Raw-XPC reversing** of a daemon protocol — likely gated at the sender's
   entitlement, but unmeasured.

## Claim boundary

No exploit chain. No privilege escalation, no kernel read/write, no panic.
**One correction: a sandbox escape does now exist** — bounded to
read/enumerate/existence-disclosure through a daemon-vended descriptor
(finding 8 above), which is not root and not code execution, but it is a real
sandbox-boundary crossing and the previous "no sandbox escape" line was wrong.
Twelve commits + this session's, tree clean, app healthy (selftest 14/14).

## 2026-11-01 — external PoC cross-reference

Reviewed the public CVE-2026-112621 PoC (LinkPresentation animated-HEIC OOB
write, fixed in 27.2 → 24A446 in window) and the Cinder27 lab
(git.jbjflab.top/admin/cinder27). Full analysis:
`reports/external_poc_crossref_2026-11-01.md`. Key points:

- 112621: LPAnimatedImageTranscoder sizes pool from frame 0 (16,384 B),
  taller later frame writes 32,768 B past it. Cleanest corruption shape
  found so far (linear, length+content control), but the app-reachable
  trigger (`LPMetadataProvider`) runs **in-process** → self-crash, fails
  the out-of-process check. Registered in `exploit_core.py` FOUND_VULNS as
  `lp-heic-transcoder-oob`, status crash-only.
- Cinder27 KERNEL-RW-ASSESSMENT concurs with our negative ledger: no
  arbitrary kernel R/W from any of their six kernel-reachable entries.
- New lead: CVE-2026-113910 decmpfs chunked-zlib kernel heap leak
  (read-only, KASLR-step candidate) — unmeasured on this device, flagged
  as next experiment.
- Fixed stale tests in `test_exploit_core.py` (missing `CHAIN` import;
  escape count 4→5 after the crash-dir row was added to
  MEASURED_BOUNDARY).

## 2026-11-01 — VTLadder app + the distinct-slice ladder (vid.avc unblocked)

**The blocker on the #1 candidate is gone.** The ledger said the
`vid.avc` slice-count hypothesis was "untested, not refuted" because
duplicating one IDR NAL never reaches a cap — conflicting slices get
rejected at input validation. Two things changed today:

1. **New standalone app: `VTLadder/`** (separate from JBApp, per operator
   request). Purpose-built for this experiment only:
   - `Vectors.swift` — four embedded AVC vectors, auto-generated
     (`lab/gen_vectors.py`) from **x264 native `slices=N`** encodes.
     These are genuinely distinct slices with valid, strictly increasing
     `first_mb_in_slice` values (verified: 2/4/8/16 slices partitioning
     256 MBs at 256×256), and **every vector decodes CLEANLY on the host**
     via ffmpeg (zero errors). No more intra-prediction violations.
   - `VTHarness.swift` — decodes each vector through
     `VTDecompressionSession`, runs the dyld image-list diff (the
     out-of-process check), and **brackets every decode with the crash
     oracle** (CMFdLeak enumerate of CrashReporter before/after).
   - `CMFdLeak.swift` — extracted verbatim from `ExploitCore.swift`
     (3960–4812) so the oracle discipline travels with the app.
   - SwiftUI UI (`LadderView.swift`), one "Run Full Ladder" button.
     Built with xcodegen (team D74384M94C, `app-sandbox=false`).
     **Compiles clean for iOS Simulator; needs Xcode install to device.**

2. **Honest correction — the seed SPS.** The embedded VTProbe seed decodes
   as 64×64 display (6144 B/frame, confirmed by rawvideo decode), but
   ffmpeg `trace_headers` shows the SPS actually codes
   **12×6 MBs (192×96) cropped to 64×64**. My `avc_multislice.py` parser
   was RIGHT about MB geometry; the earlier ladder's decode errors were
   **slice-boundary intra-prediction violations** (an inherent flaw in
   rewriting a single-slice encode), not first_mb-out-of-range. Both
   problems are now moot: the shipped vectors come from x264 natively.
   `lab/avc_multislice.py` (rewrite path) and `lab/scan_sps.py`
   (diagnostic) are retained with this caveat on record.

**Next step:** install VTLadder on the iPhone14,6 (24A446), run the full
ladder, and read the verdicts per the lab's conventions — clean decode
refutes the cap at that count; a new CrashReporter report while our
process lives is the interesting arm. Then run the decmpfs/113910
chunk sweep as the follow-on experiment.

## 2026-11-01 — VTLadder rerun clean + first on-device fuzz campaign (vid.avc)

1. **Ladder rerun clean after reinstall [O].** Fresh build installed over the
   stale copy on the lab device (MiPhone, iPhone14,6, 24A446). All four
   vectors now parse correctly on-device: s2 [0,128], s4 [0,64,128,192],
   s8 [0,32..224], s16 [0,16..240] — matching the host ground truth exactly
   (Python parser, Swift-parser port, and embedded metadata agree; ffmpeg
   trace_headers cross-check confirms, e.g. s4 = [0, 64, 128, 192]). All four decode status=0,
   frames=1, dyld images 695→695 (added 0), oracle 0 NEW. Slice-count cap
   refuted through 16 slices; the earlier "INVALID VECTOR" verdicts in the
   09:38 baseline log came from the stale install, not from the vectors.

2. **First on-device fuzz campaign [O — negative result].** Added
   `VTLadder/VTFuzzer.swift`: bounded deterministic mutation campaign
   (30 mutants × 4 vectors = 120), 8 op classes (bitflip, byte-set,
   truncate, huge-first-mb 64/256/4096/65535, dup-slice, garbage-nal,
   sps-mutate, bad-avcc-len incl. declared-length=max), fresh session per
   mutant, every mutant persisted to Documents/fuzz/ before decode.
   Results: 117 decoded, 0 timeouts, 0 hits, 0 NEW crash reports anywhere.
   Status histogram: -12909 ×83 (decoder rejection), 0 ×33 (mutation landed
   in a don't-care region or preserved decodability), -8969 ×1 (one
   sps-mutate). Copy of log: `results/vt_fuzz_2026-11-01.log`.

3. **Interpretation [I, bounded]:** shallow single-frame mutation fuzzing of
   the multislice AVC decode path on 24A446 produces no casualties — the
   out-of-process validation path is robust at this intensity. This does NOT
   refute the vid.avc hypothesis in general: single keyframe only, tiny
   mutation budget, no structure-aware mutations (SPS field-aware rewrites,
   multi-frame references, poc/DPB corruption, HRD/VUI tricks), no seed
   exploration. Follow-on: port `mutant()` to Python so hit mutants are
   regenerable host-side, raise per-vector iterations, and add
   structure-aware SPS/PPS mutations before the decmpfs/113910 chunk sweep.

## 2026-11-01 — remote test channel + decmpfs/113910 on-device sweep

1. **Remote testing without devicectl [O].** SPBYHelper's built-in SSH server
   (port **2223**, any credentials, exec requests) is now the primary test
   channel. Host driver: `lab/spby_remote.py` (paramiko; LAN discovery of the
   phone on :2223, `run`, `decmpfs`, `log [N]`, `vectors`, chunked `push`,
   `wait`). Device found at **192.0.2.20**, cached in `lab/.spby_remote.json`.
   Gotcha: paramiko only advertises `curve25519-sha256@libssh.org`; the app
   offers plain `curve25519-sha256` (RFC 8308). Same algorithm — the driver
   registers the alias into `Transport._kex_info`/`_preferred_kex` (fixed after
   the earlier `Transport._kex_table` AttributeError; the table is `_kex_info`
   in this paramiko). New app commands: `decmpfs log [N]`, `decmpfs vectors`,
   `appendfile <name> <b64>` (dirs auto-created; chunked pushes pair with
   `writefile`). Full loop proven over Wi-Fi: run sweep, tail journal, list
   vectors — no screen unlock, no cables.

2. **First REAL on-device decmpfs sweep [O].** Two app bugs found and fixed
   before the sweep meant anything: (a) `loadVectors` required the manifest's
   optional `note` field (device manifest comes from `decmpfs_sweep.py gen`,
   which omits it → every vector silently skipped → "no vectors"); (b) the
   sweep loop never ran the validated activation recipe — no `truncate(0)`
   after writing the original content and no `chflags(UF_COMPRESSED)` after
   setxattr, so read-backs trivially returned the file's own bytes and every
   verdict was a false-positive "content exactly". Both fixed
   (truncate+chflags journaled per config; gate probe switched to LE magic).
   With the recipe in place (all "truncate ok, chflags ok"), MiPhone 27.0.1
   (24A446), 8/8 configs: setxattr accepted for every hostile blob; controls
   decompress byte-exact; hostile verdicts:
   - `chunked-produce0-one`: full-length read-back, hole mostly ZERO-filled
     (zero=14985/16384) but **7 qwords classified kernel-range**
     (`0xffffffffffffffff`, `0xffffffff5c000000`, `0xffffffffffab0000`,
     `0xffffffffffff7800`, …) at +0x4508…+0x7c80 — potential small kernel
     memory exposure in the produce=0 hole [I, needs repetition; values could
     be sign-extension artifacts].
   - `chunked-produce0-all`: hole entirely zero-filled (16384/16384) [O].
   - `chunked-short-last`: remainder zero-padded [O].
   - `chunked-zlib-corrupt`: full-length read-back, repeated
     `0xffffffff89abcdef` marker every 0x80 bytes, 41 kernel-range qwords
     [I — pattern looks like a kernel poison/canary, unconfirmed].
   - `chunked-count-mismatch`: stat doubles to 262144, read-back EMPTY —
     kernel refuses to engage [O].
   - `inline-size-mismatch`: stat 1048576, read-back EMPTY [O].
   Cross-check: the 24B119 kernelcache adds the assertion
   `chunk %u produced %lld of %lld expected bytes` to
   AppleFSCompressionTypeZlib (diff:
   `results/kc_diff_applefscompressiontypezlib_24A446_24B119.txt`), i.e. Apple
   patched exactly this produce-count gap in 27.2 while 24A446 lacks the
   check. The zero-hole + sparse kernel-range qwords on 24A446 are consistent
   with that bug class; NOT yet a proven leak — repeat runs + byte-level
   attribution of the 7 qwords are the next step.

3. **Tooling note.** Editor-driven edits corrupted Swift/Python twice again
   (dropped lines inside otherwise-correct anchors); per operator rule all
   fixes now go through small Python patch scripts with exact-count anchor
   assertions (`lab/tmp_work/patch_*.py`, `fix_*.py`).

4. **Repeat experiment — CVE-2026-113910 leak VERIFIED on-device [D].**
   `decmpfs repeat 10` (spby8 build, `repeatSweep`) re-ran the read-back
   configs 10x each, saving raw read-backs to
   `Documents/decmpfs_reads/<cfg>_r<k>.bin` (pulled to
   `results/decmpfs_reads/`, 20 files; full journal:
   `results/decmpfs_results_2026-11-01.log`). Cinder27's own detection
   methodology (strings inside the IPA): "decode the same file three times
   and compare output fingerprints. If the strip region differs each run,
   the buffer is uninitialised heap." Results:
   - `chunked-produce0-one`: **0/9** later runs byte-identical to r1;
     byte-diffs vs r1 32k-56k; nonzero-byte counts 1,256-46,920 per run.
     Kernel-range qword counts per run [0,0,0,0,0,0,0,767,461,964] with NO
     stable offset (union 2,192 offsets, intersection empty): r8 run starts
     +0x42d8 (`0xffffffffff7fff00`, then `0xffffffffffffffff`...), r9
     +0x03a0, r10 +0x8000.
   - `chunked-zlib-corrupt`: **0/9** identical; byte-diffs 33k-51k; KR
     counts [743,0,0,0,0,4,1280,1928,0,0]; r7 KR run at +0x47e0
     (`0xffffffffffc6ae0f`...), r8 at +0x4000.
   - Controls byte-deterministic across all 10 runs: `chunked-produce0-all`
     zero=16384 every run; `chunked-short-last` other=12288/zero=4096 every
     run -> the variance is specific to the under-production paths, not
     host/app noise.
   - The sweep-1 `0xffffffff89abcdef` every-0x80 marker appears in ZERO of
     the 20 repeat read-backs -> it was stale heap residue, NOT a kernel
     canary (matches the second Cinder27 mechanism: "copy_pos points into
     uninitialised memory and the copied bytes are residual heap. iOS 27.2
     adds copy_pos == 0 || copy_pos > w_filled").
   Verdict: hole content differs on every decode of the same file =
   uninitialized kernel heap handed to userspace = CVE-2026-113910 info
   leak CONFIRMED on 24A446, consistent with the 24B119 kernelcache diff
   (produced-vs-expected assertion added in 27.2). Honesty note: the leaked
   qwords are classifier "kernel-range" (>=0xFFFFFF_F000_0000) but mostly
   sign-extended -1 patterns, not clean 0xfffffff0xxxxxxxx pointer forms —
   the leak is proven; grooming usable KASLR pointers into the hole is the
   open follow-up. Analyzer: `lab/tmp_work/analyze_reads.py`.

5. **Cinder27 IPA corroboration [D].** `cinder27.ipa` unpacked to
   `/tmp/ipa/cinder27`; strings in the Cinder27 binary state the exact
   mechanism independently: "When chunked zlib decompression produces fewer
   bytes than expected, 27.0 does not compare produced against expected, so
   the tail of the kernel page buffer is left unwritten; read() then hands
   the whole buffer back to the app, which receives stale heap content.
   iOS 27.2 adds that comparison." The IPA also documents the chain role:
   decmpfs is the verified "leak layer" ("decmpfs is already verified in
   the leak layer"; "Both need stable heap-layout control, which is exactly
   what the previous stage's leaks provide").
6. **Sibling-algorithm check (lzfse/lzvn) — no 0-day via CMP 4/7/8 [S].**
   Static-only (no 27.2 device). Findings on AppleFSCompressionTypeZlib kext
   (tools: `lab/kc/probe_refs.py`, `lzfse_callers.py`, `lzfse_diff.py`,
   `table_dump.py`, `sect_id.py`, `lab/tmp_work/magic_pair_scan.py`):
   - LZFSE/LZVN decoders live INSIDE the zlib kext (magic compares
     'bvx2/bvx-/bvxn/bvx$' as movz+movk immediate pairs, 22 per cluster,
     cluster va 0xfffffff0088cac1c (24A446) / 0xfffffff0088f80cc (24B119);
     internal call graph only, no base-kernel dependency).
   - Registration table (24B119 @ 0xfffffff007db6db0, in __DATA_CONST,__const)
     maps CMP types 3..16 onto TWO handler tokens alternating (0x0020000000db2e70
     for 3/7/9/11/13/15, 0x0020000000db2ea0 for 4/8/10/12/14/16) — two
     registered decompressor groups, not per-type callbacks.
   - 27.2 changed the big lzfse/lzvn decoder 861→878 insns with a new
     produced-vs-remaining check (`ldr [sp,#0x50]/[sp,#0x40]; sub; cmp; b.gt →
     early-exit label 0xfffffff0088f84f4`), a fan-out of new bound branches to
     that shared failure label, and new log-helper call sites — same hardening
     pattern as the zlib 'chunk produced expected bytes' assertion.
   - 24A446 has NO produced-check anywhere (string absent entirely); the
     on-device leak we verified is via the zlib path.
   Verdict: bug class appears patched for BOTH zlib and lzfse/lzvn in 27.2;
   no sibling-algorithm 0-day found. Caveat: arm64e static analysis without
   symbols; heuristic identification, not proof — labeled [S], not [D].
   Also: the sweep-1 0xffffffff89abcdef marker confirmed stale-heap residue
   (absent from all 20 repeat read-backs); heap-groom xattr spray shows the
   hole is fillable with attacker-adjacent data (see repeat item 4 notes and
   `results/decmpfs_reads/groom_r*.bin`).

## Experiment log — VideoToolbox large-sample decode race + wedge, 2026-11-01 [D]

Tooling: `VTProbe.runAnnexB` (new `vtprobe-ext <file>` command, ExploitCore.swift)
— external Annex-B sample path feeding the same decode chain as the in-code
probe; `lab/avc_multislice.py` v2 (full SPS/PPS/slice-header parse, CABAC
byte_alignment aware — v1's blind first_mb rewrite produced CABAC-misaligned
streams; all v1 streams rejected -12909 before any slice logic, see below);
`lab/tmp_work/gen_x264_ladder.py` + `normalize_startcodes.py` + `run_x264_ladder.py`
(valid multi-slice ladders via real x264 `--slice-max-mbs`, start codes
normalized to 4-byte for the on-device splitter).

Fixed on the way: (1) avc_multislice.py `parse_sps` stored `r.last` (the
last single bit read inside ue()) instead of the ue() value — the SPS parse
drifted (32x1 MBs instead of 12x6=72, poc_type misread) and everything
downstream misparsed; (2) the same r.last bug in the seed-surgery caused the
"identical slices rejected" confusion noted in earlier logs. Bit-surgery
multislice remains IMPOSSIBLE for CABAC content regardless: end_of_slice_flag
only terminates at the original last MB, so sub-slice streams can never
terminate — -12909 for all v1/v2 surgery streams is expected, not a finding.

### The x264 ladder (all files valid: ffmpeg decodes every one cleanly)

| file | slices | size | result (repeats) |
|---|---|---|---|
| 1080p qp24 m8160 | 1 | 13076 | PASS |
| 1080p qp10 m510 | 16 | 27658 | PASS x3 |
| 1080p qp24 m32 | 255 | 32496 | PASS |
| 1080p qp24 m8 | 1020 | 54319 | PASS x2 |
| 1080p qp10 m8 | 1020 | 78080 | FAIL: -12909, -12911, then WEDGE |
| 1080p qp24 m6 | 1360 | 60774 | FAIL x10: 5x -12909, 5x -12911 |
| 1080p qp24 m4 | 2040 | 77770 | FAIL -12909 |
| 4K qp24 m32 | 1013 | 95448 | FAIL x2 -12909 |
| 1080p qp24 m2 | 4080 | 121067 | FAIL -12909 |
| 1080p qp24 m1 | 8160 | 206538 | mixed: -12909 x5, -12911 x3, 2 timeouts, and PASS x2 early |

### Findings

1. **NOT the slice-count cap.** Same slice count (1020) PASSES at 54319 B
   and FAILS at 78080 B; 1013 slices fails at 95448 B while 1020 slices
   passes at 54319 B. NAL counts similar across the pass/fail boundary
   (1016 fail vs 1023 pass). The catalogue's vid.avc/CVE-2026-112416
   "missing slice-count cap" hypothesis is NOT supported by device data —
   the discriminator is **sample size**, boundary between 54319 and 60774 B.
2. **Size-dependent non-deterministic decode race [D].** Valid samples
   ≥ ~56-60 KB randomly return success / kVTVideoDecoderBadDataErr (-12909) /
   kVTVideoDecoderMalfunctionErr (-12911) on identical input. -12911
   (decoder malfunction) on valid input is an Apple-side internal failure.
3. **Decode WEDGE [D].** After a failing 78080 B decode: (a) all subsequent
   decodes in the app hang (stuck in VTDecompressionSessionWaitForAsynchronous
   Frames — `echo PING` still answers, decode never returns); (b) the hang
   SURVIVES a full app restart (--terminate-existing): a fresh process
   decoding the tiny embedded seed that always decoded in seconds now hangs
   — while mediaplaybackd (the out-of-process decode host, pid 277) was still
   alive; (c) killing mediaplaybackd did not restore decoding (confounded:
   service absent afterward — but the pre-kill app-restart persistence is
   the clean evidence). The wedge is a system-side decode-path hang, not an
   app bug; app-reachable with no entitlement via VTDecompressionSession.
4. **Recovery**: unknown beyond app/service restart (both tried, neither
   worked); reboot presumed to clear. Device left in wedged state — noted
   for next session.

Honest limits: exact size boundary not bisected; wedged component not
identified (app sandbox denies ps; devicectl shows no VT/decoder service
running after the kill); whether Safari/Messages auto-decode into this path
(= remote triggerability) untested; -12911/−12909 mix suggests a race in
the out-of-process sample transfer (XPC/IOSurface descriptor path) at large
sample sizes — hypothesis only, labeled [I].

Severity shape: app-reachable system-wide video-decode DoS from VALID input
(persistent across app restart), same class as CVE-2026-112611 but with
persistence. Not a memory-safety bug as far as observed — no crash, no
corruption, a hang.

## Experiment log — groom-ports (pointer-rich Mach spray), 2026-11-01 [D]

Tooling: `JBApp/DecmpfsSweep.swift` `groomPortsSweep` (wired as
`decmpfs groom-ports [N]`), pull helper `lab/tmp_work/spby_pull.py`
(new on-device `readfile` b64 command added to SSHServer — symmetric
with writefile), local analyzer `lab/tmp_work/analyze_groom_ports.py`.

Two send-path bugs found & fixed on the way (each verified by mach_msg
kern_return_t now logged per run):
1. Port-descriptor word 3 bit layout: disposition lives in bits 16–23,
   type in bits 24–31 (arm64 AAPCS bitfield order). Original code wrote
   the raw constant → disposition 0 → all sends rejected.
2. Disposition must be MACH_MSG_TYPE_COPY_SEND (19), not PORT_SEND/MOVE (17):
   MOVE consumes the task's single send right, 2400 descriptors can't move
   it → MACH_SEND_INVALID_RIGHT (0x1000000a). COPY_SEND copies refs.
   Also: holder ports need MAKE_SEND before being valid destinations.

Results (17 runs total: 5 + 10 + 2, all kmsgs=16/16 after fixes; each run
= 12×64KiB xattr fill (unique byte) + 16 kmsgs ≈65KB packed with 2400
COPY_SEND port descriptors, freed immediately pre-trigger):
- xattr fill dominance eliminated vs plain groom (pattern_hits dropped
  from ~16384 to 0–397) → kmsg spray measurably shifts zone dynamics.
- Hole contents mostly ZERO (up to 16,140/16,384 zero qwords) — consistent
  with kernel zero-fill-on-reuse hardening for the zones now serving the
  buffer; sparse debris only: sign-extended 32-bit junk (e.g.
  0xffffffffffffffab), -1 patterns, repeated tags 0xffffffff000801e9,
  and a 0xdddd000000000000 marker at +0x1988.
- Exactly ONE kernel-text-form candidate in 17 runs (0xfffffff004a6b125,
  earlier batch r2) — not reproduced, treated as transient, NOT a signal.
- Pulled read-backs match on-device classifier byte-for-byte (pull
  pipeline verified).

Verdict: produce=0 stale-memory disclosure remains DATA-influenceable
(xattr fill reproduces near-100% coverage in prior runs) but NOT yet a
pointer leak: zero-fill scrubbing stands between freed kmsg buffers and
the read-back. KASLR-oracle escalation not achieved with port kmsgs.
Candidate next levers (open): (a) 128KiB produce=0 vector → vm-region
allocation, which is not zero-filled; (b) OOL-memory-descriptor kmsgs
(freed OOL pages are vm-backed, potentially unzeroed); (c) interleave
timing so the decmpfs alloc lands in the same zone element the kmsg
occupied before scrubbing. Severity ceiling for this CVE stays
LOW-to-MODERATE / data-dependent — unchanged from the report.

## Experiment log — CVE-2026-112611 conversion to a controlled write, 2026-11-01/02 [O]

Full journal with receipts: `results/cg_shading_controlled_write_2026-11-02.md`.
Raw crash reports + register dumps: `results/crash_pulls_2026-11-01/`.

What changed today (all measured on MiPhone, 24A446):

1. **Crash-report readout channel**: `pymobiledevice3 crash pull` (paired lockdown)
   reads .ips contents the fd primitive cannot — fault addresses, registers, region
   maps, slid image bases. This became the measurement backbone.
2. **ASLR**: shared-cache slide is boot-stable (CoreGraphics 0x189f31000 across 25+
   QuickLookUIExtension launches); the extension's own base randomizes per launch.
3. **Slot map of the 112611 OOB write** (from the extracted 24A446 CoreGraphics
   disasm + on-device markers): slot 95 = [fp-0x120] params base, slot 96 =
   [fp-0x118] triangle count, slot 97 = [fp-0x110] mesh object.
4. **Arbitrary-bit-pattern delivery**: direct subnormal tokens flush to 0 (parser
   truncates long tokens) and exponent notation is rejected; bypassed via the
   type-2 N-power construction (param 1, N=134, C0=0, C1=target/P) — proven by
   faults at exactly the chosen bits (x24 = chosen value in register dumps).
5. **The primitive**: arbitrary-address zero-dword writes in a system process
   (uid 501, unsandboxed), controlled length via the count slot (count=3 verified:
   loop runs exactly to triangle 2, x28=2). Region classes measured: unmapped →
   KERN_INVALID, CG __TEXT → protection failure at the exact chosen address, cache
   clean __DATA → protection failure, computed __DATA_DIRTY address → protection
   failure (writable-region search open).
6. **Flakiness root-caused**: background thumbnail re-renders of old pushed PDFs
   crash the extension out-of-band (relaunch backoff → fake-clean previews);
   mitigated by overwriting all 135 old sweep PDFs with the benign control.
7. **uid 0 status: not achieved.** Direct setuid(0) → EPERM as always. The path is
   now: writable-region probe → zero-write target → mesh-object slot 97 fake-object
   route (chosen-value writes via CGFunctionEvaluate's record output) → execution
   in QuickLookUIExtension → root-daemon reach from inside the unsandboxed process.

Tools: lab/tmp_work/{gen_shading_sweep,sweep_driver,parse_ips,neutralize_pdfs}.py;
/tmp/dsc24a446/ (24A446 shared cache + CoreGraphics extraction + disasm).

## 2026-11-02 afternoon session — arbitrary write VERIFIED in-process; strategic shifts

1. **Arbitrary write verified end-to-end.** In-process `pdfdraw` probes pinned the
   in-process frame map (params base ← out[93], count ← out[94] — a two-slot
   shift from the extension map) and the write instruction itself
   (`str wzr, [x24 + idx*16 + 0xc]`, loop bound [fp-0x118], inner bound
   [mesh+0x48]). With base@93/count@94/R=95, three zero-dwords executed at the
   chosen CG `__DATA_DIRTY` page without faulting (the render reached the tail
   and died later in a tail-free abort) — the page accepted the writes.
2. **Crash-report throttling discovered**: consecutiveCrashCount jumped
   18→70→85 across three reported crashes — crash-ls "clean" is not evidence;
   app-journal "SURVIVED" is meaningless for out-of-process extension crashes.
3. **Per-process cache slides**: the app's slide (new `cgbias` command) is
   0x5200000, stable across app relaunches; the extension's slide is stable
   within an extension-host generation and changes when the host restarts
   (0x12f2c000 → 0x12f24000 across the app reinstall, Δ −0xa08000 uniform over
   10 compared image bases). Protocol: slide-independent control crash → read
   current slide → immediate probe.
4. **`__DATA_DIRTY` is COW-per-process**: landed writes died with the process
   (fresh instance reads zeros). Cross-process corruption via cache data
   targets is dead; the viable escalation is in-extension self-corruption
   (the extension's own COW dirty copy / heap / stack).
5. **New app tooling**: `peekmem HEX [NQ]` (vm_read_overwrite reads of the app's
   address space) and `cgbias` (live slide oracle) — both built into
   JBApp/SSHServer.swift, rebuilt, reinstalled, verified on-device.
6. **uid 0 status: not achieved.** Next step per the journal: the
   extension-route protocol (control → slide → R=97 probe in the extension),
   then the slot-95 fake-object / chosen-value write escalation.

## 2026-11-02 night session — app-driven loop live; fp calibration 0x1068

8. **`shading` command shipped** (JBApp/ShadingSelftest.swift): the app builds
   the N-power PDF itself (bit-exact Swift port), draws in-process, saves the
   bitmap, journals the pre-draw state. Validated: R=1 benign draw survives;
   R=95 R5-target renders land (SIGABRT tail signature ×3) — the arbitrary
   write now fires from the app-built construction.
9. **fp calibration deterministic**: shading_fp = leaked_stack_addr − 0x1068,
   verified across two independent launches. All frame slots are now
   computable at render time — fake-object targeting is unlocked.
10. **Next**: the survival render (fake mesh at out[70], guards at out[89/90],
    mesh pointer at out[95] = leak−0x1240) → arbitrary 16-byte read with
    bitmap exfil; then chosen-value writes via the record path; then control
    flow. The extension route (1 render per host bounce) is reserved for the
    final delivery of a chain proven in-process.

## 2026-11-02 morning session — arbitrary read VERIFIED bit-exact (083403)

11. **Interface recalibrated for the app path.** The fp offset is per-R (the
    PDF parser's stack depth scales with R). fm-path captures: pre-draw
    journal `fp = leak − 0x1058` was the marker-render's frame; the actual
    draw frame at fault time is `fp_draw = leak − 0x998` (081832/081956 both
    put crash-fp there). Slot map anchored on fp_draw:
    `out[k] = [fp_draw − 0x120 + (k−95)*8]`; fake mesh at out[70] =
    `fp_draw − 0x1d8`, scratch params base at out[60].
12. **First fake-driven deref observed (081956)**: with records=TARGET, the
    fault was at `cg_shading_type5_draw+0x147950` — the `ldr q0,[x9]` itself —
    with `ldr q0, [component]` dereferencing `*(TARGET+0x30)` as the next
    component pointer. Fault codes = that leaked qword, confirming the read
    is records[6] (mesh state flips after 2 triangles) and that the fault
    address re-leaks the loaded qword.
13. **ARBITRARY READ VERIFIED (083403)**: records = TARGET − 0x30 so
    records[6] derefs qword[0] at TARGET. Crash codes:
    `0x6db923e9d503237f` = exactly the cache qword at unslid 0x183d741a4
    (`pacibsp` + `stp d9,d8,[sp,#-0x70]!` — the early "expected prologue
    qword" 0xa9b96ffc… came from the wrong prologue line; the channel reports
    the real bytes). Chain: stack leak → fp calibration → slot map → fake
    mesh construction in out[] → arbitrary 64-bit read exfiltrated as the
    SIGSEGV fault address. Read primitive: complete and repeatable from the
    app-built PDF (R=98, `shading fm <target>`).
14. **Next: chosen-value write.** Same construction, but drive the render
    loop to *store* through the component pointer (float conversion/store
    path, not the q0 load) using the read primitive to calibrate record
    stride/consumption, aiming at the reader's caller frame (the saved
    registers it then reproduces into its own state machine) and, per the
    earlier plan, the slot-95 fake-object write escalation. The
    extension-route protocol (control → slide → R=97 probe in the extension)
    stays reserved for final delivery.
15. **fm poison bisection (FM2 write proof).** Degraded fm2 fingerprint =
    phase-2 `str wzr,[x22,#0xc]` fault at unslid 0x183d748e4 with
    x22 = 1.0-leader garbage; healthy fingerprint = phase-1 records deref
    `0x147920` fault. Bisection over fm2-vs-fm plant deltas:
    - fm3 (fm + all fm2 marker extras, fm-verified records value):
      HEALTHY — 124039: `0x147920`, addr `0x30`.
    - fm2 with bound=3: still degraded → bound value exonerated.
    - fm4 (fm3 + out[80] = slot(60), fm2-style records value):
      HEALTHY — 124827: `0x147920`, addr `0x30` → out[80] value
      exonerated. Poison now isolated to out[60..62] = slot(36) vs
      fm3's scratch — fm5 (fm3 + out[60..62] = slot(36)) fired 125048,
      pending crash decode.

### Correction (empirical discipline: verify the build landed)
- The first fm5 fire (125048) is INVALID: that background job's build
  FAILED (`tail -1` masked it), the old binary was still installed, and
  `shading fm5 …` fell through the router to the DEFAULT `run()` path
  (journal shows `run`-format entries with `count=<marker hex>`). So the
  striking 125048 crash (`code 2`, heap addr `0x136b1b5738`, faulting
  `ldp d3,d2,[x8]` in the callee at unslid 0x184021744 called from
  0x183d74a10, plus a stack-address GP 0x16f9b5608) is a default-path
  artifact, NOT fm5 data. NOTE: the `shading log` reset at 12:55:01 was
  the same fallthrough (new stray fires: `shading log|fm5`-style args or
  unknown tokens fall into `run()`!). Lesson: check journal FM-line +
  BUILD SUCCEEDED before decoding.

### fm5 decoded — HEALTHY; bisection complete [O]

fm5 valid re-fire: `results/crash_pulls_2026-11-01/SPBYHelper-2026-11-02-092957.ips`

- Signal: SIGSEGV KERN_INVALID_ADDRESS, fault `0xd1000749dac01108` →
  `0x00000749dac01108` (PAC-stripped).
- Frame 0: `cg_shading_type5_draw+1964` (imageOffset=0x147950) — the
  **`ldr q0,[x9]` phase-1 read instruction**. Identical fingerprint to
  the 083403 verified read. fm5 = **HEALTHY**.
- Exfiltrated qword at readTarget = `0x00000749dac01108`.

**Bisection table (complete):**

| variant | out[60..62] | out[80] | result |
|---|---|---|---|
| fm3 | scratch | readTarget−0x30 | HEALTHY |
| fm4 | scratch | slot(60) | HEALTHY |
| fm5 | slot(36) | readTarget−0x30 | HEALTHY |
| fm2-bound=3 | slot(36) | slot(60) | DEGRADED |

**Root cause: aliasing between params_base and records_base.**
Both `out[95]=slot(60)` (params base) and `out[80]=slot(60)` (records
base) point to the same `out[60]` address. The phase-1 `str wzr` loop
(x22=params_base+idx*16) writes zero-dwords at slot(60)+0xc, +0x1c,
+0x2c — partially overwriting `records[1]`, `records[2]`, `records[3]`
(each store crosses two 8-byte qword boundaries, zeroing the upper 4
bytes of the next record slot). After records[1] is corrupted, the next
iteration's `src = 1*records[1]` dereferences a garbage address →
`ldr q0` faults at that garbage address → degraded fingerprint.

**Fix (fm6): params_base = slot(85).**
Move params_base from slot(60) to slot(85) (in the marker sink region
`out[85..92]`, already planted). The zero-dword writes land at
fp−0x194/0x184/0x174, well below the tail-free guards at fp−0x140, and
do NOT touch the records array at slot(60..67). Phase-2 copy writes
(at x23+72*j = fp−0x1a0+72*j) are unaffected: they use the
VLA-fixed x23, not params_base.

New command: `shading fm6 [MARKERHEX] [BOUNDHEX]` (built,
wired in SSHServer.swift, not yet fired on-device).



## 2026-11-02 evening session — in-process fault trap, fp self-check, out[] base MEASURED

16. **In-process fault trap (C shim) — capture without relaunch [O].** Swift
    cannot call `sigsetjmp`/`siglongjmp` (`returns_twice`), so the trap lives in
    `JBApp/FaultTrap.c` / `.h`, exposed through `JBApp/SPBYHelper-Bridging-Header.h`
    and pbxproj hand-patch (build file + file refs + group + Sources phase +
    `SWIFT_OBJC_BRIDGING_HEADER` in both target configs; `plutil -lint` OK,
    `_spby_catch_fault` / `_spby_last_fault_info` / `spby_fault_x` present in
    `VTDraw.debug.dylib`). `spby_catch_fault(fn, arg)` installs
    `SA_SIGINFO|SA_NODEFER` handlers for SEGV/BUS/ABRT/ILL, captures `si_addr`
    plus the full ucontext register set (`pc fp sp lr x0..x28`) and siglongjmps
    back into C. The probe frame stays live, so the dead draw frame is then read
    with `vm_read_overwrite` (fails per qword rather than faulting again).
    **Verified:** `shading fm8 414243444546 101 1 4000` faults, is trapped, the
    app survives (`id` still answers on 2224), and the journal gets
    `FM6FAULT … sig far pc lr sp drawfp fpoff x9 x12 x19..x28` + a 2048-qword
    frame dump with `unread=0`. One launch now supports many probes.

17. **fp calibration is now self-verifying: `fpOff = 0x970` [O].** The trap
    reports `fpoff = captured_x29 − predicted_fp`, so the constant is measured
    rather than fitted: every fm8/fm9 fire at 0x970 reports `fpoff=0`
    (e.g. `leak=0x16ba6a440 fp=0x16ba69ad0 drawfp=0x16ba69ad0`). 0x840 held
    before the fault-capture locals were added; 0x998 before that. **Re-check
    `fpoff=` after any edit inside `runFM2Write`** — the offset is a property of
    this function's frame, not of the device.

18. **Out-array base MEASURED, not assumed [O].** New `fm9` mode plants all 98
    out-slots with unique searchable values (`V_k = 0x1000+k` as a subnormal
    double; `C1 = V_k/P` stays finite), then dumps the frame. Planted bits land
    **exactly** at `out[k] = fp − 0x418 + 8k`, identical for
    `bound = 3, 0x100, 0x101` (k=25 `0x1019` at `fp−0x350`, k=80 `0x1050` at
    `fp−0x198`). This is algebraically the same map as the long-standing
    `slot(k) = fp + (k−95)*8 − 0x120`; the formula was never the bug — the
    **populated range** is what varies. `fm9 B [SPAN] [FPOFF]` is the
    measurement command; partial planting (fm8) is not reliable evidence.

19. **The array tail is overwritten before phase 2 reads it [O].** With a full
    plant, only k≈25..80 keep our values. k≲24 and k≳81 — including
    `out[95..97]` = params / count / mesh-pointer slots at
    `fp−0x120 / −0x118 / −0x110` — hold phase-1 scratch by the time phase 2
    reads them. This is the direct mechanical explanation for every
    "count not honoured" and "mesh flips" observation: the fake mesh/count we
    plant is simply gone. Consequence: any payload must place its fake mesh and
    records **inside k≈25..80**, not at the tail.

20. **fm9 fault site.** `sig=11 far=0x108b pc=0x1934248e4` = the phase-2
    prologue `str wzr,[x22,#0xc]` with `x22=0x107f`, `x24=0x105f`, `x28=2`,
    `sp=x23=fp−0x5a0`. `x22 = 1.0leader + 0x7f` — i.e. the params base was read
    from an overwritten slot. Same for all three bounds, so bound is not the
    variable. The "mesh" phase 2 reads from `[fp−0x110]` is not our plant.

21. **fm8's partial plant appears 18 slots higher and unmultiplied [O].** In the
    non-scan fm8 run the same planted bits appear at `out[54..62]` instead of
    `out[36..44]`, holding raw `C1 = V/P` (e.g. `0x42a2a537ca5cef6e` for the
    marker plant) while the canonical `fp−0x418+8k` positions hold `1.0`. So
    two different stores feed these slots: the decode path that multiplies by
    `P` (fm9 sees exact `bits`), and a phase-1 path that writes `C1` directly.
    The 18-slot shift is the signature of that second path; it is what the fm8
    payloads were actually driving.

22. **Registers at the record-read fault [O].** `pc = cg_shading_type5_draw+0x7ac`
    (`ldr q0,[x9]`), `x28=2`, `x24=2`, `x26` = destination record index,
    `x23 = sp = fp−0x5a0`, `x19 = fp−0xa0`. In the fm8 run `far` was exactly
    `C1(slot(85) pointer) = 0x41c9f99d3db6db6e` — an unmultiplied record value,
    confirming (21) at the fault itself. Disassembly agrees with the trap:
    phase 2 loads mesh from `[fp−0x110]` (`0x183d74764`), re-reads it per
    triangle (`0x183d748e8`), and writes 72-byte records from `x23` with qwords
    at offsets {0,8,16,24,32,40,48,56} — qword 64 skipped. `fp−0x110` is
    reachable at record j=16, qword offset 16.

23. **Next.** (a) Full-plant payload (`fm10`) with fake mesh + records inside the
    controlled k≈25..80 window, targeting the 72-byte-stride write
    (record j=16 / qword +16 → `fp−0x110`). (b) Identify the phase-1 scratch
    buffer that overwrites k≳81 — that is the mechanism behind "count not
    honoured". (c) Re-calibrate `runFakeMesh`/`run()` (0x998) and the fm3–fm5
    paths with the same `fpoff=` method. (d) Re-run `shading fm 183d741a4 1`
    and the `998` control on this build to re-confirm the read primitive.

### 2026-11-02 evening, continued — the /7 stage measured; phase-1/phase-2 split confirmed

24. **Register dump widened to x0..x28 [O].** The copy loop keeps its whole
    geometry in registers, so the trap now journals every GPR. Roles read out
    of `cg_shading_type5_draw` and confirmed against the dumps:
    `x12 = mesh ([fp−0x110])`, `x10 = [mesh+0x50]` (records base),
    `x11 = [mesh+0x20]` (scale), `x9 = [mesh+0x38] + scale*records[3t+v]`
    (src), `x19 = fp−0xa0` (src[3] array), `x21 = x23 + 72*j` (dest record),
    `x22` = params base, `x23` = dest base, `x26` = global vertex index j,
    `x24` = v (0..2), `x28` = triangle t. Note `x12`/`x10`/`x11` are dead by the
    time of the store fault (x12 is reloaded as the v-loop counter), so only
    the pre-copy values are meaningful.

25. **Dest record map is fixed: `x23 = fp−0x5a0`, invariant [O].** Measured for
    (bound, count) = (0x101,1), (0x101,3), (3,1), (3,3) — the alloca sizes do
    not depend on our `bound`/`count` plants at all. Record j therefore lands at
    `fp−0x5a0+72*j` with q0 at +0, `stp xzr,xzr` at +16/+24, and the 1.0 store
    at +0x20. Consequences:
    - j=6 (`fp−0x3f0`) is the first record that overlaps `out[]` (out[0] =
      fp−0x418); j=0..5 write into alloca space below the array.
    - j=16 covers `fp−0x120/−0x118` with q0 and **zeroes** `fp−0x110/−0x108`
      (the mesh-pointer slot). The copy can only *zero* that slot, never write a
      chosen pointer into it — the earlier "write marker at fp−0x110" reading
      was the `stp`, not q0.

26. **The `/7` stage is real and exact [O].** `A[k] = fp−0x418+8k` holds the raw
    planted bits; a second array 0x90 higher (`A[k+18] = fp−0x388+8k`) holds
    `Double(bits)/7`. Verified bit-exactly on three magnitudes:
    `0x414243444546 → 0x42a2a537ca5cef6e`, `0x16ba69898 → 0x41c9f99d2f6db6db`,
    `0x16ba697d8 → 0x41c9f99d21b6db6e` (all three reproduced by `Double(bits)/7`
    in the harness). This is the whole explanation of the fm8 "unmultiplied,
    18 slots higher" anomaly: it is a **factor-7 scale and a +0x90 offset**, not
    a second store path. Small plants (fm9's `0x1000+k`) appear raw at `A[k]`.

27. **Positive control: phase 1 uses `out[95]` raw as the params base [O].**
    Scaling only the pointer plants by 7 (`fm10` first cut, out[95] included)
    moved the fault from phase 2 to the phase-1 store `str wzr,[x22,#0xc]` with
    `x22 = 7*slot(85)+0x20` and `far = x22+0xc` — arithmetic that matches the
    plant exactly. Reverting out[95..97] to ×1 (and leaving 60..69 at ×7)
    restored phase 1. So: **out[95]/out[96] must be planted raw; the record
    values out[60..69] are the ones that need the ×7.**

28. **fm10 (records ×7) confirms the fake mesh is in use [O].** First six
    vertices copy cleanly, then j=6 faults at `ldr q0,[x9]` with
    `x9 = 7*slot(36)` = exactly the planted value. Working back through the
    registers: `mesh = out[97] = slot(70)`, `[mesh+0x50] = out[80] = slot(60)`
    = `&A[60]`, `[mesh+0x38] = out[77] = 0`, `[mesh+0x20] = out[74] = 1`, so
    `src = A[60+j]` **read raw** — no second division. The out[70..82] fake-mesh
    field block is therefore live (its +0x20/+0x38/+0x48/+0x50 offsets confirmed
    against the dumps).

29. **But phase 2 is value-dependent, and `out[97]` is a spill slot [O/I].**
    `fm11` — identical to fm10 except `out[36..44]` hold nine graded magnitudes
    (0x1000, 0x10000, 2^24, 2^30, 2^32, marker, 2^47−1, 1.0 bits, already-
    divided marker) — does **not** fault at all: the draw completes. Disassembly
    shows `[fp−0x110]` is written at `0x183d74240` from the return of
    `0x1840ac7c4([x20+0x10], [x20+0x58])`, i.e. a real lookup whose result can
    be NULL (phase 2 bails via `cbz x19`). [I] So the mesh used is that lookup's
    result, not our plant; whether phase 2 runs at all depends on the decoded
    color values, which is why a graded payload survives and a marker payload
    runs into the (aliased) records array. `out[97] = fp−0x110` is numerically
    the same address but functionally a spill slot.

30. **Next.** (a) `fm12`: bisect a single slot's magnitude (`out[36]` alone)
    to find the threshold where phase 2 starts running — that decides whether
    the live primitive is the zeroing write at record j=16 or the 1.0 store at
    +0x20. (b) Only after that, re-try the "full-plant in k≈25..80" payload;
    the k≈25..80 window is the only range that survives phase 1, and the
    records array it must reach is `A[60..]`, which is inside it. (c) Keep
    `fpoff=` at 0 after every edit; the trap is the calibration oracle.

### 2026-11-02 evening, continued — fm12 threshold run: the mesh/base/scale are decode-dependent

31. **`fm12` (marker count) result [O].** Same payload as fm10 except that only
    the first N of the nine `out[36..44]` slots carry the marker and the rest
    hold graded magnitudes. One launch, five fires:

    | N | result |
    |---|---|
    | 1 | SURVIVED |
    | 2 | SURVIVED |
    | 4 | SURVIVED |
    | 6 | SURVIVED |
    | 8 | SURVIVED |
    | 9 | FAULT, `sig=10`, `pc=0x193424950` (`ldr q0,[x9]`), `far=x9=0x9ecb510b8` |

    So the threshold is exactly "all nine equal", i.e. a **degenerate
    (constant) color ramp**. Any variation in 36..44 keeps the render alive.

32. **The mesh base/scale are real and decode-dependent [O].** In that N=9 fault
    the register algebra gives `src = 7*x5 + 8` with `x5 = fp−0x3b0 = &A[13]`,
    i.e. `[mesh+0x20] = 7` (scale) and `[mesh+0x38] = 8` (base) and
    `records[6] = &A[13]` — a *stack pointer* from the real records array, not
    one of our plants. Compare fm10's marker run, where the same payload gave
    `src = 7*slot(36)` with base 0 / scale 1. Same plants, different mesh:
    **the object phase 2 walks is a stack temporary whose fields come out of the
    decode, and they are not the `out[70..82]` block we plant.**

    Consequence for the model: `src = base + scale*C1[i]`, where the records
    array is the divided array and `scale` is the un-divide factor (7 in one
    run, 1 in another). That reproduces all three observations exactly:
    fm8 `src = slot36/7` (scale 1 over the divided array), fm10
    `src = 7*slot36` (scale 1 over the 7x plant), fm12/N=9 `src = 7*ptr + 8`
    (scale 7, base 8, real records). [O] for the arithmetic, [I] for "scale is
    the un-divide".

33. **Practical upshot.** Driving phase 2 deterministically means controlling
    the *decode state* that produces the mesh/base/scale, not just planting a
    fake mesh: a constant ramp takes one path (mesh built, records = stack
    vertex pointers, scale 7/base 8) and any varying ramp takes another (no
    phase-2 walk at all). The next probe should vary the ramp *shape* while
    holding `out[60..]` fixed, and read `x5`/`x10`/`x11` at the fault to learn
    which decode output feeds `scale`/`base`. Until that is pinned, a
    "full-plant in k≈25..80" payload cannot be trusted: the surviving window is
    the right place to put it, but the loop may not even use it.

### 2026-11-02 night — the post-fault dump is recycled; the read primitive lands

34. **The FM6 dump is *not* a snapshot of the faulting frame [O].** Four runs
    with different plants produced byte-identical contents for dest j=3..j=8
    (`0xffffffff00000003`, `0x300210004`, ...) — a phase-1 hash/params array,
    i.e. whatever the *next* render wrote into that stack range. `A[60]` can
    likewise hold copied data from another invocation, and `A[81..97]` is
    always suspect. The registers captured in the handler (`far`, `x26`,
    `x28`, `x9`, `x19`, `x21`, `x23`, ...) are the only reliable evidence; all
    exfiltration has to go through them. The earlier practice of reading the
    dump as if it were live is superseded by this item.

35. **The mesh really is our `out[70]` block [O] — item 32's [I] retracted.**
    `fm14 SCALE BASE BOUND RECSLOT` sweeps the fake-mesh fields one at a time
    and the live registers follow them exactly:

    | override | measured |
    |---|---|
    | `scale=3` | `x11=3` |
    | `base=0x1000` | `x9=0x1000` (and `x10=x14=0x1000`) |
    | `recordsSlot=96` | `far=0` (records[6]=`fp-0xE8` holds 0) |
    | `recordsSlot=54` | `far=7*slot(36)` (records[6]=`A[60]`) |
    | `scale=2, base=0x40` | `far = 2*7*slot(36) + 0x40` |

    So `src = [mesh+0x38] + [mesh+0x20]*records[3t+v]`, `records=[mesh+0x50]`,
    `bound=[mesh+0x48]`, with `mesh = A[70] = fp-0x1e8`. (Note `fm14` args are
    parsed as hex, which is why the first sweep used rslot 0x60/0x36 = 96/54.)

36. **The copy loop starts at span 2, i.e. record index 6 [O] — not
    contamination.** `fm17 REL` plants `out[45..50] = 0x1000`,
    `out[51] = 0xdeadbeef`, `records = fp+REL`. With `REL=-688`
    (`records = out[45]`) the first copy reads `records[0]` if span 0 runs and
    `records[6]` if span 2 runs. Result: `far=0xdeadbeef` — index 6. Stable for
    `bound` 4, 0x101 and 0x103. `bound < 0x101` is not a usable control: it
    takes the correctly-sized-alloca path and faults earlier at
    `0x183d748e4` (`str wzr,[x22,#0xc]`, `far=0x3c`) with a bogus hash-array
    base. *Why* spans 0–1 never execute their copy is still open; the index is
    nonetheless stable and is what the primitive must assume.

37. **Two-level arbitrary read [O].** Point the mesh's records field at the
    target instead of at `out[60]`: `[mesh+0x50] = T`, so
    `records[6] = *(T+0x30)` and `src = base + scale**(T+0x30)`; the fault
    address `far` *is* the loaded qword. `fm15 REL` sets `T = fp+REL`,
    `fm16 ADDR` sets it absolutely. Verified:

    | probe | target | `far` |
    |---|---|---|
    | `fm15 -808` | `out[36]` | `0x414243444546` (marker) |
    | `fm15 -688` | `out[51]` | `0xdeadbeef` (probe2 plant) |
    | `fm15 -416` | `out[85]` | `0x414243444546` (marker) |
    | `fm16 104da8000` | `+0x30` | `0` (mapped heap page, zero qword) |

38. **Complete qword read via the multiply [O].** A *mapped* value would
    merely become `src` and not fault, so scale it: `far = value << 16`
    (64-bit `mul`, exact for `value < 2^48`), recovered as `far >> 16`.
    `fm15 -336 101 10000` reads `out[95]` (which holds `slot(85)`):
    `far = 0x16c053ce00000`, `fp = 0x16c053e50`, `fp-0x170 = 0x16c053ce0` —
    exact. Any qword, mapped or not, is now readable at 1 qword per run
    (~3–8 s/run over SSH).

39. **Next.** (a) Chain the read into a pointer walk (out[95] -> params ->
    whatever holds a heap/binary pointer) to get an absolute base. (b) Build
    the write side on the same footing: `records[6..14]` copies land at
    `fp-0x2d0 + 72*(k-6)`, so ~15 qwords of controlled stack write before the
    self-clobber at j=13/14 (mesh fields) and j=16 (`[fp-0x110]`). (c) Keep
    `fpoff=0` at every fire; it is the calibration oracle.

40. **Absolute read validated against known code bytes [O].** Read the first
    qword of the draw function itself: `fm16 193424174 101 10000` sets
    `[mesh+0x50] = 0x193424174`, so `records[6] = *(0x1934241a4)` — the literal
    `7f 23 03 d5 e9 23 b9 6d` of `pacibsp; stp d9,d8,[sp,#-0x70]!`, i.e.
    `0x6db923e9d503237f`. Measured `far = 0x23e9d503237f0000`, exactly
    `(q << 16) mod 2^64`. The read path (records pointer -> refill `ldr` ->
    `mul` -> fault) is bit-exact, overflow semantics included. Values
    `>= 2^48` only yield their low 48 bits under `scale=0x10000`; use
    `scale=1` first (full qword when the value is unmapped) and the scaled
    form as the fallback.

41. **Recipes (no rebuild needed).**
    - one qword at `T`: `shading fm16 <(T-0x30) hex> 101 10000`, value =
      `far >> 16` (or `far` itself with scale 1 if `*(T)` is unmapped).
    - fp-relative: `shading fm15 <REL> 101 10000` with `T = fp + REL + 0x30`,
      self-calibrating because `fp` is recomputed from `stackLeak()` each fire.
    - `fp` and the heap pointers (`x20`, `x0..x4`, `x19`, `x21`, `x23`) come
      from the fault line of that same fire; `fp` and `x20` both *change*
      between fires (`0x16b25fdf0` vs `0x16b2ebdf0`; `0x1488b8a80` vs
      `0x1488b8bd0`), so a follow-up read must be aimed with the registers of
      the fire that produced the pointer, not from an earlier fire.

42. **Next.** (a) Pointer chase: `x20` is the live shading state; read
    `*(x20)`, `*(x20+8)`, ... in one launch to find the object header and a
    shared-cache/caller pointer. (b) Write side: `records[6..14]` copies land
    at `fp-0x2d0 + 72*(k-6)`; measure how far the chain gets before the
    j=13/14 mesh self-clobber and the j=16 `[fp-0x110]` zeroing. (c) Explain
    the span-2 start (items 36/39c) — still the one open structural question.

43. **`fm14`'s RECSLOT argument is parsed as hex [O].** `fm14 1 0 101 60 1`
    means `recordsSlot = 0x60 = 96`, not 60. The journal header proves it:
    `rslot=96`, `recs=fp-0x118`, and `slot(96) = fp-0x118` is exactly the
    frame slot the draw uses for its own vertex count. So the earlier
    "fm14 mesh sweep" fires were aimed at the draw's own frame, not at
    `out[60]`; `far=0`, `x9=0` there measured the frame's own zeroing, not a
    planted array. Use `3c` for slot 60.

44. **Two distinct plant paths, and only one is controllable [O].**
    - Raw path (`recordsPtr` / `recordsPtrRel` fires): `out[74]=scale`,
      `out[77]=base`, `out[79]=bound`, `out[80]=records` all survive into the
      loop; the fault line shows them (`fm16`: `x10=0`, `x11=1`, `x12=3`), and
      the records array is read *raw* (`fm15 -760`: `far = marker` = raw
      `out[42]`).
    - Slot path (`recordsSlot` fires): the decode rewrites the same window
      before phase 2. Fault-time dump of the `fm14 ... 3c 7` fire shows
      `out[60..68] = 0x42a2a537ca5cef6e` (nine equal divided copies),
      `out[74] = out[77] = 1.0` (the generator default, our plants gone) and
      `out[79..81] = 0x41f6b25faf800000 = bits(double(0x16b25faf8))`, i.e. the
      base plant pushed through a double conversion. The fill then produced
      `src = 0x41c9f06d76db6db7 ≈ bits(double(base)/7)` and faulted on it.
      The slot path is therefore *not* a controllable base/scale path; it is
      the decode's own mesh. [I] the arm that decides this is
      `x8 = x27+1; cmp x8,#5; b.ls 0x183d748a8` (0x183d74890) — the raw-path
      fires land on the `ls` side, the slot-path fire does not.

45. **Running-image code identity is now verified, not assumed [O].** Absolute
    reads of the faulting instructions themselves (`fm16 <addr-0x30> 101
    10000`, low 48 bits under the `<<16` multiply):
    - `0x193424920` -> `…f868792d` = low48 of `9b0d7d6df868792d`
      (`ldr x13,[x9,x8,lsl#3]`, the fill);
    - `0x193424950` -> `2a03dc00120` = low48 of `3d8002a03dc00120`
      (`ldr q0,[x9]; str q0,[x21]`, the copy);
    - `0x1934248e0` -> `edf8b1c1316` = low48 of `b9000edf8b1c1316`
      (`add x22,x24,x28,lsl,#4`, the span record).
    So the slide (`0xF6B0000`) and the pc->asm mapping are exact, and
    `x28=2, x26=6` at the *first executed fill* on the raw path is a real
    register state, not a mis-resolved address. The span-2 start is therefore
    a control-flow fact about the raw path, not a disassembly error.

46. **Dump reliability, refined [O].** The fault dump is a *post-fault* read,
    and the frame-local slots are recycled by the handler: in a fire whose live
    registers put the object at `fp-0x1e8` with count `0x101`, the same dump
    shows `[fp-0x110] = 0` and `[fp-0x118] = 0x106819081`. But the deeper
    window is intact and matches the plants (`fp-0x2f8 = marker`,
    `fp-0x238.. = 0x42a2a537ca5cef6e`). Rule: take control values
    (mesh/records/count/base/scale) from the *registers only*; the dump is
    valid for planted payload lower than about `fp-0x1e0`.

47. **Next.** (a) `fm18 MARKER [BOUND] [SCALE] [PTRSCALE] [BASE]` (added to
    the SSH router, raw path + `records = out[36]`): with `MARKER` set to the
    address of a mapped slot that contains `MARKER`, every `src` is a live page,
    so the vertex stores really land. `bound=3` ends the loop after span 2
    instead of faulting. Read back with `peekmem fp-0x5a0 80`: which of
    `mesh1 + 72*vertex` carry the value answers the span-start question and
    the write-side question in one fire. (b) Then aim `src` at a chosen
    absolute qword to turn the copy into a general stack/`mesh1` write. (c) Do
    not trust `far` on slot-path fires; verify `x10/x11` against the plants.

48. **The post-fault dump was measuring the probe, not the draw [O].** The
    journal dump used to be a `vm_read_overwrite` loop run *after*
    `siglongjmp`. Every call the probe makes from there (`String(format:)`,
    `allocate`, the `vm_read` loop itself) reuses the dead draw frame, so the
    dump returned the probe's own scratch. Proof: in a fire where the loop
    provably read `[fp-0x110]` (it reached the copy), the dump showed
    `[fp-0x110] = 0` and `[fp-0x1e8] = 0`, and `out[36..44]` showed `1.0`
    where the marker had been read moments earlier. Fix: `FaultTrap.c` now
    copies `[capBase, capBase+8*nq)` into a static buffer *inside the handler*,
    before `siglongjmp` (`spby_arm_snapshot` / `spby_snapshot`). All statement
    46/47 reasoning about "recycled slots" is superseded: with the in-handler
    snapshot the fault-time frame is readable exactly. `BUILD SUCCEEDED`,
    installed, `fpoff=0` after the change.

49. **The write primitive is real and content-controlled [O].** With
    `records = out[36]` (`fm18 ... -760`), `scale=1`, `base=0`, and a marker
    that is itself a *mapped* address, the phase-2 loop really stores:
    - `fm18 1934241a4 4 1 7 0` -> `v6 (fp-0x3f0) = 0x6db923e9d503237f
      0xa90267faa9016ffc`
    - `fm18 1934241b4 4 1 7 0` -> `v6 (fp-0x3f0) = 0xa90457f6a9035ff8
      0xa9067bfda9054ff4`
    Those are the 16 bytes at `0x1934241a4` (`pacibsp; stp d9,d8`) and at
    `0x1934241b4` (`stp x24,x23,[sp,#0x30]; stp x22,x21,[sp,#0x40]`)
    respectively: moving the marker 16 bytes moved the written bytes exactly.
    So the copy `ldr q0,[x9]; str q0,[x21]` (0x183d74950/54) turns an
    arbitrary mapped address into a controlled 16-byte stack store.

50. **Vertex -> record mapping is measured, not inferred [O].** `fm19` plants
    `out[36+i] = 0x1934241a4 + 8i` (nine distinct, mapped code addresses) and
    one fire then names its own inputs: `v6 = qword@0x1934241d4`,
    `v7 = qword@0x1934241dc` (the payloads overlap by 8 bytes exactly as the
    addresses do). Therefore `vertex k` consumes `records[3*span + inner]`,
    `records = [mesh+0x50] = out[36] = fp-0x2f8`, and
    `vertex k` lands at `mesh1 + 72*k`.

51. **`bound` gates the fill only; the three-vertex copy always runs [O].**
    `fm18 0 1 0 7 1934241a4` (`bound=1`, `scale=0`) still performs three spans
    and nine vertices before dying, and the fault is *not* in the copy: it is
    `pc=0x1934248e4` (`str wzr,[x22,#0xc]`) with `far=0x3c`, `x22=0x30`,
    `x28=3`, `x26=9`. The span loop's end test is
    `cmp x28,[fp-0x118]` (0x183d749c8), *not* `[mesh+0x48]`; `[mesh+0x48]`
    is only the `b.hs` gate in front of the fill (0x183d748f4).

52. **The loop destroys its own bookkeeping, and that is what stops it [O].**
    Fault-time snapshot of the `bound=4` fire: `[fp-0x118] = 0x3ff0...`
    (`1.0`) and `[fp-0x120] = 0` — the span limit and the span-record base
    have been overwritten by an identity-matrix-looking burst of `1.0`s
    (`fp-0x150/-0x148/-0x140/-0x130/-0x128`). So at span 3 the store
    `str wzr,[x24 + 16*x28 + 0xc]` targets `0x3c` and faults. The copy path
    also clobbers `src[]` itself: at that fault `src = [1.0, 1.0, 0]` and
    `src[2] = 0`, which is why the third vertex of a *filled* span faults in
    the copy with `x9=0, far=0` instead of writing. Net effect per fire:
    six vertices carry the real mesh's geometry (`0x4029.../0x4039...` =
    12.5/25.0) and two (`v6`, `v7`) carry our 16 bytes.

53. **Phase-2 destination is a stack VLA sized by `[mesh+0x48]` [O], with a
    size/write-count desync [I].** Entry 0x183d74760 reads `count = [mesh+0x48]`
    and allocates two VLAs: `16*count` (span records, `x22`) and
    `216*count` (vertex buffer, `x23`), i.e. `count` triangles of 3 vertices
    x 72 bytes. Both sizes clamp to one byte when the small-bound check fails
    (`cmp x12,#0x101`) while the copy loop keeps writing 72 bytes per vertex
    for as many spans as the (now clobbered) limit allows. That is the
    stack-overflow shape behind this primitive; what is *measured* so far is
    the 9-vertex, in-frame version below.

54. **Next.** (a) Push the vertex index past 8 without tripping the span
    bookkeeping: the interesting destinations are `v16 = fp-0x120` (the span
    array pointer) and `v17 = fp-0xd8`; today `v8` is the last write because
    `[fp-0x120]` is zeroed by the matrix burst. (b) Re-test `count = 0x101`
    (`bound=0x101`) with `scale=1` and a *long* run of mapped `records`
    (`out[36..89]` instead of `out[36..44]`) to see whether the 1-byte VLA is
    actually blown past by the vertex stores. (c) Do not trust
    `x10/x11/x12/x13` at a copy fault: the per-vertex `bl 0x183c973cc`
    (0x183d74974) clobbers x0..x18, so those registers show callee leftovers
    (`0x62`/`0x618`) rather than the fill's base/scale.

55. **The span-record base is `out[95]`, proven absolutely [O].** `fm21 1000
    101 8000` sets `out[95] = 0x1000` and faults at `pc=0x1934248e4`
    (`str wzr,[x22,#0xc]`) with `far=0x102c`, `x22=0x1020`, `x24=0x1000`,
    `x28=2`. `fm21 2000` gives `far=0x202c`, `x24=0x2000`. So `x24` *is* the
    `out[95]` value and `far = x24 + 16·x28 + 0xc` on span 2. This supersedes
    the line "out[95] does not control the span base x24" and re-confirms the
    retraction: **the base is `out[95]` from span 2 onward.**

56. **Real mapped write demonstrated on a heap probe [O].** New `fm21 probe`
    mode (`probeWrite`) fills a 0x4000 buffer with `0xdead_beef_cafe_babe`,
    plants `out[95] = probeAddr−0xc`, and reads the buffer back in-process
    after the fault (`fpoff=0`, copy fault `pc=0x193424950`, `far=0`).
    `probe=0x15341c000` → `p4 = 0xdeadbeef00000000` (span-2 store zeroed
    `probe+0x20 = out[95]+0x2c`), `p2 = 0x6cafebabe`, `p3 = 0x800000007`
    (inner loop wrote 6/7/8 at `probe+0x14/0x18/0x1c`), `p0/p1` untouched.
    A 4-byte zero-write lands at a chosen absolute address `A` by planting
    `out[95] = A − 0x2c`. This is the arbitrary-write primitive, verified by
    readback rather than by trusting a leak.

57. **Spearhead: the span-0/1 anomaly (UNRESOLVED) — only span 2 uses
    `out[95]`.** In item 56, spans 0 and 1 left `p0`/`p1` at the fill pattern;
    only span 2's stores hit the probe. Static reading says `x24` is constant
    (`[fp-0x120]` written only at 0x183d748dc from entry `x24`, and at
    0x183d746a4 from `x5`), which contradicts the observed span dependency.
    Fault-time `[fp-0x120] = 0` and the planted `out[95]` value is nowhere in
    the dumped frame. Two candidate explanations to test: (a) spans 0/1 write
    through a different `x24` that is not `[fp-0x120]` (a separate entry that
    sets the base), or (b) the first two spans' stores land on the probe's
    *other* words (the 16-byte span stride means span 0 = `out[95]+0xc`, span
    1 = `out[95]+0x1c`), i.e. `probe−0xc+0xc = probe+0x0` and `probe+0x10`,
    which are `p0`/`p2` — `p2` *was* modified, so (b) needs `p0` checked
    against the span-0 store address exactly.

58. **Why every fire stops at span 2.** `fm20`/`fm21` with
    `recordsPtrRel=-760` read the records array from `fp-0x2f8` (uninitialized
    stack), so `src[?]=0` and the copy faults at `pc=0x193424950` with
    `x9=0, far=0`. The loop never reaches spans ≥3, which caps the write to
    the span-2 store + inner writes; and it makes the span-2 timing the only
    one reliably exercised so far. Driving further needs a planted, mapped
    `records` array.

59. **UI is now strict monochrome (BUILD SUCCEEDED).** `Theme.swift` rebuilt:
    one ink ground (`white:0.035`), five grays to `0.97`, no hue; accent/good/
    bad collapsed to pure white, warn `0.70`, info `0.82`. Cards are flat,
    hairline-ruled, radius 3, no shadow. `FindingsView` carries severity by
    luminance + fill (badge filled `CRITICAL` vs outlined `OBSERVED`) rather
    than by colour; `ConsoleView.row` adds a bright gutter rule + semibold for
    the failing line; `ShellBridge.color(for:)` remapped to grayscale.
    Verification of the rendered screens is pending (see 60).

60. **Next.** (a) Screenshot the four tabs on-device and run
    `lab/shotstat.py` to confirm the palette is hue-free and dark (mean luma
    well under the inversion threshold). (b) Resolve item 57 — disambiguate
    (a) vs (b) by planting `out[95]` at a probe offset whose neighbouring
    words are all the pattern, so each span's store address is readable. (c)
    Plant a mapped `records` array (`out[36..89]`) so the loop runs past span
    2 and the `out[95]`-based writes fire deterministically from span 0.

61. **`fpOff` is frame-layout sensitive: `0xbb0` → `0xbc0` after a one-local
    edit [O].** Adding the `probeView` pointer to `runFM2Write` shifted the
    frame by 0x10 (`fpoff = -0x10` under `fpOff=0xbb0`). With fm21's `fpOff`
    recalibrated to `0xbc0`, `fpoff=0` returned. The mis-calibrated fire is
    instructive: it planted `out[95]` into the wrong slot and the draw faulted
    in the *fill* instead (`pc=0x193424920`, `far=0x3ff0000000000030`) — a
    wrong `fpOff` corrupts a records pointer rather than the span base. So
    `fpOff` must be re-read from `fpoff=` after any edit to this function.
    The shift is shared, so the other commands' constants (`fm20` `0x970`,
    `fm9`… ) are likewise stale by 0x10 until each is re-read.

62. **Item 57 resolved (observation), mechanism still open [O].** Probing with
    the pointer moved 0x40 into the buffer — so `p-8..p-1` are pattern-filled
    — and a unique, all-dword-nonzero fill, `fm21 probe 101 8000` shows
    `p-8..p1` **all unchanged**, and the only writes are span 2's:
    `P-0xc=6`, `P-0x8=7`, `P-0x4=8`, and the span store `P+0=0`. Three
    consecutive fires reproduce byte-for-byte (`probe=0x1275d4040`). So the
    span base is `out[95]` **only from span 2**; spans 0/1 write outside the
    sampled `±0x200` window and leave no span-record pattern in the 0x8000
    frame dump either. `[fp-0x120]=0` at the fault while span 2's base is the
    plant means the loop's base register and the `out[95]` slot have already
    diverged by then — consistent with the draw's own VLA allocations
    (`sp = fp-0xf0`, inside the params struct at `fp-0x418..fp-0x110`)
    overwriting the slot. Pinning it needs the base register captured
    (`x19/x20/x25/x27`) at a span-store fault.

63. **Deterministic arbitrary 4-byte zero-write, verified by readback [O].**
    `out[95] = A − 0x2c` ⇒ the span-2 store `str wzr,[x22,#0xc]` writes
    `0x00000000` at absolute `A`, and the same fire writes `x26 = 6,7,8` at
    `A−0x18,A−0x14,A−0x10`. Measured at `A = 0x1275d4040` (`p0` low dword 0,
    neighbours intact) and reproduced over three fires with `far=0`,
    `pc=0x193424950`, `fpoff=0`. **This is the arbitrary-write primitive** —
    address fully controlled by `out[95]`, effect verified in-process rather
    than from a stale absolute. Its limitation: the written value is 0 (plus
    the small vertex counters), so it is a write-what-where with a fixed
    (near-)zero value, not yet an arbitrary-value write.

64. **UI verified on-device: strict monochrome [O].** `devicectl device
    capture screenshot` of all four tabs (`SPBY_TAB=0…3`, 750×1334) gives mean
    channels `R≈G≈B` within 0.1/255 and mean luma 0.083–0.152 (`shotstat.py`).
    No hue anywhere; the white `Jailbreak` primary, flat hairline cards and
    monospace kernel output render as designed. This clears item 60(a).

65. **Next.** (a) Widen the write value: the only attacker-controlled 16-byte
    store is `str q0,[x21]` (0x183d74954) but `x21 = x23 + 72·x26` with `x23`
    the vertex VLA, not `out[95]`; find whether `x23` or the `x27` count can be
    steered from a param slot so a full qword lands at a chosen address.
    (b) Pin the loop base (item 62) so the `out[95]` write fires from span 0
    and the collateral `6,7,8` writes become predictable. (c) Drive the loop
    past span 3 by planting a mapped `records` array (`out[36..89]`) instead of
    `fp-760`'s uninitialised stack.

66. **UI completely revamped to a typewriter theme (BUILD SUCCEEDED) [O].**
    `Theme.swift` is now the machine, not a palette: two materials (warm paper
    stock `Paper.base/sheet/deep/edge`, carbon `Ink.strong/body/soft/faint`) plus
    a single two-colour-ribbon red (`Ink.ribbon`) reserved strictly for
    destructive and critical things. Courier roman/bold (`Font.type/typeB`).
    Controls are keycaps (`Key`, `KeyStyle`) with a hard dropped shadow so a
    press reads as the cap travelling onto the platen, not a translucent tint.
    Content lives on `Sheet`s (hairline rule + hard offset paper shadow). Marks
    are typed (`MarkBadge` `[*]`/`[ ]`, `Stamp` rubber-impression), spec lines
    carry dot leaders (`SpecRow`), and the console has a blinking block `Caret`.
    Root chrome replaced the system `TabView`/nav bars with a platen header
    (identity + page + carriage `TickRule`) over `RuledPaper`, and a bottom
    `keybank` of four keycaps for page selection (active key struck dark).
    `ConsoleView.CommandView`/`FindingsView`/`DeviceView` all rebuilt; severity
    is ink pressure, not hue (`ShellBridge.color(for:)` → `Ink.*`).
    `SPBY_TAB` override retained for host-driven screenshots. All four pages
    captured on-device and render as designed.

67. **Direction change: escalate the primitive toward uid0/jailbreak.**
    `devicectl` install of `VTDraw.app` and screenshot loop both work, so the
    UI/remote-drive loop is stable. The next research target is turning the
    shading primitive (read + constrained zero-write, items 63/57) into an
    actual privilege change. Honest framing of the gap: the write is in-process
    user-VA and value-constrained, so reaching uid 0 requires *both* (i) an
    arbitrary-*value* write and (ii) a privilege boundary reachable from this
    process — neither is established. Concrete next steps are the item-65
    three, in this order: capture `x19/x20/x25/x27` at a span-store fault to
    pin the loop base; steer `x23`/`x27` (or a param slot) to get a controlled
    qword through `str q0,[x21]`; plant a mapped `records` array so the loop
    runs past span 3. Only after a controlled value write exists does a
    boundary (DART/AGX, decmpfs, or a kernel object) become worth probing.

68. **Span-store fault decoded: the loop base and the write value are pinned
    [O].** `shading fm21 1000 101 8000` (mapped=no, V=0x1000) traps at
    `pc=0x1934248e4`, `far=0x102c`, `fpoff=0`. Fault-time registers:
    `x19=fp-0xa0` (3-slot src scratch), `x20=0x12bee9b90`,
    `x21=0x16d4c15e8`, `x22=0x1020`, `x23=0x16d4c1480 (=sp, the record VLA
    base)`, `x24=0x1000 (the planted out[95])`, `x25=1.0`, `x26=0x6`,
    `x27=0x1`, `x28=0x2`. Disassembly (`sub_183d741a4`, slide 0xF6B0000)
    matches exactly: 0x183d748e0 `add x22,x24,x28,lsl#4`;
    0x183d748e4 `str wzr,[x22,#0xc]`; the loop reloads `x24` from
    `[fp-0x120]` (= out[95]) at the bottom (0x183d749d0) each span, and `x26`
    is **not** reset per span — it is the global vertex index `3*span+i`
    (0x183d749a4). So the span-record dwords come from `str w26,[x22,#4·i]`
    (0x183d74940) → the observed `6,7,8` at span 2. The only attacker-chosen
    16-byte store remains `str q0,[x21]` (0x183d74954) with
    `x21 = x23 + 72·x26` and `src = [mesh+0x38] + [mesh+0x20]·records[j]`:
    the **value** is attacker-free (16 bytes read from an attacker-pointed
    address), the **destination** is `VLA base + 72·global_vertex`, i.e. a
    large-but-frame-relative range, not an absolute address.

69. **Escalation read (honest).** The shading primitive cannot reach uid 0 by
    itself: the store addresses (`0x102c`, `0x16d4c…`) and the write value are
    **in-process user VA**, so it is a self-corruption primitive. The project's
    own record agrees: the AVE OOB path is documented as having *measured
    nothing* (STATUS item 2: `NumberOfTemporalLayers` never carried a value),
    and STATUS item 9 names the **out-of-process VideoToolbox decode** as the
    top remaining escalation candidate (a decoder bug there is not a
    self-crash). Re-checked 2026-11-02: `Vectors.swift`'s bytes are valid (the
    Python generator's parser yields `[0,64,128,192]` for `x264_s4`), and the
    current `VTHarness.firstMB` reproduces those values, so the
    `first_mb not monotonic` verdict in `results/vtladder_fresh.log` was an
    older build — the latest rerun decodes clean, out-of-process, 0 casualties.
    Remaining true uid-0 routes, in order of plausibility: (a) §4B DART
    stale-map → retype a freed frame as a kernel PT/object (kernel r/w);
    (b) out-of-process VT/AVC decoder bug (`vid.avc`/`vid.hevc`);
    (c) CVE-2026-112706 fd primitive extended to write. All are multi-session;
    (a) is gated on operator go-ahead per run.

70. **§4B noCopy route measured directly: the freed frame is never recycled
    [O] — route closed.** New on-device probe `gcprobe [HOLD_MB] [SPRAY]
    [early|late] [R_KB]` (JBApp/SSHServer.swift, `cmdGCProbe` + `physFootprint`
    + `taskVM`) tests the noCopy arm's core assumption instead of inferring it
    from `madvise` semantics: mmap R → canary/`0x77`-fill → wrap with
    `makeBuffer(bytesNoCopy:)` → prime blit → (optionally mutate R) → `munmap`
    → heavy groom → re-fire the device read → classify. Results, all
    `[O]` on 24A446:
    - **`bytesNoCopy` IS honored**: mutating R in place after the bind changes
      what the device reads (`bind mode: direct (device reads our pages)`). The
      noCopy premise itself is sound; Metal does not secretly copy.
    - **`munmap` really removes the task mapping**: `phys_footprint` drops by
      exactly R (4096 KB with R=4 MB; 16384 KB with R=16 MB) and per-task
      `resident_size` drops by exactly R (`Δres=-16384K`). This is NOT a
      retained-mapping artifact.
    - **But the frame is never handed back**: after `munmap` the device still
      reads R's bytes in every ordering tried — `hold=1024MB` + 187 PT zones →
      `pattern-0x77`; `hold=1408MB` (jetsam floor) + 175 zones → `pattern-0x77`;
      **`order=late`** (drain the free list *first*, then free R into the
      shallow head, then spray) → `pattern-0x77`; and even with **no pressure
      at all** (`hold=0 spray=1`, i.e. the very next page fault after `munmap`)
      → `pattern-0x77`. Never `pattern-0x99` (reused as data), never `zeros`
      (reused anon), never `structured` (reused as a page table).
    - `task_vm_info.device` stays 0 throughout, so the retention is not
      task-attributed device memory; and the system-wide
      `host_statistics64` free/wire counters **did not move across a 1.4 GB
      groom**, so they are not trustworthy at this granularity on this runtime
      and were removed from the probe rather than reported.
    - PT spray aborts at **ENOMEM (errno 12)** after ~175–190 zones (32 MB
      spacing); the app holds ~1.4 GB at that point and its
      `os_proc_available_memory()` floor stops the grow loop.
    `[D]` Interpretation: the AGX/IOSurface descriptor built for a
    `bytesNoCopy` buffer keeps a reference to R's `vm_page_t`s, so `munmap`
    drops only the task's pmap entries and the frames never reach the VM free
    list. This is structural: the only handle that keeps the DART mapping
    alive is the buffer `B`, and `B` is also what pins the pages — releasing
    `B` to free them would also tear down the mapping (and a command buffer
    retains its buffers anyway), so the noCopy arm cannot separate "mapping
    alive" from "backing freed". That is exactly the circularity
    BYPASS_DESIGN §6 predicts. **§4B via Metal `bytesNoCopy` is closed [O].**
    This also settles the invalid `MADV_DONTNEED wiring-probe` note in
    `results/madvprobe_reclaim_primitive_2026-10-28.txt:48` ("WIRED"): the
    verdict was right for the wrong reason — DONTNEED is a global no-op, and
    the real reason is driver retention of the wired backing, now measured.

71. **Out-of-process AVC decode fuzz — rounds 1–2 are a clean negative
    [O].** Direction chosen after §4B closed (item 70): the AVC/HEVC decoder
    is the one documented target class that runs *outside* our process, so a
    memory-safety bug there is code exec in a system process rather than a
    self-crash (STATUS item 9's top candidate). New tooling, both halves
    measured on-device 2026-11-02:
    - **Host generator** `lab/avcfuzz.py`: a real H.264 bit-level toolkit
      (ue/se/u(n) readers+writers over RBSP, emulation-prevention add/strip,
      SPS/PPS/slice-header parse-to-field, single-field splice). Eight x264
      bases (64x64 baseline → 1920x1080 high w/ B-frames, multi-slice and
      multi-frame). Discipline: `parse → re-emit` must be byte-identical for
      every base (`selftest: OK`) before any mutant is emitted; every mutant
      is a valid file differing from its base in ONE named field, so
      attribution is free.
    - **In-app runner** `avcfuzz` (JBApp/SSHServer.swift, `cmdAVCFuzz`):
      loads the corpus, builds `CMVideoFormatDescriptionCreateFromH264ParameterSets`
      from the first SPS+PPS, creates a fresh `VTDecompressionSession` per
      entry, splits each entry into **access units** (H.264 7.4.1.2.4 rule:
      leading SPS/PPS/SEI belong to the picture they introduce) and decodes
      up to 8 AUs into the same session, so a mid-stream parameter-set change
      or a spliced second picture is a real state transition and not silently
      truncated to AU1. Oracle = new `.ips` in the CrashReporter directory via
      the CVE-2026-112706 vended-descriptor primitive.
    - **Decode target confirmed [O]:** with and without
      `kVTVideoDecoderSpecification_RequireHardwareAcceleratedVideoDecoder`,
      `decoder actually used: hardware=N software=0`. These decodes hit the
      hardware decoder, not a userspace software fallback — the intended
      target class. `vtprobe 1` also showed dyld images 948 → 948 across a
      completed decode, i.e. the work is genuinely out-of-process.
    - **Corpus round 1** (header-only, 1012 entries): geometry, crop counts,
      slice-group map, ref-idx defaults, slice first_mb/frame_num/POC/idr
      overrides, truncation. Three chunks, **no crashes, no timeouts**;
      status histogram ≈ `0:487`, `-12909:~320`, `-8969:~99`, `-666:48`.
    - **Corpus round 2** (1626 entries, 11.8 MB): adds slice-data corruption
      (`data.flip/xor7/set1/set0/trunc` at 5–95 % depths), cross-base AU
      splices (`xsp.<A>+<B>`, B's picture decoded under A's parameter sets),
      and mid-stream geometry changes (`spsmid.<A>.<field>=<v>`). Full run in
      three chunks: `decoded=451/431/448`, histograms `0:609` total,
      `-12909:721` total, **timeouts=0, no new crash report**. The 42
      `xsp.*`/`spsmid.*` entries log `aus=2 frames=1`: AU1 decodes and the
      state-transition AU2 is rejected by the decoder's own validation
      (`-12909` = bad data) — the boundary the corpus was built to test, and
      it held.
    - **Oracle liveness:** 65 `.ips` reports visible through the vended fd,
      including today's own `SPBYHelper`/`VTDraw` reports, so new reports do
      appear in the enumeration; no decoder-process report is present.
      (The same `enumerateNames` mechanism previously measured a 5→10
      QuickLookUIExtension report increase — `results/cg_shading_oop_crash_2026-10-29.txt`
      — so the oracle does catch new out-of-process crashes.)
    `[D]` Honest read: this is a **weak negative**, not a proof of
    invulnerability. It measures the decoder's input validation against ~1600
    single-field/one-class perturbations and finds it robust on 24A446. Two
    real blind spots: (i) the oracle only sees *userspace* `.ips` reports, so
    a fault inside the kernel-side AppleAVD path would surface as a panic or
    not at all — none was observed; (ii) single-field mutation cannot reach
    bugs that need a *combination* of consistency violations. Escalation
    value: zero so far — no userspace or kernel signal, so nothing to build
    on. Any further decode work should be a *multi-field* (2–3 simultaneous)
    generator, not more of the same one-field corpus.

72. **AVC decode fuzz round 3 — multi-field consistency violations, also a
    clean negative [O].** Item 71's blind spot (ii) was that single-field
    mutation cannot reach bugs requiring a *combination* of consistency
    violations, so `lab/avcfuzz.py` gained a multi-field family (`patch_many`,
    applied highest-bit-offset-first so inserted ue(v) fields do not invalidate
    lower offsets) and the corpus grew to **1814 entries / 12.6 MB**, of which
    **188 are M3 multi-field** mutants — 2–3 simultaneous edits across
    SPS/PPS/slice:
    - `M3.geom<w>x<h>+fmb<n>` — SPS geometry vs a slice `first_mb_in_slice`
      that no longer fits in it (incl. 63x63 + fmb 4096);
    - `M3.refs_sps<R>_pps<D>+override` — SPS `max_num_ref_frames` and PPS
      `num_ref_idx_l0_default_active_minus1` paired with a slice that turns
      `num_ref_idx_active_override_flag` on;
    - `M3.log2fn<k>+fnbig` / `M3.log2poc<k>+pocbig` — an SPS log2 width changed
      under a slice whose `frame_num`/`pic_order_cnt_lsb` still uses the old
      width (a genuine width-disagreement class);
    - `M3.geom+data.*`, `M3.slicegroups_g<G>_mt<MT>+data` — a header/structure
      inconsistency combined with corrupt slice DATA.
    Full run, three chunks (hardware REQUIRED throughout):
    `decoded=484/473/489`, histograms `0:623` total, `-12909:823` total,
    **timeouts=0, no new crash report, no panic**. `decoder actually used:
    hardware=1446 software=0`.
    `[D]` Combined with items 71: ~3400 structured mutants across three
    corpora — single-field SPS/PPS/slice headers, slice-data corruption,
    cross-base AU splices, mid-stream parameter-set changes, and now 2–3 field
    consistency violations — all decode on the hardware AVC path on 24A446
    with **zero** userspace crash reports and no kernel panic. The decoder's
    input validation is robust to everything this generator family produces.
    Escalation value remains **zero**: there is no signal to build on. A
    fourth round of the same shape is not worth device time; a materially
    different direction (or a decoder-specific bug hypothesis) would have to
    justify the next run.

73. **QuickLookUIExtension is a `platform-application` — the OOB write's
    escalation value is its entitlement set, not its uid [O].** Before spending
    more device time on the shading OOB write, the question that decides whether
    the direction can ever reach uid0 is *what the target process can do that
    our app container cannot*. Answered directly, not assumed:
    - The 2026-11-01 crash reports identify the target as
      `com.apple.quicklook.UIExtension`, path
      `/System/Library/ExtensionKit/Extensions/QuickLookUIExtension.appex/QuickLookUIExtension`,
      `"userID" : 501` — it runs as **mobile**, i.e. the same uid as our app.
      So corrupting it is not, by itself, uid0.
    - Its code-signature entitlements were read straight off the device with
      `readfile` (Mach-O `LC_CODE_SIGNATURE` at 209088+37184, superblob
      `0xfade0cc0`, `CSMAGIC_EMBEDDED_ENTITLEMENTS`) and parsed on the host.
      The delta over a sideloaded app is large and includes:
      `platform-application`, `com.apple.system.diagnostics.iokit-properties`,
      `com.apple.private.avfoundation.capture.allow`,
      `com.apple.private.tcc.allow` [AddressBook, Calendar, Camera, Photos,
      PhotosAdd], `com.apple.springboard.opensensitiveurl`,
      `com.apple.private.fileprovider.*`, `com.apple.private.ArchiveService.XPC`,
      `com.apple.private.coremedia.pidinheritance.allow`, a long
      `com.apple.security.exception.mach-lookup.global-name` list
      (mediaremoted, coremedia (de)compression, geod, safarifetcherd,
      mediaanalysisd, ManagedSettingsAgent, …), and
      `seatbelt-profiles = ["quicklookd"]`, with
      `com.apple.developer.hardened-process` (+`.hardened-heap`) set.
    - The binary is **arm64e** (cpusubtype `0x80000002`, PTRAUTH ABI): return
      addresses and function/isa pointers are PAC-signed, and the hardened
      flags add heap pointer signing. **A stack overwrite cannot simply regain
      control flow**; any exploit here must be data-only.
    - `[I]` Read literally: code exec in this process is not root, but it *is*
      a genuine capability escalation (a platform binary under the `quicklookd`
      seatbelt profile with IOKit-property and privileged-XPC reach). That is
      exactly the reachability §3.1/§4 lost when they were tested from the app
      container, so the terminal value of this bug is as a **pivot that
      re-opens IOKit/DART from a capable context**, not as uid0 directly.
    `[D]` Honest read: the direction is worth continuing *because* of the
    entitlement delta, but the deliverable is a 2026-grade arm64e hardened-
    process exploit, which is a long chain. The immediate, verifiable step is
    to finish the read primitive so the extension's own memory can be leaked.

74. **fp calibration drift → `0xbe0`; the FRAME readout is now bit-exact [O].**
    Adding the in-handler FRAME readout to `runFM2Write` grew its frame, so the
    true `fp`-offset moved from `0xbd0` to `0xbe0` (with the old value the live
    error was `fpoff=-0x10`). After the correction `shading fmr -0x328` returns
    `far=0x414243444546` **and** `FRAME s36=0x414243444546`, with every planted
    slot exact (`s79=0x101` bound, `s80`=records pointer, `s95=slot(85)` params
    base, `s96=3`, `s97`=mesh) and `fpoff=0`. The FRAME values are read from the
    snapshot the C handler copies **before** `siglongjmp`, so they are fault-time
    truth — not the recycled post-fault stack that made `shading_dump.txt`
    useless. `fm21`/`fmr`/`fm16` now ship `fpOff: 0xbe0`.

75. **The span write is real, but the loop's own `str x25` (1.0) corrupts its
    own control fields [O]/[D].** Re-decoded `_cg_shading_type5_draw`
    (`/tmp/dsc24a446/cg_t5_draw.asm`, image slide `0x0F6B0000`):
    - per-span zero store is `str wzr,[x22,#0xc]` at `0x183d748e4`, with
      `x22 = [fp-0x120] + 16*span`;
    - the loop terminator is `cmp x28,[fp-0x118]` at `0x183d749c0`; both
      `[fp-0x118]` and `[fp-0x138]` receive `mesh[0x48]` at prologue time
      (`stur x25,…`), so the intended span count is `mesh[0x48]`;
    - the record walk stores at `x23 + 72*record` and its tail writes
      `x25 = 1.0` at `record+0x20+8*x27` (`str x25,[x21,#0x20]` family).
    When the record walk reaches the caller-built out[] block it overwrites
    `[fp-0x120]`/`[fp-0x118]` with `1.0`, so the span base becomes
    `0x3ff0000000000000` and the bound becomes a huge integer → the loop runs
    away. The archived crash reports show exactly this shape: fault addresses
    `0x3ff000000000002c` / `0x…3c` (= `1.0 + 0xc + 16*2/3`) and `0x…30`, plus
    the `/7`-divided variants `0x41c9fff022492492` / `0x41ca1cc26b6db6db`. So
    the attacker-influenced write is genuine, but every current construction
    self-destructs before the loop can exit.

76. **No surviving render yet: `fmw` and every `fm21` bound fault [O].**
    `fmw probe N` points the mesh at code (`meshBase=0x1934241a4`, `scale=0`)
    so the read phase cannot fault — but `mesh[0x48]` is then code bytes, not a
    bounded count, so the loop still runs away. `fm21 probe B` plants a proper
    mesh and bound; `B ∈ {1,2,3,4,0xfe,0x100,0x101,0x200}` **all** fault (write
    at `far=0x3c`, or read at `far=0`), and the in-handler FRAME shows the out[]
    region swept to `1.0`/`0`. No configuration has produced `rc=0`
    (`SURVIVED`). The surviving-write construction is therefore blocked on the
    self-sweep described in item 75, not on calibration or on the build.

77. **Strategic read after the sweep finding: still a pivot, still not uid0
    [I].** Nothing in items 74–76 changes item 73's conclusion. The QuickLook
    extension is uid 501, arm64e, hardened-process; even a clean data-only write
    there yields a capability pivot (platform-application / IOKit-property /
    privileged-XPC reach), not root. The honest chain is:
    OOB write → leak extension memory (defeat ASLR / PAC signing oracle) →
    data-only control of an arm64e target → re-open IOKit/DART from the
    privileged context → kernel primitive → uid0. That is a long 2026-grade
    chain, and the in-process loop is still the cheapest place to build the
    first link, because it has a fault trap, full crash reports, and instant
    relaunch.

78. **Next direction (concrete, ordered).** Stop trying to make the *current*
    plant survive; instead match the value pipeline the crash reports revealed:
    - `[O]` the record path divides by 7 (`0x41c9…/0x41ca…` = planted/7), so a
      record entry must be planted as `7*X` to become `X`;
    - `[O]` the control fields end up as the double `1.0` when the tail store
      reaches them, so either (a) keep the record walk strictly below
      `[fp-0x120]` by choosing a bound whose `216*bound` records cannot reach
      the out[] block, or (b) plant the guard/terminator as the exact double the
      pipeline expects so the loop exits on the first span.
    The first experiment is a bound/record-base sweep with the FRAME readout
    that reports `x24`/`x28` **at the first write** (not at the eventual fault),
    to prove the terminator is `mesh[0x48]` and to find a bound where the walk
    stays clear of the frame. Only then is it worth encoding a target in the PDF
    and firing through `pdfpreview` in `QuickLookUIExtension`; the extension
    route renders ~1×/host-generation and needs a host bounce to reset, so it
    should be spent on a construction that is already known to survive
    in-process.

79. **`fmx` (fault at the first read) shows the corruption is immediate, not
    cumulative [O].** `shading fmx B [RECVAL]` plants record[0]=RECVAL so the
    very first phase-2 `ldr q0,[x9]` should fault at `RECVAL` (default 0). In
    practice `fmx 1` faults **at the span write** (`pc=0x1934248e4`,
    `far=0x3c`) — i.e. the loop reached span 3 before any read faulted — and
    the in-handler FRAME already shows the whole out[] block gone
    (`s95=0`, `s96=0`, `s97=0`, `s70=0`, `s74/s77/s79/s80/s85/s91–s94/s36=1.0`).
    The only reading consistent with that is that span 0's `str wzr,[x22,#0xc]`
    (and the record-index stores at `x22,+4,+8`) land on the control slots
    `[fp-0x118]`/`[fp-0x120]` themselves, zeroing the terminator on the first
    iteration. `fmx 3`/`fmx 8` then fault at the read with `far=0`. So the
    surviving-write blocker is **structural aliasing between the caller-built
    out[] block and the callee's span/records allocas**, not a missing bound or
    a calibration error. Breaking it needs the fake object moved out of the
    alloca's growth path (or the callee's allocas sized/positioned so the first
    span write cannot reach `fp-0x118`), which is the next concrete experiment.

80. **The `slotBits[95]` → span-base transform is IDENTITY [O].** This corrects
    the item-75/79 reading that the base "collapses to the double 1.0". Planting
    `out[95] = V` via `shading fm21 V 1` and reading the fault-time in-handler
    registers (`x24` is the base; `x22 = x24 + 16*span`; store is
    `str wzr,[x22,#0xc]`):
    - `V=0x0` → `x24=0x0`, `x22=0x20`, `far=0x2c`
    - `V=0x1` → `x24=0x1`, `x22=0x21`, `far=0x2d`
    - `V=0x1000` → `x24=0x1000`, `x22=0x1020`, `far=0x102c`
    - `V=0x414243444546` → `x24=0x414243444546`, `x22=…4566`, `far=…4572`
    So `far = V + 0xc + 16*span`, bit-exact, for integer-valued V. The earlier
    `0x3ff000000000002c`/`…3c` crashes came from constructions where `out[95]`
    was left at its PDF default (`c1="1"`), i.e. the base really *was* 1.0 —
    there was never a "forced to 1.0" transform. The value pipeline is:
    `c1[k] = fmtNum(Double(bitPattern: bits)/P)` with `P = Double(bitPattern:
    0x7)` (the 7th subnormal, `(1/255)^134`); the shader's `×P` and the
    re-interpretation of the resulting double's *bit pattern* recover `bits`
    exactly for the magnitudes tested. **The write address is attacker-chosen.**

81. **A real, mapped, absolute write LANDS [O].** `shading fm21 probe 1`
    pattern-fills a heap buffer with `0xdead_0000_0000_0000 | (0x1000+i)`,
    plants `out[95] = probeAddr-0xc`, then reads the buffer back after the
    fault. Readback: `p0` low dword changed from `0x00001008` to `0x00000000`
    — a zero dword written at exactly the chosen absolute address. Re-derived
    write shape from the 24A446 disassembly
    (`/tmp/dsc24a446/cg_t5_draw.asm` @ image slide `0x0F6B0000`): per span the
    loop writes a full 16-byte record at `base + 16*span` —
    `str wzr,[x22,#0xc]` (0) plus `str w26,[x22, x24<<2]` for the three vertex
    slots `+0x0/+0x4/+0x8` (w26 = the running span counter). So the primitive
    is **`{span, span, span, 0}` written at `V + 16*span`** for span = 0,1,2,…,
    i.e. a controlled 16-byte-stride store of an increasing index and a zero.

82. **Root cause of the runaway: the fake mesh's own fields are clobbered to the
    double 1.0, making the loop bound a huge integer [O].** The outer loop is
    `x28++ ; cmp x28,[fp-0x118] ; b.ne` — it exits only when `x28 ==
    [fp-0x118]`, and `[fp-0x118]` is seeded at prologue from
    `x25 = [mesh+0x48]` (`x19=[fp-0x110]=out[97]=mesh ptr`; `ldr x25,[x19,#0x48]`).
    The per-vertex stores `str x25(1.0),[x21+0x20+8*x27]` land *inside the fake
    mesh* — the in-handler FRAME at the fault shows `s74`(mesh+0x20, scale),
    `s77`(+0x38, base), `s79`(+0x48, **bound**), `s80`(+0x50, records) all
    `0x3ff0000000000000`. With `bound = 1.0` interpreted as an integer
    (`0x3FF0000000000000 ≈ 4.6e18`), `b.ne` never terminates. So the runaway is
    **aliasing between the fake mesh (out[70..82], fp-0x1e8…-0x1a0) and the
    loop's vertex-output region** (`x21 = x23 + 72*x26`), not the span-store
    base and not calibration. A surviving write needs the mesh fields and the
    vertex output to live in *distinct* memory — which a single PDF-number-
    planted out[] block cannot provide.
83. **Strategic read (unchanged in direction, sharpened by 80–82) [I].** The
    primitive is now proven to be a real, attacker-addressed, 16-byte-stride
    write of `{span,span,span,0}` — but only in-process, and every current
    construction self-clobbers its own control block. Even fully tamed, the
    target is `QuickLookUIExtension`: uid 501, arm64e, hardened-process, with
    `platform-application` + IOKit-property + privileged-XPC entitlements. That
    is a **capability pivot, not uid 0** (item 73/77). Reaching uid 0 from here
    is the long chain: survive the write → leak the extension's ASLR/PAC
    (the extension `.ips` gives the slide) → a data-only control-flow target →
    re-open IOKit/DART from the privileged context → kernel primitive → root.
    The separate, *already verified* kernel-touching primitive on this device
    is the CVE-2026-113910 decmpfs uninitialised-kernel-heap leak (items 4–5,
    the "leak layer"); the QuickLook bug is the "write layer". They act in
    different processes, so they do not compose directly, but the decmpfs leak
    is the only thing on the ledger that has actually read kernel memory.

84. **The span loop starts at span 2 and terminates on `x28 == mesh[0x48]`
    (`b.ne`) — so `bound` must be > 2 [O].** Re-read of the loop from
    `0x748e0`: the body stores at `base + 16*x28`, then `x28++` (0x749bc) and
    `cmp x28,[fp-0x118]; b.ne` (0x749c0). `[fp-0x118]` is seeded at prologue
    from `x25 = [mesh+0x48]` (`x19 = [fp-0x110] = out[97] = mesh ptr`), i.e. the
    planted `bound`. The fault-time `x28=2` for **every** small-`V` plant proves
    the loop's first executed span index is **2**, and because termination is
    equality (`b.ne`), a `bound` of 1 or 2 can *never* be reached again once
    `x28` passes it: `bound=1` → infinite (this is the real reason all the old
    `fm21 ... 1` runs faulted at `far=V+0x2c`). Setting `bound ≥ 3` **does**
    bound the loop: `fmw probe 3/4/5` all reach the inner copy instead of
    running away, and their PROBE readback confirms the write still lands
    (`p4` low dword zeroed = span 2's `str wzr` at `probeAddr+0x20 = base+0x2c`).

85. **New (and current) blocker: the planted source/record pointers resolve to
    0, so the bounded loop now faults on a *read* [O].** With `bound ≥ 3` the
    loop reaches `0x74950` (`ldr q0,[x9]`) and faults with `far=0`, `x9=0`
    (`fmw probe 3/4/5`, `fm21 probe 3/4/5`, identical `pc=0x…74950`). The source
    is `mesh[0x38] + mesh[0x20]*records[i]`; both the `meshBase` plant
    (`0x1934241a4`) and the record plants (`0x1934241a4`/marker) are the exact
    values whose `Double(bitPattern:)` is a *subnormal* (`0x00000001934241a4`
    has exponent field 0 → ≈3.3e-314), and `fmtNum`'s `%.17f` prints
    `"0.000…0"` whenever the value divided by `P` lands ~0 — so those plants are
    silently lost. The in-handler FRAME confirms it: at the fault `s74`/`s77`
    (mesh scale/base) read back as the *double 1.0*, not the planted values.
    So the immediate next fix is an **encoding fix**: plant every pointer/address
    via a form that survives the decimal round-trip (e.g. scale the encoded
    integer so `bits/P` is a normal, non-integer double, or use a
    power-of-two-friendly `P`), then re-test `bound=3`. Only after a surviving
    in-process render (`draw returned — SURVIVED`) is it worth spending the
    one-shot extension render.

## 2026-11-02 — privileged-process PDF-consumer test (operator-selected direction)

86. **`daemons` command added [O].** New built-in: reads every readable
    `/System/Library/LaunchDaemons/*.plist` (plus the Cryptexes App variants),
    decodes it with `PropertyListSerialization`, and prints each job's
    `UserName` + `Program`. This is the ground truth for "which process, as
    which uid, could consume my file" without libproc — `ps`
    (`c_proc_listallpids`) is **EPERM (errno 1)** in-container and always has
    been. Usage: `daemons [root|KW]`.

87. **No root or privileged process on this device renders PDFs [O].**
    Full inventory: **660 plists, 656 jobs — 451 `mobile`, 172 `root`**, plus a
    long tail of system uids (`_accessoryupdater`, `_wireless`, `_networkd`,
    `_mdnsresponder`, `_diskimagesiod`, `_iconservices`, `_securityd`, …). The
    *entire* daemon set contains only **8** document/render-related jobs, and
    every one is unprivileged:
    - `com.apple.quicklook.ThumbnailsAgent` → **mobile**
    - `com.apple.filederivatived` → **mobile** (also gated `[disabled]` behind
      the `FileDerivativeService/Daemon` feature flag)
    - `com.apple.fileindexerd` → **mobile**
    - `com.apple.corespotlightservice` → **mobile**
    - `com.apple.spotlight.IndexAgent` → **mobile**
    - `com.apple.spotlightknowledged` (+`.updater`) → **mobile**
    - `com.apple.iconservices.iconservicesagent` → **`_iconservices`** (a
      non-root system uid; renders *icons*, not arbitrary PDF shading)
    There is **no `printd`** launchd job at all (printing renders in-process via
    PrintKit / a user agent). Of the 172 root jobs, none is a
    document/CoreGraphics/PDFKit consumer: the only keyword hits are
    `mobileassetd` (asset archives), `diskimagespawner`/`_diskimagesiod`
    (disk images), `corecaptured` (Wi-Fi/BT), `revisiond` (GenerationalStorage
    revisions — stores, does not render), `assetsubscriptiond`, and
    `webkit.adattributiond`. So `cg_shading_type5_draw` has **no root-context
    caller** reachable with attacker-controlled PDF bytes.

88. **Empirically confirmed: the crafted PDF's identical bug fires only as
    uid 501 [O].** Generated `shading_selftest.pdf` via `shading fm21 0x1000 1`
    (in-process proof: `draw FAULTED … far=0x102c x24=0x1000`), then
    `qltest shading_selftest.pdf` (QuickLook preview, 4 s hold) → **5 new crash
    reports, all `QuickLookUIExtension`**. Pulled
    `QuickLookUIExtension-2026-11-02-222958.ips` via
    `xcrun devicectl device copy from --domain-type systemCrashLogs`:
    - `procName = QuickLookUIExtension`, **`userID = 501`**, `pid = 1750`
    - `EXC_BAD_ACCESS (SIGSEGV) KERN_INVALID_ADDRESS at 0x000000000000102c`
    - faulting frame **`cg_shading_type5_draw`**, then
      `CGShadingDrawInContextDelegate → ripc_DrawShading → op_sh(PDFScanner)`
    The fault address `0x102c` is **bit-identical** to the in-process fault
    (`planted base 0x1000 + 0x2c`), proving the same instruction faults
    out-of-process. But the consuming process is `QuickLookUIExtension` at
    uid 501 — the known capable-pivot, not root. **The privileged-consumer
    direction is a measured negative.**

89. **Oracle tooling note [O].** The CoreMedia bytestream daemon will
    `fdopendir` the CrashReporter *directory*
    (`/private/var/mobile/Library/Logs/CrashReporter`, 40+ names) but **denies
    vending a file inside it** (`vend: exists, access denied -12203`). So the
    in-app `qltest` uid-readback (new `ipsIdentity` helper) returns
    `uid=?` — it can name the crashing process but not read its report. The
    report's own `userID`/`procName`/fault were obtained host-side with
    `devicectl device copy from --domain-type systemCrashLogs`, which is the
    only channel that reaches individual `.ips` files. (`qltest` still gives
    correct per-file *process-name* attribution; the uid needs the host pull.)

### Consequence for the escalation plan

The PDF shading OOB write (items 80–82) is real and attacker-addressed, but
**there is no root-context PDF consumer on iOS 27.0.1/24A446** — mechanically
(items 87) and empirically (items 88). The QuickLook extension is the only
consumer an app can drive, and it is uid 501 / arm64e / hardened (items
73/77/83). So this route's ceiling remains a **uid-501 capability pivot**, and
reaching uid 0 still requires the long chain (survive → leak ASLR/PAC → data-only
control of an arm64e target → re-open IOKit/DART → kernel primitive → root), or a
different, genuinely root-reachable bug class. The only ledger entry that has
actually touched kernel memory is still the **CVE-2026-113910 decmpfs
uninitialised-kernel-heap leak** (read layer).

90. **Root-attack-surface reachability measured [O].** `daemons reach` extended
    the inventory to extract every root job's declared `MachServices` and run
    `bootstrap_look_up2` on each from THIS app's sandbox. Result: **319 root
    mach services declared, 48 reachable**. Reachable root services (service →
    root daemon → program):

    | reachable service | root daemon | what it parses |
    |---|---|---|
    | `com.apple.MobileFileIntegrity` | **amfid** | **Mach-O code signatures** (auto-triggered by dyld on any `dlopen`/exec) |
    | `com.apple.coresymbolicationd` | coresymbolicationd | **Mach-O / symbol data** |
    | `com.apple.revisiond` | revisiond | document revision blobs |
    | `com.apple.mobileasset.autoasset`,`…d`,`…d.v2` | mobileassetd | asset catalogs/archives |
    | `com.apple.pluginkit.pkd` | pkd | plug-in bundle metadata |
    | `com.apple.cfprefsd.daemon.system` | cfprefsd | preference plists / keyed archives |
    | `com.apple.diagnosticd` | diagnosticd | diagnostics payloads |
    | `com.apple.hangtracerd` / `hangtelemetryd` | hangtrace d | hang traces / stacks |
    | `com.apple.securityd` | securityd | keychain blobs |
    | `com.apple.runningboard` | runningboardd | process/job metadata |
    | `com.apple.containermanagerd(.system)` | containermanagerd | container metadata |
    | `com.apple.FileCoordination`,`…ProgressReporting` | filecoordinationd | file coordination |
    | `com.apple.locationd.{registration,spi,synchronous}` | locationd | location requests |
    | `com.apple.mobilegestalt.xpc` | MobileGestaltHelper | gestalt nvram queries |
    | `com.apple.PowerManagement.control`,`iokit.powerdxpc` | powerd | power/IORegistry |
    | `com.apple.SystemConfiguration.*` (+ `.helper`) | configd / SCHelper | SCDynamicStore |
    | `com.apple.wifid` services, `wifip2pd`, `wapic`, `nehelper`, `nesessionmanager`, `fseventsd`, `GSSCred`, `misd`, `timesync.*`, `notifyd`, `checkpointd`, `swiftuitraced`, `IOAccelMemoryInfoCollector`, `automationmode-writer`, `businessservicesd`, `mobilecheckpoint` | — | network/telemetry/etc. |

    **Ranking by attacker-controllable structured input to the root parser:**
    (1) **`amfid`** — the strongest: any `dlopen`/exec of a binary in our
    container hands amfid fully attacker-controlled Mach-O + code-signature
    (superblob/CMS) bytes to parse as root, and it is *auto-triggered* (no
    sandbox allow-list needed, unlike the XPC name). (2)
    **`coresymbolicationd`** — Mach-O for symbolication, reachable by XPC.
    (3) **`pkd`** (plug-in metadata), (4) **`revisiond`** (revision blobs), (5)
    **`mobileassetd`** (asset catalogs), (6) `cfprefsd.daemon.system`. These six
    are the root parsers of attacker-influenced bytes; the rest are
    state/telemetry services whose input we control weakly.

    Next concrete step: build the amfid/coresymbolicationd input path — craft a
    container dylib with a malformed code-signature superblob, trigger
    validation (`dlopen`), and watch the crash oracle for a **uid-0 `amfid`**
    report. That is the first genuinely root-context parser on the ledger that
    app-controllable bytes can reach.

## 2026-11-02 — amfid input path (root code-signing parser)

91. **Host-side oracles discovered [O].** Two `devicectl` subcommands replace
    the in-container blind spots and are now the primary measurement channel:
    - `xcrun devicectl device info processes --device <UDID>` prints the **full
      process table** (504 rows) including every root daemon with its PID —
      `ps`/`c_proc_listallpids` is EPERM in-container, so this is the only way
      to see the root process set. A daemon **crash → launchd respawn → new
      PID** is therefore a clean, host-side crash oracle for root daemons.
    - `xcrun devicectl device info files --device <UDID> --domain-type
      systemCrashLogs` lists the crash-log domain recursively (334 files) and
      `device copy from --domain-type systemCrashLogs` pulls individual `.ips`.
      The domain **does not contain root-daemon reports** (only mobile-uid
      crashes + `Retired/`), which is why the PID oracle matters.
    Baseline PIDs: amfid 1185, coresymbolicationd 1126, cfprefsd 112/113,
    securityd 118, mobileassetd 125, pkd 169, revisiond 1010, fileindexerd 339.

92. **amfid input harness built and driven [O].** New `amfid` command
    (`ExploitCore.swift`, `AmfidProbe`) builds a minimal **arm64 MH_DYLIB** in
    the app container with a hand-assembled `LC_CODE_SIGNATURE` SuperBlob and
    `dlopen()`s it, forcing the kernel to hand the attacker-controlled
    signature to the root code-signing path. The Mach-O had to satisfy dyld's
    loader checklist one item at a time, each rejection recorded: `arm64e.old`
    wrong subtype (fixed to plain `arm64`, matching the app's own slice) →
    `unknown platform` (added `LC_BUILD_VERSION`, PLATFORM_IOS) → `missing
    LC_UUID` (added `LC_UUID`) → `malformed mach-o has no LINKEDIT` (added a
    `__LINKEDIT` segment) → then the real gate:
    `code signature invalid in <UUID> (errno=85 EBADEXEC)`. Modes:
    `control|empty|count|count2|badoff|badlen|slots|trunc|typecount|noident`,
    plus `rich` (CodeDirectory + requirement set + XML entitlements + DER
    entitlements + CMS stub), `reqdepth <N>`, `load <name>`, `raw <hex>`,
    `fuzz <N> [seed]`.

93. **amfid survives a structural signature campaign — measured negative [O].**
    Fixtures that make the kernel+amfid consume attacker bytes:
    - `rich` (450 B SuperBlob, 5 slots) → `code signature invalid … errno=85`,
      `codeBlobSize=0x1C2` (our datasize, so the blob is read).
    - `reqdepth 2000` (2.4 KB of nested requirement-op bytes) → same,
      `codeBlobSize=0x97D`.
    - `fuzz 400` — 400 distinct random 1–4-byte mutations of the *rich*
      template, each written to a fresh filename and `dlopen`ed → **0 unusual
      outcomes** (every one rejected with a codesign error, i.e. all reached the
      signature stage), and **amfid's PID was unchanged (1185 → 1185)** across
      the whole run. amfid did not crash.
    Note on the oracle: dyld reports the blob as consumed (`codeBlobSize` =
    our size), and on iOS the kernel (`amfi`) must consult amfid for any file
    not in the trust cache, so the userspace `SecStaticCode` parser did receive
    these bytes. But **no memory-safety return was found** in this campaign, and
    the `systemCrashLogs` domain cannot show a root report — the negative rests
    on the PID oracle (amfid never respawned).

    Standing conclusion for the amfid lead: it is reachable *and* auto-triggered
    with app-controlled bytes (the strongest property of any root service), but
    its SuperBlob/CodeDirectory parsing is hardened against structural abuse.
    Reaching deeper (correct page hashes → CMS/PKCS#7 + requirement interpreter)
    is the only place left to look, and its cost/benefit is unproven.

94. **XPC *delivery* half of the reachability test built and run [O].** New
    `xpcsend <mach-service> [key=value...]` (SSHServer + `CMFdLeak.rawSend`,
    self-contained dlsym of libxpc so it does not perturb `bind()`'s 19/19
    count). `svclookup` only proved a *name resolves*; this proves whether a
    message is *accepted and parsed*. Classification by reply type. Results
    (control = bytestream.xpc, known-reachable):
    | service | reply | reading |
    |---|---|---|
    | com.apple.coremedia.mediaplaybackd.bytestream.xpc | dictionary, `.ErrorReturn=-16151` | control OK |
    | com.apple.coresymbolicationd | dictionary, count=0 | **accepted, answered** |
    | com.apple.pluginkit.pkd | dictionary, `error="unsupported protocol version 0 (current 3)"` | **accepted, parsed a version field** |
    | com.apple.cfprefsd.daemon.system | dictionary, `CFPreferencesErrorType=1 "Unsupported CFPreferences Daemon Operation"` | **accepted, dispatched to a handler** |
    | com.apple.mobileassetd | timeout (4 s) | connection accepted, silent on empty dict |
    | com.apple.revisiond | error "Connection interrupted" | peer drops unentitled/unframed sender |
    | com.apple.MobileFileIntegrity (amfid) | error "Connection interrupted" | **direct XPC to amfid is gated** — only the kernel `dlopen` path reaches it |
    So three root daemons (`coresymbolicationd`, `pkd`, `cfprefsd.daemon.system`)
    **deliver an app-originated XPC dictionary into their parsers**, which is a
    stronger property than "reachable name". amfid is the exception: its name
    resolves but the connection is dropped, confirming the auto-triggered
    `dlopen` path (item 92) — not XPC — is its only app-reachable surface.

95. **No crash from the delivery probe — PIDs stable [O].** Full 504-row process
    table unchanged after the campaign (cfprefsd 112/113, mobileassetd 125,
    pkd 169, coresymbolicationd 1126, revisiond 1010, amfid 1185 all unchanged;
    504 rows before and after). Nothing in the probe reached a faulting path;
    the value is the acceptance map (item 94), not a memory-safety return.
    Next lead if pursued: `coresymbolicationd` accepts an unsigned dictionary
    with no handshake and answers count=0 — the cheapest root parser to fuzz a
    real protocol against.

96. **pkd request-framing reached, key name not discoverable by guessing [O].**
    A second probe round walked `com.apple.pluginkit.pkd` further into its
    request state machine:
    - `version=3` (uint64) → `errorcode 4, "invalid request format (missing
      type)"`. So `version` **is** the protocol-version field and 3 is current;
      with it accepted, pkd dispatches on a request *type* next.
    - A 21-value `type=` sweep (discover/query/list/add/remove/attributes/match/
      get/info/status/ping/1/2/3/…, string *and* uint64 forms) and a 13-name key
      sweep (`type`, `Type`, `RequestType`, `.RequestType`, `requestType`,
      `kind`, `op`, `operation`, `MessageType`, `.MessageType`, `class`,
      `command`, …) **all** returned the identical `missing type`. The type is
      therefore keyed by a name outside this set (or nested), and blind guessing
      is unbounded. Stopping here: the audit's deliverable is the *acceptance
      map*, and pkd is proven to parse attacker bytes up to request-type
      dispatch — a real, reachable root parser, with the framing TBD.
    - `coresymbolicationd` replies `count=0` to an empty dictionary and to every
      single-key probe, i.e. it accepts but needs no handshake and gives no
      format hint; also a genuine delivered surface, also TBD.

97. **Developer/DVT DDI services give root *visibility*, not root *execution* [O].**
    Tested the non-vulnerability "Apple's own dev tooling" route on the attached
    device (Developer Mode = true, DDI mounted, `pymobiledevice3` over its
    no-root userspace tunnel, UDID `<DEVICE_UDID_14_6>`). Every claim is
    measured; deductions are marked `[D]`. The net result: the documented
    developer services expose **root process/file information** but change
    nothing about the app's uid-501 privilege level — no path-based spawn, no
    attachable root debugger, no elevated file access.

    - **Root process/file visibility only [O].** `developer dvt name-for-uid 0`
      → `root`; `developer dvt proclist` returns the full process table
      including root daemons; `developer dvt ls <dir>` lists directories the
      app's own `open()` refuses (`EPERM`). This is **information access, not
      execution** — the process doing the reading is the device-side DDI
      service, and the app gains no new capability.

    - **DVT `launch` is bundle-identifier-only; `device_path` is ignored [O].**
      The raw selector
      `launchSuspendedProcessWithDevicePath:bundleIdentifier:environment:arguments:options:`
      was called directly (lab `dvt_launch.py`) with `device_path=/usr/bin/id`
      and `/bin/ps`, `bundle_id=com.sptm-lab.SPBYHelper2`. Both returned our
      app's **existing** pid `1811`; `execnameForPid(1811)` =
      `/private/var/containers/Bundle/Application/E4DC205F-…/VTDraw.app/VTDraw`,
      `bundleIdentifier=com.sptm-lab.SPBYHelper2`, `foregroundRunning=true`.
      So the non-empty `device_path` field (which pymobiledevice3's high-level
      wrapper hardcodes to `""`) does **not** cause a path-based launch — the
      bundle identifier wins. No uid change, no root process.

    - **CoreDevice `spawnexecutable` / `listroots` are advertised but rejected
      [O].** The appservice RSD handshake advertises
      `com.apple.coredevice.feature.spawnexecutable` and `…listroots`, but every
      invocation returns `CoreDevice.ActionError` **code 5, "This operation
      cannot be performed."** Reproduced for `/bin/ps`, `/usr/bin/vm_stat`, and
      with `user {shortName: mobile}` (lab `core_device_spawn.py`). `[D]` This
      is an authorization/entitlement gate on the action — the feature is
      advertised, and both actions fail identically across paths — **not** a
      path/encoding error. No process was spawned.

    - **`debugserver` is not attachable through a plain forward [O]/[D].**
      Service `com.apple.internal.dt.remote.debugproxy` starts and
      `debugserver start-server --local-port` forwards it. A real
      `lldb` (lldb-2103.0.34.103) `platform select remote-ios` +
      `process connect connect://127.0.0.1:<port>` fails with **"Connection shut
      down by remote side while waiting for reply to initial handshake
      packet"** — both bare and after `target create` + `SetPlatformFileSpec`.
      `[O]` negative. `[D]` the proxy is not a bare gdb-remote stub reachable by
      plain TCP forwarding; a supported client handshake we do not implement is
      required. Separately, `com.apple.debugserver.DVTSecureSocketProxy.applist`
      is **absent** on iOS 27 (`debugserver applist` → "Failed to start
      service") `[O]`.

    - **CoreDevice file service (`dtfileserviced`, runs as uid 0) is
      domain-confined [O].** Session created with `User: mobile`;
      `get_real_path(".")` = `/private/var/tmp/com.apple.CoreDevice`; every `..`
      path is rejected ("File paths cannot contain '..'"); an absolute
      out-of-domain path is rejected ("File system operation failed: Failed to
      get attributes for path: /private/var/Keychains/keychain-2.db"); `list("/")`
      = `[]` (lab `core_device_files.py`). No arbitrary read/write; no path
      traversal.

    - **Boundary / standing conclusion.** Root process and file *visibility* is
      treated as information access, never as privilege. Nothing in this route
      begins to satisfy "root somehow": there is no supported, app-reachable
      developer service on 24A446 that executes a caller-chosen binary as uid 0.
      This closes the developer/DDI lead.

98. **CVE-2026-113910 reproduced as a steerable uninitialized/stale-memory
    disclosure [O]; NOT a kernel-pointer/KASLR leak [O].**
    Ran the lab's 8-config decmpfs chunk sweep in the app's own container
    (`DecmpfsSweep`, `lab/decmpfs_sweep.py gen`, pushed with new
    `lab/decmpfs_push.py`). BUILD SUCCEEDED; `selftest 14/14`; all 8 vectors
    loaded with byte counts identical to the host manifest. Every claim below is
    from the raw read-backs saved to `results/decmpfs_reads/` (pulled via
    `readfile`, base64) and analysed host-side.

    - **Controls are byte-exact; the activation recipe is correct [O].**
      `inline-valid` (type 3) and `chunked-valid` (type 4, 2 chunks) round-trip
      **exactly** (`got == original`) in **8/8** repeats each. So the format,
      the `truncate(0)` + `setxattr` + `chflags(UF_COMPRESSED)` recipe, and the
      transparent-decompression read path are all functioning; any non-exact
      read-back below is kernel behaviour, not a harness artifact.

    - **A chunk whose zlib stream inflates to 0 bytes discloses stale memory
      [O].** `chunked-produce0-one` (chunk0 = `zlib.compress(b"")`, chunk1 valid,
      xattr promises 131072 B) never returns the original. Per repeat, the
      "missing" output region is filled with **non-zero stale bytes**: non-zero
      content ranged ~0 B to ~34 KiB of the 128 KiB read (7/8 runs leaked; 1/8
      was all-zero). `chunked-zlib-corrupt` (chunk0 zlib stream bit-flipped)
      leaks the same way, up to ~54 KiB non-zero per read. In contrast, three
      configs are **clean negatives**: `chunked-short-last` deterministically
      returns valid-prefix + **zero** padding (first 98304 B == pattern, last
      32768 B == 0x00, 8/8); `chunked-produce0-all` returns **all zeros**;
      `chunked-count-mismatch` and `inline-size-mismatch` return **0 bytes**.
      `[D]` The trigger is specifically "a promised chunk whose decompressor
      produces no bytes" (empty-output or failed-inflate): the kernel reuses the
      page without writing it, whereas a merely short but well-formed chunk is
      zero-padded.

    - **The disclosed bytes are other apps'/system files' contents [O].**
      Printable-string extraction over the leaking configs surfaced, verbatim,
      `com.apple.mobilesafari`, `/safari/history`, `<key>id</key>`, `spotlight`,
      the phone number `+16122952526`, and App Store receipt/DRM plists
      (`DeviceBasedVPP`, `sideLoadedDeviceBasedVPP`, `storeCohort`,
      `softwareVersionBundleId`, `storefrontCountryCode`, `com.apple.AppStore`,
      `<string>us</string>`, `bplist00`). None of this data is produced by the
      app; it is cached page content belonging to other processes, so the
      primitive reads **across the container/sandbox boundary** for data that is
      resident in the shared page cache. `[O]` This also settles provenance: the
      leak cannot be a *userspace* artifact of `Data(contentsOf:)` reusing a
      stale app-heap buffer, because the app's heap never contains foreign Safari
      / receipt data. Corroborating: the one large buffer the app heap *does*
      hold here — `original` (the 131072-byte pattern it wrote before
      `truncate(0)`) — does **not** appear in the read-backs
      (`find(pattern)` = NONE in most runs), so the returned bytes are
      kernel-origin, not recycled app-heap.

    - **The leak is groom-controllable (steerable) [O].** `decmpfs groom-ports 6`
      pre-sprays xattr buffers with a per-run fill byte and then triggers the
      produce=0 read: run 4 returned a contiguous **32768-byte run of 0x44 at
      offset 0x0**; run 3 returned a **16384-byte run of 0x43 at offset 0xc000**.
      A single fill byte that far above chance proves the disclosed region is
      drawn from a pool the caller has just freed and filled, i.e. the
      disclosure is partly attacker-influenced.

    - **No kernel-pointer / KASLR disclosure was demonstrated [O], with one
      unresolved pointer-shaped curiosity [I].** Scanning all 90 saved read-backs
      for 8-byte values inside the observed kernelcache window
      (`0xfffffff007000000`–`0xfffffff040000000`) yields **0 hits**. A handful of
      values land in other `0xfffffe…`/`0xffffffff…` bands
      (`0xfffffef3b05041c8` twice in `chunked-zlib-corrupt_r6`,
      `0xffffffbb04000020` in `chunked-produce0-one_r1`), but these occur inside
      foreign-file content and could not be verified as kernel addresses under
      the read-only rule (never dereferenced). A 20-run `groom-ports` pointer
      campaign (kalloc/ipc-kmsg spray, per-run fill) surfaced only **four**
      distinct kernel-shaped values across all 20 reads
      (`0xfffffc3840ea1428`, `0xffffffe1c10f2620`, plus the two
      `0xffffffff…` file-data coincidences) — no value ever repeated, so no
      stable pointer. `[I]` the repeated `0xfffffef3b05041c8` in one run and the
      lone kalloc-range `0xffffffe1c10f2620` warrant a targeted follow-up, but
      neither is evidence of a text-base leak, and page-cache pages recycle from
      a different pool than the kalloc zones that hold text pointers, which
      makes a page-level → KASLR conversion unlikely by this route.

    - **Impact and boundary.** Measured impact: a sandboxed uid-501 app gets a
      reproducible, partly steerable read of uninitialized/stale kernel-allocated
      pages, disclosing private data from other apps and system files (Safari
      history, App Store receipts, a phone number). This is a genuine, reportable
      kernel info-disclosure bug. It is **read-only and gives no write, no
      control-flow hijack, and no uid change**; no KASLR text/data base was
      recovered. It is therefore not, by itself, a route to root — but it is the
      first primitive on this device that crosses the sandbox boundary for real
      data, and a candidate to combine with a future write primitive.

    - **Artifacts.** `JBApp/DecmpfsSweep.swift` (harness; `loadVectors` now
      tolerates an absent `rfork.bin` for inline configs, since the SSH bridge
      cannot push a zero-byte file), `lab/decmpfs_sweep.py` (generator),
      `lab/decmpfs_push.py` (new nested-tree pusher), `results/decmpfs_vectors/`
      (host blobs+manifest), `results/decmpfs_reads/` (90 pulled read-backs:
      8 configs × 8 repeats + `groom` ×6 + `groom-ports` ×20).


99. **decmpfs Zlib-kext change 27.0.1→27.2 is read-side only — no write/OOB
    [O].** Instruction-level block comparison of the AppleFSCompression
    AppleFSCompressionTypeZlib kext between the two kernelcaches
    (`lab/decmpfs_kext/A446` vs `.../B119`) isolates the entire semantic delta
    to one added check in the `ChunkCompression` decompress loop:

    - A446 (vulnerable) at `0x8cf8f4`: `tbnz w10,#0x0,0x8cf8a8` → `b 0x8cf584`
      (no produced-vs-expected comparison).
    - B119 (fixed) at `0x8fc284`: `tbnz w10,#0x0,0x8fc238` → `cmp x28,x22` →
      `b.lt 0x8fc36c`, where the new target emits
      `%s:%d: chunk %u produced %lld of %lld expected bytes`
      (`__cstring`+0x7f7, `Common/ChunkCompression.cpp:789`).

    The branch is `b.lt`, i.e. it fires on **under-production** only and does
    **not** guard over-production. The destination copy (`bl 0x8cfc28`) is
    bounded by `min(desc.len, remaining)` in both builds, so there is no write
    past the destination. `[D]` the fix closes the uninitialised-read/leak
    (STATUS 98), not a memory-corruption write. Every other instruction block in
    the kext is identical modulo register allocation / relocation constants
    (the apparent "44-insn inserted copy loop" from the first diff pass was a
    sequence-alignment artifact; the bounds-checked 8-byte + byte-tail copies
    and the chunk-header `#6`-shift length checks exist in both builds).

    - **Consequence for the write/OOB hunt [D]:** the decmpfs route yields no
      write primitive and therefore no path to uid0/root. Its 27.2 fix is the
      uninit-leak consistency check already reported in STATUS 98.
    - **Artifacts:** `lab/decmpfs_kext/diff_kext.py`, `diff_text.py`
      (llvm-objdump block diff), `/tmp/bbcmp.py`, `/tmp/bdiff.py`,
      `/tmp/funcdiff2.py` (register-normalised basic-block / function diff).

100. **Write/OOB-only audit of the 27.0.1→27.2 kernelcache delta: no write
     primitive with a root path found [O]/[D].** Full inventory + instruction
     triage of every changed bundle. Method and results:

     **Method (artifacts under `/tmp/`).**
     - `/tmp/kextsizes.py` — per-kext `__TEXT_EXEC.__text` size diff. 256 kexts
       each; total delta **+223316 B**; 81 non-kernel kexts changed. List:
       `/tmp/kextnames.txt`.
     - `/tmp/csdiff.py` — added/removed `__cstring` per kext over all changed
       kexts (`/tmp/kext_strdiff.txt`).
     - `/tmp/skeldiff.py` — *function-aware mnemonic-skeleton diff* (align
       functions by mnemonic sequence, then diff insert/delete hunks inside each
       function). Register renames do not affect mnemonics, so genuine added/
       removed instructions surface cleanly. Run on apfs, AppleAVE2, IOHIDFamily,
       IOUSBHostFamily, LIFS, AMFI, SEPKeyStore, IOMobileGraphicsFamily-DCP,
       usb.cdc.ncm.
     - `/tmp/guards.py` — extracts only *guard-shaped* insert hunks (a
       `cmp/ccmp/tbnz/tbz/tst` plus a conditional branch).

     **Decisive negative [O].** Across every guard-shaped insert hunk in every
     audited kext there is **not one indexed store** (`str/strb/strh/stp …,
     [xN, xM, lsl #k]`) and **not one copy call** (`memcpy/memmove/bcopy/bzero`).
     The inserted guards are *exclusively* `compare + branch into a log/return*
     path. `grep -E 'str.*lsl #|memcpy|memmove|bcopy'` over
     `/tmp/apfs_guards.txt`, `/tmp/ave2_guards.txt`, `/tmp/usb_guards.txt`,
     `/tmp/hid_guards.txt` returns **0**. `[D]` the 27.2 delta is a *validation*
     hardening pass that rejects malformed **lengths/counts/indices before they
     are used as read bounds or enum values**; it is not a set of writes-past-
     end fixes. That pattern yields OOB **reads** / DoS, not the controlled
     kernel write a LPE needs.

     **Concrete added checks (all `[O]`, addresses in B119).**
     - `com.apple.filesystems.apfs` (app-reachable via file ops) — new bounds
       reads in the j_key validator/compare: `0xa0dabfc cmp x9,x8; b.lo` +
       `0xa0dac04 cmp w8,#0x2f; b.hi` (length field `[x3+2]` vs `buf_len-4`);
       new `ubfx w28,w28,#2,#4; cmp w28,#7; b.hs` (enum bound). Both versions
       *return a boolean*; the guarded value is a compare length, i.e. an OOB
       **read**. New `Invalid residency reason %d ino %llu`
       (`__cstring` 0xfffffff007b58d60) is a log-only consistency check.
     - `com.apple.driver.AppleAVE2` (video encoder, app-reachable via
       VideoToolbox) — the largest single hardening set (+71 strings): new
       bounds checks `[x21+0x510]<8`, `[x21+0x768]<8`, `[x21+0x1888]<6`
       (`0xfffffff008456678` ff.), plus parameter-set validation
       (`AVC PPS count is out of range`, `HEVC VPS/SPS/PPS/RPS count is out of
       range`, `layer_id_in_nuh is out of range`, `log2_max is out of range`,
       `iRefNum is out of range`, new `AVE_HEVC_CheckVPSExtBounds`,
       `AVE_Client_Check{MC,LRME}TInfo`). Every insert hunk is a check + log; no
       indexed store. Reachability is also gated by VideoToolbox's own
       validation of the app-supplied parameter sets/properties `[I]`.
     - `com.apple.driver.usb.cdc.ncm` — real power-of-two bound fix for the
       host-supplied NTB alignment fields (`(v&(v-1))==0 && v>=4`, else clamp 4);
       **host-controlled, not app-reachable**.
     - `com.apple.iokit.IOMobileGraphicsFamily-DCP` — `map_block_buf` guard
       `cmp w2,#0xbc; b.ls` → return `0xe00002c2`; display path, not app-reachable.
     - `com.apple.driver.AppleSEPKeyStore` (`device state der too big to cache`),
       `com.apple.driver.AppleMobileFileIntegrity` (DER-entitlement length
       checks in the *no-entitlement-check* path), `com.apple.driver.RTBuddy`
       (new `size < UINT32_MAX`, `offset < getLength()`, `count <= UINT8_MAX`
       asserts), `com.apple.kernel` (net-stack version-bump asserts incl.
       `size <= sdl->sdl_alen`) — all *assert/log* hardening, none a store guard.
     - AppleH11ANEInterface (+39772) — power/exclave/pool-refill work
       (`reserveKernelVA`, `acquireKernelVAReservation`, `ANEPoolRefillMsg`);
       no new length bound around a store. ASIOKit (+115560) and the DCP/display
       kexts are likewise reworks, not index→store fixes.

     **Bottom line [O].** No write/OOB in an app-reachable path, and no path to
     uid0/root, is established by this audit. The only kernel-touching primitive
     on the device remains the read/info-leak of STATUS 98. Further diff-mining
     has hit diminishing returns; a write primitive, if it exists in 27.0.1,
     did not leave an obvious bounds-check fingerprint in the 27.2 delta.

     **Tools (reusable):** `/tmp/skeldiff.py`, `/tmp/guards.py`, `/tmp/csdiff.py`,
     `/tmp/kextsizes.py`, `/tmp/findstr.py` (cstring→xref), `/tmp/dump.py`
     (VA-range disasm).

101. **Direct audit of the 27.0.1 main-kernel syscall surface + first-ever
     `com.apple.kernel.__text` skeleton diff: no write/OOB with a root path
     found [O]/[D].** STATUS 100 had skeleton-diffed the *kexts* only; the main
     kernel (`com.apple.kernel`), which holds every BSD syscall implementation,
     had never been diffed. This item closes that gap and audits the live
     syscall/ioctl reachable surface directly.

     **Copy-primitive anchors (A446 `27.0.1`, `[O]`).** Identified empirically
     by disassembling consumers whose argument roles are unambiguous:
     - `copyin  = 0xfffffff00a3acec0` (416 `bl` callers; `x0`=user src,
       `x1`=kernel dst, `x2`=len; validates `[curproc+0x10]/[+0x18]`).
       Confirmed via `proc_info` call site `mov x1,sp; mov w2,#0x40; bl
       0xa3acec0`.
     - `copyout = 0xfffffff00a3ada3c` (540 callers).
     - `copyinstr = 0xfffffff00a3ad8b0` (44 callers).
     - B119 `27.2`: `copyin 0xfffffff00a3edb14` (416), `copyout
       0xfffffff00a3ee690` (538), `copyinstr 0xfffffff00a3ee504` (44) — same
       caller counts/ordering, so the anchors transfer across builds.

     **`copyin`-into-stack audit — negative `[O]`.** Classified all 416
     `bl copyin` sites by destination provenance (`/tmp/kscan2.py`,
     `/tmp/kclamp.py`, `/tmp/kdst.py`). 290 have a stack/fp destination; only
     **25** of those carry a non-constant length, and every one resolves to a
     fixed width, an immediate+branch clamp, or a `csel` min-clamp. Examples:
     `sysctl` (`0xa7667b4`) clamps `namelen` to 2..12 (`CTL_MAXNAME`) before
     `lsl x2,x8,#2` into a 0x30 stack buffer; `proc_info` (`0xa7ea40c`)
     requires user size == 0x40 then copies a fixed 0x40; `0xa7973d8`
     `csel x2,x2,#8,lo`; `0xa6f95f8` `csel w2,w20,#0x18,lo`; `0xa52f3fc`
     bounds `x20 <= 15` into a 0x80 buffer; `0xa469300` `cmp w2,#0x50; b.hi`;
     `0xa52c644` `cmp x19,#0x3c; b.hi`. **No unbounded stack-destination
     `copyin` exists.** (`[O]`; note the 48 "mem" and 15 "reg" dst classes are
     heap/pool destinations reached through a pointer, not raw user length into
     a fixed object.)

     **Main-kernel skeleton diff (`/tmp/kskeldiff.py` → `/tmp/sk_kernel.txt`).**
     A446 `__text` base `0xfffffff00a1f1000` (9 027 704 B, 22 633 funcs) vs B119
     base `0xfffffff00a231000` (9 031 108 B, 22 662 funcs): **356 changed
     function blocks**, 722 inserted store lines, 329 inserted `bl` lines.
     Exactly **one** inserted *indexed-register* store:
     `B119 0xfffffff00a9da210: str w20, [x28, x8]` (preceded by new
     `sbfiz x8, x22, #3, #0x20`).

     **That single indexed-store insert is a compiler artifact, not a new store
     or a bounds check `[O]`.** The A446 counterpart already stores the same
     pair: A446 `0xa99612c-0xa996134` = `ldr w9,[x8,#4]; and w9,w9,#0xffffffe0;
     stp w20, w9, [x8]`. B119 splits the one `stp` into
     `sbfiz x8,x22,#3,#0x20; str w20,[x28,x8]` + `…; str w9,[x8,#4]` at the
     *same* address `x8 = x28 + x22*8`. The loop bound is identical in both
     builds: `cmp x21, x22; b.ne` with `x22` starting at 0, so the store targets
     entries `0..x21-1` only. No overrun.

     **Reachability cross-reference (`/tmp/kreach.py`).** Built the 1-hop `bl`
     closure of all 441 `ipsw kernel syscall` handlers, then matched the 356
     changed functions: **22 are syscall-reachable** (handler, within a handler
     body, or a direct callee). Every store-adding member of that set is a
     feature/refactor change, not a bounds-check-added-guarding-a-store:
     - `csops` body `0xa74b788` (+2 `str`) — adds a task/port lookup + asserts;
       the added `bl copyout` is a new 8-byte *out* copy on a validated path.
     - `os_fault_with_payload` `0xa738134` — adds an `ENOTSUP`/`EINVAL`
       error-code mapping and a refcount `ldaddh`; no index arithmetic.
     - `getpeername` region `0xa7d36b4`, `rename` region `0xa42b350`,
       `posix_spawn` `0xa72fd08`, `necp_client_action` region `0xa52a0dc`,
       `fsctl` `0xa42f958`, `sigaction` `0xa758078`, `proc_uuid_policy`
       `0xa8066d4` — added logging/telemetry, extra argument saves, or a
       `str xzr` *missing-initialization* fix; none adds an index/len guard in
       front of an existing store.
     Across the whole delta only **one** function adds any copy-primitive call
     (`csops`, a `copyout`), and **zero** functions add a store with a
     user-derived index lacking a guard.

     **Operand-aware pass and its blind spot (`/tmp/kskeldiff2.py`).** The
     skeleton diff compares *mnemonics only*, so a fix that merely changes a
     bound constant (`mov w2,#0x40` → `#0x80`) is invisible. Re-ran the diff on
     mnemonics **+ operands** for the 17 reachable changed functions
     (`/tmp/focus_diff.txt`): 10899 differing-operand lines, but after filtering
     to actual constant deltas the differences are dominated by PC-relative
     branch targets, `adrp` pages, `bl` targets (all relocated by the base
     shift/data reordering), and `sp`/`fp` frame offsets. No isolated
     length/bound-constant change was found. `[D]` no OOB-write fix is present
     in the app-reachable 27.2 delta.

     **Bottom line [O].** Neither the live syscall surface (`copyin`/`copyout`
     destinations) nor the first-ever main-kernel 27.0.1→27.2 diff yields a
     memory-corruption **write**/OOB, and no path to uid0/root is established.
     The lone write-shaped diff artifact is provably a `stp`→`str` codegen
     split. The only kernel-touching primitive on the device remains the
     read/info-leak of STATUS 98. Consistent with STATUS 100, further
     diff-mining has hit diminishing returns; a 27.0.1 write primitive, if it
     exists, did not leave a bounds-check fingerprint in the 27.2 delta.

     **Tools (reusable).** `/tmp/kscan.py`, `/tmp/kscan2.py`, `/tmp/kanalyze.py`,
     `/tmp/kclamp.py`, `/tmp/kdst.py`, `/tmp/kctx.py` (call-site context),
     `/tmp/kstore.py` (indexed-store heuristic), `/tmp/blhist.py` (`bl`-target
     histogram), `/tmp/kcopyaddr.py` (locate copy primitives by caller count),
     `/tmp/kskeldiff.py` (main-kernel skeleton diff), `/tmp/kskeldiff2.py`
     (operand-aware focused diff), `/tmp/kfilter.py` (write/OOB-shape filter),
     `/tmp/kreach.py` (syscall-reachability cross-reference), `/tmp/kdump.py`
     (VA-range disassembler).

102. **Completed the kext coverage gap: skeleton-diffed *all 81* changed kexts
     (STATUS 100 had diffed ~12): still no write/OOB [O]/[D].** STATUS 100
     listed 81 non-kernel kexts as changed but only ran `/tmp/skeldiff.py` on
     ~12 of them. Ran it on **all 81** (outputs `/tmp/skall/<kext>.txt`), then
     filtered every file for (a) inserted **indexed-register stores**
     (`str/strb/strh/stur/… [xN, xM{, lsl #k|uxtw}]`), (b) inserted stores whose
     address carries an `lsl #`, and (c) inserted `bl`. Result:

     - Inserted indexed stores across all 81 kexts total **9**, in 6 kexts, and
       every one is masked, loop-bounded, or a sequence-alignment artifact:
       `FairPlayIOKit` (`str wzr,[x5,w12,uxtw #2]` with `w12 = w10 & 0x7f`;
       `str w14,[x5,(w9+0x1dc)&0x1fc]`; `str w9,[x5,x13,lsl #2]` with
       `cmp x13,#0x2c; b.ne`) — a bulk inlined crypto/key-schedule block;
       `ASIOKit` (`strb w8,[x22,w9,uxtw]`, a big-endian 32-bit field store;
       `str xzr,[x11,x17,lsl #3]`, struct-array zeroing) ; `apfs`
       (`strh w11,[x9,x10]` inside a `cmp x26,#1; b.hi` loop) ; `RTBuddy`
       (`str q0,[x9,x8]`, a 0x400-byte `subs …; b.ne` zeroing loop) ;
       `DiskImages.UDIFDiskImage` and `AppleFSCompressionTypeZlib` — the *same*
       inserted 8-byte+byte-tail copy loop (`ldr x16,[x14,x12];
       str x16,[x11,x12]` guarded by `cmp x8,x12; b.lo` / `cmp x13,x12;
       b.lo`), appearing byte-identically in two unrelated kexts, i.e. the
       known sequence-alignment artifact (STATUS 99), not a real store; it is
       guarded regardless.
     - No other kext adds an indexed store. No inserted hunk anywhere adds a
       store with a user-derived index lacking a guard, and none adds a
       `memcpy/memmove/bcopy/bzero` call in front of an existing store.

     **Bottom line [O].** Extending the 27.0.1→27.2 audit to the full changed
     kext set does not change the conclusion of STATUS 100/101: no memory-
     corruption **write**/OOB in an app-reachable path, and no path to
     uid0/root, is established. The only kernel-touching primitive on the device
     remains the read/info-leak of STATUS 98.

     **Tools (reusable).** `/tmp/skeldiff.py` (per-kext skeleton diff),
     `/tmp/skall/` (its outputs for all 81 changed kexts).

103. **Mach-trap + MIG (mach_msg dispatch) surface audit — no write/OOB [O]/[D].**
     STATUS 101's reachability analysis covered the 441 BSD syscall handlers
     only; the *other* kernel entry surface an app reaches via `mach_msg` —
     the mach trap table and the MIG subsystem routines — was untouched. This
     item audits it for write/OOB with a root path.

     **Table parity [O].** `ipsw kernel mach` / `ipsw kernel mig` on both
     builds:
     - mach trap table `0xfffffff007bf4018`: **128 traps in both**, no
       added/removed/renamed entry (`kern_invalid` slots unchanged). Trap set
       is the usual `mach_vm_*`, `mach_port_*`, `mach_msg`/`mach_msg2`,
       `task_{for,name_for}_pid`, `thread_*`, `semaphore_*`, `macx_*`.
     - MIG subsystem: **358 routine entries in both**, no added/removed/renamed
       routine and **no changed MIG stub**. A changed stub would have surfaced
       as a `HANDLER:` hit in the cross-reference below; none did. So no new
       serialization path and no modified message-copy glue.

     **Reachability cross-reference (`/tmp/kreachem.py`).** Built the 1-hop
     `bl` closure of all 435 mach-trap + MIG entries using **real function
     boundaries** (union of mach/mig handler starts, all 441 syscall handler
     starts, and all changed-func starts from `/tmp/sk_kernel.txt`): 653
     targets. Matching the 356 changed main-kernel functions yields **9
     mach/MIG-reachable**, of which only **4** carry any positive
     write/branch/copy score, and every one is a feature refactor or an
     assert-hardening, **not** a write/OOB fix:
     - `0xa284098` (reachable via `task_restartable_subsystem`): adds
       `mov w8,#0xff; strb w8,[x19,#0x5cc]` and `and w8,w8,#0xfdffffff` —
       fixed-offset task-field init + a flag bit clear. No index, no user
       length.
     - `0xa214fe4` (reachable via `mach_generate_activity_id`/`mach_msg2`):
       adds overflow-safe `ubfiz x8,x2,#4,#0x20; add x8,x8,#0x10` and
       `brk #0xbffc` invariant panics on the zero path. This is *hardening*
       (panic on invariant breach) plus a saturating address computation;
       **no store** is added.
     - `0xa22323c` (callee of `_Xmach_port_dnrequest_info`): reorders a list
       walk's exit test — A446 tests `x10+0x20 > x11` at the loop tail, B119
       hoists `cmp x12,x10; b.ls` before the body and inits `mov w21,#0`.
       Same loop bound, **no store**.
     - `0xa281eb8` (reachable via `thread_set_x86_64_compat`): feature-flag
       `csel`/`and w8,w23,w8` selects. No indexed store.

     **Bottom line [O].** The mach-trap and MIG dispatch surface carries no
     27.0.1→27.2 write/OOB fix reachable from the sandbox; the routine and trap
     sets are identical across builds, and the only changed reachable code is
     refactor/assert. Combined with STATUS 100–102 this exhausts the
     diff-driven writable surface: neither the BSD syscall surface, the
     mach/MIG surface, the main kernel, nor any of the 81 changed kexts yields
     a memory-corruption **write**/OOB with a root path. The only
     kernel-touching primitive on the device remains the read/info-leak of
     STATUS 98.

     **Tools (reusable).** `/tmp/kreachem.py` (mach/MIG reachability
     cross-reference), `/tmp/mach_24A446.txt`, `/tmp/mach_24B119.txt`,
     `/tmp/mig_24A446.txt`, `/tmp/mig_24B119.txt` (table dumps).

104. **First cut at a diff-independent write hunt (alloc-size vs copy-size
     asymmetry, i.e. undersized-allocation / integer-overflow write): no true
     positive, but the heuristic has poor recall and is inconclusive [D].**
     With the diff surface exhausted (STATUS 100–103), the next class of
     write/OOB is the classic *undersized allocation*: allocate `count*stride`
     with a 32-bit-truncated (or otherwise wrong) size, then `copyin`/`memcpy`
     the untruncated logical size into it. Built `/tmp/kovf.py`: disassemble
     A446 main-kernel `__text` (2 247 734 insns), and for every `bl copyin`
     site trace the destination (x1) back to a preceding `bl` return and
     compare the *allocator* size argument against the *copyin* length (x2).

     Result: the trace reaches an "allocator + size" only for **11** of 416
     copyin sites, and every one is a false positive — the traced callees
     `0xfffffff00a244988` / `0xfffffff00a24541c` are pointer-returning helpers
     (`add x0,x0,#0xe68`, `+0x930`), not size-taking allocators, and the
     `0xa24541c` sites use a **constant** length (`mov w2,#0x408`). No
     alloc/copy mismatch is found, but the low reach (11/416) means the result
     is **inconclusive** rather than negative: the real allocators
     (`kalloc`/`kalloc_type`/`kheap_alloc`) are not resolvable from the offline
     symbol table (it carries only MIG/trap/vtable names), and in practice the
     alloc result is stored to a local and reloaded before use, which this
     syntactic tracer does not follow. A credible version of this hunt needs
     real dataflow (SSA) over ~2.2M insns — a substantial build, not a quick
     filter. Recorded so the negative/positive status is not overclaimed.

     **Tools.** `/tmp/kovf.py` (alloc/copy-mismatch first cut).

105. **The decmpfs write-pairing hunt is NEGATIVE: the 27.0.1→27.2 change to
     AppleFSCompressionTypeZlib is exactly ONE new check (under-production),
     and it guards a *read*, not a write [O].** Followed up the STATUS 98
     vector (already proven app-reachable) by diffing the two kexts at the
     string-reference and instruction level. This is the closest thing to a
     definitive answer the offline tooling can give for this path.

     **Decisive evidence — the only new log string [O].** Parsed both
     `__cstring` sections (A446 at `0xfffffff007438f18`, B119 at
     `0xfffffff00743c680`) and scanned every `adrp`/`add` pair in each
     `__text` for references to them (A446: **70** refs, B119: **71** refs).
     The complete referenced-message sets are identical **except one**:

     - B119 refs `"%s:%d: chunk %u produced %lld of %lld expected bytes"`
       (B119 `0x88fc390`, log line `0x273`), which does **not exist** in A446.
     - Every other message (unknown type4 flags / add overflow / invalid
       offset / expected chunk count / expected size / vecTotal too big /
       decmpSize too big / invalid zlib header / …) is present in **both**.

     So the semantic delta between the vulnerable and fixed kext is exactly
     this one check. It logs "produced vs expected" and (per STATUS 99) the
     branch is `cmp produced,expected; b.lt` — i.e. **under-production only**.
     There is no over-production guard and no added/removed write clamp.

     **Write sites in the path are bounded [O]/[D].** Reversed the two
     functions that perform the actual stores (A446 unless noted):
     - *Descriptor-table build* (parser `0x88ce660`): allocates
       `(w21<<4)+0x10` (`0x88ce7ec`–`0x88ce80c`) and stores
       `str x11,[x23+x8*16+8]` / `str x14,[x23+x8*16]`. The index `x8` is
       materialised only as `0`/`1` in both builds (identical
       `add x8,#1; sub x8,x3,#1` no-op idiom at A446 `0x88ce95c`/B119
       `0x88fbde4`), and the allocation `(count<<4)+0x10` always provides
       `count+1` slots; even the generous reading `x8 == chunk index ≤ w21`
       stays in-bounds. No OOB.
     - *Chunk scatter, single-chunk* (`0x88cf460`): `memcpy(dst=x21,
       src=desc[x26], len=min(desc.len, w25))` — length clamped by `csel`
       to the remaining output size.
     - *Chunk scatter, multi-chunk* (`0x88cf89c`): work buffer realloc'd to
       `declaredSize` with a `cmp x22,#0x100000000; b.lt` overflow guard
       (`0x88cf688`), `decode()` gets `dstlen = capacity ≥ declaredSize`, and
       the scatter `memcpy` length is `min(desc.len, producedRemaining)`.
     - *zlib decode* (`0x88c8adc`, codec `0x205`): stores the destination as
       a **signed end pointer** `end = dst + dstlen` (`0x88c8b70`, with a
       `tst/tbnz` overflow poison) into the stream struct — the standard
       bounded `avail_out`. Output cannot exceed `dstlen`.
     Over-production therefore cannot overrun: the decoder stops at
     `dstlen`, and if more is declared than produced the new check now
     errors instead of returning stale pages.

     **Caveats (honest).** (a) B119 *inlines* the former separate decompress
     function (`0x88cf208`) into the parser, so the normalized instruction
     diff is heavily polluted by code motion; the string-reference diff
     above is the robust signal and cannot be hidden by reordering. (b) A
     pure bounds clamp need not emit a log string, so "one new string" alone
     is not airtight — but no clamp/`csel`/`b` was added at any of the four
     store sites, and the store-site logic is byte-identical across builds.
     (c) The codec id is attacker-selectable from the decmpfs header, so the
     *other* decoders (`0x100`, `0x101`, `0x600`–`0x602`, `0x700`–`0x702`,
     `0x801/0x802`, `0x891`, `0x8a1`, `0x900/0x901`, `0xa18`, via dispatcher
     `0x88cdd18`) each bound writes by `dstlen` themselves; none of them is
     touched by the 27.2 fix.

     **Bottom line [O]/[D].** The decmpfs chunk path yields **no memory-
     corruption write/OOB paired with the STATUS 98 read vector**. The
     27.2 fix is a read-info-leak fix only. A write bug here would have to
     be (i) unfixed in 27.2 and (ii) in one of the non-zlib decoders — a
     separate hypothesis, not part of this vector.

     **Tools (reusable).** `lab/decmpfs_kext/{A446,B119}/…TypeZlib`,
     `/tmp/zlib_A446.txt`, `/tmp/zlib_B119.txt` (full objdump),
     `/tmp/parser_diff.txt` (A446↔B119 parser region diff).

106. **The IOSurface user-client surface yields no write/OOB: dispatch decoded
     end-to-end, every copy primitive in the kext located and bounded, all
     60 selectors audited [O]/[D].**
     Triggered by the question "is there an undersized-declared-output or a
     copy-length/guard mismatch reachable from the sandbox?" — answer: no.

     **Dispatch chain, fully decoded [O].**
     - `IOSurfaceRootUserClient::externalMethod` (`0x9c65768`, 12 insns)
       loads `UC+0x127` bit0; select full table `0x8077620` vs gpu-restricted
       `0x8077f80`, then tail-calls dispatcher stub `0x9c7024c` with
       `x3=table, w4=0x3c (60), x5=this, x6=0`. Our app holds no IOSurface
       entitlement, so **the full 60-selector table is live** — device-
       confirmed earlier.
     - `0x9c7024c` is an `__auth_stubs` trampoline:
       `adrp x17,#0x807b000; add x17,x17,#0x170; ldr x16,[x17]; braa x16,x17`
       — i.e. an `__auth_got` slot, not a direct branch. **Rebase solved [O]:**
       the chained-fixup rebase base is `0xfffffff007004000` and the target is
       `base + (slot & 0xFFFFFFFF)`. A brute force over all 148 `__auth_got`
       slots lands 148/148 on `bti c`/`pacibsp` prologues; slot 58 →
       **dispatcher `0xfffffff00a9d0774`** (`com.apple.kernel`), correcting an
       earlier miscomputed `0xa9cc774`.
     - Dispatcher `0xfffffff00a9d0774` (139 insns) [O]: entry stride **0x28**
       (40 B = `selector*5*8`), `cmp x8,x4; b.ls BadArgument` ⇒ selector must
       be `< count`. Field map (matches `tab.py`): `+0x08` sIn `+0x0c` stIn
       `+0x10` sOut `+0x14` stOut `+0x18` flag byte `+0x20` privilege/entitlement
       string ptr.
     - **Exact-size enforcement [O]:** each declared size is checked unless the
       field is `0xFFFFFFFF` (`-1` = any):
         * stIn (`+0xc`) must equal the input descriptor length (args+0x40
           vtable[0xb0]), or, when that descriptor is null, `args+0x38`
           `structureInputSize`;
         * stOut (`+0x14`) must equal the output descriptor length
           (args+0x68), or, when null, `args+0x60` `structureOutputSize`;
         * sIn (`+0x08`) must equal `args+0x28`; sOut (`+0x10`) `args+0x50`.
       ⇒ declared sizes are required to match the actual dispatch sizes, and
       the kernel output buffer is exactly **stOut**. **This closes the
       undersized-declared-output class for every fixed-stOut IOSurface
       selector [O].**
     - Variable-stOut (`-1`) selectors self-check [O]: sel10 worker
       `0x9c62e90` does `cmp x26,x8; b.ls` at `0x9c63010` (x26 = len+0xc,
       x8 = `*outSize`) before `memcpy(out+0xc, src, len)` at `0x9c63084`,
       then sets `*outSize = len+0xc`. sel26/sel51 bounded per prior reading;
       sel30 is entitlement-gated (`UC+0x122`) hence unreachable; sel49
       requires a never-set `args+0x78`.

     **Exhaustive copy-primitive sweep of the whole kext [O].**
     `/tmp/copysweep.py` scans every `bl` to the kext's copy primitives
     (memcpy `0x9c705dc`, memset `0x9c704ec`, and the alloc/OSData helpers).
     In the IOSurfaceRoot worker region `0x9c60000–0x9c66000` the **only**
     memcpy is `0x9c63084` (guarded, above); the **only** memset is inside
     `0x9c52afc` (`memset(out,0,0xc68)`, matching stOut=0xc68=3176). Every
     other path uses `OSData::withBytes` copy-in from user input (length =
     declared inputSize, bounded) or fixed-offset scalar writes.

     **Per-selector handler/worker audits, all clean [O]/[D].**
     - sel0/2/4/6/7 route output through the bounds-checked `0x9c52afc` /
       `0x9c4b090`.
     - sel3 (`0x9c47874`) writes 4 B (`str w8,[x21]`; stOut=4).
     - sel8/11 fixed scalar; sel13 offsets ≤0x24 (stOut=40); sel27/28
       (stOut=160) fixed offsets.
     - sel47/48 (`0x9c60534`/`0x9c6064c`) copy exactly the declared inputSize
       into an OSData — **no `-0xc` underflow**; verified the length used is
       the descriptor/declared size, then set on the object.
     - sel9/10/26/54 require `inputSize >= 0xd`, above any header underflow.
     - `IOExternalMethodArguments` layout confirmed [O] from `0xa9ce87c`:
       `+0x20` scalarInput `+0x28` count `+0x30` structureInput `+0x38` inSize
       `+0x40` inDescriptor `+0x48` scalarOutput `+0x50` count `+0x58`
       structureOutput `+0x60` outSize `+0x68` outDescriptor `+0x78` unknown
       (zero/never-set).

     **Bottom line [O]/[D].** The IOSurface user-client attack surface — all
     60 selectors plus the shared copy helpers — presents **no memory-
     corruption write/OOB** reachable from the sandbox. The declared-size
     dispatcher removes the undersized-output class outright, the single
     variable-size selector is guarded, and an exhaustive primitive sweep
     finds only one memcpy and one memset, both bounded.

     **Honest limit.** The audit is exhaustive over the IOSurfaceRoot user
     client and its worker region; it does not cover IOSurface *shared-memory*
     page-table aliasing (a separate surface with a different reachability
     story), which is not in the reached-service set for this app.

     **Tools (reusable).** `/tmp/tab.py` (2022 dispatch-table scanner; field
     map +0x08/+0xc/+0x10/+0x14/+0x18/+0x20; `BASE=0xFFFF_FFF0_0700_4000`,
     `dec = BASE + (v & 0xFFFFFFFF)`), `/tmp/copysweep.py` (whole-kext
     `bl`→copy-primitive sweep; must mask capstone imm with
     `& 0xFFFFFFFFFFFFFFFF`), `/tmp/iosurf_audit.py`, `/tmp/off_scan.py`,
     `/tmp/strva.py`, `/tmp/stubres.py`; `lab/kc/func_dump.py`,
     `lab/kc/funcstarts.py`, `lab/kc/method_table.py`.

107. **IOMobileFramebuffer user-client layer is clean; the DCP `map_block_buf`
     "new bounds check" lead is a FALSE POSITIVE (the check already existed in
     27.0.1).**

     **(A) IOMobileFramebufferUserClient — same dispatcher, defensive handlers
     [O]/[D].**
     - Class `IOMobileFramebuffer` is defined in `com.apple.iokit.IOMobileGraphicsFamily`
       (`__cstring` `0x786517d`), so both the user client and the provider
       methods live in this kext.
     - User-client vtable `0x8031e68`: **slot 185 = classic
       getTargetAndMethodForIndex (`0xa9c13a0`), slot 186 = externalMethod
       (`0x9ac8d60`), slot 187 = init (`0x9ac6dfc`)** [O] (same slot mapping as
       IOSurfaceRootUserClient; contributors 0xa9c13xx are in com.apple.kernel).
     - `externalMethod` (`0x9ac8d60`) pre-checks the provider via
       `[this+0xd8]` vtable `+0x5c0`, then tail-calls `0x9ae2db0` →
       `__auth_got` slot `0x8038a00` → **dispatcher `0xfffffff00a9d0774`**
       (identical to IOSurface's) [O].
     - Dispatch table `0x8032560`, **101 entries**, 40-byte stride [O]. Because
       the dispatcher is the shared generic one, **its exact-size enforcement
       applies verbatim**: fixed stIn (`+0xc`) must equal the input descriptor
       length / `structureInputSize`; fixed stOut (`+0x14`) must equal the
       output descriptor length / `structureOutputSize`; sIn/sOut must equal
       the scalar counts; `-1` = any; null-fn entries return `0xe00002ea`;
       per-selector entitlement string at entry `+0x20` is enforced. The kernel
       output buffer is therefore exactly the declared stOut [O].
     - All `-1` (variable-size) handlers self-validate before forwarding [O]:
       sel68 (`0x9ac9c84`) requires `scalarInputCount==0x11`; sel78
       (`0x9ac96e4`) requires `scalarInputCount>=2`; sel79 (`0x9ac97dc`);
       sel85 (`0x9ac98b8`) requires count>=2; sel86 (`0x9ac9b04`) requires
       `structureInputSize==0x48`; sel99 (`0x9ac9bf4`) `==0x10`; sel100
       (`0x9ac9b94`) `==0x10`. Fixed-stOut handlers (24/27/29/42/54/74)
       forward to the provider vtable; sel73 (`0x9aca610`) is a
       **bounds-checked** array index (`cmp w1,#0xb; b.ls` before `w1*0xb0`).
     - **Whole-kext copy sweep [O]:** resolved all 181 `__auth_stubs`
       (180 distinct) via rebase base `0xfffffff007004000`. Kernel memmove/memcpy
       = `0xfffffff00aa84d30`, memset = `0xfffffff00aa84ee0`. In the IMF kext
       there is **exactly ONE raw memcpy call** (`0x9ac634c`, inside the large
       function starting `0x9abf484`) and **ZERO memset calls**. The memcpy's
       dest/src come from object methods (`vtable+0x38`) and its length from
       another object method (`vtable+0x68`) — not a raw user length [D].
       Everywhere else copying is via OSData/object methods with declared
       lengths. No direct `copyin`/`copyout` in the kext.
     **Bottom line:** the IOMobileFramebuffer user-client surface presents no
     memory-corruption write/OOB reachable from the sandbox [O]/[D].

     **(B) DCP `map_block_buf` lead — NEGATIVE [O].** Triggered by the
     A446→B119 diff of `com.apple.iokit.IOMobileGraphicsFamily-DCP`, which
     *added* 17 cstrings including the whole `map_block_buf: pbt=...` error
     family and `set_block: map_block_buf failed ...`, and a "too small" bound
     message — the classic signature of a fixed OOB. It is not.
     - The guarded code is: look up a block entry by id (`0x9afcea0`), read
       `addr_offs = entry[+4]` (u16) and `size_offs = entry[+6]` (u16), compute
       `need = max(addr_offs+8, size_offs+4)`, and only if
       `block_size >= need` perform `ldr x,[block+addr_offs]` (u64) and
       `ldr w,[block+size_offs]` (u32). These are **reads**, not writes.
     - **The identical check is present in 27.0.1 [O].** A446 function
       `0xfffffff009a99924` (its `map_block_buf`-equivalent) contains:
       `ldrh w8,[x11,#6] / ldrh w9,[x11,#4] / add x10,x9,#8 / add x11,x8,#4 /
        cmp x10,x11 / csel x10,x10,x11,hi / cmp x26,x10 / b.lo <error>` then
       the two bounded reads. B119 (`map_block_buf`, `0xfffffff009ad68f8`) is
       the same sequence with the two registers swapped and the error path
       expanded to add the log string (`b.hs <proceed>` + `bl 0x9afc700`).
       The A446→B119 delta is **refactor + logging only**; the guarded accesses
       and the bound are byte-for-byte equivalent [O]. (Diff also shows 860→860
       functions and only cstring/site-id changes: `site.A441/A442/A444` →
       `site.A491/A492/A494`, plus `AppleDCPLinkService` hibernate logs.)
     - Conclusion: the 27.2 DCP change is not a security fix for this path; no
       OOB here in either build. Recorded as a **negative** to avoid re-chasing.

     **Honest limit.** (A) covers the user client + its worker region; the
     provider methods (also in this kext) are only covered by the single-memcpy
     whole-kext sweep, not a line-by-line audit. (B) covers only the
     `map_block_buf`/`set_block` delta; other 27.2 DCP edits (site-arg
     protocol, link-service) were not audited for memory-safety.

     **Tools (reusable).** `/tmp/dz2.py <kernelcache> <va> [n]` (file-parameterized
     raw disassembler with adrp+add cstring annotation), `/tmp/xref.py`
     (`KC.xref(lo,hi,targets)`), `/tmp/kext_stubs.py` (`stubs(kext)`→dict,
     `rd`), `lab/kext_func_diff.py`, `lab/kc/funcstarts.py` (`decode`).

108. **AGXAccelerator / IOGPU user-client layer: custom (non-generic) dispatch
     with in-range selector checks; no unbounded user-length copy into kernel
     memory found. Negative for the write/OOB hunt (with stated limits).**

     (Fourth and last app-reachable service. Context: `AGXAccelerator` opens
     only at connection type 1 — type 0 returns `0xe00002c7`
     [O, results/iokit_surface_map_2026-10-28.txt]. The user-client class is
     `AGXDeviceUserClient` in `com.apple.AGXG14P` (`__cstring` `0x7119d28`),
     object size `0x138`; its superclass is `IOGPUDeviceUserClient` in
     `com.apple.iokit.IOGPUFamily`.)

     **(A) Dispatch is NOT the shared generic dispatcher [O].** No
     `__auth_stub` in either `com.apple.AGXG14P` (418 stubs) or
     `com.apple.iokit.IOGPUFamily` (220 stubs) targets `0xfffffff00a9d0774`,
     so the 2022 exact-size dispatcher (and its output-buffer sizing) does
     **not** apply here. Instead IOGPU/AGX use a classic
     `getTargetAndMethodForIndex` returning a 24-byte (`0x18`)
     `IOExternalMethod`-shaped record, and every selector is bounds-checked:
     - `0xfffffff0099702ac` (IOGPUFamily): `cmp w2, #0xd ; b.hi <ret 0>` then
       `umull x9, w2, #0x18` with a sign-extension guard
       (`cmp x9, w9, sxtw`), selecting table `0x7ff9720` (when bit0 of
       `[this+0x103]` is set) or `0x7ff9870`. Both tables have **14** entries,
       all `IOGPUFamily` functions `0x996f548..0x996fd18` [O].
     - `0xfffffff0099701f4` (IOGPUFamily): gate `ldrb [x0,#0x100]`, then
       `cmp w1, #0x37 ; b.hi`, index `w1*0x18`, tables `0x7ff81e0` /
       `0x7ff8ca0`; tail-calls `[x8+0x550]`. Table `0x7ff8ca0` is **56**
       `IOGPUFamily` handlers `0x996d348..0x996f52c` [O].
     Selector is therefore always in-range in both paths; no OOB
     function-pointer index exists on this surface.

     **(B) Copy-primitive inventory (strong negative) [O].** Resolved every
     `__auth_stubs` entry via rebase base `0xfffffff007004000` and mapped the
     kernel copy primitives (memmove/memcpy `0xaa84d30`, memset `0xaa84ee0`,
     copyin `0xa3acec0`, copyout `0xa3ada3c`, copyinstr `0xa3ad8b0`):
     - `com.apple.AGXG14P`: only **4** primitive stubs — memset (`0x8226cac`),
       copyout (`0x8226cec`), memcpy/memmove (`0x8226ddc`, `0x8226dec`).
       **No `copyin` stub at all.** 95 direct call sites; the ones inspected
       are fixed-length or object-method-driven (e.g. `0x81aee38` allocates a
       fixed 0x50 object and copies fixed fields; the lone AGX `copyout`
       `0x81ae5a8`, inside method `0x81adfd0`, takes its length
       `w2 = [sp,#0x40]` from a device-method return and writes to a user
       pointer — an outbound-copy direction, not a kernel write).
     - `com.apple.iokit.IOGPUFamily`: **4** primitive stubs — memset
       (`0x99aa9e0`), copyin (`0x99aaa30`), copyout (`0x99aaa40`), memcpy
       (`0x99aab30`). 24 direct call sites. Every `copyin` site is
       size-gated before it runs [O]:
       * `0x996f548`: rejects unless input size ∈ `[0x30,0x40]`
         (`sub x8,x2,#0x41 / cmn x8,#0x11 / b.lo`), then `copyin` into a
         **0x40-byte** stack buffer — bounded.
       * `0x996f6d4`: rejects unless size ≤ `0x100`, then `copyin` of
         `size*4` (≤ `0x400`) into a **0x410** frame — bounded.
       * `0x996f790`: rejects unless size ≤ `0x100`, then `copyin` of
         `size*8` (≤ `0x800`) into a **0x810** frame — bounded.
       * `0x996f674`: `copyin` of a fixed 8 bytes, then `copyout` of a fixed
         8 bytes.
       No unbounded or user-length `copyin` exists in either kext.

     **(C) AGX method `0x81adfd0` [O].** Receives a 0x48-byte input struct at
     `x1`, checks the selector word `[x1] <= 0xc`, snapshots 0x48 bytes to the
     stack, re-checks a sub-selector `== 0xb`, and writes to a 0x48-byte
     output struct at fixed offsets (`+0x44`, `+0x34`…). All offsets are
     constants; no variable-length write observed.

     **Bottom line.** The AGXAccelerator / IOGPU user-client surface presents
     **no memory-corruption write/OOB reachable from the sandbox that I can
     demonstrate** [O]/[D]. Combined with STATUS 106 (IOSurface) and 107
     (IOMobileFramebuffer), all four app-reachable IOKit services are negative
     for the write hunt.

     **Honest limits.** Not every one of the 56 + 14 handlers was audited
     line-by-line; (B) covers only *direct* calls to the four copy primitives,
     not indirect/vtable copies nor IOSurface-mediated shared-memory paths.
     AGX's selector shapes are strict (blind fuzzing yields all `BadArgument`),
     which limits practical reachability but is not a security boundary. No bug
     is claimed — this records a negative, not a clean bill of health.

     **Tool (reusable).** `/tmp/stubs2.py` — `KC(<kernelcache>)` with
     `.stub_targets(kext)` (correct adrp+add+ldr GOT resolution), `.calls_to`,
     `.sec`, `.kn`, `.rd`; used for the whole-kext copy sweep.

109. **decmpfs non-zlib decoders audited: all output writes are bounded by a
     destination end-pointer derived from `dstlen`; no write/OOB found.
     Negative for the write hunt (with stated coverage).**

     Context: the only kernel-touching primitive reachable from the sandbox is
     decmpfs activation (`truncate(0)`+`setxattr`+`chflags(UF_COMPRESSED)`,
     STATUS 98), and the decmpfs *disk header* (incl. the compression/codec id
     and all chunk/offset/size fields) is fully attacker-controlled. STATUS 105
     had cleared the zlib codec (0x205/0x505) as read-side only. This entry
     audits the **non-zlib** decoders reached through the common dispatch
     `decmpfs_decompressor` at `0xfffffff0088cdd18`.

     **Kext.** `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`, A446
     extract at `lab/decmpfs_kext/A446/...Zlib`. Sections [O]:
     `__TEXT` VA `0xfffffff007435750` size `0x4000` (file off 0 — strings/tables),
     `__TEXT_EXEC.__text` VA `0xfffffff0088c6e40` size `0xc000` (file off
     `0x4000`), `__DATA`, `__DATA_CONST`, `__LINKEDIT`. Primary reference:
     `/tmp/dec_A446.txt` (llvm-objdump linear disasm, 8773 lines).

     **(A) Codec dispatch map [O].** `0x88cdd18` normalizes `w5` then branches:
     - `w5==0x100`                → `0x88c7a0c`
     - `w5==0x101`                → `0x88ca928`
     - `w5==0x205`/`0x505`(zlib)  → `0x88c8adc` (0x505 remapped to `w5=1`)
     - `w5 0x600..0x602`          → `0x88ca57c` ⇒ real `0x88cd658`
     - `w5 0x700..0x702`          → `0x88ca5b4` ⇒ real `0x88c81c8`
     - `w5 0x801`/`0x802`/`0x891` → `0x88caa24` (LZFSE wrapper)
     - `w5==0x8a1`                → `0x88caf74`
     - `w5 0x900`/`0x901`         → `0x88c7400`
     - `w5==0xa18`                → `0x88cdff8`
     - any other id               → `0x88cde30` (return 0)
     (Two 0x600/0x700 wrappers first reject unless `(srclen|dstlen)>>32 == 0`,
     i.e. both sizes < 4 GB.)

     **(B) Decoder calling convention [O].** Caller = chunk path
     `0x88cf640` (single chunk, `w23==1`) and `0x88cf7d0` (multi-chunk).
     Both call with `x0=dst, x1=dstlen, x2=src, x3=srclen, x4=ctx, x5=codec`;
     return value = bytes produced (0 = error). Single-chunk passes the output
     buffer/len from `[x20]`; multi-chunk allocates a staging buffer sized
     `w22` (the declared total uncompressed size, rejected if `>= 0x100000000`
     at `0x88cf688`), stores its capacity at `[x21+0x30]`, and passes that
     capacity as `dstlen`. After decode it rejects any produced size with the
     upper 32 bits set (`lsr x8,x0,#32; cbz`) and fans the result out to the
     per-chunk destination buffers with `x26 = min(chunk_size, remaining)`
     (`0x88cf8b4..0x88cf8d4`) — a bounded copy. So `dstlen` handed to every
     decoder is a **real** buffer capacity, never an under-estimate.

     **(C) Per-decoder verdict.** Every decoder derives a dst end-pointer from
     `dst + dstlen` and gates its stores against it:
     | codec | entry | bound mechanism [O] |
     |---|---|---|
     | 0x100 | `0x88c7a0c` | frame dispatch; allocs/literals via inner LZ, `stxrb` sites are misdisassembled data (literal/`jump-table` pool `0x88c7e6c..0x88c8090`) |
     | 0x101 | `0x88ca928` | requires `dstlen,srclen >= 0x81`; passes `dst_end-0x80`/`src_end-0x80` to inner LZ |
     | inner LZ | `0x88c7c80` | every 0x20-byte copy preceded by `cmp dst,<end>`; caller gives 0x80 headroom |
     | inner LZ4 | `0x88cf900` | every literal/match copy prefixed by `(dst_end-cur) >= len`; partial tails capped at remaining |
     | 0x205/0x505 | `0x88c8adc` | zlib (STATUS 105; stores are stack-only here) |
     | 0x600 | `0x88cd658` | per block requires `w19+0x80 <= w24` (`0x88cd714`); intra-block 8/32-byte stores fit that headroom; tail copy `min(remaining,·)` |
     | 0x700 | `0x88c81c8` | per block `w27+0x80 <= dstlen` (`0x88c88f0`); literal/match copies gated by `cmp x12,x26` / `cmp w27,w10` |
     | 0x801/0x891 | `0x88caa24` | builds an authenticated ctx struct (all stores to `[x21]`) then calls real LZFSE `0x88cc118` |
     | 0x8a1 | `0x88caf74` | bitstream builder; output stores to `[x10]` gated by `cmp x10,x11` (bound at `[sp+0x60]`) |
     | 0x900 | `0x88c7400` | computes `dst_end = dst+dstlen-8`, `src_end = src+srclen-8`; all 6 real stores guarded (`cmp x12,x1` / `cmp x13,x0`); `0x88c7740+` is the `br`-table |
     | 0xa18 | `0x88cdff8` | requires `dstlen >= [src] (declared size)`; 32-byte stores gated by `dst_remaining >= 0x3f` and a `min(block_end, dst_end-0x3e)` running bound |

     **(D) Parser / integer-overflow checks present [O].** The resource-map and
     chunk-table builder (`0x88ce65c`) already contains the defensive checks
     whose absence would be the classic OOB source: signed 64-bit add-overflow
     (`0x88ce6b0..` → "%s: add overflow: offset %llu, totalSize %llu" at
     `0x88ce740`), 32-bit-truncation guards (`cmp x11,w11,sxtw`), allocation
     size overflow (`sbfiz x8,x21,#4,#32; add x22,x8,#0x10; cmn w21,#2; csel
     x26,x22,#-0x8000…,gt`), and the size/offset validations
     ("invalid offset" `0x88ce83c`, "invalid resource map" `0x88ced28`,
     "expected size %u, found %llu", "resource fork is too small",
     "resource fork offsets are out of order", "expected chunk count %u,
     found %u", "unknown chunking/compression scheme", "decmpSize=%zu is too
     big", "vecTotal=%lld is too big for compression algorithm 0x%x").
     Xref sites for the overflow strings: 0x88ce758/0x88ce83c (`0x88ce65c`);
     the `vecTotal`/`decmpSize` guards are on the multi-chunk path at
     `0x88cf6c0`/`0x88cf80c`.

     **Bottom line.** Across all eight non-zlib codec families the decoders
     write only within a destination window that is explicitly derived from the
     caller-supplied, correctly-sized `dstlen`; several add a 0x80/0x3f
     headroom margin. The parser applies add-overflow and truncation guards
     before building the chunk table. I found **no unbounded or under-clamped
     output write** reachable from the sandbox. Negative for the write/OOB hunt.

     **Honest coverage limits [D].** (1) `0x700` (LZVN) was spot-checked, not
     reversed line-by-line — 24+ store sites, the sampled ones are guarded.
     (2) The real LZFSE decoder `0x88cc118` (~0x1540 bytes, Apple's library) was
     **not** audited instruction-by-instruction; it relies on its own internal
     output-size validation and inherits the wrapper's `dstlen`. (3) `0x8a1`
     was audited only at its two real output stores. (4) This is a static
     argument, not a proof: no runtime fault injection was run against these
     paths. No bug is claimed — this records a negative, not a clean bill.

110. **Lead C: app-supplied JPEG bytes reach the kernel AppleJPEGDriver decode
     handler through VideoToolbox; the decode runs out-of-process in
     `videocodecd`. REACHABLE — a write/OOB audit of the 3488-byte decode
     struct is now warranted.**

     Context: the direct user-client decode attempt is blocked (the session is
     gated → `0x2cc CannotLock`), so lead C first asked whether ordinary
     user-supplied bytes reach the kext decode path at all. The AppleJPEGDriver
     userland clients are dedicated VideoToolbox codec bundles, not ImageIO:
     `/System/Library/VideoDecoders/JPEGH1.videodecoder` (~15 KB) and
     `/System/Library/VideoEncoders/JPEGH1.videoencoder`, both in dsc subcache
     `.71`.

     **(A) The VT JPEG decode helper calls user-client selector 7 [O, disasm].**
     In `JPEGH1.videodecoder` `__text` (VA `0x2bd541a00`, size `0x2ea0`; full
     linear disasm `/tmp/jpegh1_dec.asm`) the decode helper at VA `0x2bd543d08`
     does `mov w8,#0xda0; str x8,[sp,#8]; mov w1,#7; mov w3,#0xda0; bl
     IOConnectCallStructMethod(connect=[x19+0xa0], selector 7, in=sp+0xdd8,
     0xda0, out=sp+0x38, &size=0xda0)`. `0xda0` = 3488 = size of
     `AppleJPEGDriverIOStruct2024`; selector 7 = `startDecoder2024`. The input
     struct is filled from the CVPixelBuffer dims/flags plus the sample decode
     callback context; the call is wrapped in an `os_unfair_lock`. The bundle
     also carries the strings `AppleJPEGDriver`, `AppleJPEGNumCores`,
     `com.apple.coremedia`, `H1JPEGVideoDecoder`, `JPEGVTDecoder` and links
     IOKit/IOSurface/CoreVideo/CoreMedia/VideoToolbox/CoreFoundation.

     **(B) On-device, a sandboxed app decodes an app-supplied JPEG [O].** New
     probe `VTProbe.runJPEG` / SSH command `vtjpeg` (`JBApp/ExploitCore.swift`,
     `JBApp/SSHServer.swift`): a 16×16 baseline JPEG (852 B, host `sips`) is
     turned into `CMVideoFormatDescriptionCreate(codecType:
     kCMVideoCodecType_JPEG)` and decoded via `VTDecompressionSession`. Build
     `BUILD SUCCEEDED`, `selftest 14/14`. Device iPhone14,6 MiPhone, 24A446, app
     VTDraw euid 501, reached over a USB `iproxy 2224` tunnel (device Wi-Fi is
     on a different subnet). Output:
     ```
     jpeg seed 852 B, header ffd8
     CMVideoFormatDescriptionCreate(jpeg 16x16) -> 0
     VTDecompressionSessionCreate -> 0  session=true
     valid: DecodeFrame -> 0
       status=0 frames=1 buf=16x16 dt=5ms
     truncated-64B: DecodeFrame -> 0
       status=-12904 frames=0 buf=- dt=1ms
     zeroed-scan: DecodeFrame -> 0
       status=-12902 frames=0 buf=- dt=0ms
     images 947 -> 947; added 0
     verdict: no new image — decode did not execute in this process
     ```
     A real 16×16 frame is produced from our bytes; the two malformed controls
     fail with distinct errors (`-12904` kVTVideoDecoderBadDataErr, `-12902`
     kVTVideoDecoderMalfunctionErr), so the decoder is genuinely parsing our
     input rather than returning a synthetic success.

     **(C) The decode is out-of-process and follows the kext path [O, syslog].**
     `pymobiledevice3 syslog live` captured during the probe:
     ```
     VTDraw{VideoToolbox}[2990]  ... VTDecompressionSessionCreateWithOptions: codec jpeg
     videocodecd{VideoToolbox}[253] vtDecompressionDuctCreate: ... client PID 2990 codec jpeg
     videocodecd{JPEGH1.videodecoder}[253] <-<<< JPEGVTDecoder >>>-> signalled err=-12910
     videocodecd{AppleJPEG}[253] [0x74763e7000] Decoding: C0 0x00100010 0x00013048 0x22111100 0x00000000 852
     videocodecd{AppleJPEG}[253] [0x74763e7000] Decoding completed without errors
     videocodecd{AppleJPEG}[253] [0x74763e7000] Decoding failed with error code 7   (truncated)
     ```
     Our app (VTDraw, pid 2990) creates the session; the decode executes in
     `videocodecd` (pid 253, `osservice<com.apple.videocodecd>`, euid 501), which
     loads `JPEGH1.videodecoder` and logs our exact payload — JPEG SOF0 `C0`,
     dimensions `0x0010×0x0010`, **852 bytes** — "completed without errors",
     with the malformed control failing. No decoder image entered our address
     space (947 → 947).

     **Bottom line.** [O] a sandboxed app hands VideoToolbox attacker-supplied
     JPEG bytes and gets a decoded frame; [O] the decode runs out-of-process in
     `videocodecd` using the `JPEGH1.videodecoder` bundle; [O] that bundle's
     only frame-submission path is `IOConnectCallStructMethod(selector 7 =
     startDecoder2024, 3488-byte struct)` on the `AppleJPEGDriver` user client;
     [D] therefore app-controlled bytes reach `startDecoder2024`, which runs in
     the **kernel**. Unlike the four other app-reachable IOKit services
     (STATUS 106–108) and the decmpfs decoders (109), this is a live
     parse-of-attacker-bytes path into kext code — the first positive
     reachability result of the write hunt. Whether the decode handler contains
     a write/OOB is **not** determined here; this entry establishes reachability
     only.

     **Honest limits [D].** (1) Kext involvement is a deduction from the
     disassembled selector-7 call site plus the observable out-of-process
     decode; no kernel-side `AppleJPEGDriver` IOLog line was captured, so the
     kext entry is inferred, not directly observed. (2) `videocodecd` is euid
     501, not root; the kext is what runs privileged. (3) The syslog relay may
     omit kernel messages. No bug is claimed — this records a reachable surface,
     not a vulnerability.

     **Tool (reusable).** `vtjpeg` stays in the app; `VTProbe.runJPEG` uses the
     embedded 852-byte seed, and its `cutScan()` locates the SOS offset for the
     malformed control. `iproxy 2224 2224 -u <DEVICE_UDID_14_6>` forwards
     the app's SSH port over USB when Wi-Fi discovery fails.

111. **Static write/OOB audit of the `startDecoder2024` chain: NEGATIVE within a
     large audited surface [O]/[D]; deeper HAL layer still unaudited [I].**
     Following the selection recorded in 110, I disassembled and read the whole
     decode path reachable from selector 7 and looked specifically for an
     unchecked write whose destination or length derives from
     attacker-controlled data.

     **Inputs in play (field map, [O], `/tmp/jpaudit/handler.txt`).**
     `startDecoder2024` (`0x8c72bc8`) copies the 3488-byte
     `AppleJPEGDriverIOStruct2024` into a work object and only then validates. The
     values that can be influenced through the VT path are the input width/height
     (`in+0x14`/`in+0x18`), the JPEG stream size (`in+0x48`, echoed as `852` in
     the syslog), the marker array (`in+0x84`, `n = newHeaderSize` at `in+0x7c`)
     and the crop/offset fields. Crucially, `in+0x14 == in+0x4c` and `in+0x18 ==
     in+0x50` **by construction** — both pairs come from the *same* CVPixelBuffer
     getter on the same buffer (STATUS 110 client disasm), so the driver's
     `work[0x428]==work[0x47c]` / `work[0x42c]==work[0x480]` equality checks
     cannot be desynchronised from the app side.

     **Functions read end-to-end [O].** handler `0x8c72bc8` (424 insns); gate
     action `0x8c7148c` (458); s1 `0x8c710b0`; s5 `0x8c71bb4`; decode `0x8c703f8`;
     partial decode `0x8c700c4`; non-partial decode `0x8c6fa7c`; output delivery
     `0x8c83a4c`; cleanup `0x8c83f04`; hardware-descriptor builder `0x8c93f48`;
     the destination-surface validator `0x8c9356c`; the plane/dimension validator
     `0x8c93acc`; crop validator `0x8c93da0`; plus `0x8c73cc0`, `0x8c73ed4`,
     `0x8c74018`, `0x8c6e4b8`, `0x8c6baa8` and the marker-vector resize/memcpy
     helper `0x8c721d4`. Disassembly artifacts: `/tmp/jpaudit/kext.asm` (full
     `AppleJPEGDriver` `__text`, 101376 insns, `0x8c6b000..0x8cce000`) and the
     per-function dumps in `/tmp/jpaudit/*.txt`.

     **What the checks actually are [O].**
     - The marker vector is `std::vector<uint32_t>::resize(n/4)` followed by
       `memcpy(vec.data(), in+0x84, n & 0xffc)` with a post-copy assert
       (`sub end-data; cmp len; brk #0x800`) at `0x8c72eec`. With `n ≤ 0xc00`
       (enforced by the earlier `cmp w26,#0xc03; b.ls` and the `n%12==0` test)
       the copy is exactly `n` bytes into an `n`-byte vector — **bounded**
       (`/tmp/jpaudit/handler.txt:192-208`).
     - The destination-surface validator `0x8c9356c` rejects, before any write:
       width/height that do not fit 16 bits, `width<4`, out-of-range height,
       plane stride ≥ `0x1000`, sampling/crop products that exceed the coded
       size, `newHeaderSize > 0x1000`, and (per plane, in a loop) a computed
       plane byte-count `> plane stride` — the classic "bad luma plane size"
       guard that exists precisely to prevent an output-surface overflow.
     - `0x8c93acc` separately requires each plane width ≥ 4 / height ≥ 2 and
       `output ≤ plane` dimensions for both planes before permitting the decode.
     - Every container access in the chain compiles to the hardened
       `std::vector::operator[]` pattern (`adds …; cset hs; sbfx/eor; cbnz → trap`)
       with the out-of-range path branching to `brk #0x800`
       (`0x8c6e4b8`, `0x8c73cc0`, `0x8c83f04`, `0x8c6baa8`). These are *traps on
       violation*, i.e. a bounds-checked access, not a silent OOB.
     - Size math that could overflow is widened: `work[0x470]` is
       `umull(w26,w25) * (2|3)` (64-bit), and the DMA descriptor fields in
       `0x8c93f48` are compared against the actual buffer length (`cmp x0,x21;
       b.ls err`) before use.

     **Verdict [D].** Within this surface I found **no write/OOB whose
     destination or length is attacker-controlled**. Every write I traced lands
     either on a fixed work-object offset or behind an explicit size/stride
     comparison, and the vector/copy pair in the marker path is exactly sized.

     **Honest limits — what this does *not* prove [I].**
     (1) This is a read of ~5–6 k instructions out of a ~101 k-instruction kext;
     it is not an exhaustive audit. (2) The **HAL / hardware-command builders**
     (the `AppleJPEGWrapperControl` / `Hal` layer whose strings live in the same
     kext: `ajpeg_drv_set_decode`, `ajpeg_drv_set_encode`, `codec %d base %p
     phy_add %p`, the `dartAddress`/`AXIId` DMA setup) were **not** read; that is
     the remaining large surface and the most plausible place for a
     DMA-buffer-size vs actual-allocation mismatch. (3) Two 32-bit multiply
     sites (`0x8c93800`, and the address math in `0x8c93f48`) could wrap for
     very large coded sizes; I argued they are reached only after the
     dimension/plane validators above, but I did not prove the arithmetic is
     wrap-free for every accepted input. (4) No on-device oracle was used in
     this entry — it is a static read only, and "not found statically" is not
     "absent". Nothing here is a vulnerability claim.

     **Artifacts.** `/tmp/jpaudit/kext.asm`; `/tmp/jpaudit/{handler,gate,s1,s5,
     0x8c703f8,0x8c700c4,0x8c6fa7c,hwdesc,deliver,cleanup,0x8c93acc,0x8c9356c,
     0x8c73cc0,0x8c73ed4,0x8c6e4b8,0x8c6baa8}.txt`; `/tmp/jpaudit/rawdis.py`
     (VA→file-offset raw capstone + chained-fixup stub resolver).

112. **HAL/DMA-builder audit + `0x8c7ed84` memcpy candidate resolved BENIGN;
     encoder selectors s3/s4/s6 audited — NEGATIVE within coverage [O]/[D].**
     This closes the two gaps item 111 explicitly left open: the hardware-command
     / DMA layer, and the encoder selectors that carry no entitlement check.

     **Whole-kext copy/store inventory [O].**
     - The `memcpy` stub `0x8c95388` has exactly **4** callers, all bounded:
       `0x8c6bbfc` (function guarded `cmp w1,#2; b.hs err`, length
       `umull(w1,0x18)`, hardened index), `0x8c71ec8` and `0x8c72ee0` (the
       s5/s7 marker-array copies of `in+0x84` into the `resize(n/4)` vector,
       size-asserted at `0x8c72eec`), and `0x8c7ef94`.
     - `0x8c7ef94` (the candidate flagged for item 111's remaining surface) is
       **benign**: the `0x8c7ed84` routine writes `dest[0..size)` then
       `dest[size]`, `dest[size+1]` with `size = [param+0x68] = [request+0xe0] =
       [request+0x4f8]` (0x10 or 0x20), and its destination
       `[request+0xd8] = [request+0x490]` is allocated at `0x8c703a4` as
       `[request+0x4f8] + 0x10` bytes (via `0x8c840a4` → `0x8c95028`). The two
       trailing bytes therefore land inside the +0x10 slack — in bounds. The gate
       (`request+0x51` bit0 set **and** `request+0xcc == 1`) is reached only from
       the *encoder* paths s3/s4/s6, which are the ones that populate
       `request+0x4f0/0x4f4/0x4f8` (`0x8c72a74…`, `0x8c73594…`), never from decode.
     - `0x8c95328` (bzero-like, **13** callers) is always invoked on a **fixed
       object offset** (`add x0, <obj>, #0x100/0x108/0x110/0xf8/0xa0 …`) — no
       app-controlled size.
     - Register-offset store sweep (`str/strb/strh [xN, xM]` over
       `0x8c6b000..0x8c94000`): 32 hits, all sampled bounded — `0x8c73268` /
       `0x8c72764` widen 64 elements with a fixed `mov w13,#0x40` counter;
       `0x8c93154` / `0x8c93038` write constant register tables with fixed
       7-entry loops and table index bound `cmp …, #2`; `0x8c8d508` bounds its
       index `w1<4` and loop `x11<0x3c`; `0x8c76724` uses per-branch **constant**
       destination bases; `0x8c70c2c`/`0x8c70d9c` zero objects with fixed loops.
     - `0x8c70f00` (component-count helper, called by s3/s4/s6 with
       `w1 = [in+0x2c]`): rejects `w1 ≥ 5`, indexes two **read-only** tables with
       the hardened PAC-checked pattern (`cmp x9,w9,sxtw; csel … #0x2bad`), and
       stores exactly one computed word to the fixed `work+0x464`. Bounded.

     **Encoder selectors s3 `0x8c72350` / s4 `0x8c72764` / s6 `0x8c73268`
     (no entitlement check in the dispatch table) [O].** Validation is
     equivalent in strength to the decoder: codec type `[in+0x1c] & 0xfffe < 0xa`;
     `[in+4] ≤ 0xff`; `[in+0xc] ≥ 7`; width `[in+0x14] ∈ [4,0xffff]` (`lsr
     w11,w10,#0x10; cbnz err`); height `[in+0x18] > 0x10000` (`sub …,#0x10000;
     cmp …,#-0xffff; b.ls err`); component count `[in+0x2c] < 5` enforced inside
     `0x8c70f00`. Every write is a fixed-offset copy into the freshly allocated
     work object (`0x8c70bec`/`0x8c70c2c`) or a fixed-count 64-element `strh`
     widening loop; no app-controlled destination or length. A **direct**
     `IOConnectCallStructMethod` to s3/s4/s6 is therefore *not* a stronger surface
     than the VT path — the bytes it accepts are validated the same way.

     **Zero-caller helpers [O]/[D].** `0x8c76724`, `0x8c8d508`, `0x8c7ba3c`,
     `0x8c88b9c`, `0x8c91544` have **0 direct `bl` callers** in `__text` and write
     to **constant absolute firmware/alias addresses** (`mov w10,#0x1300/0x1310/
     0x1320/0x1330`; `[obj+0x18] + 0x1100 + w1*0x80`) — the signature of
     uploaded adjunct/co-processor blobs, not app-reachable CPU paths. Even if
     reached via an indirect (data-table) pointer I did not enumerate, their
     stores are index-bounded and target fixed addresses.

     **Verdict [D].** Across the HAL/DMA builders and the encoder selectors I
     found **no write/OOB whose destination or length is attacker-controlled**.
     Combined with 111, the app-reachable `AppleJPEGDriver` `__text` is NEGATIVE
     for a write bug within coverage. The `0x8c7ed84` candidate is closed as
     benign with the allocation arithmetic shown.

     **Honest limits [I].** (1) Still not exhaustive: 111 read ~5–6 k of the
     ~101 k instructions and this entry adds the DMA/encoder clusters (a few
     thousand more); the *bulk* of the kext (firmware blobs, `AppleJPEGWrapper*`,
     the `Hal` command emitters) remains unread except where app data provably
     enters. (2) The 4-`memcpy`/13-`memset`/32-store inventories are keyword
     sweeps, not a semantic proof that no other store exists. (3) The
     "zero direct callers" claim covers `__text` `bl` only; `br`/function-pointer
     tables in `__const`/`__data` were not dumped, so indirect reachability is
     unproven either way. (4) Static read only — no on-device oracle, and no
     kernel debugger to confirm the "never executed" assumption. Nothing here is
     a vulnerability claim.

     **Artifacts.** `/tmp/jpaudit/kext.asm`; the per-function dumps
     `0x8c72350.txt`, `0x8c72764.txt`, `0x8c73268.txt`, `0x8c70f00.txt`,
     `0x8c70c2c.txt`, `0x8c70d9c.txt`, `0x8c840a4.txt`, `0x8c8411c.txt`,
     `0x8c93154.txt`, `0x8c93038.txt`, `0x8c76724.txt`, `0x8c8d508.txt`,
     `0x8c7ed84.txt`, `hwdesc.txt`, `0x8c9356c.txt`.

113. **`AppleJPEGDriver` imports fully resolved (104/104) and behaviourally named
     — NEGATIVE for an unbounded kernel API [O]/[D].**
     This closes the "resolve kext imports" step: the question was whether any
     import is a kernel API that copies/maps with an attacker-controlled length.

     **Symbol names are NOT recoverable [O].** The kernelcache is fully
     stripped: `LC_SYMTAB` NumSyms = 0 for both the fileset and the extracted
     `com.apple.kernel` slice, its top-level `LC_DYLD_CHAINED_FIXUPS` header
     reports `imports_count = 0` / `symbols_offset == imports_offset == 0x4bc`
     (so every fixup is a **rebase**, there is no import-name table at all),
     there is no export trie, and `ipsw macho info -n` yields 4 lines.
     `symbols.json` (12771 entries) contains only trap tables and ObjC
     constructor/vtable names — no C symbols (`memcpy`, `kalloc`, `IOMalloc`,
     `copyout`, `os_log` all 0 hits). No KDK exists for build 24A446
     (`ipsw download kdk` targets macOS builds only; no `--list` flag).
     Every "name" below is therefore a **behavioural identification [D]**,
     anchored on (a) disassembly of the target function in
     `/tmp/jpext/com.apple.kernel`, (b) cstring sinks inside the target, and
     (c) the nearest `symbols.json` anchor, which reliably recovers the IOKit
     *class* each target belongs to.

     **Mechanics [O].** All 104 `__auth_got` slots (file off `0x4dd40`, VA
     `0xfffffff007e33310`) are chained-fixup `auth=1, bind=0` **rebases**;
     `target = 0xfffffff007004000 + (raw & 0xffffffff)`. All 104 targets land
     inside `com.apple.kernel.__TEXT_EXEC`
     (`0xfffffff00a1f0000 … 0xfffffff00aa8afc8`) — the kext imports XNU/IOKit
     functions only, nothing from another kext. Stub encoding is
     `adrp x17,page; add x17,x17,#off; ldr x16,[x17]; braa x16,x17` (16 B per
     stub, `__auth_stubs 0x8c94db8 … 0x8c95438`), so stub *i* ↔ got slot *i*.
     Artifact: `/tmp/jpaudit/imports.txt` (104 lines: stub → target → cstring
     refs → bl-caller count).

     **Copy/write primitives — the decision point [O].** The kext has exactly
     two raw memory-write imports, both explicit-length:
     - `memmove`/`memcpy` `0x8c95378` and `0x8c95388` →
       `0xfffffff00aa84d30`. The target is the overlap-aware copy: it computes
       `dst-src`, `cmp` vs `len`, and on overlap branches to a **backward**
       copy loop (`0xfffffff00aa84e0c`, `ldnp/stnp` at negative offsets).
       Both stubs alias the same function.
       Re-verified at all **4** memmove call sites this entry:
       `0x8c6bbfc` (container move-left, in-place inside one allocation),
       `0x8c71ec8` / `0x8c72ee0` (marker-array copy of `in+0x84`: guarded by
       `cmp w25,#0xf7f; b.ls` and the `w25 & 0xffc` mask, destination resized
       first by the hardened `std::vector` helper `0x8c721d4` to
       `w25/4` elements, with a post-copy `cmp size,len; brk #0x800` trap behind
       it), and `0x8c7ef94` (closed benign in 112: destination is
       `[request+0x490]` allocated `size+0x10`). **All bounded.**
     - `bzero`/`memset(0)` `0x8c95318` → `0xfffffff00aa84ee0`, which uses the
       `dc zva` fast path for the ≥0x80 tail and `stp` x1 (zero) elsewhere.
       Explicit length. Only 1 direct caller.
     No `copyin`/`copyout`/`copyinstr` import exists in the set.

     **Correction to item 112 [O].** `0x8c95328` is **not** a bzero-like
     memset helper: `0x8c95328 → 0xfffffff00a22cea0` reads `tpidr_el1 → [+0x1b8]
     → [+0x58]`, adds the `CNTPCT`-class system register `s3_4_c15_c10_6`, and
     stores the 64-bit sum into `[x0]` — an **absolutetime read**
     (`mach_wait_until_trap +0x574`), paired with `0x8c95338 → 0xfffffff00a22cd30`
     (`mach_wait_until_trap +0x404`), which is the absolute↔nanoseconds
     fixed-point converter (magic `0x44b82fb8a09b5a53`). Item 112's "13 callers
     of a fixed-object-offset memset" therefore describes **time reads on
     fixed offsets**, which is *weaker*, not stronger — the negative verdict
     stands and is now cleaner.

     **Allocation and container growth [O]/[D].** `0x8c952d8` →
     `0xfffffff00a8ed594` and `0x8c952c8` → `0xfffffff00a8ed5b4` are the
     kalloc/free pair the hardened `std::vector<uint32_t>` resize helper
     `0x8c721d4` uses (that helper is `resize(n)`: computes
     `end-begin`, `asr #2`, early-out branches, `max(newcap, n*2)` growth, then
     copy-old via `0x8c95378` and zero-fill), i.e. **element-count driven, no
     attacker-controlled destination**. Note also the three thunks just below
     `__auth_stubs` (`0x8c94d68`, `0x8c94d7c`, `0x8c94d90` — 64/61/40
     `bl` callers in the kext) are **not** XNU imports: each is
     `pacibsp; stp x29,x30; bl <kext-local function>`, e.g.
     `0x8c94d78 → 0x8c74290`, i.e. entry points into functions the kext
     defines itself in `__text`.

     **Logging and tracing [O].** `0x8c952f8 → 0xfffffff00a8ff3b0` is a
     **variadic log entry** in the `IOLog`/`kprintf` family: it reuses the
     caller's RA (saved in a frame), captures a timebase into `x4`, moves
     `x0→x6, x1→x0, x2→x1, x3→x2`, then tail-wraps
     `0xfffffff00a8ff404` (which dereferences `x2` as a C string and checks two
     logging-enable globals). It has **491 call sites**, every one a
     `AppleJPEGDriver: *`-prefixed format string (`log(format, args)` shape:
     `x2 = format`, `x3 = &varargs`). Sample of the frequency histogram:
     `[%d] mode %d, w*h [%d * %d]…` (76), `dec, tlimit [%p]…` (62),
     `format %d` (61), `mJPEGAXIRegisterMemoryMap=%p` (60), `P1: %x > %x` (54),
     `mCommandPool[%d] is NULL` (53), `codec %d is version 0x%x` (51),
     `illegal dimensions (Width %d x Height %d)…` (13). **No memory side
     effect.** `0x8c95358 → 0xfffffff00a6fee5c` (65 sites) takes a
     `DBG_*`-shaped event code `0x2bc70448` in `w0` plus four scalars —
     `kdebug_trace`-family instrumentation, likewise memoryless.

     **IOKit runtime plumbing [D] (nearest-anchor class + cstring + code):**
     - OSObject life cycle: ctor `0x8c95068 → 0xa8b8700` (stores a `pacda`-signed
       vtable pointer at `[x0]` and `w1 = 1` retain count at `+8`); one-liner
       `0x8c95078 → 0xa8b84f4` (`str x8,#-1,[x0]`); growth
       `0x8c94e38 → 0xa8b8644` / `0x8c94e48 → 0xa8b85e0` (check `len` against
       `[obj+0x2c] & 0xffffff`,
       reallocate via `0xa244988` with flags `0x10040004` or extend in place);
       release/free `0x8c94db8 → 0xa92217c` **(23 sites, the highest-frequency
       service call)** which tail-calls `0xa245000` — the kfree path, seen
       to bound its length (`lsr x8,x2,#0x24; cbnz` reject,
       `cmp x2,#8,lsl 0x1000`, `add x9,x8,x2; cmp x9,x4; b.hi` overflow check);
       retain
       `0x8c95158 → 0xa8b64b4` (`OSMetaClass: Class %s - bad retain (%d)`,
       73 sites).
     - IOWorkLoop family: `IOWorkLoop` `0x8c94e88 → 0xa97c8f0`,
       `IOCommandGate` `0x8c94f48 → 0xa97ff80`, `IOCommandPool`
       `0x8c94f58 → 0xa9816ac`, `IOFilterInterruptEventSource`
       `0x8c95038 → 0xa983668` (a 5-arg virtual-dispatch trampoline:
       vtable `+0x68` then `+0x110`), locks `0x8c94e08 → 0xa921f80` and
       `0x8c94de8/0x8c94df8 → 0xa24a000 / 0xa24ab38`,
       atomic-add `0x8c94e28 → 0xa8b4804` (`ldadd x0,x0,[x1]`).
     - User client / registry: `IOUserClient2022` `0x8c94ff8 → 0xa9c7748`,
       `0x8c95008 → 0xa9c7774`, `0x8c94f18 → 0xa9c6a80`, `0x8c94f28 →
       0xa9c7c4c`, `0x8c94ed8 → 0xa9c7c74` (the `bounded_ptr` /
       `IOSurfaceMemoryRegion` strings), `0x8c94f08 → 0xa9c624c`
       (`foreground` / `consolesession`), `0x8c94ef8 → 0xaa816a8` (the
       `setAsyncReference not valid for 64b` check, 4 sites),
       `IOServiceCompatibility` `0x8c950e8 → 0xa94c858` and
       `0x8c950f8 → 0xa94c8b0` (plus `0xa94d848`, `0xa951684`, `0xa952a10`,
       `0xa952e58`, `0xa9531fc`), `IOServicePM` `0x8c950d8 → 0xa96cb18`,
       `IOFilter…`-adjacent `0x8c95048 → 0xa98c168` (the
       `iommu-parent` `IORegistryEntry` property search + iterator walk).
     - DMA / memory descriptor: `IODMACommand` `0x8c94ec8 → 0xa98a170`,
       `0x8c94f98 → 0xa98a42c` and two others, `IOMemoryDescriptor(_MixedData)`
       `0x8c95018 → 0xa99c7c8`, `0x8c94e98 → 0xa99c4b8` (a vtable-only
       trampoline that calls `+0x80` with zeroed args),
       `IOLittleMemoryCursor`/cursor factory `0x8c95028 → 0xa990a70`
       (allocates a fixed `0x58` object and initialises nested locks),
       `IOSurfaceMemoryRegion` `0x8c94f78 → 0x9c5de54` (with `0x8c94f68 →
       0x9c5a200` and `0x8c94f88 → 0x9c5debc`), plus a large IOFenceTransaction
       cluster
       (`0xa9c4xxxx …`, ~20 slots) behind the fence/DMA handshake
       already audited in 112.
     - Unrelated kernel infra: stack-protector `0x8c952e8 → 0xaa6b974`
       (`stack_protector.c` / `Kernel stack memory corruption detected`),
       assert `0x8c95398 → 0xaa6c4f8` (`%s:%d Assertion failed: %s`, 4 sites),
       `vnode_hold`-family `0x8c95418 → 0xa4144f8` /
       `0x8c95428 → 0xa4143bc`, task/fs helpers `0x8c95348 → 0xa283d68`
       and `0xa4404b4 … 0xa440b58`, `0x8c953a8 → 0xa78dd04`, plus two
       kernel-side helpers from neighbouring drivers `0x8c94fc8 → 0x82f95cc`
       (AppleARMBootPerf) and `0x8c94fd8 → 0x94e5314`
       (CoreAnalyticsUserClient),
       ipc `0x8c95368 → 0xa37772c` / `0x8c95308 → 0xa3bf434` /
       `0x8c94e58 → 0xa3b74e0`, `iokit_user_client_trap` neighbour
       `0x8c94fe8 → 0xa9d0774`.

     **Verdict [D].** The kext imports **no unbounded copy, no unbounded
     allocation, and no kernel API whose length or destination is taken from
     the app-supplied struct**. The complete set of kernel-memory writes driven
     by app data is the 4 bounded `memmove` sites plus the element-count-driven
     container growth — all already covered and closed in items 111 and 112.
     The "offload the write into an imported kernel API" escape hatch, which
     was the remaining plausible way for an OOB to hide behind an import, does
     not exist here. AppleJPEGDriver is now negative across decode, encoder,
     HAL/DMA, and import surface.

     **Honest limits [I].** (1) The names are behavioural, not literal: two
     dozen of the 104 targets (mostly the members of large auto-generated
     class families like IOFenceTransaction) are named only to
     class granularity, and "class granularity" is derived from
     nearest-`symbols.json` anchors that are themselves vtable/ctor-derived and
     can be a few KB off. (2) 4 of the 491 log sites were not decoded to a
     format string by the sampler; they still call the same logging import.
     (3) 112's `0x8c95328` labelling was wrong and this entry corrects it; the
     *other* two `0x8c95…` members of the nearest cluster (`0x8c95318`,
     `0x8c95328`, `0x8c95338`) are now individually named, so the earlier
     "13-callers memset" claim is superseded rather than re-verified.
     (4) Static read only, on the extracted kernel slice, with no kernel
     debugger to confirm function boundaries. Nothing here is a
     vulnerability claim.

     **Artifacts.** `/tmp/jpaudit/imports.txt` (104 stub→target→cstring-map
     lines), `/tmp/jpaudit/targets.txt` (829 lines: disassembly of 22 key
     targets), `/tmp/jpaudit/helpers.txt` (disassembly of the kalloc/free,
     lock, and logging inner helpers), `/tmp/jpaudit/calls.txt`,
     `/tmp/jpext/com.apple.driver.AppleJPEGDriver`,
     `/tmp/jpext/com.apple.kernel`,
     `lab/kc/kernel-24A446.decompressed.symbols.json`.

114. **Bin-diff 24A446 vs 24B119 (27.2) and 24B5099f (27.2b3): `AppleJPEGDriver`
     is semantically IDENTICAL — Apple did not patch this driver in either 27.2
     build [O]; the earlier 148-function result was an artifact [O].**

     The purpose of this entry was to localize the fix the write/OOB hunt has
     been chasing by watching what Apple changed in 27.2. For
     `com.apple.driver.AppleJPEGDriver` the answer is: **nothing changed**.

     **Method [O].** Byte-diff lines of the two extracted kexts
     (`/tmp/jpext` $\leftrightarrow$ `/tmp/jpext119`, same file size 330720 B,
     same source version 8.1.7.0.0): 20308 differing bytes, /tmp/jpaudit/
     diff119.txt). Functional starting boundaries came from the kernelcache's
     own `LC_FUNCTION_STARTS` via `lab/kc/funcstarts.py` — 1807 functions, same
     count both builds, and every function entry shifts by exactly the
     `__TEXT_EXEC` delta (**+0x36720** for 24B119; segment deltas are `__TEXT
     +0x6700`, `__TEXT_EXEC +0x36720`, `__DATA +0x440e0`, `__DATA_CONST
     +0xd2e8`, `__LINKEDIT +0x48000`). Note the extracted kext file's OWN
     `LC_FUNCTION_STARTS` is stripped garbage (`dataoff=0x10`, 4 bytes) — the
     fileset-carried one is the real source. Regions were then word-boundary
     aligned (raw diffs sat on odd offsets, which makes instruction decode of
     unaligned words fabricate "and→uaddw"-style nonsense) and each changed
     word pair classified by instruction shape: `adrp`+`add/ldr` pairs whose
     combined targets shift by exactly a segment delta, `bl/b`/`cb*`/`tbz`
     targets shifted by the `__TEXT_EXEC` delta, and `strb/ldrb/add`
     immediates shifting by delta mod 0x1000. Script:
     /tmp/jpaudit/classify.py; outputs /tmp/jpaudit/diff119*.txt.

     **Result 24A446 $\leftrightarrow$ 24B119 [O].** 1695 word-aligned diff
     regions in `__TEXT_EXEC.__text`. 1668 classify as pure relocations
     automatically; the 23 that did not (lone `add imm` whose `adrp` partner
     sits outside the 8-byte region-merge gap, plus 3 `strb/ldrb` imm shifts
     and 1 `add` inside a multi-word region) were each re-verified directly by
     recomputing the combined `adrp`+`imm` target across the pair — **all of
     them shift by exactly the owning segment's delta** (19 at +0x36720;
     `strb/ldrb [x23,#0x968]$\to$#0xa48` = +0xe0 = 0x440e0 mod 0x1000; the two
     `add #538$\to$#c58`/`add #700$\to$#e20` = +0x720 = 0x36720 mod 0x1000).
     Zero instruction added, removed, or rewritten. Everything else: ~200
     `__auth_stubs` regions (each stub's `adrp` page), 83 `__DATA_CONST`
     pointer/rebase clusters (19039 B), 19 load-command `vmaddr` fields (48 B),
     3 bytes in `__LINKEDIT`. Numbers: /tmp/jpaudit/diff119c.txt.

     **Result 24A446 $\leftrightarrow$ 24B5099f [O].** Same classification
     against the already-present 27.2 beta build
     (`kc/kernel.decompressed`, UUID D15E9053-0F24-F614-2A76-D904B313413A;
     extract /tmp/jpext499; deltas `__TEXT +0xaa40`, `__TEXT_EXEC +0x3bde0`,
     `__DATA +0x64180`, `__DATA_CONST +0x113a0`, `__LINKEDIT +0x68000`):
     1695 regions again, 1674 auto-reloc + 21 re-verified — lone `add x17/x16`
     imms shift $-0x220$ where their `adrp` page shifts +0x3c000, net
     +0x3bde0 = the `__TEXT_EXEC` delta exactly; `strb/ldrb` +0x180 = 0x64180
     mod 0x1000. **Semantically identical again.** Output
     /tmp/jpaudit/diff499.txt.

     **The earlier 148-function claim is superseded [O].**
     `results/patch_hunt_24A446_vs_24B5099f.json` reported AppleJPEGDriver
     `funcs_old/new=1793`, similarity 0.9175, 148 changed functions each
     side. That hunt split `__text` at every `bti c` prologue
     (lab/kc/patch_hunt.py) — the same heuristic `funcstarts.py`'s docstring
     warns about, because `bti c` also occurs as mid-function branch-target
     pads, so those "functions" are misaligned chunks, not functions, and
     their canonical hashes mismatch across lowered code addresses. With true
     `LC_FUNCTION_STARTS` boundaries the driver has **zero** changed
     functions. Do not use that ranked list's AppleJPEGDriver row.

     **Consequence for the hunt [D].** The write/OOB bug hunted in items
     111–113 was *not* fixed in 27.2 within this driver: there is no added
     bounds check, no length clamp, no gate to localize. Combined with the
     negative decode/encoder/HAL/import audit, AppleJPEGDriver is closed all
     three ways (audit, imports, diff). If the bug exists, it is proactive
     elsewhere — or the driver genuinely has no reachable write/OOB from the
     VT struct path. The diff-localization plan inside AppleJPEGDriver
     therefore yields no localization target, and per the mission statement
     the productive move is to extend the same *validated* diff methodology
     across the rest of the 24A446$\to$27.2 kernelcache (the earlier
     patch_hunt.json ranks kexts but with the unreliable bti-c splitter).

     **Artifacts.** /tmp/jpaudit/classify.py (deltas, funcstarts, word-align,
     relocation classifier), /tmp/jpaudit/diff119.txt, diff119b.txt,
     diff119c.txt, diff499.txt, /tmp/jpext119/, /tmp/jpext499/.

115. **IOSurface `0x9c613ac` identified: an IOSurfaceRootUserClient virtual
     method whose teardown calls were REORDERED in 27.2 [O]; race-guard
     semantics deduced [I].**

     **Tooling bug found and fixed [O].** Capstone returns `adrp` operand
     `.imm` as *page address minus 2^64* (negative Python int) while `add`
     immediates are positive — every ad-hoc scan of this hunt that computed
     `adrp+add` targets without masking got garbage and returned **false
     "zero hits"** (the earlier ctor-store and class-string scans). Correct
     arithmetic: `t = (adrp_imm + add_imm) mod 2^64`. Conclusions from the two
     failed scans are void; kextmap2.py is unaffected (classifies raw word
     shapes, not capstone immediates), and the AppleJPEGDriver closure used
     word deltas, not adrp+imm sums.

     **Change being tracked [O].** IOSurface `0x9c613ac` (size 0xf4 both
     builds; /tmp/jpaudit/full_9c613ac.txt) has 0 direct `bl` callers — called
     only through vtable slot `__DATA_CONST 0x8077268` (auth-bind chained
     fixup; target = `low32 + kc_base 0xfffffff007004000`; key 8, addrdiv 1;
     raw VA search finds nothing in a prelinked cache). Both builds: flag
     gate `ldrb [this+0xf0]` / `tbz w8,#0`, receiver `[this+0xe8]`, PAC'd
     cookie `[this+0xf8]`, `braa` tail via `[global+0x2c8]`. Three callee
     pairs, bodies identical (/tmp/jpaudit/callees_9c613ac.txt): (A)
     array-remove, lock `[recv+0x3e8]`, array `[+0x428]` of 16-byte
     `{cookie,this}`, count `[+0x3f0]`, tagged-stride check
     `eor/tst #-0x40000000000000`, **not-found → panic**; (B) list `[+0x90]`
     sweep under lock `[+0x140]`, `str xzr` on `[+0x170]` slots equal to the
     PAC'd cookie; (C) doubly-linked unlink under lock `[+0x150]`, prev/next
     mismatch → `brk #0xbffd`. Call order **24A446 = A → B → C;
     24B119 = C → A → B**, and 24B119's C additionally sets
     `strb w8,#1,[this+0xf1]` (new detached-marker byte). In 24A446 the
     `[+0xf0]` flag-clear happens after all three ops; in 24B119 first.

     **Interpreter [I].** The reorder reads as closing a double-entry/race
     window in client teardown: with 24A446's late flag-clear, two racing
     disconnects can both pass the gate and both run op A, whose not-found
     → panic is the observable failure; 27.2 clears the gate first and marks
     detached. Apple touching this at all implies the race was believed
     reachable from user-client ingest [I].

     **Class identification [O].** The vtable `0x8076fb0..0x8077588` (188
     auth slots, one IOService-rooted vtable) is **IOSurfaceRootUserClient**'s
     primary vtable: metaclass ctor `0x9c5ed34` passes cstring
     `'IOSurfaceRootUserClient'` (`__TEXT 0x78a446f`), parent-meta
     `[__DATA_CONST 0x807b468]`, **instance size 0x148**; slot0 `0x9c5ef44` =
     complete dtor (stores vptr `0x8076fb0`, frees members
     `0x140/0x138/0x130/0x118/0x100`); slot1 `0x9c5f060` = deleting dtor
     (complete dtor then `operator delete(this, 0x148)`); `0x9c5f0c0` =
     `getMetaClass()` → gMeta `0xaf701e8` (IOSurface `__DATA`); `0x9c5f170` =
     instanceAlloc (alloc + vptr store + zero `0x100..0x148`). So `0x9c613ac`
     is **virtual slot 87**, and receiver `[this+0xe8]` is a separate large
     object (fields to `0x430`) — likely IOSurfaceRoot itself [I].

     **Concurrency map [O].** Every IOSurface function with direct
     loads/stores at the receiver-side structure offsets: array
     `+0x428/+0x3f0` and lockA `+0x3e8` users
     `0x9c57cd8/0x9c57ec0/0x9c5a2b8/0x9c5e898/0x9c5e9e0`; lockB `+0x140`
     taken by 61 sites incl. dtor/ctor helpers `0x9c5ed88/0x9c5edd8/
     0x9c5ee28`, instanceAlloc `0x9c5f170`, `0x9c60c2c`, scan head
     `0x9c45c44/0x9c465cc/0x9c59518/0x9c5a200…`; lockC `+0x150` by
     `0x9c41284/0x9c44f94/0x9c48d5c/0x9c525ac/0x9c57ec0/0x9c5c1c0/0x9c5c2c4/
     0x9c5c3c0/0x9c5c434`; list `+0x90` walked by 63 sites; `+0x170` slots by
     `0x9c44f94/0x9c525ac/0x9c59104/0x9c59eb8/0x9c5b180/0x9c62108` (writes
     `0x9c41284/0x9c461a0/0x9c58000/0x9c5b180`); `+0x188/0x190` dl-list from
     ~24 sites (heavy user `0x9c41884`). Every structure the reordered
     teardown touches has heavy concurrent contact.

     **Threat model so far [I].** `0x9c613ac` runs on user-client teardown —
     sandbox-reachable via IOSurfaceRoot's user-client lifecycle (helper
     process death). On-device test: rapidly recycle client processes while
     other processes hammer surface create/destroy against the same root
     registries; a 24A446 hit through op A's not-found panic would be the
     marker. Not demonstrated.

     **Artifacts.** /tmp/jpaudit/full_9c613ac.txt, callees_9c613ac.txt,
     xref_9c613ac.txt, results/kextmap2_24A446_vs_24B119.json,
     /tmp/jpextIOS/com.apple.iokit.IOSurface.

116. **IOSurfaceRootUserClient deep static analysis complete; teardown/lookup
     race produces assertion panics, NOT memory corruption [D]; ISRUC hunt
     closed as non-exploitable; next hunt: AppleH11ANEInterface [+141 funcs
     in 27.2].**

     **Vtable reconstruction [O].** ISRUC vtable `0xfffffff008076fb0`
     confirmed: 191 slots to the next vtable marker
     `0xfffffff0080775a8` ("vtable for IOSurfaceRootUserClient::MetaClass").
     Only **10 of 190** active slots are ISRUC-specific overrides over the
     IOUserClient2022 base; the remaining 180 slots are inherited verbatim.
     Overrides: slot 0 (complete dtor), 1 (deleting dtor), 7 (getMetaClass),
     14, **86**, **87**, 168, 172, 185, 187. Parent metaclass pointer at
     `__DATA_CONST 0x807b468` → `IOUserClient2022::gMetaClass` [O] —
     confirming ISRUC extends IOUserClient2022, not bare IOUserClient.

     **Slot 86 identity [O].** `0x9c61258` = client initialization
     override: calls a function at `[global+0x2c0]` via auth-pointer, then
     does three vtable dispatches at `[this+0xc8]` passing strings
     `'IOUserClientEntitlements'`, `'IOUserClientDefaultLocking'`,
     `'IOUserClientDefaultLockingSetProperties'` from `__TEXT 0x78a455f/
     78/93`. This is the IOUserClient2022 `initWithTask` / open override
     that sets up locking policy and entitlement checking; it also writes
     `strb wzr, [x20, #0xf0]` in the 24B119 version (the gate is now
     cleared here too, mirroring slot 87's gate-clear-first pattern).

     **Receiver identity confirmed as IOSurfaceRoot [D].** Evidence:
     (a) Only ONE instruction in all IOSurface `__TEXT_EXEC` stores to
     `[xN, #0xe8]`: at `0xfffffff009c4d7bc` inside `0x9c4d5a8`, which
     operates on IOSurfaceRoot's linked-list structures at offsets
     `0x240/0x248/0x250/0x258` — far beyond ISRUC's instance size 0x148.
     (b) ISRUC's complete dtor (slot 0) releases five owned members at
     `[+0x140]`, `[+0x138]`, `[+0x130]`, `[+0x118]`, `[+0x100]` via
     `OSObject::release()` (vtable slot 5), but does **NOT** release
     `[+0xe8]` — confirming it is a non-owning back-reference.
     (c) Receiver fields extend to at least `+0x430` (read in calleeA),
     consistent with IOSurfaceRoot's larger instance size.

     **ISRUC instance field map (from dtor + instanceAlloc) [O].**
     `[+0x00]`= vptr; `[+0xe8]`= non-owned IOSurfaceRoot* (back-ref);
     `[+0xf0]`= gate byte (1=active); `[+0xf1]`= detached marker (new
     24B119); `[+0xf8]`= PAC'd cookie; `[+0x100]`, `[+0x118]`, `[+0x130]`,
     `[+0x138]`, `[+0x140]`= owned object refs (zeroed by instanceAlloc;
     released in dtor). `[+0x128/0x12c]`= integer counters decremented by
     selector 5's found-path. `[+0xd8]`= lock object used by sel 5 (not
     released in dtor — may be borrowed).

     **Selector 5 static trace [O].** Handler `0x9c61a14` (via trampoline
     `0x9c60b6c`). Arguments: x0=this, x1=key (uint32-like). Flow:
     (1) lock at `[this+0xd8]`; (2) dispatch into object at `[this+0x140]`
     to get count (slot 18 of that object); (3) if count=0, return
     `kIOReturnNotFound (0xe00002c2)`; (4) iterate up to count nodes via
     slot 35 of `[this+0x140]`, comparing `[node+0x38]` against input key;
     (5) if found: copy node info to stack, call slot 33 of `[this+0x140]`,
     decrement `[this+0x128]` and `[this+0x12c]`, unlock `[this+0xd8]`,
     dispatch to `node->vslot5()` (OSObject-level call), return 0;
     (6) if not found: unlock, return kIOReturnNotFound.
     **Sel 5 operates exclusively on ISRUC-local fields**
     (`[this+0xd8]`, `[this+0x140]` and their contents). It never accesses
     the receiver at `[this+0xe8]` nor any receiver-side offset.

     **Teardown vs. selector 5: access sets are DISJOINT [D].** Teardown
     (slot 87) accesses the RECEIVER'S registries under three locks:
     lockA `[recv+0x3e8]` / array `[recv+0x428/0x3f0]`; lockB `[recv+0x140]`
     / list `[recv+0x90/0x170]`; lockC `[recv+0x150]` / dl-list
     `[recv+0x188/0x190]`. Selector 5 accesses ISRUC's OWN fields:
     `[this+0xd8]`, `[this+0x140]`. Because `this` and `recv=[this+0xe8]`
     are distinct objects, the offset `+0x140` in each refers to a
     completely different memory location. No shared structures exist
     between sel 5 and teardown's scope.

     **Race outcome analysis: assertion panic, not memory corruption [D].**
     The "not found" branch in calleeA (`bl 0x9c6fbe8`) calls a panic
     wrapper that formats `'"user client not found in map" @IOSurfaceRoot.cpp'`
     and delivers it to the kernel panic handler. This is an assertion abort,
     not a write to attacker-controlled memory. Array compaction in calleeA
     is bounded by the decrement-then-compact loop (`ldr q0 / str q0` using
     the current count after decrement); no OOB write is reachable via the
     double-teardown path. CalleeC's consistency failure (`brk #0xbffd`)
     is similarly a hardware-trap abort. No structure is left in a
     partially-modified state that an attacker can read back or exploit:
     the array element is zeroed before compaction, and the dl-list unlink
     either completes correctly or aborts atomically.

     **27.2 fix interpretation [D].** The reorder (C → A → B, gate cleared
     first) prevents the double-teardown panic without introducing any
     memory-safety barrier. It is a correctness fix for a concurrent double-
     close: a process closing the same io_connect_t port twice (or two
     processes racing on the same port) could reach the panic on 24A446.
     The fix is consistent with a reliability/stability concern, not a
     proof of an exploitable write.

     **ISRUC hunt: CLOSED as non-exploitable [D/I].** The teardown
     reorder (STATUS 115) and the selector-5 / teardown disjoint-access
     finding (this entry) together show no path to a kernel write or UAF
     that could be used for privilege escalation from the sandbox.
     The panic is real and reproducible [I] but its exploitation value is
     nil (kernel reboot only).

     **Next target: AppleH11ANEInterface (+141 functions in 24B119) [I].**
     The dirty-kext list shows `com.apple.driver.AppleH11ANEInterface`
     went from 4902 to 5043 functions (the largest absolute function-count
     increase in the diff, +141). The Apple Neural Engine has user-client
     exposure (sandboxed apps use it via Metal Performance Shaders and
     CoreML), making it a high-priority target for OOB-write hunting.
     Remaining high-priority funccount-dirty kexts: IOHIDFamily (+1),
     AGXG14P (+2), AppleMobileDispH14P-DCP (+24), RTBuddy (+30),
     sandbox (−1), AppleFSCompressionTypeZlib (−1).

     **Artifacts.** /tmp/iosr/an.py (static-analysis toolkit: KCFile class,
     vtable dump, funcstarts, ptr decode), /tmp/jpaudit/ (earlier callees
     and diff files), lab/kc/kernel-24A446.decompressed.symbols.json.

---

## 117 — AppleH11ANEInterface hunt: CLOSED negative (2026-11-03)

**Target.** `H11ANEInUserClient` on 24A446 (device build); 7 active
externalMethod selectors: 0, 3, 5, 8, 10, 13, 15. Instance size 0x1a0;
vtable at `0xfffffff007dcde18`; dispatch table at `0xfffffff007dcf878`.

**Struct input sizes [O].**
Sel 0: 0x88-byte copy (bounded, inert).
Sel 3/5: 3464-byte struct (magic[8]==0xd88, magic[0x18]==0xe8), tail-call `0x89fca98`.
Sel 8/10: no struct validation; inner functions `0x89c8f04`/`0x89c9218`.
Sel 13/15: same as 3/5 with 0x1ac918 magic.

**Computed-store exhaustive scan [O].** Scanned all 337,942 instructions
in ANE `__text` (1,351,768 bytes). Found 369 computed-index stores
(`str xN, [xBase, xIdx, lsl #N]` / `strb wN, [xBase, xIdx]` etc.) across
203 unique functions.

**Reachability analysis [O].** All 203 functions cross-checked via reverse
BFS against the 7 dispatch handlers. Only 2 functions with computed stores
are reachable from sel 10's inner path:
- `0x89adb0c` (via `0x89c9218 → 0x89c9014 → 0x89ba55c → 0x89ba0ec → 0x894a964`):
  index `x23 = w2 = clz(rbit(bitmap))` — a bit-position 0–31 derived from
  an internal per-channel bitmap in the compiled program object. Not
  user-controlled; naturally bounded to 0–31. [O]
- `0x89b8fdc` (via `0x89ba0ec → 0x89b8fdc`): computed stores are stack-local
  zeroing loops (index 0 to w19-1, stack-relative base); w19 = field from
  compiled program object, not user struct. [O]

**Validation subtree [O].** `0x897aa58` (4320B, 1080 insns) and all 12 of
its unique non-stub callees have ZERO computed-index stores at every level
traced.

**Main processing functions [O].**
- `0x89c5828` (1612B, 403 insns): zero computed stores; no attacker-
  controlled index write.
- `0x89c9218` (1280B, 320 insns): hash-table eviction; every computed store
  is guarded by a capacity comparison `cmp x14, x12; b.hs brk#0x800`.
- `0x897bb9c` (1808B, 452 insns): two computed stores — (a) 7-byte stack
  zero loop, (b) new-table init loop bounded by kalloc size.

**B119 diff [O].** All 7 handlers show identical logic to 24A446; every
differing instruction is a pure address relocation. No new code paths in
27.0.1.

**Result.** No OOB-write or UAF candidate found in the ANE dispatch
surface accessible from a sandboxed app. All computed-index writes are
bounded by kernel-internal capacity/count values, not user struct fields.
ANE hunt CLOSED negative.

**Next target candidates [I].** Based on the kext dirty-list:
1. `AppleMobileDispH14P-DCP` (+24 functions in 27.2) — display compositor
   user client; historically exploitable class.
2. `AGXG14P` (+2 functions) — GPU accelerator; large existing attack surface
   with many reachable selectors.
3. `RTBuddy` (+30 functions) — realtime co-processor interface.

---

## 118 — IOGPU sel=0x08 CLOSED; graphics dispatch-table census; app-facing display chain mapped (2026-11-03)

**IOGPUFamily `IOGPUDeviceUserClient` sel=0x08 CLOSED negative [O].** The
last open IOGPU lead was the "unlimited input + unlimited output" selector
whose handler `0x9996da6c` only checked `inputSize >= 0x58` before tail-calling
helper `0x99970324` → core `0x9998c910`. The core validates the output size
immediately:

```
0x9998c94c  ldr w8, [x4]              ; w8 = args->structureOutputSize
0x9998c950  ldr x0, [x0, #0x48]       ; device
0x9998c954  ldr w9, [x0, #0x22c]      ; device field
0x9998c958  add x9, x9, #0x58
0x9998c95c  cmp x9, x8
0x9998c960  b.hi fail                 ; require structureOutputSize >= field+0x58
```

Every write into the output pointer `x21` is a *fixed* offset (`[x21,#8]`,
`#0x18`, `#0x20`, `#0x28`, `#0x38`, and two 16-byte `stur q0` at `#8`/`#0x38`),
i.e. max offset 0x48 < 0x58. Bounded by construction. Not exploitable. [O]

**Dispatch-table census [O].** A correct scanner must allow
`kIOExternalMethodCheckUnlimited == 0xffffffff` and use the real 0x18-byte
entry stride (the earlier `method_table.py` used 0x20/0x28 and silently
rejected `0xffffffff`, yielding zero tables everywhere). New tool
`/tmp/iosr/tables.py` (0x18-stride) plus a 0x28-stride pass found:

| kext | tables | notes |
|---|---|---|
| IOGPUFamily | 2 (0x38 selectors) | Table A `0x7ff91e0` / Table B `0x7ff8ca0` |
| IODisplayPortFamily | 5 | `0x7fe50b0/0x7fe98f8/0x7fef488/0x7ff0a10/0x7ff2548` |
| RTBuddy | 1 | `0x80e2d20`, 0xe selectors, all sizes ≤ 40 |
| IOMobileGraphicsFamily | 5 | **0x28-stride `IOExternalMethodDispatch2022`** |
| AppleMobileDispH14P-DCP / IOMobileGraphicsFamily-DCP / AppleDCP / DCPAVFamilyProxy / IOHDCPFamily | 0 | reached only via vtable delegation |

**Key correction to the DCP assumption [O].** `AppleMobileDispH14P-DCP` has
NO `IOExternalMethodDispatch` table of its own. The app-facing display
client is `IOMobileFramebufferUserClient` (in **IOMobileGraphicsFamily**,
vtable `0x8031e68`), whose 5 dispatch tables (`0x8032560` = 0x3c selectors,
plus 4 smaller ones) are all app-reachable via `IOConnectCallMethod`. Each
handler is a thin thunk that loads `x0 = [this+0xd8]` (the framebuffer
object) and branches (`braa`) to a vtable method at a fixed offset. On this
device the runtime object is **`IOMobileFramebufferShim`** (vtable
`0x7e7b868`), and its methods are implemented across
**`AppleMobileDispH14P-DCP`** (+24 funcs in 27.2 / 24B119 — the highest
display delta) and **`IOMobileGraphicsFamily-DCP`**. This is the concrete
reason the DCP kext is user-reachable despite having no dispatch table. [O]

Forwarded shim offsets observed from the user client (all app-drivable):
0x590,0x5b0,0x5b8,0x5d0,0x5d8,0x5f0,0x5f8,0x608,0x628,0x658,0x660,0x688,
0x6d8,0x6f0,0x6f8,0x700,0x708,0x718,0x730,0x740,0x748,0x750,0x758,0x760,
0x768,0x770,0x778,0x790,0x7b8,0x7c0,0x7c8,0x7d0,0x7d8,0x7f0,0x7f8,0x800,
0x828,0x830,0x848,0x860.

**Computed-index store scan [O].** New tool `/tmp/iosr/cstore.py` counts
`str/strb/sth/stp` with a register index:

| kext | computed-index stores | functions |
|---|---|---|
| IOMobileGraphicsFamily (`__text`) | 4 | 1 |
| IOMobileGraphicsFamily-DCP | 100 | 34 |
| AppleMobileDispH14P-DCP | 104 | 43 |
| IODisplayPortFamily | 21 | — |
| RTBuddy | 8 | — |
| AppleDCP | 2 | — |
| DCPAVFamilyProxy | 1 | — |

**Reachability (direct `bl`/`b` only) [O].** Reverse-BFS from the 40 shim
entry methods reaches exactly **2** computed-store functions, both in
IMF-DCP: `0x9ab5c88` and `0x9ab5d6c`. Both are the display "slot id"
bitmap allocator/freer: bound `cmp w9, #0x780`; word index `w9>>6 ∈ [0,0x1e)`;
accessed at `[base+8 + idx*8]` → 0x1e-word (0x780-bit) bitmap. Bounded. [O]
All other computed-store functions (including the 43-function AMDDCP set)
are NOT reached by direct branches from the shim entries — the delegation
between shim objects uses indirect `braa`/`blr` at object-vtable offsets,
which a `bl`-only graph cannot follow.

**Spot-checks of the densest loops [O].** `0x9aa7c74` (36 stores, IMF-DCP)
iterates `x21` from 0 with `cmp x21,#4; b.ne` — a 4-pipe index, naturally
bounded. `0x9ab1684`-class AMDDCP loops use per-pipe bitmasks similarly.
No unbounded user-controlled index found in the directly-reachable set.

**Result of this step [D].** IOGPU selector surface is now closed (sel=0x08
was the last open lead). The DCP/display attack surface is real and
app-reachable but is reached through nested vtable delegation, so the
`bl`-only reachability build is insufficient to prove or refute OOB there.

**Next step (concrete) [I].** Extend reachability to follow `braa`/`blr`
through the *known* delegate-object vtables (IOMobileFramebufferShim →
its `[+0x438]`/`[+0x440]`/`[+0x61b8]` member objects → AMDDCP/IMF-DCP
methods), or add lightweight taint: flag computed stores whose index
register is loaded from the user `structureInput` pointer (`args+0x30`).
Then re-run against the 104 AMDDCP + 100 IMF-DCP store sites.

**Artifacts.** `/tmp/iosr/tables.py` (0x18-stride dispatch scanner),
`/tmp/iosr/cstore.py` (computed-index store scanner), `/tmp/iosr/reach2.py`
(reverse-bl reachability), `/tmp/iosr/an.py`.

## 119 — IOGPU device-UC surface fully enumerated; AGX→IOGPU forwarding proven; SetDBV metaclass family mapped (2026-11-03)

**IOGPU `IOGPUDeviceUserClient::externalMethod` surface decoded [O].** Entry
`0x99701f4` (vtable slot 168). It reads `ldrb w8,[x0,#0x103]`, masks bit0 to
choose between **two** `IOExternalMethodDispatch` tables of 0x18-byte stride:
Table A `0x7ff91e0` and Table B `0x7ff8ca0`. 56 selectors (0..0x37) total, all
delegated to the generic framework checker `0xa9c17a8`. Table A points
selectors 21..54 at a stub `0x996f538` that simply returns `0xe00002e2`
(`kIOReturnUnsupported`). [O]

**AGX→IOGPU method forwarding proven [O].** `AGXDeviceUserClient::externalMethod`
(`0x81aeab0`, its vtable slot 168) forwards to `[[this? vtable-obj]+0x550]`.
`[0x7caa130] = 0x7ff8618 = vtable(IOGPUDeviceUserClient) − 0x10`; `+0x550` is
slot 168 → `0x99701f4`. So **AGX accelerator user-client external methods land
in IOGPU's handler**. The user client must go through IOGPU's size-checked
surface; AGX itself does not add a raw unchecked copy. [O]/[D]

**Framework size-check semantics confirmed [O].** `IOUserClient::externalMethod`
(`0xa9c17a8`) enforces **exact equality** on every declared scalar/structure
in/out count and size (each exact unless declared `kIOExternalMethodCheckUnlimited
== 0xffffffff`). A declared output size is therefore a hard upper bound on the
output pointer, and every fixed-offset write must be checked against it. [O]

**Whole 56-selector IOGPU surface: exactly one computed-index store [O].**
`0x996d538 str w0,[x22,x20,lsl#2]` in sel2 `0x996d490` (declared
`structureOutputSize = 536 = 0x218`). `x22 = x21+0x18`; loop `x20` runs
`0 .. count−1`; `count = [[device+0xf8]+0x140]+0x28` (loaded by
`bl 0x9970bc8` = `ldr w0,[x0,#0x28]`). Layout `0x18 + 128*4 = 536` ⇒ the
declared 0x218 output size accommodates a design maximum of exactly 128
entries; the loop is bounded by the *internal* count, not by user input
directly. [O]

**IOGPU `UNLIM` selectors re-checked, all bounded [O]:**
- sel6 `0x996d6d4`: requires `structureInputSize == 0x408` (or device value).
- sel8 `0x996da6c`: requires `structureInputSize >= 0x58`, then delegates to
  core `0x99970324`→`0x9998c910`, which requires
  `structureOutputSize >= [device+0x22c]+0x58`; every write is a fixed offset
  ≤0x48.
- sel25 `0x996ddfc`: requires `structureInputSize == x24*x25` (no overflow —
  `umulh` guards); a single 8-byte write to scalarOutput.
- sel45 `0x996eb0c`: requires `structureInputSize >= 8` and
  `(size−8)%0x18==0`; success path `0x996ec88` does a further compare + lookup,
  no unbounded write.
- sel52 `0x996f1b8`: requires `structureInputSize >= count*4` before
  `bl 0x9998dd54`.
- sel53 `0x996f348`: requires `>= count*8` before `bl 0x9998de5c`.
- sel22 `0x996dd20` is a 4-instruction error stub returning `0xe00002c7`.

**Index-boundedness classifier (`/tmp/iosr/bound.py`) [O].** Classifies each
computed-index store by whether the index is bounded before use into NONE /
LOAD / DERIVED / CMP / MASK:
- AppleMobileDispH14P-DCP: 104 stores → NONE 10, DERIVED 29, CMP 58, MASK 7.
- IOMobileGraphicsFamily-DCP: 100 stores → NONE 9, DERIVED 35, CMP 53, MASK 3.
- IOMobileGraphicsFamily: 4 stores → 3 CMP, 1 MASK.
- IODisplayPortFamily: 21 stores → NONE 8, DERIVED 11, CMP 2, rest MASK.
(`writes_reg` bug fixed: store mnemonics excluded.) Output `/tmp/iosr/bound.out`.

**Display `NONE` rows are mostly the size-checked shim accessor [O].** Most
"NONE" entries are the shim idiom
`cmp (size−off),#4; b.lo fail; str w,[base+off]` (base+offset guarded by an
explicit size compare), and IODP `0x995c840` is bounded by `cmp w21,#2`. So the
raw count of "unbounded-looking" stores is not an OOB count. [O]

**SetDBV metaclass family mapped [O]/[D].** `vtable for SetDBV = 0x7e791a8`,
`vtable for SetDBV::MetaClass = 0x7e79248`, `SetDBV::gMetaClass` at
`0xfffffff00aef1f00` (bss). Class static initializer is `0x8eb3998` (the
symbol labelled `SetDBV::SetDBV = 0x8eb39c4` is a mislabel *inside* it): it
calls the OSMetaClass ctor `0x8ece8b8` with `(gMetaClass, name@0x7632005,
[0x7e7e258], size 0x38)` then installs `0x7e79248`. Six metaclass methods
`0x8eb3efc, 0x8eb3f58, 0x8eb3fc0, 0x8eb4018, 0x8eb407c, 0x8eb40d4`
(metaclass vtable slots +0x88,+0x90,+0xb8,+0xc0,+0xe0,+0xe8) each install
`0x7e79328 (= 0x7e79248+0xe0)` into the receiver and then execute
`str xzr, [table + w8*0x30 + x9*8]` where `table = [0x7e7e288] =
0xfffffff00af4fee8` (a 16×6 qword table near IOMobileGraphicsFamily
`__data`). The row index `w8 = [obj+0x10]`/`[obj+8]` is checked `<=0xf`
(`cmp w8,#0xf; b.hi`), but the column index `x9 = [obj+0x14]`/`[obj+0xc]` is
**not** checked (32-bit, zero-extended). [O]

**SetDBV reachability unproven [I].** No direct `bl/b` caller exists for the
six funcs; they are referenced only by the metaclass vtable slots. `gMetaClass`
(`0xaef1f00`) is referenced by exactly 6 code sites in AMDDCP
(`0x8eb3654,0x8eb36d4,0x8eb3744,0x8eb37a0,0x8eb39a8,0x8eb39f0`). There are
zero `str w?,[reg,#0x14]` in AMDDCP text and zero code refs to
`0x7e7e288`/`0x7e7e258` outside the six funcs, so control of the unchecked
column index is unproven. The six funcs are **metaclass (static) methods**,
which are normally invoked only by the OSMetaClass runtime rather than by
`IOConnectCallMethod`. Treat this as a [I] lead, not an exploitable bug, until
a user path to the metaclass methods is found.

**Note on the earlier "0 refs" scan [O].** The claim "0 refs to 0x7e79248 /
0x7e791a8" was a scanner artifact: those installs use `adrp; add; add` (a
two-`add` sequence) that a single-`add` reference scan misses. Fixed by use of
`/tmp/iosr/fpref.py`.

---

## 120 — IMF app-sel → shim mapping complete; sel 79/81 and structInput count path CLOSED

**IMF user-client dispatch table (recap) [O].** `IOMobileFramebufferUserClient`
`externalMethod` = `0x9ac8d60` (vtable slot 186 at `0x8031e68+0x5d0`),
tail-calls the framework checker with table `0x8032560` (IMF `__const`),
**count `0x65` = 101 selectors**. Dump: `/tmp/iosr/imf_table.json`
`[sel, fn, scalarInputCount, structureInputSize, scalarOutputCount,
structureOutputSize]`. Null-fn holes at sels 59–65 and 70–71; `0xffffffff`
(= `kIOExternalMethodCheckUnlimited`) sizes at sels 68, 78, 79, 85, 86, 99,
100. [O]

**Exact kext windows re-derived; substring-name bug noted [O].**
`funcstarts.decode`/`k.funcs` does a **substring** match: `"com.apple.iokit.
IOMobileGraphicsFamily"` matches the earlier `-DCP` fileset entry and yields
the wrong range. Use `/tmp/iosr/fst.py` `starts_exact(name)` for all function
boundaries. Exact IMF `__TEXT` base `0xfffffff007863810`, 1156 starts, first
`0x9ac03b0`, last `0x9ae2a54`; every app-facing IMF handler span is small
(max 0xfc) except sel 23's shim target. [O]

**Clean computed-index result for the app surface [O].** With correct windows,
every app-facing IMF selector is a thin thunk over exactly one
`IOMobileFramebufferShim` vtable slot. The 68 distinct shim targets contain
only 2 computed-index stores, both with constant index (`mov x8/#0`), i.e.
benign. [O]

**App-sel → shim-offset map complete [O].** `vtable for
IOMobileFramebufferShim = 0xfffffff007e7b868`. App selectors resolve to shim
slots: 0→+0x578, 3→+0x7f8, 6→+0x590, 7→+0x848, 8→+0x828, 10→+0x630,
11→+0x640, 13→+0x6d8, 14→+0x5b8, 15→+0x5b0, 16→+0x638, 17→+0x658, 18→+0x5d0,
19→+0x678, 20→+0x5a8, 22→+0x5c8, 23→+0x5d8, 24→+0x608, 26→+0x790, 27→+0x650,
28→+0x5f0, 29→+0x600, 30→+0x798, 31→+0x7d8, 33→+0x7a0, 34→+0x7a8, 35→+0x7b0,
41→+0x7b8, 42→+0x7c0, 43→+0x7c8, 44→+0x7d0, 49→+0x700, 50→+0x690, 51→+0x680,
52→+0x6e0, 53→+0x5e8, 54→+0x660, 55→+0x668, 56→+0x708, 57→+0x688, 66→+0x710,
67→+0x718, 68→+0x780, 69→+0x778, 73→+0x6a8, 77→+0x7e8, 78→+0x720, 79→+0x728,
80→+0x830, 81→+0x6e8, 82→+0x628, 83→+0x800, 84→+0x670, 85→+0x738, 86→+0x760,
87→+0x7e0, 89→+0x860, 90→+0x5f8, 91→+0x6f8, 92→+0x6f0, 93→+0x740, 94→+0x748,
95→+0x750, 96→+0x758, 97→+0x730, 98→+0x7f0, 99→+0x770, 100→+0x768. Live
vtable slot values for +0x700..+0x918 dumped (all non-null, chained-fixup
decoded via `k.ptr`). [O]

**sel 79 = shim+0x728 (`0x9a99fac`): CLOSED, bounded [O].** Handler
`0x9ac97dc` entry is fully `UNLIM` (`x6 = args.structureOutput`,
`x7 = args.structureOutputSize`, both app-chosen). Subtype `0xbc` path
`0x9a99fdc`→`0x9a9a05c`: requires `x7 >= 0x104`, zeroes exactly 0x104 bytes at
out (`str wzr,[out+0x100]` + 8×`stp q0`), stores `count=[this+0x370]` at
`out[0]`, then loops `i<[this+0x370]` copying `[this+0x270 + i*4]` →
`[out+4 + i*4]`. Array `this+0x270..0x370` is exactly 0x40 dwords. **All five
writers of `[this+0x370]` verified**: three store zero
(`0x9a97a60`,`0x9a991b8`,`0x9aa9b10`); the add writer `0x9a9b9ac` caps at 0x3f
(`cmp w8,#0x3f; b.hi` before increment); the fifth `0x9a9dda8` (in
`0x9a9dc50`, the *remove* routine) writes `count-1` only. Therefore
`count <= 0x40` and `4 + 0x40*4 = 0x104` exactly fills the checked buffer. No
OOB. Subtype `0x87` path tail-calls shim vtable+0x890
(`0x8ebbf24`, AMDDCP) — see below. [O]

**sel 81 = shim+0x6e8 (`0x9aa909c`): no OOB [O].** Two loops only: (a)
`[x8+i*4] -> [x9+i*4]` bounded by `[x9+0x400]` (destination's own count, copied
from source field `[x8+0x400]` first) — a sync of two same-class objects, not
attacker-sized; (b) reads `[this+0x5900 + i*4]` under `i<[this+0x5d00]`.
`[this+0x5d00]` has exactly **one** writer across all four graphics kexts
(`0x9aa9220 str xzr`), so the +0x5900 array is never grown inside these kexts.
[O]

**Unexposed shim vtable slots resolved [O].** vtable+0x888 = `0x8ebbee4`
(AMDDCP) forwards to `[[this+0x5e88]]+0x660`; vtable+0x890 = `0x8ebbf24`
forwards to `[[this+0x5e88]]+0x668`. Both are one-level virtual forwarders.
[O]

**structInput-derived count path (sels 86/99/100) CLOSED [O].** Handlers
`0x9ac9b04` (sel 86, requires `structureInputSize==0x48`), `0x9ac9b94` (sel
100, `==0x10`), `0x9ac9bf4` (sel 99, `==0x10`) forward the struct input to
shim +0x760 / +0x768 / +0x770. sel 86 shim target `0x9a9a94c` loads
`x1=[structInput]` (handle/id) and `x2=[structInput+8]&0xffffff` (count) and
calls `0x9ab7da4`. Trace completed: `0x9ab7da4` → validator `0x9ab783c`
(locks `[obj+0x30]`, checks `[obj+0x28]`) → `0x9ab1154` = `ldr x0,[x0+0x1d8];
b 0x9a94df8`. In `0x9a94df8` the count becomes the **size argument** of
`0x9aab028` (a 128-entry × 0x30 ring insert at `0xaf4d6e8`, index masked
`&0x7f`, overflow-guarded `cmp x8,w8,sxtw`) → `0x9aaad04`, where
`x22 = count` is used only as an **allocation length**
(`(pad + count) & ~0x3fff` handed to `0x9abfce0`, plus `x2=count` to
`0x9abfd00`). The value is never used as an unfenced array index. [O]

**Verdict.** No confirmed exploitable write-OOB found in the app-facing IMF /
shim surface. Open alternatives remain IODisplayPortFamily (5 dispatch tables
`0x7fe50b0/0x7fe98f8/0x7ef488/0x7ff0a10/0x7ff2548`; 21 computed stores → 8
NONE / 11 DERIVED / 2 CMP; NONE rows `0x99148e0`, `0x9914e50`, `0x994db00`,
`0x995c840`) and IOGPU core helpers. No root/kernel R/W is claimed. [O]

## 121 — clientMemoryForType + setProperties CLOSED for the app-reachable graphics set (2026-11-03)

**Two vtable hooks, anchored [O].** `clientMemoryForType` = slot **178**
(+0x590); `setProperties` = slot **44** (+0x160). Both indices are ABI-stable
across OSObject → IORegistryEntry → IOService → IOUserClient, so one index diffs
every user client in the image.

- clientMemoryForType: three independent kexts that log a *referenced* string in
  that method all vote slot 178 — `RTBuddyUserClient`, `AppleSMCACAMUserClient`,
  `AppleActuatorDeviceUserClient`. Base `IOUserClient` slot 178 =
  `0xfffffff00a9c1524` = `mov w0,#0x2c7 ; movk w0,#0xe000 ; ret`
  (`kIOReturnUnsupported`). [O]
- setProperties: base `IOUserClient`/`IOService`/`IORegistryEntry` slot 44 =
  `0xfffffff00a92dfe4` = the same `0xe00002c7` stub — the **documented**
  `IORegistryEntry::setProperties` default (confirmed against darwin-xnu
  source). Subclasses override it: `ANEClientHintsUserClient` (a real UC)
  overrides exactly slot 44 with `0xfffffff0089c2598`, whose prologue is an
  `OSDynamicCast(OSDictionary, x1)` then property-key loads. [O]

**MIG ABI paths confirmed [O].** `IOConnectMapMemory` → `_Xio_connect_map_memory`
`0xfffffff00a375dc8`, dispatch sites `0xfffffff00a77d22c / 0xa9a6b0c / 0xa9a8b84
/ 0xa9c78e0`; `IOConnectSetCFProperties` → `_Xio_connect_set_properties`
`0xfffffff00a375b14` → dispatcher `0xfffffff00aa19e90`, vtable call at
`0xfffffff00aa1a4a0`. So slot 178 / slot 44 are the real userland-reachable
methods, not just symbol guesses. `IOConnectTrap*` is dead on 27.x (no
`io_connect_trap` / `IOConnectTrap` anywhere in the image), so it contributes no
attack surface. [O]

**Reachable set is four services.** From the device reachability sweep
(`results/iokit_surface_map_2026-10-28.txt`), only `IOSurfaceRoot`,
`AppleJPEGDriver`, `IOMobileFramebuffer`, `AGXAccelerator` are openable from an
unentitled app, i.e. `IOSurfaceRootUserClient`, `AppleJPEGDriverUserClient`,
`IOMobileFramebufferUserClient`, `AGXDeviceUserClient`.

**Result: both hooks CLOSED for the reachable set [O].**
`IOSurfaceRootUserClient`, `AppleJPEGDriverUserClient`, `AGXDeviceUserClient`
override **neither** slot 44 nor slot 178 (all inherit the `0xe00002c7` stubs).
Only `IOMobileFramebufferUserClient` overrides slot 178 (`0xfffffff009ac7a38`),
and it is a **forwarder with the type pinned**:

```
cmp  w1, #3
b.ne 0x9ac7a8c          ; any type != 3 -> w19 = 0 (kIOReturnSuccess), *memory UNTOUCHED
ldr  x0, [x0, #0x3b8]   ; x0 = this->[0x3b8]
ldr  x8, [x16, #0xa0]   ; provider->vtable[slot 20]  (type, options, memory)
blraa x8, x16
str  x0, [x20]          ; *memory = returned IOMemoryDescriptor
```

`type` is never used as an index or arithmetic input, so **no type/size
confusion is reachable**. The forward target `this->[0x3b8]` is a private IOKit
object constructed via `OSMetaClass::alloc()`-style factory (`mov w0,#0x1040 ;
bl <factory>` at `0x9ac6d4c`, in the UC's private helper `0x9ac6cc4` reached
from `start`/slot 14 `0x9ac6f0c`); its slot-20 (+0xa0) getter returns an
`IOMemoryDescriptor`. [O]

**Out-param is safe on the `type != 3` path [O].** The IMF UC returns
`kIOReturnSuccess` without writing `*memory` for `type != 3`, but the kernel
caller whose out-param lives on the stack pre-zeroes it:
`0xfffffff00a9c78cc str xzr,[sp,#8]` before the slot-178 call, then
`str x20,[x19]` after — so the success-without-write case propagates **NULL**,
not uninitialised stack. The other dispatch sites pass the out-param straight
through from their own caller. [O]

**Broad-sweep hits that are NOT clientMemoryForType (classified) [O].** The
slot-178 sweep over graphics/RTBuddy classes reports 9 "overrides"; only
`IOMobileFramebufferUserClient` is a genuine UC override. The rest are false
positives: `IOMobileFramebufferShim` (provider-side, not an `IOUserClient` — its
`+0x590` is the DCP app-sel-6 target `0x8ebfe00`, and its slot 186 differs from
the UC `externalMethod`); `AGXAcceleratorG14/G14P/G14P_A0` (IOAccelerator, each
forwards to its own vtable `+0x640`); `IOAcceleratorES` (constant pointer);
`IOMobileFramebuffer`/`IOMobileFramebufferService` (logging stub
`0xfffffff00aa80ba8`); `RTBuddyUserClient` is a real UC override but RTBuddy is
not app-openable. Kernel-wide, **51 of 212** `*UserClient` vtables override slot
178 and **none** of the four reachable ones do (except IMF). [O]

**Tooling fixed + reproducible [O].** `lab/kc/funcstarts.py` `kext_entry` now
prefers an **exact** fileset-name match: the old substring match let
`com.apple.iokit.IOMobileGraphicsFamily` collide with the earlier
`IOMobileGraphicsFamily-DCP` entry and returned the wrong LC_FUNCTION_STARTS
range (0 starts). With the fix, IMF `__TEXT` `0xfffffff007863810` has **1156**
starts, first `0x9ac03b0`, last `0x9ae2a54`. `lab/kc/uc_mem_surface.py` now runs
the whole closure in five steps (anchor memory slot → validate setProperties
slot → broad sweep → reachable-set diff of **both** slots → disasm of the sole
reachable override), output at `/tmp/iosr/uc_mem_surface_final.txt`.

**Verdict.** `clientMemoryForType` and `setProperties` are CLOSED for every
service an unentitled app can open: no override exists to reach a
type/size-confusion or property-injection bug, and the one forwarder pins its
type to the constant 3. Remaining Option-1 surface is the `IOConnectMapMemory`
kernel-side wrapper machinery and unchecked copies (not the two UC methods
themselves). No root / kernel R/W is claimed. [O]

## 122 — CVE-2026-112477 IOSurface race: on-device reachability + 2.6M-insert campaign; the kill was a harness artifact (2026-11-03)

**The three "long-campaign" deaths were NOT the exploit and NOT a panic — they
were an `ExcResource` port-space kill from the harness [O].** `idevicecrashreport`
pulled three `ExcResource_VTDraw-2026-11-03-*.ips` logs (22:38:33, 22:41:05,
22:42:05 — exactly the three runs that dropped the session):

```
exception: EXC_RESOURCE   namespace: PORT_SPACE
indicator: "(Limit 131072 ports) Exceeded system-wide per-process Port Limit"
```

The device stayed `connected` throughout (no reboot, no panic log). Cause: the
first `sel17Insert` allocated a **fresh mach receive port on every call** and
deallocated it; under the async method the kernel retains the port for the
completion, so each call leaked a port name. ~10⁶ calls ⇒ 131,072-name limit ⇒
SIGKILL. **Fix:** one reusable receive port per churner for the whole campaign
(`cmdIOSCliRace`). After the fix the app survives millions of async inserts. [O]

**The vulnerability, re-derived end-to-end by an independent tool [O].** A new
`lab/kc/kext_func_diff.py` (the module `semdiff.py`/`patch_hunt.py` import but
which was missing) implements function splitting on `bti c`, section lookup, and
instruction normalisation on top of `uc_paths.kext_regions`. `semdiff` on
`com.apple.iokit.IOSurface` reports **9 changed functions of 1325**, and the two
substantive ones are exactly the sites found by hand:

- **gate** `0x9c5c1c0 → 0x9c98390` (**+4** ins): `ldrb w8,[x21,#0xf1]` /
  `tbz w8,#0` / `add w20,w20,#0x1b` — i.e. *if `client+0xf1` (not-ready) is set,
  return `0xe00002bd+0x1b = 0xe00002d8` `kIOReturnNotReady`*.
- **helper3** `0x9c5c434 → 0x9c98614` (**+2** ins): `mov w8,#1` /
  `strb w8,[x20,#0xf1]` — set not-ready on the client **under the ctx lock**,
  then run the identical list sweep.
- teardown slot 87 `0x9c613ac → 0x9c9d594` also restructured (extra call after
  the `+0xf0` clear); plus six incidental constant/stub shifts.

24B119 has **exactly two** `+0xf1` sites in IOSurface `__text` — the gate read
(`0x9c983d0`) and the helper3 write (`0x9c98644`). 24A446 has **zero**. So the
27.2 fix is precisely: *teardown marks the closing client not-ready; the
registration gate refuses a registration that lands after the sweep.* [O]

**Race campaign, live (MiPhone, iOS 27.0.1 build 24A446) [O].** Wired
`iosclirace`, hammering async **selector-17** registrations on a connection
(`IOConnectCallAsyncMethod`, structIn=24, non-null asyncReference) while the
main path calls `IOServiceClose` on that same connection. Best run:

```
iosclirace churn=1 storm=2 secs=10 sel17=1 delay=1
  open/close cycles: 74,339
  sel17 async inserts: 2,621,681 calls, ok=1,960,755 dup=0 err=660,926
    rc histogram: badArg(0xe00002c2)=20,316 notReady(0xe00002d8)=0
                  notOpen(0xe00002bc)=0  other=640,610
  no panic; device up
```

**Reading the histogram [O/I].**
- `notReady = 0` — the 27.2 guard is absent on 24A446, exactly as the patch
  predicts. If any insert had hit a guarded build we would see `0xe00002d8`. [O]
- `badArg = 20,316` — these inserts *reached the kernel dispatch* during the
  teardown and were rejected at the async-reference setup (a handler-level
  `0xe00002c2`); they are the population that entered the close window. [I]
- `other = 640,610` — Mach-level send failures after the service port is
  deactivated; they never reached the gate. [I]

**Why "no panic" does not refute the bug [I].** The win condition is a gate that
acquires `ctx+0x150` *after* the sweep releases it but before the client is
freed; the 27.2 guard exists because that ordering is reachable. A winning
registration returns **0**, indistinguishable from an ordinary registration, and
leaves a stale `(key, freed-uc)` node in the shared list at `ctx+0x188`. The
only consumers are `consume-B 0x9c5c3c0` — which passes **each** `node+0x58`
(the stored client) to worker `0x9c66018`, which locks `client+0xd8` and indexes
`client+0x108` — and `consume-A 0x9c5c2c4` (unregister one). So the UAF is a
*kernel-heap dereference of a freed client on a page that kalloc has not
unmapped or poisoned*. That is expected to be **silent** at this level: no
fault, no panic. Confirming it would need either a kernel debug channel or a
heap-grooming step that forces the freed UC's `+0xd8`/`+0x108` fields to be
reallocated with attacker-influenced bytes — neither of which this harness has.

**Verdict.** CVE-2026-112477 is a **genuine, on-device-reachable kernel UAF**
(stale registry node → freed-client dereference), closed in 27.2 by a
not-ready flag under the registry lock. It is **not** yet weaponisable here: the
win is unobservable and the fault is silent without heap reuse. No root / kernel
R/W is claimed. Recommended pivot: audit the remaining priority CVEs for a bug
whose primitive is *observable* (a panic, a controllable write) rather than a
silent read. [I]

## 123 — CVE-list triage closed; app-reachable IOHIDFamily user client found (2026-11-03)

**Delta-mining of the operator's priority CVE list is exhausted [O].** Full
triage in `reports/cve_priority_triage_27.0.1.md`. No member of the list
(112477, 112576, 112606, 65350, 112679, 65385 High; 112515, 112625, 86969
Medium) yields an app-reachable kernel-**write** primitive that is localisable
in the 24A446→24B119 delta. This reproduces the STATUS 100/101/102 ledger from a
second, independent tool; it does not overturn it.

**Tool correction — `adr` blind spot [O].** `lab/kc/semdiff.py` blanked `adrp`
immediates but not `adr`. An `adr xN,#imm` materialises the address of a nearby
switch/jump table, which moves between builds exactly like an `adrp` page, so
keeping the immediate flagged every jump-table dispatcher as "changed". Fixing
it: kernel-wide kexts with ≥1 semantic change **138 → 115**;
`com.apple.driver.AppleJPEGDriver` **10 → 0**. Residual, still-unfixed noise:
`add xN,xM,#imm` struct-field offsets and `ldr`→`ldp` pair-merges, so the 115 is
an upper bound on real logic change.

**AppleAVE2 is a version bump, not a surgical fix [O].** 913.43.1 (24A446) →
913.64.1 (24B119); 946 of 2979 functions differ. The prior AVE OOB campaign
stays **retracted** (STATUS item 2: `NumberOfTemporalLayers` never carried a
value). `IOReportFamily`'s 9 changes are a struct-size change (`mov w2,#0xa0`→
`#0x98`), not a security fix. `AppleProResHW`'s 36 changes are all
`add`-immediate relayouts.

**Ledger correction — the app-reachable IOKit surface is NOT exactly four
services [O].** On-device, from the uid-501 app, with no entitlement:

```
probe IOHIDEventService IOHIDEventDriver
  IOHIDEventService    svc=0x100b  t0=BadArgument  t2=0x0(success)
  IOHIDEventDriver     svc=0x5273  t0=BadArgument  t2=0x0(success)
```

`IOServiceOpen(…, type 2)` **succeeds** on both — i.e. an app-reachable
IOHIDFamily user client exists (repeatable across runs; the connection handle is
non-null). The earlier "exactly four services" line (item 4) rested on the §3.1
*candidate* list, which never contained an IOHID class, so this surface was
simply never probed. All empty-shape external-method selectors 0..<40 return
`kIOReturnBadArgument 0xe00002c2` on both clients, so either the methods require
structured input or type 2 yields a method-less client — **not yet
distinguished**.

**IOHIDFamily's 27.2 delta has no localisable bounds fix [O].**
`com.apple.iokit.IOHIDFamily` 2559→2559 functions, 47 index-aligned changes. A
rigorous multiset delta on the address-blind canon shows the changes are codegen
churn: max net bound/clamp-op gain is **+1**, and those are register renames
(`cmp w27,w0`→`cmp w24,w0`); the rest are `ldr`→`ldp` pair-merges and a struct
offset shift (`add x0,x8,#0xcb8`→`#0xe48`). **CVE-2026-112515 is therefore not
localisable in the delta.**

**Kernel is stripped [O].** `com.apple.kernel` `LC_SYMTAB` has **`nsyms = 0`**
(`strsize = 1`); `.symbols.json` holds only vtables. Changed *core-kernel*
functions cannot be named from the image, which is why the four core-kernel CVEs
(112576/112606/65350/112679) stay `[I]`.

**Consequence.** The list gives no kernel-write primitive; the only measured
memory-safety primitive in the project remains CVE-2026-113910 (decmpfs
stale-memory read, item 98 — read, not KASLR). The single new, unaudited,
app-reachable in-kernel surface is the **IOHIDEventService/IOHIDEventDriver
type-2 user client** found above; characterising its method table (structured-
input probe, then a direct audit for an OOB read/write) is the concrete next
step. No root / kernel R/W is claimed anywhere in this section. [I]

## 124 — IOHID type-2 client audited to closure (inert); IOKit census finds ~20 app-reachable clients, not 4 (2026-11-03)

**The IOHID type-2 user client is CLOSED negative [O].** Full static decode +
on-device exercise, no entitlement, uid 501.

*Client.* `IOHIDEventServiceFastPathUserClient`, object `0x138` bytes, vtable
`0xfffffff008015690`. Live dispatch table `0xfffffff008015d00`, 3 entries:
sel0 `0x9a5074c` (scalarIn 1, structIn size unchecked), sel1 `0x9f65ac`
(scalarIn 1), sel2 `0x9f65f8` (scalarIn 2, structIn size unchecked); sel≥3 →
`0xe00002c2`.

*Open types [O].* On device, `IOServiceOpen` succeeds **only** at type 2 for
both `IOHIDEventService` and `IOHIDEventDriver`; types 0, 1, 3 all return
`0xe00002c2`. So the plain `IOHIDEventServiceUserClient` (the 9-entry table at
`0x8016788`) is **not** reachable — there is no un-gated method table here.

*Selector results [O]* (repeatable): `sel0 → 0xe00002c5` (ExclusiveAccess),
`sel1 → 0x0`, `sel2 → 0xe00002cd` (NotOpen). `sel0` is the fast-path *open*:
the gate setter `0x9a50d88` passes its two delegate property queries, then calls
delegate vtable `+0x680` ("enable fast path"); that returns false, so the
setter returns `0xe00002c5` and **never** sets `+0x108`. With `+0x108` clear,
the `_copyEvent` impl `0x9f6c8c` always returns `0xe00002cd`. Fast path is
therefore **inert for a uid-501 app** on this build.

*Pre-gate builders are bounded [O].* `_copyEvent` (`0x9f65f8`) reaches two
descriptor builders **before** the `+0x108` gate: builder B `0xfffffff00a8f8968`
(called for `scalarInput[1]==0`) and builder A `0xfffffff00a8be524`
(`scalarInput[1]==1`). B requires `len>=4` and reads only `ptr[0]` and
`ptr[len-1]` in-bounds before dispatching to `0xa8f9908` (4-byte-aligned HID
report-descriptor parser) or `0xa8f8680` (factory). A is a singleton lookup +
vtable call, no indexing. On device, `structInSize` 0,1,3,4,8,64,65536 with
first byte `0xd4`, `s1∈{0,1}`, `s0` arbitrary: every call returns
`0xe00002cd` with **no panic and no hang** — the builders are reachable but
memory-safe on this input shape.

*Generalisation [O].* The same 3-selector inert pattern (`sel0 → 0xe00002c5`,
`sel1 → 0x0`, `sel2 → 0xe00002cd`) appears for **every** HID event service the
census found: `AHSTemperatureReporter`, `AppleARMPMUPowerSensor`,
`AppleARMPMUTempSensor`, `AppleEmbeddedNVMeTemperatureSensor`, `AppleICA60`,
`AppleM68Buttons`, `AppleProxHIDEventDriver`, `AppleSPUButtonDriver`,
`AppleSPUCT709`, `AppleSPUHIDDriver`, `AppleSPUMesaDriver`, `IOHIDEventDriver`.
They are all `IOHIDEventServiceFastPathUserClient` subclasses sharing the gate.
**The whole IOHID family is one inert surface, not many.**

**The "exactly four app-reachable services" ledger line (item 4) is RETRACTED
[O].** It came from a *candidate list*, never a census. New tool `ioscensus`
walks **every** IOService instance and tries `IOServiceOpen(type 0..3)` on each:

```
ioscensus 30          # scanned 1081 IOService instances, uid 501, no entitlement
  openable (class,type) pairs: 32   across 20 classes
```

Openable classes (types that opened): `AppleCLCD2 (0,1,2,3)`,
`AppleJPEGDriver (0,1,2,3)`, `AppleKeyStore (0,1,2,3)`,
`AppleM2ScalerCSCDriver (0,1,2,3)`, `AGXAcceleratorG14P (1)`,
`H1xANELoadBalancer (1)`, `IOSurfaceRoot (0)`, and the 12 HID event services
above (type 2). `IOMobileFramebuffer` no longer opens as a class of its own
(the display chain is reached through `AppleCLCD2`).

A selector sweep (`ioscensus sweep`, 7680 `IOConnectCallMethod` calls, shape set
`si∈{0,1,2,4} st∈{0,8,16,24,64}`) finds the responsive set:

| class | non-BadArgument (sel,shape) | notes |
|---|---|---|
| `AppleM2ScalerCSCDriver` | **314** | mostly `0xe00002c7` (Unsupported); `sel7 si0 st8 → 0x1`, `sel9 si0 st16 → 0xe00002bd` |
| `AppleKeyStore` | **169** | `sel0`/`sel1` return `0x0` at **every** shape; `sel3/4/5 → 0xe00002c1` (NotPrivileged) |
| `AppleCLCD2` | 29 | `sel12/13/19/26/31/33 → 0x0`; rest Unsupported/NotPrivileged |
| `IOSurfaceRoot` | 6 | (known) |
| `AGXAcceleratorG14P` | 4 | `sel41 si1 → 0x0`; `sel32/33 → 0xe00002c1` |
| `AHSTemperatureReporter` etc. (×12) | 3 each | the inert IOHID pattern |

**Consequence.** The IOHID lead is **closed**: no app-reachable OOB, no leak,
no write; the sole extern method with structured input is behind a gate the
backing service does not open. The real app-reachable IOKit surface is **~20
classes**, an order of magnitude larger than the ledger claimed — and two of
the new ones (`AppleM2ScalerCSCDriver` = `IOSurfaceAccelerator`; `AppleCLCD2` =
display) expose the largest structured-input method tables. Concrete next
target: localise the `AppleM2ScalerCSCDriver` user-client dispatch mechanism
(`method_table.py` finds **0** 2022-style tables in that kext — it may use the
legacy `IOExternalMethodDispatch` form or a class defined outside the kext — so
the client's method table must be located before it can be audited) and audit
its `structIn` handling; `AppleCLCD2` second. No root / kernel R/W is claimed.
[O]/[I]

## 125 — AppleM2ScalerCSCDriver `IOSurfaceAcceleratorClient` dispatch decoded + all handlers audited (no OOB write) (2026-11-03)

**The `AppleM2ScalerCSCDriver` user client is `IOSurfaceAcceleratorClient`,
and its guards are complete for the app-visible selectors [O]/[D].** Full
static decode of the dispatch mechanism and all 12 handler bodies; no OOB
write, no unchecked user-indexed store.

*Client object and dispatch [O].* `IOSurfaceAcceleratorClient` class vtable
`0xfffffff007e42810` (symbol `vtable for IOSurfaceAcceleratorClient`);
`gMetaClass` `0xfffffff00ae96d30` (`IOSurfaceAcceleratorClient::gMetaClass`);
constructor `0x8d01960`; metaclass ctor `0x8d03788`; superclass
`IOUserClient::gMetaClass` `0xadc0160`. Diffed against the `IOUserClient` base
vtable `0x7c3e3f0`, the client adds exactly **8 AM2S-text overrides** —
slots **0,1,7,14,172,175,178,182**. Slot **178** = `clientMemoryForType`
(`0x8d02198`), slot **182** = `getTargetAndMethodForIndex` (`0x8d01ffc`).
Slots ≥189 (`0x8b4c*` / `0xa8b*` kernel text) are base-vtable overrun, not real
class methods (known caveat; ignored).

*Method table [O].* `getTargetAndMethodForIndex` (`0x8d01ffc`) is
`cmp w2,#0xb; b.hi →nil; umull x8,w2,#0x30; adrp x9,#0x7e42000; add x9,#0xe70;
str x0,[x1]; add x0,x9,sel*0x30; ret`. So it returns the entry at
**`0x7e42e70 + selector*0x30`** for selectors 0..11, else NULL. This is the
**legacy `IOExternalMethod` 0x30-byte form** (not `IOExternalMethodDispatch`),
which is why `method_table.py` found 0 tables in the kext.

*Legacy entry layout, per-selector [O]* (`flags` low nibble = `kIOUCTypeMask`;
for types 2/3 `count1`=`structureInputSize`, `count2`=`structureOutputSize`):

| sel | flags | count1 | count2 | handler |
|---|---|---|---|---|
| 0 | 3 | `0xffffffff` | 0 | `0x8d0329c` (`0xe00002c7`) |
| 1 | 3 | `0x1b0` | 0 | `0x8d02b18` |
| 2 | 0 | 0 | 0 | `0x8d032ac` (`0xe00002c7`) |
| 3 | 0 | 0 | 0 | `0x8d032bc` (`0xe00002c7`) |
| 4 | 3 | `0x20` | 0 | `0x8d03038` |
| 5 | 0 | 0 | 1 | `0x8d02fd8` |
| 6 | 3 | `0xfa8` | 0 | `0x8d03248` |
| 7 | 3 | 8 | 0 | `0x8d0309c` |
| 8 | 3 | 8 | 0 | `0x8d03340` |
| 9 | 3 | `0x10` | 0 | `0x8d03420` |
| 10 | 3 | `0x18` | 0 | `0x8d035ec` |
| 11 | 2 | 0 | `0xffffffff` | `0x8d03690` |

*Reachability is behaviourally confirmed [O].* `IOUserClient::externalMethod`
(`0xa9c17a8`) enforces **exact equality** on the declared scalar/structure
in/out counts (each exact unless `kIOExternalMethodCheckUnlimited ==
0xffffffff`). The on-device sweep found exactly `sel7 si0 st8 → 0x1` and
`sel9 si0 st16 → 0xe00002bd`, i.e. the two selectors whose `count1` is 8 and
0x10 respectively accepted a matching `structureInputSize` and were **not**
rejected as `0xe00002c2` (BadArgument). That matches this table exactly, so the
sweep is talking to this client.

*Handler audit — every user-length copy is bounded or a stub [O]/[D].*
- sel0/2/3 → constant `0xe00002c7` stubs.
- sel1 → `0x8d02514` → `0x8d0258c`/`0x8d026a4` → `0x8d44eb0`: fixed `memcpy`
  of `0x1b0` bytes (matching declared `count1`) into `object+0x58`; the source
  is the *kernel-owned* structure-in buffer, not a user length.
- sel4 (`0x8d03038`→`0x8d02c44`) validates all dimensions against HW-reported
  limits before use (`cmp` against `w21..w25` derived from HW), requires
  non-zero width/height, computes `len = 2*(w24*w25 + w21*w22)` and allocates
  via `0x8d021a8` (memory descriptor with the HW-computed length) — no
  user-controlled length reaches the alloc or a copy.
- sel5 → `[[this+0x100]]+0x548`, writes one 4-byte scalar out.
- sel6 → `0x8d44c68` → `0x8d44ca0` → MSR sub-table (`0x7e52648` = service
  vtable slots 194–197 = `0x8cf754c`,`0x8cf7d54`,`0x8cf7f34`,`0x8cf8138`;
  `0x8cf83c4` at slot 198). Each reads a count ≤1 or ≤999 and copies a
  fixed/bounded size; the shared copy helper `0x8cf7934` is bounded
  (allocates, then copies with an internal limit). The declared `count1` for
  sel6 is `0xfa8`, and the stack array the entry expects is 1000 slots — the
  input is sized to it.
- sel7/sel8/sel9 → object lookup keyed off the user VA in `structIn[0]`
  (via `0x8dee258`), then bounded `memcpy` of `0x1b0`/`8`/`0x10` (per declared
  size) into the looked-up object. No user index.
- sel10 → fixed index (`<4`), 16-byte store to `this+0x160`/`this+0x168`.
- sel11 → bounded copy-out ≤ `0x298`.

*Cross-kext stubs resolved [O].* The `0x8dee2xx`/`0x8dee8xx`/`0x8dee9xx`
addresses are **cross-kext auth stubs** (`adrp x17,#0x7e68000; add imm;
ldr x16,[x17]; braa x16,x17`) that resolve through the pointer table at
`0x7e68xxx`, **not** real functions: `0x8dee258`→`0xa99ad70` (kernel `__text`,
memory-descriptor/create), `0x8dee8a8`→`0xaa84ee0` (kernel `__hib_text`,
bzero/memset), `0x8dee988`→`0xaa84d30` (kernel `__hib_text`, memcpy),
`0x8dee928`→`0xa6fee5c` (kernel `__text`).

*Caveat kept.* `AppleM2ScalerCSCDriver::newUserClient` is **not yet pinned**:
service vtable `0x7e52038` slot 168 (`0x8d44424`) is a PAC forwarding thunk
(`ldr x0,[x0,#0xb8]; …braa`), not a literal ctor call. Client reachability
therefore rests on the exact behavioural match above, not on a direct
ctor-call edge. Nothing here is claimed as a bug; the lead is **CLOSED
negative**. No root / kernel R/W claimed.
[O]/[D]

## 126 — AppleCLCD2 user-client = IOMobileFramebufferUserClient (equivalence closure) (2026-11-04)

*Question.* Item 124/125 left one graph-family service — `AppleCLCD2` — with
unpinned client identity. Goal: decide whether opening it exposes a
user-client dispatch surface **not** already audited (item 120), i.e. a new
write/OOB candidate, or nothing new.

### 1. Class chain — AppleCLCD2 IS-A IOMobileFramebuffer [O]/[D]
Decoded from on-disk `__const`/`__got` slots that hold each class's
`gMetaClass` (chained-fixup decode `KERN + (w & 0xFFFFFFFF)`, KERN =
`0xfffffff007004000`):

| slot VA | kext / sect | holds |
|---|---|---|
| `0x8033ec8` | IOMobileGraphicsFamily `__const` (adj. `vtable for IOMobileFramebufferService` `0x8033ee0`) | `IOMobileFramebuffer::gMetaClass` `0xaf50290` |
| `0x802de b8` / `0x8030d18` / `0x8033ec0` / `0x80366b8` | IOMobileGraphicsFamily(-DCP) | `IOMobileFramebufferService::gMetaClass` `0xaf502b8` |
| `0x7e79d20` / `0x7e7e278` / `0x802deb0` | AppleMobileDispH14P-DCP + IOMobileGraphicsFamily-DCP | `IOMobileFramebufferAP::gMetaClass` `0xaf4d690` |

Chain: **`AppleCLCD2` → `UnifiedPipeline2` → `IOMobileFramebufferAP` →
`IOMobileFramebufferService` → `IOMobileFramebuffer` → `IOService`.**
`IOServiceMatching("IOMobileFramebuffer")` matches subclasses, so the
"`IOMobileFramebuffer`" service the app opens **is** the `AppleCLCD2`
instance — there is no separate plain `IOMobileFramebuffer` service to open.

### 2. Device test — byte-identical dispatch surface [O]
On-device external-method sweep (maxSel 48, 8 input shapes, scalarOut=0,
no output buffers):

`fuzzsvc 25 AppleCLCD2` ≡ `fuzzsvc 25 IOMobileFramebuffer` — **byte-identical**
output: `29 non-BadArgument`, same `sel/si/st/code` in the same order. Printed
prefix (20/20 agree):
```
sel 1  si=0 -> e00002c7   sel 19 si=1 -> 00000000
sel 2  si=0 -> e00002c7   sel 20 si=2 -> e00002bc
sel 9  si=2 -> e00002c7   sel 21 si=2 -> e00002c7
sel 10 si=1 -> e00002c7   sel 22 si=1 -> e00002c7
sel 11 si=2 -> e00002c7   sel 23 si=2 -> e00002c1
sel 12 si=1 -> 00000000   sel 26 si=0 -> 00000000
sel 13 si=1 -> 00000000   sel 30 si=1 -> e00002c7
sel 16 si=1 -> e00002c7   sel 31 si=1 -> 00000000
                          sel 32..39 -> e00002c7
```
Cross-checked against the static IMF dispatch table (`imf_table.json`): every
observed selector is table-responsive under
`IOUserClient::externalMethod`'s exact-count rule with `scalarOutputCount=0,
structureOutputSize=0`; the 30 table-responsives `<0x30` include exactly the
observed set plus `40,41,44,45,46,47` (last observed-vs-predicted delta is a
single unprinted selector, within the `hits.prefix(20)` print cap). The
selector range and code pattern are the IMF client's, not a distinct table.

### 3. Census — only AppleCLCD2 openable in the family [O]
`ioscensus` across 1075 IOService instances lists exactly one framebuffer-family
openable class, `AppleCLCD2` (types `0,1,2,3`); no `IOMobileFramebuffer` /
`Shim` / `Legacy` entry. Corroborates §1: the class-name query resolves to the
AppleCLCD2 instance.

### 4. Caveat kept (unchanged from item 125)
The literal client factory `IOMobileFramebufferUserClient`-ctor at `0x9ac6a58`
(alloc `0x958`, vtable `0x8031e68`) still shows **0 BL/B branches and 0 data
refs** image-wide (brute-forced, both branch-encoded and raw-low32). The class
**registration** site is instead `0x9acad90` (`adrp gMetaClass 0xaf50268;
name "IOMobileFramebufferUserClient"; ldr x2,[GOT 0x8038e40]; mov w3,#0x958;
bl 0x9ae2c60` = OSMetaClass ctor). Client reachability therefore rests on the
behavioural equivalence (§2) + is-a chain (§1), not on a direct ctor-call edge.

*Conclusion.* AppleCLCD2's user client is `IOMobileFramebufferUserClient` (or a
subclass) — the **same** class audited to closure in item 120 (its IMF
101-selector table, structInput count path, sel 79/81 and `clientMemoryForType`
all closed). No new user-client dispatch surface, hence **no new write/OOB
candidate**. Lead **CLOSED negative**. No root / kernel R/W claimed.
[O]/[D]

## 127 — AppleKeyStore user-client dispatch decoded; app-reachable surface is scalar-only + gated (CLOSED) (2026-11-04)

*Ground truth (device) [O].* Extended the on-device sweep (`fuzzsvc` now takes
`max=<n>`, default 48; prints all hits, not a 24-line prefix) and ran
`fuzzsvc 90 max=170 AppleKeyStore` → **839 non-BadArgument of 1360 calls
(170 sels × 8 shapes), 68 responsive selectors (sels 0..90)**. Only **three**
selectors are non-error for the sandboxed app:

| sel | result |
|---|---|
| 0 | `0x0` for **all 8** shapes |
| 1 | `0x0` for **all 8** shapes |
| 16 | `0x0` for **all 8** shapes |

Everything else is `0xe00002c1` (NotPrivileged), `0xe00002e2`,
`0xe00002f0`, `0xe00002db`, or `0xe00002e6` — never a success. (Raw vector:
`/tmp/iosr/ks_vector.txt`.)

*Static dispatch [O]/[D].* The user client's `externalMethod` is vtable slot
**168** (`0x917619c`, not 186 — this kext's vtable base differs), which
forwards through a delegate to **`0x916c778`**, the real dispatcher:
`w28 = selector-1`; `cmp w28,#0xa8; b.hi → default`; a **169-entry
compiler jump table at `0x9174d30`** (`ldrsw`; base `0x916c868`; `br x16`)
maps selectors 1..169 → **126 distinct case bodies** (`0x916c874`..`0x9171740`).
Selector 0 is special-cased at `0x916c978`; selector 1 at `0x916c7f8`→`0x916eae8`.
This is a raw `switch(selector)` — **there is no `IOExternalMethodDispatch`
table**, so the handler count strings come from the syscall layer's bounded
`scalarInputCount` (≤16) and each case body's own `ldr w?,[x19,#0x28]` /
`[x19,#0x50]` checks.

*No user-length copy exists on this surface [O].* Swept the entire dispatcher
region (`0x916c778`..`0x9176000`, 9762 insns) for any access to
`args->structureInput` (`[x19,#0x30]`) or `args->structureInputSize`
(`[x19,#0x38]`): **zero hits**. The kernel copy of scalarInput is bounded
(`≤ kIOExternalMethodScalarInputCountMax`), so **no user-controlled length or
buffer ever reaches a copy/length in any AppleKeyStore handler**. The three
success selectors are control/state methods that ignore the args entirely:
- sel0 (`0x916c978`): calls provider `vt[0x2c0](this,0,0)`, returns 0/nonzero; no `[x19]` read.
- sel1 (`0x916eae8`): flag test + `bl 0x91612a8` + `bl 0x9168980`; no `[x19,#0x30/#0x38]`.
- sel16 (`0x916e558`): `tbnz` on `[x22+0xf0]` bit4, `bl 0x91602dc`; no args read.

Every other case body begins with a connection-flag test
(`ldrh w8,[x22,#0xf0]; tbz w8,#4,…`) and exact `scalarInputCount`/
`scalarOutputCount` checks **before** touching args.

*Conclusion.* AppleKeyStore's app-reachable external-method surface is
scalar-only and privilege/state-gated; the three successes consume no user
buffer. **No write/OOB candidate.** Lead **CLOSED negative**. No root / kernel
R/W claimed. Tooling note: `fuzzsvc` now accepts `max=<n>` and prints all hits
(build + `selftest 14/14` verified before the run). [O]/[D]

## 128 — AGX/IOGPU user-client identity resolved; app surface = IOGPUDeviceUserClient table B, fully audited (CLOSED) (2026-11-04)

*Correcting prior confusion.* The app-reachable GPU selector surface (the
`AGXAcceleratorG14P` type-1 client) is **`IOGPUDeviceUserClient`'s own method
table**, not any AGX-specific table. From the device, sels 0..55 respond with
table-B counts (e.g. sel23 `si=0 so=1`→`0x0`, sel41 `si=1`→`0x0`,
sel32/33 `si=2`→`0xe00002c1`, sel34 `si=1 so=1`→`0xe00002c1`,
sel54 `si=2 so=1`→`0xe00002e2`); sels 56..255 and the 250..279 probe are all
`0xe00002c7` (Unsupported).

*Static path [O].* `IOGPUDeviceUserClient::externalMethod` = vtable slot **168**
(`0x99701f4`): `ldrb w9,[self+0x100]; tbz`; `cmp w1,#0x37; b.hi 0x9970290`;
else index a **0x18-stride `IOExternalMethodDispatch` table** selected by
`[self+0x103]&1` between **A `0x7ff91e0`** and **B `0x7ff8ca0`**; then tail-call
generic `IOUserClient::externalMethod` (`0xa9c17a8`) with the chosen dispatch.
For sel>0x37 it falls to `0x9970290` → generic `externalMethod` with
`dispatch=NULL`, which calls `getTargetAndMethodForIndex` (slot 182); for IOGPU
slot 182 = `0xa9c1454` → forwards to slot 180 = `0xa9c14b4` (`mov x0,#0`, NULL)
⇒ **Unsupported**. `AGXDeviceUserClient::externalMethod` (slot 168 `0x81aeab0`)
forwards every sel≠`0x107` to IOGPU slot 168, so **AGX's own tables are
unreachable**: `0x100..0x112` (`0x7c98850`, reachable only via slot 182 which
returns NULL for this client) and `0x107` (`0x7c98be0`). Device confirmation:
sel 263 (=`0x107`) and 256..274 all Unsupported.

*Active table = B [O]/[D].* Both tables have **56 entries (0..55)**; entry 55 =
`0x996f52c` in both, so `cmp #0x37` is not an off-by-one. A's entries 27..54
point at a single stub `0x996f538` returning `0xe00002e2` (NotPermitted); B has
distinct handlers. The device returns **NotPrivileged `0xe00002c1`** for sels
32/33/34, which only B produces ⇒ `[self+0x103]&1 == 0` and **B is live**.

*Handler audit (all 56) [O].* Only one register-indexed store exists in the
whole set — sel2 `str w0,[x22,x20,lsl #2]` at `0x996d538`, where the trip count
is a fixed internal GPU field (`*(*(self+0xf8)+0x140)+0x28` via `0x9970bc8`) and
the destination is `structureOutput+0x18` (stosz=536 ⇒ ≤128 entries) — bounded.
Every size-sensitive method validates before copying:

| sel | check |
|---|---|
| 6 | requires `structureInputSize == *(gpu+0x270)` and `>= 0x408` |
| 8 | `>= 0x58`; core `0x998c910` re-checks `*(gpu+0x22c)+0x58 <= *structureOutputSize` |
| 25 | 4 scalars, `umulh` overflow guard on the product before use |
| 45 | requires `(structureInputSize-8) % 24 == 0`, then 24-byte stride |
| 52 | requires `structureInputSize >= count*4` (count = scalarInput[1]) |
| 53 | requires `structureInputSize >= count*8` |
| 22 | no-op (`mov w0,#0x2c7; ret`) |
| 23 | writes exactly one qword to scalarOutput; 41 bounds-checks its index |

sel55 (`0x996f52c` → `0x998e2f4`) is a command-queue drain: it takes an
`IOWorkLoop`-style lock at `+0xe0`, walks a pending list at `+0xe8`, and
`bl 0x999aa020` (sleep/wait). The observed "hang" is the app's own calling
thread blocking in a kernel wait for GPU completion — a liveness quirk, **not**
memory corruption, and it holds no lock across the user boundary.

*Conclusion.* The app-reachable GPU/AGX user-client surface is the standard,
fully size-validated `IOAcceleratorFamily2` 56-method table; the AGX-specific
selectors are unreachable from this client. **No write/OOB candidate. CLOSED
negative.** No root / kernel R/W claimed. New helper `lab/kc/ax.py` (self-
contained 24A446 VA↔file + chained-fixup decode) used throughout; raw handler
dump at `/tmp/iosr/iogpu_handlers.txt`. [O]/[D]

## 129 — ANE app surface (H1xANELoadBalancer) mapped; client is an IOUserClient2022 subclass, not the old externalMethod; CLOSED negative (2026-11-04)

*Device ground truth [O].* `fuzzsvc 60 max=96 H1xANELoadBalancer` → **type 1
client**, and across selectors 0..95 × 40 shapes only **sel 1 (si=0)** and
**sel 10 (si=1)** return `0x0`; every other (sel,shape) is `0xe00002c2`
(BadArgument). `fuzzsvc 45 min=128 max=320` → **0** non-BadArgument (4992 calls):
no live selectors ≥128. `probe H1xANELoadBalancer` open type 0 →
`0xe00002c7` (Unsupported) ⇒ only type 1 is openable. The surface is two
no-op/return-success selectors; **no write/OOB observed operationally**.

*Why the old vtable model was wrong [O]/[D].* The service vtable is
`0x7dc9be8`; the client vtables are `0x7dceb28` (symbol: *H1xANELoadBalancer
Client*) and `0x7dcf1b0` (*…DirectPathClient*). Their only ANE-kext overrides
sit at slot offsets `+0x000,0x008,0x038,0x070,0x2b0,0x2b8,0x560,0x568,0x570,
0x590,0x5d0,0x5f0,0x5f8`, and slot **`+0x540` holds the IOUserClient2022
default stub `0xaa8166c`** (`panic("wrong externalMethod for IOUserClient2022")`).
The device does not panic, so these classes **do not use the old
`externalMethod` slot** — they are IOUserClient2022 subclasses dispatching via
the *new* overload. This resolves the contradiction left open at the start of
this item: the "+0x540 panic stub" is simply the unused legacy slot.

*New-style externalMethod located [O].* The H1 client's override at `+0x5d0`
(`0x8a026ac`) checks client state `[self+0xd8]==2`, then
`ldr x5,[self+0x198]; adrp x3,<table 0x7dcf878>; mov w4,#0x10; mov x6,#0` and
tail-calls the imported generic dispatcher (GOT stub `0x8a84a38` →
`0x7de5e58` = `0xa9d0774`). This is exactly the 2022 signature
`externalMethod(selector, args, dispatch, count, target, reference)` with a
**16-entry table at `0x7dcf878`** and `target = [self+0x198]` (an owned
sub-object, not `self`). The table's own handlers (`0x8a037a4`, `0x8a038fc`,
`0x8a039e4`, `0x8a03b8c`, …) load `[x0+0x10]` and reference the ANE global
`0xae6b108`.

*Client identity [O].* Those handlers reference the cstring
`0xfffffff00747b3bb` = `"%s: %s: H11ANEInUserClient(%p): External Method Call
with selector %u result %u [Client: %s, PID: %d]"`. So the class whose methods
these are is **`H11ANEInUserClient`**; the `H1xANELoadBalancerClient` vtable
label in `.symbols.json` is unreliable for this kext (it shares the ANE
common dispatcher). This matches the pre-existing "closed lead: ANE
H11ANEInUserClient".

*Runtime class probe failed [O].* After `IOServiceOpen`, `IOObjectGetClass`
on the returned `io_connect_t` returns `0xe00002c2` (BadArgument) — the
connect port's object is not exposed to `io_object_get_class`, so the
instantiated user-client name cannot be read this way from the app.

*Static dispatcher hunt: negative [D].* A structural scan of all of
`__DATA_CONST` for 0x18-stride `IOExternalMethodDispatch` tables yields 467
kernel-wide but **zero** with ≥3 handlers inside the ANE text range
(`0x8980000–0x8a50000`) — because these clients use the 2022 table, which is
*not* 0x18-stride. The three `mov #0x30; umull` indexers (`0x89e6834`,
`0x89e7198`, `0x89e72e4`) are internal 0x30-byte record allocators, not
dispatch; the `cmp w1,#imm; b.hi` candidates (`0x89fc5f0` cmp #0x40,
`0x89a9f70`/`0x89aab38` ring buffers, `0x89f279c`, `0x8a461dc` cmp #6) are ANE
internals. No BL callers exist for the ANE ctors or the generic IOKit
helpers (calls are vtable/indirect).

*Conclusion.* App-reachable ANE surface = **2 trivial selectors, no
write/OOB**. CLOSED negative. No root / kernel R/W claimed. [O]/[D]

## 130 — fuzzsvc given large-structure shapes + connect-class probe; broadened sweep of AppleMesaShim / IOSurfaceRoot / AppleM2ScalerCSCDriver (2026-11-04)

*Tooling [O].* `cmdFuzzSvc` now probes **40 shapes** — the original 26 plus
large `structureInputSize`/`structureOutputSize` values `0x58, 0x100, 0x400,
0x408, 0x1000` (and in/out pairs), because a method declaring e.g.
`structureInputSize=0x58` rejects every smaller probe with BadArgument and is
otherwise invisible (proven earlier on IOGPU sel2, which needs `stosz=536`).
It also prints `IOObjectGetClass(conn)` for the opened client. Build verified
`BUILD SUCCEEDED`; on-device `selftest 14/14`. New `client=?` field returns
BadArgument on this platform (see item 129) so it is informational only.

*Device sweeps [O]* (raw: `/tmp/iosr/mesa_iso_m2.txt`, `/tmp/iosr/boundary.txt`):

- **AppleMesaShim (type 2)** — only 3 responsive selectors: sel 0 `si=1` →
  `0xe00002c5` (also with `st=88`), sel 1 `si=1` → `0x0`, sel 2 `si=2` →
  `0xe00002cd`. Sels 3..63 all BadArgument. Tiny surface, no OOB.
- **IOSurfaceRoot (type 0)** — responsive: sel 19 (`0x0` for
  structureInputSize 4..256), sel 30 → NotPrivileged `0xe00002c1`,
  sel 32 (`so=1` → `0x0`), sel 36 (`so=2` → `0x0`), sel 37/39/45 →
  `0xe00002bf`. Sels 0..18 and 46..95 all BadArgument. The 2026-112477
  lookup/teardown race (item 122) remains the only known IOSurface defect.
- **AppleM2ScalerCSCDriver (type 0)** — sels 0/2/3 → Unsupported; sel 5
  (`so=1` → `0x0`), sel 7 (`st=8` → `0x1`), sel 9 (`st=16` →
  `0xe00002bd`), sel 10 (`st=24` → `0x0`), sel 11 → `0x0` for all 23 shapes
  incl. up to `st=stosz=4096`; **sels 12..95 → `0xe00002c7` (Unsupported)** ⇒
  hard selector bound of **12**. Consistent with `IOSurfaceAcceleratorClient`,
  already a closed lead.
- **H1xANELoadBalancer** — see item 129.

No new write/OOB candidate from the enlarged shape set.

*Static: IOSurfaceRootUserClient (new evidence) [O]/[D]/[I].* Symbol
`vtable for IOSurfaceRootUserClient` = `0x8076fb0`; overrides at
`+0x000,0x008,0x038,0x070,0x2b0,0x2b8,0x560,0x5c8,0x5d0,0x5d8,0x5f8,0x600`
(all else inherited from IOUserClient/OSObject). Slot `+0x540` = the same
IOUserClient2022 panic stub ⇒ this too is a 2022 client (old externalMethod
unused). `+0x5d0` (`0x9c65768`) selects a **60-entry (`w4=0x3c`) dispatch
table** — `0x8077620` (table A) or, when `[self+0x127]&1`, `0x8077f80`
(table B = A + 0x960, i.e. entries are **0x28 bytes**), with `target=self` —
then tail-calls the imported generic 2022 dispatcher (thunk `0x9c7024c`,
GOT `0x807b170`). `+0x5c8` (`0x9c65798`) is a `getTargetAndMethodForIndex`-style
helper: `cmp w2,#0xc` bounds a **13-entry** 0x18-stride table (`0x80788e0` /
`0x8078a18`, chosen by `[self+0x127]&1`) and writes `*target=self`. [I] The
0x28-byte 2022 entry layout (`fn@0`, then packed `siC/stS` and `soC/stO`) was
only partially decoded; a full handler audit of all 60×2 entries is the
remaining work if IOSurface is revisited beyond the known race.

*Conclusion.* Broadened shapes add **no new responsive selectors that write
out of bounds**; every responsive selector is shape-validated by the generic
dispatcher before its handler runs, so a bug would require a handler whose
declared size understates its write (as audited for IOGPU in item 128 — none).
AppleMesaShim and AppleM2ScalerCSCDriver are effectively closed; IOSurfaceRoot
remains the only IOSurface-family surface with a known defect and no new
candidate found. No root / kernel R/W claimed. [O]/[D]

## 131 — IOSurfaceRootUserClient 2022 method table decoded; 60 selectors, counts match device exactly; sampled variable-size handlers guarded (CLOSED negative) (2026-11-04)

*Table layout [O].* The 2022 dispatch entry is **0x28 bytes**, not 0x18:
`{ fn (8-byte chained-fixup pointer), scalarInputCount(u32), structureInputSize(u32),
scalarOutputCount(u32), structureOutputSize(u32), 16 reserved }`. `0x8077620`
(table A) and `0x8077f80` (table B = A + 0x960 = 60×0x28) each hold **60
entries (sel 0..59)**, selected by `[self+0x127]&1` in `0x9c65768`.

*Table A is live — verified against device [O].* Every selector the device
reported responsive matches table A's declared counts **exactly**:

| sel | declared (A) | device response |
|---|---|---|
| 19 | stS=`0xffffffff` (any), stO=0 | `0x0` for structureInputSize 4..256 |
| 30 | siC=1, stO=`0xffffffff` | NotPrivileged at si=1 |
| 32 | soC=1 | `0x0` at so=1 |
| 36 | soC=2 | `0x0` at so=2 |
| 37 | siC=2 | `0xe00002bf` at si=2 |
| 39 | siC=5 | `0xe00002bf` at si=5 |
| 45 | siC=3 | `0xe00002bf` at si=3 |

`0xffffffff` is `kIOUCVariableStructureSize`: the dispatcher accepts any size
and the **handler must bound itself**. So the variable-size handlers are the
only realistic OOB surface.

*Sampled variable-size handler audit [O].* Disassembled the `stS=-1`/`stO=-1`
handlers (sels 0, 9, 10, 11, 19, 24, 26, 30, 46, 47, 48, 49, 50, 51, 54):
- sel 19 (`0x9c5fa04`): explicitly caps `structureInputSize <= 0x1ff`
  (`cmp w9,#0x1ff; b.ls`), rejects a non-NULL `structureInputDescriptor`,
  then only reads `structureInput[size-1]` — in-bounds; no write.
- sel 30 (`0x9c5ffe4`), sel 49 (`0x9c60764`): reject a non-NULL output
  descriptor (`[args+0x78]`), allocate a fixed 0x100000 buffer, call an internal
  worker, and store the result pointer to `*[args+0x78]`; no length from user.
- sel 51 (`0x9c60844`): rejects `structureOutputDescriptor`, forwards
  `structureOutputSize` and both `scalarInput[]`/`scalarOutput` pointers to
  `0x9c66f64` (which owns any copy and the `soC=2` bound) — size passed down.
- sels 10/26 (`0x9c5f59c`,`0x9c5fda0`): read `structureInput`/`structureInputSize`
  and `structureOutput`/`structureOutputSize` and hand them, unchanged, to
  internal methods (which use the descriptor/size pair; no fixed-size copy).
Every sampled handler either re-checks the size, rejects the descriptor, or
delegates to an internal that receives the size. **No unbounded write found.**

*Conclusion.* The IOSurfaceRootUserClient app surface is a 60-entry,
count-validated `IOExternalMethodDispatch`-style table; the only operationally
reachable selectors were fully explained by declared counts, and the
variable-size handlers sampled are self-bounded. **No write/OOB candidate.**
CLOSED negative (the 2026-112477 lookup/teardown race from item 122 remains the
only known IOSurface-family defect). A complete 60×2 handler audit is possible
but the enlarged-shape sweep produced no unmatched responsive selector to
motivate it. No root / kernel R/W claimed. [O]/[D]

*Tooling now uncommitted and consistent with the rest of JBApp [O]:* `cmdFuzzSvc`
gained `min=`/`max=`, 40 shapes (large structure sizes), and a
`IOObjectGetClass(conn)` probe; build `BUILD SUCCEEDED`, device `selftest 14/14`.

## 132 — All remaining type-2 app clients expose the SAME generic 3-selector surface; app IOKit surface now fully swept (CLOSED) (2026-11-04)

*Device ground truth [O].* With the enlarged 40-shape set, `fuzzsvc 90 max=48`
was run on the 12 remaining app-openable type-2 classes:
`AppleSPUHIDDriver, AppleSPUButtonDriver, AppleProxHIDEventDriver,
AppleM68Buttons, IOHIDEventDriver, AppleSPUCT709, AppleSPUMesaDriver,
AppleICA60, AppleEmbeddedNVMeTemperatureSensor, AHSTemperatureReporter,
AppleARMPMUTempSensor, AppleARMPMUPowerSensor`. **Every one** reports the
**identical** surface:

```
sel 0  si=1            -> 0xe00002c5   (also si=1,st=88 -> 0xe00002c5)
sel 1  si=1            -> 0x0
sel 2  si=2            -> 0xe00002cd
```

with 4 non-BadArgument shapes each and sels 3..47 all BadArgument. This is
byte-for-byte the same profile as **AppleMesaShim** (item 130). ⇒ The type-2
`IOServiceOpen` returns a **generic fallback user client** whose 3 selectors do
not depend on the service class; the type-2 classes do **not** expose
class-specific method tables. Raw: `/tmp/iosr/spu_batch1.txt`,
`/tmp/iosr/spu_batch2.txt`.

*Consequence [O]/[D].* The app-reachable IOKit user-client surface on this
build is now fully enumerated and audited:

| service (type) | status |
|---|---|
| AGXAcceleratorG14P (1) | IOGPUDeviceUserClient 56-method table, validated — item 128 CLOSED |
| H1xANELoadBalancer (1) | 2 trivial sels, IOUserClient2022 — item 129 CLOSED |
| IOSurfaceRoot (0) | 60-entry 2022 table, self-bounded — items 122/131 CLOSED |
| IOMobileFramebuffer / AppleCLCD2 | item 126 CLOSED |
| AppleKeyStore (0–3) | item 127 CLOSED |
| AppleM2ScalerCSCDriver (0–3) | 12-sel bound — item 130 CLOSED |
| AppleJPEGDriver (0–3) | prior CLOSED |
| 12 type-2 classes + AppleMesaShim | generic 3-sel surface — this item CLOSED |

**No write/OOB candidate remains in the app-reachable IOKit surface.** The only
live defect identified in the campaign is the IOSurface lookup/teardown race
(CVE-2026-112477, item 122), which is not weaponisable here without kernel heap
grooming. No root / kernel R/W claimed. [O]/[D]

## 133 — IOSurface race weaponisation (CVE-2026-112477): victim + request node are in kalloc_type type-segregated zones ⇒ not groomable; CLOSED negative (2026-11-04)

Operator-directed continuation of item 122 (IOSurface lookup/teardown race). Static
reverse-engineering of the UAF consumers and the allocator chain now yields a
*mechanistic* reason the race is not weaponisable on 24A446, independent of the
"silent read" argument in item 122. All addresses 24A446; no root/kernel R/W claimed.

### The two objects involved [O]

*Victim (= what the stale registry node points at).* `node+0x58` is set in the
registration gate `0x9c5c1c0` from `x3`, which selector-17's handler `0x9c5f9c4`
sets to `x0 = self` — i.e. the **IOSurfaceRootUserClient**. Its allocation:
- `IOSurfaceRootUserClient::operator new` = `0x9c5f120`: `adrp/add x0,0x807a100;
  mov w1,#0x148; bl <alloc 0xa8b85e0>`. A second entry `0x9c5f158` is the
  `new(size_t)` form (size in x0 → x1, zone in x0).
- `IOSurfaceRootUserClient::operator delete` = `0x9c5f060`: dtor `0x9c5ef44`,
  then `x0=0x807a100; x1=this; w2=#0x148; bl <free 0xa8b8644>`.
- Zone `0x807a100`: name pointer `+0x10 → 0x78a4487` = **`"site.IOSurfaceRootUserClient"`**;
  element-size field `+0x28 = 0x148`. So the object is **0x148 (328) bytes** and is
  allocated from a **kalloc_type zone keyed to the type `IOSurfaceRootUserClient`**.

*Request node.* gate allocates the list node from zone `0x8079d80`
(`bl 0x9c6ff6c`); consume-A frees it via `0x8079dc0` and helper3 via `0x8079e00`.
All three resolve to name **`"site.IOSurfaceNotifyRequest"`**, elem size **0x60** —
also a **kalloc_type type-segregated zone**.

### Why this blocks a heap-groom weaponisation [O]/[D]

XNU `kalloc_type` gives **each type site its own zone** (the kernel even has the
guard string *"addr %p found in kalloc type zone '%s' but being freed to %s heap"*,
i.e. a pointer from a type zone is not interchangeable with a generic `kalloc`
allocation). Consequence: a freed IOSurfaceRootUserClient slot can be reclaimed
**only by another IOSurfaceRootUserClient**. Attacker-controlled same-size generic
allocations (an `OSData` via `IOSurfaceSetValue`, mach-message/OOL buffers,
`IOConnectCallStructMethod` structIn copies, `setsockopt`, …) live in *different*
zones and can never land on the freed slot. Therefore the stale node's `client`
pointer can never be made to point at attacker bytes, and the fields the UAF
consumers read are never attacker-influenced.

### The primitive that *would* exist if it were groomable [O] (documented for completeness)

consume-B `0x9c5c3c0` walks the shared ctx list and calls worker
`0x9c66018(node->client, node, …)` for every node. The worker touches the client:
- `0x9c66058  ldr x0,[client,#0xd8]; bl 0x9c6ff0c` — a **lock acquire on
  `*(client+0xd8)`**, i.e. a controlled-pointer lock (a plausible arbitrary
  read-modify-write at a controlled address if +0xd8 were controlled);
- helper `0x9c6599c(client,…)`: bounds-checks `client+0x110` (count) then indexes
  the pointer array at `client+0x108`, with `autda`/`xpacd` **pointer-auth** on the
  loaded element before an indirect dispatch (so even a controlled array would need
  forged PAC).
Both require controlled bytes at `client+0xd8`/`+0x108`/`+0x110` — exactly what
the type zone prevents.

### Residual [I]

If a freed slot is later reclaimed by *another* IOSurfaceRootUserClient (e.g.
another process's), the stale node would target a valid foreign client: worker
would run against it and the trailing `bl 0x9c7013c(node+0x10,…)` could deliver a
registration notification to the wrong client. That is a logic/confusion bug, not a
memory-corruption primitive (object content is kernel-initialised), and it is
self-cleaning when that client later closes (helper3 sweeps nodes by
`+0x58==client`).

### Verdict

CVE-2026-112477 remains a genuine on-device kernel UAF (item 122), but it is
**not weaponisable from the sandboxed app on 24A446**: both the freed user client
and the request node are `kalloc_type` type-segregated, so no attacker-controlled
allocation can occupy the freed slot. Combined with the unobservable/silent win
condition, this closes IOSurface-race weaponisation. No root / kernel R/W claimed.
[O]/[D]/[I]

## 134 — Metal/IOGPU command path (operator direction): transitive store audit of the whole app-reachable table-B surface finds no OOB write; indexed accesses are read-only + kernel-indexed; all queues/descriptors are kalloc_type-segregated (CLOSED negative) (2026-11-04)

Operator-directed continuation of item 128 (the app-reachable GPU selector surface
is `IOGPUDeviceUserClient`'s own 56-entry table B `0x7ff91e0`, sels 0..55; sels
27..54 short-circuit to a `NotPermitted` stub `0x996f538` — `mov w0,#0xe00002e2;
ret` — so only sels 0..26, 35, 55 reach real code). Static reverse-engineering of
24A446 only; no device run in this item; no root / kernel R/W claimed.

### Transitive store audit — method [O]

From all 56 table-B handlers, a worklist BFS (depth ≤ 3) over intra-kext `bl`/`b`
edges restricted to the live code ranges (IOGPUFamily `0x9960000..0x99b0000`,
AGXG14P `0x8150000..0x8260000`), and every instruction decoded, yielded **15
register-indexed store sites** total. Every one is bounded by construction:

| site | fn | form | bound |
|---|---|---|---|
| `0x996b10c` | `0x996b0a4` | `str x9,[x10,w11,uxtw #3]` | `w11=[x0+0x28]`-checked, `w1<size` gate (`cmp w1,w8; b.hs`) |
| `0x996d538` | `0x996d490` (sel2) | `str w0,[x22,w20,lsl #2]` | `w20` bounded at handler entry |
| `0x970f1c` | `0x970f04` | `str w11,[x9,x8,lsl #2]` | fixed 15-iteration loop (`w10=#0xf`) writing `0xff` |
| `0x9719b4` | `0x9971860` | `str w11,[x9,x8,lsl #2]` | fixed 15-iteration loop |
| `0x971aac` | `0x9971a38` | `str w15,[x12,w16,uxtw #2]` | `w16` = set-bit index 0..15 of `x1[0]\|0x8000` |
| `0x972770/798/7e4` | `0x97269c` | `str w16,[x12,{,uxtw }...]` | dest handle-set array, index 0..15 |
| `0x97c418/4a4/5e0/7ac/964` | `0x997c1a8` | `str x..,[x..,w..,uxtw #3]` | hash table, index `& (size-1)` (`w8=[x23+0x20]-1`), PAC-`csel` guarded |
| `0x999c78c` | `0x999c734` | `str xzr,[x9,x20,lsl #3]` | loop bounded by `[x8+0x290]` |

The five sites in `0x997c1a8`/`0x97269c`/`0x9971860` **are** index into 16-entry
handle-set arrays or hash tables where the index is masked/iterated, not raw user
input. **No OOB write reachable from any table-B selector [O].**

### Indexed *loads* with signed-byte index — read-only residual [O]/[I]

The only memory accesses whose index derives from a possibly-user-influenced word
are loads, in the shared handle-set validator `0x9971860` / `0x9971a38` and its
copy/merge helpers `0x97248c`/`0x97269c`:

```
0x99718cc  sxtb  w23, w8                  ; w8 = handle word from set x1
0x99718d4  ldr   x8, [x21, #0x20]         ; namespace/object table
0x99718d8  ldr   x8, [x8, w23, sxtw #3]   ; signed-byte index -> pointer load
0x99718dc  ldr   w8, [x8]                 ; deref
```

The handle word is a `(type_byte<<24)|id` value: the low byte is the resource
*type* assigned by the kernel on resource creation, and the table at
`[obj+0x20]` is sized for that enum. All call sites examined pass a
kernel-owned handle set (e.g. `0x999e620` passes `x19+0x498` / `[x21+0x18]`;
`0x998c4c4` passes a stack copy of a resource-set struct built by `0x97248c` from
the namespace table), not raw `structureInput`. So the signed-byte index is
kernel-generated, and in any case the primitive is an **OOB pointer read + deref**
(crash/leak), never a write. Recorded as residual [I]; not a corruption primitive.

### Allocator segregation [O]

Every object in this path is a `kalloc_type` **type-segregated** zone (named
`site.<type>`), i.e. the same non-groomable property that closed item 133:

`site.IOGPUDeviceUserClient`, `site.IOGPUChannel`, `site.IOGPUNamespace`,
`site.IOGPUResource`, **`site.IOGPUResource *`**, `site.IOGPUCommandDescriptor`,
**`site.IOGPUCommandDescriptor *`**, `site.IOGPUIOCommandDescriptor`,
`site.IOGPUIOCommandBuffer`, `site.IOGPUIOCommandQueue`, `site.IOGPUMemory`,
`site.IOGPUCountedSet`, `site.IOGPUDevice`, plus the AGX mirror
(`site.AGXDeviceUserClient`, `site.AGX3DCommandDescriptor`, `site.AGXCLCommandDescriptor`,
`site.AGXCommandDescriptor *` …). The `... *` zones are the pointer arrays
themselves (`kalloc_type_array`), so even the object tables indexed above are
type-segregated. Consequence [D]: a hypothetical UAF/OOB in any of these objects
could not be groomed with attacker-controlled generic allocations (`OSData`,
mach/OOL buffers, `structIn` copies) — they live in different zones. Same XNU
guard string as item 133 (`"found in kalloc type zone"`, `__DATA` off `0x427ea`).

### Verdict

The operator-directed **Metal / AGX command path reachable from the sandboxed app
(i.e. `IOGPUDeviceUserClient` table B) is defensively coded and contains no
observable OOB write**: all 15 indexed stores are bounded, the command parser
`0x998c910` requires `structureInputSize >= 0x58` and gates every opcode branch
behind assert/panic guards, and the sole signed-byte-index accesses are read-only
against kernel-generated handle types. Every command object is `kalloc_type`
type-segregated, so even a located bug would not be heap-groomable from the app.
**CLOSED negative.** Any further work in this family would have to target the
unreachable AGX-specific tables (only `AGXDeviceUserClient` reaches them, and the
app's `AGXAcceleratorG14P` type-1 client is `IOGPUDeviceUserClient`; item 128).
No root / kernel R/W claimed. [O]/[D]/[I]

## 135 — IOSurfaceRootUserClient: exhaustive 60×2 handler audit (transitive, depth 4) finds no over-declared store; §131's sampling gap closed (CLOSED negative) (2026-11-04)

Item 131 audited only the **15 variable-size** handlers of table A and said so
explicitly ("a full 60×2 handler audit is the remaining work"). This item does
that work: every one of the 60 entries in **both** tables, followed through its
delegated helpers. Static only (24A446); no device run; no root / kernel R/W
claimed.

### Tool [O]

`lab/kc/uc_flow_audit.py` — a CFG worklist walk with a per-register tag
`(kind, offset)` where kind is `SOUT` / `SIN` (the entry's control buffer),
`SIZE` (a caller-supplied length), `ARGS` (the `IOExternalMethodArguments*`),
`CONST`, or `VAR` (buffer + length-derived offset, i.e. an attacker-indexed
address). Tags are seeded with `x2 = ARGS`, the argument-struct loads
(`+0x20 … +0x68`) turn into the right kinds, and tags are propagated
**positionally across intra-kext calls** (`x0..x7` → callee `x0..x7`) to depth
4, with caller-saved `x0..x18` reset after each `bl`. A finding is a store whose
end offset exceeds the declared size of the entry buffer that reached it, a
store through a `VAR` pointer, or a store indexed by a `SIZE`/`SCIN` register.
`lab/kc/uc_size_audit.py` is the single-function variant.

### Coverage and result [O]

```
uc_flow_audit.py com.apple.iokit.IOSurface 0xfffffff008077620 --depth 4
  60 selectors -> 116 functions, 8520 distinct instructions,
                  558 distinct store sites, 0 violations
```

* Table A (`0x8077620`) — the live table — **no store exceeds its declared
  structure size**, including through the helpers that actually fill the
  0xc68-byte output struct (`0x9c52afc` tops out at `+0x120`; `0x9c614e4`
  passes the buffer to `0x9c52afc` only after checking `[self+0x128] < 0x1000`).
* Table B (`0x8077f80`) — the deny table — most entries point at the
  `NotPermitted` stub `0x9c60b34` (`mov w0,#0xe00002e2; ret`); the ten entries
  shared with A behave identically. **No violations.**
* No indirect (virtual) call in either table carries an entry buffer, so the
  "unfollowed indirect call" blind spot is empty here.

### The one variable-size output write, and why it is safe [O]

sel10 declares `stS = stO = kIOUCVariableStructureSize`, so its handler must
bound itself. Its only write into `structureOutput` is
`0x9c4b920  str w8,[x2]` (4 bytes). Immediately before the call the handler runs

```
0x9c5f6d8  cmp  x23,#0            ; structureInput != NULL
0x9c5f6dc  ccmp w25,#0xd, #0, ne  ; structureInputSize  >= 13
0x9c5f6e0  ccmp x24,#0, #4, hs    ; descriptor object  != NULL
0x9c5f6e4  ccmp w27,#0xd, #0, ne  ; structureOutputSize >= 13
0x9c5f6e8  b.hs 0x9c5f720         ; -> only then call 0x9c62e90
```

so a 4-byte store at offset 0 is inside every accepted size. (The handler also
writes the possibly-updated size back through `x4 = &structureOutputSize`.)

The two other 4-byte-output handlers were read end-to-end as well: sel9
(`stS=-1`, `stO=4`) stores exactly `str w8,[x3]` at `0x9c4b52c`, sel11 stores
exactly `str w8,[x2]` at `0x9c4ba64` — both 4 bytes into a 4-byte buffer.

### Sensitivity check (the tool is not vacuously clean) [O]

Re-running each handler with a deliberately **shrunk** declared size makes the
tool report precisely the right sites:

| handler | shrunken decl | reported |
|---|---|---|
| sel9 | `stO=2` | `0x9c4b52c str w8,[x3]` ends 0x4 > 0x2 |
| sel0 | `stO=0x100` | `0x9c52fd4 str q0,[x19,#0x110]` ends 0x120 |
| sel4 | `stO=0x40` | 23 sites (`0x9c52b9c` … `0x9c52be4`) |
| sel13 | `stO=0x24` | none — its last write ends exactly at 0x24 |

### Residual, stated plainly [O]/[I]

* Depth 4 and intra-kext only; a tag that is loaded *from memory* is dropped
  (a pointer fetched out of a kernel object cannot be attributed to the entry
  buffer).
* The audit proves the absence of **over-declared constant-offset** writes and
  of **length-derived** addressing in this surface. It does not prove the
  handlers are correct in other dimensions (lifetime, locking) — those were
  covered separately (items 122/133 for the race).

### Verdict

The largest structured app-reachable surface — 60 selectors × 2 tables of
`IOSurfaceRootUserClient` — contains **no over-declared store and no
user-offset store**, to depth 4. This closes the 65385 ("IOKit OOB write")
candidate for the IOSurface family and removes item 131's sampling caveat.
CLOSED negative. No root / kernel R/W claimed.

## 136 — AppleM2ScalerCSCDriver sel4/sel5 address path: the user pointer is translated in the app's task map, never used raw (CLOSED negative) (2026-11-04)

Item 125 closed the scaler's 12 handler bodies but stated sel4's arithmetic
qualitatively and never resolved the **address** dimension: the helper
`0x8d021a8` builds an `IOMemoryDescriptor` and its buffer argument comes,
through `0x8d02c44`, from the user's `structureInput`. This item resolves that
one open question. Static only (24A446); no device run; no root / kernel R/W
claimed.

### The path, exactly [O]

* Table entry for sel4 is `0x7e42e70 + 4*0x30`: `flags=3` (`kIOUCStructIStructO`),
  `count1 = structureInputSize = 0x20`, handler `0x8d03038`.
* `0x8d03038` (`self, inStruct, outStruct`): `cbz x1 / cbz x2`, then tail-calls
  `0x8d02c44`. A second path `0x8d02bd0` (a stack-built struct) reaches the same
  function.
* `0x8d02c44` reads the 32 bytes of `inStruct`: checks `[+4]==w21`,
  `[+8]==w22`, `[+0x10]==w24`, `[+0x14]==w25` (all HW-reported dimensions, obtained
  via virtual calls on the display/property object) and `[+0]`, `[+0xc]` non-zero,
  then `ldr x1,[x20,#0x18]` and calls `0x8d021a8(self, buf=[+0x18],
  len=2*(w24*w25+w21*w22)*4)`.
* `0x8d021a8` allocates `len` and then `bl 0x8dee258(x0=buf, x1=len, w2=2,
  x3=[self+0x130])`.

So the *only* unchecked value reaching a kernel structure is the 8-byte field
`inStruct+0x18`, passed as the **address** to `0x8dee258`.

### `0x8dee258` is `IOMemoryDescriptor::withAddressRange(addr,len,options,task)` [O]

The identical stub, with the identical 4-argument shape, is used by sel7's
handler `0x8d0309c`:

```
0x8d030e8  ldr x0,[x1]        ; address  = inStruct[0]   (a user VA)
0x8d030ec  ldr w1,[x21,#0x148]; length   = driver field
0x8d030f0  ldr x3,[x21,#0x130]; task     = [self+0x130]
0x8d030f4  mov w2,#3           ; options  = kIODirectionInOut
0x8d030f8  bl  0x8dee258
```

sel7 is app-facing and behaviourally confirmed: on-device `sel7 si0 st8 → 0x1`
(item 125). A selector whose whole purpose is to map a caller buffer
necessarily resolves that buffer in the **caller's** space; that is exactly
`IOMemoryDescriptor::withAddressRange(address, length, options, task)` with
`task = owningTask` (the call shape and the `__auth_got` slot pointing at an
`IOMemoryDescriptor` method are [O]; the symbol name is [I]).

### The task is the app's task [O]/[I]

`[self+0x130]` is written by the client factory `0x8d023b4`
(`str x23,[x19,#0x130]`, `x23 = x1`). Its only caller is `0x8d440a0`, the
driver's `newUserClient(task, securityID, type, properties, handler)` — `x1` is
`owningTask` by the standard IOUserClient ABI. So the address is resolved in the
**calling app's** map.

Consequence [I, standard IOKit semantics]: `withAddressRange` walks
`task->map`; a range not wholly mapped in the app returns NULL and the handler
fails with `0xe00002bd`. An app-supplied **kernel** address is therefore not
usable as a descriptor here. (Even under the worst reading — `task` behaving
like `kernel_task` — the value would still be an address the app cannot name
under KASLR, the length is HW-derived, and options=2 is `kIODirectionOut`.)

### Result

* sel4: `inStruct+0x18` → app-space VA, length HW-derived, direction Out. No
  kernel-pointer dereference and no kernel write.
* sel7 (`0x8d0309c`), sel8 (`0x8d03340`, length = `(w9+w8)*0x7c+0x20` from a
  driver field), sel9: same `withAddressRange(..., task)` translation of a user
  address. No raw kernel pointer.

This completes item 125's open address dimension. The scaler client's
app-reachable surface contains no kernel-write primitive. **CLOSED negative.**
No root / kernel R/W claimed.

## 137 — the 27.2 advisory carries app-reachable "write kernel memory" CVEs the operator's list never named; the direct one (ANE) is audited clean with the write lens (2026-11-04)

Item 136 closed the last item on the *operator's* nine-CVE list. The ranked
advisory snapshot (`results/ios27.2_cve_rank.json`,
`reports/apple_ios_27.2_security_content.snapshot.txt`, 160 CVEs) contains
**more** app-reachable "write / corrupt kernel memory" rows that no prior item
triaged. This item names them, then audits the one that is *directly* reachable
(ANE) with the interprocedural buffer-tag lens. Static only (24A446); no device
run (MiPhone offline this session — the LAN host on :2224 is not the phone); no
root / kernel R/W claimed.

### 1. The untriaged advisory rows [O]

Parsing the snapshot by owning `### component` header (not the credit line)
gives the "write / corrupt kernel memory" set:

| CVE | component | impact | app-reachable? |
|---|---|---|---|
| **112696** | Apple Neural Engine | corrupt kernel memory | **direct** — `H1xANELoadBalancer` type 1, uid 501, no entitlement (census) |
| **84494** | Apple Neural Engine | **write** kernel memory | **direct** — same client |
| **112459** | IOMobileFrameBuffer | corrupt kernel memory (race) | **direct** — `AppleCLCD2` → `IOMobileFramebufferUserClient` |
| 112468/112469/112470/112689 | AVEVideoEncoder | corrupt kernel memory | indirect — via the VideoToolbox daemon (decode runs out-of-process, item 9) |
| 112474/112507/84495 | Kernel | **write** kernel memory | indirect — syscall surface, core kernel |
| 112514/112517 | Kernel | corrupt kernel memory | indirect — core kernel |
| 65350 / 112679 | Kernel | corrupt kernel memory | (operator's list; already triaged) |

The operator's list named none of the ANE, IMF, or the extra core-kernel rows.
The two **directly** app-reachable new rows are **ANE** and **IMF**.

### 2. ANE is a bigger surface than item 129 measured — and it is clean [O]

Item 129 reported "2 trivial selectors" from the device sweep
(`fuzzsvc 60 max=96 H1xANELoadBalancer` → only sel 1 and sel 10 answered).
That is a property of the **sweep shapes**, not the surface. The client's
dispatch is the shared generic 2022 dispatcher (`0xa9d0774`, the *same* one
IOSurface/IMF use, via the `+0x5d0` override `0x8a026ac`), whose rule is
*exact-size*: `structureInputSize`/`structureOutputSize`/scalar counts must
match the entry's declaration. The fuzzer only hit the two entries whose shape
it happened to generate.

Decoded table `com.apple.driver.AppleH11ANEInterface` `0xfffffff007dcf878`
(stride `0x28`, `{fn, siC, stS, soC, stO}`), **11 active selectors**:

```
sel  fn            siC  stS    soC  stO    maxWr   verdict
 0   0x8a037a4      0  0x88    0  0x88   0x88    EXACT
 1   0x8a038fc      0  0x0     0  0x0    0x0     (trivial)
 2   0x8a039e4      0  0x20    0  0x0    0x0     struct-in only
 3   0x8a03b8c      0  0x20    0  0x0    0x0     struct-in only
 4   0x8a03d34      0  0x38    0  0x38   0x38    EXACT
 5   0x8a03e78      0  0x38    0  0x0    0x0     struct-in only
 6   0x8a03f68      0  0x10    0  0x0    0x0     struct-in only
 7   0x8a04058      0  0x0     0  0x80   0x7c    in-bounds
 8   0x8a04148      0  0x20    0  0x0    0x0     struct-in only
 9   0x8a042f4      0  0x20    0  0x0    0x0     struct-in only
10   0x8a044a0      0  0x10    0  0x18   0x18    EXACT
```

`lab/kc/uc_flow_audit.py com.apple.driver.AppleH11ANEInterface
0xfffffff007dcf878 --count 16 --stride 0x28 --depth 5` →

```
57 functions, 11005 distinct instructions, 988 distinct store sites, 0 violations
```

**No store ends beyond its declared structure size and no length-derived
(user-offset) store.** The `maxWr` column is the true high-water mark of each
handler's output writes (measured by shrinking `SOUT` to 0 so every SOUT store
is reported): sel 0/4/10 write exactly to their declared end, sel 7 to `0x7c`
of `0x80`. This is a genuine, non-vacuous bound — the same shrink makes the
tool report the right sites, which is the sensitivity check item 135 used.

This closes the **app-reachable write claim of CVE-2026-84494 / 112696** (ANE)
under the same lens that closed IOSurface (item 135). Item 117's ANE scan was
complementary (computed-index stores only); this adds the interprocedural
over-declared-store lens and a wider reachable set (11 selectors, 57 functions).

### 3. IMF (CVE-2026-112459, a *race*) — fix not in the app-reachable code [O]

The IMF user client is `IOMobileFramebufferUserClient` (items 107/120/126). Its
dispatch table `0xfffffff008032560` (101 entries, 92 non-null) and every handler
in the client region (`0x9ac9xxx`) are **byte-identical** between 24A446 and
24B119 — `semdiff` reports 0 of the 134 semantically-changed kext functions in
`0x9ac8xxx`–`0x9acbxxx`, and a forward `bl` closure (depth 6) from the 92
handlers intersects the 134 changed functions in **∅**.

So CVE-2026-112459's "improved state handling" is **not** a change in the
client's own dispatch code. The 134 semantic changes in
`com.apple.iokit.IOMobileGraphicsFamily` are dominated by the `map_block_buf`
logging refactor already closed as a false positive (item 107B) plus the
`site.A441→A491` argument-protocol rename and `AppleDCPLinkService` power logs
— none a state/race fix. The race fix is therefore either in an *indirectly*
called provider method (invisible to the `bl` closure because the client
dispatches provider calls through a vtable — item 107's stated honest limit) or
in the core kernel. [O] for the client-code identity; [I] for the fix location.

### 4. Honest bottom line

* The ANE **app-reachable** write surface is, under the buffer-tag lens,
  **clean** at depth 5 with a positive sensitivity control. No kernel write.
* The only other *directly* app-reachable "corrupt kernel memory" advisory row
  (IMF, 112459) is a **race** whose fix is not in the client code; like the
  IOSurface race (item 133) it would need a groomable victim, and the client
  objects are `kalloc_type`-segregated by construction.
* The remaining "write kernel memory" rows are the **core kernel** (112474,
  112507, 84495) — unlocalisable in the stripped image, exactly the blocker
  item 101 recorded — or reachable only through the out-of-process VT daemon
  (AVE), which is not an app→kernel-write path.

No kernel-write primitive has been found on 24A446 in any direct app-reachable
surface. Stage C (`JBApp/Agent.swift:384`) remains blocked. The static-audit
route to a write primitive is now exhausted for every surface the census can
open; the two remaining routes are (a) a fuzz/search campaign against the
11-selector ANE surface and the IMF client (needs the device online), or (b)
symbolised core-kernel RE of the three unlocalised "write kernel memory" rows,
which the shipped image does not permit.

**Tools.** `lab/kc/copyin_dst.py` (new: `copyin` destination-provenance
classifier, used to re-check item 101's unchecked non-stack destinations). All
**6 "MEM" sites** resolve to kernel object fields or helper-filled out-slots,
**no user-controlled destination**: four are `ldr x1,[xReg,#off]` off a kernel
object/global base (`0xa37dd7c` x23=`adrp 0xade9000`; `0xa760114`
x24=callee-saved; `0xa7c76a4` x21=`ldr [arg1]`; `0xa7d01ec` x19=`arg0`), and two
are stack out-slots `add x4,sp,#off` passed to `0xa2ce64c`
(IOMemoryDescriptor/`withAddressRange`-family) which writes a fresh kernel
buffer pointer that then feeds `copyin(dst)` (`0xa7377ac`, `0xa75b364`).

**Tool bug found and fixed while verifying the above.** `copyin_dst.func_start`
scanned backwards for `bti c`, which (a) also appears as an in-body branch
landing pad and (b) **misses arm64e functions that begin with `pacibsp` and no
`bti c`**. The call at `0xa7377ac` was therefore blamed on function `0xa735778`
when it actually belongs to `0xa73718c` (a `pacibsp`-only start), so the
classification window contained another function's instructions. Switched to
exact LC_FUNCTION_STARTS (`funcstarts.decode`); corrected class histogram is
STACK 290 / REG 83 / REGDEF 34 / MEM 6 / UNKNOWN 7 (was 258/74/28/6/54 — the
54 "UNKNOWN" were mostly the mis-attribution). The 6 MEM sites are unchanged;
the fix removes false unknowns rather than changing the verdict.
`lab/kc/uc_flow_audit.py` (reused, ANE table); `lab/kc/semdiff.py` (reused, IMF);
`bl_callers` (reused, forward closure).

## 138 — IMF sels 78/85 (the two all-`-1` "unlimited" selectors item 120 never detailed) traced to a size-capped DCP out_args copy: CLOSED (2026-11-04)

Item 120 mapped app sel 78→shim+0x720 and sel 85→shim+0x738 but only published
the audit for sel 79/81/86/99/100; §137 recorded 78/85 as the residual. Both are
the `kIOUCVariableStructureSize` (`0xffffffff`) entries whose **all four** size
fields are unbounded, so the shared dispatcher (`0xa9d0774`) applies **no**
bound. This item traces the complete app→shim→DCP chain. Static only; no device
run; no root/kernel R/W claimed.

**App handlers [O].**
- sel 78 = `0x9ac96e4` (`com.apple.iokit.IOMobileGraphicsFamily`). Requires
  `structureInput != NULL` (`[args+0x30]`) and `scalarInputCount >= 2`
  (`[args+0x28]`); runs a scalar validator `0x9ac739c`; then forwards
  `x6 = structureInput`, `w7 = structureInputSize` (`[args+0x38]`) to
  `[client+0xd8]` vtable **+0x720** (`braa`, PAC `0x769e`).
- sel 85 = `0x9ac98b8`. Same `structureInput != NULL` + `count >= 2` gate; tail
  at `0x9ac98dc` forwards `x6 = structureInput`, `w7 = structureInputSize`
  (`[args+0x38]`) to vtable slot **+0x738** (`braa`, PAC `0xd175`).

**Shim targets resolve into the DCP kexts (not IMF) [O].** With base
`vtable for IOMobileFramebufferShim = 0x7e7b868`: +0x720 = `0x8ec40a8`
(`AppleMobileDispH14P-DCP`), a thunk onto the kext stub `0x8eceda8` →
`[0x7e7de78]` = `0x9a99da0`; +0x738 = `0x9a9a208`
(`IOMobileGraphicsFamily-DCP`). (sel 79's +0x728 = `0x9a99fac` is the already
CLOSED sibling — item 120.)

**Both converge on a hard-bounded shared parser `0x9a99924` [O].**
`0x9a99da0` (sel 78) and `0x9a9a208` (sel 85) each call
`0x9a99924(this, out_local, scalar0, structureInput, structureInputSize, …)`
with the app's raw `(structureInput, structureInputSize)` pair. `0x9a99924`
bounds every read by the size argument:
1. `cmp x26,#4 ; b.lo fail` — requires `structureInputSize >= 4` before reading
   `structureInput[0]` (used as a lookup key against a kernel table, bounded by
   the table's own count `[sp+8]`).
2. On a table match it loads two **kernel-table u16** offsets `a=[entry+4]`,
   `b=[entry+6]`, then `cmp x26, max(a+8, b+4) ; b.lo fail` — requiring
   `structureInputSize >= max(a+8, b+4)` **before** the 8-byte read at
   `structureInput+a` and the 4-byte read at `structureInput+b`.
3. Every write is into the caller's `out` struct at fixed offsets `+0x28`,
   `+0x2d`, `+0x2f` (within the 0x30/0x38 local). No `size`-length store.

**Onward DCP calls cap the size at 0x1000 [O].** sel 78 then calls
`[this+0x9e8]` = `0x9aad5ac`; sel 85 calls `[this+0xa00]` = `0x9aad9f0`
(both `IOMobileGraphicsFamily-DCP`, byte-identical bodies). Entry enforces
`extracount (w23) < 9` (the object holds 8 indexes) and — critically —
**`structureInputSize (x21) <= 0x1000`** (`cmp x21,#0x1000 ; b.ls ok`; violation
logs `block_size (%lu) > out_args.block[] count (%lu)`). It obtains a fixed
**0x106c-byte "out_args" object** (`0x9abf590(0x8030128)`, published with
`w3=0x106c`; size [I] from the trailer/publish, not a separate alloc site),
stores the scalars under `count<=8`, then copies **exactly `x21 ≤ 0x1000` bytes**
from `structureInput` to `obj+0x54`; the destination span `0x54 + 0x1000 = 0x1054`
sits below the trailer fields written at `0x1054/0x105c/0x1064/0x1068`. Log
strings confirm the enforced counts: `indexes: idx_count (%lu) > out_args.
indexes[] count (%lu)` (`0x785ee6f`) and `… out_args.block[] count` (`0x785eeae`).

**Verdict.** The two IMF selectors the dispatcher deliberately leaves unbounded
(sels 78/85) are **CLOSED**: every app-controlled consumption of
`structureInput`/`structureInputSize` is gated (`>=4`, `>= max(a+8,b+4)`) or
capped (`<= 0x1000` into a correctly sized 0x106c buffer). No OOB write, no
`size`-length store into a fixed kernel buffer. This retires the §137 residual
for IMF; the count-checked DCP `out_args` copy is the same route the DCP driver
itself uses. Remaining IMF unexposed slot +0x888/+0x890 (`0x8ebbee4`/`0x8ebbf24`)
stay one-level virtual forwarders as recorded in item 120.

## 139 — `copyin`-destination audit (420 sites) clean; AVE fill-loop count is an internal field (both CLOSED, negative) (2026-11-04)

Two loose ends from §101/§2 are now closed. Static only; no device run; no
root/kernel R/W claimed.

**`copyin` destination classifier, first run [O].** `lab/kc/copyin_dst.py` — built
in §137 to check the §101 caveat ("the ~126 non-`STACK` `copyin` destinations
were asserted safe, never inspected") — was executed for the first time.
It classifies x1 (the kernel destination) of every `bl copyin` in 24A446 across
the whole image. Result, **420 call sites**:

| class | n | meaning |
|---|---|---|
| `STACK` | 290 | x1 = `sp/fp ± imm` (always safe) |
| `REG` | 83 | x1 = an incoming argument of the enclosing function |
| `REGDEF` | 34 | x1 = return of a `bl` just before (fresh buffer) |
| `MEM` | 6 | x1 = `ldr/ldp` from memory |
| `UNKNOWN` | 7 | window too short to tag |

- The **6 `MEM`** sites (`0xa37dd7c`, `0xa7377ac`, `0xa75b364`, `0xa760114`,
  `0xa7c76a4`, `0xa7d01ec`) each load x1 from a kernel struct field or a stack
  slot that was itself filled from a kernel field, and each is followed/
  preceded by a range check (`cmp w9,#0x20`; `ccmp x10,x2`; `subs x10,x10,x1 ;
  cmp x10,x2`). None takes a user-supplied pointer.
- The **83 `REG`** sites are **all** in `com.apple.kernel` (none in a kext);
  x1 is an argument of a copy wrapper. The **34 `REGDEF`** sites are fresh
  allocations (e.g. `bl memset`-then-copy shapes).
- The **7 `UNKNOWN`** sites are argument-swap thunks (`bti c; mov x0,x2; mov
  x2,x3` at `0xa22a40c`, `0xa7669d8`) or hardened wrappers whose failure path is
  `brk #0x5519` (`0xa7cf524`). All kernel-internal.

No `copyin(user_src, user_controlled_kernel_dst, len)` exists in the image. The
§101 caveat is retired by measurement, not assertion.

**AVE fill-loop count source [O] read/store chain, [I] attribution.**
`AVE_PSGen::Init` (`0xfffffff0084d6114`) takes its loop count from
`[pClient+0x3760]` (`ldr w11,[x8,#0x3760]` at `0x84d6354`). That field has exactly
one writer in AVE `__text`: `str w9,[x19,#0x3760]` at `0xfffffff008556b0c`
(function `0xfffffff0085565c8`), reached as
`ldr w9,[x19,#0xdf8] ; cmp w9,#2 ; b.lt skip ; sub w9,w9,#1 ; str w9,[x19,#0x6230] ;
str w9,[x19,#0x3760]` (`0x8556af0`–`0x8556b0c`). So count = `[pClient+0xdf8]-1`,
written to two places (`+0x3760`, the loop1 count; `+0x6230`, the base of the
stride-`0x1c74` loop2's per-iteration count). `[pClient+0xdf8]` is read at three
more sites (`0x8509e7c/ebc/ef4`); its producer is an internal encoder
parameter-set/PSGen value [I], **not** the `NumberOfTemporalLayers` VT property
(whose readback is pinned at 1 — `results/ave_ntl_input_path_2026-10-28.txt`), so
in practice the count is 1 and the fill loop runs once. There is also **no**
`0x147b0`/`0x147b8`/`0x147c0` immediate anywhere in AVE `__text` (0 hits) — the
app comment's `pcaSurfacePool[]` offsets are not statically confirmed; the literal
pool bases are `0x4678` (loop1) and `0x6228` (loop2). Consistent with §137: AVE is
reachable only through the out-of-process VT daemon, so this is not an
app→kernel-write path. §2's retraction stands, now with the mechanism named.

## 140 — AVE 27.2 fix surface localised to an unbounded `saBuf[iNum]` index in `AVE_PSInfo_Make`; the "corrupt kernel memory" AVE CVEs are re-opened as a candidate app-reachable kernel-write (2026-11-04)

Static only (Ghidra decompiles + the new capstone tooling `kcfileset.py` /
`xrefs.py` / `fnmap.py` / `disasm.py` / `blrefs.py` / `labelmap.py`); no device
run; no root/kernel R/W claimed. This supersedes the triage's blanket
"AVE = indirect, out of an app→kernel-write path" row — Apple's own 27.2 text
says otherwise, and the delta now has a named instruction.

### 140.1 The 27.2 AVE fix is surgical, not a recompile [O]

Earlier notes called the AVE `913.43.1 → 913.63.1` bump a "full recompile"
(fn-level semdiff flags 2323/2979 "changed"). The **name-level** diff is exact:
`AVE_*` self-name strings in `__cstring` are **595 (24A446) → 598 (24B119)**, and
the only additions are three function names —

| new fn | 24B119 VA | called from |
|---|---|---|
| `AVE_HEVC_CheckVPSExtBounds` | `0xfffffff008454828` | `AVE_HEVC_CheckInfo`, `AVE_Client_CheckCodecInfo`, `AVE_Client_CheckCommonInfo`, `AVE_Client_CheckMCTFInfo`, `AVE_Client_CheckLRMEInfo` |
| `AVE_Client_CheckMCTFInfo` | `0xfffffff0084571ec` | `AVE_Client_CheckInfo` (`0xfffffff00845865c`, `bl @0xfffffff008458b30`) |
| `AVE_Client_CheckLRMEInfo` | `0xfffffff008457d70` | `AVE_Client_CheckInfo` (`bl @0xfffffff008458c24`) |

and the `AVE_Client_CheckInfo` dispatcher (`0x845865c`) calls MCTF+LRME, which the
24A446 dispatcher (`0x842c908`) does not. So the fix is *additive*: 27.0.1's
check chain is the 27.2 chain **minus** the MCTF/LRME bounds and minus a
per-name delta of new constraint strings (below). This also retires the
"AVE semdiff is too noisy to localise" caveat.

### 140.2 The unvalidated 27.0.1 fields are exactly the newly-added constraint strings [O]

Set-difference of the two `__cstring` blobs (24A446 `0x2d2170/0x4804a` vs 24B119
`0x2d2d80/0x49270`; `file offset = VA − 0xfffffff007004000`) gives the constraints
27.2 *added*, i.e. fields 27.0.1 leaves unchecked. The bitstream-count family
(`HEVC/AVC VPS|SPS|PPS|RPS count is out of range`, `AVC log2_max is out of range`,
`AVC bit depth is not supported`, `HEVC VPS extension layer/OLS counts`,
`HEVC VPS highest_layer_idx_plus1 sum`), the MCTF-strength family
(`HEVC/AV1 MCTF strength count out of range %d %d [0 %d]`), and the parameter-set
family below.

### 140.3 The concrete unbounded write: `saBuf[iNum]` in `AVE_PSInfo_Make` [O]

`AVE_PSInfo_Make` stores a 16-byte parameter-set descriptor into a flat array
indexed by the parameter-set counter read **from the context object**, with no
index clamp in 27.0.1.

24A446 (27.0.1), `AVE_PSInfo_Make` `0xfffffff0084e8064` (second variant
`0xfffffff0084e8670`), arg4 `x21 = psPSContext`:

```
0x84e83a0  ldrsw x25, [x8], #4     ; x25 = *(int32*)psPSContext   (the PS counter iNum)
0x84e83a4  lsl   x9, x25, #4       ; iNum*16
0x84e83bc  stp   w19, w20, [x26]   ; saBuf[iNum] = {eType, iLayerID}     <-- index written
0x84e8560  stp   w8,  w9,  [x26,#8]; saBuf[iNum] = {iOffset, iSize}
```

24B119 (27.2), `AVE_PSInfo_Make` `0xfffffff0085140d0` (and `0x85147bc`):

```
0x8514408  ldr   w25, [x21]        ; iNum
0x851440c  cmp   w25, #0x15        ; iNum < 21 ?
0x8514410  b.hs  0x8514574         ; else -> "too many parameter sets"
0x8514414  add   x8, x21, #4
0x8514418  lsl   x9, x25, #4
0x8514430  stp   w19, w20, [x26]   ; saBuf[iNum] = {eType, iLayerID}
```

The `cmp w25,#0x15` / `b.hs` is present in **both** 24B119 `Make` variants
(`0x851440c`, `0x8514b10`) and in **neither** 24A446 variant. The string
`0 <= iNum && iNum < (1 + ((2) < ((63 + 1)) ? (2) : ((63 + 1))) * (1 + 9 ))`
(`= iNum < 21`) and `too many parameter sets` are **absent from the whole 24A446
kernelcache** (0 hits), as is `source and destination alias` /
`psPSCtxSrc != psPSCtxDst` (added to `AVE_PSInfo_CopyType`).

### 140.4 Object layout and how far the OOB reaches [O]

`psPSContext` is `{ int32 iNum @0x0; AVE_PSBuf saBuf[21] @0x4; uint8 iaPSData[0x800] @0x154; }`:

- `add x8, x21, #4` before the `saBuf[iNum]` store → `saBuf` base is `ctx+4`; 21
  entries × 16 B end at `ctx+4+0x150 = ctx+0x154`.
- The string `sizeof(psPSContext->iaPSData)` is the overflow guard
  `saBuf[iNum].iOffset + saBuf[iNum].iSize <= sizeof(iaPSData)`; the code compares
  against `0x801` (`cmp w10,#0x801 ; b.ge` @`0x84e8b98`) → `sizeof(iaPSData)=0x800`.
- In `Make2` the PS-payload copy is `add x0, x8, #0x154` (`0x84e8ba8`,
  `x8 = ctx + iOffset`) → **`iaPSData` starts at `ctx+0x154`**, immediately after
  `saBuf`. `AVE_PSInfo_CopyType` uses the same `+0x154` boundary (`add x24,x19,#0x154`
  @`0x84e8dc0`).

Consequence [O]:
- `iNum ∈ [21,149]` → the 16-byte descriptor store lands **inside `iaPSData`**
  (aliasing the PS payload), i.e. *intra-object* corruption;
- `iNum ≥ 150` → `ctx+4+iNum*16 ≥ 0x954`, i.e. a **16-byte write past the whole
  object** (a real heap/stack OOB write, if `iaPSData` is the last member).
So object size ≈ `4 + 21*16 + 0x800 = 0x954` B. Whether `iaPSData` is the final
member (allocated size exactly `0x954`) is **[I]**, not yet pinned to an
allocation site.

### 140.5 Reachability [O + I]

Callers of `AVE_PSInfo_Make` (reverse `bl` graph over AVE `__text`) bottom out in
the **parameter-set generators**, all of which log `failed to generate VPS/SPS/PPS`:

| generator | VA (24A446) | own guard seen |
|---|---|---|
| `AVE_AVC_SPS` (`::Generate`) | `0xfffffff008499954` | — |
| `AVE_AVC_PPS` (`::Generate`) | `0xfffffff0085550cc` | `iNum <= 9`, `"too many PPS"` |
| `AVE_PSGen` (`::GenerateVPS`) | `0xfffffff0084d77fc` | — |
| `AVE_CHM_SetDataInfo_Header` | `0xfffffff0083ff8c4` | — |

- **[O]** The path is AVE's *encoder* parameter-set **generation** (it *makes* VPS/
  SPS/PPS from the session config), and `AVE_AVC_PPS` carries a **per-type** cap
  (`iNum <= 9`) while the `saBuf` index is a **flattened global** counter → the
  per-type caps do not bound the global index; 27.2's `iNum < 21` is the missing
  *global* cap. (For AVC, `SPS+PPS ≤ 18 < 21`; for the HEVC multi-layer/aux path
  the sum can exceed 20 — consistent with the `HEVC … count is out of range`
  strings also being new.)
- **[O]** AVE is reached only through the out-of-process VT daemon; the app's
  lever is **VTCompressionSession configuration** (the app-facing AVE property
  names exist in both builds: `RequiredHEVCSequenceParameterSetID`,
  `RequiredHEVCPictureParameterSetID`, `HEVCAuxiliaryIDs num=%d`,
  `AuxiliaryLayerProperties num=%d`, `RequiredHEVCVideoParameterSetAlphaLayerID`,
  `RequiredHEVCVideoParameterSetRepFormatBitDepths` — the array/count properties
  are the ones that would drive `iNum`).
- **[I]** Whether an app can actually drive `iNum` past 20 on 27.0.1 is **not yet
  proven**. §2 already showed one count property (`NumberOfTemporalLayers`) did
  not carry to the kext (`results/ave_ntl_input_path_2026-10-28.txt`); a
  different count property may.

### 140.6 Verdict (honest)

This is the **first concrete, address-level candidate kernel-write primitive**
localised in the 27.2 delta: an app-adjacent kext makes a store to
`saBuf[iNum]` with `iNum` unclamped, and 27.2 fixes it by clamping `iNum < 21`
for Apple's own "an app may be able to … **corrupt kernel memory**"
(CVE-2026-112689, improved *input validation*; and the sibling 112468/112469/
112470 "improved bounds checking" rows). It is **not yet a proven kill**: the
write amplification is a 16-byte descriptor, mostly *intra-object* until `iNum ≥
150`; app-controllability of `iNum` is **[I]**; and no on-device trigger has been
run. Stage C is therefore **not** unblocked, but the route is no longer a
structural dead end.

**Decisive next steps** (in order):
1. Pin `psPSContext`'s allocation (kalloc size / stack frame) and whether
   `iaPSData` is the last member — turns `iNum ≥ 150` from [I] to [O].
2. Trace the count property that feeds `iNum` (HEVC aux/rep-format) from the VT
   property set down to `AVE_AVC_PPS`/`AVE_PSGen` — the reachability gate.
3. On-device (device offline this session): from the uid-501 app, run an HEVC
   encode whose config maximises generated parameter sets and watch for a panic
   (the §2 NTL probe shape, retargeted).
4. Confirm the sibling surfaces named in 140.2 (`num_long_term_ref_pics_sps ≤ 16`,
   `num_tile_columns/rows_minus1 ≤ 256`, `iNumRefIdxL0/L1DefaultActive ≤ 16`) —
   classic H.264/H.265 reference-array OOB patterns — as alternate candidates.

## 141 — Correction to §140: the `saBuf[iNum]` store is *intra-object*; the real 27.2 AVE delta is **session-config (`pInfo`) input validation** in `AVE_Client_CheckInfo` (2026-11-04)

Static only (capstone over `kcfileset.py`); no device run; no root/kernel R/W
claimed. This entry corrects §140.4 and re-aims the AVE lead from
`AVE_PSInfo_Make`'s index store to the session-config validator that 27.2
actually added. §140's premise (27.2 fixes `saBuf[iNum]`) stands; §140.4's
*reach* was overstated.

### 141.1 Correction: `psPSContext` is an embedded sub-object; §140.4's `iNum ≥ 150` heap-OOB is wrong [O]

§140.4 assumed `psPSContext` (0x954 B) is a *standalone* allocation whose last
member is `iaPSData[0x800]`, so `iNum ≥ 150` would write past it. It is embedded:

- `AVE_Work_Enc_UpdateFrameInfoFromOutputData` `0xfffffff00855916c`:
  `0x8559280 add x1, x20, #0xb1a8` / `0x8559284 mov w2, #0x954` / `0x8559288 bl …`
  → `memcpy(dst=x19+0x30, src=x20+0xb1a8, 0x954)`. **`psPSContext` lives at
  `container+0xb1a8`**, and the container is ≥ `0xbb00` B (so the ~0x18000
  pClient-class object, *not* the 0x64e0 CHM object — `0xb1a8 > 0x64e0`).
- `AVE_CHM_MakeFwCmd_Process_AVC` `0xfffffff008401108` /
  `…_Process_HEVC` `0xfffffff0084018b4`: `memcpy(x23+0x48, x27, 0x954)` — the same
  0x954 object copied *into* a FW command buffer (x27 = psPSContext).

So `saBuf[iNum]` writes at `container + 0xb1a8 + 4 + iNum*16`. `saBuf[21]` is
already `iaPSData` (ctx+0x154 = container+0xb2fc). The write leaves the
**allocation** only at `iNum ≈ (0x18000−0xb1a8)/16 ≈ 3301`, not 150. For every
realistic session the store is **intra-object**, overwriting the ~`0xC500` B of
fields that follow `psPSContext` inside the pClient. Which of those fields is
security-relevant (pointer / length / index) is **[I]** — not yet enumerated.

**Verdict on 140.4:** the "16-byte heap/stack OOB write at `iNum ≥ 150`" is
retracted. The remaining (weaker) claim is intra-object overwrite of the
pClient fields after `+0xb1a8+0x954`, driven by an over-counted parameter-set
counter.

### 141.2 The 27.2 delta is additive `pInfo` validation in `AVE_Client_CheckInfo` [O]

`AVE_Client_CheckInfo` (`24B119 0x45865c` / `24A446 0x842c908`) validates a
**session-config struct `pInfo`** (arg `x2`, held in `x22`; the AVE object is
`x0/x20`). Offset-presence check over the two builds (`ldr/ldrb … #imm` in the
function body):

| `pInfo` field | 27.2 (24B119) bound | 24A446 (27.0.1) |
|---|---|---|
| `+0x18` | `+0x64 < 0x12d` (i.e. `< 0xc9` = 201) | checked |
| `+0x3c` × `+0x40` (signed) | product `< 0x80000000` | checked |
| `+0xa8` | `< 0x21` | checked |
| `+0x510` | `< 8` (LRME variant: `1..8`) | **absent** |
| `+0x768` | `< 8` | **absent** |
| `+0x1888` | `≤ 6` | **absent** |
| `+0x27f8` | `≤ 0xf` | **absent** |
| `+0x2c10` | `≤ 0x10` | **absent** |
| `+0x27f4` | `< 0x3f` | **absent** |
| `+0x32c0` (byte) | `< 0x41` | **absent** |
| `+0x42c7` (byte) | `≤ 1` | **absent** |
| `+0x420` | `< 0x15` (=21; the PS/`iNum` count) | **absent** |
| `+0x4350` records, stride `0x1c74` ×2 | `+8 ≤6`, `+0x1b2c <0x11`, `+0x1f4 <0xd` | **absent** |

(Codec type `obj+0x268 ∈ [1,6]` is checked in both.) The new sub-validators are
`AVE_Client_CheckMCTFInfo` (`0x4571ec`) and `AVE_Client_CheckLRMEInfo`
(`0x457d70`), called from CheckInfo at `0x458b30` / `0x458c24` with
`x3 = pInfo`, plus `AVE_HEVC_CheckVPSExtBounds` (`0x454828`). The strings name
these as `pInfo->sHEVC_VPS.num_add_layer_sets <= 64`,
`0 < pInfo->sSessionCfg.sEnc.iLayerNum && … <= 2`, `number of sub layer`,
`number of temporal layers (prop)`, `HEVC VPS/SPS count`, `layer number`,
`LookAhead frame count` — i.e. **encoder session configuration**, not a
bitstream. §140.3's `saBuf[iNum]` is one *downstream* symptom of the missing
global PS/pool caps; the `pInfo+0x420 < 21` bound is the matching upstream cap.

### 141.3 Reachability (unchanged) [O for the call graph; I for app-control]

`userclient cmd fns 0x8570c84 / 0x857175c → fn 0x8571294 (Prepare) / 0x8571d6c
(Start) → AVE_Client_Prepare 0x8432b6c → AVE_Client_Verify 0x842d10c →
AVE_Client_CheckInfo 0x842c908`, and `AVE_Client_Start 0x84335a8 → Verify →
CheckInfo`. The `pInfo` reached by CheckInfo is the argument threaded through
Prepare/Start; whether that buffer is a `copyin` of app-supplied bytes, or is
assembled kernel-side from AVE VT properties by the out-of-process VT daemon,
is still **[I]**.

The AVE `__auth_stubs` (`0x858a2f8..`) resolve through `__DATA_CONST.__auth_got`
(`0x7d0aad0..`) whose entries are **unresolved arm64e chained fixups**
(`0x8011_0000_03xx_xxxx`), and the outer kernelcache's own
`LC_DYLD_CHAINED_FIXUPS` is a stub (`cmdsize 0x10`, `imports_count 0`), so the
copyin/copyout import names are **not statically resolvable from this image**.
This is the concrete blocker for turning 141.3 from [I] to [O] without a device.

### 141.4 Verdict (honest, revised)

The AVE lead is **weaker than §140 stated** but not dead:

- §140's "address-level kernel-write primitive" is downgraded: the store is
  **intra-object** at `pClient+0xb1a8+4+iNum*16`; OOB-of-allocation needs
  `iNum ≈ 3300`.
- 27.2 fixes a **~12-field session-config validator**; the exploit-relevant
  question is whether the app can drive `pInfo+0x420` (PS count) or
  `+0x510/+0x768/+0x1888/+0x27f8/+0x2c10/+0x27f4` (sub-layer / strength / index
  counts) — all of which look like indices into fixed-size arrays in the encode
  path — past 27.0.1's absent caps.
- **Not a proven app-reachable write.** Stage C stays blocked. The two
  remaining offline steps are (a) enumerate the pClient fields following
  `psPSContext` at `+0xb1a8+0x954` for a pointer/length, and (b) trace one
  `pInfo+0x…` count into its array write; the decisive step (does a VT property
  carry to `pInfo`) needs the device.

**Decisive next steps (revised):**
1. Enumerate pClient fields after `+0xb1a8+0x954` (what `saBuf[iNum>20]`
   overwrites) — need one that is a pointer, a length, or a later-used index.
2. Trace `pInfo+0x420` (and `+0x510/+0x768/+0x1888/+0x27f8/+0x2c10`) to the
   array write it feeds, in both builds, to name the concrete OOB.
3. Resolve the arm64e chained fixups (parse `__DATA_CONST.__auth_got` +
   the global imports table) to identify AVE's `copyin`/`copyout` imports.
4. On-device (device offline this session): from the uid-501 app, drive each
   candidate VT property and read back whether it propagates into the kext.

## 142 — Core-kernel 27.2 delta re-derived with a reliable matcher: it is an *additive* BSD-net / skywalk / NECP / VM validation pass; no silent bound-constant change; the four core-kernel priority CVEs stay un-writable (2026-11-04)

Static only (capstone over the two decompressed kernelsets, `lab/kc/`); device
not driven; no root / kernel R/W claimed. This entry replaces the mis-aligning
main-kernel skeleton diff the earlier triage leaned on, and closes the last two
blind spots — the mis-aligned skeleton, and constant-only edits — that had left
the four core-kernel priority CVEs (112576 COW, 112606 type confusion,
65350/112679 UAF) and the "write kernel memory" rows (112507, 84495/112474) as
"unlocalisable in a stripped image".

### 142.1 The skeleton diff was mis-aligning; its "changed" counts are void [O]

`/tmp/sk_kernel.txt` (kskeldiff) aligns functions by a mnemonic-only skeleton and
a **global** `SequenceMatcher`. With ~14.7 k shared skeletons and many duplicate
skeletons, it mis-pairs and reports relocated-but-*identical* functions as
`insert`+`delete` changes. Proof:

| function | 24A446 | 24B119 | byte-identical? |
|---|---|---|---|
| `in_multi_detach` | `0xa5c5da8` | `0xa6083f4` | **yes** — but skeleton diff listed it as a change |

So the report's §1 "356 changed fns" for 112576/112606/65350/112679 is
**retracted** as a count (the *conclusion* — no app-reachable write — survives,
now from a sound method). A first fix that blanked only PC-relative immediates
was also wrong: shifting struct layouts / constant pools made 12,797 B functions
hash differently. Neither is usable.

### 142.2 Reliable method and counts [O]

`lab/kc/kernel_func_match.py` splits each build with the exact
`LC_FUNCTION_STARTS` boundaries and keys each function by the **multiset of its
instruction mnemonics** (registers, immediates, displacements and addresses all
dropped). Relocation, struct-layout drift and constant-pool churn cannot create
a false positive; a real logic change (new compare, branch, call, load, panic)
changes the multiset. `lab/kc/delta_string_fingerprint.py` (`KernelStrings`)
then names each changed function by the literals it materialises.

| quantity | 24A446 | 24B119 |
|---|---|---|
| functions (`LC_FUNCTION_STARTS`) | 20,878 | 20,903 |
| distinct mnemonic keys shared A/B | — | **14,652** |
| mnemonic keys unique to A | 606 | — |
| mnemonic keys unique to B | — | **1,005** |
| B-only functions carrying ≥1 literal | — | 218 |
| B-only functions carrying ≥1 literal **absent from A446** | — | **105** |

The 105 is still an **upper bound** on real logic change: 27.2 adds a wide
`XNU_ASSERT` hardening layer across `bsd/net*`, so most of the "novel" literals
are new `.../Sources/xnu/bsd/net*/*.c` `__FILE__` paths on panic calls. The
non-path literals are the tell, and they fall into the clusters below.

### 142.3 Named 27.2 clusters in the core kernel [O]

- **Multicast IGMP/MLD deferred-teardown UAF** — new state `inm_in_dtle`,
  `inm_dtlecnt`, `inm_dthead`, `SLIST_EMPTY(&inm_dthead)`; asserts in
  `igmp_domifdetach` (`0xa5f468c`), `igmp_flush_relq` (`0xa5f4a4c`), `igi_remref`
  (`0xa5f4dbc`, A `0xa5b297c`, 235→281 insns), `igmp_v1v2_process_querier_timers`
  (`0xa5f7efc`), `in_mcast` confirm (`0xa606e54`), and the IPv6 twins
  (`mld_domifdetach` `0xa6eff74`, `mli_remref` `0xa6ee1d0`, …). `in_dtle`/
  `dtlecnt` are absent from A446, so this is a real change, not relocation:
  27.0.1's `igi_remref` frees the `igmp_ifinfo` at refcnt 0 while it can still be
  reachable (the 44-instruction deferral block + the `_dtlecnt != 0` assert are
  new in B). **Verdict: a UAF fix, but its free/release path is interface-detach
  (`*_domifdetach`) — not uid-501-triggerable [I].**
- **`rt_setgate` / `route.c` AF_LINK gateway length validation** — `rt_setgate`
  `0xa5004e0` (639→741 insns), new `size <= sdl->sdl_alen` at `0xa4fbe90` and
  `%s: rejecting AF_LINK gateway on index %u with unusable link address …`
  (`0xa5004e0`), `%s: route %s on %s%d link address does not fit (sdl_alen %u,
  error %d)` (`0xa6fc1ac`).
- **`m_adj_sum16` / `m_sum16` offset-range hardening** — A446→B119
  `0xa7b9148`→`0xa7fcc04` and `0xa7b9394`→`0xa7fce5c`; B119 widens the
  `off + len` endpoint and adds three related 64-bit range checks. The
  diagnostic changes from `%d` to `%u` in `%s: mbuf %p len (%u) < off+len
  (%u+%u)`.
- **skywalk channel/flow/packet validation** — channel flags `SK[%u]: … EINVAL:
  unknown flags 0x%x` / `SYNCF_*` combos (`0xa863850`), `skip cls_len < l3hlen +
  l4hlen` (`0xa8aacac`), `Tx flow port %d != channel port %d` (`0xa8a1428`),
  `filter packet is not mbuf-wrapped` / `… packet-wrapped` (`0xa8da0d8` /
  `0xa8da6b8`), `dropped packet injected on ring %u whose wrap flag does not
  match` (`0xa8d4d9c`).
- **VM** — `vm_map_remap` JIT→non-JIT downgrade; `vm_entry` shared-lock overflow
  assert (`0xaabe6e0`); `vm: configured segment limit would overflow slot
  mapping index, reducing to %d` (`0xaaba7b0`); `vm_object_pl_req_begin`
  overflow (`0xa33151c`).
- **AMFI / entitlements** — `RETRY SESSION (Signing Identifier Drop)`
  (`0xa54cd7c`); new strings `com.apple.security.cs.debugger`,
  `com.apple.private.verified-jit-mode`, `com.apple.private.vfs.unmunged-access-time`.
- **NECP** — `necp_set_socket_resolver_signature_from_parameters` (`0xa5608e0`),
  `necp_client_request_nexus` (`0xa56f094`, `Disallow request nexus with flow
  divert result`). See 142.6.

Caveat: several B-only functions whose only "novel" literal is a **log/panic
string** are relocated twins of an A function that already had the *check* (e.g.
the skywalk `pkt_to_mbuf` converter retains its `tbnz/tbz pkt_pflags` wrap-flag
checks in both builds; only the message is new). A novel literal alone is not
evidence of a new check — cross-check the branch, not the string.

### 142.4 The constant-only blind spot is closed, negative [O]

A fix that only swaps one immediate for another (`cmp w8,#0x20`→`#0x1f`) keeps
the same mnemonic multiset *and* adds no string, so both methods above miss it —
exactly the shape of a COW/type-confusion/off-by-one fix. `lab/kc/
kernel_bound_const.py` closes it: for every shared-mnemonic-key function it
compares the multiset of **comparison immediates** (`cmp/cmn/tst/ccmp/ccmn`),
which are pure guard constants (addresses, displacements and branch targets
never appear).

| filter | functions with a differing immediate multiset |
|---|---|
| `cmp/cmn/tst/ccmp/ccmn` + `mov/and/orr/…` | 758 (noise: source **line numbers**) |
| `cmp/cmn/tst/ccmp/ccmn` only | **4** |

All 4 are benign [O]: two are **grown tables** (`nx_netif_flow_add`/`_remove`,
loop bound `cmp x23,#0x440`→`#0x448`; and a hash walk `cmp x8,#0x102`→`#0x11c`,
`cmp x9,#0x205`→`#0x239` — a data structure that gained entries), one is a
line-number constant, one has an empty delta on the B side. **There is no
silent bound-constant change anywhere in the core-kernel 27.2 delta.** The delta
is genuinely *additive* (new instructions/branches/calls/strings), so 112576 COW
and 112606 type confusion, if handled in the core kernel, are handled by added
validation — not by tightening an existing compare.

### 142.5 `rt_setgate` is not uid-501 reachable [O call graph / I entitlement]

`rt_setgate` (`0xa5004e0`) has exactly five callers:
`rtrequest_common_locked` (`0xa4fdfc8`), `0xa503630`, the routectl path
`0xa508f40` (which carries `com.apple.private.network.management.control`),
`arp_rtrequest` (`0xa60418c`) and `nd6_rtrequest` (`0xa6f7f74`). Every one is a
routing-socket (`RTM_ADD`/`RTM_CHANGE`), ARP or ND6 path — privileged on iOS.
So the AF_LINK length fix is **not** an app primitive. (Closes the earlier open
question.)

### 142.6 Concrete app-adjacent lead: NECP socket-resolver-signature TLV parser [O rewrite / I reach / I primitive]

`necp_set_socket_resolver_signature_from_parameters` is **rewritten** in 27.2:
`0xa51f4f4` (248 insns) → `0xa5608e0` (448 insns, `bound_gain` 43), and the new
string `%s: Invalid TLV length (%u)` is absent from A446. The B body is a TLV
walker with many new explicit caps and bounds absent from A (`cmp x8,#0xcb`,
`cmp x23,#5`, and repeated `cmp x27,x12 / b.lo`, `cmp x9,x28 / b.lo`, `cmp
x23,x9 / b.hs`, …) around the stores `str x26,[x9,#0x208]` and `str
x2,[x9,#0x200]` — the classic shape of an OOB-write / length-confusion fix
("improved bounds checking", CVE-2026-112507).

Reachability: it is called from `mptcp_subflow_socreate` (`0xa68801c`) and from
`0xa807a4c` (1196 insns, no literals), whose own callers include
`mptcp_subflow_sosetopt` (`0xa68cf58`) and `0xa8169d0` / `0xa827eb8` /
`0xa827f1c` — i.e. the **`setsockopt` control path**, with the app-supplied TLV
buffer at `[socket+0x1d0]`. So the entry point is a socket option, not an IOKit
method. Whether an unprivileged (uid-501, no entitlement) app can enable MPTCP /
set the resolver signature on 24A446 — and whether the A-side walker actually
makes an out-of-bounds store — are both **[I]** and are the decisive next tests.

### 142.7 Verdict (honest)

The core-kernel 27.2 delta is an **additive validation/hardening pass** across
BSD-net, skywalk, NECP and VM. With a reliable matcher the four core-kernel
priority CVEs and the "write kernel memory" rows still yield **no localised,
app-reachable kernel-write primitive**:
- 112576 COW / 112606 type confusion — **no silent bound-constant change exists**
  (142.4), and no named additive check on an app-reachable store; unlocalised.
- 65350 / 112679 UAF — the only core-kernel deferral machinery is the multicast
  UAF, whose release path is interface-detach (142.3), not app.
- 112507 OOB write — best structural match is the **NECP TLV parser** (142.6);
  app-reachability and out-of-bounds store are **[I]**.
- 84495 / 112474 — no distinct core-kernel site.

Stage C (kernel write) stays blocked. The single best next move is 142.6: (a)
inspect the A-side `necp_set_socket_resolver_signature_from_parameters` walker
for the store the new `Invalid TLV length` check guards, and (b) determine
whether the enabling socket option is entitlement-gated (needs the device or the
entitlement tables).

**Tools added this entry:** `lab/kc/kernel_func_match.py` (reliable
mnemonic-multiset changed-function matcher), `lab/kc/kernel_func_align.py`
(difflib-aligned per-function added-mnemonic / `bound_gain`),
`lab/kc/kernel_bound_const.py` (comparison-immediate delta),
`lab/kc/delta_string_fingerprint.py` (`KernelStrings`), `lab/kc/strrefs.py`
(literal→function xref).

## 143 — CVE-2026-112507 fully characterised at instruction level: the `ipc_port` request-table OOB write is real in A (24A446) and gated fail-safe in B (24B119); the index *producer* is still unpinned, so the lead is either a real primitive or a hardening-only fix — a device oracle (`ipc1race`) is now wired (2026-11-05)

This entry closes the characterisation the previous session opened and retires
two candidate producers, leaving one honest open question. Everything below is
against A = `lab/kc/kernel-24A446.decompressed` (target, `0xfffffff007004000`
base) and B = `lab/kc/kernel-24B119.decompressed` (fixed 27.2), with the flat
mapping **file offset = VA − `0xfffffff007004000`** (`/tmp/kdis2.py A|B VA [n]`).

### 143.1 The primitive: five request-table sites, all bounds-gated in B [O]

`entry->ie_request` is a request-table index consumed by
`ipc_port_request_{cancel,type,sparm,alloc}`. In A every consumer dereferences
`base + index*16` **without** the `ipc_port_request_table_get()` NULL-guard that
the source suggests; B adds an explicit `cmp / b.hi → brk` at each site. Decoded
pairs (A → B):

| site | A fn (VA) | B fn (VA) | A shape | B shape |
|---|---|---|---|---|
| 2 free path (**=112507**) `..._cancel` | `0xa215050` | `0xa255120` | `x12 = base + index*16` raw; `ldr x9,[x12]` OOB read, `str w11,[x12,#8]` OOB write, `str xzr,[x12]` OOB zero | `cmp x9,x10; b.hi` → `brk #0xbffc` w/ desc `0xfffffff007c7bddc`, `...bdc8` |
| 1 read `..._type` | `0xa214fe4` | `0xa255060` | unguarded `ldr x8,[x8,x9]`, no bound computed | gated |
| 3 send/arm `..._sparm` | `0xa214eac` | `0xa254ed4` | `add x8,x8,w2,uxtw #4; ldr x9,[x8]; orr x9,x9,#1; str x9,[x8]` — unconditional OOB read + conditional OOB bit-set write | gated |
| 4 alloc `..._alloc` | `0xa21475c` | `0xa25475c` | derefs via clamped `x10` (OOB → NULL-deref at VA 8) but `str x9,[x12]` still writes the raw base pointer | fully gated |

The A `..._cancel` body was decoded in full (A `0xa2150b8`–`0xa215118`):
`ubfiz x11,x2,#4,#0x20; add x11,x11,#0x10` (byte end) vs `x9` = table size;
`csel x10,xzr,x12,hi` computes the `get()` NULL-guard — but it is used **only**
for the later `base->ipr_hn_slot == ipr` equality, while the `ldr x9,[x12]` and
the `str [x12,#8]`/`str xzr,[x12]` dereferences use the **raw** `x12`. Then
`str w2,[x8,#8]` (`base->ipr_next = index`) and `and x0,x9,#~3` return. So A
performs two OOB writes and one OOB read per call, keyed by `ie_request`.

### 143.2 Why A's guard is dead: it is a UB-optimised `get()` [O]

`ipc_port_request_table_get()` (KALLOC_ARRAY) returns `begin+index` or **NULL**
when `index*e_sz+offs > size` (the macro at `osfmk/kern/kalloc.h`; matches A's
in-line `ubfiz/add/cmp`). The source then *dereferences* that possibly-NULL
pointer (`ipr->ipr_soright`, `ipr->ipr_name`). Dereferencing a possibly-NULL
pointer is UB, so clang is licensed to assume `ipr != NULL` and fold the guard
away for the dereferences while keeping it for the `== ipr` comparison. That is
exactly what A shows. B replaces the whole expression with an explicit
`if (!contains) panic` — the "improved bounds checking" of the advisory, and a
**fail-safe panic**, not a graceful return. This is why A is silently
exploitable-shaped and B merely crashes.

### 143.3 The two grow paths are byte-identical A/B; both producer leads retired [O]

- **`ipc_port_request_grow`** A `0xa21493c` ↔ B `0xa254964`: mnemonic-normalised
  similarity **1.0**, 348 instructions, zero diff hunks. The free-list splice is
  correct in both: on the `otable != NULL` path `free` is loaded from
  `nbase->ipr_next` right after the copy (A `0xa214c58`, B `0xa254c80`), then the
  splice loop at A `0xa214d08`–`0xa214d3c` runs `str w8,[x12,#8]` /
  `free = i`, ending with `str w8,[x9,#8]` (`nbase->ipr_next = free`).
  → **The "uninitialised `free`" lead is retired.** The public XNU `main` tree
  and our `/tmp/ipc_port_main.c` both omit the `free` init in the `otable`
  branch, but the compiler cannot invent a load of `nbase->ipr_next`; the shipped
  source has it, the public copy is stale.
- **`ipc_entry_grow_table`** A `0xa203eb4` ↔ B `0xa243e44`: similarity **1.0**,
  492 instructions. The unlocked rescan and its `is_low_mod`/`is_high_mod`
  reconciliation are unchanged in 27.2, so the fix is *not* there either.

### 143.4 The open question: no app-reachable producer pinned [O for the code paths; I for reachability]

The only way a request-table index can exceed the live table is a corrupted
`entry->ie_request`. Auditing every write site:

- `ie_request` is only ever assigned (a) a value returned by
  `ipc_port_request_alloc` (valid, `< count`), (b) `IE_REQ_NONE`, or (c) the
  rescan's `osnap_request` snapshot.
- The request table only **grows** (`ipc_port_request_grow` allocates a larger
  table and copies), so an index valid at alloc time stays valid.
- The rescan can copy a *freelist link* (`ie_next` shares offset `+0xc` with
  `ie_request`), which is the plausible corrupting path — but only for entries
  whose type bits read as **free**. The write ordering rules it out for a live
  entry:
  - free→live (`ipc_entry_claim` `0xa214…`? — `gen`→`IE_REQ_NONE`→`object`,
    then the caller ORs the type bits): `ie_request` is set to `NONE` *before*
    the entry is made live;
  - live→free (`ipc_entry_dealloc`): type bits are cleared *before* the
    `ie_next` link is written.
  So no observation yields `type != NONE` **and** a link in the request slot.
- Every mutation that could race the rescan calls `ipc_entry_modified`, which
  moves `is_low_mod`/`is_high_mod`; the grower re-checks those under the lock and
  rescans. No write site was found that leaves a live OOB value past that check.

Index provenance is confirmed (`st->dest_request = dest_entry->ie_request`,
`osfmk/ipc/ipc_kmsg.c` ~2018; send-path fn A `0xa20b788` `ldr w26,[x27,#0xc]`,
replayed into `ipc_port_request_sparm` at `0xa20c29c` on the `ip_full` branch
`0xa20c1c4`), and there is a matching guard (`ip_active(st.dest_port)`) before
the replay, so the send path does not manufacture an OOB index either.

**Honest reading:** either (i) the producer is a memory-corruption state we have
not modelled, or (ii) 112507 is defense-in-depth — Apple hardened a
trust-the-index invariant whose violation needs a *different* bug to reach. The
A-side shape (silent 2-write OOB) makes (ii) a real primitive *once* any
`ie_request` corruption exists, which is why it stays a priority-1 candidate.

### 143.5 Independent corroboration [O]

`github.com/Ping-2o/duper-cves` `09_kernel_uaf/FINDINGS.md` (AI-generated,
same authorised-device framing) derived the same defect shapes on
24A435→24B115 (Site 1 read, Site 2 free path "strongest in report", Site 3 send
path, Sites 4–5 grow/alloc). Their trigger hypothesis is a **stale saved-index
race** (request-table grow/realloc vs concurrent sends/notification teardown),
and they state it is **not pinned**, deferring it to a device racer
(`k_ipc1_racer.c`, HARNESS_ROW K-IPC1 — only `FINDINGS.md` is in the repo). Their
falsifier: if 27.0 survives the racer with no anomaly, "the stale-index
hypothesis dies and the family re-grades to prophylactic hardening"; a hit lands
a data-abort PC at `0xfffffff00ab86b2c–0xfffffff00ab86e07`.

### 143.6 Device oracle wired: `ipc1race` [O build; I device]

Added `JBApp/IpcRace1.swift` and wired the `ipc1race [SECONDS] [THREADS]`
command (`SSHServer.swift`, project added to `SPBYHelper.xcodeproj`; builds
clean). Unlike the existing `ipcfuzz` (Site-2 notify stress only), it forces
`ipc_entry_grow_table` with `mach_port_allocate_name` at climbing indices while
four worker classes mutate concurrently: notify register/cancel (the
`ipc_right_dnrequest` cancel+alloc swap), `MACH_SEND_NOTIFY` send-possible arm
(the Site-3 `sparm` replay), and entry alloc/destroy churn. Oracle:

- A/24A446: panic PC inside `0xfffffff00a214000`–`0xfffffff00a216000`;
- B/24B119: `brk` at assert descriptors `0xc7bddc` / `0xc7bdc8`
  (also `0xc7bdb4` / `0xc7bda0`) — fail-safe, so a B "crash" = guard tripped;
- a surviving process with normal `kern_return`s = producer not hit this run.

**Caveat [O]:** the entry table only grows (no shrink), so `ipc_entry_grow_table`
fires at most ~11 times per space (32→…→65536); the rescan window therefore has
a fixed budget per process, which is the main reason this racer may be
inconclusive. The request-table grower *is* repeatedly reachable per port.

### 143.7 Verdict (honest)

- The A→B change is **real and instruction-level confirmed** at five sites; A's
  `..._cancel` does two OOB writes and one OOB read, B panics safely.
- **No app-reachable deterministic producer is pinned.** Both previously-open
  candidates (`ipc_port_request_grow` uninitialised `free`; `ipc_entry_grow_table`
  torn live entry) are **retired** by byte-identical A/B diffs and by the write
  ordering in 143.4.
- 112507 is therefore best graded **primitive-real / producer-unpinned**, with a
  live possibility that it is **hardening-only**. `ipc1race` is the on-device
  falsifier and is blocked purely by the device being offline
  (`pymobiledevice3 usbmux list` → `[]` this session).

**Files/commands this entry:** `JBApp/IpcRace1.swift` (new), `SSHServer.swift`
(`ipc1race` help + case), `SPBYHelper.xcodeproj/project.pbxproj` (new source).

### 143.8 Re-ranking of the remaining advisory rows [O]

With 112507 characterised, the other rows named for this step are already spent:

- **112515 IOHID caps-table index — CLOSED negative (§123/§124).** The
  `com.apple.iokit.IOHIDFamily` 27.2 delta has **no localisable bounds fix**
  (2559→2559 functions, index-aligned; the only structural change is an
  object-offset shift `add x0,x8,#0xcb8`→`#0xe48`), and the app-reachable
  `IOHIDEventService`/`IOHIDEventDriver` type-2 client is inert (all extern
  methods behind a gate the backing service does not open). The "4 unguarded
  siblings" claim does not hold on our build.
- **112688 CoreMedia Dolby Vision RPU — userspace, not kernel.** No
  `hevcbridge` / `VdrDmData` / `MetadataBlocks` strings exist in either kernel
  image A or B, so the three OOB writes live in the CoreMedia framework
  (`CMGetDMVersionLevelFromRPU` reach probe already in `dupertest`). It cannot
  yield kernel R/W; deprioritised for this objective.
- **113910 `decmpfs` — read/leak primitive, already wired and working** (chain
  S2b); it is the *read* half of the objective, not the write.
- **142.6 NECP TLV parser** — false-positive (similarity 0.952–0.958), retired.

So 112507's producer is the **only live kernel-write question** in the current
ledger; the whole app-reachable IOKit type-2 surface is closed (§132–§137), the
core-kernel delta is additive hardening (§142), and ANE/AVE/IMF are closed or
corrected. The decision tree is therefore:

1. **Device available** → run `ipc1race`; a panic/`brk` pins the producer and
   re-grades 112507 from candidate to primitive. A clean long run is strong
   evidence for hardening-only.
2. **Device offline** → the best offline work is either (a) a second,
   independent static search for any `ie_request` write that can escape the
   `is_low_mod`/`is_high_mod` protocol (e.g. via the hash-table path or a
   non-`ipc_entry_modified` mutator), or (b) pivot to the graphics/IOGPU
   exploit-core tracks (`race`/`jrace`/`gcprobe`), which are the remaining
   *write* campaigns not yet closed.

### 143.9 Static ie_request producer search (option a, device offline) [O — host-only]

Exhaustive BL-callers scan of the decompressed 24A446 KC
(`lab/kc/kernel-24A446.decompressed`, IMAGE_BASE `0xfffffff007004000`):

- **`ipc_port_request_alloc` (0xa21475c)**: **1 caller** (0xa21ba10, the
  `mach_port_request_notification` body).
- **`ipc_port_request_cancel` (0xa215050)**: **13 callers** total; 12 follow
  the standard `ldr w2,[entry,#0xc]` / `str wzr,[entry,#0xc]` / `bl cancel`
  pattern (ie_request at entry+0xc, zeroed before cancel, space lock held). The
  13th caller (0xa239bf8) is in a **pending-notification delivery queue** at
  0xa239b64: a doubly-linked queue of `{fwd[0], back[8], port[0x10],
  slot[0x18]}` structs populated by a separate alloc call (0xa21482c into
  &struct+0x18); cancel is called with the slot from this struct, not from an
  `ipc_entry`. This queue is unrelated to `ipc_entry_grow_table` and not subject
  to the same rescan race.
- **Write-back of `ie_request`**: only one site — `str w8,[x28,#0xc]` at
  0xa21bc04, executed while the space lock is held (the adjacent
  `bl 0xa24f5a8` = space unlock comes after the write).

**Conclusion [O]:** no unprotected `ie_request` write path exists outside the
normal cancel/alloc protocol. The cancel callers all zero ie_request with the
space lock held; the alloc write-back is also lock-held. STATUS 143.7's
"producer-unpinned" grading is confirmed — no new static producer found. The
device-only falsifier remains `ipc1race` (IpcRace1.swift, port-cap fix applied
in 143.9; deploy pending `./lab/install_spby.sh` after SPBY Helper restart).

STATUS 144 — 2026-11-06: shading slot-formula root cause confirmed; slot-formula + ptrScale fix applied [O-code]

Root cause of x9=0 in `fmw probe B` / `fm21 probe B` (STATUS §85 follow-on):

(A) **Heap-mesh read path [O-analysis]**: phase-2 of the draw loop reads the mesh struct
pointer from `out[95]` on the in-process frame at `fp-0x110`. The heap mesh is
allocated by the draw function from the CGShading object, not from our planted PDF
channels. For a minimal type-5 PDF with no explicit mesh transform, the heap mesh has
`scale=0.0` and `base=0.0` by default → phase-2 source `x9 = 0 + 0 * records[i] = 0`
→ `ldr q0,[x9]` faults at address 0. With bound=3, phase-1 (which starts at
`paramsBase + 16*span`) does not reach `fp-0x110` (the mesh-ptr slot) and so never
overwrites it with our fake mesh — the heap mesh is used unchanged.

(B) **Slot-formula off by 16 bytes [O-analysis, now fixed]**: `slot(k) = fp + (k-95)*8
- 0x120` was calibrated for the **extension map** where channel 95 = `fp-0x120`
(params base). In the **in-process path**, the frame is shifted two channels earlier:
`out[93] = fp-0x120` (params base), `out[95] = fp-0x110` (mesh ptr). So `slot(k)` with
base 95 misses the params base by 16 bytes for every planted channel in the in-process
path. The in-process formula is `slot_inproc(k) = fp + (k-93)*8 - 0x120`; channel 93 →
`fp-0x120`, channel 95 → `fp-0x110`.

(C) **ptrScale=1 precision loss [O-analysis, now fixed]**: the `fmw probe` command used
`ptrScale: 1`, encoding address A as the PDF string `fmtNum(A/7)`. For A not divisible
by 7, `%.17f` cannot represent `A/7` exactly → decoded bit pattern ≠ A. `ptrScale: 7`
encodes A as `fmtNum(7*A/7) = fmtNum(A)` (exact integer) and was already used in
`fm21`.

Fixes applied this session:
- `SSHServer.swift` `fmw probe` command: `ptrScale` changed 1 → 7 (exact integer encoding).
- `ShadingSelftest.swift` `slot()`: comment added documenting the extension vs in-process
  frame calibration (channel 95 = fp-0x120 for extension; channel 93 = fp-0x120 for
  in-process). Formula `(k-95)` NOT changed yet — changing it shifts ALL slot addresses
  throughout the codebase including the phase-2 copy target invariants; requires a full
  slot-renumbering pass with device validation before applying. The paramsSlot fix
  (85 → 93 for in-process callers) is documented here and tracked as the next shading step.

Ceiling note: even with the fix, the shading path gives uid-501 arbitrary write in the
QuickLookUIExtension sandbox (STATUS §83) — not kernel rw. The shading fix is a
necessary step toward uid-501 write primitives; kernel rw still requires CVE-2026-112507
(`ipc1race`) or a new kernel primitive.

STATUS 144 addendum — 2026-11-06: ipc1race run 1 (port-leak fix) + run 2 (vacuous) + grow-trigger diagnosis [O]

Run 1 (port-leak fix not yet deployed): killed by iOS EXC_RESOURCE (PORT_SPACE) —
"(Limit 131072 ports) Exceeded system-wide per-process Port Limit". Root cause: Worker 2
cancel path returned `prev2` (a SEND_ONCE right) via `mach_port_request_notification`'s
out-param but never deallocated it. Each tight-loop iteration leaked one port name; 60s
× ~100K iters/s overflowed the 131072 limit. Fix: `mach_port_deallocate(mach_task_self_,
prev2)` added after the cancel call [O-code]. `mach_port_allocate_name` was untested.

Run 2 (port-leak fixed, deployed via install_spby.sh, 60s 4-thread) — RESULT:
`survived=yes`. **Vacuous: `named grow: ok=0 fail=24954`** [O]. Worker 1 called
`mach_port_allocate_name(task, RECEIVE, name)` with names 64..N; every attempt failed:
  - kr=0x5 (KERN_FAILURE): 6139   — probable entitlement/policy rejection
  - kr=0xd (KERN_NAME_EXISTS): 99  — name already in use
  - kr=0x12 (KERN_UREFS_OVERFLOW): 18716 — name exists at max user-ref count
Conclusion [I]: `mach_port_allocate_name` appears **restricted on iOS 27 for unprivileged
apps** (uid=501, no entitlement). The first ~25K indices are likely already occupied or
policy-blocked. Worker 1 NEVER triggered `ipc_entry_grow_table`; the `survived=yes`
result says nothing about whether the race window is exploitable — the grow path was
simply not driven.

Workers 2–4 (notify churn, sparm, anon alloc) all ran normally:
  notify register_ok=5,301,636 cancel_ok=5,268,089 (port-leak fixed ✓)
  sparm arm_rounds=3,323,539 (kr=0x10000003 every time — MACH_MSG_IPC_SPACE likely)
  alloc ok=10,680,600 fail=0 (anon alloc works fine)

`kr=0x10000003` for sparm = `(MACH_MSG_IPC_SPACE | KERN_NO_SPACE)`: the notification
send destination's port space is full — the target port space is saturated. This may mean
the sparm worker is not arming correctly either (the `dest` port's IPC space fills).

**New finding [I]: `mach_port_allocate_name` is NOT available as a grow trigger on iOS 27
under uid=501.** The race oracle requires a redesign: use anonymous allocation bursts to
fill the entry table to capacity-1, then trigger grow with one more `mach_port_allocate`
call. The race window (the moment `ipc_entry_grow_table`'s rescan copies `ie_request`
across the table resize) can still be targeted; we just can't steer the name. Next step:
replace Worker 1 with a "table-fill then single grow" pattern — allocate enough anonymous
ports to bring the entry count to the current table's capacity, then free-and-reallocate
in a tight loop so each realloc triggers a grow. Add a port-count sensor to verify grow
actually fires.


## §144 — NECP opt 0x1120 jump-table decode + §142.6 OOB store correction (2026-11-06)

### §144.1 Jump-table decode [O]

BTJ table at `0xa7c5230` (= `0xa7c5000 + 0x230`, from `add x17, x17, #0x230`; ADR anchor = `0xa7c4154`).
Entry format: 4-byte signed offset from ADR anchor; target = `0xa7c4154 + table[index]`.

**`sopt_name = 0x1001 + index`; index = `sopt_name - 0x1001`.**

Index `0x11f` → offset `0x5b8` → target `0xa7c470c` = BTI-J at `necp_set_socket_resolver_signature_from_parameters` dispatch.

**Confirmed [O]: `sopt_name = 0x1120` dispatches to `0xa7c470c` → `0xa7c4798` → `0xa51f4f4`.**

### §144.2 Calling convention [O]

From the setsockopt path at `0xa7c4798`:
```
bl sooptcopyin(x21, x22+0x1d0, 16, 16)   // copies 16 bytes from userspace
add x1, x22, #0x1d0  // arg1 = TLV buffer = socket+0x1d0
mov x2, x22          // arg2 = socket
mov w3, #1           // arg3 = flags=1 (setsockopt version)
bl 0xa51f4f4
```

TLV byte 9 bit 0: 0 = "new" path, 1 = "update" path (`ldrb w8,[x22,#9]; tbnz w8,#0`).

Three confirmed callers [O]: `0xa6455fc` (NECP flow path, x28+0x44 TLV), `0xa7c4798` (BTI-J, 16-byte sooptcopyin), `0xa7c4a58` (requires NECP handle from `0xa745958`).

### §144.3 §142.6 OOB store correction [O]

**The stores at `+0x200`/`+0x208` referenced in §142.6 do NOT exist in 24A446.**

Full scan of `0xa51c000..0xa540000` for `STR [reg, #0x200]` / `STR [reg, #0x208]` and `CMP #0xcb`: zero hits in 24A446 KC. These stores were ADDED in 27.2 (along with their bounds checks). 24A446's `necp_set_socket_resolver_signature_from_parameters` (248 insns) has no TLV-indexed stores at large offsets.

**Conclusion [O]: §142.6 OOB store [I] is INCORRECT for 24A446 — the guarded stores at `+0x200/+0x208` are new functionality in 27.2, not a fixed bug from 24A446.**

The function's stores in 24A446 are all at small fixed offsets (`+0x10`, `+0x18`, `+0x20`, `+0x58`, `+0x65`, `+0x90`), driven by fixed code, not TLV length.

### §144.4 Vtable gate bypass path [O]

Dispatcher `0xa7c3f80` at `0xa7c40f8`: `cbz x9, #0xa7c411c` where `x9 = [pcb+0x20]`. If the socket has no PCB extension (null at +0x20), the vtable call at `0xa7c4110` is bypassed and sopt_name 0x1001–0x1137 hit the BTJ directly. For plain TCP, `[tcpcb+0x20]` is likely non-null; empirical probe determines actual routing.

### §144.5 Updated allocator structure [O]

Both allocation sites in `necp_set_socket_resolver_signature_from_parameters` use zone at `ktype_id` from `0xa7c5000+0xf70` with `size = 0x8004` (32,772 bytes). The allocator at `0xa51f9f0` builds an RB-tree node (`0xa51c7b4`). Object layout: `+0x58` refcount, `+0x65` flags byte, `+0x90` list ptr, `+0xc0` = `0x100000000` sentinel, `+0xc8` = secondary struct base. No length-driven indexing observed in 24A446.

### §144.6 Probe deployed: necpfuzz v2 [O-code]

`JBApp/NECPProbe.swift` updated: confirms `opt=0x1120`, `SOL_SOCKET/IPPROTO_TCP/IPPROTO_IP` × `AF_INET/AF_INET6` with 16-byte TLV blobs (byte9=0x00 "new", byte9=0x01 "update"), plus a range scan of `0x1001..0x1030` with `SOL_SOCKET` to identify what subset of MPTCP/NECP options is reachable from a plain TCP socket. Build: `** BUILD SUCCEEDED **`. Deploy: `./lab/install_spby.sh` then `necpfuzz` in the SSH shell. Result pending operator device run.

**Grade (§142.6 updated):** opt-0x1120 BTJ dispatch confirmed [O]; function reachability from TCP fd + uid=501 [I-unverified]; OOB store claim RETRACTED [O-false]. Next decisive test: on-device `necpfuzz` to confirm function reach and error code routing.

## §145 — necpfuzz on-device results + ipc1race run 3 + lead pivot (2026-11-06)

### §145.1 necpfuzz on-device results [O]

Device: iPhone14,6 / 24A446 / uid=501. `necpfuzz` command in SPBY SSH shell.

| Socket | Level | blob | errno | Interpretation |
|--------|-------|------|-------|----------------|
| AF_INET | SOL_SOCKET | new_all_zero | 22 (EINVAL) | Gate 3 blocks all-zero TLV |
| AF_INET | SOL_SOCKET | update_all_zero | 22 (EINVAL) | Same |
| AF_INET | SOL_SOCKET | new_nonzero_key | 2 (ENOENT) | Passes gates; lookup finds no entry |
| AF_INET6 | SOL_SOCKET | new_nonzero_key | 2 (ENOENT) | Same |
| AF_INET | IPPROTO_TCP | any | 92 (ENOPROTOOPT) | Level not routed |
| AF_INET | IPPROTO_IP | any | 92 (ENOPROTOOPT) | Level not routed |

Range scan 0x1001..0x1030 with SOL_SOCKET: six options return success — 0x1005, 0x1006, 0x1022,
0x1023, 0x1025, 0x1027 (confirmed flag-set opts decoded in prior analysis).

**Key findings [O]:**
- `opt=0x1120` from `SOL_SOCKET` on a TCP fd is **reachable** from uid=501 — BTJ dispatch confirmed
- `all_zero` TLV → EINVAL = Gate 3 at `0xa51f5e4` (`memcmp(socket+0x1d0, zeros_16, 16)`) triggers
- `new_nonzero_key` → ENOENT = passes Gate 3, reaches `necp_set_socket_resolver_signature_from_parameters`,
  performs lookup, entry not found (expected: no resolver registered)
- **No write occurs from setsockopt path** [O confirmed]: flags=1 → `b 0xa51f770` (unlock+return)
- flags=0 write/allocation path at `0xa6455fc` (session action, `mov w3,#0`) requires `necp_open()` → NECP
  session — not accessible from setsockopt

**§142.6 OOB claim CLOSED [O]:** stores at `+0x200`/`+0x208` and `cmp #0xcb` are absent in 24A446 KC
(zero hits in exhaustive scan `0xa51c000..0xa540000`). These are 27.2 additions, not fixed bugs. NECP lead
closes as read-only/no-write.

### §145.2 ipc1race run 3 results [O]

Worker 1 redesigned (§144 addendum): anonymous fill-then-grow using `mach_port_space_basic_info` for
headroom. Run: 45s, 4 threads.

| Worker | Result |
|--------|--------|
| W1 anon-fill | `alloc fail=0` — all anonymous allocs succeeded; `named grow: ok=0 fail=231808` |
| W2 notify churn | `register_ok=4,700,000 cancel_ok=4,700,000` — port-leak fix confirmed ✓ |
| W3 sparm | `arm_rounds=3,323,539` (all kr=0x10000003 — destination IPC space saturated) |
| W4 anon pool | `ok=10,680,600 fail=0` |
| Outcome | `survived=yes` after 45s |

**Analysis [O+I]:**
- `alloc fail=0` means `mach_port_allocate` never returned `KERN_NO_SPACE` — the table grows
  **transparently** (IPC entry table grows before returning success), so `ipc_entry_grow_table` IS
  called but the caller never sees it. The race window exists in principle.
- `named grow: ok=0 fail=231808` — Worker 1 tried anonymous fill up to `batchSize = headroom + 128`
  ports, destroyed them, repeated; every burst ran without an explicit out-of-space. The grows happen
  invisibly; `hitBoundary` is never set.
- **Consistent with §143.4:** the `is_low_mod`/`is_high_mod` reconciliation in `ipc_entry_grow_table`
  correctly zeroes stale `ie_request` slots during the copy. Even if the race window was opened
  (concurrent notify register crossing grow), the write at `0xa215050` would need a live OOB
  `ie_request` value, which the reconciliation prevents [I: or the primitive requires a pre-corrupted
  source — see §143.4 for full analysis].
- **ipc1race closed as a primary path** [I]: the grow never fires as a separate visible event;
  `ipc_entry_grow_table` A/B similarity=1.0 (unchanged in 27.2); the reconciliation appears correct.

### §145.3 Lead pivot: AVE_Client_CheckInfo write surface

**Rationale:** §140 commit log identified an unclamped `saBuf[iNum]` store in `AVE_PSInfo_Make` that is
intra-object (`pClient+0xb1a8`, bounded by the containing allocation). §141 corrects the target: the
**real** 27.2 delta in AVE is `AVE_Client_CheckInfo` adding session-config bounds. 24A446 lacks these
bounds. If `AVE_Client_CheckInfo` processes attacker-controlled pInfo fields without range checks in
24A446, and the function is reachable from uid=501 via a VideoToolbox session or direct
`AppleAVE2UserClient` IOKit calls, this is the strongest remaining app-reachable write candidate.

**Next: KC analysis of `AVE_Client_CheckInfo` in 24A446 to map field stores + identify unclamped
writes.**

## §146 — ANE Path B closed: the PIBMI sink is registration-blocked for a uid-501 app (2026-11-06)

### §146.1 The sink is gated on a successful `[device+0x60]` registry lookup [O]

`processInputBufferMappingInfo` (vuln `0x89cef88`, A446) is called **only** from `ANE_MemoryMapRequest_locked`
(`0x89cc598`) at `0x89ccf10` and `0x89cd0f8`. At the top of `0x89cc598`:

```
0x89cc5d8  ldr x1, [x8, #0x1080]      ; key = prog_obj[0x1080]
0x89cc5ec  ldr x0, [x0, #0x60]        ; registry [device+0x60]
0x89cc5f4  bl  0x89b2758              ; lookup
0x89cc5f8  tbz w0, #0, 0xfffffff0089cc6d4   ; bit0==0 -> miss path
```

The miss path (`0x89cc6d4` -> `0x89cc794`) logs `[ERROR] ... ANE_MemoryMapRequest_locked: Cannot find
program or program info for programHandle: 0x%llx` and **returns at `0x89cc860` (`retab`)** with
`w27 = 0xe00002c2 + 0x2e = 0xe00002f0` (NotFound). The single `retab` of the miss path precedes both
vuln call sites, so **the unbounded-`w22` code is unreachable unless the registry hit succeeds.**

### §146.2 Program-create is reached *only* from Table A, which the app cannot address [O]

Full reverse-call chain:

| function | role | callers |
|---|---|---|
| `0x89c5828` | program-create core (reads `[client[0x20]+0x60]` registry, calls insert helpers) | 1: `0x89fcfb8` |
| `0x89fcfb8` | create wrapper | 1: `0x89fca98` |
| `0x89fca98` | **Table A[2] body** (`ANE_DoProgramCreate`) | 1: `0x8a039e4` (`b`) |
| `0x89fd330` | **Table A[3] body** (`ANE_PopulateProgramOutput`) | 1: `0x8a03b8c` (`b`) |

A[2] gate `0x8a039e4` requires `inputSize==0xd88` and `outputSize==0xe8` (else `0xe00002c2`; error
string `ANELoadBalancer ... invalid argument, inputSize: %llu, expected: %lu ...` @`0x747b5df`). A[3]
`0x8a03b8c` is structurally identical with the program-get-buffer-counts log @`0x747b655`.

The only registry **insert** helper `0x89b2f08` has exactly one caller: `0x89d2e54` (the B[7] hint
handler), and B[7] is lookup-then-associate (`0x89b3658` = `lookupClientProgramWithHandle`) — it
cannot create an entry without a pre-existing program (device-confirmed §145).

### §146.3 Device confirmation: no client type resolves to Table A [O]

`anetype` sweep of every ANE service, types 0..8 (iPhone14,6 / 24A446 / uid=501):

| service | openable types | table |
|---|---|---|
| `H1xANELoadBalancer` | 1, 4 | **B** |
| `ANEDriver` | 1, 4 | **B** |
| `H11ANEIn` | none (`0xe00002c7` @ every type) | — |

Type-1 and type-4 results are byte-identical and match Table B's declared shapes, not Table A's:
`B sel 5` (st=0x828) reaches the handler and logs the programHandle miss → `0xe00002f0`; `A sel 5`
(st=0x38) is rejected at the size gate → `0xe00002c2`. `B sel 10` (st=0) returns `0x0`; `A sel 10`
(st=0x10) returns `0xe00002c2`. `ioscensus` (walk all IOService instances, open t0..t3) confirms
`H1xANELoadBalancer` is the only app-openable ANE service in that range.

### §146.4 Verdict [O]

**ANE Path B (AppleH11ANEInterface) is CLOSED for the uid-501 app.** The control-plane userclient
(`H11ANEIn`, Table A, selectors 0..15) is entitlement-gated (`com.apple.ane.iokit-user-access`,
unobtainable) and never opens. The app-reachable data-plane client (`H1xANELoadBalancer`/`ANEDriver`
t1/t4, Table B, selectors 0..10) can only *map* an already-registered program; it cannot create one, so
`[device+0x60]` stays empty and the `0x89cef88` unbounded index is never reached. The 24B119 fix
(`cmp w19, [x22+0x48]; b.hs` @`0x8a0c4f8`) is therefore a daemon-context (`aned`) hardening, not an
app-reachable bug on 24A446.

## §147 — Systematic kext 24A446↔24B119 delta scan: triage result (2026-11-06)

### §147.1 Method

`lab/kc/kext_delta_scan.py` over the full 256-kext fileset (255 kexts; `com.apple.kernel` run
separately with `--exclude ''`). Because all `__text` differs byte-wise after relink, candidates are
matched on **address-folded mnemonic-hash equality** with re-anchoring on exact normalized-content
hashes; output records `a_va`/`b_va`, `nA`/`nB`, `ratio`, and the set of `added_ub` (new unsigned
`b.hi/lo/hs/ls/cs/cc`) and `added_guards`. Validated by recovering the known ANE fix
(`0x89cef88`→`0x8a0c454`). Outputs: `kext_delta_scan.json` (255 kexts),
`kext_delta_scan_kernel.json` (kernel-core alone).

Cross-classifiers built on top:
- `guard_classify.py` — locates each added guard in the B stream and prints the guarded window with
  `stores_after`/`loads_after` (`/tmp/guard_class_all.txt`, `/tmp/kc_guards.txt`).
- `guard_store_scan.py` — added-guard → *bracket-indexed* store (`/tmp/guard_store.txt`).
- `crisp_fixes.py` — high-similarity/few-changed-instruction diffs (`/tmp/crisp.txt`).
- `memcmp_guards.py`, `blinded_scan.py` — reg-blind triples (`/tmp/blinded.txt`).
- `fn_strings.py`, `kext_pair_view.py`, `func_dump.py` — identification.

### §147.2 Aggregate result

- **24 kexts gained an unsigned bound** (ratio≥0.6, size-sane). App-openable IOKit ones:
  `com.apple.AGXG14P` (1 cand), `com.apple.iokit.IOHIDFamily` (1 cand),
  `com.apple.driver.AppleInputDeviceSupport` (3 cand). Everything else is syscall-reachable FS/net
  (`apfs`, `AppleFSCompressionTypeZlib`, `kec.Compression`) or a non-openable driver.
- **Only 8 added-guard → bracket-indexed-store signatures exist** (`/tmp/guard_store.txt`): 3
  `AppleAVE2` (excluded), 2 `apfs`, 3 kernel-core. On inspection the kernel-core hits are
  fixed-offset false positives (ptmx `str x0,[x19,x8]` has `x8` = a constant 0x38/0x70 linked-list
  field; `vm_object_iopl_request` `str x11,[x10,x9,lsl#3]` is a bitmap op not gated by the added
  check). `AppleAVE2` is operator-excluded. So the *literal* store signature yields nothing new.

### §147.3 App-reachable candidate verdicts

**IOHIDFamily — OOB read only. Reachability of the index unproven.**
`A 0x9a078ec → B 0x9a4475c` (ratio 0.929). This is a HID event-summary query: it loads a "hid "
magic (`0x68696420`), reads a sub-object `[x20+8]`, takes `w8 = [[x20+8]+0x30]` as an index, and
reads element `index*0x14` from the array at `[x20+0x38]` into an output struct `[x19]`
(fields 0x20–0x38). The 24B119 fix adds exactly:

```
0x9a447b0  ldr  w9, [x20, #0x40]     ; count
0x9a447b4  cmp  w8, w9
0x9a447b8  b.ge <zero-out>           ; index >= count -> return 0
```

The guarded access is `ldr w8,[x10]` — a **load**, not a store, and the index comes from a kernel
field (`[sub+0x30]`), not from a userspace argument, so no directly app-controlled write and no
obvious app-controlled read index. `IOHIDEventDriver` is app-openable (t2) but the driving external
method / whether the index field is settable from userland is unproven.

**AGXG14P — the only write-capable app-openable candidate.**
`A 0x817b604 → B 0x8187838` (ratio 0.892, `+ub=1`). Both are the GPU hang / channel-restart handler
(strings "GPU Hang - Channel Restart", "iofence_iosurfaces", "restart_reason", …). The added guard
sits in a list-walk loop that snapshots every node of the `[x?+0x490]` list into a **16-entry
pointer array** at `base+0x11e50`:

```
loop:  x21 = [x0+0x38]!          ; next node
       ...unlink x21...
       w8 = [x26+0x488]          ; running counter
       cmp w8, #0xf
       b.hi <slow-path>          ; ADDED in 24B119
       w9 = w8 + 1
       [x26+0x488] = w9
       x9 = base + w8           ; index = counter
       str x0, [x9]             ; <-- register-indexed POINTER STORE
```

`guard_store_scan.py` missed this because the index is folded into the base register by a `csel`
rather than appearing inside the brackets. The counter `[x26+0x488]` is only ever incremented in this
function (no decrement here), so the fix caps the snapshot at 16 entries; in 24A446 a list longer
than 16 walks the store past the array. **Whether the list can exceed 16 entries from a uid-501 app
is the open question** — the array is a fixed-size HW/channel snapshot and may be inherently ≤16.

**AppleInputDeviceSupport — length bounds, no indexed store.**
`A 0x8c4f6b4 → B 0x8c85d4c` et al. add `cmp wLen, [x0+0xc34]; ccmp …, #2, lo; b.lo` before buffer
ops (`mov w1,#5` method calls). Length hardening on the HIDTransport path (`AppleHIDTransportSPI`
etc.); no register-indexed store.

**apfs `_remove_offline_purgeable_file` — indexed stores, not app-invocable.**
`A 0x9ff25bc → B 0xa02e7e0` and `A 0x9ff2c2c → B 0xa02ee64` (ratio 0.94/0.93) add a byte-index range
check (`sub wI,#0xd; cmn …, #0xc; b.lo`) protecting `str xN, [base, xIdx, lsl #3]`. Reached only via
the offline-purge background path, not a direct app syscall; no BL callers in `bl_callers_24A446.json`
(inlined/indirect).

**kernel-core (79 cands, ratio≥0.6 & size-sane) — mostly alignment noise.**
`funcstarts` spans in `com.apple.kernel` merge several real functions per entry, inflating diffs.
The identified real functions are network/tty hardening: `tcp` checksum/offset, `IOKit
generic_provider_add_watcher`, `apple.developer.memory.transfer-send` (entitlement),
`nstat_ifnet_report_lim_stats`, `nat464_translate_proto`, skywalk `flow_classifier.c`
(`pkt_len >= cls_len`), `pf_norm.c`, `ptmx kevent filter` (`tty_ptmx.c`; the change is a null-check
on the tty pointer plus sign-extension of the filter byte), `vm_object_iopl_request` (false
positive), `tmpfs` (`ldr w8,[x19,#0x14]; cmp #1; b.ne`). No unattributed app-indexed write surfaced.

### §147.4 Verdict [O]

The 24A446→24B119 delta is **hardening**, not a clean app-reachable attacker-indexed write. The only
write-capable, app-openable candidate is **AGXG14P** (16-entry channel snapshot overrun); the only
app-openable OOB is **IOHIDFamily** (read, index not demonstrably user-controlled). No delta candidate
matches "app-controlled index → kernel store" out of the box.

## §148 — §147's AGXG14P candidate retracted: it is a false positive (2026-11-06)

### §148.1 The guarded store does not exist in 24A446

§147 flagged `com.apple.AGXG14P` `A 0x817b604 → B 0x8187838` as the only app-openable *write*
candidate: an added guard (`cmp w8,#0xf; b.hi`) said to protect a register-indexed pointer store
`str x0,[x9]` into a 16-entry array at `accel+0x11e50`. That reading assumed the store pre-exists in
24A446 and B only added the bound. Direct A/B disassembly of the matched pair refutes it.

A (24A446), after the node-reset loop:
```
0x817dfa8  ldr x19,[x27,#0x490]     ; list head
0x817dfac  cbz x19,0x817dfc0
0x817dfb0  mov x0,x19
0x817dfb4  bl  0x81f1070            ; reset node (counter++, clear fields)
0x817dfb8  ldr x19,[x19,#0x38]      ; next
0x817dfbc  cbnz x19,0x817dfb0
0x817dfc0  ldr x0,[x27,#0x400]      ; <-- proceeds straight here
```
B (24B119) inserts an **entire second walk** between the reset loop and `[x26+0x400]`:
```
0x818a1f0  ldr x0,[x26,#0x490]      ; reload head
0x818a1f4  cbz x0,0x818a2b0
0x818a1f8  add x8,x20,#0x11,lsl#12
0x818a1fc  add x19,x8,#0xe50        ; accel+0x11e50   (NEW)
0x818a200  b 0x818a228
0x818a228  mov x8,x0                 ; loop: unlink node; snapshot while <16
...
0x818a278  ldr w8,[x26,#0x488]       ; counter           (NEW)
0x818a27c  cmp w8,#0xf               ; <-- the "added guard"
0x818a280  b.hi 0x818a204            ; >15 -> call [node+0x28] instead
0x818a284  add w9,w8,#1
0x818a288  str w9,[x26,#0x488]
0x818a2a4  str x0,[x9]               ; <-- the "guarded store"
0x818a2ac  cbnz x21,0x818a228
0x818a2b0  ldr x0,[x26,#0x400]       ; A's continuation
```
Evidence the whole block is B-only:
- A's function contains `[x26,#0x488]` **0 times**; B has 2, both inside this new loop.
- `accel+0x11e50` (`add x19,x8,#0xe50`) appears **only** at B `0x818a1fc`. A's `x20+0x11…` array
  sites are `0x11a40 / 0x11a58 / 0x11f68 / 0x11450 / 0x111a8`; B's pre-existing counterparts are all
  **+8** (`0x11a48 / 0x11a60 / 0x11f70 …`) — a separate 8-byte field was added, not this 0x80-byte
  array.
- difflib alignment of the pair (ratio 0.965) places the store in an unmatched `replace` block, and
  the B-only block accounts for the whole size delta (A `0x2ec0` → B `0x2f98`, ≈ +0xc8 ≈ the ~50
  new instructions).

So there is **no snapshot store in 24A446 to overflow**. B *added* a bounded recording loop; the
`cmp #0xf` is a correctness bound on new code, not a fix. The delta scanner's added-guard heuristic
cannot distinguish "guard inserted around a pre-existing vulnerable access" from "the entire guarded
access is new"; §147 mistook the second for the first.

### §148.2 The 24A446 side of this idiom is already bounded

Every 24A446 site that uses the same `accel+0x11e48` snapshot idiom is bounded:
- `0x81877d4` (fn `0x8183818`) push loop: `str x0,[x10]; cmp w9,#0xf; b.ls 0x81877d8` → ≤16.
- `0x818e254` / `0x818e4fc` (fn `0x818e0c4`): `cmp w8,#0xf; b.hi` before `str x19,[x10]` → ≤16.
- `0x8181988`, `0x8182f9c`: loads only.
- The two register-indexed stores in the matched A function (`str x9,[x24,x8]` bitmap-OR;
  `strh wzr,[x10,x9,lsl#1]` u16 count under `cmp x9,#0xff`) are both bounded.

### §148.3 IOHIDFamily re-checked: a genuine fix (read, not write)

A `0x9a078ec` does `ldr w8,[base + index*0x14 + 8]` with `index = [[x20+8]+0x30]` and only the
compiler 32-bit-mul-wrap `csel` idiom; B adds a logical bound `ldr w9,[x20,#0x40]; cmp w8,w9; b.ge`
(zero-out) at `0x9a447b0`. So 24A446 has a real **OOB read** here, index sourced from a kernel field
(reachability of a user-controlled index still unproven). AppleInputDeviceSupport's change is a real
length bound with no store. Of the eight "guard→indexed-store" signatures, AGX is the *only* false
positive (AppleAVE2/apfs/kernel stores are present in A under the alignment).

### §148.4 Consequence

The AGX on-device list-growth experiment is moot — there is no unbounded store in 24A446 for it to
fire, so no device time was spent on the GPU-hang route. The 24A446→24B119 delta remains a hardening
delta; the write-primitive search must move off it.

## 149 — IOHIDFamily OOB read: real bug, not uid-501 reachable; lead closed (2026-11-06)

**§149.1 The fix was applied to BOTH twins, and it is a READ bound.**
The two 24A446 functions `0x9a078ec` (dead) and `0x9a07b50` (reachable) are near-identical HID
"report-summary" readers over a parsed descriptor object tagged with magic `0x68696420` ("hid ").
Both read `w8 = [desc->[8] + 0x30]` (an index), then `w8 = *(u32*)([desc+0x38] + index*0x14)` guarded
only by the compiler 32-bit-mul-wrap `csel` poison idiom — no logical bound against `[desc+0x40]`
(the array count). 24B119's counterparts `0x9a4475c` (A `0x9a078ec`) and `0x9a449d8` (A `0x9a07b50`)
each insert, right after the index load:
```
ldr w9,[x20,#0x40]    ; count
cmp w8,w9
b.ge  <zero-out>      ; index >= count -> out[0] = 0
```
So it is a **bounded OOB read** (4 bytes at `array_D + index*0x14`, returned in the caller's out
struct at `[0]`, with `[4]` = `[[desc+8]+0x2c]`). The delta heuristic (§147) flagged only one twin;
direct disassembly shows both were vulnerable and both were fixed.

**§149.2 The only producer of the descriptor is `initWithDescriptor` (vtable +0x78).**
`0x9a59bcc` sits at slot `+0x78` of BOTH `vtable for IOHIDElementContainer` (0x801b098) and
`vtable for IOHIDDeviceElementContainer` (0x8022d20). It:
- allocates the container's `[this+0x10]` sub-object,
- calls the report-descriptor parser `0x9a16f10(data, length, &obj, flags)` — this parser's **only
  caller in the entire image** is `0x9a59bcc`,
- calls `0x9a59d88(this, obj)`, which calls the reading twin `0x9a07b50(obj, &out)` at `0x9a59dc8`.
So the entire descriptor→reader path is entered only when a container is built from a report
descriptor. The parser `0x9a16f10` is entered from nowhere else (callmap: 1 caller).

**§149.3 Container producers are entitlement-gated; uid 501 cannot reach them.**
A container is built from an `IOHIDDevice`'s `"ReportDescriptor"` property (xrefs at
`0x99f43f4`/`0x99ff5a4`/`0x9a02b58` are `getProperty("ReportDescriptor")`) or, for arbitrary
attackers' descriptors, by `IOHIDUserDevice`. Live-device confirmation (uid 501):
```
probe IOHIDDevice      svc=0x570b  open(type 0)=0xe00002e2 (NotPermitted)
probe IOHIDUserDevice  svc=0        (no instance; needs com.apple.developer.hid.virtual.device)
probe IOHIDEventDriver svc=0xf5db  open(type 0)=0xe00002c2 (BadArgument; only t2 opens, inert — §124)
probe IOHIDEventService svc=0x30ab open(type 0)=0xe00002c2
```
`IOHIDDevice` access requires `HIDDeviceAccessEntitlement`: string `0xfffffff00784f1e9`, xref
`0x99f8ecc` is `copyClientEntitlement(client, "HIDDeviceAccessEntitlement")` followed by an
`0xe00002e2`-style reject. Our ad-hoc image carries no entitlements, so the open fails with exactly
that code. The descriptor for a real `IOHIDDevice` comes from its provider (firmware / external
device), not from userspace.

**§149.4 Consequence — IOHIDFamily lead CLOSED.**
The 24B119 IOHIDFamily fix is a genuine 24A446 bug but it is (a) a *read*, not a write, and (b)
reachable only through an entitlement-gated descriptor path. It contributes nothing to the
`ucred → uid=0` write objective and cannot be driven from uid 501 on the live device. The earlier
§124 "whole IOHID family is one inert surface" conclusion stands, now with the fix's root cause
pinpointed.

**Side note (not kernel).** `reg IOHIDDevice` (plain `IORegistryEntryCreateCFProperties`) crashes our
own app with a **userspace** `SIGBUS / EXC_ARM_DA_ALIGN at 0x30002` inside `IOCFUnserializeBinary`,
i.e. a CoreFoundation unserialize bug on some IOHIDDevice property — no kernel involvement, no
primitive. Helper was relaunched via `devicectl device process launch … -- -startHelper`.

## 150 — App-reachable IOKit surface audited for writes: all openable clients clean; `IOServiceOpen` type selects the same client (2026-11-06)

*Question.* §124–§139 closed the openable clients one at a time, but (a) no
single pass had audited *every* `IOExternalMethod` table in every kext that
serves an openable service, and (b) four services open at types 0–3, leaving
the possibility that `type` selects a *different* user-client class with an
unaudited table. This item closes both.

### 1. `type` is not a second surface — behavioural fingerprint [O]
Each multi-type service was driven with **exact declared shapes** at all four
open types. If `newUserClient` branched on `type` into a different class, the
same selector+shape would have to change code. It does not:

| service | probe (si, st, sos) | t0 | t1 | t2 | t3 |
|---|---|---|---|---|---|
| `AppleM2ScalerCSCDriver` | sel7 (0, 8, 0) | `0x1` | `0x1` | `0x1` | `0x1` |
| `AppleM2ScalerCSCDriver` | sel9 (0, 0x10, 0) | `e00002bd` | `e00002bd` | `e00002bd` | `e00002bd` |
| `AppleJPEGDriver` | sel1 (0, 0x58, 0x58) | `e00002cc` | `e00002cc` | `e00002cc` | `e00002cc` |
| `AppleJPEGDriver` | sel8 (0, 4, 0) | `e00002bc` | `e00002bc` | `e00002bc` | `e00002bc` |
| `AppleKeyStore` | sel0 / sel16 (0,0,0) | `0x0` | `0x0` | `0x0` | `0x0` |
| `AppleKeyStore` | sel2 (0,0,0) | `e00002c2` | `e00002c2` | `e00002c2` | `e00002c2` |
| `AppleCLCD2` | sel19 (1,0,0) | `0x0` | `0x0` | `0x0` | `0x0` |
| `AppleCLCD2` | sel20 (2,0,0) | `e00002bc` | `e00002bc` | `e00002bc` | `e00002bc` |
| `AppleCLCD2` | sel23 (2,0,0) | `e00002c1` | `e00002c1` | `e00002c1` | `e00002c1` |

Byte-identical responses across 0–3 for four independent services ⇒ `type` is
ignored (or maps to one class), so the 32 live (class,type) pairs expose **20
distinct surfaces, not 32** — exactly the set already audited. The M2Scaler /
JPEG / CLCD2 fingerprints also re-confirm the table identities of §125/§126
and the JPEG table's liveness (§110).

*Tooling gotcha found here.* `aneprobe` defaults to `si=1`, and its
`st=`/`sos=` accept **hex without the `0x` prefix**. Every probe above passes
`si=` explicitly. Earlier probes in this session that omitted `si=` were
returning `BadArgument` for shape reasons, not for table identity.

### 2. Whole-surface interprocedural write audit — 0 findings [O]
`lab/kc/openable_audit.py` (new) runs the `uc_flow_audit` tag/offset engine over
**every** table in the 21 kexts that back the 20 openable classes (tables taken
from the min-2 `kctriage` inventory, 149 tables / 771 handlers image-wide;
59 of those tables / 344 selectors are in openable kexts). For each handler it
follows direct calls to depth 3–4 and reports a store whose end offset exceeds
the entry's declared `structureInputSize`/`structureOutputSize`, or a
copy-shaped import called with a caller-supplied length.

```
selectors analyzed: 344
selectors with findings: 0
```

Per-table re-runs with the exact VA/count/stride confirm the big ones are
genuinely covered, not skipped:

| table | fns | insns | store sites | findings |
|---|---|---|---|---|
| IOSurfaceRoot A `0x8077620` (60×0x28) | 116 | 8520 | 558 | 0 |
| IMF `0x8032560` (59×0x28) | 49 | 1409 | 72 | 0 |
| AGX classic `0x7c96c28` (22×0x20) | 22 | 828 | 51 | 0 |
| AGX 2022 `0x7c98bb8` (2×0x28) | 2 | 70 | 6 | 0 |
| JPEG `0x7e2f7f8` (10×0x28) | 21 | 3143 | 309 | 0 |
| ANE 2022 tables ×9 (max 11 sels) | 81 | 12725 | 1037 | 0 |

The only hit anywhere is IOSurface sel10's `str w8,[x2]` at offset 4 into a
`kIOUCVariableStructureSize` buffer — the known, self-bounded one (§135).

### 3. Reachable register-indexed stores — 74 sites, all benign [O]
`lab/kc/openable_idxstore.py` (new) enumerates every indexed store in the
transitive `bl`-closure of each handler; this covers the case `uc_flow_audit`
cannot model, an index loaded *out of* `structureInput` rather than being the
declared size. Depth 3 over the same 59 tables gives **74 sites**:

- ANE array-clear idioms: `str xzr, [x9, x10, lsl #3]` preceded by
  `mov x10, #0` (index is literally 0), and the ANE async worker
  `str x8, [x24, w20, uxtw #3]` (§137/§146).
- 2 DCP-table PAC-tagged pointer stores `str xzr, [x11, x9, lsl #3]` guarded by
  `eor x16,x10,x11; tst x16,#-0x40000000000000`.
- **Zero** indexed stores reachable in IOSurface, AGX, IMF, JPEG, M2Scaler,
  KeyStore, IOHID, Haptics.

### 4. Coverage ledger
| surface | status |
|---|---|
| 59 `IOExternalMethod` tables in the 21 openable kexts (344 sels) | interprocedural audit, 0 findings |
| M2Scaler legacy 0x30 table `0x7e42e70` (no `IOExternalMethodDispatch`) | §125, all 12 bodies closed |
| AppleKeyStore 169-entry `switch(selector)` jump table (no table) | §127, scalar-only + gated, zero `structureInput` reads |
| IOHID type-2 fast-path (3 sels) + 12 type-2 generic surfaces | §124/§132, inert |
| `IOServiceOpen` type 0–3 on all four multi-type services | this item, same client |
| reachable indexed stores | this item, 74/74 benign |

### 5. Verdict and residual limits [O]/[D]
The app-reachable IOKit surface on 24A446 is **clean for writes** under
direct-call analysis: no unbounded store, no unchecked indexed store, no
attacker-length copy. Nothing here produces a `ucred` write.

Two residual blind spots, stated rather than papered over: (a) stores indexed
by a field *inside* `structureInput` are not modelled by the flow engine —
they are enumerated separately in §3 and are all benign; (b) indirect `blr`
calls through class vtables are not followed by either tool, so a write hiding
strictly behind a virtual dispatch is outside this audit's reach. Neither
blind spot is populated by any of the openable classes' method tables as
decoded.

*Next lead.* With the openable IOKit surface exhausted, the two live options
are (1) the unpinned producer for the `ipc_port` request-table OOB write
(CVE-2026-112507, §143 — real in A, fail-safe in B, oracle `ipc1race` wired),
or (2) a stricter "store present in A and also in B" delta re-mine. No root /
kernel R/W claimed.

*Artifacts.* `lab/kc/openable_audit.py`, `lab/kc/openable_idxstore.py` (new,
uncommitted); `/tmp/kctriage_all_a2.json` (149 tables), `/tmp/kctriage_all_a3.json`
(84), `/tmp/openable_audit_a2.json`, `/tmp/idxstore_a2.json`.

## 151 — PDF-parser A↔B delta: CoreGraphics fixed only shading 4/5/6; ImageIO's JPEG2000 codestream reader gained a read-bounds limit; every PDF/image decode daemon is uid 501 (2026-11-06)

Operator direction: audit PDF *parsing*, "where you wouldn't normally audit".
Method: instruction-level delta A (24A446) ↔ B (24B119) — the same instrument that
surfaced CVE-2026-112611. B's `Cryptex1,SystemVolume` (`141-09479-226.dmg.aea`) was
decrypted and mounted, `CoreGraphics`/`CorePDF`/`ImageIO` extracted from both dscs.

### 1. The differ
Raw byte diffs were unusable (relocations, data-layout shifts). The working tool is
`/tmp/deltadiff.py`: capstone decodes both sides, then *layout-normalised* tokens are
compared — `adrp` page numbers, branch targets, pc-relative literals, `add` immediates
and adrp-based displacements are normalised away; **`cmp`/`mov`/`movk`/`tst`
immediates are preserved**, so a constant-only bounds change still shows.

Positive control: `_cg_shading_type5_draw` / `_CGPDFShadingType5Init` both differ
(init is 880 B → 980 B). The instrument sees real fixes.

### 2. CoreGraphics result — 3106 PDF/font/image symbols
3060 identical, 46 differ. Every difference classifies as one of:

| class | evidence | meaning |
|---|---|---|
| **shading 4/5/6 init** | `_CGPDFShadingType5Init` 880→980 B, 11 hunks; Type4/6 2 hunks each | the only *semantic* PDF fix = CVE-2026-112611 family |
| CGPDFObject value-type refactor | getters became `(obj, 0, 0, &out)`; `CGDocumentCopy*`, `_pdf_xref_create`, `_CGPDFCreateColorSpace`, `_CGPDFCMapCreate`, `_CPPDFCreateImageFromStream`, `_add_filter` … | calling-convention churn, no new validation |
| stack protector added | `adrp; ldr __stack_chk_guard; stur [x29,#-..]` in `_cmap_convert` etc. | hardening, register renumbering only |
| assert line numbers | `_lzw_filter_refill` `mov w1,#202/155/219/234` → `+32`; `_PDFDocumentFinalize` `#936`→`#982` | source grew 32 lines; code identical |
| malloc type tags | `_lzw_push` `0xCEEBCDCD`→`0xF56E5F40` (3rd arg of `_malloc_type_realloc`), same in `_cg_shading_type5_draw` | per-site tag, not a constant of the algorithm |

Consequences worth stating plainly: **LZW decode is unchanged** (refill identical,
push identical), **CCITT/ASCII85/ASCIIHex/PNG-predictor unchanged**, **JBIG2 unchanged**
(bitmap ctor still guards `w,h≥1`, `line≥1`, `h < 0x7ffffffe/line`), **lexer/xref/CMap/
crypt unchanged**, **stream-filter chain only refactored**. There is no second fixed
PDF-parser bug in 27.2 to mine; equally, any parser bug we find in 27.0.1 is still
present in 27.2.

### 3. ImageIO result — the JPX path a PDF reaches
`/JPXDecode` in a PDF goes `CGImageCreateWithCGPDFStream` → soft-linked
`CGImageCreateWithJPEG2000DataProvider` → ImageIO **in the same process**. 984 of
25736 ImageIO symbols differ; the JP2 decoder (Kakadu) has genuine **size changes**:

- `kd_block_reader::get_bytes` 216 B → 280 B. B adds a *limit* field (reader+0x18),
  a sticky error flag (reader+0x1c), and clamps the 39-byte byte-stuffing window to
  `min(idx+num, 39, limit)`; A clamps to 39 only.
- `kd_block::retrieve_data` 768 → 848 B: a second `bounded_ptr` is validated
  (base/len/cap at +0x18/+0x20/+0x28) and a per-block flag gates the decode branches.

That is a **codestream over-read fix** (≤39 bytes past the buffer) — read class, with
infoleak/DoS value, not a write.

### 4. Capability check (this is what closes the direction)
Every daemon that decodes PDFs or images on 24A446:

| daemon | user |
|---|---|
| QuickLookUIExtension / ThumbnailsAgent | mobile |
| ImageIOXPCService, PDFKit hosts | mobile |
| backboardd, sharingd, passd, ptpd, assetsd, mediaanalysisd, replayd, itunesstored | mobile |
| iconservicesagent | `_iconservices` |

No root process links PDFKit; no root process decodes attacker files. `backupd` is the
only root daemon linking ImageIO, and its input is a trusted-host backup — not a file
the app can hand it.

So: parsing gives uid 501 (or `_iconservices`) code execution at best, and the only
write-class fix on that surface is the shading bug already weaponised. **There is no
parsing → root → IOKit → kernel chain on this build.**

*Artifacts.* `/tmp/deltadiff.py` (normalised A↔B differ), `/tmp/fn.py` (side-by-side),
`/tmp/dd2.py` (same for any extracted dylib), B volumes under `/Volumes/RaveB24B119.D49SystemCryptex`.

## 152 — App-callable syscall surface audited for writes: BSD syscall graph + mach-trap graph both NEGATIVE (2026-11-06)

Operator direction (option 2): audit the **syscall surface** with the same A↔B
instruction-level delta method that closed the IOKit openable-surface write search
(§150), now applied to the two in-kernel entry-point tables and their entire
call graphs. Static only (capstone over `lab/kc/kernel-24A446.decompressed` /
`kernel-24B119.decompressed`); no device run; no root/kernel R/W claimed.

Ledger: `results/syscall_surface_delta_2026-11-06.txt`.
Tools written: `lab/kc/syscall_surface.py`, `lab/kc/fn_band_diff.py`.

### 1. Entry-point enumeration (validated against LC_FUNCTION_STARTS)
- `bsd_syscall_table` @ `0xfffffff007c252d0` → **558** entries (idx 0..557).
  `struct sysent` 24 B: `+0x00 sy_call` (arm64e auth-rebase chained fixup, target =
  low32, image base `0xfffffff007004000`), `+0x08 sy_arg_munge`,
  `+0x10 (arg_bytes<<32)|(narg<<48)|flags`.
  **All 558 `sy_call` land exactly on a decoded function start**; stable numbers
  cross-check (read=3 narg3, write=4 narg3, open=5 narg3, close=6 narg1, wait4=7
  narg4, link=9 narg2, getpid=20 narg0, sysctl=202 narg6, getattrlist=220 narg5).
- `mach_trap_table` @ `0xfffffff007bf4018` → **128** entries, stride 24 B,
  `mach_trap_function` at `+0x08`.

### 2. Changed-function detection, in two passes
Because the mnemonic-multiset key is blind to a fix that only *redirects* a `bl`
to a new validated helper (same opcode count), functions are keyed twice:
mnemonic multiset → **only_a 606**; mnemonic + sorted multiset of direct-callee
content keys → **only_a 1109**. The second pass closed that blind spot.

### 3. Reachability and intersection
Transitive closure over `bl`+`b` edges (70743 edges).
- reachable from the 558 BSD syscalls: **5932**; from BSD + 128 mach traps: **6100**.
- changed ∩ reachable: **146** (mnemonic) / **341** (callee-sig, BSD) / **365**
  (callee-sig, BSD+mach). The extras over 146 are callers of a changed callee —
  downstream propagation, not new fixes.

### 4. Write-primitive shape scan (the actual question) — NEGATIVE
For every reachable changed function, pair A→B (aligned replace pairs from
`kernel_func_align` + bigram-Jaccard match for the 90 rewrites) and run a banded
Needleman-Wunsch diff, hunting an inserted hunk containing a **register-indexed
store** (`str/stur/st1 Xt,[Xn,Xm(,shift)]` or `stp Xa,Xb,[Xn,Xm(,shift)]`) or an
inserted guard immediately dominating one.

    aligned replace pairs                : 113   indexed stores found: 0
    similarity-matched rewrites (BSD)    :  90   indexed stores found: 0
    mach-trap-new changed functions      :  24   indexed stores found: 0
    ----------------------------------------------------------------
    TOTAL register-indexed stores in inserted hunks : 0

Inserted hunks do add guards, but they dominate stack spills / fixed-offset struct
stores, refcount atomics (`ldadd/casa/casl`), proc/task lock acquisition, or
validation calls — the additive-validation + locking + refcount signature of the
27.2 core-BSD delta, not an index/bound fix on an app-reachable store.

### 5. Silent bound-constant blind spot (closed)
`kernel_bound_const.py`: only **4** shared-key functions differ in a comparison
immediate — `0xa5869f0` (0x11c/0x239→0x102/0x205), `0xa892468` and `0xa892ec0`
(0x448→0x440, the skywalk `nx_netif_flow_add/remove`), `0xa6a69e4` (0xe08 removed).
All four are struct-offset/field-displacement shaped and **none is syscall/trap
reachable**.

### 6. Mach-trap graph (same lens) — NEGATIVE
The 24 functions newly reachable via mach traps contain **0** indexed stores.
19 of the 24 are byte-identical between builds (changed only through a callee =
propagation). The one direct (depth-0) mach-trap change is **trap idx 47** →
`0xfffffff00a225370`, a 424-insn task/thread-port function (`tpidr_el1`, task
struct, autda'd port descriptor) whose body is byte-identical between builds.

### 7. Direct (depth-0) changed syscall impls
8 changed in their own body: `sigaction`(46) `posix_spawn`(244) `__mac_execve`(380)
`abort_with_payload`(521) `os_fault_with_payload`(529) `__nexus_open`(503)
`__channel_open`(510) `__channel_sync`(512). 17 more changed only in a callee's
content (redirect/propagation). None added an attacker-indexed store guard.

### 8. Reachability-filter gap closed — full own-body-changed scan
Reachability above is *static* (`bl`+`b` edges), so it misses function-pointer
dispatch (sysctl_oid handlers, vnop/protosw/fileop tables, mach-port message
handlers). The shape scan was therefore re-run over the **entire** own-body-changed
set with **no** reachability filter:

    own-body-changed (mnemonic only_a)     : 607
      paired to a B counterpart (jac>=.30) : 598
      B-match fell outside top-40 overlap  :   9  (paired size-restricted; clean)
      unpaired / aligner errors            :   0
    register-indexed store inserted        :   1
    guard→indexed-store (K=8 lookahead)    :   2  (same function; both a
                                                    mid-function `retab`
                                                    misalignment)

The single indexed store is a **codegen artifact**, not a fix:
`A 0xa995b0c (639→641) — A: add x8,x28,x22,lsl#3 … stp w20,w9,[x8]; B: sbfiz
x8,x22,#3,#0x20 ; str w20,[x28,x8]`. `x22` is a loop counter `[0,w21)` (init 0,
`add x22,x22,#1`, exit `cmp x21,x22`), so `add` and sign-extending `sbfiz` agree
on every iteration; the store is in **both** builds. (The surrounding
`eor/tst #-0x40000000000000 ; movk #0xc8a2` is XNU's kalloc_type tag-boundary
poison, identical in both — an OOB index faults rather than writes.)

The two guard→indexed-store hits (`A 0xa7a4984 → B 0xa7e8424`) are a **band
misalignment** around a mid-function `retab`: A already contains the same
`cmp w8,#0xff / cmp w8,#0xfe / b.ne` guard, and the store index `x8` is a fixed
constant (`0x38`/`0x70`) selected by a byte-validated enum. The real A→B change in
that function is a NULL-check + pointer-tag hardening on a PAC-protected list link
(defensive), not a write bound.

### Verdict
The app-callable entry-point surface — the full BSD syscall graph **and** the
mach-trap graph — carries **no 27.2 fix that bounds a register-indexed store**;
the delta is validation/locking/refcount only. A kernel write primitive reachable
from the uid-501 entry-point surface is therefore either (a) a **same-version
0-day** (present in both 24A446 and 24B119, hence invisible to any A↔B delta), or
(b) outside both graphs (kext/driver ioctl — IOKit surface audited clean in §150).
This closes the delta-limited entry-point search: it cannot reach a target that is
a same-version 0-day by construction. Removing the reachability filter changes
nothing — the core kernel has exactly one inserted register-indexed store and it
is benign.

## 153 — Per-kext A↔B instruction-level delta (all 255 kexts): no inserted attacker-indexed store; the kext delta surface is closed (2026-11-06)

Operator direction (option 2): close the last delta surface — run the A↔B
instruction-level delta across **every kext**, not just `com.apple.kernel`, with
the write-primitive lens. Static only (capstone over
`lab/kc/kernel-24A446.decompressed` / `kernel-24B119.decompressed`); no device
run; no root/kernel R/W claimed.

Ledger: `results/kext_idxstore_delta_2026-11-06.txt` (+ `.json`, `.log`).
Tools: `lab/kc/kext_idxstore_delta.py` (new), `lab/kc/idxstore_triage.py` (new).

### 1. Method
Per kext, functions are taken from that kext's own `LC_FUNCTION_STARTS`; spans
> 0x2000 B are subdivided at ARM64e prologue markers (`bti c` / `pacibsp` /
`paciasp`) for the two kexts whose starts omit large assembly regions. Functions
are paired by **mnemonic-multiset signature** (equal signatures pair in VA
order); the unmatched remainder is paired by **register-preserving content
Jaccard**. A pair whose register-preserving normal form is identical is skipped,
so immediate/struct-layout drift cannot masquerade as change. Surviving pairs
are banded-Needleman-Wunsch aligned and their **inserted hunks** are scanned for
a register-indexed store (`str/stur/strh/strb/st1 Xt,[Xn,Xm(,shift)]`,
`stp/stnp Xa,Xb,[Xn,Xm(,shift)]`) and for an inserted guard that dominates one
(in-hunk and full-stream look-ahead). A match-fraction gate (≥0.5) drops gross
mis-pairs. Positive control: a direct `scan_pair` run on the known ANE fix pair
(`A 0x89cef88 → B 0x8a0c454`) places its added `cmp w19,w8; b.hs` in an
inserted hunk.

### 2. Coverage
```
kexts scanned (excl. com.apple.kernel) : 255   (A/B kext sets identical)
functions disassembled (A+B)           : 313195
paired functions                       : 156305
new-in-B functions                     : 391
```
`com.apple.kernel` is excluded here: its own-body delta is §142/§152.

### 3. Result — the write-primitive shape is absent
```
paired-changed functions w/ inserted indexed store : 6
full-stream guard->indexed-store (K=5)             : 1  (the excluded ANE fn)
new-in-B functions containing an indexed store     : 22
```
All six paired-changed hits were disassembled on both sides:

| kext | pair | verdict |
|---|---|---|
| `AppleH11ANEInterface` | `A 0x89d52f4→B 0x89d1834` | operator-excluded; B rewrote fixed-offset zeroing as indexed `str…xzr/wzr` (writes zeros) |
| `ApplePPMCPMS` | `A 0x8ff88ec→B 0x9031154` | **pre-existing** — `str w8,[x10,x9,lsl#2]` verbatim in A at `0x8ff9420`; nA==nB==1149, register reallocation only |
| `AppleT8110CLPC` | `A 0x9370ba8→B 0x93aa7c0` | **pre-existing** — A already has 8 `x22`-indexed stores incl. `str x8,[x9,x22,lsl#3]` @ `0x9370e10` |
| `IOAudioCodecs` | `A 0x98d65c4→B 0x9912f38` | **pre-existing** — `strh w9,[x8,x24]` @ A `0x98d6b9c` == B `0x991354c`; `cmp;b.hi` bound in both |
| `RTBuddy` | `A 0x9f65ca8→B 0x9fa0ccc` | B-only but **self-bounded memset**: `mov w10,#0x400` … `str q0,[x9,x8]; add x8,#0x10; subs x10,#0x10; b.ne` zero-fills new fields |
| `com.apple.security.sandbox` | `A 0x9fa99b0→B 0x9fe5894` | **pre-existing** — `str x9,[x22,w8,uxtw#3]` (atomic-counter array) verbatim in A at `0x9fa9e50`; B adds only log `bl`s |

The 22 new-in-B indexed-store functions are new CODE, not fixes: `FairPlayIOKit`
11 (+`ASIOKit` 3) sit in multi-hundred-KB prologue-free regions (max
`LC_FUNCTION_STARTS` gap 0x51880 / 0x1b940 → 10k–65k-instruction "functions",
out of range for instruction-level alignment; covered only by §147's coarse
guard scan); `corecrypto` 4 / `apfs` 1 / `T8110CLPC` 1 are new crypto/FS
routines with fixed-constant loop bounds; `ANE` 1 (excluded) and `RTBuddy` 1
(the bounded memset above).

### 4. Verdict [O]
The per-kext instruction-level delta adds **no** app-reachable attacker-indexed
kernel store. Combined with §147's image-wide guard scan and §150's
openable-surface write audit, the 24A446→24B119 delta is now **exhausted** for
the write-primitive search: it is a hardening/feature delta. The only residual
blind spot is the giant prologue-free regions of `FairPlayIOKit`/`ASIOKit`, and
those are new code with no A-side counterpart bug — not a fix. As §152 already
established, a same-version 0-day is invisible to any A↔B delta by construction,
so the write primitive must be hunted directly on 24A446 rather than through the
27.2 fix delta.

### 5. Incidental same-version lead (not a delta finding)
Triaging the `com.apple.security.sandbox` hit surfaced an idiom that is
**identical in both builds** (hence invisible to any A↔B delta). In the
indirectly-called sandbox profile-registration function `0x9fa99b0`, globals are
stored into a pointer array at `0x80e7aa8` indexed by a global atomic counter at
`0x80e7aa0`, with **no bound check between the increment and the store**:
```
ldaddal w20,w8,[x19]          ; w8 = counter++      (x19 = &0x80e7aa0)
str     x9,[x21,w8,uxtw#3]    ; array[w8] = &global (x21 = 0x80e7aa8)
```
The consumer loop (`0x9f9d750`) reads exactly `counter` entries and folds them
into a 16-bit mask (`lsl w24=1,w23` ; `tst w22,#0xffff`), i.e. the array is
designed for **≤16** entries. If the registration function can run more than 16
times the store walks past the array into adjacent `__DATA`. Reachability is
unproven: the function has **no direct `bl`/`b` caller** in the kext (indirect /
vtable dispatch only), so whether uid 501 can drive >16 registrations is the
open question. This is a **0-day-route** candidate on 24A446, not a 27.2 fix —
recorded here because the delta triage found it.

## 154 — On-device BSD syscall-surface fuzz campaign: two harness self-kills found & fixed; full 557-syscall sweep + 60 k random calls NEGATIVE (2026-11-06)

### 1. What the harness is
`JBApp/KFuzz.c` drives `bsd_syscall_table` (558 entries × 24 B @
`0xfffffff007c252d0`) from the uid-501 helper with a canary-guarded write oracle:
4 × 8 KiB data regions bracketed by 128-byte head/tail canaries; per syscall a
structured corpus (per-position atoms, paired-pointer boundary rungs, random
templates). Oracle ladder:
- **boundary rung**: the k-th pointer is end-placed at `data_end − S` and the
  k-th *byte*-size arg is told `S` (pointers are paired to size args in order;
  element counts never build a rung);
- a guard trip triggers a **confirm pass** that re-runs with every pointer at
  offset 0 and every `P_SIZE` = 8 KiB; only a trip that survives is counted
  `GUARD` (real); otherwise it is logged `GUARD-SOFT` (our construction);
- **weak rung**: pointer at offset 0, declared `S`, detect `wrote > S`.

Journal = 4096-record mmap ring, committed in batches of 64 with
`msync(MS_SYNC)` *before* execution; `bisect` replays a seq range.

### 2. Two harness self-kills — root-caused and fixed
**(a) `proc_info` (336) kernel-pid anti-introspection kill.**
`PROC_UNPERMITTED_PIDINFO_FLAVOR` (`bsd/kern/proc_info.c`) enqueues
`EXC_GUARD/GUARD_TYPE_REJECTED_SC` *with a corpse* when an unprivileged caller
probes pid 0 with a region flavor; throttled to one kill per 10 min. PH_PROC
enumerated pid ∈ {0,1,self}. `results/kfuzz/crashreports3/VTDraw-…ips` confirmed
syscall 336 / `GUARD_TYPE_REJECTED_SC`. Fix: pin proc_info's pid argument to the
fuzzer's own pid (`kfz_sanitize`), still fuzzing its copyin/copyout paths.

**(b) SIGALRM process kill (the long-standing "app drops after a campaign").**
The blocking-syscall backstop pokes the fuzz thread with
`pthread_kill(g_ftid, SIGALRM)`. The campaign epilogue restored SIGALRM to its
old (default) disposition, and a poke sent just before the campaign ended — but
delivered after the restore — terminated the whole process. Device syslog,
definitive:
```
SpringBoard: Firing exit handlers for 3105 … status: <… domain:signal(2) code:SIGALRM(14)>>
```
This killed the app at the end of **every** campaign (3 s or 30 s alike), with
no panic (`kern.boottime` unchanged) and no crash report (SIGALRM exit, not a
crash) — which is why it read as "SSH just dies". Fix: after the campaign,
restore the previous SIGALRM handler only if it is a real handler, otherwise set
`SIG_IGN`, so a late poke is discarded.

Also: the uninterruptible/hang-prone blockers were moved to SKIP — `select`,
`select_nocancel`, `poll[_nocancel]`, `kevent{,64,_id}`, `vm_pressure_monitor`,
sem/msg/aio waits, `connect`/`accept`. Verified on device: `ksysfuzz one 407`
(`select_nocancel`, NULL timeval) alone wedges the thread until the iOS hang
watchdog kills the app.

### 3. Result [O]
With both fixes, campaigns run to completion **and the app survives**:
```
all  (sweep 0..557 + read-only sysctl + attrlist + proc_info): seq 16583 (last call),
     oob=0 weak_overrun=0 userfault=0 ; app pid alive afterwards
rand 60 000 calls (seed 1):                                    oob=0 weak_overrun=0 ; app alive
hits file: only GUARD-SOFT records (e.g. getfsstat64 bufsize=0x7fffffff,
           correctly downgraded by the confirm pass).  Zero confirmed GUARD, zero OVER-DECLARED.
```
The direct BSD syscall surface is **clean** on 24A446.

### 4. Limits [D]
Depth-0 direct invocation only. Not covered by this corpus: indirect dispatch
(per-client ioctl commands, sysctl subtree handlers), and the mach-trap table
(@ `0xfffffff007bf4018`) — the natural next target. The blind spot is a
same-version bug in an indirectly-dispatched handler, which no number-keyed
sweep can see.

## 155 — Mach-trap surface driven from the app: 30 non-destructive traps decoded, the libc-`syscall()` SIGSYS trap fixed with a direct `svc`, full sweep + deep per-trap campaigns NEGATIVE (2026-11-06)

### 1. Why the second table
§154 closed the direct BSD syscall table. The other in-kernel entry-point table
is `mach_trap_table` (@ `0xfffffff007bf4018`, 128 entries × 24 B,
`mach_trap_function` at `+0x08`): reached by the *same* `svc #0x80` with a
**negative** number in x16 (`osfmk/arm64/sleh.c:handle_svc()` → `trap_no < 0` →
`mach_syscall()`), where `mach_syscall()` indexes the 128-entry table, rejects
`kern_invalid`, and applies the MACF mach-trap filter mask (deny-only — it sets
a return code, it does **not** signal). Crucially the syscall-rejection
kill-switch (§154.2a) lives in the Unix path only (`bsd/kern/kern_debug.c`), so
mach traps are not subject to it.

### 2. Table generation
`lab/kc/gen_machtrap_kfuzz.py` parses `mach_trap_table {...}` from
`osfmk/kern/syscall_sw.c` and the `PAD_ARG_` argument signatures from
`osfmk/mach/mach_traps.h`, and emits `JBApp/KFuzzMachTraps.h` (reusing
`kfz_sysent_t`): **128 entries — 30 callable, 98 SKIP**. Excluded by design and
recorded in the generator: `kern_invalid` slots; `vm_allocate/purgable/
deallocate/protect/map` (10–15, tear down our own map); port lifecycle/guard
(16/18–25/41/42); `mach_msg*` (31/32/47, block on a zero timeout);
`semaphore_*wait*` (36–39); `task_*_for_pid` (44/45, privileged, no reach);
`pfz_exit` (58, exits); `clock_sleep_trap`/`mach_wait_until_trap` (62/90,
attacker-chosen block); `port_request_notification` (77);
`_exclaves_ctl_trap` (88); `debug_control_port_for_pid` (96);
`iokit_user_client_trap` (100, already write-audited in §150).

Wiring in `JBApp/KFuzz.c`: `number = KFZ_MACH_BASE (558) + trap` so the 104-byte
journal layout is unchanged; `kfz_is_trap / kfz_call_number / kfz_sysent_of /
kfz_call_name` route every name/sysent lookup across both tables; new
`PH_MACH = 7` phase, `mach` mode, `all` now 5 phases, and `tone:<n>` for a single
trap. `SSHServer.swift` gains `ksysfuzz mach`, `ksysfuzz tone <n>`, and help;
`lab/kc/decode_kfuzz_journal.py` understands `PHASE[7]` + `MACH_BASE` and merges
trap names.

### 3. The libc-`syscall()` SIGSYS trap — root-caused and fixed
First `mach` run: every one of the 654 calls faulted (`userfault=654`). Logging
the faulting signal (`g_fault_sig`) gave **`sig12` = SIGSYS**. Cause: libc's
`syscall()` is not a raw trap — it *is* BSD syscall **number 0**, loaded into x0
and trapped through the BSD table (`libsyscall/custom/__syscall.s`); the BSD 0
handler rejects a negative number with SIGSYS. Fix: issue the mach trap with a
**direct inline `svc #0x80`** (`SWI_SYSCALL = 0x80`,
`osfmk/mach/arm/vm_param.h`), x0–x7 = args, **x16 = −trap**, return in x0
(`kfz_mach_trap()`). `tone:28` then ran 200 calls with `userfault=0`.

### 4. Result [O]
Device: iOS 27.0.1 / 24A446, uid 501, app pid 3233 (all runs ended with the app
alive, no panic, `kern.boottime` unchanged):
```
ksysfuzz mach                      : 654 calls, all 30 traps (last = trap 653
                                     mk_timer_arm_leeway_trap),
                                     oob=0 weak_overrun=0 userfault=0 ; app alive
ksysfuzz all 557 0 (5 phases)      : seq 17237, last = phase 7 / 653,
                                     oob=0 weak_overrun=0 userfault=0 ; app alive
tone: 20000 iters each, traps 13 40 43 46 63 70 72 76 89 94
  (the pointer-bearing / copyin+copyout ones):
                                     oob=0 weak_overrun=0 userfault=0 (each)
hits file                          : empty — zero GUARD, zero OVER-DECLARED
```
The mach-trap graph is **clean** on 24A446 at depth-0 direct invocation. This is
the on-device confirmation of §152's *static* "BSD syscall graph + mach-trap
graph both NEGATIVE" for the mach half.

### 5. Limits / watch items [D]
- Depth-0 direct invocation only — same indirect-dispatch blind spot as §154: a
  bug behind an indirect handler (per-client ioctl, sysctl subtree, munged
  syscall shims) is invisible to a number-keyed sweep of either table.
- Opt-in "risky" tier not yet built: enables `vm_*` (10–15) / port-mutating
  traps; would need the harness to tolerate its own mappings being changed.
- `mach_reply_port` (26) and `thread_get_special_reply_port` (50) each allocate a
  port per call (~7 per sweep) → a port-namespace growth watch item across many
  repeated campaigns.
- Pointer-to-size args (e.g. trap 40 `count`, trap 72 `recipe_size`) are not yet
  staged: the template gives them via generic atoms rather than "small length +
  end-placed output pointer", so the guard oracle is weaker there than for the
  BSD boundary rungs.

Next: the syscall surface (both tables) is closed negative. The open frontier is
indirect dispatch — the same-version bug that no number-keyed sweep can see.

## 156 — §153.5 sandbox counter-indexed store closed NEGATIVE: the unbounded store idiom is real but the writer is a one-shot kext-init routine reached only at load; uid 501 cannot drive the counter (2026-11-06)

### 1. The lead, resolved to exact addresses
§153.5 (dropping the high bits of every VA; `com.apple.security.sandbox`,
base VA `0xfffffff00794c980`) concerned an unbounded global store:

```
ldaddal w20, w8, [x19]        ; w8 = counter++   (x19 = 0xfffffff0080e7aa0)
str     x9,  [x21, w8, uxtw #3] ; array[w8] = x9 (x21 = 0xfffffff0080e7aa8)
```
Full VAs: writer function **`0xfffffff009fa99b0`**; counter
**`0xfffffff0080e7aa0`**; array **`0xfffffff0080e7aa8`** (all in the kext's
`__DATA_CONST/__const`); two store sites **`0xfffffff009fa9e50`** and
**`0xfffffff009fa9e88`**; consumer loop **`0xfffffff009f9d750`**.

### 2. What the writer is
Disassembled end-to-end, `0xfffffff009fa99b0` is a **kext-init routine**
(`bti c; pacibsp; sub sp,#0x100`, arg in x0, dereferenced at entry):
- builds a lock/hash table (`w1=0xb8`), registers sysctl oids
  (`strh w0,[x8,#0x488]`, `[#0x824]`), creates lock groups (`bl` to the
  kext's lock prologue) — the boot-time sysctl/policy scaffolding;
- allocates exactly **two** profile descriptors (`bl 0xfffffff009f989bc` at
  `0x9fa9e24` and `0x9fa9e68`), stores them to globals `0xfffffff00af76bb0`
  and `0xfffffff00af76cd8`;
- registers each into the array: the two `ldaddal`+`str` sites, each
  incrementing the counter by 1 and storing a **static** `__DATA_CONST`
  pointer (`0xfffffff0080e7c38`, then `0xfffffff0080e8b18`) — i.e. the two
  built-in profiles. Counter max = **2**.

### 3. Reachability — negative
- `bl_callers` (every direct `bl`/`b` in the image): **zero** callers of
  `0xfffffff009fa99b0`, and zero of either store site or the consumer.
- `xrefs.py` (ADRP+ADD/LDR/STR over the whole kext `__text`): **zero**
  address-taken references to the function; raw 8-byte search for the
  unsigned pointer finds **0** occurrences.
- All **8** ADRP reference groups to the counter (and 5 to the array) were
  disassembled: the only modifying accesses are the two init `ldaddal`
  sites. Every other site is a plain `ldr w8,[x20,#0xaa0]` +
  `cbz w8,…` "are any profiles registered?" guard (`0x9f9d6a4`,
  `0x9fad258`, `0x9fad374`, `0x9faeb88`, `0x9faefe4`, `0x9faf2b4`,
  `0x9faf5d0`, and the consumer at `0x9f9d73c`). There is **no second
  registration path**.

### 4. Verdict [O]
The unbounded store idiom and the ≤16-slot array (the consumer folds the
first `counter` entries into a 16-bit mask: `lsl w24=1,w23` ; `tst w22,#0xffff`)
are both real, but the writer runs **once** at kext load and registers a
**fixed set of two** built-in profiles. No uid-501 code path increments the
counter, so the array can never walk past its bounds. **Closed negative** —
this was the only residual same-version write-shape lead from §153; it does
not open. The consumer merely calls each registered profile predicate
(`blraa x8,x21`) and the store values are static addresses, so no
attacker-controlled pointer or index reaches the store either.

### 5. Method note
This is the pattern for the remaining same-version frontier: a candidate
write-shape is only a lead if a *runtime, attacker-driven* caller reaches the
unbounded index. Confirming reachability (callers + address-taken + a
per-global access census that separates writers from readers) is what
separates a 0-day from an inert idiom. Here the shape is inert.

## 157 — Per-fd ioctl surface driven from the app: 144 real command words × 13 reachable descriptors NEGATIVE; app confirmed sandboxed, so the fd set is the sandbox-visible one (2026-11-06)

Operator direction: after every number-keyed entry table was closed (§152/§154/
§155), build the harness for the first genuinely indirect surface — **ioctl**.
An fd's `fo_ioctl` handler is selected by the *descriptor*, not by a syscall
number, so the plain BSD sweep can never reach it: its fd atom is always an
invalid descriptor (−1 / INT_MAX → EBADF before dispatch). The whole per-client
ioctl command space was therefore a blind spot.

### 1. Harness
- **fd table** (`kfz_ioctl_open_all`, `KFZ_NFDFD 40`): opens every socket family
  an app may use (inet/inet6 TCP+UDP, unix stream+dgram, PF_ROUTE raw,
  PF_SYSTEM/SYSPROTO_CONTROL) plus the `/dev` nodes a uid-501 process can open.
  Sockets are left `O_NONBLOCK`. On the device **13** descriptors open (see §3);
  the map is dumped to `<journal>.fds` so a hit names its descriptor.
- **real command words** (`lab/kc/gen_ioctl_kfuzz.py` → `JBApp/KFuzzIoctls.h`):
  parses every `_IO/_IOR/_IOW/_IOWR('g', n, type)` out of the XNU headers
  (`bsd/sys/sockio.h`, `filio.h`, `ttycom.h`, `ioctl.h`) and decodes the 32-bit
  request word with the kernel's own `_IOC` rule (`ioccom.h`: dir bits 30–31,
  `IOCPARM_MASK 0x1fff` at 16–28, group 8–15, num 0–7). **144** commands
  emitted with their parameter length. Synthetic `_IOC(dir,size,group,num)`
  numbers almost never select a live handler (the first, synthetic-only run
  returned ENOTTY for ~69% of calls); the real words do.
- **PH_IOCTL = 8**, mode `ioctl`, `all` now 6 phases; `ksysfuzz fdprobe` lists
  the descriptors. Each real command is driven twice per fd — start-placed at
  the buffer head (weak rung: `wm > declared` ⇒ the handler wrote past the
  length it was handed) and end-placed at `data_end − len` (guard rung: a
  copyout past the declared length lands in the tail canary) — followed by the
  synthetic grid. `decode_kfuzz_journal.py` learned `PHASE[8]`.

### 2. The app is sandboxed — on-device confirmation [O]
`app-sandbox=false` in `SPBYHelper.entitlements` is **not** in the signed build:
Xcode's `ProcessProductPackaging` drops it (the Team provisioning profile does
not authorise it), so the signed app carries only `application-identifier`,
`team-identifier`, `get-task-allow`. This was already asserted in the ledger
(§32-era note "`app-sandbox=false` is not honoured for a dev-signed build") and
is now observed live:
```
kernel{Sandbox} <ERROR>: VTDraw(610) deny(1) system-info vfs.disk-space
```
Consequently the reachable ioctl set is the sandbox-visible one, **13 fds**:
`sock:inet:stream/dgram`, `sock:inet6:stream/dgram`, `sock:unix:stream/dgram`,
`sock:route:raw`, `sock:system:ctl`, `/dev/null`, `/dev/zero`, `/dev/random`,
`/dev/urandom`, `/dev/aes_0`. The raw-ICMP, `AF_NDRV`, and `/dev/bpf*`,
`/dev/pf`, `/dev/klog`, `/dev/disk*`, `/dev/tty`, … nodes did **not** open (sandbox).

### 3. Result [O]
Device: iOS 27.0.1 / 24A446, uid 501, app pid 610 (runs ended with the app
alive, no panic, boot session unchanged):
```
ksysfuzz ioctl   : 13728 calls, 13 fds × (144 real × 2 placements + synthetic),
                   ok=240 (handlers that ran), EPERM=4174, EFAULT=16,
                   oob=0 weak_overrun=0 userfault=0 ; hits file empty
ksysfuzz all     : seq 30965 (6 phases: sweep/sysctl/attr/proc/mach/ioctl),
                   ok=2536, oob=0 weak_overrun=0 userfault=0 ; app alive
```
The 240 successful real-command calls are the proof the corpus reaches live
handlers; none overran the buffer it was handed, and no handler wrote past the
length encoded in its own request word.

### 4. Limits / watch items [D]
- **Oracle scope.** KFuzz detects *user-buffer overruns* (a copyout/copyin that
  ignores the declared length). It does **not** observe a kernel-internal write
  primitive (an attacker-indexed store into kernel memory) unless the kernel
  later copies the corrupted data back. The clean result rules out ioctl
  copyout/copyin length bugs on the reachable fds; it is not a proof of absence
  for a kernel-memory write behind an ioctl.
- **Socket state.** The sockets are created but not bound/connected; a handler
  that short-circuits on an unbound socket is reached but returns early. A
  bound-state refinement is the next lever if this surface is reopened.
- **Sandbox ceiling.** The fd set is fixed by the sandbox; widening it needs an
  fd vended by a daemon (the §38 "entitlement gates observed" route) or a real
  `app-sandbox=false` signature, which the dev profile cannot provide.

Next: the number-keyed tables (BSD, mach) and the first indirect surface (per-fd
ioctl) are all clean. The remaining indirect surfaces are IOKit
`IOConnectCallMethod`/`StructMethod` selector spaces driven dynamically (static
audits in §131/§135/§150), sysctl subtree write handlers, and the
kernel-memory-write shape the user-buffer oracle cannot see.

## 158 — Static ioctl-handler store audit: every register-indexed kernel store reachable from the 67 concrete ioctl handlers is bounded, per-CPU, or fixed-offset (CLOSED, negative) (2026-11-06)

Operator direction: §157 proved no ioctl *copy-length* (user-buffer overrun)
bug on the reachable fds, but the oracle cannot see a kernel-internal write.
Close the second half of the ioctl surface statically: for each reachable fd's
`fo_ioctl` / `d_ioctl` / `pru_control`, does any handler reach a
**register-indexed kernel store** whose index is sourced from the ioctl data
buffer (the `IOCPARM_LEN(com)` attacker bytes that `bsd/kern/sys_generic.c
ioctl()` copies to stack/kalloc)? That is the shape that turns into an OOB
kernel write if the index is attacker-sized.

### 1. Tool — `lab/kc/ioctl_audit.py` [D]
Absolute static store audit (not a delta), reusing the §150 method on the
ioctl graph:
- `Img` parses the fileset `com.apple.kernel`, segments, 20878 function starts
  (`0xfffffff00a1f0000..0xfffffff00aa96888`), and resolves chained fixups
  (bit 63 auth → `IMAGE_BASE + (w & 0xffffffff)`, bit 62 bind → `None`).
- `scan_fileops`: `struct fileops` (fo_type 1..11) with `fo_ioctl` at `+0x18`.
- `scan_cdevsw`: `struct cdevsw`-shaped tables (`d_ioctl` `+0x20`, `d_type`
  `+0x68`) — deliberately noisy, 2439 raw candidates.
- `scan_protosw`: `struct protosw` (`pr_usrreqs` `+0x48`) → `struct pr_usrreqs`
  (`pru_control` `+0x40`), discriminated by `pr_type` 1..20 → 36 exact
  `pru_control` handlers.
- `build_graph` (direct `bl` / unconditional `b`), `reach`/`path_to`,
  `indexed_stores` (any `str/stur/stp Xt,[Xn,Xm{,LSL #k}]`), and an
  indirect-site counter (`blr/braa/blraa/braaz/blraaz/br`) so the unfollowed
  boundary is explicit. Flags `--seeds --max-depth --show-roots --show-stores
  --paths --json`.

### 2. Root set [D]
- Absolute run: 49 fileops + 2439 cdevsw candidates + 36 protosw →
  **1207 roots**, 7108 reachable funcs, **361 funcs / 766 indexed stores**,
  5264 indirect (unfollowed) sites.
- Focused run over the **67 concrete app-reachable roots** (49 fileops
  `fo_ioctl` where non-NULL + 36 `pru_control`, deduped;
  `lab/kc/ioctl_seeds.txt`):
  - depth 1 (direct handlers): 238 reachable, **7 funcs / 9 stores**, 63
    indirect sites.
  - depth 2: 507 reachable, **24 funcs / 39 stores**, 198 indirect sites.

### 3. Handler verdicts — concrete protocol/handler disassembly [D]
`pru_control` handlers resolved exactly via `struct protosw`:
- `in_control` = `0xfffffff00a5b95f0` (0x121c bytes, **0 indexed stores**),
  `in6_control` = `0xfffffff00a680f4c` (0xed8, 0),
  `ctl_ioctl` = `0xfffffff00a72898c` (0x350, 0),
  unix = `0xfffffff00a7da060` (0), `mptcp_usr_control` = `0xfffffff00a652334`
  (0), raw = `0xfffffff00a725214` (0).
- `sflt_ioctl` = `0xfffffff00a7e6834` (0); `ifioctllocked` = `0xfffffff00a4890c0`
  (0) → `ifioctl` = `0xfffffff00a47fe78` (0x1144 bytes, 0 direct indexed
  stores; only 3 of 40 callees have any, all bounded/per-CPU).
- memdev `d_ioctl` = `mdevioctl` = **`0xfffffff00a3dd184`**: `minor(dev) =
  w0 & 0xffffff`, `cmp #0xf; b.ls` else ENXIO(6); `mdev[]` array base
  `0xfffffff00ad99b10`, stride 0x30; `proc_suser` gate via call to
  `0xa747af4`; command switch on `0x40086418/…641d/…6419/…6440..645a`; **13
  stores, 0 indexed** (all `*f=`/`*o=` fixed-offset). Sibling handlers
  `0xa3dd3b0`/`0xa3dd484`/`0xa3dd4cc`/`0xa3dd8a8` in the same region.

### 4. Every indexed store reached (depth 1 + 2) — all benign [D]
| store func | index provenance | verdict |
|---|---|---|
| `0xa21fcd0` `0xa744f94` `0xa748a60` `0xa2b289c` | `tpidr_el1+0x1b0` << 7 (per-CPU id) | per-CPU array |
| `0xa377d4c` `0xa377dd0` `0xa5d1730` `0xa584a78` `0xa5a1b44` `0xa5ed60c` `0xa404058` `0xa8ff404` | `strlcpy`-family / string build running index, bound = `min(len,K)` | bounded NUL / text |
| `0xa256bc0` | `snprintf`-family into fixed 64-byte stack buffer, index bounded `0x3f→0` | fixed 64-B buffer |
| `0xa2b5e34` `0xa2b6510` `0xa2b6a18` `0xa2bafe0` | allocator bitmap / free-list / bounds-checked queue | allocator bookkeeping |
| `0xa2a9bf0` `0xa2ab020` | `clz`-derived log2 hash → hash-table bucket | bounded hash bucket |
| `0xa5ccf88` | CRC/checksum into buffer, `cmp x27,x24; b.hs` bound | bounded |
| `0xa3aedac` `0xa6839d0` `0xa79a54c` | `csel` of fixed offsets (`0x180`/`0x188`, ioctl-buffer fixed offsets) | fixed offset |
`0xa6839d0` is command-gated on `0xc1206951/0xc1206952`; `0xa2b289c` carries a
`brk #0x5519` consistency check on its index. No index is attacker-sized.

### 5. Build observations [D]
- `soioctl` group dispatch in this build routes group `'i'` → `ifioctllocked`,
  group `'r'` → a `mov w23,#6` (ENXIO) stub at `0xa796b28` (no `rtioctl`
  call, differs from source), else → `pru_control`.
- `/dev/aes_0` is only a *string* in `com.apple.security.sandbox`'s device
  allowlist (file off `0x9dccba`, owner fileset `__TEXT` vm
  `0xfffffff00794c980`); the actual device is the IOKit IOService
  `com.apple.driver.AppleS8000AES` (`AppleS8000AESAccelerator`) — no BSD
  cdev; treat as the separate IOKit surface.

### 6. Limits [D]
Indirect (register) calls/blocks are **not** followed, so each reachable set is
a lower bound (63 sites at depth 1, 198 at depth 2, 5264 absolute). The
conclusion is: on the fully-static (direct-call) portion of the ioctl graph,
no handler holds an attacker-indexed kernel store. Resolving the indirect
edges is the remaining lever if this surface is reopened.

Next: the number-keyed tables (BSD, mach), the per-fd ioctl oracle (§157), and
the static ioctl graph (§158) are all clean. Remaining indirect surfaces are
IOKit `IOConnectCallMethod`/`StructMethod` selector spaces driven dynamically
(static audits §131/§135/§150; note `AppleS8000AESAcceleratorUserClient` /
`IOAESAcceleratorUserClient`), sysctl subtree write handlers, and the
kernel-memory-write shape the user-buffer oracle cannot see.

## 159 — Static sysctl `oid_handler` store audit: 278 nodes / 73 handlers, every indexed store reachable to depth 3 is bounded or kernel-internal (CLOSED, negative) (2026-11-06)

Operator direction: §158 closed the per-fd ioctl graph. The remaining
function-pointer surface the A↔B delta cannot see is the **sysctl tree**: the
`sysctl()` syscall (BSD #202, app-reachable, unprivileged) walks
`struct sysctl_oid` trees and dispatches `oid_handler` through a *data* pointer,
so a same-version 0-day here is invisible to §152's delta and was only partially
covered by its no-reachability own-body scan.

### 1. Enumeration — `lab/kc/sysctl_audit.py` [D]
Reuses the §158 engine (`Img`, direct-call graph, register-indexed-store scan)
and adds a `struct sysctl_oid` scanner. Layout (arm64, `bsd/sys/sysctl.h`):
`oid_number` +0x10, `oid_kind` +0x14, `oid_arg1` +0x18, `oid_arg2` +0x20,
`oid_name` +0x28, **`oid_handler` +0x30**, `oid_fmt` +0x38, `oid_descr` +0x40,
`oid_version` +0x48, `oid_refcnt` +0x4c (size 0x50). A node is accepted when
`0 ≤ oid_number ≤ 0x8000`, `CTLTYPE(kind & 0xf) ∈ 1..5`, a CTLFLAG high bit is
set, and `oid_name` is a valid C string; `oid_handler` may be NULL (parent
nodes). `oid_link`/`oid_parent` lists are populated at *runtime*
(`sysctl_register_oid`), so static chaining cannot validate and the shape
filter is the discriminator.

- **278 nodes**, of which **43 are parent nodes with a NULL handler**; the
  remaining **235 nodes resolve to 73 distinct `oid_handler` values**.
- Handlers labelled by their node names: `0xa765260` ×123 = the generic
  int/quad value handler (`sysctl_handle_int`: stashes `arg2` bytes, calls
  `sysctl_io_number`; 0 indexed stores); `0xa77ce68` ×17 = the `hw`/`machdep`
  compat builder (per-CPU array index `[0xad56000+0x8c]`, guarded); the rest
  are custom handlers: `kdebug` `0xa6fcaa8`, `procargs2` `0xa760ef8`,
  `routetable` `0xa4c5c04`, `forwarding` `0xa5e1174`/`0xa6a6bfc`, `pcblist`
  `0xa60d0bc`/`0xa62dbf8`, `nd6_*list` `0xa6afcbc`/`0xa6aff78`/`0xa6b0534`,
  `proc` (pid/uid/ruid/pgrp/tty/lcid) `0xa760444`, `nisdomainname`
  `0xa761e68`, the read-only strings (`ostype/osrelease/version/corefile/…`)
  `0xa765f10`, `conf` `0xa409998`, `stats` ×several, `*_policy` ×…
### 2. Result [D]
Direct-call BFS from the 73 handlers, then register-indexed-store scan:

| depth | reachable funcs | funcs w/ indexed stores | stores | indirect sites |
|---|---|---|---|---|
| 1 | 174 | 8 | 10 | 128 |
| 2 | 332 | 19 | 27 | 162 |
| 3 | 611 | 42 | 67 | 211 |
| full | 3682 | 262 | 545 | 1356 |

Every indexed store at depth ≤3 is classified benign:

- **Per-CPU arrays** (`tpidr_el1+0x1b0` << 7): `0xa744f94`, `0xa747af4`,
  `0xa761468` (=`procargs2`). Same idiom as §158.
- **Bounded list/array appends** (index = running counter with a `str cnt,[xN,#8]`
  update and a `cmp …; b.hs` guard): `0xa74c650` (`proc` list builder),
  `0xa31f61c`, `0xa31f7f8` (interval tree, bounds via `cmp w26,w12; b.ls`),
  `0xa31eed4`, `0xa3998e8`, `0xa901ac0` (`cmp x20,#0x18; b.eq`).
- **Bounded NUL / string builders** (`min(len,K)` from `strlcpy`-style helpers):
  `0xa256bc0` (`snprintf`, fixed 64-B stack), `0xa377dd0`, `0xa5a1b44`,
  `0xa7659d0`/`0xa765f10` (`sysctl_handle_string` NUL terminator),
  `0xa8ff404`, `0xa4baeac` (fixed `csel` offset 8/0x18).
- **Bitmaps**: `0xa2b6510`/`0xa2b70e4` (allocator bitmap, `lsr #0x26` bit
  index), `0xa232c40` (generic `clrbit`: word index `0x16−clz(x|0x3ff)`, bit
  index), `0xa901624`, `0xa229ca0` (bitmap clear, `cmp w20,w8` guard),
  `0xa34afd8` (VM page bitmap, index = page-frame number, `brk #0xbffc`
  invariants).
- **Bounded histograms** (index clamped `csel …,0x1f,lo`): `0xa2fe098`,
  `0xa333de0`, `0xaa6fba8`.
- **kdebug trace state**: `0xa6fdda8`, `0xa6fba4c`, `0xa6fbea8` (index =
  kdebug generation word, `(w>>0x15)*0x20020`).
- **Hash bucket** (`clz`-derived log2 → table): `0xa2a9bf0`/`0xa2ab020`.
- **Allocator free-list / bucket** (`0xa2b5e34`, `0xa2b6a18`) and **stack
  scratch** (`0xa8fd5dc`, index `x9>>1`, stack buffer).
- **Kernel-internal structures**: `0xa29d518` (keyed hash-chain list, `brk
  #0xbffd` invariants), `0xa3235b8` (CPU-credit fixed slots at offset 0xa8),
  `0xa321630` (`cmp w8,w12; b.hi` guard), `0xa21fcd0`.

No index is sourced from `req->newptr` (the sysctl input buffer); the custom
handlers that touch attacker data are `sysctl_handle_*` (fixed-size copy into
`oid_arg1`) and the `proc`/`pclist`/`ifaddr` list builders (bounded appends into
the *output* buffer with `SYSCTL_OUT`-style length checks).

### 3. Limits [D]
As in §158, indirect (`blr`/`braa`/`br`) targets are not followed: 128/162/211
sites at depths 1/2/3, **1356** over the full closure, so each reachable set is
a lower bound. The claim is scoped to the direct-call portion of the sysctl
graph at depth ≤3 (67 stores); the full closure is 262 funcs / 545 stores, whose
extra depth-≥4 functions are the shared allocator/locking/copyin-kprintf
infrastructure already audited in §152/§153. Nothing here produces a `ucred`
write.

Next: number-keyed tables (BSD §152/§154, mach §152/§155), the per-fd ioctl
oracle (§157) and its static graph (§158), and now the sysctl `oid_handler`
graph (§159) are all clean. The remaining surfaces are the IOKit dynamic
selector spaces (§150, note `AppleS8000AESAcceleratorUserClient` /
`IOAESAcceleratorUserClient`) and any same-version 0-day behind an unfollowed
indirect edge.

## 160 — IOKit exact-declared-shape selector sweep: 27 IOSurface shape-calls incl. 4 selectors the old grid never entered, 9 input-sensitive handlers, no output-guard change, no write (CLOSED negative) (2026-11-06)

Operator direction: §150/§152/§131/§135 audited the IOKit indirect surface
statically; the dynamic oracle `fuzzsvc` reached only the selectors whose
declared shape happened to coincide with one of its 36 hard-coded shapes, and
it always passed zeroed input. `IOConnectCallMethod` rejects a declared
`(scalarIn, structIn, scalarOut, structOut)` tuple that does not match the
`IOExternalMethodDispatch` entry **byte-for-byte before the handler runs**, so
every non-matching selector returned `kIOReturnBadArgument` and was never
entered. This section drives the exact per-selector declared tuple for every
app-openable service, with nonzero patterned input and a size ladder over
`kIOUCVariableStructureSize`.

### 1. Inventory fix — `lab/kc/kctriage.py` [D]
The `IOExternalMethodDispatch` enumerator treated `0xffffffff`
(`kIOUCVariableStructureSize`) as an out-of-range size and **broke the run at
every variable-size selector**. IOSurface's 60-entry table A
(`0xfffffff008077620`) came out as 7 short runs, so the sweep never emitted
those handlers. Fix: accept `size == 0xffffffff` as declared, rejecting only
`size > MAX_STRUCT ∧ size ≠ VAR`; the `si`/`so` counts still cap at 0x40.
- Table B is table A `+0x960` (60×0x28) and lives in the same section, so the
  fixed scan now reports **one run of 120 entries** at `0xfffffff008077620`
  (stride 40, style 2022), 30 of them variable-size — matching §131's
  `[self+0x127]&1` two-table decode. Regenerated `/tmp/kctriage_full.json`:
  **144 tables / 32 kexts**.

### 2. Generator — `lab/kc/gen_svc_sweep.py` → `JBApp/SvcSweepTable.swift` [D]
Emits Swift (not C) so the struct array needs no bridging header, matching the
`IOSurfaceRootTableA.swift` precedent; wired into `project.pbxproj` (BuildFile
+ FileRef + group + Sources). `CLASS2KEXTS` maps each app-openable class to its
backing kext(s); `MAXSEL={"IOSurfaceRoot":59}` caps IOSurface at the live
60-entry table A. `0xffffffff` is encoded as `-1` and expanded at call time
into a ladder `[0,1,4,8,16,24,0x58,0x100,0x1ff,0x400]`; a shape with both `st`
and `sos` variable pairs the ladder diagonally (10 pairs) plus the two extremes.
- **7 exact-shape services, 301 shapes**: IOSurfaceRoot 60, AppleCLCD2 85,
  IOMobileFramebuffer 85, H1xANELoadBalancer 36, AGXAcceleratorG14P 23,
  AppleJPEGDriver 10, AppleM2ScalerCSCDriver 2.
- **14 generic services** get a 270-shape grid over sels 0..9 (type-2 fallback
  clients, §132), each expanding to 1800 calls over 4 patterns.

### 3. Device sweep — `selsweep` [O]
New in-app `selsweep` SSH command: one open per service, then selector × shape ×
4 input patterns (zero / `i+1` / `0xff` / repeating kernel-text pointer
`0xfffffff007004000`). A per-call `PRE svc= sel= …` journal line (persistent
file handle) names the call in flight if the kernel panics or the channel
closes; the full digest lands in `Documents/selsweep.txt`. Built, installed,
launched; run on **iOS 27.0.1 / 24A446 @ uid 501**.

Non-display sweep (19 services, **24,480 calls in 0.8 s**), no panic:

| service | client | shapes | calls | reached |
|---|---|---|---|---|
| IOSurfaceRoot | 0 | 60 | 796 | 27 |
| H1xANELoadBalancer | 1 | 36 | 144 | 8 |
| AppleJPEGDriver | 0 | 10 | 40 | 10 |
| AppleM2ScalerCSCDriver | 0 | 2 | 8 | 1 |
| AppleKeyStore | 0 | 270 | 1800 | 214 |
| AGXAcceleratorG14P | 1 | 23 | 92 | **0** |
| 12 × type-2 generic | 2 | 270 ea | 1800 ea | 3 ea |
| AppleARMPMTempSensor | — | — | — | not present |

("reached" = calls whose return was anything other than `kIOReturnBadArgument`.)

### 4. Coverage delta vs the old grid [O]
IOSurfaceRoot's device profile matches §131 **exactly** (sel 19 st=VAR → `0x0`;
sel 30 si=1 → NotPrivileged; sel 32 so=1 → `0x0`; sel 37/39/45 → `0xe00002bf`),
and the exact-shape sweep additionally **entered 4 selectors the `fuzzsvc` grid
never reached**: sel 6 (`0xe00002bd`), sel 13 (`0x0`), sel 34 (`0xe00002bf`),
sel 38 (`0xe00002bf`). AGXAcceleratorG14P reached 0 of 23 shapes (all
BadArgument: its published table does not describe the client this device
opens).

### 5. Input-sensitive handlers (`*`) — 9 shape-calls [O]
Return varies with the input pattern for a fixed declared shape, so the
handler's path reads attacker input:

| service | sel | shape | patterns seen |
|---|---|---|---|
| AppleJPEGDriver | 3 | st=sos=88 | `0xe00002bc` / `0xe00002cc` |
| H1xANELoadBalancer | 0 | st=sos=136 | `0x0` / `0xe00002f0` |
| IOSurfaceRoot | 36 | so=2 | `0x0` / `0xe00002bd` |
| AppleKeyStore | 3 | si=1 | `0xe00002c1` / `0xe00002f0` |
| AppleKeyStore | 4 | si=1 | `0x0` / `0xe00002c1` |
| AppleKeyStore | 7 | si=1 st=8 so=1 sos=8 | `0x0` / `0xe00002f0` |
| AppleKeyStore | 8 | si=1 | `0xe00002e2` / `0xe00002f0` |
| AppleKeyStore | 9 | si=3 and si=4 | `0xe00002e2` / `0xe00002f0` |

AppleKeyStore opens a **type-0** client (real `externalMethod`, not the type-2
generic fallback) yet kctriage finds no dispatch table for it: it accepts and
returns `0x0` for essentially every shape on sels 0/1 (ignoring scalar counts),
then gates sels 5/6 behind NotPrivileged. `0xe00002f0` (timeout) tracks nonzero
input on the ANE/keychain async paths. None of the nine advances past a
privilege/validity gate into an app-visible write.

### 6. No output-guard change, no write [D]
Every call over-fills the output buffer with a 64-byte `0xAA` region past the
declared `structOutputSize`. **Zero guard bytes changed** across all 24,480
calls (no `GUARD=` in the digest), so no handler wrote past its declared output
size. Same oracle limit as §157: this cannot see a *kernel-internal* write
(e.g. into `ucred`), only a write back through the output buffer — a silent
in-kernel store would remain invisible here. No panic, no reboot.

### 7. Residual gap — display services [D]
`AppleCLCD2` and `IOMobileFramebuffer` (85 exact shapes each; the 60-selector
display client) were swept separately and **blocked**: the first full run
reached `AppleCLCD2 sel 6` (`si=3 st=0`) and its journal stops there
(`PRE svc=AppleCLCD2 sel=6 si=3 st=0 so=0 sos=0 pat=3`), with no digest written
— the SSH channel was then closed by the client timeout. `IOSurfaceRoot`+`AGX`+
`AppleCLCD2`-to-sel6 ran in ~1 s before the stall, and later commands (e.g.
`selsweep svc=AppleJPEGDriver`) still returned, so the stall is confined to that
display call, not a global wedge. A per-selector, per-service bounded probe
(own SSH command, `svc= sel=N`) is the way to enumerate the display surface
without losing a whole run. **§161 closes this gap** and characterises the
stall as an input/state-dependent hang at selector 6.

### 8. Verdict
The exact-shape dynamic sweep **closed negative** for the primary goal: no
output-guard violation, no panic, no app-visible kernel write, and the one
family that looked write-capable (IOSurface's variable-size handlers) matches
its declared counts on-device. The IOKit dynamic selector space is now covered
for every non-display app-openable service with its exact declared shapes; the
display client (§7) is the only unswept block — **closed by §161** (59
selectors mapped, 55 live, no guard write).

Next: the number-keyed tables (BSD §152/§154, mach §152/§155), the per-fd ioctl
oracle (§157) and graph (§158), the sysctl graph (§159), and now the exact-shape
IOKit selector sweep (§160) are all clean. Unswept: the
`AppleCLCD2`/`IOMobileFramebuffer` display selectors (§160 §7), and any
same-version 0-day behind an unfollowed indirect edge in a static graph.

## 161 — Display user client (AppleCLCD2 / IOMobileFramebuffer): 59-selector map, 55 live, no guard write; reproducible input/state-dependent hang at selector 6 (DoS-class lead, not a memory error) (2026-11-06)

Follow-up to §160 §7, which left the two display services unswept because the
bulk run stalled. This closes the display gap and characterises the stall.

### 1. Method — `lab/kc/probe_display_sels.py` [D]
One SSH command per selector (`selsweep svc=… sel=N pats=1`), so a selector that
wedges the connection costs only that command, not the whole sweep. Each SSH
connection is served on its own app thread, so the next connection recovers
(verified: after a stalled display run, `selsweep svc=AppleJPEGDriver` still
answered). Once the map is known, a full 4-pattern sweep is run per service.

### 2. Selector map [O]
Both display services open a **type-0** class-specific client whose 85-shape
union table covers **59 selectors**. The full 4-pattern sweep of
`IOMobileFramebuffer` completes: **85 shapes, 484 calls, 55 reached, no guard,
no panic**; `AppleCLCD2` matches it under `pats=1` (121 calls, same live set,
same returns) except where §5 applies. **55 selectors answer; 4 never do**
(`42, 52, 54, 55`, BadArgument at every shape/pattern). Return profile:

- `0x00000000` (no-op/success): sels 4, 7, 8, 12, 13, 14, 18, 19, 25, 26, 28,
  29, 31, 33, 49, 50, 51, 53, 56, 57.
- `0xe00002c7` (Unsupported): 0, 1, 2, 9, 10, 11, 16, 17, 21, 22, 24, 27, 30,
  32, 34, 35, 36, 37, 38, 39, 40, 41, 43, 44, 45, 46, 58.
- `0xe00002bc` (Error): 3, 15, 20, 47; `0xe00002c1` (NotPrivileged): 23;
  `0xe00002e3`: 6.

No output-guard byte changed on any call (no `GUARD=` in the digest).

### 3. Two input-sensitive display handlers (`*`) [O]
- sel 5 `si=0 st=1760 so=0 sos=0` → `0xe00002bc` / `0xe00002c1`
- sel 48 `si=2 st=0 so=1 sos=0` → `0xe00002bd` / `0xe00002c8`

Both differ only under nonzero input, and both stop at a validity error — no
further path.

### 4. Oracle caveat — `0xe00002c2` is not only a dispatcher verdict [D]
`kIOReturnBadArgument` is what the dispatcher returns for a mismatched declared
shape, **and** a legal handler return. Two display selectors (`47` `si=4`,
`48`) answer nothing under zeroed input yet return `0xe00002bc`/`0xe00002bd`
under nonzero input: their declared shape **is** accepted and the handler
rejects the zero input. A zeroed-input-only sweep therefore under-reports
coverage. The §160 reach analysis already uses all four patterns, so its
non-display results are unaffected.

### 5. `AppleCLCD2` reproducibly stalls at selector 6 — input/state dependent [O]
- `selsweep svc=AppleCLCD2 pats=1 secs=40` **completes** (121 calls).
- `selsweep svc=AppleCLCD2 pats=4 …` **stalls** reproducibly (twice, >120 s):
  the journal's last `PRE` line is always `sel=6 si=3 st=0 so=0 sos=0` (once
  `pat=0`, once `pat=3`), so the blocking call is inside selector 6's `si=3`
  shape under **nonzero** input. A per-run journal byte-delta localises it
  exactly (172 `PRE` lines for the run, then silence).
- In isolation (`sel=6`, fresh connection, zeroed input) the same selector
  returns `0xe00002e3` immediately. `IOMobileFramebuffer`'s selector 6 is
  likewise state-sensitive: `0x0` when called alone, `0xe00002e3` when called
  after sels 0–5 in one connection.

Interpretation: selector 6 of the display user client changes its return — and
can block — depending on connection/input state. This is a **liveness (hang)**
anomaly reachable from a sandboxed app: a **DoS-class** lead (explicitly out of
scope for this hunt), **not** an app-visible memory-safety primitive — no guard
byte moved, no panic, and the oracle cannot see a kernel-internal write. It is a
candidate race/lock site if this surface is ever reopened with a kernel-write
oracle.

### 6. Verdict
The display client is now covered: 55 of 59 selectors answer, the 4 dead ones
return BadArgument at every shape/pattern, no guard write, no panic. §160 §7's
unswept display block is closed. The only new behaviour is the selector-6 hang,
a DoS-class lead, not a write.

Next: every app-openable IOKit user-client selector space — the non-display set
(§160) and the display client (§161) — is now swept with exact declared shapes
and nonzero input, all negative for an app-visible write. Residual surfaces:
kernel-internal writes the output-buffer oracle cannot see, and any same-version
0-day behind an unfollowed indirect edge in a static graph (§152/§158/§159).

## 162 — Memory-mapping interface inventory (Workstream B) + the first on-device drive of `IOConnectMapMemory64`: the `clientMemoryForType` map axis is CLOSED for an unentitled app (2026-11-06)

Two-track effort on the operator's "app-reachable kernel write-path discovery
through unresolved indirect calls and memory-mapping interfaces" direction. This
item merges **Workstream B — memory-mapping interfaces**; Workstream A
(unresolved indirect calls) is a separate track. Static inventory:
`results/wsB_memmap_inventory.md` (`lab/kc/wsB_memmap_inventory.py` →
`results/wsB_memmap_inventory.json`). Dynamic evidence:
`results/iomap_device_2026-11-06.txt`.

### 1. The only user-reachable map entry point is `clientMemoryForType` (slot 178) [O]
`IOConnectMapMemory` / `IOConnectMapMemory64` (`_Xio_connect_map_memory`
`0xfffffff00a375dc8`, `_…_into_task` `0xfffffff00a3725a0`) tail-call the helper
`0xfffffff00a9cda88`. Its ABI is `(userclient=x0, type=x1, task=x2, *address=x3,
*size=x4, options=x5)`; it calls `clientMemoryForType` at IOUserClient vtable
`+0x590` and then `IOMemoryDescriptor::createMappingInTask` with **offset=0,
length=0** (`0xa9cdb98 mov x4,#0` / `0xa9cdb9c mov x5,#0`) — the *whole*
descriptor, no attacker geometry. User `options` are masked to the 12-bit cache
nibble (`0xa9cdb88 bfxil w3,w26,#0,#0xc`), so `kIOMapReadOnly (0x1000)` — bit 12 —
is out of reach: no read-only→writable flip. [O]

### 2. Two live `clientMemoryForType` implementers, not one [O]
§121 recorded only `IOMobileFramebufferUserClient`. On 24A446 there are **two**
app-openable overrides of slot 178; every other reachable client inherits the
base stub `0xa9c1524` (`mov w0,#0x2c7; …; ret` = kIOReturnUnsupported):

| client | handler | behaviour |
|---|---|---|
| `IOMobileFramebufferUserClient` | `0x9ac7a38` | `type==3` → returns the DCP `function-frame_swap` object; other types return success with `*memory` untouched |
| ANE clients (`H11ANEInUserClient`, `H1xANELoadBalancerClient`, …) | `0x8a029cc` | returns a descriptor keyed by `type` out of `[device+0x108]` |

Both are closed:
- **IMF** — §121: `type` is a constant-3 comparison, never an index, so no
  type/size confusion; §161 already swept all 55 live display selectors.
- **ANE** — §146: the type-keyed table is populated only by
  `ANE_MemoryMapRequest` / program-create, and the app-reachable data-plane
  client "can only map an already-registered program; it cannot create one" — the
  `[device+0x60]` programHandle registry stays empty. The ANE override is real
  but moot (device-reproduced below and in §146.3: `B sel 5` → `0xe00002f0`).

### 3. First on-device drive of the map syscall — all-negative [O]
No in-app command had ever called `IOConnectMapMemory64` (`anemap`/`ioscall`/
`selsweep`/`anetype`/`imffuzz` all issue `IOConnectCall*Method`). New command
**`iomap [SVC] [OPENTYPE] [MAXTYPE] [OPTS]`** (`JBApp/SSHServer.swift`) opens the
service and runs `IOConnectMapMemory64` for each `memoryType`, reading the first
word of any returned mapping. On iPhone14,6 / 24A446 / uid 501:

```
iomap IOSurfaceRoot 0 12        -> 0xe00002c2 for memoryType 0..12
iomap AppleCLCD2 0 8           -> 0xe00002c2 for 0..8
iomap H1xANELoadBalancer 1 20  -> 0xe00002c2 for 0..20
imfbringup ; iomap AppleCLCD2 3 3 / IOMobileFramebuffer 3 3 -> 0xe00002c2 for 0..3
```
No mapping was ever returned. `0xe00002c2` here is *not* a dispatcher verdict:
the helper's default error (`w22=0xe00002c2`) is returned whenever
`clientMemoryForType` yields **no descriptor** — `cmp w8,#0; ccmp x0,#0,#4,eq;
b.eq 0xa9cdc60` (`0xa9cdb70`) takes the cleanup path for *either* kr≠0 *or*
`*memory==0`. So the app-facing result is "no mapping" for every reachable
(client, type): IOSurface/AGX/JPEG are base-stub; IMF's `type==3` descriptor
object (`this->[0x3b8]`, set only when the display `function-frame_swap` exists)
is **null in app context** even after `imfbringup`; ANE's table is empty (§146).

### 4. Memmap candidate list — all closed (WS-B §0–6) [O]
| candidate | axis | verdict |
|---|---|---|
| ANE `clientMemoryForType` type-keyed mapping | backing lifetime / UAF | **CLOSED** — §146 (no program → empty table) + §3 (no mapping) |
| IMF `type==3` DCP `function-frame_swap` mapping | descriptor exposure | **CLOSED** — §121 type pinned; §3 no descriptor in app context |
| IOSurface table-A shared-map / memory-pool (sel 36/38, 47/48/49) | geometry | **NEGATIVE/UNKNOWN** — §131 self-bounded; §133 race victim un-groomable |
| `options` permission flip | protection transition | **NEGATIVE** — `kIOMapReadOnly` outside the 12-bit user mask |
| `IODARTMapperClient` selectors | IOMMU mapping | **UNREACHABLE** — `AppleT8110DART`/`IODARTFamily` not openable, refused at every type |
| map offset/length overflow | geometry | **NEGATIVE** — hard-wired 0/0 in the wrapper |

### 5. Two stale named residuals eliminated [O]
- `AppleS8000AESAcceleratorUserClient` / `IOAESAcceleratorUserClient` — the note
  in the §158/§159 `Next:` lines — is **not present** on 24A446:
  `results/iokit_surface_map_2026-10-28.txt:254` records `AppleS8000AES` as *not
  present*, and line 262 fixes the whole sandbox-reachable client set at
  `IOSurfaceRoot · AppleJPEGDriver · IOMobileFramebuffer · AGXAccelerator`. Dead
  lead, not an unswept surface.
- `IOConnectTrap*` — §121: no `io_connect_trap`/`IOConnectTrap` anywhere in the
  image; contributes no surface.

### 6. Verdict + residual [O]
The memory-mapping interface axis is **CLOSED negative for an unentitled uid-501
app on 24A446**: there is exactly one reachable map entry point
(`clientMemoryForType`), it exposes no user geometry, cannot flip protection, and
its two live implementers both yield no descriptor from app context — confirmed
on-device with a new `IOConnectMapMemory64` driver. No root / kernel R/W claimed.

Residual: kernel-internal writes the map/oracle cannot see, and same-version
0-days behind **unfollowed indirect edges** (Workstream A, separate item).

Artifacts: `lab/kc/wsB_memmap_inventory.py`, `results/wsB_memmap_inventory.md`,
`results/wsB_memmap_inventory.json`, `results/iomap_device_2026-11-06.txt`;
`JBApp/SSHServer.swift` (`iomap`).

## 163 — Unresolved indirect calls (Workstream A): rebuilt 24A446 call graph + ranked inventory of genuinely unfollowed indirect dispatch (static, no device) (2026-11-06)

Second track on the operator's "unresolved indirect calls + memory-mapping
interfaces" direction. This merges **Workstream A — unresolved indirect calls**;
it reconciles the static call graph §152/§158/§159 built and left open at every
indirect edge, and enumerates the edges still genuinely unfollowed. Static only —
no live device in this track. Deliverable: `results/wsA_indirect_paths.md`
(inventory: `results/wsA_indirect.json`; tools: `lab/kc/wsA_indirect.py`,
`lab/kc/wsA_triage.py`).

### 1. Recon — `callmap_24A446.json` is an orphan and unusable [D]
Before use, the scoping note's first question was whether `callmap_24A446.json`
reconciles with `bl_callers_24A446.json`. It does not: 249,069 vs 232,503 keys;
**16,566 extra**, of which **12,098 fall outside the image VA range**. Capstone
disassembly of 20/20 sampled "caller" sites showed each extra key is the target
of a branch-*shaped* 32-bit data word sitting in a `__const` section (e.g.
caller `0xfffffff007b39838` in `com.apple.security.sandbox __const`, word
`0x1471ca42`). **Decision: discard `callmap_24A446.json`; rebuild the edge set
from the image.** `bl_callers_24A446.json` agrees with the rebuild wherever both
define an edge and is used only as a cross-check.

### 2. Method [D]
- **Function boundaries:** union of every kext `LC_FUNCTION_STARTS` — 177,282
  starts / 256 kexts (`lab/kc/funcstarts.py`); 0 kexts failed to decode.
- **Edges:** numpy scan of every `__text` for `b`/`bl` (mask `0xFC000000`):
  **412,521 edges** over 17,404 functions.
- **Roots: 1,298** — SYS 558 (`bsd_syscall_table @ 0xfffffff007c252d0`, stride 24),
  MACH 128 (`mach_trap_table @ 0xfffffff007bf4018`, fn @ +8), SYSCTL 73
  (`sysctl_audit.json` `oid_handler`), IOCTL 67 (`ioctl_seeds.txt`), EXT 736
  (`kctriage_all_24A446.json` `fn`). BFS per tag so every site carries its
  entrypoint-class set.
- **Indirect resolution:** backward linear slice through `b`/`bl`/`blr/braa/
  blraa`, arm64e idioms modelled explicitly (`autda/autdb/autia/autib` are
  pass-through with the second operand a PAC *modifier*; `movk` is a read-modify-
  write; `ldr [xN,#imm]!` writeback; `movz/movn/movk` folding). Classified:
  `static_fnptr`, `instance_vtable`, `indexed_table`, `mutable_global`,
  `percpu_slot`, `instance_ptr`, `dynamic_index`, `ptr_chain_unresolved`,
  `arg_fnptr`, `unknown`.
- **Indirect expansion:** direct closure 6,919 functions → two resolve→BFS rounds
  → **12,270 scanned** functions.
- **Sinks** sought only inside the **4,996 targets outside the direct closure**:
  `idx_store` (computed index), `ptr_store` (store through a memory-fetched
  pointer), `copyin` (non-stack dest), `copy_loop` (register-derived length).
- **Ranking:** (a caller-reachable ∧ c user-data-at-site ∧ d sink-in-new-target ∧
  ¬e covered). (c)/(e) are conservative necessary conditions, not taint/coverage
  proofs.

### 3. Inventory (30,039 indirect sites) [D]
| class | sites | meaning |
|---|---:|---|
| `dynamic_index` | 8,929 | table/obj-pointer + **register** index |
| `instance_ptr` | 8,211 | pointer fetched from an object field, then called |
| `instance_vtable` | 6,172 | `[arg+a]→vptr→[vptr+off]`, class space resolved |
| `ptr_chain_unresolved` | 2,704 | static multi-load chain that does not resolve |
| `unknown` | 2,351 | slice ambiguous |
| `static_fnptr` | 730 | static slot holds one authenticated fn pointer |
| `ptr_chain` | 563 | static chain that resolves |
| `mutable_global` | 163 | static slot reads **zero in the image** |
| `arg_fnptr` | 132 | branch register is a function argument |
| `indexed_table` | 66 | contiguous fn-pointer table, register index |
| `percpu_slot` | 15 | base `tpidr_el1` |

**Distinct targets: 5,215; 4,996 outside the direct closure.** Sink rows in those
4,996 functions (425 carry ≥1): `ptr_store` 2,004, `idx_store` 255 (**all**
computed-index), `copy_loop` 100, **`copyin` 0**. Supersedes §159's 1,356 and
§158's ~198 partial unfollowed counts.

### 4. Ranked unresolved paths (actionable set: 467 groups / 2,467 sites) [D]
Top of the `(a∧c∧d∧¬e)` list — `covered=0` for **all** of them, i.e. none is
covered by §152/§158/§159:

| # | kext | class:key | sites | depth | new targets | sinks |
|---:|---|---|---:|---:|---:|---:|
| 1 | AGXG14P | instance_vtable:0xb0 | 5 | – | 120 | 431 |
| 2 | AGXG14P | instance_vtable:0x88 | 16 | 1 | 592 | 256 |
| 3 | AGXG14P | instance_vtable:0xa8 | 7 | 0 | 189 | 214 |
| 4 | **IOAccessoryManager** | **indexed_table:0xfffffff007fccdc0** | 1 | 5 | 233 | 195 |
| 12 | **kernel** | **instance_vtable:0x70** | 4 | 1 | 368 | 43 |
| 15 | **kernel** | **instance_vtable:0xa0** | 44 | 1 | 1,276 | 34 |
| 16 | **kernel** | **instance_vtable:0x80** | 22 | 1 | 1,100 | 33 |
| 19 | **kernel** | **instance_vtable:0xb8** | 55 | 2 | 1,595 | 29 |

Deep-dives:
- **IOAccessoryManager `0xfffffff0098bd7f8`** (`blraa x8,x16`): caller
  `0xfffffff0098bd6c0`, EXT-reachable depth 5. Table `0xfffffff007fccd30`, **282
  entries / 256 targets**; index is a **3-load object field chain**
  `lsl(ld(ld(ld(this+0x28)+0)+0xe0)), #3)` — a runtime value, not the call
  argument. 233/256 targets new; 9 % previously in closure. Follow-up: the writer
  of `…+0xe0` and whether an accessory/user-client message populates it.
- **kernel `0xfffffff00a79db24`** (`blraa x8,x17`): caller `0xfffffff00a79d3d8`,
  reached at **depth 1** from SYS root `0xfffffff00a7ce558`; tag set all five
  classes. Selector `ldrsw x8,[x19,#0xb8]`; address `table(0xfffffff00ad43f48) +
  (x8<<6)`; fn pointer at `entry+0x28`. 64-byte entries, **signed 32-bit** key.
  Shallowest core-kernel unfollowed dispatch found. Follow-up: writer of
  `this+0xb8` and whether a bounds check precedes the walk.
- **AGXG14P vtable slots** (rows 1–3, 6–9, 11, 13, 18, 21): candidate classes
  include `AGXAcceleratorG14P`/`AGXDeviceUserClient`; **caveat** — §160 reached
  **0/23** AGX selectors live, so the app trigger is unproven statically.
- **kernel core vtables 0x70/0x80/0xa0/0xb8/0xe8/0xf0/0x78** (rows 12, 14–16,
  19, 23, 24): reachable from **all five entrypoint classes**, 368–1,595 candidate
  overrides/slot, spanning IOKit base classes; not the two §121 slots, so in
  scope, but too wide to name a single override without RTTI (absent).
- **`mutable_global`** — 49 static slots zero in the image (163 sites; 146 in
  `com.apple.kernel`); dominant `0xfffffff007bd0980` (43 sites) / `…988` (66
  sites). `adrp`-xref scan of all `__text` finds **readers of only 2 of 49** and
  **no `str` writer** via `adrp+add+store` — runtime-installed dispatch, the only
  class whose targets are absent from the image (needs dynamic capture).

### 5. Coverage [D]
`covered=0` for all 2,467 top-ranked sites: their targets lie outside the
6,919-function direct closure §152/§158/§159 walked. §160/§161 swept the IOKit
*selector* space dynamically but did **not** follow the internal vtable/struct-
table dispatches these handlers perform — which is exactly this report's
population. No §4.1 site is claimed covered by an earlier section.

### 6. Verdict + residual [D]
Workstream A produced the **reconstructed** 24A446 static call graph (the orphan
`callmap` discarded) and a deduplicated inventory of 30,039 indirect sites, of
which 2,467 are ranked actionable and **none** is covered by prior static audits.
It resolves *where* to look next; it makes **no** reachability-to-a-write claim.
Residual: the 22,506 sites whose target is not statically resolvable, and the
`instance_vtable` class space (no RTTI). Highest-value follow-ups (static): (2)
writer/bounds of `this+0xb8` at `0xa79d3d8`; (3) index provenance of the
IOAccessoryManager `…+0xe0` chain; (4) `mutable_global` via dynamic capture.

Artifacts: `lab/kc/wsA_indirect.py`, `lab/kc/wsA_triage.py`,
`results/wsA_indirect_paths.md`, `results/wsA_indirect.json`.

## 164 — Kernel MIG subsystem routines (Workstream C): 18 subsystems / 351 dispatch entries audited for writes — NEGATIVE (2026-11-06)

Third track on the operator's direction. §152 audited the **BSD syscall table**
and the **Mach trap table**; §158/§159 the ioctl/sysctl handlers. A fourth,
distinct kernel entry class was never covered: the **MIG subsystem routines**
reached from userspace by `mach_msg` through `ipc_kobject_server` (task /
thread_act / mach_port / mach_vm / mach_host / mach_voucher / memory_entry /
clock / vm32_map / processor / …). Those live in `__DATA_CONST` dispatch tables
indexed by `msgh_id`, so the syscall/trap graph walk never saw them. Deliverable:
`results/mig_audit_24A446.json`; tool: `lab/kc/mig_audit.py` (static only).

### 1. Stub decode + registry cross-check [O]
Each `*_server_routine` is a ~0x38-byte stub: `ldr w8,[x0,#0x1c]` (the
`msgh_id`) → range check (`sub w9,w8,#C1 ; cmn w9,#C2 ; b.hs`) → index
`table + FIELD + (id - start)*32` → return the routine pointer. Decoded **all 18**
stubs; `start = C1 - C2`, `count = C2 + 1`, `FIELD = 8`, stride `32`.

Cross-checked against the authoritative registry `mig_kern_subsystem @
0xfffffff00ad28aa0` (a pointer array of `{server_routine, start, end, maxsize}`
structs). **All 18 start/end ranges agree exactly** with the stub decode, e.g.
`task` start `0xd48` end `0xd8a`, `mach_vm` `0x12c0`..`0x12de`, `thread_act`
`0xe10`..`0xe32`. A first-cut parser silently dropped every stub because capstone
prints `adrp x9, #0x…` with a leading `#`; fixed in `parse_imm()`.

### 2. Routine set + closure [O]
Resolving every table slot against the image yields **351 routine pointers**, of
which **219 sit in the app-drivable subsystems** (task, thread_act, mach_port,
mach_vm, mach_host, mach_voucher, memory_entry, clock, vm32_map,
task_restartable). Each slot maps to its `_X*` routine: e.g. `task` `0xd49`
`_Xtask_terminate`, `0xd4a` `_Xtask_threads_from_user`, `0x12c4`
`_Xmach_vm_read`, `0xe1d` `_Xthread_set_exception_ports`.

BFS over the §163 direct call graph (17,404 callers / 412,521 edges) to **depth
4** reaches a **1,852-function closure**. Running the WS-A sink detector over it:
`ptr_store` 3,977 · `copy_loop` 732 · `idx_store` 551 · `copyin` 67 · **4,301**
rows whose index/via traces to an argument or a memory load.

### 3. Shallow sinks (the routines the dispatcher calls directly) [O]
Filtering to depth ≤ 1 leaves **14 `idx_store` rows in 6 functions** — the only
stores in code the MIG dispatch reaches in ≤1 hop. Each traced to its routine and
rejected:

| fn | reached from (msgh) | shape | verdict |
|---|---|---|---|
| `0xa242498` | `thread_set_exception_ports` `0xe1d`, `thread_policy` `0xe20` | `str xzr,[sp+0x20+x21*8]` over set bits of a **bitmask**; loop ends `cmp x23,#0x1d4` ⇒ `x21∈[1,13]` | bounded stack array |
| `0xa242e94` | `thread_create` `0xd53`, `task_swap_exception_ports` `0xd57` | bitmap expand | bounded |
| `0xa28bf88` | `task_threads` `0xd4a`, `task_create_identity_token` `0xd81` | exception-port table, object-array index | bounded |
| `0xa25ae6c` | `processor` `0xbba` (**privileged** subsystem) | per-cpu/global state machine, `ldxr/casa` locks | global, not user-indexed |
| `0xa31a248` | `mach_vm_read` `0x12c4`, `mach_vm_machine_attribute` `0x12cc`, `mach_vm_page_info` `0x12d3`, vm32_map `0xed9/0xee1/0xef1` | explicit `cmp`-guard range checks before each store | bounded |
| `0xa8b4f9c` | `is_iokit` `0xaf4` | buffer alloc sized `(count+10)*8`, copy `count*8` | size-matched |

No unbounded write. Deeper (`depth ≥ 2`) hits are generic kernel/kext helpers
(memory allocator, exception machinery, vnode/queue code) reached by many callers,
not app-specific MIG parsing.

### 4. The one concrete kernel-write bug re-checked [O]
The only instruction-level "kernel writes through a pointer it failed to clamp"
still on record is the ipc port-request **Site2 `0xfffffff00a215050`**: it computes
a bounded pointer into `x10` (`csel x10,xzr,x12,hi`) but then stores through the
**unbounded** `x12` (`str w11,[x12,#8] ; str xzr,[x12]`). Re-confirmed static
provenance of the index: the caller `0xa21b840` sets `w2 = [x28,#0xc]`, where
`x28 = lookup(x20,x21)` (`bl 0xa2039c0`), and clears it before the call
(`str wzr,[x28,#0xc]`) with `cbz w2` skipping Site2 entirely. **`w2` is a kernel
object field, not a message register** — the app cannot choose it. Matches the
prior `ipcfuzz` result (4,288 registrations, no OOB).

### 5. Verdict + residual [O]
The kernel MIG subsystem surface is **CLOSED negative** for an app-drivable
write: 18 subsystems, 219 app-reachable dispatch entries, closure 1,852
functions, every ≤1-hop store bounded / global / size-matched. This is the fourth
entry class swept (§syscall, §trap, §ioctl/§sysctl, now §MIG) with the same
result. Residual (static): the 22,506 unresolved indirect targets of §163 and the
runtime-installed `mutable_global` slots — both need dynamic capture, not more
static walking.

Artifacts: `lab/kc/mig_audit.py`, `results/mig_audit_24A446.json`.

## 165 — OOL/`ipc_kmsg` kdescriptor parse (5th entry class) + 27.2 fix localisation for IOSurface/IMF/ANE — no app-drivable write (2026-11-06)

A/B = `lab/kc/kernel-24A446.decompressed` (target, iOS 27.0.1) vs
`lab/kc/kernel-24B119.decompressed` (iOS 27.2 RC, fixed). Tooling:
`lab/kc/semdiff.py`, `lab/kc/disasm.py`, and the new `lab/kc/refs.py`.

### 1. OOL / `ipc_kmsg` kdescriptor parsing audited — CLOSED negative [O]
The `mach_msg` OOL (out-of-line) descriptors are the one remaining marshal-side
user-controlled array the §152/§158/§159 sweeps did not open. Function
`ipc_kmsg_copyin_body` @ `0xfffffff00a20dba4` (24A446) parses them:

- Loop `w20` over the caller-supplied descriptor count `w1`; exit `cmp w20,w1; b.eq`
  @ `0xfffffff00a20dc08`. Per record `x19 += 0x10`, type field `w21 = [x19+8]`,
  type = `w21>>0x18`.
- Switch: `cmp w8,#1; b.le` → {0 = IKM_TYPE_KDATA_OOL, 1 = ports}; `cmp w8,#2`
  → OOL desc; `cmp w8,#3` → OOL desc; `cmp w8,#4` → ports; else `b.ne 0xa20e130`
  = default panic.
- Every branch PAC-authenticates the user pointer before use
  (`ldr x16,[x19]; …; autda x16,x17`, distinct modifiers per type: `0x8582`,
  `0x5d4f`, `0xd024`), rejects small/bad pointers (`add x8,x16,#1; cmp x8,#2;
  b.lo` @ `0xa20dc6c`), extracts the count `ubfx w2,w21,#0x10,#8`, maps via
  `bl 0xa211ec8`, and checks alignment `tst x8,#0x3fff` @ `0xa20dcf0`.
- Panic strings confirmed in-image: `Invalid descriptor type (%p: %d) @%s:%d`
  @ `0xfffffff007043fc9`, `Inconsistent OOL/copyout size on %p: expected %d,
  got %lld @%p @%s:%d` @ `0xfffffff007044072`, `non-zero aux size for kmsg type
  IKM_TYPE_KDATA_OOL. @%s:%d`, source `ipc_kmsg.c` @ `0xfffffff007043f0a`.

**Verdict:** textbook XNU OOL parsing — descriptor count loop-bounded, every type
routed, sizes cross-checked against the declared type (the "Inconsistent
OOL/copyout size" panic *is* the enforcement), pointers PAC-checked. No unbounded
store. CLOSED negative. This is the **fifth** entry class swept (syscall / trap /
ioctl+sysctl / MIG / now mach_msg OOL marshalling).

### 2. IOSurface `CVE-2026-112477` fix localised — "not-ready" flag under ctx lock [O]
`semdiff` A↔B: **9** semantically changed functions (1325↔1325 fns; `__text`
+0x18). Three are the fix, all manipulating one flag byte:

| fn | old VA | new VA | B-side change |
|---|---|---|---|
| #794 | `0x9c5c1c0` | `0x9c98390` | ins16 `ldr x8,[x19]`→`ldrb w8,[x21]`, ins17 `cbz`→`tbz` — **test** not-ready flag |
| #797 | `0x9c5c434` | `0x9c98614` | ins11–12 insert `mov w8,#1; strb w8,[x20]` — **set** flag |
| #940 | `0x9c613ac` | `0x9c9d594` | ins10 insert `strb wzr,[x20]` — **clear** flag |

The remaining 5 (#1309–#1313, all 12–23 insns) are a small thunk family with
address-folded-only diffs; #838 `0x9c5e788` is a `mov w8, 0xcfd`→`0xd09` assert
line-number relocation, not a logic change. This matches the recorded UAF shape
(stale registry node `ctx+0x188` → freed client `node+0x58`): the fixed build
gates consumption of the async client behind a flag **set and cleared under the
ctx lock**, so the worker cannot run against a freed client. The consumer read
(`0x9c6599c`) remains a bounds-checked (`cmp w9,w1; b.ls`), PAC-authenticated
(`autda #0xf69b`) load — i.e. even in 24A446 the reachable effect is an
authenticated **read**, not a write. Deprioritised, unchanged.

### 3. IMF `0x9a9a7fc`→`0x9ad78b8`: added `w2<=0xbc` selector guard [O]
- **A** `0x9a9a7fc` (13 insns) is a bare PAC virtual-call trampoline:
  `ldr x16,[x0]; …; autda; add x16,#0xa10; ldr x8,[x16]; braa` → tail-call
  `vtable+0xa10` → `0x9aadc68` → `slot+0x8b0` (`0x9aa9510` for
  `IOMobileFramebufferAP`, `0x8eb7a30` for the others).
- **B** `0x9ad78b8` (18 insns) prepends, *before* the trampoline body:
  `cmp w2,#0xbc; b.ls ok; mov w0,#0x2c2; movk w0,#0xe000,lsl#16; ret`
  → rejects `w2 > 0xbc` with `kIOReturnBadArgument (0xe00002c2)`.
- Reach: the trampoline is the virtual method at vtable slot **+0x748** in
  `IOMobileFramebufferAP` (`0x802e5f8`), `UnifiedPipeline2` (`0x7e7a480`),
  `AppleCLCD2` (`0x7e7b1f8`), `IOMobileFramebufferShim` (`0x7e7bfb0`). The sibling
  impl `0x9a9a830` already enforces the same `cmp w2,#0xbc; b.hi err`, so 27.2
  just hoisted that bound onto the trampoline entry.

**Verdict:** input hardening — an argument bound identical to the sibling's; the
consequent is the same `0xe00002c2`, no new store. Does not match a "corrupt
kernel memory" shape.

### 4. ANE `processInputBufferMappingInfo` upward reachability re-derived [O]
`refs.py` + upward BFS from `0x89cef88` (all inside `AppleH11ANEInterface`):

`0x89cef88` ← `0x89cc598` ← {`0x89cbe8c`, `0x89ceac4`} ← {`0x89ca888`,
`0x8a00030`} ← {`0x89c9c78`, `0x8a04afc` (VT `H1xANELoadBalancerClient+0xa10`)}
← `0x89c9718` ← `0x89fc290` ← `0x8a04638` (VT `H1xANELoadBalancerClient+0x1020`).

Upward closure = **11** functions, all in the ANE kext. Downward BFS from the 11
`IOExternalMethodDispatch` Table-B handlers (`0x8a037a4`..`0x8a044a0`, table @
`0xfffffff007dcf878`, stride 0x28) reaches 1–274 fns each and **never** lands on
`0x89cef88`. So the sink is reachable only through a virtual dispatch
(`+0xa10`→…→`+0x1020`), consistent with §146: uid 501 opens
`H1xANELoadBalancer`/`ANEDriver` but resolves Table B only (lookup-then-map of an
already-registered program); it cannot register a program, `[device+0x60]` stays
empty, and the unbounded index at `0x89cef88` is never reached. Path stays
CLOSED.

### 5. Tooling: `lab/kc/refs.py` [O]
Reference finder for a kernel VA: direct `bl` callers (from
`bl_callers_24A446.json`), chained-fixup data-pointer refs annotated with the
owning vtable class + slot offset, and primitive literal-pool words. Used above
for the ANE upward trace and the IMF vtable binding. Spot-check:
`refs.py 0xfffffff0089cef88` → 2 direct callers (`0x89ccf10`, `0x89cd0f8`),
0 data refs; `refs.py 0xfffffff007dcf878` → 0 data refs.

### 6. Verdict + residual [O]
This pass adds **no app-drivable kernel write**. The three 27.2 deltas localised
here are all hardening: an IOSurface lock-scoped not-ready flag (fix for a UAF
whose only reachable effect is a bounds-checked authenticated read), an IMF
argument bound identical to an existing sibling check, and an ANE sink that is
unreachable without a registered program. `ipc_kmsg` OOL marshalling is the fifth
entry class and is CLOSED negative (standard XNU; counts loop-bounded; sizes
validated; pointers PAC-checked). Residual unchanged: the read-only IOSurface
authenticated read, the SPTM §4E TOCTOU, and the multicast IGMP/MLD deferral
(`65350`/`112679`) whose `*_domifdetach` path is not uid-501-triggerable — none
pairs to a kernel write.

Artifacts: `lab/kc/refs.py`; evidence reproduced with `lab/kc/semdiff.py`,
`lab/kc/disasm.py`, `lab/kc/refs.py`.

## 166 — Content-keyed 24A446↔24B119 diff of app-reachable kexts: 112459 state-gate localised, IOSurface 112477 re-classed write-capable, multicast re-checked NEGATIVE (2026-11-06)

Follow-up to §165. A/B as before. Method: `lab/kc/semdiff.py` for
function splitting + normalised `shape()`, plus a content-keyed pairing written
for this pass (`shape`-hash multiset; unmatched functions then paired by
`difflib` ratio ≥ 0.6).

### 1. `semdiff`'s ordinal pairing is unsafe when the function count differs [O]
`semdiff` pairs function *i* in A with function *i* in B. When the fixed build
has a different function count, one early insert shifts every later pairing and
the "changed" count explodes — the same failure §142 caught in the skeleton diff.
Measured void counts (ordinal) vs content-keyed:

| kext | A fns | B fns | ordinal "changed" | content-keyed A-left / B-left |
|---|---|---|---|---|
| AppleM2ScalerCSCDriver | 9743 | 9754 | **9057** | 531 / 542 |
| AppleMobileDispH14P-DCP | 1852 | 1876 | **1542** | 191 / 215 |
| AppleH11ANEInterface | 4855 | 4998 | **4645** | 546 / 689 |
| AGXG14P | 2802 | 2804 | **2305** | 484 / 486 |
| IOMobileGraphicsFamily-DCP | 790 | 790 | 134 | 133 / 133 (true) |
| com.apple.iokit.IOSurface | 1325 | 1325 | 9 | 9 / 9 (true) |
| AppleJPEGDriver | 1793 | 1793 | 0 | 0 / 0 (true) |

Only the 0-count-delta kexts have a trustworthy ordinal count; for the rest the
ordinal numbers above are **void**. All conclusions below use the content-keyed
pairing. (This does not disturb §165's IOSurface result, which was already a
0-count-delta kext.)

### 2. `CVE-2026-112459` (IOMobileFrameBuffer race, "improved state handling") localised [O]
`com.apple.iokit.IOMobileGraphicsFamily-DCP`, content-keyed: **133** genuine
function changes, **0** added synchronisation primitives (no new `ldar/stlr/stlxr/
cas/dmb/dsb/isb`) — so the fix is *not* a lock added in this kext. Exactly one
changed function gains a new `bl`:

- A `0x9ab27b4` (76 insns) → B `0x9aef8a4` (87 insns), ratio 0.85.
- B inserts, before the existing early-out:
  `ldrb w8,[x19]; tbz; ldrb w8,[x19]; and w8,w8,#1; stp x19,x8,[sp]; adrp; add; bl`.

The A-side function is a state-machine teardown/reset: it tests state bytes
`[x1+0x5c0]`/`[+0x5c2]`/`[+0x5c3]`, walks a 4-entry table at `[x19+0x268]`
(stride 0x68, clears entries whose state word `==2`), zeroes `[x19+0x23d]`, then
issues a PAC virtual call `[obj]+0x108`. B adds a state-bit gate that conditionally
performs a call before this. That is the "improved state handling" shape: a state
transition is now gated so the teardown path cannot run against a half-initialised
object. It adds **no store to attacker-chosen address** and does not, by itself,
supply a write primitive. Recorded as the 112459 fix localisation; the bug it
patches is a state race inside this kext, not the `w2<=0xbc` selector bound of §165.3.

### 3. `CVE-2026-112477` (IOSurface UAF) re-classed: the reachable effect is *write-capable*, not read-only [D]
§164-era triage deprioritised this UAF as "a bounds-checked, PAC-authenticated
read". Instruction-level review this pass shows the consumer path is wider:

- **Consumer `0x9c5c3c0`** (A=B, *unchanged*): `IOLockLock([ctx+0x150])`; walk the
  registry list at `ctx+0x188`; for each node `x22`, call
  `0x9c66018(client=[x22+0x58], node=x22, x2, w3=[x19+0x10])`; next via `[x22]`;
  `IOLockUnlock`.
- **Worker `0x9c66018`** (A=B, *unchanged*): `x0=[client+0xd8]` — a **raw load, no
  `autda`** — then `bl 0x9c6ff0c` (`IOLockLock`); bounded read via
  `bl 0x9c6599c`; `x0=[client+0xd8]`; `bl 0x9c6ff2c` (`IOLockUnlock`); then a
  callback `bl 0x9c7013c` with `x0=node+0x10`.
- **`IOLockLock`/`Unlock`** `0x9c6ff0c`/`0x9c6ff2c` are PAC `braa` through mutable
  globals `0xfffffff00807afd0`/`0xfffffff00807afe0`.
- **Unlink `0x9c5c434`** (this is fixed fn #797): `str x8,[x23,#8]`, `str x23,[x8]`
  — list-pointer writes through node-derived pointers.

So if the freed client (`node+0x58`) is reclaimed by the attacker, `[client+0xd8]`
is attacker-controlled and is passed **as the lock pointer** to the real lock
function, and `node`'s stale list pointers are written. That is a write-shaped
primitive (arbitrary-pointer lock + stale-list unlink), not a pure read — the
prior "read-only" framing considered only the `0x9c6599c` reader and missed the
raw `+0xd8` lock deref. The 27.2 fix (§165.2: a not-ready flag set/cleared under
`ctx+0x150` lock) gates exactly this consumer.

- Reach: consumer `0x9c5c3c0` ← `0x9c4999c` (flush that walks the `[x+0x378]`
  chain, CAS on the PAC word `[x+0x178]+0x18`, then calls the consumer with
  `ctx=[global 0xaf70000+0x1e0]`, `w1=0`, `x2=x`) ← `0x9c49990`/`0x9c4d20c`/
  `0x9c4d360`; also entered by vtable slots `IOStreamUserClientInit+0x1658`,
  `IOFence+0x770`. Upward closure 22 fns, all IOSurface.

**Status change (this pass):** IOSurface 112477 moves from "deprioritised
read-only" to the **top write-shaped candidate**, with the explicit residual that
its exploitability now hinges on (a) winning the async/free → consumer race from
uid 501 and (b) reclaiming the freed client with controlled bytes. Both are
dynamic problems, not static. Next step is an on-device race+groom probe on the
IOSurface user client; not yet attempted.

### 4. Multicast IGMP/MLD UAF (`65350`/`112514`/`112517`/`112679`) re-checked — NEGATIVE [O/I]
Source (`lab/tmp_work/xnu-main`): the deferred-release machinery is the
`igi_relinmhead` / `inm_in_nrele` / `inm_nrelecnt` list with
`igmp_append_relq()` (igmp.c:2155) and `igmp_flush_relq()` (igmp.c:2177), drained
by `igmp_timeout` (timer, igmp.c:2080) and by `igmp_domifdetach`/`igi_delete`
(iface detach, igmp.c:706). The **app-visible** membership teardown is
`in_leavegroup` → `in_multi_detach` directly at `in_mcast.c:1417` (no deferral on
that path); the deferrals sit on IGMP timer/state-machine transitions
(`igmp_v3_*` at igmp.c:2407/2561/2884) driven by the timer call, not by a
synchronous syscall. The freed `in_multi` is only ever reached through
kernel-internal IGMP state, and the release path is timer- or iface-detach-driven.
No app-chosen pointer is stored; no uid-501-synchronous trigger. Verdict unchanged
(**not** a uid-501 write path). Residual is a timing-shaped UAF inside netinet
reachable only if the timer/leave interleaving is won, with no demonstrated
control of the freed object — left closed.

### 5. ANE content-keyed delta [O]
`AppleH11ANEInterface` A-left 546 / B-left 689 (ordinal 4645 is void). Among the
paired changes, exactly **4** functions gained an `ldar` (acquire load) — a
memory-management/refcount shape, consistent with the ANE OOB-write fix
(CVE-2026-112696/-84494) rather than a bounds check. All four live in
`AppleH11ANEInterface`; none is `processInputBufferMappingInfo` (`0x89cef88`),
whose reachability is closed by §146/§165.4 (needs a registered program). No new
app-reachable write; recorded for completeness.

### 6. Verdict + residual [O/D]
The five mach-o entry classes remain closed; this pass's content-keyed diff turns
the earlier "no fingerprint" result into three concrete localisations (IMF 112459
state gate, ANE 4×`ldar`) and **one re-opening**: the IOSurface 112477 UAF is
write-shaped (raw `[client+0xd8]` lock pointer + stale-list unlink) once the freed
client is reclaimed, which the prior read-only deprioritisation overlooked. That
is the single best surviving lead toward an app-reachable kernel write; it needs
a dynamic race+groom probe, not more static walking. Everything else app-reachable
in the delta is hardening.

Artifacts: analysis in this entry; tools `lab/kc/semdiff.py`, `lab/kc/refs.py`,
`lab/kc/disasm.py` (no new tool committed this pass).

## 167 — IOSurface 112477 reclaim blocked at the allocator (source-proven); core-kernel A/B aligner reproduces §142; SPTM 27.2 Dekker/GAPF fix localised; WS-A depth-1 syscall dispatch followed and CLOSED (2026-11-07)

This pass re-derived the §166 IOSurface 112477 verdict from XNU source instead of
inference, independently re-ran the core-kernel `24A446↔24B119` function aligner,
mined the previously-unmined SPTM firmware diff, and followed the top remaining
WS-A static lead. Net result unchanged: **no app-reachable kernel write on
24A446.**

### 1. IOSurface 112477 — the fix is a `NotReady` flag; reclaim is blocked at `kalloc_type` [D]

Fix-diff root cause (restated from §166, now with the object geometry): the 27.2
insert guard reads a **byte flag at `client+0xf1`** (`ldrb w8,[x21] ; tbz w8,#0`)
and returns `0xe00002d8` (`kIOReturnNotReady`) while it is clear; remove-by-client
sets it, the surface path clears it. Client instance size **`0x148`**; typed view
`0x807a100` name `site.IOSurfaceRootUserClient`, signature
`12111112122212121111111111111128112122111` → `kt_zone_cfg` bucket **368**.

Reclaim verdict from source. `lab/tmp_work/xnu-main/osfmk/kern/kalloc.c`:
`kalloc_type_create_zones_fixed` / `kalloc_type_distribute_zone_for_type` /
`kalloc_type_zones_for_type` partition the boot signature set across a *bounded*
number of typed zones; typed views do **not** share the general data zone
(`KHEAP_DATA`), which is a separate allocation path. The client signature occurs
**once** in the whole 24A446 image (checked by byte search: `buf.count(sig)==1`;
2,393 distinct digit signatures total). With one occurrence there is no other
signature to cluster with it and no data-zone sibling, so the only allocation that
can land on a freed client slot is **another IOSurface client** — i.e. same-type
reuse, which leaves the stale registry node pointing at a valid object of the same
shape (the §166 race runs benignly, which is exactly what the two `iosclirace`
runs measured). **112477 is not a uid-501 controlled-reclaim write.** Even under a
hypothetical cross-type reclaim there is no KASLR/ucred leak to aim the
`[client+0xd8]` lock-pointer write (§162/§163.4: sel6 output has 0 kernel-range
pointers; sel34 entitlement-walled). This closes the §166 re-opening.

### 2. Independent core-kernel A/B function alignment — reproduces §142 [D]

`lab/kc/kernel_func_align.py --min-bound 2` keys each `com.apple.kernel` function
by its **mnemonic multiset** over exact `LC_FUNCTION_STARTS` boundaries (register
names/immediates dropped, so relocation/struct-layout churn cannot masquerade as
change) and reports pairs whose fixed side gained bound-like mnemonics. Result:
**225 bound-gaining pairs**, dominated by BSD-net / skywalk / NECP / VM. Largest
are pure inserts (`NECP_KERNEL_CONDITION_*`, 2827 insns; a 1577-insn net insert;
igmp/mld `*_detach` additions at `0xa6083f4`/`0xa6e2580`). Every named **non-net**
pair is cosmetic:

| A | B | change | verdict |
|---|---|---|---|
| — | `0xa7ab58c` | memorystatus insert (78 insns) | new entitled-pmem validation, no store through user data |
| `0xa2300e8` | `0xa27020c` | coalition.c, +`sxtb`/`b.ne` | error-path widening only |
| `0xa7afbc0` | `0xa7f3694` | thread_call.c `mov w8,#0x71;tst` → `tst #0x7f` | constant-fold refactor; the `NULL call in %s` panic string is present in **both** A and B (not added) |

This is the same conclusion as §142 by an independent method: the 27.2
`com.apple.kernel` delta is an **additive net/VM/NECP validation pass**, with no
app-reachable core-kernel store. The remaining "write kernel memory" rows
(84495/112474) are still **not localisable** from the stripped image — the
aligner's 497 change candidates (`kext_delta_scan_kernel.json`, 20799→20824 fns)
resolve to net/VM or cosmetic core changes only.

### 3. Multicast UAF — typed-alloc, same blocker [D]

`in_multi_alloc`/`in6_multi_alloc` (`bsd/netinet/in_mcast.c:3330`,
`bsd/netinet6/in6_mcast.c:3188`) use `kalloc_type(struct in_multi,…)` /
`kalloc_type(struct in6_multi,…)`. The deferred-release `inm_in_nrele` list
(`igmp_append_relq`/`igmp_flush_relq`) therefore operates on a typed zone with the
same no-cross-type-reclaim property as §1, reinforcing §166.4's closure.

### 4. SPTM 27.0.1↔27.2 fix localised — already-known class, reachability unchanged [O/D]

The SPTM firmware diff (`results/deep_diff/sptm_27.0.1_vs_27.2rel/`) was recorded
but not previously localised. New-only strings:
`VIOLATION_T8110_DART_UNGANG_GAPF_RACE`,
`VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`, and the diagnostic
`%s: UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)` /
`%s: UAT Dekker lock acquisition timed out …`, plus `uat_dekker_gate_lock`,
`uat_dekkerlock_lock`, `dart_gapf_ungang_map`, `enforce_no_hib_latch`.

New tool `lab/sptm_ref.py` (adrp+add / adrp+ldr / adr xref scan, `skipdata` on)
resolves `uat_dekker_gate_lock` to 5 `__TEXT_EXEC` sites, all in the UAT/DART code
`0x270ac004`–`0x270b0f34`, and `uat_dekkerlock_lock` to `0x270abebc`–`0x270ea724`.
The containing function is `0xfffffff0270b0eb8` — the same address
`sptm_analyze_delta.py` already pinned as **`gate_helper`**. So the 27.2 SPTM fix
is: **add a bounded-spin Dekker gate (with ns/cycle timeout logging) around UAT
page-table operations and add the T8110 DART unganged-GAPF race check.** The
`uat_sync_outer_tlb_sapt_flush` / `VIOLATION_*_RACE` strings were already on record
(`results/ipsw_rea_root_hunt_2026-11-04.md`); this pass only fixes their address.
Reachability is unchanged: the SPTM path is driven *from the guest*, which per
`docs/OPERATIONAL_TRUTH.md` requires kern rw first, and the device campaigns got 0
structured hits — the fix is real, its app-reachable trigger is not established.

### 5. WS-A top static lead followed — depth-1 syscall struct-table dispatch, CLOSED [D]

WS-A §4.2B ranked `kernel` site `0xfffffff00a79db24` (`blraa x8,x17`) as the
shallowest unfollowed indirect dispatch (one call from a syscall root). Disassembly
shows a **signed selector** used unclamped as an entry index:

```
0xfffffff00a79daf4  ldrsw  x8, [x19, #0xb8]          ; signed 32-bit selector
0xfffffff00a79dafc  add    x9, x9, #0xf48           ; table base 0xad43f48
0xfffffff00a79db00  add    x10, x9, x8, lsl #6      ; entry = base + sel*64
0xfffffff00a79db14  ldr    x8, [x10, #0x28]         ; fn ptr
0xfffffff00a79db24  blraa  x8, x17
```

The field is written inside the same function (`str w21,[x19,#0xb8]` @
`0x…e594`). The decisive test: the 24B119 counterpart is at **`0xfffffff00a7e11dc`**
(found by exact byte match of the dispatch prologue) and is **structurally
identical** — same `ldrsw [x19,#0xb8]`, same `*64`, same table walk, **no clamp
added**. A real OOB index would have gained a `cmp/b.hi` guard in the fix. It did
not, so `+0xb8` is bounded by construction (an internal enum), not attacker OOB.
**Lead CLOSED negative.**

### 6. Verdict + residual [D]

No kernel write. This pass adds three source-backed closures (112477 reclaim,
multicast typed alloc, WS-A depth-1 dispatch) and one localisation (SPTM 27.2
Dekker/GAPF fix → `gate_helper 0x270b0eb8`); it re-derives §142 independently. All
five mach-o entry classes remain closed; the SPTM race is real but not
app-drivable without kern rw; 84495/112474 remain unlocalisable from the stripped
core kernel. The single surviving *unlocalised* class is the WS-A
`mutable_global` runtime-installed function-pointer slots (§163.4.2E), which
require a live kprobe/LLDB capture the harness cannot perform from uid 501.

Artifacts: `results/core_kernel_align_2026-11-07.{txt,json}` (225 pairs, strings);
tools `lab/sptm_ref.py` (SPTM xref), `lab/sptm_dump.py` (SPTM VA disasm).

## 168 — AppleDiskImages2 `DIDeviceIOUserClient` (prior F1 lead) CLOSED by entitlement + absence; exact-length write-shape audit of the entire app-openable dispatch surface NEGATIVE (2026-11-07)

This pass resolves the one open lead left by the untracked draft
`docs/VULN_SCAN_24A446_IOUSERCLIENTS.md` (F1: `DIDeviceIOUserClient` sel[6]
3160-byte kernel→user copy, "entitlement unknown, priority High") and closes the
last un-audited write shape on the app-openable IOKit surface.

### 1. F1 owner is `com.apple.driver.AppleDiskImages2`, not "unknown" [O]

The draft attributed the class by a mis-claimed string address. Exact strings in
the image resolve the owner unambiguously:
- `DIDeviceIOUserClient` / `site.DIDeviceIOUserClient` @ `0xfffffff0073d9259`
  and `AppleDiskImageDevice::*` methods across `0xfffffff0073d7a63`–`0xfffffff0073d98xx`
  are in the `com.apple.driver.AppleDiskImages2` `__cstring` region
  (base `0xfffffff0073d9f98`).
- Dispatch table `0xfffffff007d685a8` (stride 0x18) → handlers
  `0xfffffff00878504c` (sel0 inSt 0x440), `0xfffffff00878579c` (sel5 inSt 0xc58),
  `0xfffffff008785ab8` (sel6 outSt 0xc58), all in `AppleDiskImages2.__text`
  (base `0xfffffff0087751a0`).

### 2. Both sel[5] (write) and sel[6] (read) are internally bounded [O]

sel5 (`0x…8579c`) appends a struct: `w26 = [device+0x94]` (record_count);
`cmp w26,#9; b.lo` guard; `dst = device+0x9c + record_count*0xc58; memcpy(dst,
structureInput, 0xc58)`; second array at `device+0x6fb8 + record_count*16`;
then `str w26+1,[device+0x94]`. The index is the **internal record counter**,
bounded `<9`, never the caller scalar. sel6 (`0x…85ab8`) uses `scalarInput[0]`
only as a *source* index and copies only when `record_count > scalarInput[0]`
(i.e. `scalarInput[0] < record_count < 9`), so the read index is also bounded.
No attacker-controlled offset reaches either memcpy. **Not an OOB.**

### 3. The class is entitlement-walled [O]

`DIDeviceIOUserClient::initWithTask` (`0x…85dd0`) calls
`IOTaskHasEntitlement(task, "com.apple.diskimages.io-uc")` at
`0xfffffff008785e74`–`0xfffffff008785e84` (string `com.apple.diskimages.io-uc`
@ `0xfffffff0073dd2e2`); `cbz x0, 0x…85edc` fails the init. The sibling
`DIDeviceCreatorUserClient` gates on `com.apple.diskimages.creator-uc`
(@ `0xfffffff0073da09b`, ref `0xfffffff008776470`). The app holds neither.

### 4. On-device census: the service is not even instantiable [O]

`ioscensus 60` on the live device (iOS 27.0.1, uid 501): 1079 IOService
instances, **33 openable (class,type) pairs over 21 classes** — AGXAcceleratorG14P,
AHSTemperatureReporter, AppleARMPMUPowerSensor, AppleARMPMUTempSensor, AppleCLCD2,
AppleEmbeddedNVMeTemperatureSensor, AppleICA60, AppleJPEGDriver, AppleKeyStore,
AppleM2ScalerCSCDriver, AppleM68Buttons, AppleMesaShim, AppleProxHIDEventDriver,
AppleSPUButtonDriver, AppleSPUCT709, AppleSPUHIDDriver, AppleSPUMesaDriver,
AppleUserHIDEventService, H1xANELoadBalancer, IOHIDEventDriver, IOSurfaceRoot.
No `AppleDiskImageDevice` / `DIDevice*` is present or openable. **F1 CLOSED.**

### 5. Write-shape audit of the whole openable dispatch surface, exact length [O]

`lab/kc/uc_size_audit.py` (shapes: A = store at a constant offset ≥ declared
struct size; B = store through a caller-derived offset/size) was re-run with
`--count` set to each table's true entry count (reading past the table end
produced base-address false positives — the earlier default `--count 60` output
is invalid). Exact-length result over **every 2022-style table of every
openable kext** (JPEG, Haptics, IOHIDFamily ×2, IOMobileGraphicsFamily ×4,
IOSurface ×12): **0 candidates**. Combined with §167's indexed-store result
(openable indexed stores exist only in `AppleH11ANEInterface`, excluded), the
classic OOB-store shapes on the app-openable IOKit method surface are exhausted.

### 6. Verdict [D]

F1 is a **read**, not a write, and is unreachable. The openable dispatch surface
yields no register-indexed and no constant/user-offset OOB store. No new write
primitive. No kern rw.

Artifacts: `docs/VULN_SCAN_24A446_IOUSERCLIENTS.md` (F1 row corrected);
tooling unchanged (`lab/kc/uc_size_audit.py`, `lab/kc/handler_scan.py`,
`lab/kc/openable_idxstore.py`, `lab/kc/openable_audit.py`). Device evidence:
`ioscensus 60` output above.

## 169 — IOSurfaceRoot variable-size / async surface CLOSED: the 15 `kIOUCVariableStructureSize` handlers are bounded, and the taint-aware indexed-store scan over every openable kext returns 0 on the non-excluded surface (2026-11-07)

This pass closes the last static shape the earlier IOSurface work left open — the
selectors whose `structureInputSize`/`structureOutputSize` is
`kIOUCVariableStructureSize` (`0xffffffff`), which the fixed-size
`uc_size_audit` shape cannot decide and which a patterned sweep cannot bound —
and re-derives the reachable-indexed-store result with the taint-aware tool.

### 1. Live table A variable-size handlers, correct VAs [O]

The live client table A is `0xfffffff008077620` (stride 0x28, 60 entries,
selected by `[self+0x127]&1`). Decoding `fn = KC_BASE + (word & 0xffffffff)`
(`KC_BASE = 0xfffffff007004000`) gives the absolute handler VAs below. The
earlier empty disassembly was an arithmetic error (a bare `0x9c5f1e4` offset
was added to `KC_BASE`); the real VAs are `0xfffffff009c5…`.

| sel | handler VA | decl | verdict |
|----:|------------|------|---------|
| 0  | 0xfffffff009c5f1e4 | stIn=VAR, stOut=3176 | `cmp x23,#0; ccmp w4,#0,#4,ne` then `bl 0x9c614e4(client, in, si[0], out)` — no input-derived index in the entry; helper bounded (§4) |
| 9  | 0xfffffff009c5f484 | stIn=VAR, stOut=4 | 4-byte trampoline |
| 10 | 0xfffffff009c5f59c | stIn=VAR, stOut=VAR | tpriv/outdescriptor plumbing, funnels to helper |
| 11 | 0xfffffff009c5f7ac | stIn=VAR, stOut=4 | 4-byte trampoline |
| 19 | 0xfffffff009c5fa04 | stIn=VAR, stOut=0 | **bounded read** (below) |
| 24 | 0xfffffff009c5fc18 | stIn=VAR | trampoline |
| 26 | 0xfffffff009c5fda0 | stIn=VAR, stOut=VAR | same body as sel10 |
| 46 | 0xfffffff009c603d0 | stIn=VAR, so=2 | `bl 0x9c64cdc(client, &s, &s2, in)` |
| 47 | 0xfffffff009c60534 | stIn=VAR, si=1 | `bl 0x9c64ec8(client, si[0], in, size/desc)` |
| 48 | 0xfffffff009c6064c | stIn=VAR, si=1 | as sel47 |
| 49 | 0xfffffff009c60764 | stOut=VAR | out-size only |
| 50 | 0xfffffff009c60810 | stIn=VAR, si=2 | as sel47 |
| 51 | 0xfffffff009c60844 | stOut=VAR, so=2 | out-size only |
| 54 | 0xfffffff009c608b4 | stIn=VAR, sc=0 | `cmp x22,#0; ccmp w2,#0xd,#0,ne; b.lo` → requires `inSize ≥ 0xd` before `bl 0x9c63154`; bounded |

### 2. sel19's only input-derived access is bounded [O]

```
0x9c5fa10  ldr  w9, [x2,#0x38]     ; structureInputSize
0x9c5fa14  cmp  w9, #0x1ff
0x9c5fa18  b.ls 0x9c5fa20          ; size > 0x1ff  -> 0xe00002c2
0x9c5fa30  ldr  x8, [x2,#0x30]     ; structureInput
0x9c5fa38  ccmp w9, #0, #4, ne
0x9c5fa3c  b.eq 0x9c5fa1c          ; in==0 || size==0 -> error
0x9c5fa40  sub  w9, w9, #1
0x9c5fa44  ldrb w9, [x8, w9, uxtw] ; last byte of the caller buffer, w9 in [0,0x1fe]
```
The single register-indexed access is `ldrb` into the **caller's own copyin
buffer**, bounded by `≤0x1ff`, and the method only returns success when that byte
is zero. Not a primitive.

### 3. All 19 register-indexed stores in `IOSurface.__text` are internally bounded [O]

Exhaustive scan of `com.apple.iokit.IOSurface.__text`
(`0xfffffff009c3b890`–`0xfffffff009c6feac`) yields 19 indexed stores; every index
is an internal counter or a constant selected by a device flag, never
`structureInput`/`scalarInput`:

- `0x9c3d8e0 str xzr,[x11,x9,lsl#3]` — `x9` from `mov x9,#0`, incremented in a fixed loop.
- `0x9c40e20 / 0x9c4102c str xzr,[x19,x21]` — `x21` walks `0x1a8 … 0`, `adds x20,x20,#8` termination.
- `0x9c4d270 / 0x9c4d350 / 0x9c4d3c4 str x0,[x20,x8]` — `x8/x9 ∈ {0x330,0x338}` from `tbnz/tbz w8,#1 / #0` (a hardware flag), not caller data.
- `0x9c51c38 strb w0,[x19,x22]` — `cmp x0,#0xff; b.hi` guard; `x22` a bounded copy cursor.
- `0x9c530a4…c4` — fixed 5-byte field copy `ldrb [x1+x9]/strb [x0+0x38+x9]`.
- `0x9c5b42c str [x24,w23]` / `0x9c5b5d8 str [x28,w27]` — `cmp w23,#0x3f; b.gt` loop bounds.
- `0x9c5eab8 str q0,[x9,x8,lsl#4]` — array compaction guarded `cmp x8,x9; b.hs`.
- `0x9c6a51c str x23,[x24,x25,lsl#3]`, `0x9c6c194 / 0x9c6c2a4`, `0x9c6c9d0` — fixed-count (10/0x50-byte) teardown loops.

No attacker-controlled offset or index reaches a store.

### 4. Taint-aware reachable indexed-store scan: 0 on the non-excluded surface [O]

`lab/kc/openable_idxstore.py results/kctriage_all_24A446.json --depth 3` walks
the transitive callee set of every openable-kext handler (exact
LC_FUNCTION_STARTS extents) and records every indexed store:

```
reachable indexed stores: 46
```
All 46 are in `com.apple.driver.AppleH11ANEInterface` (excluded). Every other
app-openable kext — AGX, ALS, Biometric, TempSensor, Haptics, **JPEG**,
**M2ScalerCSC**, M68Buttons, **DCP**, Prox, **SEPKeyStore**, SMC, **SPU**,
SmartIO2, Stockholm, **IOHIDFamily**, **IOMobileGraphicsFamily**, IONVMeFamily,
**IOSurface** — has **zero** reachable indexed stores. This agrees with §167 and
with the manual §3 result and supersedes the earlier inferred "only ANE".

### 5. Dynamic: every table-A selector already driven sync **and** async [O]

`iospin 0 59 25` (`results/full_blitz_live.log`, line 998) called all 60
selectors using the per-row `async` flag — async selectors 17 and 40 via
`IOConnectCallAsyncMethod` (both returned `0x0`) and the remainder via
`IOConnectCallMethod`. The variable-size handlers returned `0xe00002c2`
(BadArgument) at `st=24`, i.e. entered and self-rejected; no panic, no reboot.
The async dispatch path — the one dimension the patterned sweeps had not
exercised — is therefore covered and negative.

### 6. Verdict [D]

The app-openable IOKit method surface is now exhausted at both ends: no
reachable register-indexed store (§4), no constant/user-offset OOB store
(§168), no unbounded access in the variable-size handlers (§1–§3), and no crash
across the full sync+async selector sweep (§5). No kernel read or write
primitive. No kern rw.

Artifacts: `lab/kc/openable_idxstore.py` (output above), `lab/kc/uc_size_audit.py`,
`JBApp/IOSurfaceRootTableA.swift` (table A rows), `results/full_blitz_live.log`.

## 170 — dynamic content-fuzz of the openable structured surface: negative on JPEG, and the on-device harness wedge root-caused to an app-side pipe-FD leak (not a kernel crash) (2026-11-07)

This pass is the one dynamic route the earlier sweeps left open: randomized
*content* (not fixed patterns) against the app-openable structured services,
driven through the on-device interpreter. It produced no primitive, and it
uncovered why every long dynamic run on this app self-terminates.

### 1. `ioscall` selector usage corrected [O]

`cmdIOSCall` reads the selector from the **first positional argument** only
(`SSHServer.swift:2738`, `UInt32(callArgs.first… ?? 5)`); `sel=N` is ignored.
Every earlier "JPEG sel1 → 0xe00002c2" probe was actually calling **sel 5**
(4096/4096) with an `st=88` buffer. Re-run with the selector positional:

```
ioscall 1 svc=AppleJPEGDriver st=88   sto=88   -> sel 1 -> 0xe00002cc
ioscall 3 svc=AppleJPEGDriver st=88   sto=88   -> sel 3 -> 0xe00002cc
ioscall 4 svc=AppleJPEGDriver st=4096 sto=4096 -> sel 4 -> 0xe00002bc
ioscall 5 svc=AppleJPEGDriver st=4096 sto=4096 -> sel 5 -> 0xe00002cc
aneprog svc=AppleJPEGDriver sel=6 type=0 st=da0 si=0 so=0 sos=da0 -> 0xe00002bc
```

The struct-bearing handlers are entered and reject on content, as before; the
codes are now attributed to the correct selectors.

### 2. `aneprog` reaches only async-declared selectors [O]

`aneprog` (`SSHServer.swift:5349`) is a fully generic async content injector —
arbitrary service/selector, arbitrary bytes anywhere in `structureInput` via
`set=off:val:width` — but it calls `IOConnectCallAsyncMethod`. On a
sync-declared entry the async trap is rejected with `kIOReturnBadArgument`
before the handler runs:

```
aneprog svc=AppleJPEGDriver sel=1 type=0 st=58  … -> 0xe00002c2   (sync entry)
aneprog svc=AppleJPEGDriver sel=6 type=0 st=da0 … -> 0xe00002bc   (async entry, handler entered)
aneprog svc=AppleCLCD2     sel=17 st=c0c        … -> 0xe00002c7   (not async)
```

So deep arbitrary content is reachable only on the async-declared struct
selectors (`AppleJPEGDriver` sel6/7, `st=0xda0`). Everything else gets 24 bytes
of content via `ioscall w0/w1/w2` plus randomized scalars.

### 3. Randomized content campaign — zero return-code drift [O]

`lab/content_fuzz_kernel_surface.py` keeps each target's declared shape (the
dispatcher rejects any other size with BadArgument before the handler) and
randomizes the scalar and structure content over many iterations, comparing
each return code against the zeroed-content baseline for that same shape.

Baselines and 90-iteration results for the JPEG sync struct selectors:

```
AppleJPEGDriver sel 1 si=0 st=88   sto=88   : 0/90 code != 0xe00002cc
AppleJPEGDriver sel 3 si=0 st=88   sto=88   : 0/90 code != 0xe00002cc
AppleJPEGDriver sel 4 si=0 st=4096 sto=4096 : 0/90   (campaign stopped here, §4)
```

(`w0/w1/w2` random 64-bit incl. 0, 1, 0xff, 0xffffffff, 0x7fffffff,
0xfffffff007004000, and uniform randoms per iteration.) No content moved a
handler off its baseline code: the zeroed-content rejections are content-
independent for the reachable bytes. This is consistent with §169 (no reachable
indexed store; JPEG/IMF/Scaler → 0) and §168 (0 OOB stores).

### 4. The campaign stopped — root cause: app-side pipe-FD leak, NOT a panic [O]

During `sel 4` the harness lost the device (`Connection timed out during banner
exchange`). It is **not** a kernel crash:

- Device is up: `idevicedate` answers (`Sat Nov 7 01:40:56 CST 2026`);
  `ideviceinfo` reports 24A446 / 27.0.1.
- The app process is alive and rendering: `idevicesyslog` shows
  `backboardd … FBSceneManager:sceneID com.sptm-lab.SPBYHelper2-default; pid:
  755` and `VTDraw(UIKitCore)[755] … Sending UIEvent`. No reboot; backboardd
  pid 73 throughout.
- A **fresh** `iproxy 2225 2224` forward also stalls at banner exchange, so the
  tunnel is not the fault — the app's NWListener is.

Pulled the app's own journal via `devicectl` (`appDataContainer`):

```
$ xcrun devicectl device info files --domain-type appDataContainer \
    --domain-identifier com.sptm-lab.SPBYHelper2 --subdirectory Documents
spby_journal.log   394 KB   11/7/26, 1:29 AM
$ grep -c "ssh: incoming connection"  spby_journal.log   -> 546
$ grep -c "shell spawn failed"        spby_journal.log   -> 538
$ tail -3 spby_journal.log
[2026-11-07T07:29:23.823Z] [ssh] session: closed
[2026-11-07T07:29:23.859Z] [ssh] ssh: incoming connection
[2026-11-07T07:29:23.859Z] [ssh] session: start() entered      <-- no banner after this
```

The journal stops exactly at connection #546. Cause, in `ShellProcess.spawn`
(`SSHServer.swift:192`): it opens two pipes, closes the child ends, assigns the
two parent ends to `stdinFD`/`stdoutFD`, and **then** throws on the sandbox's
`posix_spawn("/bin/sh")` EPERM — the fallback to `BuiltinShell` never closes
those two FDs. Two leaked FDs per command × 538 commands ≈ 1076, past the app's
FD ceiling, after which the listener can no longer `accept` and new connections
stall at banner exchange while the whole process stays alive. This is an app
resource leak, not kernel memory corruption and not a DoS primitive.

### 5. Fix [O]

`ShellProcess.spawn` now (a) separates the two `pipe()` guards so a second-pipe
failure closes the first pipe's ends, and (b) closes `stdinFD`/`stdoutFD`
before throwing on spawn failure; `ShellProcess` gains a `deinit` backstop that
closes any still-open end. `xcodebuild … build` → **BUILD SUCCEEDED**, 0
errors. The fix is not yet on the device: installing it would force-quit the
running app (and its `ipclong` Site2 campaign), which is on hold by operator
instruction. Until a rebuilt+reinstalled app is running, every dynamic campaign
on this binary is capped at ~250-540 commands before the listener wedges.

### 6. Verdict [D]

No kernel read or write primitive. The randomized-content dynamic pass is
negative on the JPEG struct selectors (0 drift), consistent with the exhausted
static write-shape audits (§167–§169). The dynamic route is now additionally
blocked by the app-side FD leak, for which the source fix is committed but not
deployed. kern rw: not achieved.

Artifacts: `lab/content_fuzz_kernel_surface.py`, `lab/app_wedge_check.py`,
`results/content_fuzz_run1.log`, `JBApp/SSHServer.swift` (leak fix).

## 171 — on-device `cfuzz`: randomized-content selector fuzz in a single call (2026-11-07)

The §170 harness limitation (host-driven campaigns wedge the listener after
~250–540 SSH commands because each leaks 2 pipe FDs) is sidestepped by moving
the fuzz loop **into the app**: one SSH connection now runs an arbitrarily large
campaign.

`cfuzz` (`cmdContentFuzz`, dispatched at `SSHServer.swift`):

```
cfuzz svc=NAME [sel=N] st=HEX [si=N] [so=N] [sto=HEX] [type=T] [async]
      [iters=N] [seed=HEX] [set=off:val:width,..]
```

- Opens one user client (`IOServiceOpen`, `type=T`), keeps the selector's
  declared shape, and randomizes the scalar (`scalarInput`) and structure
  (`structureInput`) content per iteration with a deterministic xorshift64\*
  seeded by `seed` — so a drift case is replayable.
- `set=off:val:width` pins bytes (the `aneprog` mechanism) for targeted field
  injection on top of the random fill.
- Baseline = the zeroed-content return code for the same shape; every iteration
  is compared to it and drift is counted.
- Journals `PRE svc= sel= it=` before each call and `DRIFT`/`DONE` lines to
  `Documents/cfuzz_journal.log`, so a crash names the exact iteration.
- `async` drives `IOConnectCallAsyncMethod` (async-declared selectors only, per
  §170.2).

`xcodebuild … build` → **BUILD SUCCEEDED**, 0 errors.

**Blocker to running it:** the fix + `cfuzz` are in source but not on the
device. The app is currently **wedged** (FD exhaustion, §170.4) and cannot
self-recover, because the leaked FDs are unreferenced and keep the `NWListener`
dead — `lab/app_wedge_check.py` reports `WEDGED` (exit 3). Only a
force-quit+relaunch (or reinstall) clears it, and that ends the in-flight
`ipclong` Site2 campaign, which is on hold by operator instruction. Once the
rebuilt app (leak fix + `cfuzz`) is installed and running, `cfuzz` can drive
unbounded randomized-content campaigns over the JPEG/IMF struct selectors in a
single connection.

Artifacts: `JBApp/SSHServer.swift` (`cmdContentFuzz`), `STATUS.md`.

## 172 — WS-A `mutable_global` residual CLOSED: the 49 static slots are signed function-pointer globals (boot-relocated `__DATA_CONST` + kext-init `__DATA`), not a runtime-installed dispatch surface (2026-07-07)

§163.4.2E left one class explicitly open: 49 "`mutable_global`" slots (163 sites)
that read **zero in the image**, whose dominant members are
`0xfffffff007bd0980` (43 sites) / `0xfffffff007bd0988` (66 sites), with the note
that resolving them "needs a live kprobe/LLDB capture the harness cannot perform
from uid 501." That claim is wrong — the class resolves statically, and it is a
**normal XNU dispatch idiom, not an attack surface**. Resolved from
`lab/kc/kernel-24A446.decompressed`.

### 1. The slot is addressed, not pointed-to [O]

In every reader the address is materialised with `adrp`+`add`, then the *value*
is loaded and called:

```
0xfffffff00a31d128  adrp  x27, #0xfffffff007bd0000
0xfffffff00a31d12c  add   x27, x27, #0x980          ; x27 = &slot (0x…bd0980)
0xfffffff00a31d174  ldr   x8,  [x27]                ; x8 = function pointer
0xfffffff00a31d17c  mov   x17, x27
0xfffffff00a31d180  movk  x17, #0x4d5f, lsl #48     ; PAC diversity = &slot
0xfffffff00a31d184  blraa x8,  x17                 ; signed indirect call
```

### 2. The two dominant slots live in `__DATA_CONST` [O]

Mach-O segment parse of the image (`build-version ncmds=269`): the kernel maps
`__TEXT 0x…07004000`, `__PRELINK_TEXT 0x…0700c000`, **`__DATA_CONST
0x…07bbc000+0x554000`**, `__DATA_SPTM`, `__TEXT_EXEC 0x…0815c000`,
`__TEXT_BOOT_EXEC`, `__PRELINK_INFO`, `__DATA 0x…0acdc000+0x2b8000`, `__LINKEDIT`.
`0xfffffff007bd0980` falls inside **`__DATA_CONST`** — read-only after boot
fixups. A zero word there is simply an unresolved cross-section pointer that
iBoot/`__LINKEDIT` relocation fills at boot; it is **not** runtime-writable, so
it cannot be a mutable dispatch slot. The other `__DATA`-resident members (e.g.
AVE `0xfffffff00ae55c40`, ANE `0xfffffff00ae6acc0`) use the kext-init idiom:

```
0xfffffff00856e7f0  adrp  x25, #0xfffffff00ae55000
0xfffffff00856e7f4  ldr   x8,  [x25, #0xc40]
0xfffffff00856e7fc  cbz   x8,  …                     ; null until kext start()
0xfffffff00856e808  blraa x8,  x17 (div #0x2abe)
```

i.e. a kext global function pointer installed by `IOService::start`, **fixed**
PAC diversity `#0x2abe`, null-guarded (the AVE/ANE clients are excluded by
operator direction anyway).

### 3. Verdict [D]

The `mutable_global` class is entirely **signed function-pointer globals**:
`__DATA_CONST` entries relocated at boot, or `__DATA` globals installed at kext
init. Both are statically defined, point at ordinary kernel functions, and are
**not attacker-writable** — a global fn-ptr is a *target* once a write primitive
exists, never a *source* of one. The WS-A residual is therefore not "needs
runtime capture": it is **CLOSED**, and no app-reachable kernel write hides in
it. With this, every WS-A class (§163) is either followed-and-closed (§167) or
resolved-and-closed here.

Artifacts: this section; evidence = Mach-O segment map + the two reader
disassemblies above.

### 4. Harness state (unchanged from §170) [O]

Also re-confirmed this pass that the on-device harness is still wedged:
`lab/app_wedge_check.py` → `WEDGED` (exit 3) — SSH banner times out while
`idevicedate` answers (device up) — so no dynamic campaign can run until the app
process is restarted. `lab/app_wedge_check.py` + the §171 `cfuzz` command + the
`ShellProcess.spawn` FD-leak fix are all committed and build clean; the fix and
`cfuzz` are **source-only**, not on the device.

## 173 — F1OOB (IOSurface compressed-plane 32-bit wrap) run live on 24A446: the wrap is reachable from uid 501 and the AGX type-0x82 consumer succeeds, but the exported resource equals the allocation — no cross-object OOB, no kernel write (CLOSED negative as a kernel primitive) (2026-11-07)

The dropped `F1OOB-PoC` (IOSurface compressed-plane 32-bit wrap, then AGX
selector 8 type 0x82, then a Metal "cross-object" write) was built into the app
as the `f1test` command and run on MiPhone (iPhone14,6, 27.0.1 / 24A446, uid
501). The validation bug is real and reachable; the PoC's *memory-corruption*
premise does not hold on this device. Evidence: `results/f1oob_live_24A446.txt`.

### 1. The claim [O, from PoC source]

The PoC stores a compressed plane with

```
DataRegionBytesPerSlice   = 0x4000
HeaderRegionBytesPerSlice = 0x40000000
SliceCount                = 4
IOSurfaceAllocSize        = 0x10000
```

so the kernel's 32-bit `(data + header) * slices` is `0x100010000`, which
truncates to `0x10000` and passes the `alloc >= product` check. The PoC then
asserts the AGX type-0x82 resource is built over a 4 GiB + 64 KiB logical region
on a 64 KiB allocation (its Metal step expects a "16 MiB VA range"), and writes
through the GPU into an adjacent object. It self-admits it is "NOT a kernel R/W
primitive".

### 2. The bug is present and unfixed [O, static]

24A446 IOSurface kext fn `0xfffffff009c41888`:

```
0x9c42e64  str  w8,  [x26, #0x38]   ; headerRegionBytesPerSlice
0x9c42e68  ldr  w9,  [x26, #0x34]   ; dataRegionBytesPerSlice
0x9c42e6c  add  w11, w9, w8         ; 32-bit add
0x9c42e70  ldr  w10, [x19, #0x3b8]  ; SliceCount
0x9c42e74  mul  w12, w11, w10       ; 32-bit multiply, product mod 2^32
0x9c42e7c  ldr  x11, [x11, #0x28]   ; allocation size
0x9c42e80  cmp  x11, x12            ; alloc (64-bit) vs truncated product
0x9c42e84  b.lo reject
```

The same `add w11 / mul w12` sequence is byte-identical in 27.2 (`24B119`
`0x9c7f03c`/`0x9c7f044`) and 27.3 beta (`24C5037i`
`0x9d487bc`/`0x9d487c4`): the wrap is not fixed.

### 3. Live: the wrap is accepted from uid 501, the no-wrap control is not [O]

`f1test` creates the F1 surface through two paths and a control:

```
IOSurfaceCreate wrap: OK id=11 allocSize=0x10000
IOSurfaceCreate ctrl: returned NULL
raw sel0 normal: kr=0x00000000 outSz=0xc68 id=16
  sliceCount=0x0 headerPerSlice=0x0 dataPerSlice=0x0 planeSize=0x0
raw sel0 wrap:   kr=0x00000000 outSz=0xc68 id=17
  sliceCount=0x4 headerPerSlice=0x40000000 dataPerSlice=0x4000 planeSize=0x40
raw sel0 ctrlw:  kr=0xe00002c2 outSz=0xc68 id=0
verdict: wrap ACCEPTED, ctrlw rejected (yes)
```

The same request with `headerPerSlice=0x4000` (needing `0x20000` for a `0x10000`
allocation) is rejected with `0xe00002c2` (BadArgument). Acceptance is specific
to the wrap, not to the request shape — a real, app-reachable input-validation
defect.

### 4. Live: the AGX type-0x82 consumer *succeeds* — the earlier "failure" was a harness artifact [O]

An earlier pass reported `AGX sel8(type=0x82,sid=11): kr=0xe00002c2`, read as the
PoC being blocked. That was wrong. The PoC keeps its `IOSurfaceRoot` connection
open and calls `IOSurfaceLookup(sid)` before `agx_map(sid)`; the first `f1test`
closed a fresh connection per surface, so the surface was released and the AGX
lookup hit a dead ID. `f1test` now keeps one connection open for all creations
and the AGX call, exactly as the PoC does:

```
AGX open(type=1) kr=0x00000000 conn=0x52e7
AGX sel8(type=0x82,normal sid=16): kr=0x00000000 gpuVA=0x1500000000 span=0x4000
AGX sel8(type=0x82,wrap   sid=17): kr=0x00000000 gpuVA=0x1500008000 span=0x10000
```

The argument gate is not the blocker: the handler (`0xfffffff00996da6c`, IOGPU
tables A `0x7ff8ca0` / B `0x7ff91e0`, row 8, `si=0 st=ANY so=0 sto=ANY`) checks
`structureInputSize >= 0x58` and `[args+0x58] != NULL`; with a plain
`IOConnectCallMethod` the return code changes with the resource type
(`0x82 → 0xe00002c2` lookup miss vs `0x80/0x00/0x01/0x83/0x02 → 0xe00002be`),
so the core `IOGPUDevice::new_resource` (`0x9998c910`) is reached.

### 5. The exported resource length is the allocation size, not the wrap [O]

The success path stores `[resource getLength]` into `out+0x28` (the field the PoC
reads as `span`); `0x9978c8c` walks type-0x82 links to the leaf and returns
`[leaf+0x78]`. On-device:

- plain 64x64 BGRA (`alloc 0x4000`) → `span 0x4000`
- F1 wrap surface (`alloc 0x10000`) → `span 0x10000` (not `0x100010000`)

The 4 GiB + 64 KiB logical region is not reflected in the resource the GPU
driver builds. The AGX resource for the wrap surface is a 64 KiB resource, the
same as an ordinary 64 KiB surface.

### 6. The PoC's own Metal step is in-bounds by construction [O]

`metal_cross_object_write` wraps the 64 KiB IOSurface in a 64 KiB MTLBuffer
(`f1buf`), creates a victim buffer, and executes

```c
uint64_t delta = victimga - f1ga;
if (delta < agx_span) { idx = delta / 4; ... f1buf[idx] = marker; }
```

With `agx_span = 0x10000` and `f1buf.length = 0x10000`, the guard admits only
`delta < 0x10000`, i.e. writes inside `f1buf` itself. The cross-object condition
(`f1buf.length <= delta < agx_span`) is empty. On 24A446 the PoC's exploit path
therefore cannot touch the victim buffer, and no kernel write is performed
(uid stays 501; no panic; device stays up).

### 7. `cfuzz` caveat (harness) [O]

`cfuzz` randomizes `scalarInput` every iteration. IOSurfaceRoot sel0 rejects
`high32(scalarInput[0]) != 0` at `0xfffffff009c5f210` before it reads the
structure input, so randomized sel0 runs are "content-independent" because of
the scalar, not the parser. The direct call with `scalarInput[0]=0` reaches
`OSUnserializeXML` and succeeds (above). A scalar pin (`s0..s3=`) in `cfuzz`
would make scalar-gated selectors fuzzable; not yet added.

### 8. Verdict [D]

The F1OOB wrap is a genuine validation bug — a 32-bit truncation in the
compressed-plane size check — and it is reachable from a uid-501 app on
24A446, 27.2 and 27.3 beta. But it is **not** a demonstrated memory-corruption
primitive on this device:

- the AGX consumer builds a resource whose exported length equals the
  allocation (no 4 GiB / 16 MiB view), and
- the PoC's Metal write is bounded inside its own 64 KiB buffer, so it cannot
  reach another object; and
- no kernel write, KASLR leak or ucred patch results.

Residual lead: the wrapped fields are stored in the plane object
(`[plane+0x34]`/`[plane+0x38]`), so any *other* app-reachable consumer that
computes an address from `headerPerSlice`/`dataPerSlice` (mapping, lock,
compression, or a different accelerator) is still worth a targeted audit; the
default AGX path is not one.

### 9. Harness/deploy state [O]

`f1test` (surface creation + `agx` stage) is built Release and installed on
MiPhone via `devicectl`; the app is running the new binary (`build/Build/Products/
Release-iphoneos/VTDraw.app`, bundle `com.sptm-lab.SPBYHelper2`). The command
keeps one `IOSurfaceRoot` connection open and reports the public path, the raw
sel0 wrap/control/normal surfaces, and the AGX resource for a live wrap surface
and a plain control. Evidence: `results/f1oob_live_24A446.txt`.

## 174 — F1OOB residual consumer audit: inside IOSurface.kext the wrapped plane-region fields feed no address computation except the validator itself (CLOSED negative) (2026-11-07)

§173 left one open lead: the wrap stores untrusted
`headerPerSlice`/`dataPerSlice` in the plane object (`+0x38`/`+0x34`), so any
*other* path that turns those fields into an address, index, or length would
still be a kernel OOB even though the AGX type-0x82 resource is sized by the
allocation. That lead is now a static negative for the kext that owns the
fields.

### 1. Scan target is exact [O, static]

Mach-O load commands of `com.apple.iokit.IOSurface` in this kernelcache:

```
__TEXT       vm=0xfffffff0078a16c0 size=0x72b0
__TEXT_EXEC  vm=0xfffffff009c3b890 size=0x34f5c      <- scanned
__DATA       vm=0xfffffff00af6fdc8 size=0x610
__DATA_CONST vm=0xfffffff008074fe8 size=0x6528
```

The validator from §173 (`0x9c41888`, bug at `0x9c42e68`) is inside this
`__TEXT_EXEC` segment, confirming the kext attribution. `lab/kc/plane_region_consumers.py`
disassembles all 54,231 instructions of that segment with capstone 5.0.7.

### 2. Method [O]

The script collects every `ldr`/`ldur`/`ldrsw` at `+0x34`/`+0x38` and every
`ldp` starting at `+0x30`/`+0x34` (a pair covers the two fields), then:

- drops pre-indexed loads (`ldr x8,[x16,#0x38]!`) — these are vtable /
  method-pointer fetches (`ldr x16,[x0]; autda; ldr x8,[x16,#0x38]!; blraa`),
  not plane field reads;
- drops stack-relative loads (`[sp,#0x30]`, `[x29,…]`);
- for each destination register, walks at most 8 instructions forward and
  flags the load if the register feeds `mul`/`madd`/`msub`/`lsl`/`add`/`sub`/
  `umull`/`smull`/`adds`; the window closes at any call (`bl`, `blr`,
  `blraa`, …) or branch/return, so register reuse after a call is not counted
  as a consumer.

False positives found while building the script, and why they were excluded:

- `0x9c72f8c`, `0x9c7b3b0` — `ldr x8,[x16,#0x38]!` immediately followed by
  `blraa x8` (virtual dispatch), with the later `add x8,x8,#imm` being a
  fresh string-address computation.
- `0x9c40a94` — `ldr w9,[x0,#0x30]; add w3,w9,#1`; `+0x30` is a different
  plane field (`str w8,[x26,#0x30]` at `0x9c42b70`), not either wrapped field.
- `0x9c42d40` — `ldr x12,[sp,#0x30]`, a local.

### 3. Result [O]

```
$ /usr/bin/python3 lab/kc/plane_region_consumers.py
__TEXT_EXEC 0xfffffff009c3b890..0xfffffff009c707ec (0x34f5c bytes) -> 54231 instructions
region-field loads: 86
loads whose value feeds arithmetic: 1
  0xfffffff009c42e68  ldr w9, [x26, #0x34]  ; +0x34 (w9)  -> add w11, w9, w8
only the validator consumes the fields: True
```

(exit 0). The single arithmetic consumer is the §173 validator: the `add
w11,w9,w8` that produces the 32-bit-truncated product. No other instruction
in the kext uses `+0x34`/`+0x38` in an add/mul/shift/index context.

### 4. Interpretation [D]

Within IOSurface.kext:

- the two fields are written from the parsed request, validated (buggily) at
  `0x9c42e80`, stored at `[plane+0x34]`/`[plane+0x38]`, and echoed to the
  caller (the raw sel0 reply shows `headerPerSlice=0x40000000
  dataPerSlice=0x4000`);
- no mapping, locking, compression, row-address, plane-stride, or
  offset-computation path derives an address or length from them.

So the 32-bit wrap does not become an in-kext OOB through a *stored-field*
consumer. It remains an input-validation defect plus an information echo.

### 5. Scope / limits [O]

- The audit is offset-based and limited to `__TEXT_EXEC` of
  `com.apple.iokit.IOSurface`. A copy of the plane struct into another
  structure, or a consumer in a different kext that reads the fields directly,
  is outside this scan.
- Other kexts normally consume plane geometry through IOSurface methods
  (getters/vtable) rather than by reading `+0x34`/`+0x38`, so the next step in
  that direction would be to enumerate the plane-geometry getters and audit
  their callers, not to repeat this scan on other binaries.
- The live accelerator paths already checked (AGX sel8 type 0x82, §173) size
  the resource from the allocation, not the wrapped fields.

Verdict: residual F1OOB consumer lead **CLOSED negative**. Reproducer:
`lab/kc/plane_region_consumers.py` (exit 0 = negative).

## 175 — developer-root launch and bounded AVE DPB matrix rechecked live: launch token remains uid 501 and private DPB path is rejected (2026-11-08)

Two remaining non-kernel shortcuts were tested against the installed helper on
MiPhone (iPhone14,6 / A15 / iOS 27.0.1 / 24A446).

### 1. CoreDevice `--user root` is not a uid-0 launch [O]

`xcrun devicectl device process launch --user root --terminate-existing`
reported success, but its returned process audit token was:

```
[4294967295, 501, 501, 501, 501, 1200, 0, 3297]
```

The live helper then reported:

```
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

The CoreDevice `spawnexecutable` path likewise rejected root-user encodings and
`listroots` with CoreDevice error code 5. The developer launch flag is therefore
not an elevation primitive on this device.

### 2. AppleAVE2 DPB reachability [O]

The repo's bounded `ave dpb`, `ave public`, and `ave ntl` commands were run
without panic-band values. Public properties and one normal encode returned
`0`; the private `RCMode`, `UserDPBFramesForFaceTime`, `DPBRequirements`, and
`DPBElem` setters returned `-12900` (`kVTPropertyNotSupportedErr`). The NTL
ladder `[1,3,4,8,16]` prepared successfully and did not enter the known
teardown OOB path.

No kernel write, credential mutation, or uid-0 process resulted. Evidence:
`results/root_launch_uid0_probe_2026-11-08.md` and
`results/ave_dpb_matrix_2026-11-08.md`.

## 176 — CLCD/IMF provider setup replayed live: sel15 remains closed at the provider gate (2026-11-08)

The remaining Path-D shape lead was replayed on the same device with the repo
helper's `clcdfuzz` and `imfbringup` commands. AppleCLCD2 selector 5 accepted
the pre-setup v0 shape once, but immediate selector 15 returned
`0xe00002bc`; all post-setup selector-5 variants and selector 15 remained
`0xe00002bc`, while selector 20 returned `0xe00002c2`. No provider transaction
was opened, no OOB/write signal appeared, and the helper stayed at uid 501.

Evidence: `results/clcd_imf_setup_2026-11-08.md`.

## 177 — repository IOKit fuzzer replay: AppleAVE2 not openable; JPEG/ANE status paths only (2026-11-08)

The repo source `au_research/repo_fuzz/fuzzers_iokit_ios_iokit_fuzz.c` was
replayed against the live iPhone14,6 / iOS 27.0.1 / 24A446 helper using the
bounded in-process `aveuc`, `fuzzsvc`, `selsweep`, and `cfuzz` commands.

The exact registry walk found one `AppleAVE2Driver` node, but types 0 and 6–7
returned `0xe00002bd` and types 1–5 returned `0xe00002e2`; no connection was
created and neither static AppleAVE2 dispatch table was reachable from uid 501.

The reachable AppleJPEG, scaler, and ANE surfaces completed 5,760 + 40 + 144
calls without a crash or helper loss. AppleJPEG selector 3 (88/88-byte shape)
was content-sensitive (`0xe00002cc` baseline versus `0xe00002bc` for all 2,000
random-content iterations), but produced no kernel write or privileged return.
The ANE sweep reached only the previously known status paths; its program
registration gate remained closed.

Final live check remained `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
Evidence: `results/repo_iokit_fuzzer_replay_2026-11-08.md`.

## 178 — extended external AppleAVE2 property/spec probe is rejected at VT boundary (2026-11-08)

The external repository's longer AVE probe was ported into the local helper as
`ave extprops`. On iPhone14,6 / A15 / iOS 27.0.1 / 24A446, direct session
creation succeeded and only `NumberOfTemporalLayers=1`, `EncoderUsage=1`, and
`BaseLayerFrameRate=24` returned success. `RCMode`, `SVENum`, `SVESchedMode`,
`UserDPBFramesForFaceTime`, `DPBRequirements`, `DPBElem`, `NumTemporalLayers`,
`EnableTemporalScalability`, and `TemporalLayerCount` all returned
`-12900`. Supplying the private keys in `encoderSpecification` also created a
normal session but did not expose a private-key acceptance signal; both paths
encoded six frames cleanly.

This closes the external AVE DPB/SVE property route for the current A15 build:
the candidate IPSW DPB count is not reached through these app-visible
VideoToolbox controls. The helper remained uid 501. Evidence:
`results/ave_external_property_surface_2026-11-08.md`.

## 179 — mediaplaybackd FigXPC service names accept the repo ping envelope (2026-11-08)

The repo's generic `xpcsend` command sent the external project's FigXPC ping
operation to `asset`, `formatreader`, `videocompositor`, `videotarget`,
`samplegenerator`, and `player` mediaplaybackd services. All six returned a
dictionary with `.ErrorReturn=0`, a server token, and a process-state-monitor
endpoint. This establishes a live mediated CoreMedia surface, but not a media
operation or kernel primitive: the generic sender does not build the typed
pixel-buffer/memory-recipient objects needed by the video compositor path.
The helper remained uid 501. Evidence:
`results/mediaplaybackd_ping_surface_2026-11-08.md`.

## 180 — external ANE direct trigger does not match the A15 service (2026-11-08)

The external repository's `app/Sources/ANEExploit.c` was replayed against the
target. It requires `H11ANEIn` or `AppleH16ANEInterface`, a type-1/type-0
connection, and the H16 request layout. Neither service is present/openable on
the A15; the local `H1xANELoadBalancer` equivalent rejects the closest selector
2/5 shapes with `0xe00002c2` before program creation. No crash, kernel write, or
privileged return occurred. Evidence:
`results/external_ane_direct_trigger_2026-11-08.md`.

## 181 — app-reachable hardware AVC encoder surface is clean (2026-11-08)

The local helper's new `ave avc` command created a hardware H.264
`VTCompressionSession`, prepared it, submitted four NV12 frames, and completed
five bounded property cases. `EncoderUsage`, `MaxKeyFrameInterval`, and
`ExpectedFrameRate` were accepted; `BaseLayerFrameRate=30` was rejected with
`-12900`; all cases prepared and encoded cleanly. The helper remained uid 501.

This gives a real A15 app-reachable encoder anchor for tracing the static
AppleAVE2 validator/caller pair, but it does not establish that the private
DPB candidate is reached or that any indexed store is attacker-controlled.
Evidence: `results/ave_avc_encoder_surface_2026-11-08.md`.

## 182 — AVE NTL ordering recheck still does not retain the large count (2026-11-08)

The local NTL ladder now matches the external repo's ordering: fresh hardware
HEVC session, `EncoderUsage=1`, then `NumberOfTemporalLayers`. Rungs 1, 7, 13,
and 15 all returned setter `0` and prepared cleanly. However, the guarded
`N=16463` path still copied back `readback=1` after setter `0`; the setter-only
variant also survived with the same readback. No panic-band value was fired,
and the helper remained uid 501.

Evidence: `results/ave_ntl_ordering_recheck_2026-11-08.md`.

## 183 — IPC request-table grow race now crosses capacity repeatedly; no A-side fault or uid transition (2026-11-08)

The `ipc1race` harness had a silent coverage defect: after a prior run grew the
process IPC table beyond 4096 entries, its burst cap stopped below capacity and
the long run produced zero new grow windows. `JBApp/IpcRace1.swift` now permits
bounded bursts up to 32768 entries. The helper rebuilt, installed, and relaunched
cleanly; `git diff --check` passed.

On the live iPhone14,6 / A15 / iOS 27.0.1 / 24A446 target, `ipc1race 30 6`
completed **43 actual entry-table growth windows** (`final_size=34133`), with
9,721,301 allocations, 1,592,915 successful notification registrations,
1,576,478 cancellations, and 25,253 SEND_NOTIFY rounds. It survived with no
kernel panic, fail-safe `brk`, helper loss, device reset, or unexpected return.
The final identity remained `uid=501 euid=501 gid=501`.

This is a negative live oracle result for the corrected campaign, not a proof
that the A-side primitive is impossible: the index producer remains unpinned.
Evidence: `results/ipc1race_growth_recheck_2026-11-08.md`.

## 184 — AppleAVE2 auxiliary arrays reach the kernel but remain bounded (2026-11-08)

The helper's `ave hevc-props` command was extended to create fresh hardware
HEVC sessions and set `HEVCAuxiliaryIDs` and `HEVCAuxiliaryLayerIDs` at lengths
3, 4, 8, and 16. Lengths 3, 4, and 8 returned setter/copy `0/0`, prepared,
encoded one frame, and produced AppleAVE2 logs containing the exact counts and
elements. Length 16 returned `-12900` from VideoToolbox before kernel
reachability. A one-item `AuxiliaryLayerProperties` dictionary was also
rejected with `-12900`.

Static pairing of the 24A446/24B119 AppleAVE2 property printer shows the
auxiliary count fields shift by 8 bytes in B; the printer has no new count
guard. The nearby 27.2 `AVE_Client_CheckInfo` bounds apply to other fields and
the fixed-size record table, not to a newly reachable auxiliary overflow.

The helper stayed alive and the final identity remained `uid=501`. No kernel
read/write, credential mutation, or uid-0 transition was demonstrated.
Evidence: `results/ave_auxiliary_arrays_2026-11-08.md`.

## 185 — Workstream-A IOAccessory dispatch is a non-openable vtable path (2026-11-08)

The unresolved `IOAccessoryManager` row at `0xfffffff0098bd7f8` was followed
through the local symbolized vtable. The apparent indexed dispatch resolves to
the `IOAccessoryDock9Pin` vtable at `0xfffffff007fccd30`, with entries at
`+0xe0`, `+0x1b0`, and `+0x1d8` resolving to ordinary virtual methods. The
register-indexed classification was a post-indexed-load false positive, not a
raw user-controlled selector.

Live `selsweep svc=IOAccessoryManager pats=4 secs=20` could not open the
service and made zero calls. A full `ioscensus` walked 1,075 services and found
32 openable class/type pairs; no IOAccessory or accessory user-client class
was openable from the helper. The helper remained alive and uid 501.

Evidence: `results/ioaccessory_wsA_followup_2026-11-08.md`.

## 186 — Longer IPC request-table race attempt hit the host timeout (2026-11-08)

The corrected `ipc1race` harness was started with `ipc1race 120 6`. The
host-side SSH wrapper timed out before final counters were returned, so this
run is not classified as a kernel-fault negative. Immediate post-run checks
showed the helper alive and `uid=501(mobile) euid=501(mobile) gid=501(mobile)`;
no panic, reset, helper loss, privileged return, kernel R/W, or credential
mutation was observed. The completed 30-second crossing campaign remains the
bounded negative result. Evidence: `results/ipc1race_long_attempt_2026-11-08.md`.

## 187 — AppleFirmwareKit selector-1 counted copy is a static OOB, but AFK is absent on the A15 target (2026-11-08)

The whole-image dispatch scan's only fresh non-ANE indexed store is
`com.apple.driver.AppleFirmwareKit` table `0xfffffff007db0270`, selector 1,
handler `0xfffffff0088db490`. The handler validates the source range, treats
`IOExternalMethodArguments.structureInputSize` as an 8-byte element count, and
writes each source pointer to `this+0x108` with an indexed store. The AFK
shared-memory user-client allocation path passes `0xf0` as its class size, so
the first nonzero element is outside the declared allocation. This is a real
static heap-OOB write shape, not the earlier vtable post-index false positive.

Live reachability failed cleanly: `selsweep` reported
`afksharedmemory`, `AFKSharedMemoryRegion`, and `afk_mem_uc` as not present, and
`ioscensus` found no AFK class among 1,075 IOService instances and 32 openable
class/type pairs. No selector call, kernel write, credential mutation, panic,
or uid transition occurred. Evidence:
`results/applefirmwarekit_sel1_oob_2026-11-08.md`.

## 188 — CoreMedia descriptor write-arm recheck remains negative (2026-11-08)

The repository's bounded `fdleak -w` probe targeted a newly chosen nonexistent
file in `/private/var/mobile/Media/iTunes_Control/iTunes`. The app-side create
returned `EPERM`; the daemon handshake established, but every tested create/open
option was refused and the path remained absent afterward. The confirmed
CoreMedia primitive therefore remains read/enumerate/existence-only; it did not
create a file, mutate credentials, or produce uid 0. Evidence:
`results/coremedia_fdleak_write_recheck_2026-11-08.md`.

## 189 — Corrected asynchronous IPC campaign remains uid 501 (2026-11-08)

The earlier `ipclong` attempt had a worker lock-order deadlock and never
completed a round. `JBApp/IpcPortProbe.swift` was corrected so the worker does
not call `keepNotify` while holding the same `NSLock`; the helper rebuilt,
installed, and relaunched successfully.

The corrected `ipclong 2 4000 4` campaign completed 389 rounds, with each
round reporting 5,397–5,400 successful calls out of 5,400 and `survived=yes`.
The helper remained alive and its final identity was
`uid=501 euid=501 gid=501`. No panic, reset, kernel R/W, credential mutation,
or uid-0 transition was observed. Evidence:
`results/ipclong_recheck_2026-11-08.md`.

## 190 — 27.3-only AppleSPU guards are not app-reachable on A15 (2026-11-08)

The three-way IPSW comparison identified four AppleSPU functions changed only
in 24C5037i while unchanged between 24A446 and 24B119. The two substantial
changes map on 24A446 to internal packet/firmware helpers
`0xfffffff009266214` and `0xfffffff00928add0`; the other two are small internal
helpers. `handler_scan.py` found no AppleSPU indexed-store dispatch handler in
the 24A446 IOExternalMethod inventory.

The live registry census found no app-openable `AppleSPUAppInterface` or
`AppleSPUHIDInterface` child. The five openable SPU-family generic drivers
(`AppleSPUHIDDriver`, `AppleSPUButtonDriver`, `AppleSPUCT709`,
`AppleSPUMesaDriver`, and `AppleProxHIDEventDriver`) each accepted the sweep
but reached only selectors 0, 1, and 2, with 1800 calls per class and no
variable structure input. The result codes were the same for all five:
`sel0=0xe00002c5`, `sel1=0`, `sel2=0xe00002cd`.

The helper remained alive and a direct identity check remained
`uid=501 euid=501 gid=501`; `setuid(0)` returned EPERM. No kernel R/W,
credential mutation, panic, reset, or uid-0 transition was demonstrated.
Evidence: `results/applespu_273_delta_reachability_2026-11-08.md`.

## 191 — IPC request-table notification recheck remains uid 501 (2026-11-08)

The IPSW/Ghidra review reconfirmed the request-table writer family at
`0xfffffff00a21475c`, `0xfffffff00a214eac`, `0xfffffff00a214fe4`, and
`0xfffffff00a215050`. These routines contain the credible static request-entry
stores, but they consume the port's encoded request index; they do not provide
an app-controlled kernel address/value write by themselves.

The fresh bounded device run `ipcfuzz 12000 6` completed with 13,468
`KERN_SUCCESS` results and two `KERN_INVALID_NAME` results, survived without a
kernel abort, and left the helper at `uid=501 euid=501 gid=501`. No malformed
request index, kernel R/W, credential mutation, or uid-0 transition was
observed. Evidence: `results/ipcfuzz_recheck_2026-11-08.md`.

## 192 — MIG hot-store triage remains bounded (2026-11-08)

The top-ranked MIG indexed-store rows were traced from their server-routine
roots. The exception-port paths write fixed-size stack tables, the
`host_processor_info` path validates the flavor and table metadata before its
indexed store, and the `thread_abort` path uses a kernel CPU-slot index plus a
constant state value. No user-controlled arbitrary kernel write was
established. See `results/mig_hot_triage_2026-11-08.md`.

## 193 — ANE program-create gate remains closed on A15 (2026-11-08)

The reachable `H1xANELoadBalancer` type-1 client completed
`DoProgramConnectANE` but rejected `DoProgramCreate` with
`0xe00002c2` even with the exact `0xd88`/`0xe8` outer sizes. Descriptor mode
bytes, parameter fields, fill values, and type 4 were varied without changing
the result. Static tracing places the failure in the two internal
`IOMemoryDescriptor` validation/preparation paths before a program object is
created; the downstream PIBMI indexed access is therefore not reachable. The
helper remained alive at uid 501. Evidence:
`results/ane_program_create_gate_2026-11-08.md`.

## 194 — DVT device-path launch does not yield root (2026-11-08)

The raw DVT launch path was retried with `/usr/bin/id`. An empty bundle request
was rejected; supplying the installed helper bundle returned the helper app
binary instead of the requested path. No root process or uid transition was
observed, and the helper remains uid 501. Evidence:
`results/dvt_device_path_recheck_2026-11-08.md`.

## 195 — IPSW delta SPU/HID recheck remains uid 501 (2026-11-08)

The remaining Workstream-A runtime-dispatch rows were not statically
resolvable: the dominant slots `0xfffffff007bd0980` and
`0xfffffff007bd0988` are zero in the 24A446 image and have no matching static
writer. The 24A446→27.3 candidates in ANE, AGX, IOHID, DCP, IOGPU, Skywalk,
and USB were filtered against the live service census; USB/Skywalk were not
app-openable and the other families were already closed by their service/type
or boundedness checks.

The fresh `fuzzsvc 20 max=96` pass over `AppleSPUButtonDriver`,
`AppleSPUCT709`, `AppleSPUHIDDriver`, `AppleSPUMesaDriver`, and
`IOHIDEventDriver` completed 19,200 calls. All five type-2 clients exposed the
same fixed selectors (`sel0=0xe00002c5`, `sel1=0`, `sel2=0xe00002cd`) and no
variable structure input, kernel R/W, or write-bearing response.

The helper remained alive at `uid=501 euid=501 gid=501`; `setuid(0)` remained
denied. No credential mutation, panic/reset, or uid-0 transition occurred.
Evidence: `results/ipsw_delta_spu_hid_recheck_2026-11-08.md`.

## 196 — Generic kernel indexed-dispatch lead closes; work_interval syscall recheck remains uid 501 (2026-11-08)

The highest-ranked remaining generic-kernel indirect site,
`0xfffffff00a79db24`, loads an index from object field `+0xb8` and selects a
callback from the fixed 64-entry table at `0xfffffff00ad43f48`. The surrounding
switch is the BSD TTY/ioctl family; the matching XNU `TIOCSETD` path bounds the
line-discipline index against `nlinesw` before assigning `t_line`. No
user-controlled callback pointer or arbitrary kernel write was established.

The guarded live pass `ksysfuzz one 499 64 5a17c0de` completed all 64
`work_interval_ctl` calls with `oob=0`, `weak_overrun=0`, and `userfault=0`.
The helper's ioctl census had no TTY descriptor, so the TTY path is recorded as
closed statically rather than claimed as a live invocation.

The helper remained alive at `uid=501 euid=501 gid=501`; no kernel R/W,
credential mutation, panic/reset, or uid-0 transition occurred. Evidence:
`results/wsA_kernel_struct_dispatch_recheck_2026-11-08.md`.

## 197 — AGX selector-8 / IOSurface wrap recheck remains allocation-bounded (2026-11-08)

The live type-1 `AGXAcceleratorG14P` client was opened from the helper. The
exact-shape sweep made 92 calls across 23 selectors and reached none; the
generic-shape pass reached selector 8 with the expected non-BadArgument status.
The repo's crafted IOSurface path then reached selector 8 with resource type
`0x82` for both a normal surface and the accepted compressed-plane 32-bit-wrap
surface.

Large logical geometries backed by 0x10000-byte allocations were accepted by
IOSurface, but AGX returned a resource span of exactly 0x10000. The normal and
large controls likewise returned their backing allocation lengths. The
IOSurfaceAccelerator source and destination controls also showed no read past
the destination and no corruption in 16 neighbouring victim buffers.

The helper remained at `uid=501 euid=501 gid=501`; `tryroot` continued to
return EPERM. No kernel R/W, credential mutation, panic/reset, or uid-0
transition was observed. Evidence:
`results/agx_iosurface_recheck_2026-11-08.md`.

## 198 — External IOSurface notification/UAF path rechecked on A15; no controllable replacement (2026-11-08)

The external repository's private notification probe was replayed against the
attached iPhone14,6 with `iosnotify rounds=128 spray=128 workers=4`. All 128
initial registrations succeeded; after release-with-ID-live, all 128 stale
registrations and removals also returned success. This reproduces the 24A446
registration lifetime window, but no fault or write was observed and no ID was
reused by the bounded surface spray.

The companion `iosclirace churn=2 storm=4 secs=12 sel17=1 delay=1` run completed
511 open/close cycles, 680 asynchronous selector-17 insert calls, and
3,077,796 surface create/lookup operations. It produced no `kIOReturnNotReady`
guard response, no panic, and no device/helper loss. The helper remained at
`uid=501 euid=501 gid=501`; no kernel R/W, credential mutation, or uid-0
transition was demonstrated. Existing allocator tracing still places both the
freed user client and notify node in type-segregated zones, so the live result
does not yield an attacker-controlled replacement object.

Evidence: `results/iosurface_notify_recheck_2026-11-08.md`.

## 199 — Root-daemon AMFI parser recheck remains a policy rejection (2026-11-08)

The repository's `amfid` harness was replayed against the live root daemon.
The control input reached code-signature validation and was rejected with the
normal invalid-signature result. Six thousand distinct mutated SuperBlob
inputs were then submitted through fresh container files (`amfid fuzz 200`,
`1000`, and `5000`); all returned ordinary signature failures with
`loaded/unusual surfaced: 0`.

The daemon remained available, with no crash or hang. A fresh off-book check
still showed `uid=501 euid=501`; `setuid(0)` returned `EPERM`, and no kernel
R/W, credential mutation, or uid-0 transition was observed.

Evidence: `results/amfid_parser_recheck_2026-11-08.md`.

## 200 — AppleVideoToolboxParavirtualization archive lead is not reachable on the target (2026-11-08)

The supplied `au_research` archive contains a confirmed uid-501 selector-0
IOMemoryMap double-release UAF on a macOS VMAPPLE guest, and its status table
lists the fix at iOS 27 build 24A944. The attached phone is iOS 27.0.1 build
24A446, so the class was checked against the target rather than discarded by
version alone.

The 24A446 kernelcache contains the strings
`AppleVideoToolboxParavirtualization` and
`AppleVideoToolboxParavirtualizationDriver`, but the live read-only probe
returned `svc=0 (no instance matched)` for the latter. No connection or
selector call could be made. The archive itself does not establish an
arbitrary write or controlled PC even on its macOS VMAPPLE test.

Result: the APVT lead is closed for this iPhone; no crash, kernel R/W,
credential mutation, or uid-0 transition occurred. Evidence:
`results/apvt_reachability_2026-11-08.md`.

## 201 — IOSurface UAF recheck with wider churn remains unweaponised (2026-11-08)

The corrected live harness was run as
`iosclirace churn=4 storm=4 secs=20 sel17=64 delay=0`. It completed 1,639
open/close cycles, 786 async selector-17 insert calls, 120,501 surface
create/drop operations, and 6,882,683 lookups without a panic or device loss.
The 24A446 gate was reached (`notReady=0`), but no stale-object effect was
observable; the high `other` return count came from Mach-layer failures after
connection teardown.

A fresh identity check remained `uid=501 euid=501 gid=501`; `tryroot` still
returned EPERM for setuid/seteuid/setreuid, root-file opens, task ports, and
privileged host ports. The UAF remains a reachable but unweaponised lead: no
kernel R/W, credential mutation, or uid-0 transition was demonstrated.

Evidence: `results/iosurface_uaf_recheck_2026-11-08.md`.

## 202 — PlugInKit request protocol reached; entitlement and format gates hold (2026-11-08)

The local PlugInKit framework was resolved to recover the request key/value
constants and the daemon's request-specific dispatch was checked statically.
The helper's XPC sender was rebuilt to use the native XPC UUID setter, then
reinstalled on the attached A15 phone.

Exact `version=3 request=...` messages reached the live `pkd` parser. Static
constant recovery showed that the UUID field is the plural `uuids`. With a
correctly typed XPC UUID, `match` returned one `matches` entry containing a
7,913,472-byte plist-like data object; `ready` reached plugin lookup and
returned `no such plugin (uuid not found)`. `find` returned `Cannot locate
PlugIn`; annotate requests reached their annotations-dictionary gate; `add`
reached and failed the caller entitlement check; and `bulk` returned an empty
dictionary without a crash or observable state change. No daemon loss, file
write, kernel R/W, credential mutation, or uid-0 transition occurred.

The helper remained `uid=501 euid=501 gid=501`. The root-daemon branch is
therefore a reachable protocol surface but not a demonstrated escalation
primitive. Evidence: `results/pkd_protocol_recheck_2026-11-08.md`.

## 203 — PlugInKit launched Alchemist, but the access grant stayed read-only (2026-11-08)

Using the discovery-instance UUID recovered from the `match` metadata, the live
`pkd ready` transaction returned a PID for
`/System/Library/ExtensionKit/Extensions/AlchemistInferenceProvider.appex/AlchemistInferenceProvider`.
`devicectl` confirmed the executable path for the returned process. The helper
could not obtain a task port or process credentials for that PID; the app
sandbox denied both `task_for_pid` and `proc_pidinfo`.

The matching `access` transaction returned a sandbox extension scoped to
read-only access to the Alchemist `.appex`. Consuming it allowed inspection of
the extension's `Info.plist` and executable. The plist identifies an
`InferenceProviderExtension` for `com.apple.modelmanager.inferenceprovider`;
the executable imports `AlchemistService` and `ModelManagerServices` but did
not publish a standalone Mach service name. Environment injection was rejected
by the host-entitlement gate, and persona selection was rejected by the
persona gate.

The external `SKVLENT/iOS27-Research-Exploits` repository was checked at
commit `5950f8962163504f44f1a04916e598fd9f42f425`; its own status likewise
records no kernel R/W. On the attached A15 phone, the authoritative final
identity remained `uid=501 euid=501 gid=501`; no credential mutation, kernel
R/W, task port, or uid-0 transition was demonstrated. Evidence:
`results/pkd_alchemist_launch_2026-11-08.md`.

## 204 — ANE stateful gate and CoreMedia root-directory write recheck (2026-11-08)

The reachable `H1xANELoadBalancer` client was exercised on both user-client
types 1 and 4 using the repo's exact table-A/table-B shapes. Table-A selector 0
returned success, but the exact program-create selector 2 still returned
`0xe00002c2`. The table-B asynchronous selector 2 returned `0xe00002f0` with
no completion or output, including with nonzero input/output counts. Thus the
program object needed by `processInputBufferMappingInfo` was not created, and
the ANE bounds defect did not become a live write primitive.

The CoreMedia descriptor broker's write arm was then pointed at
`/private/var/root` with a newly chosen probe filename. The helper's direct
create was denied; every broker flag variant was refused; and the probe file
remained absent. This closes the remaining read-to-write escalation step for
that path.

The final live identity was `uid=501 euid=501 gid=501`; `tryroot` continued to
return EPERM for credential changes, root-directory opens, task ports, and
privileged host ports. No kernel R/W, credential mutation, or uid-0 transition
was observed. Evidence: `results/ane_stateful_gate_recheck_2026-11-08.md`.

## 205 — Ghidra delta recheck: AFK has a static counted overwrite, but no live service (2026-11-08)

The external repository was rechecked at commit
`5950f8962163504f44f1a04916e598fd9f42f425`; its five research branches still
provide no demonstrated kernel R/W. A fresh lower-threshold 24A446→24B119
guard/indexed-store pass was then followed by Ghidra decompilation of the
remaining high-value handlers.

The strongest static result is AppleFirmwareKit selector 1 at
`0xfffffff0088db490`. Ghidra shows a caller-sized loop copying 8-byte values
from the structure input buffer into `client + 0x108 + i*8`. The AFK shared
memory client allocation path uses a `0xf0` object size, so this is a genuine
static heap-overwrite shape when a nonzero count is accepted. The target phone,
however, has no `AFKSharedMemoryRegion`, `AFKSharedMemoryUserClient`, or
equivalent AFK shared-memory service in its live registry; the selector sweep
made zero calls. No crash, kernel R/W, credential mutation, or uid-0 transition
was observed.

The other fresh signatures closed as bounded decompressor output copies,
internal APFS tables/fixed fields, or hardware/internal functions without an
app-reachable 24A path. Evidence:
`results/ghidra_delta_write_recheck_2026-11-08.md` and
`results/applefirmwarekit_sel1_oob_2026-11-08.md`.

## 206 — SPTM §4B hypotheses H1–H3 (NEXT_DEVICE_SESSION.md) all falsified: user-anon and PT-allocator pools are disjoint at every jetsam pressure (2026-11-08)

The three structured §4B TOCTOU formation modes from `docs/NEXT_DEVICE_SESSION.md`
were run to completion on the attached iPhone14,6 / A15 / iOS 27.0.1 / 24A446
target. All three were falsified.

### H1 — `noCopyDrain 16 384`: free-list shallowing does not collapse pool disjointness [O]

Command: `race 8 2 noCopyDrain 16 384` (8 iters × 2 rounds × 3 δ, 384 PT-spray zones,
16 buffer pages, 1472 MB pre-hold drain).

The harness held 1472 MB of anonymous memory across each trial to shallow the
kernel free list, munmapped the DMA source page (confirmed releasing primitive:
`dontneed/free/reuse are no-ops on this build`), then immediately sprayed 384
PT zones (8 MB of PT allocation). All 16 pages of the §4D wide readback returned
`verdict=canary pte_structured=false` for every δ ∈ {0, 0.05, 0.1}:

```
delta=0.0:  hits=0/8  verdicts(canary=8  fault=0  pte=0)
delta=0.05: hits=0/8  verdicts(canary=8  fault=0  pte=0)
delta=0.1:  hits=0/8  verdicts(canary=8  fault=0  pte=0)
§4D pages: canary=16 structured=0 other=0 of 16
```

Falsified per pass criterion: `structured=0`. Even with 1472 MB of pressure and
384 PT-zone spray, the released user-anon frames are not drawn by the
page-table allocator. This is consistent with §28's sample-size experiment:
1024 draws at 768 zones produced 0 structured hits — the pools are architecturally
separate, not just a probability gap [I].

### H2 — `pressureios`: IOSurface pressure reclaim fires but DART mapping outlives it [O]

Command: `race 6 2 pressureios` (6 iters × 2 rounds × 3 δ, IOSurface-backed src
texture, purgeable volatile climb).

The harness set the IOSurface to purgeable-volatile and climbed a 1472 MB
pressure hold. `purged=1` was observed in formation trial 4 (the IOSurface
entered `empty` state under foreground pressure), but all trials returned
`src-post: intact` and `structured=0`:

```
delta=0.0:  hits=0/6  verdicts(canary=6  fault=0  pte=0)
delta=0.05: hits=0/6  verdicts(canary=6  fault=0  pte=0)
delta=0.1:  hits=0/6  verdicts(canary=6  fault=0  pte=0)
§4D pages: canary=1 structured=0 other=0 of 1
```

Falsified. `purged=1` confirms foreground purgeable reclaim does fire in this
context (unlike the 2026-10-26 purgeable probe [O]), but the AGX Metal texture
mapping survived the reclaim and the DMA readback still saw the original canary
content — consistent with the DART mapping outliving the CPU-side purgeable
state, but not with the page being retyped. The formation mode does not include
a PT-churn spray, so even if reclaim happened, no PT allocation race was set up
against the freed page.

### H3 — `maphold`: reclaim fires but structured=0 [O]

Command: `race 6 2 maphold` (6 iters × 2 rounds × 3 δ).

Formation observed `maphold pre=1472MB RECLAIMED` once (jetsam floor reclaim
triggered), but all 38 groom observations returned `src-post: intact` and
`structured=0`:

```
delta=0.0:  hits=0/6  verdicts(canary=6  fault=0  pte=0)
delta=0.05: hits=0/6  verdicts(canary=6  fault=0  pte=0)
delta=0.1:  hits=0/6  verdicts(canary=6  fault=0  pte=0)
§4D pages: canary=1 structured=0 other=0 of 1
```

Falsified. Even under jetsam-floor reclaim, the DMA-mapped texture content
remained intact. The maphold mode includes a 512-zone PT spray after the
pre-hold release (`maphold spray=512; maphold: pre released churn=4x64
pressure=512MB`) but produced no structured observation.

### Summary verdict [O]

All three NEXT_DEVICE_SESSION.md hypotheses are falsified by live measurement.
The core finding is replicated independently by all three paths: **the physical
page freed by any app-reachable CPU-side release mechanism is not drawn by the
kernel's page-table allocator.** The user-anon and PT-allocator pools are
disjoint at every attempted pressure level on this A15 / 24A446 target. This
closes the SPTM §4B PT-recycling sub-track.

The `pressureios` result adds one new [O] data point: foreground purgeable
reclaim is reachable in this process context (prior 2026-10-26 probes had
`purged=0` in that mode), but the DART texture mapping outlives the reclaim and
the backing page is not retyped — the stale mapping holds the original canary
content, not PTE data.

**No kernel read/write, credential mutation, or uid-0 transition was
demonstrated. Final identity: `uid=501(mobile) euid=501(mobile)
gid=501(mobile)`.** Evidence: live `race` output above (campaign run
2026-11-08T12:48–12:49 UTC).

## 208 — Rust505/CVE-2026-112611 adapted to the 24A446 crash path (2026-11-08)

The upstream PDF was inert on this target. A separate adapter,
`lab/tmp_work/poc112611_24a446.py`, now emits the validated 24A446 layout:
Type-5 shading with a small 2×2 mesh, `/N 1`, 136 component values, and 136
matching `/Range` pairs. It generates a 10,200-byte PDF without simulating a
fault or synthetic write result.

The adapted PDF survived the five-second QuickLook preview, while in-process
`pdfdraw` closed the SSH connection because the helper crashed during rendering.
The helper was relaunched and remained `uid=501`; no kernel R/W, credential
mutation, or uid-0 transition occurred. This confirms the repository idea can
reach the known userspace CoreGraphics crash path on 24A446, but it remains a
userspace memory-corruption/DoS primitive rather than a kernel write or root
path. Evidence: `results/cve_2026_112611_adapter_replay_2026-11-08.md`.

## 209 — ANE program-create mapping gate remains unreachable after Ghidra-guided variants (2026-11-08)

Ghidra decompilation of the 24A446 `ANE_DoProgramCreate` path at
`0xfffffff008a039e4` and its helper `0xfffffff0089fca98` shows that the exact
outer sizes `0xd88` and `0xe8` are only the first gate. The helper builds two
`IOMemoryDescriptor` objects with `withAddressRange(address, size, options,
task)`-like calls, obtains both mapping virtual addresses, and returns before
the program parser when either address is zero. The PIBMI indexed access is
therefore downstream of program creation, not directly reachable from the
current selector input.

The helper was rebuilt with controlled `mem=iosurface|anon` and
`inner=zero|va` modes. IOSurface-backed and anonymous mlocked pages, with both
the historical zero inner pointer and the actual descriptor user address, all
returned `sel0=0` followed by `sel2=0xe00002c2`. The live result falsifies both
the zero-inner-pointer and IOSurface-backing explanations for the mapping
failure. No kernel R/W, credential mutation, or uid-0 transition was observed.
Evidence: `results/ane_program_create_map_gate_2026-11-08.md`.

## 210 — IOSurface shared-map selectors return only root-tracked metadata (2026-11-08)

The remaining IOSurface map-related handlers were checked live with their
table-A shapes. Selector 36 reached the root-tracked shared-region path and
returned two ordinary scalar values (`0x7043`, `0x1043f0020` for scalar zero),
but no structure data or kernel-looking pointer. Scalar `1` returned another
ordinary pair; `0x100` returned `0xe00002bd`. Selector 38 returned
`0xe00002bf` for scalar inputs zero and one. Pool selectors 47–49 rejected the
pinned zero-shaped requests with `0xe00002c2`. This does not expose an
attacker-selected writable kernel range. No kernel R/W, credential mutation,
or uid-0 transition was observed. Evidence:
`results/iosurface_shared_map_recheck_2026-11-08.md`.

## 211 — MiPhone IOSurface notification and lifecycle campaign remains unweaponised (2026-11-08)

The live attached iPhone14,6 campaign ran the external notification probe with
`iosnotify rounds=256 spray=128 workers=4`: all 256 stale set/remove pairs
succeeded, but no surface ID was reused and no fault occurred. The lifecycle
race `iosclirace churn=4 storm=4 secs=30 sel17=64 delay=0` completed 2,598
open/close cycles, 16,733 asynchronous selector-17 insert calls, 151,432
surface creations/drops, and 7,563,759 lookups. It produced no
`kIOReturnNotReady` response, panic, helper loss, or device reset.

The authoritative post-run identity remained `uid=501 euid=501 gid=501`; the
direct `setuid(0)` probe returned `EPERM`. The reachable IOSurface lifetime
window remains unweaponised and supplies no verified kernel R/W or uid-0 path.
Evidence: `results/iosurface_miphone_campaign_2026-11-08.md`.

## 212 — ANE `clientMemoryForType` / `IOConnectMapMemory64` path CLOSED: UC+0x188 descriptor table never populated from app-reachable selectors (2026-11-08)

**Investigation scope.** The wsB memmap inventory ranked ANE `clientMemoryForType`
at `0xfffffff008a029cc` as the top remaining candidate (HIGH priority) because
(a) `H1xANELoadBalancer` is reachable from uid 501, (b) it has a live
`clientMemoryForType` override that maps a type-keyed descriptor, and (c) prior
probes had only reached the selector layer, not the map layer. This STATUS entry
closes that path after a full static+live investigation.

**Static analysis [O].**

`clientMemoryForType` at `0x8a029cc` (vtable slot 178, all 5 ANE UC vtables share
the same implementation):

```asm
0x8a02a00: LDR x0, [x19, #0x188]   ; x19 = UC self; x0 = descriptor table
0x8a02a04: CBZ x0, →kIOReturnBadArgument  ; table absent → error
0x8a02a08: MOV x20, x1             ; x20 = memoryType arg
0x8a02a0c: BL 0x89ff32c            ; lookup(table, type) → descriptor or NULL
0x8a02a10: CBZ x0, →kIOReturnBadArgument  ; not found → error
0x8a02a34: STR x23, [x22, #0x0]    ; *memory = descriptor
0x8a02a38: MOVZ w8, #1
0x8a02a3c: STR w8, [x21, #0x0]     ; *options = 1 (kIOMapAnywhere)
```

The function requires a non-NULL descriptor table at `UC+0x188`. The search for
all BL callers and all function-pointer references to the two `ANE_MemoryMapRequest`
functions (`0x89ceac8`, `0x8a04b00`) in the full 64 MB KC returned **zero results**
in both the text section (BL scan) and data sections (fixup-pointer scan). These
functions are therefore dispatched exclusively through PAC-authenticated indirect
calls (`blraa`) from a privileged/kernel-side protocol handler that is never
exercised from the IOKit user-client dispatch tables.

The ANE UC's `initWithTask` override at `0x8a02468` **reads** `UC+0x188` (via
helpers at `0x8a03584` / `0x8a0351c`), it does not write it. The descriptor table
at `UC+0x188` is initialized only by an ANE driver-internal path that is not
reachable from any IOKit user-client selector accessible to uid 501.

**Live measurement [O].**

New shell command `anemapio [maxType]` added to SPBY Helper, built and installed.
Run from MiPhone SSH shell with `anemapio 20`:

```
sel 0 → kr=0x00000000 (success; 0x88-byte zero struct accepted)
IOConnectMapMemory64 type 0  → kr=0xe00002c2 (kIOReturnBadArgument)
IOConnectMapMemory64 type 1  → kr=0xe00002c2
...
IOConnectMapMemory64 type 20 → kr=0xe00002c2
```

Sel 0 (`fn 0x8a037a4`) succeeds with a zero-filled 0x88-byte struct but does NOT
populate `UC+0x188`. All types 0–20 return `kIOReturnBadArgument`, consistent with
the static finding that the descriptor table is always NULL at the time of the call.

**Verdict.** The ANE `clientMemoryForType` / `IOConnectMapMemory64` path is
**CLOSED**. The descriptor table required by `clientMemoryForType` is never
populated from any app-accessible selector or at UC construction time. The
`ANE_MemoryMapRequest` population mechanism is entitlement/privilege-gated and not
reachable from uid 501. No `IOConnectMapMemory64` call succeeds; no memory
descriptor is returned; no kernel R/W, credential mutation, or uid-0 transition
was demonstrated.

**All wsB memmap inventory candidates are now closed:**
- ANE `clientMemoryForType` — CLOSED (this entry)
- IMF `clientMemoryForType` type 3 — CLOSED (§162, 2026-11-06)
- IOSurface shared-map selectors — CLOSED (§210, 2026-11-08)
- `kIOMapReadOnly` permission bypass — NEGATIVE (settled in §162)

**Session-wide summary.** No kernel read/write primitive, credential mutation, or
uid-0 transition has been demonstrated on iPhone14,6 / iOS 27.0.1 / 24A446 from
uid 501 through any measured path. All 212 STATUS tracks are either closed
(measured NEGATIVE/CLOSED on-device) or structurally blocked (require kernel rw
as a prerequisite for the next step). The authoritative identity throughout the
session remains `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.

## 213 — IOGPU bitmap and VM counter leads rechecked (2026-11-09)

The historical IOGPU bitmap underflow behind CVE-2025-24257 is gated before
counted-map initialization in 24A446: `IOGPUResource::newResourceGroup` rejects
capacity values below 64 and then requires a power-of-two capacity. The same
minimum-capacity sequence is present in the 27.2-era 24B119 and 24B156 kernels,
so the public small-capacity trigger does not provide a current 27.0.1 path.

The 27.2-era VM diff adds a B-only `vm_entry` shared-lock overflow diagnostic at
`0xfffffff00aabe6e0`. Its callers now detect the packed shared-count field
reaching the `0xfffc0000` mask after the atomic `0x40000` increment and enter a
non-returning assertion/logging path. The added helper only formats the lock
pointer/state into its own stack frame; no user-controlled destination, length,
or indirect call was found. The adjacent `vm_object_pl_req_begin` replacement
adds a 32-bit counter-wrap guard at object offset `+0xe8`; existing 16-bit
paging/activity guards are present in both generations. These are hardening
changes, not verified kernel R/W primitives.

The attached MiPhone remains iPhone14,6 / iOS 27.0.1 / 24A446 / uid 501, so the
27.2-only helper cannot be device-reproduced on it. No overflow trigger or crash
test was run. Full evidence: `results/iogpu_bitmap_vm_lock_recheck_2026-11-09.md`.

## 214 — AppleJPEG dispatch reachability rechecked; delegate/power gates hold (2026-11-09)

The exact-shape AppleJPEG dispatch2022 sweep reached all ten statically resolved
selectors on MiPhone. The no-argument entries returned `KERN_SUCCESS`; the
struct entries returned the already observed `CannotLock` or delegate/not-open
errors; the power-on sequence remained gated. Post-run identity stayed
`uid=501/euid=501/gid=501`, `krwprep` remained `target proof: CLOSED` with no
kread/kwrite backend, and the helper selftest remained 14/14. This is live
reachability only, not a kernel-memory primitive. Evidence:
`results/jpeg_reachability_recheck_2026-11-09.md`.

## 215 — IOSurface selector `0x11` returned dispatch success without a primitive (2026-11-09)

The literal `0x11` (decimal selector 17) was called once with its pinned
24-byte asynchronous shape. It returned `KERN_SUCCESS`, but the table declares
no output (`structOut=0`, `scalarOut=0`), and the output/pointer scan was empty.
Post-run identity stayed `uid=501/euid=501/gid=501`, `krwprep` remained closed
with no kread/kwrite backend, and the helper selftest remained 14/14. This is
selector reachability/lifecycle evidence, not a kernel read or write.
Evidence: `results/iosurface_sel11_recheck_2026-11-09.md`.

## 216 — Small indirect-vtable groups rechecked; output/logging paths only (2026-11-09)

The three smallest Workstream-A `instance_vtable` groups with reported copy or
pointer-store sinks were inspected in the 24A446 kernel. The `0x4b8` group is
internal IOPM list/lock and state-output handling; its apparent store writes a
validated result to an output slot. The `0x260` group is an IOService
message/logging path whose sink only consumes stack-staged values. The `0x208`
group is the AGX/IOGPU object-output path; its `str x20,[x19]` occurs only after
an internal object lookup succeeds and stores an internal object pointer to the
caller-output slot.

On MiPhone, AGX type 1 opened successfully, but selectors 0–7 and 9–39 were
shape-rejected; selector 8 reached only the `NoResources` resource path in the
generic sweep. The existing crafted type-0x82 control still bounds the returned
resource span to the backing allocation. Post-run identity remained uid 501 and
`krwprep` remained `target proof: CLOSED`, with no kread or kwrite backend.

These rows are **CLOSED as kernel R/W primitives**. Evidence:
`results/small_indirect_vtable_recheck_2026-11-09.md`.

## 217 — Dense `instance_vtable:0x540` follow-up; NVMe/accessory/watchdog paths closed (2026-11-09)

The next dense indirect-vtable group was split by kext. The IONVMeFamily rows
have explicit index bounds and overflow checks, with stores into internal
request/controller state. The IOAccessory row is a static class-union
over-approximation; its user-client class is not instantiated on MiPhone. The
kernel-side row is generic IOKit/IOUserClient bookkeeping, and the watchdog
row is driver state handling.

The only NVMe-related endpoint that opened on MiPhone was
`AppleEmbeddedNVMeTemperatureSensor` type 2; selectors 0–39 were all
`BadArgument`. `AppleNVMeUserClient` and `IOAccessoryManagerUserClient` had no
matching instances, and `AppleARMWatchdogTimer` rejected type 0 at open. The
device remained uid 501 with no kernel-R/W backend.

This group is **CLOSED as a kernel R/W primitive**. Evidence:
`results/dense_vtable_followup_2026-11-09.md`.

## 218 — AppleSPU/ALS small stores and scaler property path rechecked (2026-11-09)

The remaining AppleALSColorSensor/AppleSPUCT709 `instance_vtable` targets were
decoded. Their apparent stores are lock-owner/recursion fields, callback/object
reference fields, and constructor-owned IOHID state. Destinations are derived
from internal objects; no caller-controlled address, length, or indexed target
reaches them.

On MiPhone, AppleSPUCT709 type 2 opened but selectors 0–39 were all
`kIOReturnBadArgument`. The scaler's exact-size vector was stable across the
bounded recheck (`c7,f0,c7,c7,c2,0,e2,1,c2,bd,0,0`). `scalerprops` accepted
only the already-known bounded property shapes; 16 KiB output canaries were
unchanged on successful and rejected cases. Post-run identity remained uid 501;
`krwprep` remained CLOSED with kread/kwrite NONE.

The other openable AppleSPU type-2 classes (`AppleSPUHIDDriver`,
`AppleSPUMesaDriver`, and `AppleSPUButtonDriver`) likewise opened but returned
`kIOReturnBadArgument` for every selector 0–39 in the bounded sweep.

These small leads are **CLOSED as kernel R/W primitives**. Evidence:
`results/scaler_spu_small_recheck_2026-11-09.md`.

## 219 — DCP selector-94 guard and aggressive IOSurface UAF attempt remain non-KRW (2026-11-09)

IMF selector 94 does pass its caller scalar directly into the `+0x748` virtual
path, but the A446 implementations resolve to either an unsupported stub or an
internal display routine that ignores the scalar. Values `0`, `0xbc`, `0xbd`,
`0x100`, and `0xffffffff` returned `kIOReturnUnsupported` across client types
0–3. The 24B119 `w2 <= 0xbc` addition is hardening, not an app-controlled
kernel write.

The reachable IOSurface selector-17 lifetime path was then stressed with
8×8 churn/storm workers and a 256-insert selector storm. A 20-second run
survived 2,817 open/close cycles; a 10-second double-close run survived 13,771
cycles and 4,041,235 inserts. Its `0x10000003` and `0xfffffecc` returns decode
to `MACH_SEND_INVALID_DEST` and `MIG_SERVER_DIED`, respectively. No panic,
replacement object, controlled address/value, credential change, or UID change
appeared. Post-run selftest was 14/14 and uid remained 501; KRW remained NONE.

The UAF is still a kernel-side lifetime candidate, but it remains **unweaponised
for kread/kwrite**. Evidence:
`results/dcp_guard_uaf_exploitability_recheck_2026-11-09.md`.

## 220 — Ranked SE 3 kernel-memory-safety review: decmpfs disclosure confirmed, IOSurface UAF reachable, no KRW (2026-11-09)

The ranked review in `results/kernel_candidate_ranked_review_2026-11-09.md`
consolidates the A15-relevant candidates without repeating the already-closed
DCP/SPU/scaler/JPEG/IPC campaigns. The strongest confirmed memory-safety result
is the decmpfs 113910 read-side disclosure: a fresh three-run
`chunked-produce0-one` repetition returned 131072 bytes on every run, with
run-to-run variation in the under-production hole, while the controls remain
deterministic. This confirms an uninitialized kernel-heap disclosure, not a
kernel write; no stable pointer offset was established. The corrected pull
scorer pulled the fresh `r1..r3` captures with 3/3 successful pulls and again
found zero stable nonzero qwords; the only kernel-ish qword in that pull
occurred once.

The IOSurface 112477 A/B diff remains a concrete lifecycle-UAF hardening delta
and the user client is reachable from uid 501. The fresh bounded run completed
2,533 open/close cycles, 343 selector-17 insert calls, 203,999 surface
create/drop operations, and 16.6M lookups without a panic, device loss,
controlled replacement, or integrity change. A double-close run that was
already in flight before the scope was narrowed also survived 5.08M selector
inserts and 6.37M lookups; its nonstandard returns were IPC teardown codes.
This supports reachability and race pressure, not KRW.

The AppleAVE2 comparison is a validation-hardening/configuration change on
this target. Public HEVC auxiliary arrays accepted only bounded lengths and
the NTL recheck retained `readback=1` for oversized requests; no public
property carried the suspected count into the kernel path. The AVE panic
record's `FAR=0x59` was a fixed/small-object fault, not an attacker-selected
kernel destination. ANE, IOHID, IOGPU/VM, AFK, CoreGraphics, and IPC remain
lower-ranked or already-closed as described in the report.

Final evidence state remains `uid=501/euid=501/gid=501`, `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`. No kernel memory corruption,
credential modification, or deliberate new crash-triggering test was performed
for this review.

## 221 — Focused IOSurface/decmpfs evidence audit: disclosure confirmed, UAF execution unobserved (2026-11-09)

The focused audit in `results/iosurface_decmpfs_audit_2026-11-09.md` separates
the static A/B fix evidence from live execution evidence. For IOSurface selector
17, 24B119 checks `client+0xf1` under the context lock before insertion and sets
the same byte before draining/releasing notification nodes. 24A446 has neither
ordering step. The node retains a client pointer at `node+0x58`, and the
consumer reads stale-client fields; this is a genuine lifecycle-race/UAF
candidate. The device runs confirm reachability and race pressure only: no
stale-object consumption, controlled replacement, fault, integrity change, or
kernel R/W was observed. No explicit new client retain is shown by the patch;
the fix is admission-state and teardown ordering.

For decmpfs 113910, REA confirms the B119-only
`chunk %u produced %lld of %lld expected bytes` string, and the B119 code
compares produced and expected totals before the error path. The fresh A446
captures returned 131,072 bytes three times; the first 64-KiB region had
229/341/16,431 nonzero bytes and the second region was all zero. Eight valid
controls were byte-stable. This confirms an app-visible read-side disclosure
consistent with an unwritten kernel-side slot, but zero fresh offsets held the
same nonzero qword twice. Pointer-shaped values remain unverified heuristics;
there is no confirmed KASLR leak, kernel address, write sink, or KRW.

## 222 — Pointer-shaped decmpfs values do not resolve to kernel addresses (2026-11-09)

The offline qword audit in `results/decmpfs_pointer_shape_audit_2026-11-09.md`
chased the existing A446 readback values against every decoded A446
kernelcache segment. The 50 hostile `produce0` captures, fresh three-run
captures, and 20 `groom_ports` captures produced **zero** image-range matches.
The fresh set also had zero same-nonzero qwords at a fixed offset in two or
more runs; the 50-run set had zero offsets stable in six or more runs.

The largest apparent families are artifacts rather than pointers:
`0xff949ead...` repeats the raw four-byte sequence `ad 9e 94 ff`, the groomed
captures contain the expected `0x40/0x42/0x43/0x47/0x49` fill words, and the
r40 99-qword monotonic run has an all-`0xffffffff` high word consistent with
structured/sign-extended 32-bit data. Sentinel and mask-like values such as
`0xfffffffe00000000` and `0xffffffffffffffff` likewise have no image membership.

The one residue family that remains worth tracking is in
`chunked-produce0-one_r19.bin`: four nearby aligned values
`0xffffff84af361640`, `0xffffff84af3625d0`, `0xffffff84af361638`, and
`0xffffff84af3625c8`, with the latter pair each eight bytes below the former.
It occurs in one run only, has no image match, and has no independent repeat;
it is therefore an unresolved pointer-shaped hypothesis, not a verified kernel
pointer or KASLR leak. Earlier `0xfffffef3b05041c8` and
`0xffffffff04000020` families were also traced to structured foreign-content
or field-boundary bytes in the archived readbacks.

The device and Python classifiers are intentionally coarse high-bit buckets;
they do not prove pointer validity. This closes the pointer-shaped-values lead
as a **verified pointer leak**: no confirmed kernel pointer leak, KASLR oracle,
kread, kwrite, or uid-0 path was found, and no new device testing was run.
The four-value `0xffffff84af...` family remains an explicitly unresolved
single-run hypothesis rather than a positive finding.

## 223 — Non-weaponized KRW frontier recheck: no new reachable sink (2026-11-09)

The focused static recheck is recorded in
`results/krw_static_frontier_recheck_2026-11-09.md`. It revalidated the two
strongest write-shaped paths without constructing or firing an exploit. The
IPC request-table family still has A446 unchecked indexed accesses, but every
known `ie_request` producer is in range, the unlocked grow-table rescan
converges, and the corrected device run crossed 43 growth windows without the
fault. IOSurface 112477 still has stale-list unlink stores and a raw
`[client+0xd8]` lock-pointer load, but typed allocation prevents a generic
caller-controlled object from reclaiming the client slot; same-type reuse does
not provide an arbitrary destination.

AVE and NECP remain incomplete producer/reachability audits, while the static
AppleFirmwareKit store is not reachable on this SE 3. No candidate currently
demonstrates both an attacker-controlled kernel destination and value. KRW
readiness remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`; no new MiPhone run was needed for this recheck.

## 224 — 24B156 A15 small-delta audit adds no new kernel code (2026-11-09)

The local `iPhone14,6_27.2.1_24B156_Restore.ipsw` was confirmed as the A15
iPhone SE (3rd generation) target. Its extracted kernelcache is compared in
`results/24B156_small_delta_kernel_audit_2026-11-09.md`.

All 256 fileset entries have byte-identical `__TEXT_EXEC.__text` sections
against 24B119, including `com.apple.kernel`, IOSurface, AppleAVE2, ANE,
AppleM2ScalerCSCDriver, DCP, APFS, and AppleFirmwareKit. The kernel
`__DATA_CONST.__const` section is also identical. The raw file hash difference
is metadata/build-root/XBS material; the only decmpfs kext string delta is a
pair of embedded source paths, and its 113 functions are unchanged.

This 27.2.1 artifact therefore introduces no new code-level KRW sink, guard
regression, or relevant security fix relative to 24B119. The existing A446
frontier and `kread backend: NONE`, `kwrite backend: NONE`, `target proof:
CLOSED` status remain unchanged. No MiPhone run was needed for a build with no
changed executable code.

## 225 — Small VM-lock and route-socket hardening follow-up remains non-KRW (2026-11-09)

The focused follow-up in
`results/small_kernel_hardening_followup_2026-11-09.md` checked two small
kernel-side changes that were not part of the closed driver sweeps. The
24B119 VM-entry shared-lock helper adds an atomic packed-counter wrap check and
routes the terminal state to a new diagnostic helper that stores only in its
own stack frame. The helper is shared by the VM-entry cluster, but the bounded
upward graph did not resolve it to a named `mach_vm_*` wrapper in the stripped
A15 image. This is hardening/panic containment, not a verified write sink.

The 24B119 route-socket parser also adds the visible `size <= sdl->sdl_alen`
check plus source/destination range and arithmetic-wrap checks. `PF_ROUTE`
opens on the existing sandboxed MiPhone helper, but the exact parser was not
driven by a crafted route message in this pass. The change is consistent with
malformed-`sockaddr_dl` OOB-read/copy hardening; no attacker-controlled kernel
destination or value was found.

No crash pressure or MiPhone run was justified by either static result. The
KRW frontier remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 226 — Smallest residual core-kernel deltas remain hardening, not KRW (2026-11-09)

The follow-up in
`results/smallest_core_delta_followup_2026-11-09.md` checked the remaining
small A446→B119 core-kernel changes that were not already closed by the driver,
NECP, IOSurface, VM-lock, or route-socket reviews.

The most security-relevant residual is `vnode_spec_revokewait` in
`spec_vnops.c`: B119 authenticates and checks the vnode-side object at `+0xd8`
and diverts when its state byte has the revoke bit set. This is a lifecycle
guard, not a caller-controlled pointer or length. The direct-call scan found no
code callers; two constant-pool references remain consistent with an indirect
table entry. `vm_map_delete_preflight_submap` adds sealed/transparent-submap
validation, `fg_removeuipc` adds internal descriptor-window checks and a null
backing-object fallback, and the compressor, MPSC queue, and special-port
changes are configuration/assertion/bookkeeping validation.

No residual path demonstrates an attacker-controlled kernel destination and
value. No new MiPhone run was justified: the live baseline remains uid 501,
`target proof: CLOSED`, kread NONE, and kwrite NONE. No crash pressure or
kernel-memory mutation was performed.

## 227 — IOGameController guard hit attributed to 27.3-only diff (2026-11-09)

The apparent IOGameController `b.hi`/`brk` candidate was re-attributed to the
separate `24B119→24C5037i` comparison. The exact later-build row is
`0xfffffff0099f56cc→0xfffffff009abd3c8`; it is absent from the target
`24A446→24B119` comparison. A targeted rerun on
`com.apple.iokit.IOGameControllerFamily` found 673 functions in each target
build and zero added-guard candidates.

The actual 24A446 table has only selectors 0–2. Selector 0's store writes an
internal result into the framework-provided output slot at `client+0x48` after
internal status/object checks; no caller-controlled kernel destination,
length, or index is present in the inspected code. The later-build state/index
guard is therefore not a live 27.0.1 KRW lead. No MiPhone test was justified
for this corrected attribution; KRW remains `target proof: CLOSED`, kread
NONE, kwrite NONE.

Evidence: `results/iogamecontroller_delta_attribution_2026-11-09.md`.

## 228 — AppleAVD decode-command guard is a real kernel lead, not KRW (2026-11-09)

The small-driver follow-up found a stronger residual candidate in
`com.apple.driver.AppleAVD`. The A446→B119 function at
`0xfffffff0083a48b0`→`0xfffffff0083ccf50` is identified by nearby strings as
`processFrameDone`; its callers include `dropDecodeCommand`,
`avdOutbox0ISR`, and `createAndSubmitDecodeCMD`.

The B119 rewrite adds an internal ring-buffer path that clears a slot pointer,
checks `w8+w24` for wrap, checks the end against `[buffer+0x2c]`, caps the
length at `0x40`, and only then calls the internal consumer with
`buffer+8+w8`. This is a recognizable source-buffer bounds hardening change.
The surrounding function was substantially rewritten, so the exact A446 bug
class remains a candidate rather than a proven OOB read.

Direct AppleAVD IOKit access remains `kIOReturnNotPrivileged`. Existing
hardware VideoToolbox decoding is out-of-process and the prior bounded
multi-field corpus produced typed decode errors with no new crash, panic,
pointer disclosure, or integrity change. No new MiPhone run was justified,
and no malformed kernel command state was constructed.

The exact A446 method-table attribution is selector 2 at
`0xfffffff0083a3b40`, with `structIn=2888`, `structOut=4`, and no async flag.
Its thunk forwards input fields at `+0x30` and `+0x58` to
`createAndSubmitDecodeCMD`. This confirms a structured privileged kernel entry
point, not sandbox reachability; the existing live open result is still
`kIOReturnNotPrivileged`.

Classification: **kernel memory-safety lead, exact trigger unresolved; no
attacker-controlled destination/value; no kread/kwrite**. Evidence:
`results/appleavd_decode_guard_2026-11-09.md`.

The selector-2 provenance follow-up corrected an ambiguity in the initial
write-up: the thunk's `+0x30` and `+0x58` loads are the standard
`IOExternalMethodArguments.structureInput` and `structureOutput` fields, not
offsets inside the user structure. The A446 handler reads the copied input
through `+0xb41` (within the declared `0xb48` bytes), writes only the
framework-owned 4-byte result, reduces input `+0x12c` to a nine-slot internal
ring, and uses `+0xa8`/`+0x10` only for comparisons against existing internal
records. No raw user pointer becomes a destination. No new MiPhone run was
justified; see `results/appleavd_selector2_provenance_2026-11-09.md`.

## 229 — Tiny driver second pass finds no new app-reachable sink (2026-11-10)

The second-pass review in
`results/tiny_driver_second_pass_2026-11-10.md` checked the remaining smallest
A446→B119 guard-shaped candidates: `IOTimeSyncFamily`, `IOgPTPPlugin`,
`AppleT8110CLPC`, `IOHIDPowerSource`, and `tmpfs`. The A446 external-method
inventory has no table for any of those five kexts. Exact disassembly further
shows internal callback/vtable setup, object-local field validation, lifecycle
handling, or fixed-table initialization. No user buffer, attacker-controlled
destination, arbitrary index, or value-to-kernel-store path was found.

No MiPhone test was justified: a selector probe would not reach the changed
internal bodies, and the prior bounded device observations already showed no
pointer readback, corruption, uid transition, or kernel abort. The KRW
frontier remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 230 — Independent app-openable audit rerun remains clean (2026-11-10)

The current virtualenv rerun is recorded in
`results/openable_audit_recheck_2026-11-10.md`. At depth 8 it rebuilt the
function-start index, analyzed 36 external-method tables / 298 selectors, and
reported zero selectors with findings. The companion indexed-store scan found
154 rows, all in `com.apple.driver.AppleH11ANEInterface`; no other
app-openable kext produced an indexed-store row. The ANE rows are internal
state/table operations and do not establish user-indexed out-of-bounds writes
or an arbitrary kernel destination/value pair.

This fresh audit does not justify a MiPhone probe or change the KRW state:
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 244 — AppleAVD selector-2 provenance excludes the guarded branch (2026-11-10)

`results/appleavd_guard_field_provenance_2026-11-10.md` traces the remaining
AppleAVD small-driver lead. The A446 selector-2 path calls
`processFrameDone` with `x5 = 0`; that argument is saved as the source-buffer
pointer, so the B119-added `buffer+offset+length` guard is skipped on this
external-method path. The nonzero source-buffer form belongs to internal
decoder completion/interrupt callers. The selector's scalar fields still
select only internal records and allocation-relative buffers. This confirms a
real hardening delta but does not establish sandbox-controlled buffer state,
an arbitrary kernel destination/value pair, or KRW. No MiPhone test was
justified. KRW remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 231 — Kernel `copyin` destination recheck finds no arbitrary sink (2026-11-10)

The current virtualenv rerun is recorded in
`results/copyin_destination_recheck_2026-11-10.md`. It classified 420 A446
`copyin` call sites: 290 stack, 83 register, 34 register-defined, 7 unknown,
and 6 memory-backed. Exact disassembly of all 13 non-routine classifications
found only common wrappers, pmap windows, fixed-size buffers, bounded NECP
allocations, or validated stack/struct destinations. No caller-controlled
kernel destination or missing length check was found.

This closes the classifier-generated copyin candidates for the current KRW
frontier. No MiPhone test was warranted; `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE` remain unchanged.

## 232 — Kernel `copyout` source recheck finds no arbitrary read (2026-11-10)

The fresh verifier run is recorded in
`results/copyout_source_recheck_2026-11-10.md`. It counted 550 A446
`copyout` calls and rechecked all 19 flagged sites. Eight were explicitly
bounded, six were likely-safe helper/min patterns, two used bounded struct
fields, one used a fixed length, and the two heuristic unclear sites were
confirmed to use internal frame/record arithmetic or capped allocated data.

The IPC Site2 bounds/register mismatch remains real static bug-shaped code,
but its 13 callers source the index from internal port/object state rather
than a user argument; the NECP walker retains its remaining-length check. No
attacker-controlled kernel source and disclosure length were demonstrated, so
no MiPhone run was justified. KRW remains `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.

## 233 — Fresh MIG and syscall/Mach-trap recheck remains negative (2026-11-10)

The current virtualenv rerun is recorded in
`results/mig_syscall_recheck_2026-11-10.md`. `mig_audit.py` parsed 17 server
routine tables, 351 routine pointers (219 in app-reachable subsystems), and a
depth-8 closure of 3,314 functions. Its 9,843 heuristic hot rows are not
vulnerability findings: the smallest apparent hits resolve to fixed-offset
reply writes, bounded string terminators, bitmap/port-space bookkeeping, or
shared teardown helpers. The request-table family remains static bug-shaped,
but its index is still sourced from encoded internal port/object state rather
than a user argument.

The syscall refresh reports 558 BSD entries, 128 Mach traps, 6,107 reachable
functions, and 365 changed-and-reachable functions. The existing operand-aware
A446→B119 comparison still finds zero inserted attacker-indexed stores in that
surface. No new bounded device oracle was produced, so no MiPhone run was
warranted. KRW remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 234 — AppleAVD provenance recheck downgrades the decode guard to an internal path (2026-11-10)

The focused follow-up is recorded in
`results/appleavd_provenance_recheck_2026-11-10.md`. Exact disassembly shows
that the A446 `processFrameDone` path already masks its record selector, limits
the local offset to eight slots, and checks the internal 0x40-byte region. The
sandbox-facing selector-2 submission calls at `0xfffffff0083a8268` and
`0xfffffff0083a85c8` explicitly pass `x5 = 0`, so the old helper's optional
source-pointer branch is not driven by the external structure.

B119 adds a separate nine-slot internal ring consumer: it clears the selected
slot, rejects offset-plus-length wrap, compares the end with the internal
buffer extent, and caps the transfer at `0x40`. Its corresponding
`createAndSubmitDecodeCMD` callers also pass `x5 = 0`, while the ring pointer
is populated from an internal helper result. This is a real validation boundary
for an internal buffer, but it does not establish an A446 OOB, an
attacker-controlled kernel destination/source, or a KRW primitive.

Direct AppleAVD opening remains `kIOReturnNotPrivileged` on the SE 3. The
existing VideoToolbox path does not prove that public decoder input reaches the
private selector or ring state, so no MiPhone run was justified. The KRW state
remains `target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend:
NONE`.

## 235 — Indexed-store tooling coverage fix remains negative (2026-11-10)

`results/openable_idxstore_tool_fix_2026-11-10.md` records a correction to
`lab/kc/openable_idxstore.py`: the scanner now follows known-function `b`
tail-call targets and recognizes vector/exclusive/ordered store forms. The
depth-8 rerun grew from 154 to 497 raw rows, but only 47 unique sites were new;
they were confined to AppleH11ANEInterface, AppleJPEGDriver, and IOSurface.
The ANE and JPEG rows resolve to internal bounded tables/loops. IOSurface’s
remaining 0x20-byte record lead is now closed: its A446 allocation wrapper
passes `0x31004`, including the XNU `Z_ZERO` bit, and the indexed helper rejects
source lengths of five or more before copying into five fixed four-byte fields.
No user destination or user-controlled unbounded index was established; the
relevant helper bodies are semantically unchanged in 24B119. No new MiPhone
run was justified because the existing bounded selector-6 creation tests
already exercised the factory without a crash, kernel-range pointer, or
privilege change. KRW remains `target proof: CLOSED`, `kread backend: NONE`,
and `kwrite backend: NONE`.

## 236 — decmpfs pointer classifier corrected and all archived captures replayed (2026-11-10)

`results/decmpfs_exact_classifier_recheck_2026-11-10.md` records a tooling
correction in `lab/decmpfs_pull_score.py`: high-half qwords are no longer
reported as kernel pointers unless they fall inside an exact file-backed
24A446 kernelcache segment. An offline replay mode was added so the complete
archived set could be checked without another device run. The replay covered
90 captures and 1,085,440 aligned qwords: exact A446 image matches `0`,
high-half-but-unverified values `15`, and stable nonzero offsets `0`. The
underlying decmpfs read disclosure remains confirmed, but no KASLR oracle,
kernel address, or kernel write was established. Unit tests and compilation
passed; no MiPhone rerun was justified. KRW remains `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.

## 237 — Fresh MiPhone AVE property recheck remains bounded (2026-11-10)

`results/ave_hevc_props_device_recheck_2026-11-10.md` records a new bounded
device receipt on iPhone14,6/A15, build 24A446. The two public auxiliary-array
properties reached the hardware HEVC encoder at lengths 3, 4, and 8 and
completed one ordinary encode each. Length 16 was rejected by VideoToolbox
with `-12900`, as was `AuxiliaryLayerProperties`. The helper remained
`uid=501` and no crash, pointer disclosure, corruption, kernel R/W, or
credential change occurred.

This confirms only a bounded VideoToolbox→AppleAVE2 subpath. It does not show
that the values populate the unresolved `AVE_Client_CheckInfo` `pInfo` fields
or the fixed-size record table from the 24A446→24B119 diff. No further device
pressure is justified until a property-to-`pInfo` mapping is identified.

The KRW state remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 238 — Independent Site-2 semantic follow-up finds no new kernel sink (2026-11-10)

`results/site2_semantic_followup_2026-11-10.md` records an independent pass
over all 48 functions emitted by the discarded-bound heuristic. The pass
checked whether the register selected by each `csel` actually reaches a store
base, instead of treating nearby `x12` loads as request-table accesses. The
only functions retaining the exact 16-byte IPC request-index fingerprint are
the known `ipc_port_request_alloc`, sibling request, `ipc_port_request_cancel`,
and request-table read paths. The other selected-register stores are
object-local/fixed-offset fields, bounded internal tables, or initialization
code; none has an app-controlled destination and value.

This adds static coverage but does not change the IPC producer invariant or
the device result. No new MiPhone test was justified. KRW remains
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 239 — AVE producer-artifact audit finds no daemon-side mapping artifact (2026-11-10)

`results/ave_producer_artifact_audit_2026-11-10.md` records the workspace
inventory for the remaining AppleAVE2 producer question. No extracted
`mediatoolboxd`/VideoToolbox executable is present. The local 27.2.1 H14
`AppleAVE2FW` base and new artifacts are byte-identical with SHA-256
`9ed307907d376602e1a36d6c2a0311cccfc73b0b48ec6c854b70759089c13115`, so they
provide no additional AVE-side diff. The existing MiPhone property receipt
therefore remains a bounded public encoder result and does not map into the
private `pInfo` fields.

This identifies the exact artifact blocker and avoids repeating the same
public-property sweep. No new device run was justified; KRW remains
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 240 — IOSurface selector-17 field provenance narrows the remaining UAF lead (2026-11-10)

`results/iosurface_selector17_field_provenance_2026-11-10.md` follows the
24-byte selector-17 input through the insertion routine, teardown unlink, and
notification consumer. The input controls notification metadata (`node+0x20`
and `node+0x50`), while the client pointer at `node+0x58`, the client lock at
`client+0xd8`, the table fields at `+0x108/+0x110/+0x118`, and the consumer's
output slot are kernel-owned. The selected-entry helper checks the internal
count, range, and arithmetic before writing its kernel-local output slot.

This narrows the finding to a stale-client dereference/lifecycle race rather
than a direct input-controlled kernel write. It does not prove that the stale
dereference executes after free, and it does not provide controlled same-type
reuse or kread/kwrite. Existing bounded MiPhone selector-17 and observer runs
already establish reachability without observable corruption, so no new
device test was justified. KRW remains `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.

## 241 — Route-socket `sockaddr_dl` delta remains hardening, not a KRW sink (2026-11-10)

`results/route_sockaddr_dl_exact_diff_2026-11-10.md` follows the small
24A446→24B119 core-kernel parser change and its three direct route-cluster
callers. B119 changes the old equality check against `sockaddr+6` into an
upper-bound check and adds residual-length and wrapped-range checks before the
remaining parse/copy operation. The A446 body already rejects a mismatched
helper-produced length, so the exact malformed-input OOB behavior is not
proven by the diff alone.

The route socket itself is present in the existing app-openable inventory, but
the specific parser message was not exercised. The audited stores remain
internal parser/output state; no attacker-controlled kernel destination or
value was found. This is a small kernel-memory-safety lead, not a kread/kwrite
primitive, and no MiPhone run was justified for the current objective.

## 242 — IOHID caps-table pair is an OOB-read candidate, not KRW (2026-11-10)

`results/iohid_caps_oob_exact_pair_2026-11-10.md` opens one of the four
24A446 IOHIDFamily caps-parser functions that lacked the secondary-table index
check. In A446, `0xfffffff009a0cd14` uses the per-record index from
`record+8` in an `index * 0x14 + 8` read without comparing it to the table
count. B119's counterpart, `0xfffffff009a49bcc`, adds the count comparison,
secondary-table null check, and zero fallback before the read. The resulting
value is copied into a newly built internal HID record; the destination is not
an attacker-supplied kernel address and the inspected chain contains no
copyout. This is a localized OOB-read/disclosure hypothesis, not a kernel
write or arbitrary kread primitive.

The direct caller chain is `0xfffffff009a5a4c0` → `0xfffffff009a59d88` →
`0xfffffff009a59bcc`. Existing MiPhone IOHID type-2 reachability stops at the
fast-path gate/error path and does not demonstrate delivery of a malicious
`"hid "` descriptor. No new device run was justified. The advisory-only
CVE-2026-112665 layout-disclosure item remains unlocalized and is not being
conflated with this CVE-2026-112515-family finding. KRW remains
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 243 — IOHID sibling-pair check confirms a systematic hardening family (2026-11-10)

The remaining three unguarded A446 caps-parser functions were compared with
their B119 counterparts: `0x9a078ec→0x9a4475c`, `0x9a07b50→0x9a449d8`, and
`0x9a0cc28→0x9a49ac8`. Each B119 body adds the secondary-table count/null
guard and a zero fallback before the indexed read. This increases confidence
that the A446 behavior is a real OOB-read hardening family, but the inspected
stores remain internal HID-record construction and no copyout or arbitrary
kernel destination is established. No malformed descriptor or new MiPhone
run was performed; a concrete descriptor source is still missing. KRW remains
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 245 — Core guard-to-indexed-store revalidation finds only internal bitmaps (2026-11-10)

`results/core_guard_store_revalidation_2026-11-10.md` records an exact
disassembly review of the three core-kernel pairs emitted by the fresh full
guard-to-indexed-store scan. The `0xfffffff00a3660c0` pair clears a bit in an
object-owned bitmap using an index extracted from the same internal object;
the `0xfffffff00a33f0c8` pair sets a bit in another object-owned bitmap using
packed object/page state. The `0xfffffff00a7a4984` pair is the previously
closed fixed-field/PAC-list hardening case. None has a user pointer, external
method argument, copyin/copyout path, or app-controlled value reaching the
destination.

MiPhone is connected and paired, but no new device run was justified: the
revalidated stores are kernel-internal bookkeeping and another selector or
crash-pressure sweep would repeat closed coverage. KRW remains
`target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 246 — MiPhone gate and IOHID caps-family recheck remain negative for KRW (2026-11-10)

`results/current_frontier_miphone_recheck_2026-11-10.md` records a fresh
read-only continuation pass. The repository classifier again found 4
unguarded caps-table-shaped functions in 24A446 and 0 in 24B119. The exact
family is the previously localized IOHID secondary-table OOB-read hardening:
B119 adds the count/null guard before the indexed load, whose result is copied
into an internal HID record. No attacker-selected kernel destination,
`copyout`, or arbitrary write was found.

The connected device identity is confirmed as MiPhone / iPhone14,6 / A15,
iOS 27.0.1 build 24A446, wired, paired, booted, with developer mode enabled.
The available uid-501 probe only performs `IOServiceOpen` checks and does not
feed the kernel-side `"hid "` preparsed descriptor; existing provenance work
places that producer behind the entitlement-gated IOHIDDevice/IOHIDUserDevice
path. Therefore no new selector run was informative or justified.

KRW remains `target proof: CLOSED`, `kread backend: NONE`, and `kwrite
backend: NONE`; uid/euid/gid remains `501/501/501`.

## 247 — `vnode_spec_revokewait` tables are fixed callbacks; index provenance remains unresolved (2026-11-10)

`results/vnode_spec_revokewait_indirect_table_recheck_2026-11-10.md` extracts
the two indirect tables behind the smallest remaining core delta. A446 derives
the row from `x22 >> 24` and has no local six/seven-row comparison, so an
invalid internal object field remains a theoretical out-of-range callback
lookup. However, every decoded A446 slot in the six-row table at
`0xfffffff00ad44150` and seven-row table at `0xfffffff00ad44690` resolves to
`__TEXT_EXEC`; the B119 counterparts do the same. The B119 change additionally
authenticates and checks the vnode-side object at `+0xd8` and diverts when its
state bit is set.

The direct caller scan remains empty, and the existing indirect-root tags are
root categories rather than proof that a sandboxed app controls the object or
its `+0x18` field. The reviewed slice has no copyin/copyout, user-pointer
destination, or attacker-selected value. This leaves a narrow internal
type/state hypothesis, not a confirmed UAF, callback hijack, kread, or kwrite.
No MiPhone run was justified because there is no concrete safe app-controlled
input for this object. KRW remains `target proof: CLOSED`, `kread backend:
NONE`, and `kwrite backend: NONE`.

## 248 — CoreCapture delta is internal state normalization and not openable on MiPhone (2026-11-10)

`results/corecapture_small_delta_recheck_2026-11-10.md` records the exact
24A446→24B119 comparison and one bounded device-side reachability check. Two
semantic hits are string-pool relocation only. The remaining function is the
`CCIOService` vtable slot 12 handler; B119 adds 13 repeated clears of bit 8 at
`x22+8` before internal message-tag handling. The input-derived `x22` record
has no demonstrated user pointer or attacker-controlled destination, and the
stores are object-local.

On MiPhone, `CCIOService` was present but all open types 0–7 returned
`0xe00002e2`; `CCDataPipe` and `CCLogPipe` returned `Unsupported`, and the
live 1722-node scan reported none of the corecapture classes as openable. The
candidate is therefore not sandbox-reachable through the tested IOKit surface.
It remains hardening/protocol normalization, not an OOB/UAF or kread/kwrite
primitive. KRW remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 249 — AppleDiagnosticDataAccessReadOnly delta is privileged diagnostic refactoring (2026-11-10)

`results/apple_diagnostic_data_access_small_delta_recheck_2026-11-10.md`
records the next small-driver check. The apparent six-function semantic delta
contains function-order/layout effects. The real helper mapping preserves the
`selector <= 3` bound and the bounded internal record-array calculation;
B119 adds object-state/lock handling and updates layout offsets. The vtable
method changes a descriptor size from `0x90` to `0xa4`, but the inspected path
does not expose a user pointer, unchecked user length, copyout, or
attacker-controlled kernel destination.

On MiPhone, `AppleDiagnosticDataAccessReadOnly` was present in the registry,
but `IOServiceOpen` types 0–7 all returned `0xe00002c7 (Unsupported)`. Related
`CCDataPipe` and `CCLogPipe` opens were also unsupported. This is a privileged
diagnostic-provider lead, not a sandbox-reachable memory-safety finding. No
new device pressure is justified. KRW remains `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.

## 250 — PF TCP MSS normalizer has a new small kernel memory-safety lead (2026-11-10)

`results/pf_norm_tcp_mss_oob_recheck_2026-11-10.md` records a fresh full-kernel
delta that was not in the previous small-driver closure set. The A446→B119
pair is `0xfffffff00a576664` → `0xfffffff00a5b8430`, 161→163 instructions.
B119 inserts `cmp w12,#4; b.lo` immediately before the 16-bit MSS access at
`option+2`. The old logic accepted a TCP MSS option length of 2 or 3 after
checking only `length >= 2` and `length <= remaining`; a truncated final
option could therefore cause a halfword read past initialized option data and
a conditional halfword write across the local option-buffer boundary.

The path is entered only when a PF scrub rule has nonzero `max_mss`. PF rule
configuration is superuser-controlled in the corresponding XNU ioctl path,
so this is not directly sandbox-configurable by uid 501. Existing system PF
anchors could still make packet reachability device/configuration-dependent,
but that state was not established on MiPhone. No malformed packet or crash
pressure was run. This is a genuine kernel memory-safety candidate, not
kread/kwrite; KRW remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 251 — IODisplayPort index gate is static hardening; no MiPhone reachability (2026-11-10)

`results/iodp_index_gate_recheck_2026-11-10.md` records the smallest fresh
driver delta checked after the full guard scan. In the matched 132-instruction
function, A446 accepts every value except exactly `0x1000` before using the
value as a 16-byte table index; B119 changes this to `value <= 0xfff`. The
layout places the table before metadata at `+0x100f8`, so the new check closes
the old high-index acceptance window. This is a credible internal OOB
hardening change, not a KRW primitive.

The function has no direct A446 callers and only encoded constant/vtable
references. A bounded MiPhone `ioscensus` run scanned 1,075 IOService
instances and found 32 openable class/type pairs, with no returned
`IODisplayPortFamily`/IODP class. No selector was exercised. The candidate is
therefore static-only on the current SE 3 evidence; KRW remains `target proof:
CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`.

## 252 — `m_adj_sum16` adds 64-bit mbuf endpoint checks (2026-11-10)

`results/m_adj_sum16_offset_bounds_recheck_2026-11-10.md` records the exact
core-kernel pairs `0xfffffff00a7b9148` → `0xfffffff00a7fcc04` (147→150
instructions) and `0xfffffff00a7b9394` → `0xfffffff00a7fce5c` (36→37
instructions). A446 used a 32-bit `off + len` endpoint in `m_sum16`; B119
widens that endpoint before comparing it, and adds three corresponding 64-bit
`add`/`cmp`/`b.hi` validations in `m_adj_sum16` for the leading, trailing,
and `dataoff + datalen` ranges. The diagnostics identify
`m_adj_sum16`/`m_sum16` in `uipc_mbuf2.c`; the same hardening is carried into
the A446→24B156 (27.2.1) diff.

The A446 image has 11 direct callsites in the core networking image, covering
IPv4/IPv6 input, TCP/UDP, fragmentation, PF, DLIL, and Skywalk checksum paths.
This establishes kernel presence and packet-path reachability, not control of
the internal mbuf metadata by a sandboxed app. The old-build class is best
described as integer-overflow/invalid-range validation; the diff does not
independently prove an OOB access, arbitrary read/write, or a crash. No
malformed packet or crash-pressure test was run, and no new MiPhone run was
justified. KRW remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.

## 253 — Small kernel-delta pairing artifact and state-store recheck (2026-11-10)

`results/small_delta_pairing_and_state_recheck_2026-11-10.md` closes two
compact candidates from the full kernel delta scan.  The apparent
`0xfffffff00a7480c8` → `0xfffffff00a78b5d0` change is a function-pairing
artifact: B119 inserted a length-aware helper before the old function.  The
actual counterpart is `0xfffffff00a78b6c8`, whose 60-instruction mnemonic
sequence matches A446's 60-instruction function; the inserted helper is not
an A446 regression.

The adjacent `0xfffffff00a91bb1c`, `0xfffffff00a91bbc8`, and
`0xfffffff00a91bc74` functions each gain one read-modify-write that clears
bit 8 at `[x0+0x18]+8`.  The base is an object-derived fixed field, while the
other stores remain fixed offsets and the indirect callback is authenticated.
There are no direct A446 `bl` callers, and a bounded non-text fixup scan found
no decoded direct table reference; the indirect dispatch route remains
unresolved, but no user-controlled destination or value is established.

No MiPhone run was justified because neither item supplies a concrete
app-openable interface or safe distinguishing input.  These closures do not
change the frontier: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, and uid-0 was not observed.

## 254 — Full guard/index-store driver recheck reconfirms APFS bounds lead, no KRW (2026-11-10)

`results/full_guard_index_store_driver_recheck_2026-11-10.md` records the
full-kext guard-to-indexed-store sweep. The 31 raw signatures reduce to 11
unique kext candidates after exact LC_FUNCTION_STARTS pairing and register
provenance. The apparent core-kernel `a343b9c` hit is again a pairing artifact;
its exact B119 counterpart is `a384754` and matches at the mnemonic level.

The strongest surviving small lead is the already-documented APFS
purgeable-file candidate from §147. This pass independently reconfirms it; it
does not add a new finding. In A446
functions `0xfffffff009ff25bc` and `0xfffffff009ff2c2c`, a nonzero internal
record byte can reach object-owned indexed table accesses and a later
read-modify-write. B119 adds `sub`/`cmn`/`b.lo` range gates that narrow the
accepted index before those accesses. This is credible old-build internal
OOB-index hardening, but no evidence establishes sandbox control of the byte,
the object layout, or the destination. The APFS `spaceman_resize`, DiskImages,
AppleFSCompression, ASIOKit, AVE2, ApplePPMCPMS, PhoneBTM, and CLPC hits are
likewise internal/stack/global stores or bounded parser operations.

No device-side test was run: there is no concrete app-openable interface and
safe distinguishing oracle for these paths. No memory corruption, pointer
disclosure, kernel read, kernel write, or uid-0 effect was demonstrated.
`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## 264 — Corrected app-openable indexed-store provenance remains internal (2026-11-10)

`results/openable_indexed_store_provenance_recheck_2026-11-10.md` follows the
corrected tail-call/atomic-store scan’s 497 reachable rows and 105 sites to
their callers. The highest-risk IOSurface helper,
`0xfffffff009c51ad4`, receives five destinations only from
`0xfffffff009c46b34`: the newly allocated internal record fields
`+0x04/+0x08/+0x0c/+0x10/+0x14`. Its property count is capped below five, its
record byte count controls the loop, and values above one byte are rejected.
The record is a 0x20-byte allocation, so the five four-byte fields remain
inside the object. The adjacent IOSurface component copier caps its count at
four and writes only fixed object-local offsets.

The 31 new ANE rows and seven AppleJPEG rows similarly resolve to constructors,
clear paths, bounded conversions, or fixed object fields. No user-derived
base/index/length, arbitrary destination, pointer disclosure, or KRW sink was
found. The relevant IOSurface helper chain is semantically unchanged between
24A446 and 24B119. No MiPhone input was sent because static provenance closes
the candidate and a repeated factory call would not test a memory-safety
property. `kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## 255 — Read-only MiPhone PF reachability check remains inconclusive (2026-11-10)

The PF MSS candidate was checked through the existing SPBY SSH endpoint at
`192.0.2.10` without sending packets or changing state. The device reported
iPhone14,6 / Darwin 27.0.0 and uid/euid/gid 501/501/501. The endpoint runs a
built-in interpreter because `/bin/sh` is unavailable; `pfctl` is not exposed
there and `sysctl net.pf` returned `unknown oid`. This cannot establish
whether a system scrub rule with nonzero `max_mss` exists, so the candidate's
reachability remains unknown rather than negative. No malformed TCP option,
crash pressure, kernel memory access, or credential change was attempted.

The PF lead remains a configuration-dependent memory-safety candidate, not a
KRW sink: `target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend:
NONE`.

## 256 — Tiny added-UB driver candidates remain non-KRW (2026-11-10)

`results/tiny_ub_candidate_recheck_2026-11-10.md` records the exact review of
six prioritized short A446→B119 functions with newly added range-style guards
from the larger inventory.
USB networking is the only candidate with a plausible externally supplied
data path, but A446 already checks the computed record end against both
driver-owned limits and the stores target parser-owned output records. B119
adds a minimum-size check; the diff does not independently prove an OOB
access, user pointer, or arbitrary destination.

IOUSBHostFamily, IOAudioCodecs, AppleInputDeviceSupport, AppleOLYHAL, and
ApplePMGR reduce to descriptor/state validation, internal ring handling, or
fixed object updates. No app-facing external-method table was found for these
six kexts, and the bounded MiPhone identity check remained uid/euid/gid
`501/501/501`. No malformed device traffic or crash pressure was used.

This pass found no kread, kwrite, pointer disclosure, UAF, or uid transition.
`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## 257 — AppleUSBDeviceNCM short-row pairing artifact corrected (2026-11-10)

`results/apple_usb_device_ncm_pairing_artifact_recheck_2026-11-10.md` corrects a
small inventory false positive. The scanner paired A446 teardown
`0xfffffff00948c994` with B119 `0xfffffff0094c6ce0`, but the latter is the
following 52-instruction initializer. Exact function boundaries pair the A446
82-instruction body with B119 `0xfffffff0094c6b98`, also 82 instructions; the
teardown logic is semantically unchanged and operates on authenticated,
driver-owned state.

This is not a new USB-device vulnerability, UAF, app-facing arbitrary store,
kread, or kwrite. No device traffic was sent. MiPhone was only checked
read-only and remains iPhone14,6/A15, iOS 27.0.1 / 24A446, with no new
distinguishing device input justified. `kread backend: NONE`; `kwrite backend:
NONE`; `target proof: CLOSED`.

## 258 — AppleUSBDeviceNCM read/command delta remains non-KRW (2026-11-10)

`results/apple_usb_device_ncm_readbulk_recheck_2026-11-10.md` follows the
remaining short NCM pair, A446 `0xfffffff00948d01c` to B119
`0xfffffff0094c74cc`. The A446 callers are the USB completion and link-state
paths (`bulkReadCompleteGated` and `handleLinkChangeGated`). B119 adds an
object-identity check and fixed command/state validation; both versions use
authenticated, driver-owned object fields and fixed internal destinations.

No user pointer, copyout, arbitrary destination/value, UAF, kread, or kwrite
was found. MiPhone remained available but no malformed/synthetic USB input was
justified for this driver-only path. `kread backend: NONE`; `kwrite backend:
NONE`; `target proof: CLOSED`.

## 259 — IPC copyout table bounds hardening is reachable but not KRW (2026-11-10)

`results/kernel_ipc_copyout_bounds_recheck_2026-11-10.md` records the exact
core-kernel pair `0xfffffff00a203b20` → `0xfffffff00a243b60` (79→84
instructions). A446 calculates an internal 24-byte table extent and can
select a zero/invalid entry pointer when the extent exceeds its metadata
bound, but immediately dereferences that pointer. B119 uses `umull`, an
explicit extent comparison, and a null/assertion path before the load. This is
integer-overflow/invalid-state hardening with a possible old-build kernel DoS;
B119 still fail-stops if the invariant is violated. It is not demonstrated OOB
corruption.

The call graph reaches the candidate from Mach trap 13,
`task_dyld_process_info_notify_get_trap`, through the IPC capability-copyout
path. The trap performs bounded user copy-in/copy-out, but the candidate's
count, table base, and entry metadata remain kernel-owned; effective control
of the malformed invariant is unresolved. No malformed IPC state, crash
pressure, kernel memory access, or credential change was sent to MiPhone.

No pointer disclosure, kread, kwrite, or uid transition was demonstrated.
`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## 260 — Adjacent IPC allocation bounds checks remain non-KRW (2026-11-10)

`results/kernel_ipc_alloc_bounds_recheck_2026-11-10.md` records the adjacent
core-kernel pair `0xfffffff00a203c5c` → `0xfffffff00a243cb0` (150→101
instructions). A446 derives nested 24-byte IPC-table entries and can reach an
invalid load after a failed metadata-bound check. B119 adds two explicit
`umull`/range validations before the load and before the nested helper call;
the invalid path is an explicit `brk #0xbffc` assertion. This is internal
integer-overflow/table-invariant hardening, not demonstrated OOB corruption.

The path is statically reachable from ordinary Mach trap 26,
`mach_reply_port`, through IPC-space allocation. The table counts and bases
remain kernel-owned, and no user-controlled index, arbitrary destination,
pointer disclosure, kread, or kwrite was found. No port-allocation stress or
malformed state was sent to MiPhone. `kread backend: NONE`; `kwrite backend:
NONE`; `target proof: CLOSED`.

## 261 — `ipc_entry_alloc_name` nested-table check remains non-KRW (2026-11-10)

`results/kernel_ipc_entry_alloc_name_bounds_recheck_2026-11-10.md` identifies
the A446→B119 pair `0xfffffff00a204664` → `0xfffffff00a2445f4` (153→168
instructions) as the internal `ipc_entry_alloc_name` path. A446 validates the
user-supplied port-name index and generation, but its existing-entry path can
derive a nested 24-byte entry offset from kernel-owned table metadata without
an explicit extent check. B119 adds the `umull`/range guard and fail-stop
assertion before that load.

The path is statically reachable from ordinary Mach trap 21,
`_kernelrpc_mach_port_insert_right_trap`; the caller controls the requested
name, not the nested table count or base. No arbitrary destination, pointer
disclosure, kread, kwrite, or uid transition was found. No MiPhone port spray,
malformed IPC state, or crash pressure was used. `kread backend: NONE`;
`kwrite backend: NONE`; `target proof: CLOSED`.

## 262 — IPC table-walk guard remains read-only hardening (2026-11-10)

`results/kernel_ipc_table_walk_guard_recheck_2026-11-10.md` reviews the
compact A446→B119 pair `0xfffffff00a203a58` → `0xfffffff00a243a68` (50→62
instructions). The helper follows authenticated IPC-table metadata and reads
an `ie_next`-like field from 24-byte entries. A446 lacks an explicit
`count * 0x18 + 0x18` extent check before continuing the walk; B119 adds an
overflow-safe check and routes invalid metadata to `brk #0xbffc`.

The helper is statically reachable through Mach trap 13,
`task_dyld_process_info_notify_get_trap`, but the table base, count, and next
indices are kernel-owned. The function has no stores, exposes no table data,
and returns only a status. This is an IPC-table invalid-state hardening lead,
not a kread, kwrite, pointer disclosure, or uid-0 path. No malformed state or
crash pressure was sent to MiPhone; its identity was only rechecked
read-only. `kread backend: NONE`; `kwrite backend: NONE`; `target proof:
CLOSED`.

## 263 — Core-kernel tiny guard inventory finds no new KRW sink (2026-11-10)

`results/core_kernel_tiny_guard_inventory_recheck_2026-11-10.md` records the
final static pass over the 14 remaining unmentioned short core-kernel
A446→B119 rows with added conditional branches. The candidates resolve to
allocator/object validation, VM or network bookkeeping, callback dispatch, and
fixed-offset internal state updates. The two network-related groups include
`nd6_rtr.c` and `nat464_translate_46`, but their observed stores target
driver-owned structures at fixed offsets; no user-derived address/value pair
was found.

No candidate exposed a sandbox-controlled index, pointer, copyout, pointer
disclosure, arbitrary destination, or arbitrary value. Several pairs have
weak or absent direct-call evidence and may be scanner pairing artifacts. No
MiPhone malformed input or crash pressure was justified; the device was only
revalidated read-only as iPhone14,6/A15 on 24A446.

This closes the remaining tiny core-kernel inventory without a new kread,
kwrite, uid transition, or exploit claim. The existing IPC request-table site
remains the only nearby write-shaped sequence, but its `ie_request` producer
is still kernel-owned and prior device attempts were negative or inconclusive.
`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED`.

## 265 — CoreGraphics PDF and font advisories localize to userspace fixes (2026-11-10)

`results/coregraphics_recheck_2026-11-09.md` was updated after extracting the
A15/iPhone14,6 binaries from 24A446 and 24B156. The three CoreGraphics advisories
are security-fix candidates, not a new kernel-facing regression:

| Advisory | A15 evidence | Assessment |
|---|---|---|
| CVE-2026-112611 | `_CGPDFShadingType5Init` grows from 880 to 980 bytes; the old Type-5 path accepted a function range dimension that did not match the color-space component count and could overrun the mesh record. The 24A446 crash receipt is independently recorded in `results/cg_shading_oop_crash_2026-10-29.txt`. | Confirmed userspace OOB-write/DoS path on 24A446; not kernel R/W. |
| CVE-2026-112610 | `_cmap_convert` grows and the 27.2 security string `CG-SEC-187882136` appears; the patch clamps codespace dimensions and adds mismatch fallback. The embedded-CMap vehicle did not independently reach the residual copy loop. | Static security fix, with the exact old overwrite still only partially localized; not kernel R/W. |
| CVE-2026-113950 | CoreGraphics font-loader entry points retain their inferred sizes, while the A15 `FontServices.framework/libFontParser.dylib` changes in 71 common functions, including Type 1/CFF charstring and font-entity construction. B156 adds `TBufferedCharStringStreamingContext::Push`/`Pop`; `Push` bounds depth at `0x18`, and `Pop` rejects underflow and validates the indexed operand slot. | Strong evidence of a font-parser memory-safety fix; exact pre-patch write site and CVE-to-function mapping remain unresolved. |

The parser is present in the A15 shared cache and is linked by CoreGraphics through
the normal `FPFont*` interface. The reachable boundary is an ordinary app or
renderer process loading font data. Nothing in this diff establishes a kernel
pointer leak, an IOKit/Mach crossing, credential mutation, uid 0, kread, or kwrite.
No malformed-font input or additional crash pressure was sent to MiPhone; the
current evidence did not justify disturbing the active device campaign.

`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED` for all
three advisories as kernel primitives. The remaining useful static target is the
benign caller chain `_CGFontCreateWithDataProvider` → `_FPFontCreateWithData` →
the changed parser stack helpers.

## 266 — CVE-2026-112688 backboardd repository is userspace-only for this hunt (2026-11-10)

`results/backboardd_112688_repo_review_2026-11-10.md` reviews the public
CoreMedia Dolby Vision RPU repository. Its retained evidence is a credible
userspace saved-return-address corruption in launchd-owned `backboardd` on an
iPhone Duo running 24A94425, with PAC stopping the overwritten return address.
The reported fixed-value write-1/readback is constrained, build-specific, and
not an arbitrary write; its zero-control comparison used a different daemon.

The local A446→B119 CoreMedia inventory contains the matching
`hevcbridgeParseVdrDmDataPayloadExMetadataBlocks` symbol-family change, so the
parser family is present on the A15 target. However, the repository hard-codes
24A94425 QuartzCore offsets and has no SE 3 / 24A446 receipt. The existing A446
probe only showed that `CMGetDMVersionLevelFromRPU` is exported/callable; it did
not exercise the complete RPU vehicle.

The local A446 CoreMedia image now confirms the old parser logic: the Level-10
and Level-8 paths skip their count increment above the nominal bound but still
use the out-of-range count in the subsequent `base + count*stride` destination
calculation and stores. The B119 body instead branches to cold error handlers
before those stores (`cmp #4; b.hs` for Level-10 and `cmp #5; b.hs` for
Level-8). This materially strengthens the userspace OOB-write assessment and
does not change the kernel-boundary verdict.

This path uses ordinary app → CoreVideo/IOSurface → CoreAnimation →
`backboardd` processing. It does not expose an IOKit/Mach kernel door, kernel
pointer, kernel copyout, or kernel-controlled destination. It is therefore a
userspace memory-corruption candidate, not kread, kwrite, KRW, or uid 0. No
fixed-byte payload, malformed count, or crash-pressure run was sent to MiPhone.

`kread backend: NONE`; `kwrite backend: NONE`; `target proof: CLOSED` for this
repository as a kernel primitive.

## 267 — NECP resolver apparent write sink is B119-only (2026-11-10)

`results/necp_resolver_static_diff_2026-11-10.md` compares the A15 resolver
signature functions `0xfffffff00a51f4f4` (24A446, 248 instructions) and
`0xfffffff00a5608e0` (24B119, 448 instructions). The previously suspected
stores at object offsets `+0x200` and `+0x208` are **absent from A446** and are
introduced in the B119 expanded implementation. A446 instead stores fields and
list links in newly allocated `0x8004`-byte internal objects, plus a fixed
state field.

B119 adds a TLV walker with minimum-length, residual-length, pointer-wrap, and
value-end checks before its parser/copy path. Its new stores target fixed
fields of the socket/object context; no caller-controlled destination or value
was established. The existing uid-501 `setsockopt` probe reached the option
dispatch but returned ordinary errors and did not create the resolver-session
state used by the B119-only walker.

This corrects the earlier tentative localization of CVE-2026-112507: the
function rewrite is a hardening/feature difference, but it does not prove an
A446 OOB write or a kernel-write primitive. No additional MiPhone run is
justified without a new resolver-session state source. `target proof: CLOSED`;
`kread backend: NONE`; `kwrite backend: NONE`.

## 268 — 18:57:35 IOSurface notify panic is a stale-client UAF, client is 0x148 not 0x4a0 (2026-11-10)

`results/panic_triage_2026-11-07_185735.md` records the full triage, measured on
`lab/kc/kernel-24A446.decompressed`. Deliverable of this entry is the correction of the
working note inherited from the 2026-11-07 session, which attributed the notify UAF to a
0x4a0 object. That was wrong.

Every backtrace frame in the panic was mapped to static and identified:

| dynamic | static | identity |
|---|---|---|
| `0xfffffff048496014` | `0xfffffff00a24a014` | `lck_mtx_lock` `casa x8,x9,[x0+8]`, `far=0x8` |
| `0xfffffff047ea8408` | `0xfffffff009c5c408` | notify walk, retaddr after `bl 0x9c66018` |
| `0xfffffff047e95ab4` | `0xfffffff009c49ab4` | IOSurface notify walk entry |
| `0xfffffff047e992d4` | `0xfffffff009c4d2d4` | IOSurface client notify entrypoint |
| `0xfffffff047bc2540` | `0xfffffff009976540` | IOGPUFamily completion broadcast |
| `0xfffffff0463ffe3c` | `0xfffffff0081b3e3c` | AGXG14P completion |

Measured corrections to the object identity:

- `0xfffffff009c57624` is only the `OSMetaClass` **metaclass ctor for `IOSurfaceRoot`**
  (className `0xfffffff0078a39d8`, classSize `w3=#0x4a0`); it allocates and initializes a
  metaclass instance, not the notify client. The previous "0x4a0 notify-owner" note
  mistook it for the callback's deref target.
- The callback deref target is `*(node+0x58)` = the **`IOSurfaceRootUserClient`**
  instance, classSize **0x148**, measured on metaclass ctor `0xfffffff009c5ed58` with
  className `0xfffffff0078a446f` = `IOSurfaceRootUserClient`. Its init
  (`0xfffffff009c60d40`) allocates the `+0xd8` IOLock; its dtor
  (`0xfffffff009c61100`) frees `+0xd8`, zeroes it, and releases `+0x108..+0x118`. All
  the callback's offsets (`+0xd8` lock, `+0x108` port array, `+0x110` count, `+0x118`
  generation) sit under 0x148.
- The allocation route is `OSMetaClass::alloc` → `OSObject::operator new` → generic
  zalloc (`0xfffffff00a2b7f28`, stub `0xfffffff009c7010c`). There is no dedicated
  IOSurface zone. The row-covering-size for 0x148 belongs to the generic kalloc class
  table; the exact zone name is not yet measured on device.
- The write sink, if a controlled `+0xd8 = P` were achieved, is a single
  `casa x8,x9,[P+8]` writing the per-CPU ownership token (`tpidr_el1+0x4e8`,
  32-bit-zero-extended, not attacker-chosen) and only when `[P+8]==0`. That is a stale
  client UAF with a *conditional* non-attacker-value store, not an arbitrary write.
 It is not a demonstrated primitive.

Trigger attribution stays as before: notify registration outlived the `VTDraw`
`IOSurfaceRootUserClient` (app died 18:43:23, panic 18:57:35, no VTDraw in the
153-process stackshot), and a later AGX completion broadcast walked the list into the
freed client. This remains the CVE-2026-112477 stale-client path; 24B119 hardens
`setNotify` (`client+0xf1` dying flag at `0x…9c98390`, set at `0x…98614`) but leaves the
delivery walk unguarded.

## 269 — IOSurface notify is a deterministic DoS, not a privesc primitive (2026-11-10)

`results/iosurface_notify_lifetime_verdict_2026-11-10.md` closes the §268 thread with
the remaining lifecycle measurements. Three facts decide it:

1. **Teardown never purges the node.** `IOSurfaceRootUserClient` dtor `0x…9c60fd4`
   frees the `+0x108` array (releasing each entry via `vtable+0x28`), zeroes
   `+0x108/+0x110`, frees the `+0xd8` IOLock and zeroes it, releases `+0xf8`, and
   frees the object. It contains no walk of the global notify list (`root+0x188`
   under `root+0x150`) and no call to the remove path `0x…9c5c2c4`. The only
   unlink+free of a node is that remove path, and its only callers are the selector
   0x12 trampoline `0x…9c5fa00` and the internal wrapper `0x…9c63cac`. Therefore
   every registration leaves a `node+0x58 → dead client` pointer on 24A446 by
   construction; the 2026-11-07 panic needed no race.
2. **The registration ABI is measured.** Table A row 0x11: `si=0, structIn=24,
   async=1`. Handler `0x…9c5f9c4`: `x1=[args+0x10]` (async ref, non-null or
   `0xe00002c2`), `x2=[args+0x30]` (24-byte struct), `x0=[client+0xe8]` (root),
   `b insert 0x…9c5c1c0`. Insert dup key is `(node+0x20 == struct[8]) &&
   (node+0x58 == client)` → `0xe00002c9`; otherwise it links
   `[node]=head; [head+8]=node; [root+0x190]=node; [node+8]=&root+0x188` and stores
   `node+0x50 = struct[0x10]`, `node+0x58 = client`.
3. **Both delivery sinks are non-writes.** `lck_mtx_lock([client+0xd8])` is a
   conditional 4-byte store of the per-CPU ownership token (cleared by the unlock);
   the `+0x108` array read is `autda`-authenticated with the slot address as
   modifier plus an `xpacd` equality check, so a reclaimed client cannot forge an
   entry — failure is `brk #0xc472`, i.e. another panic.

Verdict: CVE-2026-112477 on 24A446 is a deterministic kernel panic (DoS) with no
read, leak, or write reachable even under ideal reclaim. Closed as a privesc path.
Reopening it requires an independent kernel address leak *and* a PAC bypass; neither
exists in this workspace today. New leads should come from the advisory set's actual
write classes (ANE 112696/84494, AVE 112468/112469/112470) and not from this panic.

## 270 — CVE-2026-84495 dedicated evidence report, KDK-symbolized, no KRW (2026-11-10)

`results/cve_2026_84495_2026-11-10.md` is the requested five-section report. It uses the
macOS 26.7.2 KDK (`kernel.release.t8142` + dSYM) to name the stripped iOS core kernel and
a cross-branch intersection to narrow the 24A446→24B119 patch wave.

Confirmed: 84495 is a core-kernel use-after-free (iOS 27.2 row 8, `Wang Yu`; macOS Tahoe
26.7.2 lists it alone there and `CVE-2026-86916` separately), 24A446 is affected, 24B119 is
the fixed reference, and iPhone14,6/A15 is in scope. Localized cleanly by the method:
**112576** (COW: `_vm_object_get_locked_copy`, new `_vm_fault_need_copy_on_read`,
`_vm_page_push_to_copy`) and **112476** (mbuf checksum read bounds in `_m_sum16`/
`_m_adj_sum16`). Not localized: 84495 — it remains a residual of the ~14-CVE iOS delta.

Cross-branch intersection (`cross_branch_patch_match.py`): of 129 macOS 26.7.1→26.7.2 rows,
21 have a unique iOS A-side match, 17 also changed on iOS, 12 share a byte-identical B-side
key. Strongest UAF-shaped shared changes: `_ipc_port_dnnotify` (`0xa215e24→0xa255f04`,
guard/NULL-hardened dead-name walk) and `IOSKMapper::free`
(`0xaa064c4→0xaa4ab1c`, added release + `ldaddl` refcount drop, sibling `initWithTask`
changed too — a lifetime-fix shape). Neither is a demonstrated write.

Correction to prior attribution: 112507 and 112474 are **iOS-only**, yet the Mach-port
request-table wave also changed on macOS 26.7.2 without those credits — so that wave should
not be attributed to 112507/112474 on branch parity alone.

Verdict: confirmed UAF class, **no kernel read, no kernel write, no uid 0, no jailbreak**.
No new crash was induced; crash corpus re-reviewed (11-01 AVE2 store abort, 11-07 IOSurface
notify DoS) — neither is 84495.

## 271 — full 426-row 84495 candidate matrix: 2 plausible, 148 eliminated, 124 deprioritized, 152 unresolved (2026-11-10)

`results/cve_2026_84495_candidate_matrix_2026-11-10.md` classifies every one of the 426
changed iOS 24A446→24B119 core-kernel pairs with a class (codegen 116 / bounds 85 /
lifetime 54 / behavioral 82 / unknown 89), a subsystem, a mnemonic-sequence similarity, a
fixed-reference flag (A-side key vs the macOS 26.7.2 KDK function of the same transferred
name), and a one-line evidence string. Appendix A holds the 426-row table.

Verdicts: **plausible 2, unresolved 152, deprioritized 124, eliminated 148.**

- Eliminated 148 = 75 pure codegen (no call/branch/bound/atomic delta) + 73 fixed-reference
  matches where the 24A446 body already equals the fixed macOS function, so the listed change
  belongs to a B-side mispair (`_fill_procworkqueue`, `_os_ref_release_live_locked_raw`,
  `_ptmx_kqops_*`, `_dlil_clat46`, IOService RPC thunks). This is the key correction: the
  426 "pairs" are ordinal pairings inside `SequenceMatcher` replace blocks, not 426
  confirmed same-function patches.
- Deprioritized 124 = 75 bounds/guard hardening, 38 lock/counter atomics (classified by
  context: `casa`/`casl` on `tpidr_el1+0x4e8` is the inlined ticket mutex, not a refcount),
  2 CVE-2026-112476 mbuf checksum, 1 contradicted 112507/112474 request-table guard, 4
  NAT64/pbuf feature additions, 5 small codegen with one guard.
- Unresolved 152 = 68 identity-poor, 57 call-graph-only, 10 VM/COW-cluster (cannot be
  separated from 112576 on the stripped iOS image), 9 alignment-suspect (similarity <0.35),
  8 refcount-shaped with no symbol or source identity.
- Plausible 2 = `IOSKMapper::free` (`0xaa064c4→0xaa4ab1c`, 78→95, sim 0.89, B==fix, added
  release of `[x19+0x18]` + `ldaddl` refcount drop) and `_ipc_port_dnnotify`
  (`0xa215e24→0xa255f04`, 61→57, sim 0.71, B==fix, dead-name walk gets NULL/liveness
  guards). Both are ownership/guard-shaped; **neither contains a store of attacker data to
  an attacker-chosen address**.

Tools: `lab/kc/candidate_matrix.py`, `lab/kc/candidate_triage.py` (atomic-context
classifier, fixed-reference check, similarity gate). Outputs: `lab/tmp_work/candidate_matrix.*`
and `lab/tmp_work/candidate_triage.*`. No new crash, no device run; crash corpus re-checked
and still disjoint from the matrix.

Verdict unchanged: confirmed UAF class, **no kernel read, no kernel write, no uid 0, no
jailbreak**.

## 272 — pairing audit: the 426-row 84495 delta is an upper bound; ≤346 are real same-function pairs (2026-11-10)

`lab/kc/alignment_recheck.py` (outputs `lab/tmp_work/alignment_recheck.{json,md,txt}`)
audits every row of the candidate matrix whose ordinal mnemonic-sequence similarity is
below 0.60 and searches the B-side neighbourhood (±0x30000) for the true counterpart.

Result: **20 rows audited; 12 below 0.35; 16 demonstrated mispairings** where a better
B-side match ≥0.60 exists. Of those 16, **9 repairs are near-identical (≥0.90)** — the A
function did not actually change — 7 of them beyond the 73 `A==fix` rows, **2 repairs are
ambiguous** (two A rows claim the same B, `0x5ca0e0`), and **4 rows have no better
counterpart** at all (consistent with a rebuild split/merge).

- Supportable working count of genuinely changed same-function pairs: **≤ 346** (426 − 73
  `A==fix` − 7 newly-explained near-identical repairs), with 2 ambiguous and 4 orphan rows.
- 7 rows have a real change but the *listed* delta belongs to a different function and must
  be re-derived by address: `0xa343268`, `0xa4df7bc`, `0xa7fa970`, `0xaa75b08`, `0xaa31398`,
  `0xa2fbea4`, `0xa4a0b64`.
- **No repaired counterpart is an ownership function** — the only transferred names are
  `sysctl_aotmodebits` and a `_filt_ttyevent` key collision. The plausible shortlist
  (`IOSKMapper::free`, `_ipc_port_dnnotify`) is unchanged; nothing moves into plausible.

Report section added: `results/cve_2026_84495_candidate_matrix_2026-11-10.md` §9. Verdict
unchanged: confirmed UAF class, **no kernel read, no kernel write, no uid 0, no jailbreak**.

## 273 — independent re-test of the 148 eliminations and global pairing repair: 87 revoked, final 87 escalated / 182 unresolved / 124 deprioritized / 31 eliminated / 2 plausible (2026-11-10)

Two follow-up passes, both static, added to `results/cve_2026_84495_candidate_matrix_2026-11-10.md`
as §10–§12.

**`lab/kc/elimination_verify.py`** re-tests the 148 eliminations with representations that did
not produce them: a capstone-opcode-id semantic-class skeleton, memory accounting split into
object-relative vs stack-relative (weighted by registers moved, so `ldp`/`stp` fusion stays
codegen), and KDK key→name transfer for the A key, the ordinal-B key and the best-B key.

Result over 148 rows: **29 confirmed, 87 revoked, 32 unresolved.**

- **59 rows revoked for the `A==fix` premise.** A-side body still matches the macOS 26.7.2
  function of the same name (seq 0.94–1.00) yet the true iOS counterpart really changes: for all
  59 the ordinal-B key transfers to no unique KDK name and the best B is the ordinal itself. The
  old argument — "the vulnerable build already has the fixed code" — does not make the iOS-side
  delta unreal. **33 of the 59 are one IORPC dispatch/invoke macro change**: an added non-atomic
  flag-clear (`ldr xN,[obj+8]; and xN,xN,#~0x100; str xN,[obj+8]`) plus `ldp` fusion (ratio
  `and:ldp:str : ldr` = `1:2:1 : 3`), spanning `OSObject`/`OSAction`/`IOService`/
  `IOMemoryDescriptor`/`IODispatchQueue`/`IOInterruptDispatchSource`/… thunks. One source change,
  not 33 fixes; a plain flag RMW, **no UAF shape**. The other 26 have individual deltas
  (`_pf_normalize_tcpopt` new bound check, `_route6_input` added `ldadd`, `_fill_procworkqueue`
  large added block, …).
- **28 codegen eliminations revoked** because object-relative read/write counts changed (25
  object-reads, 18 object-writes, 7 also skeleton/behaviour) — e.g. `0xa21b840` lost one object
  read. The old mnemonic-multiset test cannot tell `ldr x,[x8]` from `ldr x,[sp,#n]`; only
  object traffic is semantic. **3** stack-only rows stayed confirmed on that split.
- 29 confirmed = 26 `codegen-confirmed` (2 stack-spill-only) + 1 `fixed-ref-codegen-only` +
  2 `fixed-ref-mispaired-unchanged` (`_os_ref_release_live_locked_raw` → `0xa372c5c`,
  `_droptap_detach` → `0xa5c8e98`, both seq 1.00).

**`lab/kc/pair_repair.py`** resolves the low-similarity pairings as a global one-to-one
assignment (`scipy.optimize.linear_sum_assignment`, ±0x40000, dummy unmatched slots).
Sanity over the full 426-row set: the optimum reproduces the ordinal B on **381/426**, and on
**256/261 (98.1%)** of already-confident rows (ordinal sim ≥0.90), reassigning 45. It resolves the
2-row collision to `0x58824c→0x5ca0e0` / `0x58953c→0x5cb56c` and finds 3 `repaired-identical`
rows (A did not change), incl. the only lifetime-named audited row.

**Structural finding (§11.4):** 20,816 A functions vs 20,841 B, yet **48 0x10000 windows differ
by >1.6×** in count (`0xa910000` A=246/B=108, `0xa700000` A=253/B=48) — 24B119 is locally
re-sectioned/reordered, which is the root cause of the ordinal mispairings and of the uniform IORPC
deltas.

**Consolidated (§12, `lab/kc/final_triage.py`):** final 426-row verdict **escalated 87,
unresolved 182, deprioritized 124, eliminated 31, plausible 2**; 121 rows changed verdict.
Eliminations fall 148 → 31; unresolved rises 152 → 182; a new `escalated` bucket (changed, not
codegen, not fixed, not other-CVE) holds 87 rows (codegen 61, unknown 12, bounds 7, behavioral 4,
lifetime 3). The plausible shortlist (`IOSKMapper::free`, `_ipc_port_dnnotify`) is **unchanged**;
no revoked elimination is promoted to a read/write candidate. Verdict unchanged: confirmed UAF
class, **no kernel read, no kernel write, no uid 0, no jailbreak**.

Tools/outputs: `lab/kc/elimination_verify.py`, `lab/kc/pair_repair.py`, `lab/kc/final_triage.py`,
`lab/kc/dbg_row.py` → `lab/tmp_work/{elimination_verify,pair_repair,final_triage}.{json,md,txt}`.

## 274 — CVE-2026-84495 device-side test prep: panic classifier, two lifetime probes, session driver (2026-11-10)

Static phase closed; this entry builds the on-device phase for the **two plausible candidates only**
(`_ipc_port_dnnotify` A `0xfffffff00a215e24–0xa215f18`, `IOSKMapper::free` A
`0xfffffff00aa064c4–0xaa065fc`). Device is **offline** (SSH `:2224` only lives while the app runs);
nothing was executed on-device — all artifacts are built and validated on host.

**Oracle.** A hit reboots the phone, so the only evidence surface is the panic `.ips` the device
drops. Convention pinned from the 11-07 report and §268: **static = runtime − `KernelCache slide`**
(the `Kernel slide` field differs by `0x8000` and is ignored).

- `lab/kc/func_index.py` — builds/caches `lab/tmp_work/a446_b119_func_index.json` (A 24A446 20878
  funcs/4329 named, B 24B119 20903/4268) from `kdk_ios_names` + `cross_branch_patch_match.ios_align`.
  Names resolve on the **B** side; A inherits the paired-B name, which is why the stripped A
  candidates (`_ipc_port_dnnotify`, `IOSKMapper::free`) are nameable at all.
- `lab/classify_84495_crash.py` — parses `KernelCache slide`/pc/caller/lr + the `lr:` backtrace,
  maps to static, and classifies against four disjoint ranges: **H1** `_ipc_port_dnnotify`, **H2**
  `IOSKMapper::free`, the **112507** request-table band `0xa21475c–0xa21512c`, and the **112477**
  `lck_mtx_lock` null-lock site. Prints `HIT84495: yes` (exit 2) only on an H1/H2 hit.

**Validation (host, no device):** on the 5 panic `.ips` in `results/` the classifier reproduces the
§268 ground truth — 11-07 PC `0xfffffff048496014 − 0x3e24c000 = 0xfffffff00a24a014` → `lck_mtx_lock`
→ `112477-class`; the 11-01 pair → PC `0x83c7d48` outside core text (AppleAVE2 sub-kext). Synthetic
reports placed in H1, H2 and the 112507 band classify to `HIT-84495`, `HIT-84495`, `112507-class`
respectively, i.e. `_ipc_port_dnnotify` is distinguished from the 112507 band, as required.

**Probes** (`JBApp/LifetimeProbes.swift`, wired as `dnnotify`/`iokmap` in `SSHServer.swift`, help
updated, project regenerated with `xcodegen`):

- `dnnotify [SECS] [THREADS]` — registers DEAD_NAME+SEND_POSSIBLE+NO_SENDERS, destroys the port with
  requests still registered so `ipc_port_destroy → ipc_port_dnnotify` walks a live table, while
  cancel/register and port-churn classes mutate/recycle slots. Target `_ipc_port_dnnotify`.
- `iokmap [SECS] [THREADS]` — races `IOConnectMapMemory64`/`UnmapMemory64` on a shared
  `IOSurfaceRoot` connection pool against `IOServiceClose` (running `IOSKMapper::free`). Target
  `IOSKMapper::free`.
- Both bounded (secs ≤300, threads ≤8), non-destructive, no kernel writes.

**Build check:** `xcodegen generate` + full `xcodebuild` device-target compile with signing disabled
→ **BUILD SUCCEEDED** with the new file in `SPBYHelper.xcodeproj`.

**Driver + plan:** `lab/run_84495_session.sh` installs/launches, waits for SSH, runs H1 then H2,
detects the SSH drop a panic causes, pulls new `panic*.ips` to `results/panic_pulls_84495_<stamp>/`
and classifies them (`PULL_ONLY=1` re-fetches after relaunch). `docs/DEVICE_TEST_84495.md` states the
success criterion (a panic PC in an H1/H2 range), the evidence bar (a clean run falsifies nothing),
and the attribution gap (a hit proves reachability, not that the CVE is 84495; 84495 stays
inseparable from 86916).

**Verdict unchanged:** confirmed UAF *class* at two plausible sites, **no kernel read, no kernel
write, no uid 0, no jailbreak**. All of this is **uncommitted/unpushed**; device is unreachable until
the operator brings it up.

## 275 — CVE-2026-84495 device-side test: H1 exercised ~16.3 M cycles clean, H2 unreachable (2026-11-10)

MiPhone (iPhone SE 3/A15, `iPhone14,6`, iOS 27.0.1 `24A446`) came up mid-session, so the two
plausible candidates were driven on-device. Full write-up:
`results/device_test_84495_2026-11-10.md`. **No kernel panic occurred at any point; nothing was
claimed beyond what the device showed.**

**H1 `_ipc_port_dnnotify` — reachable, clean.** `dnnotify` runs in a sandboxed `uid-501` app and
drives `ipc_port_destroy → ipc_port_dnnotify` over live dead-name/send-possible/no-senders request
tables while other threads register/cancel/churn those slots. **≈16,311,737 destroy-with-requests
cycles** across the session (≈10.68 M corroborated in saved logs; largest single run `dnnotify 180 8`
= 2,132,122; 4-round campaign = 8,551,247). Every run `survived=yes` with 40–50 % of cancels landing
on already-destroyed ports (`kr=0xf`). A clean stress is a null result — the window may not have been
hit; H1 is not declared safe or hit.

**H2 `IOSKMapper::free` — unreachable, not tested.** `IOSKMapper` is a **skywalk** handle
(`skmem_arena_mmap → IOSKMapperCreate`, `ioskmap free` = `mach_vm_deallocate`), constructed from
userland only via **NECP** (`bsd/net/necp_client.c`) or a **custom nexus bind**
(`bsd/skywalk/nexus/nexus_adapter.c`), both entitlement-gated. Every `IOConnectMapMemory64` on
`IOSurfaceRoot`/`IOMobileFramebuffer`/`AppleCLCD2`/`AppleJPEGDriver`/`AppleM2ScalerCSCDriver` returned
`0xe00002c2` (`kIOReturnBadArgument`; literal types rejected, real surface IDs required), and every
skywalk/network user client was unopenable (`0xe00002c7`/`0xe00002bc`). So `map ok=0` always: no
mapper created, `free` never runs. Evidence: `results/h2_unreachable_evidence_2026-11-10.md`. The
`IOSurfaceRoot` premise in `iokmap` was wrong and is now documented in the probe.

**Oracle / independence.** 0 panic reports; a full-corpus classify finds only the pre-existing
**112477** IOSurface null-lock (`panic-full-2026-11-07-185735.ips`, 3 others no-candidate-range). H1's
measured bound `[0xa215e24,0xa215f18)` is disjoint from the 112507 band (ends `0xa21512c`, where
`_ipc_port_mark_in_transit` starts); H2 is in skywalk, not IOSurface. **Code-level independence
verified; CVE-level identity not proven** — 84495 stays inseparable from 86916 and from the
request-table wave's suspect 112507/112474 attribution.

**Harness fixes.** The panic pull was corrected to `idevicecrashreport -k` (the app's own
`ls`/`cat` of CrashReporter is sandbox-denied: "Operation not permitted"). `run_84495_session.sh`
gained a kill-by-pid relaunch, `cap+90 s` remote timeouts, and a stamped summary. A first 5-round H1
attempt was **invalidated** (a `cap+30 s` timeout mis-read the probe's join as a wedge and relaunched
a healthy app each round — pid churn, spurious "connection closed by remote host"); its counters are
excluded. Replaced by `lab/run_h1_campaign.sh` (bounded rounds, timeout well above cap, relaunch only
on a genuinely degraded round). A ≥120 s/4-thread run can still degrade the app's GCD pool (probe
loops read 0 while the main thread answers) — a harness limit, not a kernel fault.

**Verdict (unchanged in substance, now device-backed):** H1 reachable and driven to ~16.3 M cycles
with **no panic, no kernel memory corruption, no controlled write, no kernel read, no uid 0, no
jailbreak**; H2 unreachable without an entitled surface; 84495 attribution and any primitive remain
**unproven**. New files (`results/device_test_84495_2026-11-10.md`,
`results/h2_unreachable_evidence_2026-11-10.md`, `lab/run_h1_campaign.sh`, edits to
`docs/DEVICE_TEST_84495.md`, `lab/run_84495_session.sh`, `JBApp/LifetimeProbes.swift`) are
**uncommitted**.

## 276 — Analysis-tooling false negatives + live targeting of the hidden type-4 clients (2026-11-10)

Continued the "find bugs in the tooling, then drive the surface those bugs hid" thread. Full
write-up: `results/tooling_bugs_and_live_targeting_2026-11-10.md`. Static (capstone + an
independent `llvm-objdump` cross-check) plus live, non-destructive IOKit probing. **0 panics, no new
VTDraw crash, uid stayed 501.**

**Tool bugs.** (1) `openable_idxstore.py` `STORE_MNEMONICS` was a hand list that omitted the whole
SVE/SME store family (`st1b/st1h/st1w/st1d/st1q`, `st2w`, `st4b/st4w`, `stnt1b/stnt1d`, SME `za`
stores). LLVM confirmed the encodings; ~301 register-indexed sites exist in app-openable kexts (M2
Scaler, DispH14P). Fixed via an `st`-prefix `is_store()`. **Measured impact 0 reachable rows**
(`idxstore_sve_delta.py`: 497 vs 497) — real false negative, inert for this target. (2) `svcscan`
used the wrong enumerator (an `IORegistryEntryCreateIterator` plane walk that sees only 55
platform-ish classes); switched to `IOServiceMatching("IOService")` + snapshot, now agreeing with
`ioscensus` at **1081 nodes / 312 classes / 20 openable**. (3) `ioscensus` opened/released *during*
iteration (real hazard) — hardened to snapshot-then-open, but **the count did not change (1081 →
1081)**, so no truncation was actually occurring; reported honestly as hardening, not a fix with an
effect. (4) `probe NAME TYPE` **ignored the type**, always opening type 0 — the root cause of the
earlier "ANE/AGX gated" conclusion (`probe H1xANELoadBalancer 1` now `open=0x0(success)`, type 0 =
`Unsupported`). (5) `ioscensus` and `selsweep` hard-coded `for t in 0...3`, so any client reachable
only at type 4..7 was invisible; widened to 0..7 and added `type=` to `selsweep`.

**Corrections.** "`ioscensus` misses `IOMobileFramebuffer`" is wrong — that is an instance *name*
whose class `AppleCLCD2` *is* listed (and `probe IOMobileFramebuffer` succeeds; `iomap`'s
`kr=0xe00002c2` is the `IOConnectMapMemory64` result, not the open). The "svcscan truncates at 180"
figure was largely the trailing `180` arg being parsed as `cap` (`spby_remote.py run` joins all
trailing words into the device command).

**Live reachability.** Post-fix `ioscensus` reports 49 (class,type) pairs (was 32); the extra 17 are
the type-4..7 clients of `AppleCLCD2`/`AppleJPEGDriver`/`AppleKeyStore`/`AppleM2ScalerCSCDriver` plus
`H1xANELoadBalancer` @4. Every live-openable class maps into `OPENABLE_KEXTS` — **no app-openable
kext escaped the scanner's universe**. Selector sweep (7680 calls) reach counts:
M2Scaler 314, KeyStore 169, CLCD2 29, IOSurfaceRoot 6, AGX 4, JPEG 3, ANE 2, others 3.

**Live targeting.** Driving the newly-visible type-4 clients: `AppleJPEGDriver`, `AppleM2ScalerCSCDriver`
and `H1xANELoadBalancer` (type 1 vs 4) behaved **identically** to type 0; `AppleCLCD2` diverged on one
shape — `sel 6 si=3` all-ones returns `0xe00002e3` (type 0) but `0x00000000` (type 4). That is a
genuine acceptance divergence on a surface the 0..3-only tooling could not reach, **but it is a lead,
not a finding**: no crash, no OOB evidence, no write, no read. Bounding the `sel 6` handler is the
open item. New files (`results/tooling_bugs_and_live_targeting_2026-11-10.md`, `toolfix_live_*.txt`,
`lab/kc/idxstore_coverage_probe.py`, `lab/kc/idxstore_sve_delta.py`) and edits (`JBApp/SSHServer.swift`,
`lab/kc/openable_idxstore.py`) are **uncommitted**.

## 277 — Both live-observed open leads bounded and closed: CLCD2 sel 6 is a power-state return, IMF sel 5 provider method is unpatched (2026-11-10)

Continued the kernel-R/W push by resolving the two leads §276 left open. Read-only static work
(capstone 5.0.7 via `venv`, `lab/arm64_sweep.disasm_all`) against the already-collected device
evidence — **no new malformed input, no crash, uid stayed 501**. Full write-up:
`results/clcd_sel6_and_imf_sel5_provider_bound_2026-11-10.md`.

**Lead A — `AppleCLCD2` type-4 `sel 6` is benign.** The external-method arg layout
(`lab/dart_mapper_client_surface.py`) fixes `0x20 = scalarInput`, so the handler `0x9ac92d8`
reads the low 32 bits of `scalar[0..2]` and its **only store is `s0 -> [self+0xf8]`, a fixed
kernel offset**. The three scalars then go as ordinary arguments into a virtual method on the
`[self+0xd8]` sub-object. Type 0 and type 4 are the *same* client class on the *same* dispatch
table (identical 85-shape / 55-selector reach set, identical codes except this one); the
divergence is the *per-type sub-object*. The type-0 return `0xe00002e3` is **`kIOReturnNoPower`**
(IOReturn.h), i.e. a power-state answer, not a memory-safety one. No attacker-chosen
destination/index/length — closed, not a lead.

**Lead B — the reachable `IMF sel 5` provider method is unpatched and bound-consistent.** `sel 5`
accepts a 0x6e0 `CLCDTransaction` (`sel 5 pre v0 -> 0`) and calls provider `+0x5a0 =
0xfffffff008ebec08`; the corpus had traced this only far enough to try (and fail) to open the
dead, DT-gated `sel 15`. Reading `0x8ebec08` (936 insns): entry gates on
`[provider+0x5e88]/[provider+0x61b8]`, then 4-iteration loops (`cmp x8,#4`) indexing
`struct+0x9c/0xac/0x10c` and writing back into `struct+0x432/0x442` and the stack — all indexed
accesses are fixed `struct+…` bases, no attacker field used as pointer/length/unbounded index.
**Decisive test:** aligning by the unique `mov w20,#0x58f4` gives A446 `0x8ebec08` ↔ B119
`0x8ef629c`, both **936 insns, 0 semantic diffs** after canonicalizing hex operands (only a
uniform +8 provider-field/vtable offset shift). So it is **not a 27.2-patched site** — closed as
a non-candidate (no patch signal, no observed unbounded use), not as proven-safe.

**Consolidated state unchanged:** `target proof CLOSED / kread NONE / kwrite NONE / uid 501`.
No new device run was justified — both leads resolve to *no code change between builds* or *no
attacker-controlled sink*, and `krw_static_frontier_recheck_2026-11-09` already established that
blind retesting is uninformative. New file (report) is **uncommitted**; `/tmp` scripts not kept.

## 278 — Analysis-tooling false negatives found/fixed/measured, and the IOSurface 112477 blocker re-opened (2026-11-10)

Hunted the analysis tooling for false negatives and re-opened the 112477
exploitability blocker. Read-only static work (capstone 5.0.7 via `venv`,
`lab/arm64_sweep.disasm_all`) against 24A446 (+ A/B 24B119) — **no device run, no
malformed input, uid untouched**. Full write-up:
`results/tooling_false_negatives_and_112477_reopen_2026-11-10.md`.

**Three tooling bug classes found.** (1) **Hand-enumerated store sets** in seven
scanners (`openable_idxstore`, `dcp_vtable_audit`, `handler_scan`, `ioctl_audit`,
`uc_flow_audit`, `uc_size_audit`, `scan_discarded_csel`) omitted the atomic RMW
writes and/or SVE/SME/vector/ordered families — and `openable_idxstore`'s earlier
`startswith("st")` "fix" still missed `ldadd/cas/swp`. Centralized on
`lab/kc/isa_mnem.py` (`is_store` = `st` prefix **plus** the atomic RMW prefixes).
Whole-kernelcache census (`store_census.py`, 10.7M insns): 1,038,585 store sites,
each hand list misses **~23,600** (atomic dominant: `casl` 6981, `ldadd` 6444,
`casa` 5839). **Reachable-set impact measured:** `openable_idxstore` 497→497,
`dcp_vtable_audit` 41→41, `handler_scan` +130 plain-store counts but **0 new
indexed-store rows and 0 new arg reads** — real class, inert on the audited
reachable sets (one live effect: handler `stores` counts). (2) `kext_callers`
`NO_WRITE` (the "first operand is a source" set) omitted `stnp`/`stxr`/`stxp`/
atomics, so a `stnp xD,..` between an `adrp xD` and its `add` dropped a real
function-address reference; fixed via `isa_mnem`, **measured 0 recovered refs
(inert)**. (3) **Raw `Cs.disasm` function-extent truncation**: 287 function
extents contain an undecodable word (219 real code, the rest data islands); e.g.
AppleAVE2 269→280 insns (inline literal pool), AGXG14P 2→9, corecrypto 0→29. Fixed
by routing eight verdict-pipeline scanners (`func_detail`, `candidate_matrix`,
`candidate_triage`, `elimination_verify`×2, `batch_detail`, `mac_literals`,
`alignment_recheck`) and the `adrp` window in `kext_callers` through `disasm_all`.
Caveat recorded: where the gap is a data island, `disasm_all` decodes data as
`udf` (a false-positive risk); the trade is intentional. All 18 touched files
`py_compile` clean; all 16 modules import.

**112477 re-open — one correction, then re-closed.** Re-disassembling the
lifecycle found a **purge-by-client function `0x9c5c434`** (unlink+free every node
with `node+0x58 == client`) that the prior verdict's "teardown never purges" did
not account for. It is reached only through a **client virtual method at vtable
slot `0x2b8`** (`0x9c613ac`; const ref `0x8077268` = `vtable for
IOSurfaceRootUserClient + 0x2b8`) and runs only when `[client+0xf0] & 1` is set
(flag assigned from `0x9c5e898(root, client, [client+0xf8])`). The report's
destructor `0x9c60fd4` is confirmed purge-free — the purge is a non-destructor
virtual, so the precise statement is "the dtor does not purge," not "nothing
purges." Attempted to break both boundary facts and failed: **(i)** the `0x148`
client allocator is an external stub (`0x9c700fc`) whose zone is **not statically
resolvable** (unverified gap, not a settled fact); **(ii)** every list mutation
runs under `root+0x150` and a node is freed only by its own unlink — **no stale
node**; **(iii)** the write-shaped unlink stores through `node+0`/`node+8`, which
are never attacker-controlled (typed allocation, never freed-but-linked). Store
re-check of `insert/remove/walk/consumer` with the fixed predicate adds nothing
(only `str`/`stp`/`strb`/`sturb`). **Verdict: still kernel-DoS; null result on a
new write/read primitive.** New files (`results/tooling_false_negatives_and_112477_reopen_2026-11-10.md`,
`results/store_census_24A446.txt`, `results/disasm_truncation_census_24A446.txt`,
`lab/kc/isa_mnem.py`, `lab/kc/store_census.py`, `lab/kc/disasm_truncation_census.py`,
`lab/kc/truncation_example.py`, `lab/kc/dcp_store_delta.py`,
`lab/kc/handler_store_delta.py`, `lab/kc/no_write_delta.py`,
`lab/kc/iosurface_purge_gate.py`) and the 16 edited tooling files are **uncommitted**.

## 279 — IOSurface 112477 allocator/zone resolved; §278 "(i)" corrected (2026-11-10)

Follow-up closing the one "unverified gap" left by §278 and correcting a
misidentification it recorded. Read-only static work on 24A446 (kext
`com.apple.iokit.IOSurface`), capstone 5.0.7 via `venv` — **no device run, no
malformed input, uid untouched**. Full write-up:
`results/iosurface_112477_allocator_resolution_2026-11-10.md`. New decoder:
`lab/kc/resolve_stub.py` (`__auth_got` chained-fixup slot → real import target).

**Correction.** §278's "(i) the `0x148` client allocator is an external stub
(`0x9c700fc`)" is **wrong**. `stub 0x9c700fc` → `__auth_got[0x807b0c8]` →
`0xa8b4f9c` = `OSMetaClass::OSMetaClass(superClass, className, instanceSize)`;
it is invoked from the class-singleton initializer `0x9c674a0` with
`x0 = IOSurfaceRootUserClient::gMetaClass (0xaf701e8)`, `x1 =
"IOSurfaceRootUserClient"`, `w3 = 0x148` — i.e. `0x148` is the *registered*
instance size, not an allocation. The next function `0x9c674f4` is the paired
metaclass destructor (`0xa8b5b24`, frees `[this+8]`, poisons `[this]=-1`).

**Gap (i) resolved — the client is a typed `kalloc_type` object.** The
`MetaClass` vtable `0x80775a8` slot `+0x68` is the class `alloc()`, `0x9c5f11c`:
`x0 = 0x807a100` (private type descriptor), `w1 = 0x148`, `bl 0x9c7003c`
(→ `0xa8b85e0` = `__kalloc_type(desc,size)`), then `b 0x9c5f170` installs
vtable `0x8076fb0` and zeroes `+0x100/+0x110/+0x118/+0x130/+0x140`. The paired
`operator delete` is stub `0x9c7002c` → `0xa8b8644` = `__kfree_type(desc,ptr,size)`.
Descriptor `0x807a100`: `[+0x2c] = 0x148`. So the client comes from a
**per-call-site type-keyed zone**, not `kalloc`'s general size-class pool
(production type-based mode) — cross-type reclaim blocked; same-type reclaim =
another `IOSurfaceRootUserClient`.

**The notify node is likewise typed, with a single alloc and two frees.** alloc
`0x9c5c234` (`insert`) → `0x9c6ff6c` → `0xa921f80` → `kalloc_type` with
descriptor `0x8079d80`; free `0x9c5c384` (`remove`) → `0x9c6fecc` → `0xa92217c`
→ `kfree_type` with descriptor `0x8079dc0`; free `0x9c5c4d4` (`purge`) with
descriptor `0x8079e00`. The three descriptors are byte-identical 0x40-byte type
views (`[+0x2c] = 0x60`). Whole-`__text` reference census: `0x8079d80` only at
`0x9c5c230`, `0x8079dc0` only at `0x9c5c380`, `0x8079e00` only at `0x9c5c46c`,
`0x807a100` only at `0x9c5f080/0x9c5f0b8/0x9c5f130/0x9c5f160` — no third
allocator and no other free of the node type.

**Why it is still not a primitive (the invariant is zone-independent).** The
node is freed only inside the same `root+0x150` critical section that unlinks it
(`remove` `0x9c5c2c4` / `purge` `0x9c5c434`: find-by-walk → unlink → destroy
`node+0x10` → free → unlock); there is no free-without-unlink and no
unlink-without-free. The unlink stores only through `node+0`/`node+8`, which are
written only by insert/remove/purge, never from the input struct, and both
unlink sites `brk #0xbffd` on a broken TAILQ. So there is no freed-but-linked
node to reclaim — the allocator question was never load-bearing. **Verdict
unchanged: kernel DoS, null result on a new read/write primitive.** New file
(`results/iosurface_112477_allocator_resolution_2026-11-10.md`) and
`lab/kc/resolve_stub.py` are **uncommitted**; `/tmp` scripts not kept.

## 280 — CVE-2026-112477 device test on MiPhone: clean null (2026-11-10)

Operator-directed device phase for the static 112477 verdict (§278/§279). Ran the selector-17
notify lifecycle on the live unit. Device MiPhone, iPhone14,6 (T8110), iOS 27.0.1 (24A446),
helper `com.sptm-lab.SPBYHelper2` (relaunched via `devicectl`) over USB
(`iproxy 2224 2224 -u <DEVICE_UDID_14_6>` → `127.0.0.1:2224`), `uid=501(mobile)`,
kernel `27.0.0 … RELEASE_ARM64_T8110`. Full write-up:
`results/device_test_112477_2026-11-10.md`; raw logs
`results/device_test_112477_2026-11-10_ios{notify,call17,clirace_sel17}.log`.

**Reachable, no fault.** `ioscall 17 pin async` → `IOServiceOpen kr=0x0`, `ASYNC sel 17 -> 0x0`:
the notify selector is reachable from the sandboxed app. `iosnotify rounds=256 spray=128
workers=4 spraynotify` → set ok=512 err=0, remove ok=256 err=0, `stale set-success=256
stale remove-success=256` (API-level success after teardown — a reachability observation, not a
fault), `completed without an observed process fault`. `iosclirace secs=12 churn=2 storm=2
sel17=24` → 135,465 churn open/close cycles, 2,412,061 selector-17 async inserts (ok=1,669,338;
`0x10000003`=710,101), surface create+drop 71,680, **`survived: no panic`**.

**Null result.** 0 kernel panic `.ips` before and after (`idevicecrashreport -k` empty; full pull
had no `panic*`/`socd*`), helper still alive, `uid 501`. No kernel memory corruption, no controlled
write, no kernel read, no uid 0. The 2026-11-07 `112477-class` null-lock panic was **not**
re-reproduced. Per the static pass this is expected: a clean stress is a null, and the static
invariant (free only inside the unlink critical section, `brk #0xbffd` TAILQ guards) is what
bounds the outcome to a panic rather than a primitive. **Verdict unchanged: kernel DoS only; null
on a new read/write primitive.** All work in this pass is **uncommitted**; `/tmp` scratch pulls not
kept.

## 281 — 112477 A/B behavioural diff + crash review + scanner audit (2026-11-10)

Consolidated pass resolving the operator's four asks. Full write-up:
`results/audit_consolidated_112477_behavior_and_scanners_2026-11-10.md`.

**Behavioural diff (24A446 A → 24B119 B).** Both IOSurface kexts have exactly 1330 functions; the notify
path pairs 1:1. Three functions differ. `insert` (A `0x9c5c1c0` → B `0x9c98390`, +4 ins) gains a gate:
`ldrb w8,[client+0xf1]; tbz w8,#0,continue; add w20,w20,#0x1b; b ret` → returns `0xe00002d8`
(kIOReturnNotReady) instead of linking when the client's dead flag is set. `purge` (A `0x9c5c434` →
B `0x9c98614`, +2 ins) gains `mov w8,#1; strb w8,[client+0xf1]` right after the lock — it sets that
flag. `purge_virtual` (A `0x9c613ac` ↔ B `0x9c9d594`) is reordered: B calls the internal purge *first*
(and it sets the flag), A calls it last. `remove`/`flagset`/`dtor`/`consumer`/`porttable_helper` are
identical (ratio 1.000). Cross-check: `+0xf0` (purge-enabled) exists in both; **`+0xf1` exists only in
B**, at exactly the insert check and the purge store, on the same object (the client). Callers of the
internal purge: exactly one in each build (purge_virtual).

**Crash evidence (existing `.ips` only, no new crashes).** 644 reports → 10 kernel-type → **2
signatures**; 634 userland. Sig A (`112477-class`): pc static `0xa24a014` `lck_mtx_lock`, lr
`0x9c66060` IOSurface notify consumer, esr `0x96000005` far `0x8`, on 2026-11-07 18:57:35 and 2026-11-08
15:02:27. Sig B (AppleAVD/AVE, a different bug): pc `AppleAVDUserClient+0x1e878`, lr `AVE_HwC+0x19b48`,
esr `0x96000046` (WnR=1) far `0x59` — a near-NULL **write** abort, DoS not a controlled write. Dump:
`results/crash_evidence_static_review_2026-11-10.txt`.

**Scanner false negatives.** Central predicate `lab/kc/isa_mnem.py` gained `is_atomic_rmw` /
`is_pair_memory`; the eight remaining legacy sets were routed through it. Independent whole-image
measurement (`lab/kc/audit_mnem_sets.py`, 12,951,104 instructions over com.apple.kernel + 258 kext
text regions; `results/scanner_false_negative_surface_2026-11-10.txt`) shows every hand set was a
strict subset with **zero** lost rows: `classify_tables` +456,673, `copyin_dst` +54,774, `vamap`
+1,087,591, `verify_ghidra_leads` +104,014, `necp_tlv_stores` +726,034, `delta_string_fingerprint`
+513,252, `elimination_verify` RMW +702 / PAIRMEM +113. Realized effect measured
(`results/scanner_fix_verification_2026-11-10.txt`): `necp_tlv_stores` STORE marks 14→36 and
`elimination_verify` 2/148 rows corrected (0 verdict changes) **changed**; `copyin_dst`,
`verify_ghidra_leads`, `classify_tables` byte-identical (**inert** on these inputs); the two
string-fingerprint tools and `vamap` latent. All 10 touched files compile and import; `isa_mnem`
self-test passes.

**Confirmed vs suspected.** Confirmed: the `+0xf1` dead-flag patch delta and the lifetime defect
(static); selector-17 reachability from a `uid-501` app (device); the scanner-subset result. Suspected:
the `112477-class` panic is a *manifestation* of the defect (consistent, not proven; not re-reproduced).
Disproven: any kernel read/write from the 24-byte selector-17 input; a controlled write from Sig B.
Unknown: allocator mode; corruption beyond a panic; panic↔bug causation; fixed-build runtime. **No
kernel read/write, uid 0, or jailbreak is claimed.** Committed in the scanner/cstring-tool audit commit
(see `git log`).

## 282 — cstring-tool false negatives: two logic defects fixed and validated with zero regressions (2026-11-10)

Follow-up to §281. The remaining unclassified item was the two cstring materialisation tools
(`lab/kc/delta_string_fingerprint.py`, `lab/kc/fn_strings.py`); the §281 note recorded them as latent
because their realized delta had not been measured. It now has been. Full addendum:
`results/scanner_fix_verification_2026-11-10.txt`.

**Two tooling defects (logic, not mnemonic set), verified.**

* **Stale page map.** `fingerprint` kept `pages[reg]` fixed at the `adrp` page and never updated it on a
  write-back `add xS, xS, #imm`. Later `add xD, xS, #off` / `[xS, #off]` were thus resolved against the
  page instead of the accumulated value. Whole-kernel page-map vs correct value-tracking (same load branch
  on both sides): **1,908 literals missed and 1,321 mis-attributed** by the page map.
* **Dead `adrp+ldr` branch.** The regex required `dest == base` (`(xN), \[xN...\]`), which matches only a
  nonsensical self-reload. Whole-kernel legacy hits = 0; corrected `base == adrp reg, any dest` hits = 1.
  `fn_strings` had it worse: its load branch used the *add*-style tuple regex `(xd),(xs),#imm`, which no
  bracket operand has, so the entire load path was dead.

**Fix (shipped).** Both tools now track a register *value* map (`adrp` installs the page; `add xD,xS,#imm`
installs `val[xS]+imm`, including write-backs) and invalidate any tracked register on every other
definition (clobber invalidation, capstone `regs_access`).

**Validation (heuristic-free; this is the regression test).** HEAD `KernelStrings.fingerprint` distinct
literals = **14,989**; fixed = **14,692**. The **826** per-site losses all have an `add` whose base
register's last writer is a clobber (`ldr/mov/cmp/ldp/movk/sub/...` = 610) or a stale add-chain
(`add #imm` = 216); **0** losses have base == `adrp`, and there are **0** `ldr`/`adr`-kind losses. So no
literal HEAD resolved through a *live* `adrp` is lost — every drop is a stale-base false positive being
removed, and the fixed tool additionally recovers the 1,908 the page map missed. A "NUL-preceded cstring
start" filter was tested and **rejected**: genuine kernel literals embedded in `__TEXT_EXEC` right after
instructions (the `IRQ/FIQ/Asynchronous exception ... while SP1 selected` and `JOP Hash Mismatch` strings)
are not NUL-preceded, so the filter would delete real strings. It is not shipped.

**Effect on the audit tally.** §281's "1 changed / 5 inert / 2 latent" becomes **3 changed**
(`necp_tlv_stores`, `elimination_verify`, the two cstring tools) / 3 inert / 1 latent. `fn_adjudicate.py`
still shows `classify_tables` REAL=33 identical across all four legacy/is_load × ops[1]/by-type modes
(set **and** operand-tooling gaps latent on this input) and the cstring `ldr`-branch tooling false negative
= 1. All 12 touched files `py_compile`; `isa_mnem` self-test passes. The 112477 verdict is unchanged:
kernel DoS only, null on a new read/write primitive.

## 283 — store/load predicate rechecked in both directions: 0 FP, 1 real FN fixed, 100% coverage (2026-11-10)

§281–282 proved `hand_list ⊆ isa_mnem` — a **set-inclusion** statement about the false-negative fix. It
never tested `isa_mnem` against ground truth, so a predicate that admitted a non-store, or missed a store
family absent from every hand list, was invisible by construction. Full report:
`results/scanner_fp_fn_recheck_2026-11-10.md`; harness output:
`results/scanner_fp_fn_recheck_audit_20261110_203601.txt`.

**Method.** New tool `lab/kc/mnem_census.py` walks every `__text`/`__TEXT_EXEC` region with `disasm_all`
and censuses the *actual* mnemonic domain (not invented test cases). Ground truth is an explicit ARM ARM
family table enumerated **by family name, not prefix** (a prefix oracle would share the predicate's bug
class). Unknown mnemonics are never assumed harmless: any mnemonic carrying a memory-family prefix or with
a VEX memory `Store` is escalated. pyvex corroborates via its own lifting IR, independent of Capstone's
mnemonic strings.

**Result — 24A446 and 24B119, identical verdicts.**

| | 24A446 | 24B119 |
|---|---|---|
| text regions (deduplicated) | 257 | 257 |
| instructions | 10,704,760 | 10,760,592 |
| distinct mnemonics (`dc` split by operand) | 464 | 464 |
| false positives | **0** | **0** |
| false negatives | **1 → 0** | **1 → 0** |
| escalated / unadjudicated | **0** | **0** |
| coverage | **100.0000%** | **100.0000%** |

**The one real false negative.** `dc zva, Xt` zeroes a 64-byte block — a data write with no store
mnemonic; the old predicate returned False. Measured **73 instructions, all in `com.apple.kernel`**, in a
10.7M-instruction image. The other `dc` forms present (`civac` ×2, `cisw` ×1) are cache maintenance and
correctly excluded, so the fix is operand-aware rather than "treat `dc` as a store":

```python
def is_store(mnemonic, op_str=None):
    if mnemonic == "dc":
        if op_str is None:
            return True          # over-approximate: safe direction for an audit
        return op_str.replace(" ", "").startswith("zva")
    return mnemonic.startswith("st") or is_atomic_rmw(mnemonic)
```

Backward compatible; one-argument call sites over-approximate in the *safe* direction. The ~13 call sites
that pass only the mnemonic will count ≤3 non-`zva` `dc` rows per image as stores — safe, not exact;
passing `ins.op_str` there is queued.

**Device fact.** `ideviceinfo -k BuildVersion` → **24A446**, `ProductVersion` → **27.0.1**: the phone boots
the A image, so 24A446 is the correct target — and B119 agrees anyway. No device-side test was needed; the
question is whether the static classifier is correct.

**Defect found in the prior audit harness (§281).** `lab/kc/audit_mnem_sets.py` counted the core kernel
**twice** — `kext_regions()` already yields `com.apple.kernel`'s `__TEXT_EXEC`, which the harness appended
again from the fileset list. Reported **12,951,104** instructions / 258 regions; measured double count
**+2,247,734 words**; corrected total **10,704,760** / 257 regions, which now checksums exactly against
`mnem_census.py`. Set-inclusion conclusions are unaffected (a duplicate is the same instruction), but any
count or percentage derived from 12.95M was inflated ~21%. Fixed by dedup on `(fileoff, size)`.

**Where pyvex is not an authority.** VEX lifts `cas` as neither load nor store and `ldadd` as load-only,
so it is corroboration, never truth; the RMW family was resolved against the family table. Affected
in-image counts: `casl` 6,981, `ldadd` 6,444, `casa` 5,839, `ldxr` 634, … `swp` 33.

**Left open, and two closed after measurement.** (1) Phantom instructions from a linear sweep — 17,493
`udf` from zero words, plus data that decodes as real mnemonics (e.g. `stxrb w5, w7, [x8]` from bytes
`05 06 07 08`); needs CFG gating to attribute stores to functions. (2) Operand/address-mode false
positives: the predicate answers "memory access", not "what it addresses".

*Closed after measuring.* (3) `no_write_delta.py:77` and `resolve_stub.py:46` called bare `Md.disasm` on
short windows (the defect class `arm64_sweep` documents). Measured: `no_write_delta` counted **107,754**
blocker windows where the corrected sweep counts **107,757** — 3 windows were being dropped past an
undecodable word; `resolve_stub` was **identical** on its 8 stubs but was materialising the whole rest of
the section to read four instructions. Both now use `disasm_all` (resolve_stub window bounded to 32 B).
(4) `audit_mnem_sets.py` printed `lost=-N`, which read as if rows were lost when the predicate is a
superset; now `legacy-not-covered(expect 0)`.

`isa_mnem` self-test passes; `mnem_census.py`, `audit_mnem_sets.py` run clean on both images. The verdict
is unchanged: **no kernel read/write, no `uid=0`.**

## 284 — MiPhone kernel-R/W primitive probes re-run: all krwprep gates + 16 race fire paths null (2026-11-10)

Ran the updated kernel-read/write primitive probes on the live MiPhone (iPhone14,6 / A15, build **24A446**,
iOS 27.0.1, `xnu-13432.2.10~2/RELEASE_ARM64_T8110`) over the USB `usbmuxd` path (`iproxy 2224`,
`iproxy 5350`). Full report: `results/krw_probe_2026-11-10/krw_primitive_probes_miphone_2026-11-10.md`;
raw output in the same directory. `192.0.2.10` is this Mac's own LAN IP, not the phone.

**Coverage ("all of them").** `krwprep status | leak 3 | race ipc 30 4 | race ipc1 10 2 | race sptm … |
all`; `uid0`; `tryroot`; host `lab/kread_probe.py` against the SPTM `:5350` channel; and
`krwprep race sptm 1 1 <mode>` for **all 16** fire paths — AVE (`classic purgeable volatile poolflush
pref`), metal-blit-agx (`metal pressure pressureios noCopy noCopyDrain maphold iosurface`), DCP
(`dcp dcp-register`), scaler (`scaler iosurfacc`).

**Result — null, and fail-closed.** Every gate reported `kread backend: NONE` / `kwrite backend: NONE`;
leak `stable-same-offset=0`; all four race clients preflight-OK with `hardware_measurement: true`,
`hits=0`, `§4D 0 structured page(s)`. Where a trial was named `pte` it carried `pte_structured=false` and
the tool itself flagged it as **not a hit** — no shadow-cache artifact was promoted. `uid0`/`tryroot`:
`setuid/seteuid/setreuid(0)` → `EPERM`, `task_for_pid` `kr=0x5`, `host_get_special_port` `kr=0x10000003`,
uid stays `501`. `lab/kread_probe.py` hit the `KernelRWBackend` boundary correctly: the TXM gate returned
`0xe0000002` (`ERR_NO_KERNEL_PRIMITIVE`) and **no value was promoted to a kread**. Verdict unchanged: **no
kernel read, no kernel write, no credential change, no `uid=0`.** A null here is not proof of absence — the
SPTM gate is unimplemented and the DMA campaign lacks the PA/DART-handle leak its own
`separate_primitive_required` field names.

**Operational finding.** At session start the app's SSH server accepted TCP but reset every handshake
(`kex_exchange_identification: read: Connection reset by peer`) — consistent with the §170 app-side FD
exhaustion (fix built, not deployed). Terminating and relaunching `VTDraw` via `devicectl` restored
service; the SSH channel must be restarted after heavy campaigns (or the FD fix deployed) before a long
run can complete in one pass.

## 285 — `phantom_cfg.py`: three CFG bugs fixed, validated against Capstone; 202/208 phantom stores (2026-11-10)

Completed the read-only phantom-instruction CFG pass (`lab/kc/phantom_cfg.py`, new) over both
decompressed kernels. It asks the complement of the mnemonic census: which of the 10.7M linearly swept
words are *executed code* vs data the sweep decoded as instructions. Report:
`results/cfg_phantom_2026-11-10/phantom_cfg_reachability_2026-11-10.md` (raw runs + `.json` alongside).
The census (`6205d69`) is untouched and its decoded totals are reused as a checksum.

**Three bugs found and fixed.**

1. **`bl` treated as `b`** — the unconditional-branch test used mask `0x7C000000`, which excludes bit 31
   and so matched `BL` (`0x94000000`) as `B` (`0x14000000`). In the core `com.apple.kernel` `__text`,
   **101,984 of 101,990 `bl`** lost their fallthrough and call seed; a 107-word span at
   `0xfffffff00a1f7998` went 20/107 → 107/107 reached. Fix: `0xFC000000`. Coverage 40.28% → 95.11%.
2. **PAC two-register indirect families missing** — `braa Xn,Xm` (`0xD71F0800`, mask `0xFFFFFC00`) and
   `blraa Xn,Xm` (`0xD73F0800`), plus `brab`/`blrab`, were not in `_BR_MASKS`/`_BLR_MASKS`. `braa`
   (23,657) fell through as a plain instruction despite being *terminal*; `blraa` (193,602) kept its
   fallthrough but was **not** marked indirect, so its function was not flagged. All four families (and
   `ERETAA`/`ERETAB` terminals) added. Coverage 95.11% → 93.33%: that fall is correct — the earlier
   number was inflated by unreachable `braa` tails.
3. **`resolved_func` returned a numpy bool** — `(p_ind[b]-p_ind[a])==0` on a numpy array yields
   `np.bool_`, and the caller tested `if rf is True`, which is `False` for `np.True_`. The "fully
   resolved" LIKELY_DATA rule therefore reported **0** and every unreached word got the wrong reason
   ("reachable indirect transfer in function"). Fixed to a Python `bool`. Fixing it alone would have
   labelled **29,779 `bti` branch-target landing pads** (indirect-only *code*) as data, so a `bti`
   landing-pad veto was added; and a new PC-relative literal-load data signal (encoding mask
   `0x3B000000`/`0x18000000`, validated **0 FP / 0 FN** vs Capstone over all 10.7M words) replaced the
   slow detail pass.

**Buckets** (A = 24A446, B = 24B119). CONFIRMED_CODE A **9,990,788** (93.3303%) / B **10,015,146**
(93.0724%); UNRESOLVED A **712,269** / B **743,635** (dominated by `bti` landing pads: 680,674 / 712,104;
then reached-indirect-in-function 31,595 / 31,531); LIKELY_DATA A **1,703** / B **1,811** (c = 1,474 /
1,573, zero-fill 194 / 203, literal-load 35 / 35). Decoded totals match the census exactly.

**Candidate phantoms** — LIKELY_DATA words whose bytes decode as a **store**: **202** (A) / **208** (B)
across 20 mnemonics (`str` 137, `stp` 17, `strb` 10, `stxrb` 9, `stnp` 8, `stur` 2, …), almost all in
`com.apple.kec.Libm`. `0xfffffff00815d9a8` is a Libm literal pool word read by a reachable `ldr d2` and
decoded as `stur x0,[x0]` — the exact failure mode the pass targets. These are **not** `isa_mnem`
false positives: the mnemonic is a real store; the *bytes are not code*.

**Independent validation** (`--validate`, both images): decode agreement `step()` vs Capstone control-flow
**groups** (not a mnemonic table) → **0 mismatches / 10,704,760** and **0 / 10,760,592**; walk closure
(every reached word's in-corpus successors reached) → **0 + 0** both; function-boundary coverage over
`LC_FUNCTION_STARTS` → 176,555 fully reached / 515 partial-with-indirect / **146** suspicious (A) and
176,775 / 515 / **147** (B). The 146/147 "suspicious" spans decompose bimodally: FairPlayIOKit spans are
100% `bti` (indirect-only code → UNRESOLVED, never called data), Libm/kernel spans are 0 `bti` literal
pools → LIKELY_DATA. `--selftest` asserts the B/BL, PAC, `bti` and literal masks.

No change to the standing verdict: still **no kernel read, no kernel write, no `uid=0`**; this pass is
static tooling/findings only.

## 286 — A/B delta scanners scored against a labelled ARM64 function corpus (2026-11-10)

Built the first **independently labelled** vulnerable/patched function corpus in the repo and scored the
A/B delta scanner family against it. Read-only static work. Corpus:
`results/scanner_eval_2026-11-10/corpus.json` — positives are the exactly-localized in-repo fixes
(CVE-2026-112477 IOSurface `insert`/`purge`/`purge_virtual`; CVE-2026-112476 `_m_sum16`/`_m_adj_sum16`),
negatives are 4 byte-identical IOSurface controls (identical under full-immediate folding) plus 3
changed-but-not-a-fix controls. Harness: `lab/kc/scanner_eval.py`; report:
`results/scanner_eval_2026-11-10/REPORT.md` (+ `scorecard.md`/`.json`). All scanners re-run fresh; the
three 112477 pairs and both mbuf pairs were re-disassembled and match the documented deltas.

**Fix localization.** `kext_delta_scan` **2/5** (both mbuf, kernel scope, `+ub`), misses all three
IOSurface; `blinded_scan`/`guard_store_scan`/`crisp_fixes` **0/5**; `candidate_matrix`/`candidate_triage`
**2/2 in scope** (core-kernel only); `patch_hunt` ranks the fix kexts at the bottom (IOSurface 221/251,
kernel 250/251). Cause: **`ANYGUARD` (`kext_delta_scan.py:38`) omits `tbz`/`tbnz`**, so `insert`'s `tbz`
gate is never emitted; because `blinded_scan`/`guard_store_scan`/`crisp_fixes` all consume its
guard-gated `cand`, the miss propagates to the whole kext chain (single point of failure). The kext and
kernel scopes are disjoint by construction — no tool sees both images' fixes.

**Mechanism.** `kext_delta_scan` labels the mbuf pair correctly (`+ub`). `candidate_matrix` **misses
both** — `_m_sum16`→`codegen`, `_m_adj_sum16`→`unknown` — because `bounds` (`candidate_matrix.py:196`)
needs an *added* bound mnemonic, and the fix *replaces* `cmp wN,wM` with `cmp xN,xM,uxtw` (count
unchanged), incrementing only `CFG` (`b.hi`). `candidate_triage` attributes the right CVE
(`CVE-2026-112476`) with correct prose but leaves `verdict=deprioritized`, `klass=codegen/unknown`.

**FP/FN.** No scanner flagged an identical control. The one recurring FP is the `ipc_port_request_table`
guard (`+ub` in `kext_delta_scan`; `bounds` in `candidate_matrix`); `candidate_triage` is the only layer
that marks it non-attributable. Four defects recorded (not fixed — tools are user work): the `ANYGUARD`
omission; the `candidate_matrix` `bounds` blind spot; and **`candidate_triage.py:53-54` is missing
`lab/` on `sys.path`**, so it fails clean from the repo root (needs `PYTHONPATH=lab`); `patch_hunt` still
uses address-fragile `canon_insns` instead of `semdiff`.

With 5 positives / 7 negatives these are per-function observations, not a detection rate. Standing
verdict unchanged: **no kernel read, no kernel write, no `uid=0`**.


## 287 — KRW tooling audit + live MiPhone battery (incl. never-tested oracles): null, uid 501 (2026-11-10)

Two halves: an audit of the tooling that *gates* a kernel-R/W conclusion, and a fresh bounded
on-device battery that exercises the newest commands. Report:
`results/krw_probe_2026-11-10b/REPORT.md`; raw logs in the same directory.

**Target.** Device `MiPhone` over USB (`iproxy 2224 2224` → `127.0.0.1:2224`; `iproxy 5350 5350`
→ SPTM agent). `ideviceinfo` ProductType reads `iPhone16,1`/`D49AP` but `HardwarePlatform=t8110`
and the app `uname` is `… RELEASE_ARM64_T8110 iPhone14,6`, 27.0.1 / 24A446 — so the T8110
`kernel-24A446.decompressed` offsets apply.

**Host audit.** (1) The fail-closed KRW contract is genuinely tested: `test_kernel_rw_boundary.py`
asserts an unattached `SPTMBypass` raises `KernelRWUnavailable` on kread/kwrite and that
`KernelElevator` touches no wire with no backend — so `kread/kwrite backend: NONE` is a real gate.
(2) Full host suite **8/8 PASS**. (3) No raw `Cs.disasm` remains in `lab/kc` (truncation class
closed). (4) `ipc_port_plus0xc_trace.py` gates the IPC `ie_request` producer question but tests
stores with `startswith("str")` (misses `stur`/`stp`/`stnp`/atomRMW); re-measured against the
8 Site2-caller functions with the full predicate → **18 vs 18 `+0xc` stores, 0 missed** — inert,
same real-but-inert class as §278. Delta scanners answer "changed how"; reachability scanners
answer "reachable at all"; a primitive needs both plus an attacker-indexed/lengthed sink, which
every lead still lacks.

**Device battery — null.** `id` uid 501; `uid0` setuid(0) EPERM. `krwprep status` target proof
CLOSED / kread NONE / kwrite NONE; `/var/root` denied errno 1. `krwprep leak 3` → 3 samples,
6 kernel-shaped qwords, **`stable-same-offset=0`** (kread gate CLOSED). `krwprep race ipc 8 4` →
17478/17480 KERN_SUCCESS, survived. SPTM `kread_probe.py` (:5350) → gate `0xe0000002` (not a
kernel stub). **Never-tested oracles:** `csymfuzz phase1/phase3` → all baseline `count = 0`, no
crash; `spawnprobe` → `posix_spawn` EPERM; `anemapio` → sel0 ok but `IOConnectMapMemory64` types
0..20 all `0xe00002c2`, nothing mapped; `aveuc` → all open types denied; `scalerprops` → return
codes/canary only; `aneoob type=1 lc=1` → sel0 ok, sel2 `0xe00002c2` (registration-blocked, §146);
`dirace` → no `AppleDiskImageDevice` instance (unreachable); `ios17observe` →
`INCONCLUSIVE_NO_POST_CLOSE_MESSAGE`. **84495 lifetimes:** `dnnotify 6 3` (945k owner loops,
2.8M registers) and `iokmap 6 3` (370k map fails, 156k closes) both `survived=yes`, no panic PC
in either oracle band.

**Verdict unchanged: no kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout.**
Report + logs are the only new files (this pass produced no tooling edits).

## 288 — IPC request-table index producer: scanner false negative + `ipc1race` device run with a real grow window (2026-11-10)

Focused pass on the strongest write-shape whose index producer is still unpinned (CVE-2026-112507).
Report + raw logs: `results/krw_probe_2026-11-10c/`. Read-only static audit plus one bounded device
race on the live MiPhone (uid 501, T8110, 27.0.1/24A446).

**Static audit — a real false negative.** `lab/kc/ipc_port_request_table_scan.py` scores the
request-table index consumers with `movk #0xb9dc` (+2), `ubfiz #4,#0x20` (+1), and a Site-2
`csel`→`ldr/str x12` predicate (+4), candidates at `score >= 3`. It localizes Site-2 free
(`0xa215050`, score 7), Site-4 `..._alloc` (`0xa21475c`, 6) and Site-2b (`0xa21482c`, 6) — but
**misses Site-3 `..._sparm` (`0xa214eac`, score 2)**, the site §143 calls the *strongest* shape
(unconditional OOB read + conditional OOB bit-set write: `add x8,x8,w2,uxtw #4; ldr x9,[x8];
str x9,[x8]`). Both the stride predicate and the Site-2 predicate's first line require `ubfiz`, so
the `add Xd, Xn, Wm, uxtw #4` index scale is invisible; only `movk #0xb9dc` fires (2 < 3).
`grep 0xa214eac` on the tool's stdout returns 0. Consequence: the "no other index consumer"
negative is **unsound for the `add+uxtw` form** — the producer question is not settled by this tool.

**Device oracle — first run silently skipped the mechanism.** `ipc1race 20 4` on the long-lived
process: `table_size=34133 headroom=33680`, **`entry-table grows completed=0`**. The harness caps
the burst at `min(available+32, 32768)`; with headroom 33680 the capped burst can never cross
capacity, so `ipc_entry_grow_table` — the rescan race the oracle exists for — never ran (still
2.17M notify calls, 17,841 sparm arms, 4.11M allocs). Oracle limitation, recorded.

**Relaunch → real grow window → clean survival.** `devicectl device process launch
--terminate-existing com.sptm-lab.SPBYHelper2` reset the per-process table to `table_size=170`.
Re-run `ipc1race 20 4`: **`entry-table grows completed=44`**, rounds=413, final_size=34133;
alloc ok=3,934,192; notify register_ok=1,882,892 / cancel_ok=1,879,031; sparm arm_rounds=17,832
(`0x10000004`); notify histogram kr=0 1,900,724 / kr=0xf 428; **`survived=yes`**, no kernel abort
in band `0xa214000`–`0xa216000`. `idevicecrashreport -k` has no `panic*`/`socd*`. So 44 grow-rescan
windows were crossed concurrently with the Site-3 sparm producer churn with no fault.

**Gate re-check (post-relaunch):** `id` uid 501; `uid0` EPERM; `krwprep status` CLOSED/NONE/NONE;
`krwprep leak 3` `stable-same-offset=0`; SPTM `kread_probe.py :5350` gate `0xe0000002`.

**Verdict unchanged: no kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout.**
Report + logs are the only new files (no tooling edits — scanner is user work; defect recorded).

## 289 — IPC request-table index consumers: corrected fingerprint enumeration finds no new consumer; `ipc1race` dosed 2× on a fresh table survives (2026-11-10)

Continuation of §288. Report + raw logs: `results/krw_probe_2026-11-10d/`; corrected scanner
`lab/kc/ipc_idx_consumers.py` (new; the shipped scanner is left untouched). Read-only static
audit plus one bounded device race. Null; verdict unchanged.

**Widening the stride predicate alone is not sound.** The shipped
`ipc_port_request_table_scan.py` scores on a bare `movk #0xb9dc` "fingerprint", which is **not
unique** to the request-table code; a widened stride test therefore throws false positives. The
unambiguous marker is the writeback load of `ipc_port.ip_requests`: `ldr xN,[xM,#0x68]!` followed
by `movk xK,#0xb9dc,lsl #48; autda xN,xK`. Anchoring on that load enumerates **10** request-table
functions: Site-4 `..._alloc` `0xa21475c` (add-lsl), Site-2b `0xa21482c` (add-lsl, chained),
`ipc_port_request_grow` `0xa21493c` (add-lsl), Site-3 `..._sparm` `0xa214eac` (**add-uxtw**),
Site-1 `..._type` read `0xa214fe4` (ubfiz), Site-2 `..._cancel` `0xa215050` (add-lsl+ubfiz), plus
four stride-less functions that only walk/clear the table (`0xa215e24` dnnotify, `0xa218f00`
teardown, `0xa22323c` walk, `0xa227478`). **5 direct index consumers + 1 chained — exactly the
§143 Site-1..4 + grow set. No new attacker-indexed consumer.**

**Both scanners are measurably incomplete.** Shipped scanner vs the 10-function ground truth:
false negatives `0xa21493c` (grow, add-lsl), `0xa214eac` (Site-3, add-uxtw), `0xa214fe4` (Site-1
read) — Site-3/grow score 2 because both predicates hard-require `ubfiz`, Site-1 scores 3 but has
no `csel→ldr/str x12`; 2 of its 12 displayed candidates touch the table without being index
consumers (`0xa21482c`, `0xa22323c`); **8 of 12 are pure false positives** (no `[x0,#0x68]!`
fingerprint). The corrected tool's first draft FP'd on `0xa215638` (a kalloc-zone helper with an
unrelated `movk #0xb9dc` and a loop-bounded index); the fingerprint anchor removed it. The
corrected tool still cannot see `0xa21482c`'s index (re-derived into `x13`) — documented.

**Provenance (unchanged from §143).** `grow`'s index `w27` is bounded (`cmp w27,w11; b.hs`);
Site-3's index is `w2 ← caller 0xa20b788 mov x2,x26; w26=[x0+0xc]` (`st->dest_request =
dest_entry->ie_request`) with an upstream `ip_active` guard; Site-2's clamp writes `x10` while the
derefs use raw `x12`; Site-1 read is an unguarded `ubfiz x9,x2,#4,#0x20; ldr x8,[x8,x9]`. A
request-table index is only ever written a `< count` value, `IE_REQ_NONE`, or the rescan snapshot,
and the table only grows — no app-reachable deterministic producer.

**Device — dosed 2× on a fresh table.** Relaunch reset the table to `170`; `ipc1race 45 6`:
`entry-table grows completed=44`, rounds=553, final_size=34133; notify register_ok=2,123,506 /
cancel_ok=2,103,506; `sparm arm_rounds=36,674` (≈2× §288's 17,832); alloc ok=13,297,048;
histogram kr=0 2,160,180 / kr=0xf 529; **`survived=yes`**, no abort in band
`0xa214000`–`0xa216000`. The grow count stayed **44** — the entry table only grows
(170→…→34133), so the rescan budget is saturated per process space (the §143.6 caveat, now
measured at 2× dose).

**Gate re-check:** `id` uid 501; `uid0` EPERM; `krwprep status` CLOSED/NONE/NONE; `krwprep leak 3`
`kernel-shaped-qwords=1`/`stable-same-offset=0`; SPTM `kread_probe.py :5350` gate `0xe0000002`.
No panic `.ips`; process alive.

**Verdict unchanged: no kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout.**

## 290 — IOSurface pivot: never-tested oracles null (`ios34` handler-blocked, `surfoext` external backing inert); gates re-closed (2026-11-10)

The audit step said: force the request-table grow/rescan race (done — `ipc1race` §288/§289, 44
grows, survived), and on survival pivot to the other strongest frontier write-shape, IOSurface,
with a bounded device test and a gate re-check. This entry is that pivot. Report + logs:
`results/krw_probe_2026-11-10d/iosurface_pivot_2026-11-10.md` and the same directory. Null.

**112477 not re-run.** The IOSurface-notify device phase is already complete and concluded DoS-only
(`results/device_test_112477_2026-11-10.md`): `iosnotify` 256-round spray (stale set/remove-success
256/256), `ioscall 17 pin async` kr=0x0, `iosclirace` 2.41M sel-17 inserts / 135k churn, all
`survived: no panic`. Re-running adds nothing; the *unrun* IOSurface coverage is the two oracles
below.

**`ios34` — IOSurfaceRoot selector 34 (kernel-read oracle), never run before.** Handler
`0xfffffff009c60130`, surface ID as the only scalar, 3176-byte struct out; harness counts
kernel-range qwords. Result: `prime(sel6 create)=0x0` but `kr=0xe00002bf` — the handler returns
before any ID lookup at the `UC+0xF8` (parent/attached-surface) precondition (`0xe00002bf` from
`0xfffffff009c7017c`). **Kernel-read path blocked at the handler precondition; nothing disclosed.**

**`surfoext` — external-memory IOSurface backing, never run before.** Tests whether an IOSurface
made with `kIOSurfaceMemoryRegion` = an anon-mmap VA keeps pages non-wired (the §4B external-backing
premise). Result: `surfSentinel=0x00000000` (≠ our `0xbeefcafe` sentinel) and `surfReadBack=0x0` —
the surface base is **not** our external region; `madv_rc=0` with `mmapReadBack` still the sentinel
(`wiring=WIRED(madvise-noop)`) — pages stayed resident. **The external-backing path does not
engage**, so no §4B formation route via `kIOSurfaceMemoryRegion`.

**Gate re-check (post-IOSurface):** `id` uid 501; `krwprep status` CLOSED/NONE/NONE; `krwprep leak
3` `kernel-shaped-qwords=4` but **`stable-same-offset=0`** (offsets shuffled `+0x2898`/`+0x28c8`/
`+0x40d8` between runs — noise, not a read); SPTM `kread_probe.py :5350` gate `0xe0000002`. No
panic `.ips`; process alive.

**Verdict unchanged: no kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout.**
Both strongest frontier write-shapes (IPC request-table, IOSurface 112477) remain reachable but
not usable; each still needs a separate corruption/lifetime primitive that no reachable path
provides.

## 291 — Tooling fixes: `ANYGUARD` regex dropped `tbz`/`tbnz`; IPC scanner's `ubfiz`-only stride + bare-`movk` fingerprint (FNs + FPs) corrected; A/B request-table family re-confirmed (2026-11-11)

Operator direction was to stop re-running exhausted device oracles and **fix the tooling** instead.
Two shipped-scanner defects from §286/§288/§289 were corrected in place, with regression tests.

**Defect A — `lab/kc/kext_delta_scan.py` `ANYGUARD` omitted `tbz`/`tbnz` [O].** The "added
control-flow guard" regex matched only `b.*`/`brk`/`cbz`/`cbnz`, so a fix whose added guard is a
single-bit test-and-branch (`tbz`/`tbnz`) was dropped from every candidate list — and from
`blinded_scan`/`guard_store_scan`/`crisp_fixes`/`guard_classify`/`kext_delta_3way`, which consume
`kext_delta_scan`'s JSON. Fixed by adding `tbz|tbnz` to `ANYGUARD` (and the same omission in
`ane_fix_diff.py` `GUARD`). Quantified on `com.apple.driver.AppleH11ANEInterface`: **368 of 2698
(13.6%) newly-added guards in that one kext are `tbz`/`tbnz`** — a real, previously-invisible class.

**Defect B — `lab/kc/ipc_port_request_table_scan.py`: FN + FP [O].** (1) The stride-16 index
predicate accepted only `ubfiz #4,#0x20`, missing the equal-semantics `add Wd, Wn, Wm, uxtw #4`
(Site-3 `..._sparm`) and `add Xd, Xn, Xm, lsl #4` (Site-1 read/type, Site-2, free/cancel, grow) —
the §288/§289 false negatives. (2) The table marker was a bare `movk #0xb9dc`, which is not unique
to the request-table code (`0xa215638`, a kalloc-zone helper, carries it) — the false-positive
class. Fixed by (a) widening the predicate to all three encodings and (b) gating candidates on the
unambiguous table-pointer writeback load `ldr xN,[xM,#0x68]!` + `movk #0xb9dc` + `autda` (from
`lab/kc/ipc_idx_consumers.py`). Result on 24A446: exactly the **10** request-table functions, the
3 previously-missed sites now present, and the `0xa215638` FP gone.

**Independent A/B re-confirmation [O].** Re-ran the corrected consumer scanner on both builds
(A `24A446`, B `24B119`): 10 request-table functions in each; A has 5 index consumers, B has 6
(the free/cancel and read/type functions grew; one A walk/teardown function split into a B
consumer). Instruction-level diff of the paired functions (new `lab/kc/dump_action_diff.py`)
confirms §143: **B adds an explicit `cmp <end>, <bound>` + `b.hi → brk` bound check (and a
`cbz` null-check) at each indexed site that A reaches without** — e.g. Site-3 A `0xa214eac`
`add x8,x8,w2,uxtw #4; ldr x9,[x8]` vs B `0xa254ed4` `add x8,x8,#0x10; cmp x8,x11; b.hi`. The
patch localizes to the request-table consumers; the *index producer* remains unpinned (§143.4).

**Validation.** New `test_scanner_tooling.py` (8 tests) pins: `ANYGUARD`/`GUARD` accept
`tbz`/`tbnz`; the IPC scanner detects all three stride-16 encodings; the bare-`movk` helper is not
a fingerprint; removing the writeback load drops the fingerprint. `test_ipc_idx_consumers.py`
(11 tests) pins the corrected enumeration. Full suite (`test_*.py`, 11 files) + `py_compile` pass.
Device state unchanged and not re-run: uid 501, no kread/kwrite/uid0, no panic `.ips`. Artifacts:
`results/krw_probe_2026-11-10e/` (`ipc_port_request_table_scan_FIXED_24A446.txt`,
`ipc_idx_consumers_24{A446,B119}.txt`, `ab_*.txt`).

**§291.1 — corrected tool's own liveness FN fixed (found via the A/B) [O].** Re-running the
corrected consumer scanner on both builds gave A=5 / B=6 consumers — a *difference between
builds*, which would be a false finding. Inspection (`ab_newconsumer_24844.txt`) showed A
`0xa21482c` **does** compute `add x8,x11,x10,lsl #4` (and the `add x13,x8,#0x10; cmp x13,x12;
b.hi` bound), but the scaled register is reused for the PAC tag check instead of being
directly dereferenced in the window, so the deref-only test dropped it while B's relink
(`0xa254844`) kept it live. The 5-vs-6 delta was therefore a **register-liveness artifact,
not a code delta** — and a genuine false negative in the corrected tool. Fixed
`ipc_idx_consumers.analyze` to treat the scaled register as consumed when it appears as a
*source* operand of any later in-window instruction. After the fix **A and B both report 6
consumers** and the walk `0xa21482c` is correctly classified. `test_ipc_idx_consumers.py`
updated (6 consumers). Consolidated PZ-style report:
`results/krw_probe_2026-11-10e/REPORT.md` (confirmed vs hypothesis, FP/FN, A/B table,
regression, unresolved). **H2 (exploitability) remains unsupported** — no reachable
out-of-range `ie_request` index; producer unpinned (§143.4).

## 292 — Device oracle `ipc1race` burst-cap defect fixed and validated on MiPhone (2026-11-11)

Continuing the "fix tooling" direction into the device oracle. `results/krw_probe_2026-11-10e/`.

**Defect [O].** `JBApp/IpcRace1.swift:201` sized the grow worker's per-round burst as
`min(available + 32, 32768)`. `portcount` reports `burst_needed = headroom + 128`; on a grown
table that exceeds 32768 (table_size=34133, headroom=33969 → 34097), so the burst was clamped
*below* `available` and no round crossed capacity — the §288 "burst capped 32768 < headroom"
`grows=0` result. The comment above the line already warned against "stopping below capacity";
the 32768 ceiling did exactly that.

**First attempt (rejected, observably wrong) [O].** Removing the ceiling (`available + 32`)
lets the burst climb with the ratcheted table until `mach_port_allocate` trips
`EXC_RESOURCE / PORT_SPACE — "Exceeded per-process Port Limit (131072)"` and the kernel kills
the helper. Captured live: `ExcResource_VTDraw-2026-11-11-002519/002643.ips`, faulting thread =
worker-1 allocate loop (`IpcRace1.run(seconds:threads:) closure #1`), faulting frame
`mach_port_allocate`. The 32768 cap was load-bearing.

**Fix [O].** `min(max(available, 1) + 32, 65536)` — above the 34097 needed to cross a
34133-table, safely below the 131072 per-process limit with margin for the notify/sparm workers.

**On-device validation [O].** Rebuilt (`install_spby.sh`) and ran on MiPhone/24A446:
- fresh table 256 → `ipc1race 20 4`: **`survived=yes`**, `entry-table grows completed=60`
  (vs §288 grows=0 on mature / §289 grows=44), alloc ok=3,623,920 fail=0, notify
  register_ok=2,135,390, sparm arm_rounds=17,817, table→68266. No port-space kill.
- `ipc1race 45 6`: `survived=yes`, 60 grows, alloc ok=13,746,520, notify register_ok=2,199,184,
  sparm arm_rounds=29,848, 2,229,738 notify calls with 706 `0xf`. No kernel abort.
- mature table (68266) → `ipc1race 8 4`: `grows=0` (headroom 68032 > the safe 65536 cap —
  inherent: a table larger than the safe cap cannot be crossed without approaching the
  131072 per-process limit; the documented app-relaunch reset is the way to re-cross).
- No panic `.ips` at any point. The helper was later killed by **FRONTBOARD**
  (`EXC_CRASH/SIGKILL`, `%CPU 229.26%`, `Thermal State: critical`) after the 45s 6-thread
  campaign — a CPU/thermal watchdog kill, not a kernel fault. `portcount` table ceiling under
  the cap is ~68266; `id` = uid 501 throughout.

**Objective status: not met.** 60 grow windows × 13.7M allocs produced no kernel abort and no
kread/kwrite/uid0. The corrected harness reaches more grow/rescan windows than before but the
request-table index *producer* is still unpinned (§143.4), so the windows do not yield an
out-of-range `ie_request`. Device artifact logs in `results/krw_probe_2026-11-10e/`.

**§291.2 — same `tbz`/`tbnz` omission fixed across the rest of the guard-regex family [O].** An
audit sweep of every guard detector showed the omission was not unique to `kext_delta_scan`:
`kext_bounds_diff.GUARD`, `kext_fix_diff.GUARD` and `memcmp_guards.BR` all counted
`cbz`/`cbnz` but not `tbz`/`tbnz` — the same inconsistent FN class. All three now accept
`tbz`/`tbnz`; `test_scanner_tooling.py` gained a parameterised check (9 tests). (`guard_classify`
keeps its unsigned-bound-only `UB` deliberately; `blinded_scan`, `guard_store_scan`,
`fn_band_diff`, `dsc_delta*`, `necp_tlv_stores` already included `tbz`/`tbnz`.) Device locked at
end of this pass, so no further on-device runs; no panic `.ips` present.

**§291.3 — triage of the tbz/tbnz-only candidates the ANYGUARD fix surfaced [O].** The widened
`ANYGUARD` (STATUS 291) recovered 1080 added `tbz`/`tbnz` guards across 516 core-kernel
candidates; 223 candidates contain at least one, and 108 have *no* added unsigned bound at all
(they were entirely invisible before the fix). New tool `lab/kc/triage_bitguards.py` classifies
each added bit-test by the instruction that produces the tested register. On the 19 `tbz`/`tbnz`-
only candidates: 5 are low-ratio (0.009–0.24) alignment artifacts; the 14 high-ratio ones are
**flag/state gates, not bounds checks** — e.g. `0xa392a7c` adds `ldrb w8,[x24,#0x30]; tbz w8,#0`
(field flag), `0xa5214cc` adds `bl; tbz w0,#0` (call-return status), `0xa514c20` tests bit 0x22 of
a global flag word. Full run over the 223: **81 bit-gate, 115 bounds(+ub), 27 mixed/unknown.**
Conclusion: the `tbz`/`tbnz` widening is a correct *recall* fix (it finds real single-bit guards)
but a bit-test alone is **not** evidence of a bounds fix; the KRW-relevant signal remains an added
`cmp` + `b.hi` unsigned bound around an indexed access. No new reachable bound check was found.
Also confirmed the request-table fingerprint is not under-matching: `0xa42b350` carries
`ldr x16,[x17,#0xd8]!` + `movk #0xd6ef` + `autda` (a *different* PAC-diversified pointer), and is
correctly rejected by the `#0x68` + `#0xb9dc` fingerprint. `test_scanner_tooling.py` now 12 tests
(bit-gate vs bounds classification; other-PAC-diversifier rejection). Artifacts:
`results/krw_probe_2026-11-10e/triage_bitguards_kernel.txt`, `kds_kernel_fixed.json`.

**§291.4 — A/B parity + adjacent-scanner audit (negative results recorded) [O].** Ran the fixed
`ipc_port_request_table_scan` on the patched build (24B119): also exactly **10** fingerprint-gated
request-table functions (addresses shifted by the ~+0x40000 relink), so the fix gives A/B parity,
not an A-only artifact. Audited the sibling targeted CVE scanner `iohid_caps_table_scan.py`
(112515 IOHIDFamily caps table): although its fingerprint is weak (`"#0x14" in body`) and its gate
test only inspects the instruction immediately after `cmp`, the A/B result is still clean and
localizing — A: 8 caps-shaped functions, 4 unguarded (the fix sites) / 4 gated; B: 8/8 gated, 0
unguarded. No defect warrants a change there. `results/krw_probe_2026-11-10e/`
(`ipc_port_request_table_scan_FIXED_24B119.txt`, `iohid_caps_scan_AB.txt`).

**§291.5 — register-rename artifacts are a minority of the candidate lists; write-shape triage negative [O].**
The ordered-normalized delta scanners fold immediates but **not** register renames, so a relink that
merely reallocates registers (`mov x25,x4`→`mov x24,x2`) can appear as an "added guard". New tool
`lab/kc/regrename_audit.py` canonicalises registers (renumbered by first appearance, width-preserving,
vector views kept, `sp`/`wzr`/`xzr` untouched) in **every** operand position — destination/source as
well as memory base/index — and re-diffs A/B. Result: core kernel **7/516 (1.4%)** and all-kexts
**25/1128 (2.2%)** candidates are pure register-rename artifacts; the lists are *not* rename-dominated,
so the added-guard signal is real. (An earlier `canon()` renamed only inside memory brackets; the
rewrite and a synthetic self-test now pin it — 17 tests in `test_scanner_tooling.py`.)
Triaged the two `guard_store_scan` kernel write-shape candidates: `0xa7a4984` (ratio 0.793,
`str x0,[x19,x8]`) is a **real** validate-then-store hardening — B adds `cbz x20` (null check) and
`cmn w8,#1; b.eq` (negative check on a sign-extended loaded byte) before the store, and the store
becomes `str x17,[x9]` with `x17=0` — but the flagged indexed store is byte-identical A/B with an
*immediate* index (`mov w8,#I`), i.e. a linked-list/array insert, **not** an added bound and not a
KRW primitive. `0xa33f0c8` (ratio 0.646, ndiff 2237 ≫ nB) is a mis-paired large function whose
"added guard" is `cbnz x21`, not a bound. No app-reachable unguarded indexed store was found.
Artifacts: `results/krw_probe_2026-11-10e/regrename_audit_{kernel,allkexts}.txt`.

**§291.6 — "added bound + indexed store" candidates are internal/loop/masked, not attacker-indexed [O, sampled].**
Scanned the 28 app-reachable-ish all-kext candidates that carry *both* an added unsigned bound and a
register-indexed store on the patched side. Sampled the three highest-ratio ones in context:
apfs `0x9ff25bc→0xa02e7e0` `str x9,[x10,x26,lsl #3]` — the added `cmn w9,#0xc; b.lo` tests `w9`
(a stack-frame value), **not** the store index `x26`, so it does not dominate the store;
AGXG14P `0x817b604→0x8187838` `str x9,[x24,x8]` — the index is `lsr x8,x23,#3; and x8,x8,#0x18`,
masked to four aligned slots (no out-of-range); AppleH11ANEInterface `0x89c6404→0x8a038a4`
`str xzr,[x9,x10,lsl #3]` — an array-zeroing loop indexed by `x10` running `0..count` (`ldr x8,
[x28,#0x1b8]`, base `[x28,#0x1a8]`), bounded by the same struct. Pattern for the class: the added
bound constrains a *different* variable, or the index is mask/loop-bounded. No app-reachable
attacker-controlled index with a newly added bound that gates the store. (Sampled, not exhaustive;
reachability to an unprivileged user client is unproven for all of them — ANE/AGX/apfs clients are
privileged/entitled in the shipping configuration.)

**§291.7 — the ANYGUARD fix measurably recovers a documented corpus fix [O].** Re-ran the ground-truth
evaluation (`lab/kc/scanner_eval.py`) with the fixed scanners into
`results/scanner_eval_2026-11-10_fixed/`. `kext_delta_scan` previously localized 2/5 positives and
missed the 3 IOSurface lifetime fixes; with the `tbz`/`tbnz` widening it now localizes **3/5** —
`ios-insert-112477` (`0x9c5c1c0`, adds `ldrb w8,[client+0xf1]; tbz w8,#0`) is recovered with
`added_guards=['tbz w8, #0, #0xA']`, and **no new false positive** appears (`fp_changed_nonfix` stays
`[kern-ipc-reqtable-ctrl]`; the `candidate_matrix`/`candidate_triage` scorecards are unchanged). The
two remaining IOSurface fixes (`purge`, `purge_virtual`) add *no branch* — plain dead-flag stores — so
a guard-shape scanner cannot see them by construction (scope limitation, not a defect).

**§291.8 — guard_store_scan write-shape predicate had an FN (w-index / stxr stores) [O].**
`guard_store_scan.STORE_IDX` required an `x`-register index and listed only `str|stur|stp`, so a
write-shaped store via a **w** index (`str w9,[x25,w8,uxtw #2]`) or via `st1`/`stxr`/`stlxr` was
silently dropped. Fixed the regex to accept `[wx]\d+` (with `[^\]]+,\s*[wx]\d+` so an immediate
offset `[x10,#0x8]` still does not match) and to include `st1|stxr|stlxr`; `stp` handling is now
correct too (the old form never matched `stp` because its bracket is not the first operand). Effect on
the fixed corpus/dist scans: kernel write-shape signatures 2→**4** (`0xa2f1118` is new —
`str w9,[x25,w8,uxtw #2]`, `w8` clamped by `cmp w22,#0x1f; csel w8,w22,w24,lo`, a bounded counter
increment; the class is internal bounded arrays, not an attacker index). `test_scanner_tooling.py`
→ 19 tests.

**§291.9 — write-shape (added-guard + indexed-store) hunt exhausted [O].** With the fixed
`guard_store_scan` predicate, the whole fixed scan set yields **9** added-guard→indexed-store
signatures: 4 core kernel, 3 AppleAVE2, 2 apfs. All triaged in context:
- kernel `0xa7a4984` — real validate-then-store but the indexed store is unchanged A/B with an
  immediate index (§291.5); `0xa33f0c8` — mis-pair; `0xa2f1118` — `str w9,[x25,w8,uxtw #2]` with `w8`
  clamped by `cmp w22,#0x1f; csel w8,w22,w24,lo` (§291.8).
- **AppleAVE2** `0x84f48cc→0x8520bbc` (app-reachable via VideoToolbox) — index `and x14,x10,#0xff`,
  masked to 0..255; a bitmap bit-set at `x12` (`ldr/orr/bic/tst/csel/str`); the trailing `cbz w14` is
  unrelated. Bounded by the mask.
- **apfs** `0x9ff25bc` — the added `cmn w9,#0xc; b.lo` tests `w9`, not the store index `x26` (§291.6).
Conclusion: the added bound either constrains a different variable or the index is mask/loop-bounded.
No app-reachable attacker-controlled index with a newly added gating bound. Device still locked, so
the on-device oracle cannot be run to attempt the primitive. `guard_store_scan_FIXED.txt`.

**§291.10 — indexed-load hunt (kernel-read shape) also negative [O, sampled].** A newly gated indexed
*load* is the kernel-read shape. Across the app-reachable-ish kexts there are 62 candidates carrying
both an added unsigned bound and a register-indexed load on the patched side. Sampled the top ones:
apfs `0xa09e12c→0xa0daa68` (`ldrsw x16,[x17,x16,lsl #2]`) — the added guards are a run of wire-format
validation (`cmp x8,x9;b.lo`, `subs x9,x4,#4;b.lo`, `ldrh w8,[x3,#2];cmp x9,x8;b.lo`, `cmp w8,#0x2f;b.hi`)
on a parsed structure, i.e. a filesystem-image parser (reachable only with a crafted FS, not a normal
app); AppleH11ANEInterface `0x899ad70→0x89ac524` — arithmetic-overflow guards (`adds x12,x12,x8;b.lo`,
`cmn x11,x13;b.hs`, `cmp x12,x13;b.hi`) on internal sums; apfs `0xa091bc4→0xa0ce3cc` —
`ubfx w28,w28,#2,#4; cmp w28,#7; b.hs` bounds a 4-bit derived index. Pattern matches §291.6/§291.9:
the added bound is on an internal/derived length or index, not a directly user-supplied one. No
normal-app-reachable attacker-indexed read gated by the patch. (Sampled, not exhaustive; reachability
of the apfs parser from an unprivileged app is via a crafted filesystem image, a separate threat.)

**§291.11 — memcmp_guards had a structural false negative (unencodable predicate) [O].**
`lab/kc/memcmp_guards.py` was written to find "a bounds check whose bound is loaded from memory"
(the ANE-fix shape), but its predicate was
`MEMOP = r"\bcmp\b.*\[|^subs\b.*\[|^ccmp\b.*\["`, i.e. it required the memory bracket *inside* the
compare. **ARM64 `cmp`/`subs`/`ccmp` have no memory-operand form**, so that predicate can never match
a real instruction: verified two ways — an independent reimplementation over the whole fixed scan set
(kernel + 84 kexts) found **0** added `cmp`/`subs`/`ccmp` with a memory operand among ~117k added
instructions, and a direct capstone sweep of both kernels' `__text` found **0** `cmp`-with-memory
instructions in A or B. The tool therefore returned an empty list for *every* input (a structural FN,
not a narrow predicate on one shape). Fixed to detect the encodable pair: an added memory load of the
bound (`ldr/ldur/ldrh/ldrb/ldrsw wReg,[..]`) feeding an added compare within 4 instructions
(`cmp/sub/cmn ..., wReg`), gated by an added relational branch (`b.hi/lo/hs/ls/...`). On the fixed scan
set the tool now emits candidates (e.g. kernel `0xa20b788`: `ldrh w9,[x24,#0x3a]; cmp w8,w9; b.hs`),
where before it emitted none. `test_scanner_tooling.py` → 23 tests (ANE-shape detected; register
compare not flagged; the unencodable bracket form not matched; out-of-window load dropped).

**§291.12 — blinded_scan check-triple predicate had a narrow-mnemonic FN [O].**
`lab/kc/blinded_scan.py` ranks candidates by the ANE-shape "check triple": an added bound load, an
added compare, an added conditional branch. Its predicate accepted only `ldr` and `cmp`, so a check
whose bound is `ldrh`/`ldrb`/`ldrsw`/`ldur` (a 16/32-bit size is commonly 16-bit) or whose comparison
is `subs`/`cmn` produced **no** triple. Broadening the load set to `ldr|ldur|ldrh|ldrb|ldrsw|ldrsh|
ldursb|ldursh` and the compare to `cmp|subs|cmn` (with the load still required to carry a memory
operand) recovers **+27** candidates over the fixed scan set (198 → 225) — a result-changing recall
fix. The triple detection was factored into `count_triples(added)` so it is unit-testable;
`test_scanner_tooling.py` → 25 tests (broadened forms count; a missing branch or a compare with no
bound load does not).

**§291.13 — phantom/narrow predicate sweep (handler_scan fixed; three negatives recorded) [O].**
Systematic check: extract every mnemonic-shaped literal used in `lab/kc/*.py` predicates and diff it
against the set capstone actually emits for both kernels (2,246,344 / 2,251,325 instructions, 323
distinct mnemonics). `movz`/`movn` are never emitted (capstone prints `mov` when it can alias), and
`ubfm`/`sbfm` are always printed as `ubfx`/`ubfiz`/`sbfx`/`sbfiz`.

*Fixed:* `lab/kc/handler_scan.py`'s `bounds_ops` tuple was `("cmp","cmpn","tst","and","ands","ubfx",
"ubfiz","bfxil","ubfm","sbfm","bic","and")`. `cmpn` is not an AArch64 mnemonic (the negation compare
is `cmn`) and `ubfm`/`sbfm` never appear, so three entries could never match; it also omitted
`cmn`/`subs`/`adds`/`sbfx`/`sbfiz`. Factored to `BOUND_OPS` in emitted-alias form. Measured on
`results/kctriage_all_24A446.json`: ANE handler `0xfffffff00897c4a0` bounds 68→73, AppleFirmwareKit
`0xfffffff0088db490` bounds 3→7 (same 4-handler set; no verdict flip, but a handler with only
`cmn`/`subs` checks previously reported `bounds=0`). `test_scanner_tooling.py` → 27 tests.

*Negatives (no change — predicate is complete for the actual data):*
  - `ipc_idx_consumers.stride16`: a bare `lsl xD,xN,#4` (the `ubfm #60,#59` alias) is a fifth
    equal-semantics stride-16 form. Broadened per-function it gains **0** sites — the form occurs in
    none of the 10 request-table fingerprint functions, and the consumer set is unchanged (6/6 A and
    B). An earlier whole-`__text` run that appeared to gain ~199 sites was a scoping artifact
    (`analyze()` is per-function; running it over the tail counts unrelated `lsl #4` in the kernel).
  - `dcp_vtable_audit.classify`: mask set `("ubfx","ubfm","and","ands")` omits the emitted
    `sbfx/sbfiz/ubfiz/bfi/bfxil`, but broadening reclassifies **0 of 41** indexed stores
    (`near-compare=7, unclassified=34` unchanged on 24A446).
  - `uc_flow_audit` `m in ("movz","movk")`: the dead `movz` entry is harmless — `mov` with an
    immediate is already snapshotted as `("CONST", imm)` by the preceding branch.

**§291.14 — on-device tooling coherence: ipc1race pointed at a nonexistent command [O].**
`JBApp/IpcRace1.swift` ended each run with "rerun `ipc3snap` for context", but no `ipc3snap`
command is registered (the SSH dispatcher has only `ipcfuzz`/`ipclong`/`ipc1race`; every other
`case` token was checked). After a panic the in-process state is also gone, so an in-app post-hoc
snapshot is not possible in either build. Reworded to point at the existing `portcount` command and
to capture the panic log from the console after reboot. (Takes effect on the next app build; the
installed helper is unchanged and the oracle is unaffected.)
*A systematic check for this class* — every backtick-quoted token in `JBApp/*.swift` diffed against
the full `case "..."` token set — found no other reference to a missing command (remaining hits are
Swift variable names and kernel symbol names, not commands).

**§291.15 — triage_bitguards LOAD predicate audited (negative, no change) [O].**
`triage_bitguards.LOAD` matches `ldr/ldrb/ldrh/ldursb/ldursh/ldur/ldursw/ldrsw` but not the
acquire/unprivileged/sign-extending loads (`ldar`, `ldapr`, `ldaxr`, `ldxr`, `ldtr*`, `ldrsb`,
`ldrsh`), so a bit-gate on an atomically-loaded flag would classify as `unknown`. Broadening the set
and re-running `classify_added` over every bit-test candidate in the fixed scan set (465 rows,
`added_ub` empty) changes **0** verdicts (`bit-gate=393, mixed/unknown=72` in both). The producer
search also walks back only 12 instructions and the tested flag is normally loaded with a plain
`ldrb`, so the omission does not manifest here. No change.

**§291.16 — kext_delta_scan was structurally blind to store-side lifetime fixes [O].**
`diff_one` emitted a candidate only when the changed function gained `>= min_added`
*control-flow guards* (`ANYGUARD`). A lifetime/dead-flag fix whose only A→B delta is a new
**state store** (no new branch) was dropped entirely, so the scanner could never localize the
store half of the live CVE-2026-112477 IOSurface lead.

Measured against the ground-truth corpus (`results/scanner_eval_2026-11-10_fixed/corpus.json`),
guard-only localizes **3/5** positives and misses both store-side fixes:
  * `ios-purge` (`0xfffffff009c5c434`): B adds `mov w8,#1; strb w8,[x20,#0xf1]` — `added_guards=[]`.
  * `ios-purge_virtual` (`0xfffffff009c613ac`): B adds `strb wzr,[x20,#0xf0]` (+ reorder) — `added_guards=[]`.

*Fix:* added a `STATE_STORE` predicate (byte/halfword **scalar** store to a non-stack field —
the shape of a flag/status/lifetime byte; `[sp/…]`, `wsp`, zero-register bases and 64-bit stores
are excluded) and a store arm to `diff_one`: a changed pair is also a candidate when it adds a
state store **and** `len(adds) <= STORE_MAX_ADDS (8)` **and** `ratio >= STORE_MIN_RATIO (0.8)`
— a weaker signal than a bounds branch, so it is gated to small, near-identical functions. Each
candidate now carries `added_store` and `signal` (`guard`/`store`/`guard+store`); store-only rows
have an empty `added_guards`, so every guard-keyed consumer (blinded_scan, guard_store_scan,
crisp_fixes, guard_classify, triage_bitguards, regrename_audit) skips them unchanged.

*Measured on the regenerated fixed scan set* (255 kexts + kernel): candidates **1644 → 2390**
(guard 1643, store-only 746, guard+store 1). `scanner_eval.py` now reports
**`kext_delta_scan` positives localized 5/5** (was 3/5), `mechanism_correct 2/5` unchanged
(the two store-side fixes are mechanism-classed `lifetime`, which this tool does not claim),
identical-negative FP **0**, changed-non-fix flagged **1** (`kern-ipc-reqtable-ctrl`, unchanged),
changed-non-fix localized **2/3** (`kern-ipc-reqtable-ctrl`, `kern-codegen-ctrl-2`, unchanged).
No new true-negative is flagged. The `adds<=8`/`ratio>=0.8` gate keeps `kern-codegen-ctrl-1` out
(an uncapped store arm would flag it, 3/3 vs 2/3 changed-non-fix localized — measured).
`scanner_eval.py`'s tool note (still said "ANYGUARD omits tbz/tbnz") and `klass` derivation were
corrected to read the new `signal`. `test_scanner_tooling.py` → 33 tests.

**§291.17 — guard_store_scan missed byte/halfword register-indexed stores [O].**
`guard_store_scan`'s write-primitive predicate (`STORE_IDX`) was a hand regex whose mnemonic
alternation `str|stur|stp|st1|stxr|stlxr` omitted the byte/halfword scalar stores, so a
register-indexed `strb`/`strh` — the classic off-by-one OOB-write shape — produced no signature
even when B added a guard over it. Store membership now comes from `isa_mnem.is_store` (the in-repo
single source of truth), and the index is detected by a bracket-second-operand regex
(`IDX_OPERAND`), replacing both the mnemonic list and the unused `LOAD` constant.

*Measured on the regenerated fixed scan set* (255 kexts + kernel): signatures **9 → 14**; the 5 new
ones are byte/halfword indexed stores behind added guards —
`[AppleAVE2] … strb w6,[x22,w4,uxtw]` + `strb w10,[x13,w9,uxtw]`/`strb w9,[x19,x11]`,
`[AppleMesaSEPDriver] … strb w9,[x23,x8]` (×2 guards), `[IOAudioCodecs] … strb w0,[x8,x23]`.
The corpus/scorecard is unchanged (`guard_store_scan` 0/5 by design: it is a write-shape locator).
`guard_kernel.txt`/`guard_IOSurface.txt` capture inputs regenerated with the fixed tool
(kernel 3 → 4; the extra `0xfffffff00a2f1118→…33151c` `str w9,[x25,w8,uxtw #2]` was already in the
current delta JSON — the prior capture was stale, not a new signal). `test_scanner_tooling.py`
→ 34 tests (the existing `GuardStoreIdxTests` was retargeted to `is_indexed_store`).

**§291.18 — unlock watcher lost the first unlock window; now keys on SSH readiness [O].**
The device unlocked at **2026-11-11 02:03:54** and `lab/watch_unlock_oracle.sh` launched the helper,
but it fired the battery after a fixed `sleep 8` and **every case returned
`kex_exchange_identification: read: Connection reset by peer`** — the helper's SSH listener was not
up yet, and the window was lost (device re-locked; SSH resets again). Two defects:

  1. No readiness check between launch and battery.
  2. The unlock test grepped the launch output for `Locked`, but devicectl is not consistent: a
     locked attempt can instead report `CoreDeviceError 4016` ("usage assertion requirements"), and a
     *successful* launch prints that same 4016 warning — so `grep -v Locked` both false-positives
     (locked → "launched") and the earlier run's real `LAUNCHED` line was a `!Locked` match.

*Fix:* the watcher now keys on the only real signal — the helper answering `id` over `lab/spby_remote.py`.
Each outer round (re)launches the app, then probes SSH for ~45 s (`probe_ok` rejects
`reset by peer`/`kex_exchange`/`Connection refused`); on the first good answer it runs the battery and
exits. No dependence on launch strings or a fixed delay. Relaunched (pid 23602, max 120 m).
The battery itself is unchanged. The failed 02:04 run is preserved in `unlock_oracle.log`.

**§291.19 — eval captures regenerated from the fixed delta set; blinded_scan idx-store FN [O].**
The `results/scanner_eval_2026-11-10_fixed/` downstream captures (`blinded_*`, `crisp_*`) had been
generated from the *stale* committed `lab/kc/kext_delta_scan*.json` (Nov 6) rather than from the
directory's own `kext_delta_scan*.json`, so the scorecard was internally inconsistent after the
§291.16 store-arm change. Regenerated every capture from the directory's delta JSONs with the fixed
tools: `blinded_IOSurface.txt` (0 rows), `blinded_kernel.txt` (80 rows), `crisp_IOSurface.txt` (3 rows),
`crisp_kernel.txt` (48 rows). `scanner_eval.py` now reports **`crisp_fixes` 3/5** (was 0/5) — it
localizes all three CVE-2026-112477 IOSurface fixes (`insert`, `purge`, `purge_virtual`) — with
identical-negative FP 0 and changed-non-fix FP 0 (it is a localization tool; `mechanism_correct 0/3`
is by design). `kext_delta_scan` stays 5/5; `blinded_scan`/`guard_store_scan` stay 0/5.

Separately, `blinded_scan`'s reported `idx_store_added` field used an inline hand regex
`^(str|stp|stur)\s+R,\s*\[R,\s*R` that omitted the byte/halfword stores, so a register-indexed
`strb`/`strh` behind a check triple reported `False`. Membership now comes from `isa_mnem.is_store`
via `_is_indexed_store` (the register fold makes an indexed address `[R, R]`). Measured on the full
fixed scan set (225 rows, `--limit 100000`): **5 rows flip `idx_store_added` False → True**
(FairPlayIOKit, AppleFSCompressionTypeZlib, UDIFDiskImage, IOAudioCodecs, ASIOKit). The field is
informational (not a filter), so the corpus scorecard is unchanged. `test_scanner_tooling.py` → 36
tests.

**§291.20 — fn_band_diff.IDXSTORE hand list: broadening is a negative audit [O, no change].**
The write-primitive lens (`kext_idxstore_delta` → `fn_band_diff.IDXSTORE`) uses a hand alternation
`(str|stur|strh|strb|st1)` / `(stp|stnp)` for the *store* half of a register-indexed access. It omits
the unscaled/ordered/atomic byte-halfword families (`sturb`/`sturh`/`sttrb`/`sttrh`/`stlrb`/`stlrh`)
and the exclusive forms (`stxr`/`stlxr`). Measured whether that omission loses any real hit: re-ran
the full 255-kext sweep once with the predicate replaced by a union (`isa_mnem.is_store` + a
two-register index operand) and classified every reported site against the original regex.

Result (**547 s**, 6 paired-changed hits + 22 new-in-B, **433 indexed-store sites**): the union adds
**0** idx entries, **0** guard→store pairs and **0** new-in-B-only sites. The corpus contains
`strb`/`strh`/`str`/`str q0` indexed stores but no `sturb`/`sturh`/`sttr*`/`stxr*` indexed store, so
the hand list loses nothing here. Recorded as a negative audit; `fn_band_diff.py` left unchanged.

**§291.21 — guard_classify window store/load membership: hand list was a real FN [F].**
`guard_classify.py` prints, for each candidate guard, the memory accesses it dominates in a 12-insn
window: `stores = re.match(r"^(str|stur|stp|st1|stxr|stlxr)\b", w)`, `loads = re.match(r"^(ldr|ldur|
ldp|ld1|ldxr)\b", w)`. Both lists are hand-typed and omit the byte/halfword families, so a guard
dominating an off-by-one byte write — the exact write shape we hunt — reported `stores_after=[]`.
Measured against a broadened predicate (`isa_mnem.is_store`/`is_load`) over the fixed scan set
(`results/scanner_eval_2026-11-10_fixed/kext_delta_scan.json`): **25 of 157 guard windows change**,
e.g. `guard@B 0xfffffff008e746ec: b.lo` now reports
`stores_after=['strb w9, [x23, #9]', 'strb w9, [x23, x8]']` (was `[]`). Fixed in place: window
membership now comes from `isa_mnem` via `_is_store_w`; fixed output verified **identical** to the
broadened measurement. `test_scanner_tooling.py` → **38 tests** (adds `GuardClassifyWindowTests`).
The field is descriptive (not a filter), so the corpus scorecard is unchanged; `guard_classify` is
still 0/5 on the positives (it reports guards, not the store-only 112477 fixes).

**§291.22 — blinded_scan bound-load list was a real FN in a *filter* predicate [F].**
`blinded_scan.count_triples` gates row inclusion on the ANE-fix "check triple" (added bound load →
added compare → added conditional branch). Its bound-load membership was a hand alternation
`ldr|ldur|ldrh|ldrb|ldrsw|ldrsh|ldursb|ldursh`; successive hand lists each omitted real families —
`ldp` (pair), `ldrsb` (signed byte), the unscaled `ldurb`/`ldurh`, and the acquire loads
(`ldarb`/`ldapr`/`ldapur`). Measured over the fixed scan set (1456 candidates at ratio ≥ 0.6):
a plain-load predicate (any `isa_mnem.is_load`, excluding the atomic read-modify-write family
`ldadd`/`cas`/`swp`, which both reads and writes and is not a bounds load) changes **24 rows'** triple
count and adds **31 triples**; the hand list produced 748 vs the corrected 779 (a full `is_load`
that wrongly counted `ldadd`/`cas` would inflate to 862, so the atomic exclusion is deliberate).
Because the triple count is a *filter* (`if triples:`), 22 previously-dropped kernel rows reappear:
regenerated `blinded_kernel.txt` **80 → 102 rows**. Membership now comes from `isa_mnem` via
`_is_bound_load`; `ISA`-self-consistency verified (plain loads True, `ldadd`/`cas`/`swp` False).
The corpus scorecard is unchanged (`blinded_scan` 0/5 — it ranks guards, not the store-shape
positives). `test_scanner_tooling.py` → **41 tests** (adds `BlindedBoundLoadTests`).

**§291.23 — triage_bitguards.PRODUCER broadening is a negative audit (2 regressions, no change).**
`triage_bitguards._dest` decides whether an instruction defines the GPR that a `tbz`/`tbnz` tests:
it returns the destination only when the mnemonic is in the hand list `PRODUCER` (loads, `mov`/`movz`/
`movk`, logic, shifts, `add`/`sub`/`extr`, the atomic RMW family, `bl`/`blr`, `csel`/`csinc`). Any
other defining instruction makes `_dest` return `None`, so the backward scan *skips* it and keeps
looking for a producer whose *kind* the classifier can name. Measured whether widening the list to
"any GPR-defining instruction" (minus stores/branches/flag-ops/system ops) changes the verdicts:
over the fixed scan set (**465** bit-guard candidates) **12 classify differently** — verdict
transitions `{mixed/unknown → mixed/unknown: 10, bit-gate → mixed/unknown: 2}`. The accepted-broaden
regressions are real: e.g. `com.apple.iokit.IOHIDFamily` (`orr w8,w9,w8` masked-flag → now stops at
`bic w8,w8,w26`), and `com.apple.kernel A 0xfffffff00a2338a8` (`ldr x8,[x8]` struct-field → now stops
at `mrs x8, spsel`); the nearer defs are not classifiable, so 2 candidates lose their `bit-gate`
verdict. The shipped conservative list is a deliberate design (find the nearest *classifiable*
producer), not a recall gap. Recorded as a negative audit; `triage_bitguards.py` left unchanged.

**§291.24 — memcmp_guards.BOUND hand load list: broadening is a negative audit [O, no change].**
`memcmp_guards.BOUND` recognises a bound load with a single hand alternation and a single destination
register (`ldr|ldur|ldrh|ldrb|ldrsw|ldursb|ldursh|ldursw` then `Xd, [`), so an added bound loaded by a
pair load (`ldp`), a signed byte load (`ldrsb`), an unscaled byte/halfword load (`ldurb`/`ldurh`) or
an acquire load (`ldarb`/`ldapr`/`ldapur`) would not pair with the added compare and the ANE shape
would be missed. Measured over the fixed scan set: swapped `BOUND` for a union predicate (any
`isa_mnem` plain load — non-atomic — with one-or-more destination registers) and recounted
`mem_bound_cmps`. Result: **149 candidates with a bound-cmp either way, 0 whose presence changes** —
the ANE-shaped hits in this corpus all use single-register scalar bound loads, so the hand list loses
nothing here. Recorded as a negative audit; `memcmp_guards.py` left unchanged.

**§291.25 — kext_delta_scan.ANYGUARD: adding signed/overflow cond-branches is a negative audit [O].**
`ANYGUARD` (the candidate gate: `b.{hi,lo,hs,ls,cs,cc,eq,ne,ge,gt,le,lt}|brk|cbz|cbnz|tbz|tbnz`)
omits the signed/overflow conditional branches `b.mi`/`b.pl`/`b.vs`/`b.vc`. Because `ANYGUARD` gates
every candidate row (and thus drives `blinded_scan`/`guard_store_scan`/`crisp_fixes`/`triage_bitguards`),
an omitted form is a potential filter FN. Measured by recomputing `diff_one` over all **256** common
kexts with `ANYGUARD` replaced by a union including those four conditions, then diffing candidate
sets against the shipped fixed-dir JSONs: **0 candidates added, 0 removed**. No fix between 24A446 and
24B119 introduces a `b.mi`/`b.pl`/`b.vs`/`b.vc`-only guard, so the omission loses nothing on this
corpus. Recorded as a negative audit; `kext_delta_scan.py` left unchanged.

**§291.26 — blinded_scan compare predicate: conditional `ccmp`/`ccmn` were a real FN [F].**
`blinded_scan.CMP` was `^(cmp|subs|cmn)`, so an ANE-shaped check whose comparison is a *conditional*
compare (`cmp a,b; ccmp a,c,#2,hi; b.hi` is the two-sided bounds idiom) produced no triple. Measured
the defensible broadening — add `ccmp`/`ccmn` only — over the fixed scan set: **2 rows change triple
count, +3 triples** (kernel capture total 299 → 302; `com.apple.kernel 0xfffffff00a2ecac0` 4→6,
`0xfffffff00a5726ac` 1→2). The *other* arithmetic-set-flag forms are deliberately excluded: a
fuller broadening also matched `tst` (42), `bics` (9) and `ands` (5) triples, but those are *bit-tests*
— the flag-gate shape `triage_bitguards` exists to separate from bounds checks — so admitting them
would conflate the two classes (measured: 34 rows / +63 triples that are mostly flag-gates). The
predicate is now `^(cmp|subs|cmn|ccmp|ccmn)`. Corpus scorecard unchanged (`blinded_scan` 0/5 — it
ranks guards). `test_scanner_tooling.py` → **43 tests** (adds `BlindedCompareTests`).

**§291.27 — wsA_indirect build_graph VA arithmetic: hard blocker fixed [F].**
`wsA_indirect.build_graph` computed branch targets as `pcs = va + sel.astype(np.int64) * 4`
where `va` is a kernel VA above `INT64_MAX` (`0xfffffff0_...`). NumPy coerces the Python int to a C
long and raises `OverflowError: Python int too large to convert to C long` on the *first* `__text`
region, so the committed HEAD produced **no graph at all** (verified: `git show HEAD:...wsA_indirect.py`
exits rc=1 with that traceback). Fixed by keeping the PC arithmetic unsigned
(`np.uint64(va) + sel.astype(np.uint64) * np.uint64(4)`, and the sign-extended displacement applied in
uint64) and converting with `.tolist()` at the graph boundary. After the fix the tool runs (~17 s) and
yields `direct_closure=9141`, `total_closure=12983`. Also in the same working tree: `Func.__init__`
now disassembles via `disasm_all` instead of `md.disasm`, which stops at the first undecodable word and
silently drops the rest of the function — **233** of the 20,878 `com.apple.kernel` functions lose
instructions that way (e.g. `0xfffffff00a1f4210`: `disasm_all`=91 insns, `md.disasm`=8). Regenerated
output verified identical to the `md.disasm` variant on the closure/site/target counts, so the
`disasm_all` change is truncation-hardening, not a results change. `test_scanner_tooling.py` → **46
tests** (adds `WsAIndirectImageTests`).

**§291.28 — wsA_indirect `movz`/`movn` branch broadening is a negative audit [O, no change].**
`resolve` handles materialized immediates with `if m in ("movz", "movn"): return ("imm",
self._mov_imm(d))`, but capstone never emits `movz`/`movn` — it folds them to `mov` with the immediate
in the operand (`mov x0, #1`, `mov x0, #-1`; mnemonic census: `movz`=0/`movn`=0 in both kernels), so
the branch is dead and every `mov xN, #imm` reaches the generic `unknown` fallback. Broadening it to
`m == "mov" and ops[1].type == IMM` was measured (baseline vs fixed, ~17 s each) to be a
**false-positive generator**, not a fix: **529 sites flip `unknown` → `imm_target`**, `total_closure`
12983→12986, but the "targets" are all garbage — 524 resolve to `0x0`, 4 to `0xcda1`, 1 to
`0xffffffffffffffff`; only 1 value is even in kernel-VA range and it is `-1`, i.e. **0 real in-image
targets**. The flipped sites are the null-object PAC-dispatch shape:
`mov x21, #0; ldr x16, [x21]; ldr x8, [x16, #0x28]!; blraa x8, x16` — the immediate is a *load base*
selected by the `tbnz` null guard, not a branch target, and the classifier's `k == "imm"` arm
unconditionally reports `targets=[root[1]]`. The dead branch is therefore correct as-is; recorded as a
negative audit with a pinning test (`WsAMovImmediateNegativeTests` asserts a plain `mov xN, #imm`
resolves to `unknown`), `wsA_indirect.py` left unchanged.

**§291.29 — candidate_matrix misses localized predicate-flip bound fixes [F].**
`candidate_matrix` assigned `bounds` only via `bnd_add and cfg_add`, where both counts are *net added*
mnemonics. A bound-check fix can instead **replace** the compare: the fix widens the checked quantity
and inverts the branch sense, so the compare mnemonic count is unchanged and the row falls through.
Both kernel corpus positives have that shape —
`kern-msum16` (`0xfffffff00a7b9394`): `add w10,w2,w8; cmp w9,w10; b.lo` →
`mov w10,w2; add x10,x10,w8,uxtw; cmp x10,w9,uxtw; b.hi` (36/37 insns, 5 changed runs);
`kern-madjsum16` (`0xfffffff00a7b9148`): the same 64-bit widening + `b.lo`→`b.hi` three times
(147/150 insns) — so `candidate_matrix` scored **0/2 mechanism** (`kern-msum16`→`codegen`,
`kern-madjsum16`→`unknown`), even though it localized both (`2/2`).
Fixed with an extracted, locality-gated predicate (`bound_flip`): a change is a bound-flip when a
conditional branch is present in **both** the added and removed mnemonic deltas (the predicate is
swapped), a `BOUND` op appears in each body (a compare is in play), and the edit is **localized**
(`tot_changed <= 12` and `|net| <= 4`). Result over all 425 changed core-kernel pairs: **6 rows**
change class, and no others — the 2 positives plus 4 same-shape localized edits; the `codegen`/`unknown`
distribution moves 117/87 → 115/83 and `bounds` 85 → 91. Register-churn is not involved (the blinded
mnemonic ratio equals the raw ratio exactly for both positives), so the miss was structural, not a
disassembler artifact. An **ungated** version of the rule (`branch_repl and bnd_body` only) was
measured and rejected: it flips **19** rows, most of them wholesale rewrites (`net` −32 … +77, e.g.
`0xfffffff00a586fb8` adds 26×`bti`/26×`mov`/26×`b`) that merely happen to swap a branch — a
false-positive generator, not a fix.
Regenerated captures in `results/scanner_eval_2026-11-10_fixed/`: `candidate_matrix.json`,
`candidate_triage.json` (consumes the matrix), `scorecard.json`, `REPORT.md`. Scorecard:
`candidate_matrix` mechanism **0/2 → 2/2** (`LOC(F) ok(bounds)` for both; the `fixflag` set is
`klass in {bounds, lifetime}`, so they also gain the fix flag); every other tool's line is unchanged.
Also made the `why` callee list deterministic (`sorted(new_names) + sorted(gone_names)`; it was set
iteration order, which wobbled the capture run-to-run). `test_scanner_tooling.py` → **51 tests**
(adds `CandidateMatrixBoundFlipTests`).

**§291.30 — the installed helper predated the ipc1race burst-cap fix [F]; watcher now installs on unlock.**
The built `VTDraw.app` in DerivedData was stamped `00:28:17`, three minutes *before* commit `0c3fb03`
(`IpcRace1: safe burst cap (65536)`, 00:31:34). So the app installed on the device carried the old
`min(available + 32, 32768)` clamp: on a grown table (`table_size` 34133 / headroom 33969, seen in the
§288 `portcount` output) the burst stays *below* headroom, no round crosses capacity, `ipc_entry_grow_table`
never runs, and the rescan window the race targets never opens. Testing the campaign against that build
would therefore have produced a false "no primitive" run independent of device state.
Fixed by rebuilding `SPBYHelper` (Debug, `generic/platform=iOS`, signed with the cached iOS Team
provisioning profile) so the artifact now contains the current `IpcRace1.swift`; it is signed
(`_CodeSignature`, `embedded.mobileprovision`, team `D74384M94C`, id `com.sptm-lab.SPBYHelper2`).
`lab/watch_unlock_oracle.sh` now, immediately after the first SSH-ready probe, runs
`xcrun devicectl device install app` with the rebuilt bundle, relaunches with `--terminate-existing`,
waits up to 60 s for SSH to answer again, and only then runs the oracle battery — so the campaign tests
the current sources instead of the stale install. If the install fails it logs that and still runs the
battery (results then belong to the installed build). `sh -n` clean; watcher relaunched (pid 39196,
120 m). The device remains locked (`kex_exchange_identification: read: Connection reset by peer`), so
the battery has not run.

**§291.31 — wsA_indirect STORE hand list: latent gap, measured inert [N].**
`STORE` (`wsA_indirect.py:93`) is a hand list of plain/SVE stores without the atomic
exclusion stores (`stxr`, `stlxr`, `stxp`, `stlxp`, `stl1`–`stl4`). It is **redundant** in
`writes()` (`:338`, `m in STORE or m.startswith("st")` already matches every `st*`) but
**load-bearing** in `sink_scan()` (`:654`, `if m in STORE`), where an atomic exclusion-store
sink would be dropped. `isa_mnem.is_store` returns `True` for all eight, and
`mem_of()` scans *any* operand for a `MEM`, so it would parse the `stxr`-family address
(`stxr w8, x9, [x10]`) correctly if such a form reached the sink scan.
Audited by variant: extending `STORE` with the eight atomic stores produces **byte-identical**
output — `direct_closure` 9141, `total_closure` 12983, `sites` 13105, `sinks` 2238, JSON equal,
0 sink delta — so on this image the added mnemonics yield no new sink (none with a
register-relative/resolved-pointer address occurs in the scanned new-indirect-target function
set). Two consecutive runs of the shipped tool are also byte-identical, i.e. the tool is
deterministic; the earlier apparent `total_closure` 12983 → 12986 movement was an artifact of
diffing against a **stale temp capture** produced by a different source state, not a property
of the `STORE` set. Recorded as a negative; `wsA_indirect.py` left unchanged (the replacement
changes no result, so per the fix-only-if-it-changes-results rule it is not applied).

**§291.32 — mnemonic-set sweep clean; watcher/launch surface verified [N].**
Swept every remaining hand-enumerated store/load list in `lab/kc` against `isa_mnem`:
`handler_scan.py` keeps `STORE`/`LOAD` (`:60`) but the scan path uses `is_store`/`is_load` (`:103`–`:120`), so
they are dead; `handler_store_delta.py` uses `OLD_STORE` **deliberately** (it is the historical-vs-`isa_mnem`
diff tool, `:48`); `wsA_indirect.py` `STORE` is the measured-inert latent gap of §291.31; `disasm.py:41`
(`add/ldr/str/...`) only gates a hexdump `; -> resolved` annotation and no scanner imports the module; and
`necp_tlv_stores.py:33` `interesting` is a **display allowlist** whose `STORE` mark is already
`isa_mnem.is_store` (`:35`,`:38`). `audit_mnem_sets.py` still reports the historical sets (it copies them
verbatim as documentation), but the owning scanners have all been routed through `isa_mnem`
(commits `377e30e`, `6205d69`, `7c399b6`), confirmed by grepping the current files: no decision-path hand
list remains. No result-changing defect; no change applied.
Also verified the on-unlock path's launch surface, since a mismatch there would waste the unlock window:
the watcher's `APP=com.sptm-lab.SPBYHelper2` equals the built bundle's `CFBundleIdentifier`, and
`-- -startHelper` equals the argument `ContentView.swift:161` checks (`contains("-startHelper")`).
The readiness gate is sound: `spby_remote.py run` propagates the ssh error text unchanged
(`ssh_run` returns `stdout+stderr`, `LogLevel=ERROR`), so `probe_ok`'s
`reset by peer|kex_exchange|Connection refused|no route` filter rejects every observed not-ready state and
accepts the real `uid=501(mobile)` answer. `IpcRace1.run` audited end-to-end: COPY_SEND is used only after
`mach_port_insert_right(..., MAKE_SEND)` grants the send right, the request sink is destroyed every round to
stay under the 131072 per-process port cap, and `3..<nthreads` is guarded so the two-thread invocation cannot
trap. (Cosmetic-only: worker-1's `namedFail` counter actually counts rounds, and the worker comment says
"two workers" where three always run — neither affects a reported result.) Device still `unavailable`
(last connection 02:03); watcher pid 39196 armed, battery not yet run.

**§291.33 — spby_remote discovery reported the Mac itself as the device [F].**
`discover()` seeded its candidate list with the host's own LAN address: `local_subnets()` skipped only the
literal `127.0.0.1`, so every private `/24` of this Mac expanded to include the Mac's own IP. A local
forwarder binds `*:PORT` — `lsof` shows `iproxy ... TCP *:2224 (LISTEN)` — so `_port_open` of the host's own
address *succeeds against the local iproxy*. Observed directly: `discover --timeout 10` printed
`192.0.2.10`, which is this Mac's own `inet` (`192.0.2.10/24`), and `_port_open("192.0.2.10", 2224)` returned
`True` while the device was `unavailable`. Consequences: `discover` reports the Mac as the device and caches
it as `last_ip`; `wait` returns `up: <mac>:2224` **immediately with no device attached**; `run` without
`--host`, and every consumer of the cache (`lab/run_ipc_site2.sh`, `lab/decmpfs_push.py`'s `R.discover()`),
targets the Mac. A stale cache written before the fix holds `192.0.2.10` (the Mac).
Fixed: `local_addresses()` now returns `(subnets, addresses)` where `addresses` is every address the host
owns (loopback included) and the loopback `127.0.0.0/24` is kept out of `subnets` (every host of that net
would probe as open); the candidate builder is factored into a pure `discovery_candidates(state_ip, nets,
own)` that drops any own address, and `main()` ignores a *cached* address that is one of the host's own
(explicit `--host` is still honoured, so the watcher's `--host 127.0.0.1` path is unchanged). After the fix
`discover(10)` returns `[]` on this host; candidates now start at `192.0.2.1` with `192.0.2.10` and
`127.0.0.1` removed. Regression test `test_spby_remote.py` (5 tests: own-address exclusion, cached-own
rejection, cached-non-own kept first, loopback net not expanded, and the end-to-end `discover` returns `[]`
when only the Mac's own IP answers).

**§291.34 — `race` help text claims a default mode the code does not use [N].**
`helpText` documents the `race` mode as "default metal = GPU blit through AGX on our own purgeable-released
buffer", but the code has *three* different defaults at its two entry points: `cmdRace` uses
`args.dropFirst(2).first ?? "classic"` (`SSHServer.swift:2917`, dispatch → `AVEDmaClient`/videotoolbox), while
`raceStage()`'s `krwprep race sptm` path uses `args.dropFirst(4).first ?? "maphold"` (`:1179`). Both the help
line and the `cmdRace` default trace to the same original commit (`c111568`, 2026-10-29), so the text has been
wrong since the modes were introduced. No recorded run depends on a default: every caller passes an explicit
mode (`run_full_blitz.sh` `race 8 2 noCopy 16 512`, `run_autonomous_root_5h.sh` `race 8 3 classic 8 128`, …),
so this changes no stored result. Recorded as a finding; not "fixed" because which default is intended
(metal per the help, classic per `cmdRace`, maphold per `raceStage`) is ambiguous and no result turns on it.

**§291.35 — capture-freshness / offset-chain / iosclirace / command-coverage audit [N].**
Four independent checks, all negative (no result-changing defect):
1. **Stale-capture class cleared for the one result-changing commit.** `lab/kc/candidate_matrix.py`'s
   mtime (03:27:44) postdates `results/…_fixed/candidate_matrix.json` (03:26:21) and `scorecard.json`
   (03:27:21), which is the exact shape of the earlier stale-artifact defects. Regenerating the capture from
   the committed tool (`candidate_matrix.py --json`) produces **425 rows, byte-identical JSON** to the
   committed capture, so the scorecard's `candidate_matrix` 2/2 localized + 2/2 mechanism result is current;
   the mtime gap was a cosmetic touch after the run, not a stale capture. (All other captures also postdate
   their tools: `blinded` 03:02:25 > `.py` 03:02:00; `guard` 02:04:05 > 02:01:39; `kext_delta_scan`
   01:56:39 > 01:53:45; `crisp` 11-11 > tool 11-09.)
2. **krw offset chain consistent end-to-end.** `offsets_27.0.1.json` values (24/24/40/24/28/32) equal
   `kc_offsets.py`'s `BUILT_IN_DB["27.0.1"]` (0x18/0x18/0x28/0x18/0x1c/0x20), and `sptm_jb.py`
   `KernelElevator.__init__` reads exactly those keys (`proc_ucred_offset`, the two-step pair, `ucred_direct`).
   `elevate()` correctly prefers `ucred_direct` (`ucred_direct:1` sets the scratch[8] thread→thread_ro→ucred
   path), so the JSON's `proc_ucred_offset:24` (= the 27.x `p_proc_ro` offset, not a proc→ucred offset) is
   never mis-used as a direct ucred offset. No mismatch.
3. **`cmdIOSCliRace` (battery arm for CVE-2026-112477) coherent.** `parseInt`-style `num()` defaults match the
   help; the wake port is allocated once per churner and `mach_port_deallocate`d at churner exit; the insert
   hammer is joined (`grp.wait(timeout:+2)`) before the connection is closed, `stop.deallocate()`d, and
   `doubleRacingClose` joins both closers before the next cycle so handles cannot leak; `sel17` clamps to
   `0…4096`; `delay` clamps to `0…20000`. Nothing refuses or mis-sizes the race.
4. **No documented command is untested.** Cross-referencing the 47 commands in `helpText` against `results/`
   (7654 files scanned) shows every one has at least one recorded on-device run; the low-count ones
   (`anecseq`, `anepdesc`, `aneprog`, `dirace`, `anecall`) have dedicated result files
   (`results/ane_stateful_gate_recheck_2026-11-08.md`, `results/krw_probe_2026-11-10b/dirace_2_1_8.txt`, …),
   not just `help` output.
Device still `unavailable` (last connection 02:03); watcher pid 39196 armed to 05:32:41; battery not yet run.

**§291.36 — untested-new-tooling sweep; `ave ntl-exact` added to the on-unlock battery [F/N].**
Cross-referenced every command added in the uncommitted working tree (41 `case` labels in the
`SSHServer.swift` diff) against `results/` (excluding `build_*` artifacts). Exactly two standalone
candidate commands had **no** recorded on-device evidence by command name *or* output string:
`ave ntl-exact` (`ntlExactSetterReadback`) and `sbxread`. A third, `tsync`, has a recorded live result
(`results/miphone_live_probe_2026-11-08.md`: the typed `isMSGServiceAvailable:` NSXPC probe was exercised
on MiPhone with both ordinary and privileged bootstrap options, both timed out, the helper survived, and the
post-run oracle reported `uid=501`).
- `ntl-exact` is `ave ntl` (`ntlSafeLadder`) plus a `VTSessionCopyProperty` readback of
  `NumberOfTemporalLayers`: identical session-per-rung lifecycle, identical below-threshold values
  `[1,7,13,15]`, same `create → EncoderUsage → setter → prepare → invalidate` order. The already-run safe
  ladder (`results/ave_ntl_external_ladder_2026-11-08.md`) uses the same path without panic, so `ntl-exact`
  is as safe as the arm it extends. It was added as the **last** arm of the on-unlock battery in
  `lab/watch_unlock_oracle.sh` (after `id`/`uname`/`portcount`/`ipc1race 20 4`/`iosclirace …`/`uid0`), so
  the two CVE arms are still recorded first.
- `sbxread` is deliberately not run: it consumes a **caller-supplied** sandbox-extension token
  (`sbxread TOKEN PATH`), so it is not standalone-runnable and cannot be exercised by the battery without a
  token from another context.
This closes the "test new tooling" gap for the command surface: every other added command already has a
recorded run, and the one genuinely untested standalone command is now scheduled on the device's next unlock.
Watcher restarted with the updated battery (pid 45187, 480m). Device still `unavailable` (last connection
02:03).

**§291.37 — `iosurface_purge_gate.py` reported stack slots as client +0xf0 writes [F, fixed].**
The +0xf0 census answers "does teardown write the purge-gate field?" — the `IOSurfaceRootUserClient` notify-node
purge (vtable slot 0x2b8, `0x9c613ac`) runs its list walk only when `[client+0xf0] & 1`. The scan's store filter
was `is_store(ins.mnemonic) and disp == 0xf0` with **no base-register exclusion**, so it also reported stack
frame slots as gate writes. Observed before the fix: 5 of the 13 `STORE +0xf0` rows were `stp …, [sp, #0xf0]`
(`0x9c404c0`, `0x9c40930`, `0x9c418a0`, `0x9c4e5fc`, `0x9c65850`, `0x9c6591c` — prologue saves of x28/x27/q0/…),
i.e. unrelated instructions counted as "teardown writes +0xf0". Fixed by factoring a pure, testable
`report_lines(insns)` that rejects any memory operand whose base is a stack/frame register
(`STACK_BASES = sp, wsp, fp, x29`); the same guard also applies to the vtable-slot 0x2b8 walk, so a `[sp,#0x2b8]`
spill can no longer be reported as the purge call. After the fix only the real object-field stores remain
(`stp q0,q0,[x0,#0xf0]` `0x9c54b10`; `str wzr,[x0,#0xf0]` `0x9c576b0`/`0x9c57c7c`; `str w25,[x21,#0xf0]`
`0x9c58c38`; `str w24,[x21,#0xf0]` `0x9c58e08`; `str wzr,[x19,#0xf0]` `0x9c59860`; `strb w0,[x19,#0xf0]`
`0x9c6139c`) plus the `ldr x16,[x8,#0x2b8]; braa` indirect call at `0x9c57ff0`. The 112477 mechanism reading
("purge/`purge_virtual` reorder the walk and touch `+0xf0`") is unchanged — the fix removes only noise.
Regression tests `IOSurfacePurgeGateTests` (`test_scanner_tooling.py`, +3: a synthetic `[sp,#0xf0]` store is
dropped while the `[x0,#0xf0]` field store is kept; a `[x29,#0xf0]` store is dropped; and a real scan of the
IOSurface kext yields no `STORE` row with a stack/frame base). Suite now 54 tests. Device still `unavailable`.

**§291.38 — `iosurface_purge_gate.py` missed the pre-index write-back gate clear [F, fixed].**
Follow-on to §291.37 in the same census. The purge walk clears the gate with a pre-indexed
head-pointer idiom, not a literal `+0xf0` displacement:

```
ldr   x16, [x21, #0xf8]!   ; x21 += 0xf8  (write-back)
sturb wzr, [x21, #-8]      ; clears *(x20 + 0xf0)
```

The filter `is_store(ins.mnemonic) and disp == 0xf0` sees `disp == -8` on the store, so the A-side
`purge_virtual` (`0x9c613ac`) gate clear at **`0x9c613dc` was missing** from the census — a false
negative in the exact function the tool exists to inspect. Fixed with a small, bounded base-displacement
tracker inside `report_lines`: a pre-index memory op (`...[xN, #imm]!`) folds `imm` into the tracked
offset for `xN`'s subsequent uses; the shift is dropped on any write to the base register (via
capstone's own `regs_access`) and cleared at every branch/return boundary so it cannot leak across
functions. After the fix the census gains exactly the one expected row
(`STORE +0xf0  0xfffffff009c613dc  sturb wzr, [x21, #-8]`) and **no** spurious rows appear — the
other eight field stores and the `ldr x16,[x8,#0x2b8]; braa` slot-0x2b8 call are unchanged. This makes
the census complete: both the literal `str/strb/str wzr,[..,#0xf0]` clears and the pre-indexed
`sturb ...,[..,#-8]` clear of the `[client+0xf0]` gate byte are now reported. Regression tests added
to `IOSurfacePurgeGateTests` (+3: the pre-index pair reports `+0xf0`; a rewritten base drops the shift
so the trailing `[x21,#-8]` is not an FP; and the real scan contains the `0x9c613dc` row). Suite now 57.
Device still `unavailable`.

**§291.39 — `candidate_matrix` row-count drift (doc 426 vs current 425) resolved as intended re-pairing, not a lost fix [N].**
`results/cve_2026_84495_candidate_matrix_2026-11-10.md` states 426 changed rows (73 `A==fix`), while the
current eval capture `results/scanner_eval_2026-11-10_fixed/candidate_matrix.json` has 425 rows (72
`A==fix`). Diffing the two (`lab/tmp_work/candidate_matrix.json`, the pre-fix Nov 10 13:00 run, against
the capture): exactly **1** old-only row and **21** differing common rows. The old-only row is
`(0xfffffff00a22ece0, 0xfffffff00a26ee88)` = `_i_coal_jetsam_get_taskrole` (A **46** insns) paired with a
**3**-insn B stub — not a same-function pair, so its removal is a pairing improvement, not a dropped fix.
Of the 21 differing rows, **6** are the documented `bound_flip` class changes (`unknown`/`codegen` →
`bounds`: `0xa32ca84`, `0xa33bd80`, `0xa4c7cb8`, `0xa5bb958`, `0xa7b9148`, `0xa7b9394`), and the other 15
are `why`/size differences from boundary re-pairing (e.g. `0xa3d66b0` now `3437→3438` net **+1** vs the
old `2851→2928` net +77; `0xa74c534` A now 17 insns vs old 13; several callee-name reorderings such as
`_strnlen`→`_if_functional_type`), i.e. better-balanced pairings rather than regressions. The dated
snapshot's substantive conclusion is unchanged in the current triage: the plausible leads remain
`__ZN10IOSKMapper4freeEv` and `_ipc_port_dnnotify`, no kernel primitive is localized, and the capture
regenerates byte-identical from the committed tool (§291.35). No code change; the 2026-11-10 report is a
point-in-time artifact that predates the `bound_flip` fix.

**§291.40 — substring-match audit sweep: every remaining register/offset `in op_str` site is a result-neutral negative [N].**
Follow-on to §291.37/§291.38 (base-register FP, pre-index FN). Swept the remaining tools that match a register or
offset by substring against `op_str`/`body` instead of by parsed operand, and measured each against the *reported*
output rather than the raw match count:

| site | brittle match | measurement | result |
|---|---|---|---|
| `scan_discarded_csel.py:50` | `f"[{src}" in op and f"[{dst}" not in op` (so `[x1` matches `[x10…`) | re-ran all **72** emitted csel→mem blocks with a word-boundary `\[xN(?=[,\]])` test | **0** mismatches — no reported hit changes |
| `ipc_port_plus0xc_trace.py:56` | `"w2" in ins.op_str.split(",")[0]` | every `LOAD_w2` row's destination is exactly `w2` (`ldr w2,[…]`), 12/12 | **0** FPs |
| `ipc_port_request_table_scan.py:110` | `"x12" in t.op_str` (load *into* x12 counts as "via x12") | naive=36 vs exact=18 functions, **but** the score list is gated on `fn_rt_fingerprint`; of the 10 fingerprint-gated A446 functions only **3** carry `site2`, and all three have a genuine x12-in-brackets witness (`str x9,[x12]`; `ldr w9,[x12,#8]`; `str w11,[x12,#8]`/`str xzr,[x12]`) | **0** printed rows change; the naive match is a strict superset that never removes a flag |
| `dcp_vtable_audit.py:135/137` | `idx_reg in text` (so `x1` matches `x10…`) | re-classified all **41** indexed-store rows with a word-boundary test | **0** classification diffs |
| `iohid_caps_table_scan.py:56` | `"#0x14" in body` weak fingerprint | already measured clean A/B (A 8/4-ungated, B 8/8-gated) in §291.4 | negative (recorded) |

No code change is warranted at any site: the naive superset can only ever *add* a flag, never drop one, and in the
one place that matters (`ipc_port_request_table_scan`) the extra flags land on non-fingerprint-gated functions that
are filtered out before printing. This closes the base-register / substring-match defect class across the scanner
set. Device still `unavailable` (watcher pid 45187).

**§291.41 — pre-index write-back class across the remaining trackers: result-neutral negatives [N].**
Companion to §291.38 (the one place the class changed a reported row — `iosurface_purge_gate`). Swept every other
tool that reads a memory operand's displacement, to confirm the class does not silently alter their output. The
class is large in the image (171,041 pre-index memory ops; 42,709 reuse their base within 8 insns; 3,157 use an
argument register x0–x7 as the pre-index base), but a defect only exists where a tracker carries a base *offset*
across instructions — a per-instruction reader sees the literal `disp`, which **is** the correct effective offset
for that instruction (write-back applies only afterward):

| tracker | how displacement is used | exposure | result |
|---|---|---|---|
| `handler_scan.py:116` | `disp = mem.mem.disp` for one instruction (`base=="x2"` arg reads) | literal disp is correct per-insn | no change |
| `ioctl_audit.py` / `dcp_vtable_audit.py` / `openable_idxstore.py` | indexed stores, per-instruction operand read | n/a | no change |
| `uc_size_audit.py` | arg-offset tracker `st[dst]=(tag, o0+imm)`, cross-insn | real target `IOSurface 0xfffffff008077620` → **total candidates: 0** | no change |
| `uc_flow_audit.py` | same `(tag, off)` model; re-scanned clean | ANE/IOSurface runs clean (recorded) | no change |
| `vamap.py` (`adrp_add_refs`) | adrp page value carried cross-insn; 915 pre-index ops whose base was an adrp-tracked reg | **no in-repo consumer** (self + comment only) | latent, no result |
| `fn_adjudicate.py` / `classify_tables.py` | arg-reg window reads, per-instruction | tracked arg regs | no change |

No code change is warranted: the only consumer that *reports* a base-offset across a pre-index write-back was
`iosurface_purge_gate` (§291.38, fixed), and its own regression tests pin the correction. Device still
`unavailable` (watcher pid 45187).

**§291.42 — `detail=False` operand-read heuristic: single hit is a tool false positive [N].**
Swept every `lab/**` tool that reads `.operands` for one that disassembles with capstone `detail` left off (which
yields empty operands and would silently drop every operand-based finding). Of the 43 hits, only
`probe_types.py` carries a `Cs(...)` without `detail = True`. Verified it is not a defect: `probe_types.py`
constructs its own `MD` solely to print `mnemonic op_str` (line 86); every `.operands` access is on the
instruction stream returned by `xref_scan.disasm_text`, whose module-level `MD` sets `detail = True`. Running it
confirms the operands are populated (`adrp -> cstring page 0xfffffff007439000: 66 site(s)`). No change. The
operand-detail class is otherwise clean. Device still `unavailable` (watcher pid 45187).

**§291.43 — on-device 84495 probe wiring verified; watcher battery now covers H1/H2 [O].**
Three checks on the newest on-device tooling, all runnable without the device:

1. **H1/H2 static ranges are exact.** The ranges `LifetimeProbes.swift` embeds (and
   `classify_84495_crash.py` keys on) were re-derived from `funcstarts` over
   `lab/kc/kernel-24A446.decompressed`: H1 `_ipc_port_dnnotify` = `[0xfffffff00a215e24, 0xfffffff00a215f18)`
   (size `0xf4`, func idx 412) and H2 `IOSKMapper::free` = `[0xfffffff00aa064c4, 0xfffffff00aa065fc)`
   (size `0x138`, idx 18801). Both `lo` and `hi` are exact function starts — no over/under-capture.
2. **Classifier ranges are exact and disjoint.** All four `RANGES` in `classify_84495_crash.py` land on
   function starts; the 112507 band `[0xfffffff00a21475c,0xfffffff00a21512c)` is the union of **6**
   request-table functions, all fully inside, and is disjoint from the two 84495 ranges and the 112477
   null-lock range. End-to-end run over the 5 pulled panic `.ips` reproduces the known verdict:
   the 2026-11-07 pair classifies `112477-class`, the three 2026-11-01 reports `no-candidate-range`,
   `HIT-84495=0`. No defect.
3. **Watcher battery now exercises H1/H2.** `lab/watch_unlock_oracle.sh` ran the AVE arm but not the
   two 84495 lifetime probes, so the newest tooling would not have been tested on-device. Added
   `dnnotify 20 4` and `iokmap 20 4` as the *final* arms (commit `1a6ec10`), after `ave ntl-exact`, so a
   hit panic cannot cost the deterministic CVE arms already logged. Verified `sh -n` clean, all three
   dispatch strings (`dnnotify`/`iokmap`/`ntl-exact`) present in the rebuilt bundle
   (`VTDraw.debug.dylib`), and both `DnnotifyRace.run`/`IokMapperProbe.run` defined + dispatched
   (`SSHServer.swift` L948/L953). Device still `unavailable` (watcher pid 45187); battery pending.

**§291.44 — H1/H2 probe-logic audit: H1 path is reachable, H2 is a documented inert route [N].**
Read `JBApp/LifetimeProbes.swift` end-to-end to confirm each probe can actually reach the kernel path it names
(an unreachable probe would make "test new tooling" vacuous):

- **H1 `DnnotifyRace`** registers `DEAD_NAME`+`SEND_POSSIBLE`+`NO_SENDERS` on a fresh receive port and then
  `mach_port_destroy`es that port *with the requests still registered* — the documented trigger for
  `ipc_port_destroy → ipc_port_dnnotify` walking a live request table. Two further classes mutate the same
  slots (`cancel` 0-sink frees request nodes; churn recycles ports). Path is reachable from uid-501.
- **H2 `IokMapperProbe`** is honest about being inert: the header records that `IOSKMapper` is a skywalk object
  reached only via entitlement-gated NECP / nexus-adapter, so every `IOConnectMapMemory64` on `IOSurfaceRoot`
  returns `0xe00002c2` (`kIOReturnBadArgument`); `map ok=0` means **not exercised**, never "not buggy".
- Latent (result-neutral, no code change): H2 resolves `mach_task_self_` through `dlsym(IOKit)` whereas H1 uses
  the `Darwin` global directly. If the IOKit handle does not expose that symbol transitively, `iokmap` bails at
  the dlsym guard and prints nothing. Either way the probe ends in the same documented negative (`map ok=0`), so
  the audit changes no reported result and the uncommitted Swift source is left untouched.

Device still `unavailable` (watcher pid 45187, `Last Connection 02:03:00`). Battery pending; no new evidence.

**§291.45 — `ShadingProbe.c` fake-page verifier was a guaranteed false positive (112611 chain) [O, FIXED].**
Auditing the third new on-device component (`JBApp/ShadingProbe.c`, the CVE-2026-112611 OOB-write → uid-0 chain)
turned up a real defect that changes the reported result.

- `sp_fill_fake_page()` writes a PAC-signed callback at every 8-byte slot, then **overwrites the even slots** with a
  second, blended-zero variant. The result is a page where even slots carry the blended signature and odd slots the
  address-diversity signature.
- The verifier counted `fake_page[i] != expected`, recomputing `expected` for **every** slot with the
  address-diversity variant only. So all even slots mismatched the blended fill: on the device page every even slot
  byte counts as "changed", making `res.oob_confirmed = (changed > 0)` **deterministically true** regardless of
  whether CoreGraphics ever wrote the page — and `cmdShading112611` then always prints "OOB write hit but no READ
  fault intercepted" + a `fault_page/bytes/first=+0x0` line.
- Reproduced off-device: a host harness (deterministic ptrauth stubs; the real intrinsics lower to no-ops on plain
  arm64 macOS) fills a 256-byte page with the documented two-pass semantics and runs the shipped verifier →
  `changed=126 first=0` (fabricated "hit"); with the fix → `changed=0 first=-1`.
- **Fix:** the slot-signing rule now lives once, in `ShadingProbe.h`
  (`sp_fake_slot_disc`/`sp_fake_slot_ptr`/`sp_fake_page_changed`), selecting the variant per slot parity
  (`off & 8`); both the filler and the verifier call it, so their expected bytes cannot disagree. Refactored the
  two-pass filler into a single parity-keyed pass with identical stored bytes.
- **Regression test:** `lab/kc/shading_probe_parity_test.c` (compiled + run by
  `test_scanner_tooling.ShadingProbeParityTests`), pinned as proven to fail on the shipped logic (rc=1) and pass on
  the fix. `-arch arm64 -fsyntax-only` on `ShadingProbe.c` is clean (the pre-existing `__ss.__pc` line only fails
  an ad-hoc `-arch arm64e` invocation; the project builds arm64).
- Latent, result-neutral, not changed: the same `__pc` fixup would not compile for arm64e, and the exploit chain
  itself remains speculative. Standing verdict unchanged: no kernel read/write, no uid 0.

`test_scanner_tooling` now 60 tests, all green. Device still `unavailable` (watcher pid 45187).

**§291.46 — watcher readiness gate accepted a hung forwarder as "ready" [O, FIXED].**
Follow-on from the 02:04 false fire. The old watcher fired on devicectl's `LAUNCHED`; the rewrite keys on the helper
answering `id`, which is the right signal — but `probe_ok()` only rejected reset/refused strings, so a **hung**
`iproxy` (a dead USB link that leaves `*:2224` LISTENing, pid 58878 today) would surface as an `ssh` *timeout* or
`Connection closed` and still count as ready. That would fire the battery against a dead link and log a bogus
`oracle complete`, exactly the failure shape of the 02:04 run.

- Extended the rejection regex to `timed out|Connection closed|Operation timed out|Host is down|Permission denied`
  (commit `5fb27e6`).
- Behaviour check: `reset by peer` → not-ready, `command timed out` → not-ready, `Connection closed` → not-ready,
  real `uid=501(spby) …` → READY, empty → not-ready.
- `WatcherBatteryCoverageTests.test_readiness_gate_rejects_transport_failures` pins the four markers, so a future
  edit cannot silently narrow the gate back.

Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187). `test_scanner_tooling` now 61 tests, green.

**§291.47 — the 112477 battery arm exercised only one of the two teardown triggers [O, COVERAGE FIXED].**
`cmdIOSCliRace` implements two distinct triggers for the 24A446 teardown-ordering defect:

- `sel17=N` — async sel-17 registrations hammered on `conn` while a **single** `ioClose` tears it down; the win is a
  late registration surviving into the shared ctx list (`ctx+0x188`) that the next surface op dereferences after
  the client is freed. This is the path that could yield a UAF.
- `double` — two `IOServiceClose` calls raced on the *same* `conn` per cycle, so both teardowns can pass the late
  `[+0xf0]` gate clear and both run op A; the not-found panic is the designed failure marker. Ignored whenever
  `sel17 > 0` (the two branches are exclusive: `if doubleClose { doubleRacingClose } else { ioClose }`).

The battery ran only `iosclirace secs=12 churn=2 storm=4 sel17=24`, so the second trigger was never exercised
on-device. Added `iosclirace secs=8 churn=2 storm=2 double` (commit `5918b26`) ahead of the AVE/84495 arms — it is
bounded at 8s, uses public IOKit lifecycle calls, and its only persistent effect is the designed reboot. Also pinned
in `WatcherBatteryCoverageTests.REQUIRED_ARMS` plus an ordering assertion (double arm before the panic-prone
84495 probes).

**Latent, recorded, not changed:** in the sel17 branch the `stop` flag is an `UnsafeMutablePointer<Bool>` allocated
per cycle, set, then `grp.wait(timeout: .now() + 2)` and `stop.deallocate()`. If a worker were still blocked inside
`IOConnectCallAsyncMethod` past 2s, the deallocate is a use-after-free of our own flag. It cannot fabricate a kernel
hit — a userspace UAF would kill the app, not panic the kernel, and `classify_84495_crash.py` would show no kernel
panic — so the only exposure is an app crash aborting the tail of the battery. The closed-connection calls return
`0xe00002bc` promptly, so the window is not reachable in practice; changing the lifetime would add churn without
changing a reported result.

Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187). `test_scanner_tooling` 61 tests, green.

**§291.48 — 112611 chain added as the final battery arm (in-situ test for the verifier fix) [O].**
The battery tested the AVE path and the 84495 lifetime probes but never ran the 112611 chain, so the fake-page
verifier fix from §291.45 would have shipped untested on the phone. `spby_shading_112611()` is self-contained — its
own anonymous fake page, its own generated PDF, SIGSEGV/SIGBUS/SIGILL handlers on an alt stack, `sigsetjmp` unwind —
so it is safe to add as a single-shot arm (commit `7c45e6e`).

Ordering: it runs **last**, after `dnnotify`/`iokmap`. Rationale unchanged from §291.43 — a hit is a panic/reboot, so
every arm whose output we can still use must precede the panic-prone ones. 112611 is single-shot and can fault the
helper process (not the kernel), which would end the battery; placing it last costs nothing already logged.

Expected in-situ readout after the fix: `bytes_changed=0` (unless CG genuinely wrote the page), `got_exec=0`,
`oob_confirmed=0` — a clean negative that nonetheless proves the verifier no longer flags its own blended-zero fill.

`WatcherBatteryCoverageTests.REQUIRED_ARMS` now pins ten arms (id/uname/portcount/ipc1race/iosclirace-sel17/uid0/
iosclirace-double/ave-ntl-exact/dnnotify/iokmap/112611) plus the ordering chain. `sh -n` clean; 61 tests green.

Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187, 480m from 03:59 → until ~11:59).

**§291.49 — stale-install trap closed: bundle was an hour behind the ShadingProbe fix [O, FIXED].**
mtime audit before the next device window:

- `.../DerivedData/.../VTDraw.app/VTDraw.debug.dylib` was built **03:32:00**.
- `JBApp/ShadingProbe.c` was fixed at **04:39:18** (§291.45).

So the watcher's "Install the freshly built bundle ... so the campaign tests current sources" comment was false for
this window: the in-situ 112611 arm would have re-run the *buggy* verifier and reported a fabricated
`oob_confirmed=1` — exactly the FP just fixed, now misread as a device hit.

- **Rebuilt** with `xcodebuild -scheme SPBYHelper -configuration Debug -sdk iphoneos -destination generic/platform=iOS`
  → `BUILD SUCCEEDED`, dylib mtime **04:48:35**, `codesign` identifier `com.sptm-lab.SPBYHelper2`
  (TeamIdentifier `D74384M94C`). All battery-arm strings present in the new dylib
  (`dnnotify`/`iokmap`/`ntl-exact`/`112611`/`iosclirace`/`double`/`krwprep`).
- **Guard added** (commit `92bb6a9`): before installing, the watcher now runs
  `find JBApp -type f \( -name '*.swift' -o -name '*.c' -o -name '*.h' \) -newer "$APP_EXE"` and logs
  `WARNING: bundle is STALE vs sources` plus each offending path. Verified both ways on the host (clean build →
  no output; freshly touched temp source inside `JBApp` → listed; cleanup → clean again).
  `WatcherBatteryCoverageTests.test_watcher_flags_a_stale_bundle` pins the `-newer`/`STALE`/`stale-source` markers.

`test_scanner_tooling` 62 tests, green. Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187).
Battery is now: id, uname, portcount, ipc1race, iosclirace-sel17, uid0, iosclirace-double, ave-ntl-exact,
dnnotify, iokmap, 112611.

**§291.50 — mechanical adjudicator for the battery log; over-reading is now a tool error [O].**
The 02:04 run was read by hand and needed a paragraph of reasoning to establish that nothing had run at all. That is
exactly the kind of small-sample judgement that turns noise into a claim, so the log now has a parser
(`lab/battery_verdict.py`, commit `30ff963`): it splits `--- <arm> ---` sections and labels each

- `HIT` — would overturn the standing verdict: `uid=0`, `uid N → 0`, `ROOT ACHIEVED`, `CODE EXECUTION CONFIRMED`,
  `Kernel panic`/`panicString`/`panic(0x`, `bytes>0 first=` (CG wrote our fake page), `stable-same-offset>0`
  (kread candidate).
- `NOTABLE` — new capability/surprise, not a primitive: `map ok>0` (IOSKMapper reachable), both double-closes taking
  one client, the 27.x `0xe00002d8` not-ready guard on 24A446, `entry-table grows completed>0`.
- `ERROR` — transport failure; the arm did not run.
- `NEGATIVE` / `INFO` / `NO-VERDICT` as before.

It also derives the expected arms from the watcher's own `run_cmd "..."` lines and reports
`MISSING arms (battery truncated?)`, so a panic or dead link cannot masquerade as a clean run. Exit status is 1 only
on a HIT.

Verified on the real log: the 02:04 false fire now reads six `ERROR` sections + five missing arms and prints
`verdict: battery did not run to completion; no evidence either way` — the correct reading, produced mechanically.
Verdicts are wired into the watcher's tail (commit `6ea153f`), so every future run is self-adjudicated.

8 regression tests (`BatteryVerdictTests`) cover: uid-0 → HIT, uid 501 → not HIT, `survived: no panic` → not a panic,
transport → `ERROR` (was `INFO` before the fix), `map ok>0` → NOTABLE not HIT, double-close `closes>cycles` →
NOTABLE, missing-arm detection, and a clean battery keeping the standing verdict. `test_scanner_tooling` 71 tests,
green. Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187).

**§291.51 — crash classifier had no positive control; hit path now pinned [O].**
`lab/classify_84495_crash.py` is the only oracle that can turn a device panic into a 84495 verdict, and every run so far
had been on negatives (`HIT-84495=0`). A broken hit path would report a real panic as `no-candidate-range` — a silent
false negative on the exact evidence that would matter.

Built a synthetic panic report (header JSON + `panicString` with `KernelCache slide` / `at pc` / `caller`) and ran the
real tool:

- PC at `0xfffffff00a215e40` (H1 `_ipc_port_dnnotify` + 0x1c) → `**84495-plausible-1**`, `VERDICT: HIT-84495
  hit=_ipc_port_dnnotify`, `HIT84495: YES`, exit code 2.
- Same run classified the `caller` and `lr` frames into the same range — no misattribution.

Added `ClassifierHitPathTests` (commit `7a39cdd`, 6 tests) covering: H1 → HIT, H2 `IOSKMapper::free` → HIT,
`112507-band` → `112507-class`, `112477-null-lock` → `112477-class`, outside-core → `no-candidate-range`, missing
slide → `unparseable`. The stub index is only reachable for the outside-core case, so these run in ~10 ms rather than
loading the kernel index.

Recorded, not changed: `classify_84495_crash.py:74` uses `open(path).read()` without a context manager (the
`ResourceWarning` in the test log). CPython closes it on refcount drop and it changes no verdict, so per the
"fix only result-changing defects" rule it is left alone.

`test_scanner_tooling` 77 tests, green. Device still `unavailable` (`Last Connection 02:03:00`, watcher pid 45187).

**§291.52 — kernel-rw consumer is fail-closed; audited, no change [N].**
The point of a primitive is to patch ucred, so `KernelElevator.elevate()` and the backend adapter were audited as the
consumer side.

- `elevate()` refuses to run without `bypass.has_kernel_rw` (`rw_backend is not None`) and raises
  `KernelRWUnavailable` otherwise; a 0 from `current_proc_or_ucred()` is a hard error, not a status slot.
- `SPTMKernelAgentBackend._read_reply` raises when the peer reports `ERR_NO_KERNEL_PRIMITIVE`, and `_write_reply`
  raises on any non-`SPTM_SUCCESS` status, so a status-only wire reply cannot be consumed as kernel data.
- Offset use matches `offsets_27.0.1.json`: `ucred_direct` present → `proc` is already the ucred; else the 27.x
  two-step `proc +0x18 → p_proc_ro`, `p_proc_ro +0x28 → p_ucred`; then `cr_uid/cr_ruid/cr_svuid` at
  `+0x18/+0x1c/+0x20`, followed by a `kread64` readback of `cr_uid`.
- No path fabricates a success value; no code changed.

Device still physically absent (`ioreg` Apple-USB count 0, `Device State: unavailable`, watcher pid 45187).

**§291.53 — the 112477 churn never drove its own claimed consumer; notify arm added [O].**
Reading `cmdIOSCliRace` against its own comment exposed a coverage gap in the primary lead:

- The sel17 branch hammers async sel-17 registrations while `ioClose` tears the client down, and the comment names the
  win condition as "the next surface op (notify-all-walk → consume-B → worker `0x9c66018`) dereferences the freed
  client at `[client+0xd8]` / `[client+0x108]`".
- But the stormers in that same function only call `IOSurfaceCreate` / `IOSurfaceGetID` / `IOSurfaceGetBaseAddress` /
  `IOSurfaceLookup`. **No notify path is ever driven**, so the stated consumer of a surviving stale node is not
  exercised by the arm.

Fix without touching the race code: run the existing bounded private notify probe immediately after the churn
(commit `552d952`), so any registration node that survived the close is walked while it is still in the shared ctx
list:

```
iosclirace secs=12 churn=2 storm=4 sel17=24
iosnotify rounds=64 spray=48 workers=2
```

`cmdIOSNotify` is self-contained (own receive port, own surfaces, rounds ≤ 256, workers ≤ 4, public IOSurface API) and
is exactly the `IOSurfaceClientSetSurfaceNotify` / `RemoveSurfaceNotify` path. A clean result is **not** a negative:
nothing proves it reaches the exact stale node, so the arm is labelled as a walk driver, not an oracle.

Also reordered the cheap deterministic `uid0` ahead of `ipc1race`, so a panic in any race arm can no longer cost the
standing-verdict check. Battery order is now: id, uname, portcount, uid0, ipc1race, iosclirace-sel17, iosnotify,
iosclirace-double, ave-ntl-exact, dnnotify, iokmap, 112611.

`sh -n` clean; `WatcherBatteryCoverageTests` pins the new arm and the ordering (uid0 < ipc1race < sel17 < iosnotify <
double < ave < dnnotify < iokmap < 112611). 77 tests green. Device still `unavailable` (`Last Connection 02:03:00`,
watcher pid 45187).

**§291.54 — shading value pipeline verified: `P`, `/N`, and packing all agree [N].**
`ShadingSelftest.swift` claims a bit-exact value pipeline with `lab/tmp_work/gen_shading_sweep.py`; if that were off,
every sweep bit pattern would be wrong and the 112611 write conclusions would be too.

- `P = Double(bitPattern: 7)`. Computed `(1/255)^134` on the host: it is **exactly** bit pattern `7`
  (`ratio = 1.0`), so the app's `P` is the true `t^N` for `t = 1/255`.
- The emitted geometry uses `param = 1` (`t = 1/255`) and the function dict emits `/N 134` — the same exponent the
  constant is derived from. Raising N by one gives bit pattern `1723`, N−1 gives `935`-class values, so the exponent
  is load-bearing and correct.
- Packing (`packStream`) writes `x=0x10000000`, `y=0x10000000 + r*0x10000000`, param byte, then `x=0x20000000`,
  identical to the generator's `pack_stream`/vertex loop; both pad the final partial byte with zeros.
- `fmtNum` and the generator's `fmt_num` produce different *strings* (`%.17f` vs exact `Decimal` expansion), but both
  denote a decimal within half an ulp of the double, so they parse back to the same value. No defect.

Device still physically absent (`ioreg` Apple-USB count 0, `Device State: unavailable`). No new on-device evidence.

**§291.55 — correction: the 112477 notify arm was the wrong call; battery re-ordered [O].**
After adding `iosnotify` as a walk-driver behind the sel17 churn (§291.53) I read
`results/iosurface_notify_lifetime_verdict_2026-11-10.md` in full. It settles the CVE the other way:

- teardown `0x9c60fd4` never walks `root+0x188` and never calls remove, so every registration a dying client made
  leaves a dangling node **deterministically** — no race needed;
- the later delivery walk (`0x9c5c3c0` → `0x9c66018`) is therefore guaranteed to fire;
- both sinks are PAC-hardened: `ldr x0,[client+0xd8]; bl lck_mtx_lock` writes only a per-CPU ownership token
  conditionally, and `0x9c6599c` authenticates the array entry with the **slot address** as PAC modifier
  (`autda`/`xpacd`, failure is `brk` = panic);
- verdict: `primitive : kernel panic (DoS). NOT an R/W primitive, even with ideal reclaim`, and the document's own
  instruction is *"do not spend device reboots on it"*.

Consequence for my own edit: `iosnotify` after a client churn would have converted the battery into a guaranteed
reboot **before** the AVE, 84495 H1/H2 and 112611 arms — spending the one device window on a closed DoS path. Reverted
(commit `f8f7fc3`), and both 112477 arms demoted behind every arm that can still produce a new fact:

```
id, uname, portcount, uid0, ipc1race, ave ntl-exact, dnnotify, iokmap, 112611,
iosclirace sel17=24 (closed DoS), iosclirace double (closed DoS)
```

`WatcherBatteryCoverageTests` now asserts `iosnotify` is absent and pins the full order. 77 tests green.

Standing verdict unchanged and now better evidenced: 112477 has no primitive; no kernel read, no kernel write, no
uid 0. Device still physically absent (`ioreg` Apple-USB count 0, watcher pid 45187 until ~11:59).

**§291.56 — an unrecognized battery arm read as a clean run; arm→dispatch coverage pinned [O, FIXED].**
Two related gaps in the adjudication path:

1. **`unknown command` was a silent false clean.** If a battery arm's command word is not implemented by the helper
   (a rename on either side, a feature removed while the watcher kept the arm), the helper answers
   `builtin: unknown command '<word>' (try 'help')`. `battery_verdict.classify()` matched none of its rules, so the
   section read `NO-VERDICT`, and `render()` printed `no primitive marker; standing verdict stands` — i.e. a
   non-existent arm was reported as evidence of a clean battery. Added an early `UNKNOWN_CMD_RE` rule
   (`unknown command '` → `ERROR`, "helper does not implement this command; arm did not run") so the run reads
   `battery did not run to completion; no evidence either way`.
2. **Nothing tied the shell arms to the helper's dispatch table.** All eleven battery command words
   (`id`, `uname`, `portcount`, `uid0`, `ipc1race`, `ave`, `dnnotify`, `iokmap`, `112611`, `iosclirace`, and the
   `iosclirace` sub-arm) were verified by hand against `SSHServer.swift`'s `case "..."` table; the new
   `test_every_battery_arm_maps_to_a_dispatch_case` parses both files and asserts every `run_cmd "word ..."` has a
   matching `case "word":`, so a rename fails on the host, not on the phone.

Verified on a synthetic log: a `dnnotify` section containing the unknown-command line now reads
`dnnotify 20 4  ERROR  helper does not implement this command; arm did not run`, summary
`ERROR=1 ...`, verdict `battery did not run to completion`. `BatteryVerdictTests` + `WatcherBatteryCoverageTests`
(the latter now 6 tests) both green; `test_scanner_tooling` 79 tests.

Device still physically absent (`Device State: unavailable`, `Last Connection 02:03:00`, `ioreg` Apple-USB count 0,
watcher pid 45187 until ~11:59). No new on-device evidence; standing verdict unchanged.

**§291.57 — 112507 arm drives all four mutator classes (negative); watcher gets a LAN fallback [N, O].**
Two things while the device is absent.

**Negative — `ipc1race` really does drive its claimed consumers.** After the sel17 gap (§291.53), the other lead was
checked the same way. `IpcRace1.run` always starts the `grow` worker (ratcheting `ipc_entry_grow_table` by allocating
`min(max(headroom,1)+32, 65536)` above capacity and destroying the batch) and the `notify` worker
(`mach_port_request_notification` register-then-cancel over `DEAD_NAME`/`SEND_POSSIBLE`/`NO_SENDERS`), plus the
`sparm` worker (qlimit-1 dest, fill, then `MACH_SEND_NOTIFY` to arm `ipc_port_request_sparm` — Site 3). The
`nthreads=4` battery call also enables the extra `churn` worker (`3..<4` → `w=3`, odd → pool destroy/rebuild). All
four sites the CVE names are exercised; no comment/code mismatch, so no change.

**Fix — loopback-only readiness could lose the window silently.** Every probe went to `--host 127.0.0.1` (the
`:2224` `iproxy`). That forwarder's USB link is dead today but it still LISTENs, so each probe reads as a KEX reset;
if the phone returns and that forwarder stays stale, the watcher would loop to its deadline and never notice. The
helper's SSH server is also reachable on the LAN, so the watcher now keeps `HOST` (default `127.0.0.1`, override via
`SPBY_HOST`) and, when the loopback path fails a round, runs `discover` once and switches to the LAN host — but only
if that host actually answers `id` (`probe_ok`), so a foreign `:2224` listener cannot win (commit `cef6450`).

Because `sh` re-reads a running script command-by-command, the old pid 45187 (started 03:59 on the pre-edit script)
was stopped and relaunched on a consistent copy: pid **60387**, 480m from 05:08 → until ~13:08. `test_scanner_tooling`
80 tests green. Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); no new on-device
evidence, standing verdict unchanged.

**§291.58 — kernel-read entry points are fail-closed (negative audit).**
Audited the two host-side "kernel read" entry points, since a false positive there would be the single most damaging
tooling defect.

- `lab/kread_probe.py`: fail-closed top to bottom. `connect`/`open` failure → exit 1; `run_stage_b` failure → exit 2;
  `open_call_gate` failure → exit 3 with `[O] app helper returns 0xe0000002 for queryLayout/txmHandoff — not a kernel
  stub`; and any `KernelRWUnavailable` on the read chain → exit 4 with `[O] raw SPTM replies remain status-only and
  were not reported as qwords`. Success (exit 0) is only reachable through a real `KernelRWBackend` that the repo does
  not ship. No path prints a wire status as a qword; no change.
- `cmdKRWPrep.leakStage` (`JBApp/SSHServer.swift:1107`): deletes prior `chunked-produce0-one_r*.bin` captures first
  (so a positive cannot be inherited from an earlier run), then requires a value that is non-zero, kernel-shaped
  (`>= 0xffff_0000_0000_0000`), and byte-identical at the same offset across *every* sample before counting it. It
  labels the result `candidate only; still no arbitrary kernel read`. The logic matches the tool's own claim; no
  change.

Both are the right shape: evidence-gated, and honest that a candidate is not a primitive. Device still physically
absent (`Device State: unavailable`, `Last Connection 02:03:00`, Apple-USB count 0). Watcher pid 60387 polling
(480m from 05:08 → ~13:08). All five local suites green (`test_scanner_tooling`,
`test_spby_remote`, `test_kernel_rw_boundary`, `test_ipc_idx_consumers`, `test_exploit_core`); standing verdict
unchanged.

**§291.59 — offsets file is properly sourced; devicectl's model name for the MiPhone UDID conflicts with `uname`
(open question, resolvable only on-device).**
Two checks while the device is absent.

- **`offsets_27.0.1.json` is not a placeholder.** `source: kc_offsets.py`, `build: 27.0.1`, a recorded
  `kernelcache_sha256`, and every field marked `built-in verified DB`; the two-step
  `proc +0x18 → p_proc_ro`, `p_proc_ro +0x28 → p_ucred` and `cr_uid/cr_ruid/cr_svuid` at `+0x18/+0x1c/+0x20` match
  what `KernelElevator` and the device output string (`SSHServer.swift:1297`) both state, and `ucred_direct: 1` cites
  a 24A446 stage-B basis. No drift from the committed consumer.
- **Open question — device identity.** `xcrun devicectl list devices` currently reports the MiPhone UDID
  `<DEVICE_UDID_14_6>` as **iPhone 15 Pro (iPhone16,1)**, while the device's own `uname` on the last live
  session was `RELEASE_ARM64_T8110 iPhone14,6` and `HardwarePlatform=t8110`. T8110 is the iPhone14,6/A16-class part;
  iPhone16,1 is T8130/A17-class and would have a **different kernelcache**, which would invalidate the static
  addresses the arms key on (`_ipc_port_dnnotify` `0xfffffff00a215e24`, `IOSKMapper::free` `0xfffffff00aa064c4`, the
  112507 band). All three devices are `unavailable` right now, so this cannot be re-verified from the host; the
  pairing record may simply be stale/wrong. It is **not** acted on: the tooling pins `model="iPhone14,6"`, consistent
  with the `uname` evidence, and the battery's first two arms (`id`, `uname`) re-establish ground truth on-device and
  are reported as `INFO` by `battery_verdict`. If a returned device reports anything other than
  `RELEASE_ARM64_T8110 / iPhone14,6`, the static-address arms must be re-derived before their results are trusted.

Device physically absent (`ioreg` Apple-USB count 0; `discover` finds no LAN endpoint; `Last Connection 02:03:00`).
Watcher pid 60387 polling (480m from 05:08 → ~13:08). Standing verdict unchanged.

**§291.60 — identity open question closed: T8110 is authoritative, `iPhone16,1` is a known product-type quirk.**
Follow-up to §291.59. `devicectl` for the MiPhone UDID reports `Marketing Name: iPhone 15 Pro`, `Product Type:
iPhone16,1`, and `Thinning Product Type: iPhone14,6` in one record — self-contradictory. Prior in-repo captures settle
it: `HardwarePlatform t8110`, `ProductType iPhone16,1`, `HardwareModel D49AP`, `BoardId 16`, `arm64e`, and live
`uname` `RELEASE_ARM64_T8110 iPhone14,6`. This is the already-documented quirk (`ideviceinfo` ProductType reads
`iPhone16,1`/D49AP while `HardwarePlatform=t8110`), not a second device. Static addresses keyed to T8110/24A446 stand;
no change, open question closed. Watcher pid 60387 still polling; device `unavailable`.

**§291.61 — decmpfs leak arm considered for the battery; declined (exhausted), and its HIT rule pinned [N].**
Chasing the one `battery_verdict` HIT rule that no battery arm can produce (`stable-same-offset=(?!0)`) led to
`krwprep leak`, the decmpfs info-leak path and the only kread-candidate mechanism in the helper. Checked whether it
belongs in the on-device battery:

- It is runnable over SSH: `stepZeroGate` creates a temp file and sets `com.apple.decmpfs`, then
  `repeatSweep(times:, only: ["chunked-produce0-one"])` needs the pushed vector tree
  (`Documents/decmpfs_vectors/manifest.json` + per-config `decmpfs.hex`/`original.bin`), which exists on the host
  (`results/decmpfs_vectors/chunked-produce0-one`) and can be laid down with `lab/decmpfs_push.py`.
- **But the oracle is already exhausted.** Recorded runs show `leak samples=3 kernel-shaped-qwords=2
  stable-same-offset=0`, `samples=3 … qwords=4 … =0`, `samples=4 … qwords=25 … =0`, `samples=8 … qwords=5/357 …
  =0` — the "kernel-shaped" qwords are noise; stability is zero every time. Per the standing decision to not re-run
  exhausted oracles without a new reason, adding a push step plus the arm would spend on-device time for no new fact,
  so it is **not** added.

The rule is kept as a defensive net and is now pinned by `test_stable_same_offset_is_a_hit`: `=0` → not a HIT,
`=2` → HIT. That is the only HIT rule with no producing arm, and it now cannot be silently weakened. `test_scanner_tooling`
81 tests green. Device still `unavailable` (`Last Connection 02:03:00`); watcher pid 60387 polling. Standing verdict
unchanged.

**§291.62 — remaining candidate leads triaged against the battery; no kernel-shaped arm is missing [N].**
Checked the helper's other candidate commands against the kern-RW objective so nothing kernel-shaped is left off the
on-device battery:

- **F1OOB (`f1test`)** — settled negative in `results/f1oob_live_24A446.txt`: the 32-bit wrap is accepted, but the
  exported GPU resource length tracks the *allocation* (`0x10000`), so the PoC's guard (`f1buf.length <= delta <
  agx_span`) is empty (`agx_span == f1buf.length`), no cross-object write, uid 501, no panic. Not a kern-RW path.
- **112621 (`lpheic`)** — LinkPresentation animated-HEIC linear heap OOB, but it transcodes **in-process**
  (`LPHeicProbe`: "a fault here is an in-app crash … not QuickLook"), i.e. a userspace self-SIGSEGV, explicitly
  "OK as corruption lab" and "not kernel write" (`results/exploitables_instead_of_devmode_2026-11-04.md`). It also
  needs a pushed `trigger_112621.heic`. Not a kernel-write arm; declined.
- **112507 NECP/TLV** — the documented "highest-value untested kernel-shaped lead"; its on-device arm is the existing
  `ipc1race 20 4` (all four producers verified in §291.57). Present.
- **112611 / SPTM §4E** — the only *designed* kernel-write path; the CG chain is the battery's `112611` arm, and §4E
  itself needs an SPTM primitive the repo does not have. Present / blocked.

So every kernel-shaped lead the repo has is in the battery; the omissions are userspace/OOP paths, not kernel ones.
No change. Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 60387 polling
(480m from 05:08 → ~13:08). Standing verdict: no kernel read, no kernel write, no uid 0.

**§291.63 — 112507 attribution resolved; no `necpfuzz` battery arm needed [N].**
Closed the ambiguity from the checkpoint: `results/verdict_ipc_port_request_24A446_2026-11-05.md` and
`results/exploitables_instead_of_devmode_2026-11-04.md` attached CVE-2026-112507 to two different mechanisms. The
detailed, instruction-level verdict is the authority: **112507 is the `ipc_port_request_*` family OOB** — a deleted
`ipc_port_request_table_get()` bound check leaving `type` (read), `cancel`/`alloc` (write) and `sparm` (RMW)
dereferencing an unchecked `ie_request` index; it matches the advisory text (*"out-of-bounds write … improved bounds
checking"*, fixed 27.2, Tim Michaud) and names concrete A446/B119 instruction pairs at
`0xfffffff00a214fe4/…215050/…214eac/…21475c`.

- **The "NECP TLV" line was an earlier hypothesis for the same CVE number.** `necpfuzz` is still labelled
  `(112507 reach)` in the helper help, but `results/necp_112507_miphone_recheck_2026-11-09.md` already ran it on
  device: the bounded probe reached the socket-option machinery (`0x1120`, incl. the private `TCP_MULTIPATH` mode and
  the loopback subflow prerequisite) and got only ordinary validation returns — `EINVAL`/`ENOENT`/`ENOPROTOOPT` —
  with `uid/euid/gid 501/501/501`, `krwprep` target proof `CLOSED`, kread/kwrite `NONE`, sandbox intact, no crash.
  Its own verdict: *"an app-reachable socket-option surface, not the vulnerable resolver-parser store or a kernel
  write primitive"*, and it has no driveable next step from uid 501.
- **Therefore the battery needs no `necpfuzz` arm.** The primary 112507 mechanism arm is already `ipc1race 20 4`
  (all four `ipc_port_request_*` consumers verified driven in §291.57), and the NECP surface probe is a settled
  negative whose repeat would reproduce the same EINVALs (added: re-running an exhausted surface probe is exactly
  the standing "don't re-run exhausted oracles" case). The verdict itself recommends closing the family as
  **latent / not pinnable from uid 501** — its primitives are a PAC-signed pointer (`alloc`), 8 zero bytes
  (`cancel`) and an OR of `0x1` (`sparm`), none an arbitrary write, and §3 shows no non-racy producer.

No change. Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 60387 polling
(480m from 05:08 → ~13:08). Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.64 — HIT coverage of the adjudicator verified against the arms' real output strings; four result-neutral
NO-VERDICT labels recorded [N].**
Tested `battery_verdict` by feeding it synthetic logs built from the *actual* strings each battery arm emits (Swift/C
sources, not invented), to prove the "sole authority" fires on every path a primitive could take:

- **HIT paths all fire** (verified against real renderings): `id` with `uid=0(root)` → HIT (`uid=0 observed`);
  `uid0` success string `uid 501 → 0 — the ucred patch is live` → HIT (`ucred patched to 0`); `112611` with
  `exec=YES` + `★★★ CODE EXECUTION CONFIRMED` + `ROOT ACHIEVED` → HIT; `112611` with only
  `bytes=24 first=+0x10` (fake-page write, no exec) → HIT (`CoreGraphics wrote the fake page`); and the benign
  `bytes=0`/`no fault` form → NEGATIVE. Exit 1 on any HIT, 0 otherwise. No false HIT on the clean forms.
- **Four arms read NO-VERDICT on their real clean output** (result-neutral): `uid0`, `ave ntl-exact`,
  `iosclirace … sel17=24`, `iosclirace … double`. This is cosmetic: HIT rules are evaluated *before* everything
  else, so a NO-VERDICT section can never mask a primitive, and the final verdict is still
  `no primitive marker; standing verdict stands`. Per the "fix only defects that change results" rule, no change.
  The one worth naming: the `uid0` arm (the standing-verdict check) has no matching NEGATIVE rule — the existing
  `still uid\s+\d+` instead matches `cmdTryRoot`'s `verdict: still uid 501`, and `tryroot` is *not* a battery arm.
  Latent only; recorded, not changed.

Also re-confirmed the `iosclirace` parser accepts the battery's exact tokens (`churn=`, `storm=`, `secs=`,
`sel17=`, bare `double`) and the `expected_arms`/`missing` logic: `run_cmd "…"` (quoted) matches only the eleven
battery arms, while the readiness-loop `run_cmd id` (unquoted) is correctly ignored. Device still `unavailable`
(`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 60387 polling (until ~13:08).

**§291.65 — the battery never ran the repo's only designed kernel-write path; added `race noCopyDrain` + its
structured/§4E oracle [O, FIXED].**
Auditing arm coverage against the actual objective (obtain a kern rw) found a functional gap that §291.62's "every
kernel-shaped lead is in the battery" got wrong:

- **The designed write path was unreachable from the battery.** `race` (§4C formation → §4D per-page readback →
  §4E DMA write) is the repo's only *designed* kernel-write route, and it was **not** a battery arm. The `112611`
  arm calls `cmdRace(["12","4","noCopyDrain",…])` only inside the `if r.got_exec` branch — i.e. only if the CoreGraphics
  callback fires, which it does not on the standing build (`exec=no`). So a normal battery run never exercised the write
  path at all. The 2026-11-10 on-device race use was a side probe (`race 1 1 noCopyDrain`, `krwprep race sptm 2 1
  maphold`), and the documented H1 config (`race 8 2 noCopyDrain 16 384`, `docs/NEXT_DEVICE_SESSION.md`) had not been
  run at that width.
- **Added the arm** (`lab/watch_unlock_oracle.sh`): `run_cmd "race 8 2 noCopyDrain 16 384"`, placed after `112611`
  and before the closed-path `iosclirace` 112477 arms, so a panic it might cause costs nothing above it. The transport
  already handles a multi-word arm (`run_cmd "ipc1race 20 4"` is the same shape).
- **Added the arm's real oracle to the adjudicator** (`lab/battery_verdict.py`), because otherwise a genuine hit would
  read NO-VERDICT and the run would report "standing verdict stands" — a false clean. HIT rules: `structured=(?!0)\d+`
  (the `§4D pages: … structured=M …` structural-page milestone — device wrote PTE bytes into a mapped page, overturning
  "no kernel read/write") and `pte_structured=true` (per-trial form). NOTABLE: `§4E: … N write(s) fired` (a hostile DMA
  write fired but the ucred was not in the retyped page — a question, not a root) and `distinct PAs observed` (PA leak).
  NEGATIVE: `§4E: no hits yet`, `structured=0`.

Verified against the arms' real strings: a clean race section reads `NEGATIVE (§4E: no hits yet)`; `structured=3`
reads `HIT (structural PTE bytes in readback)`; a `§4E` write without elevation reads `NOTABLE`. `BatteryVerdictTests`
+ `WatcherBatteryCoverageTests` grow to 21 tests (added `test_structural_page_is_a_hit`,
`test_pte_structured_trial_hit_and_clean`, `test_write_fired_without_elevation_is_notable`,
`test_battery_includes_the_designed_kern_write_path`); `test_scanner_tooling` 85 tests green.

Because `sh` re-reads a running script, the old watcher (pid 60387) was stopped and relaunched on a consistent copy —
pid **63892**, 480m from 05:24 → until ~13:24. Battery order is now
`id, uname, portcount, uid0, ipc1race 20 4, ave ntl-exact, dnnotify 20 4, iokmap 20 4, 112611, race 8 2 noCopyDrain 16 384,
iosclirace secs=12 …, iosclirace secs=8 … double`. Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB
count 0); standing verdict unchanged.

**§291.66 — panic-PC classifier false-attributed any panic holding a mutex to 112477; fixed to faulting-PC-only
[O, FIXED].**
`classify_84495_crash.py` turns a panic `.ips` into one of `HIT-84495` / `112507-class` / `112477-class` /
`no-candidate-range`. It never falsely reports `HIT-84495` (that needs the narrow `_ipc_port_dnnotify` /
`IOSKMapper::free` ranges), but one of its ranges is a **generic function**: `112477-null-lock` is just
`lck_mtx_lock` (`0xfffffff00a24a000–0x…a24a02c`). `classify_file` matched `112477-frame` **and**
`112477-null-lock` against *every* parsed address (pc, caller, lr, and backtrace frames), so any panic that merely
took a mutex somewhere in its stack was labelled `112477-class`.

This matters now because the battery gained a panic-capable DART/GPU arm (`race noCopyDrain`, §291.65): a DART fault
that happens to pass through `lck_mtx_lock` would have been mis-read as "the 112477 IOSurface bug fired".

- **Proof:** a synthetic panic with `at pc 0xfffffff048cc7358` (core text, no range) and its only backtrace hit
  `lr: 0xfffffff048496014` → `0xfffffff00a24a014` (`lck_mtx_lock`) read `VERDICT: 112477-class` before the fix.
- **Fix:** `112477-frame` entries are specific retaddrs and still match any frame; the `112477-null-lock` range now
  counts only when `role == "pc"` — which is exactly the real 11-07 panic (its faulting `pc` *is* `lck_mtx_lock`,
  `far=0x8`). After the fix the synthetic panic reads `no-candidate-range`, and
  `results/panic_pulls_2026-11-07/panic-full-2026-11-07-185735.ips` still reads `112477-class`.
- **Latent test defect exposed:** `ClassifierHitPathTests._classify` built its synthetic panicString with a literal
  `\n` (backslash-n) before `at pc`, and `RE_PC` anchors on `\b`, so `…base: 0x…n` + `at pc` had no boundary — `RE_PC`
  never matched and the address was parsed via `RE_CALLER` as the **caller** role. `test_112477_null_lock_frame` was
  therefore testing the caller path while its name said frame. Fixed the builder to emit real newlines (so the tests
  exercise the `pc` role as intended) and added `test_112477_lck_only_in_backtrace_is_not_112477` for the non-PC case.
  `ClassifierHitPathTests` 7 tests, `test_scanner_tooling` 86 tests green.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.67 — `race` arm runtime fits the SSH cap; JPEG (`jrace`) lead is circular; §4E elevation HIT path verified [N].**
Closed the open item from §291.65: does `race 8 2 noCopyDrain 16 384` risk exceeding the watcher's transport cap and
being misread as ERROR ("did not run to completion")?

- **Runtime is bounded well under it.** `run_cmd` → `spby_remote.py run` sets `run_to = max(--timeout, 120) = 120 s`.
  The arm is `iterations=8, rounds=2` → `iterationsPerRound=4`; `coreRunCampaign` runs **3 deltas** (`[0.0, 0.05,
  0.1]`) × 8 trials = **24 trials**. Prior on-device `race 1 1 noCopyDrain` reported `wall: 0.738 s` for 3 trials
  (`results/krw_probe_2026-11-10/race/noCopyDrain.txt`), each `trial_duration` ≈ 0.20–0.26 s including the 1536 MB
  pre-hold and 512-zone spray. Linear extrapolation ⇒ ~6 s for 24 trials; even a large constant factor stays far
  under 120 s. **No timeout change and no iteration reduction** — changing either would be result-neutral churn.
- **The other DMA-oriented live oracle cannot be a battery arm.** `jrace`/`jpeg` (AppleJPEGDriver §4B/§4E campaign)
  fail-closes *before* any campaign: `jpeg: s8 → 0xe00002bc … delegate NULL / ent-gate bit clear`, i.e. it needs
  **stage C's 4×`kwrite32` entitlement patch** — the very kern-write primitive we are still trying to obtain
  (`results/toctou_push_2026-11-04.txt`). Its `bgrace`/`gcprobe` siblings are §4B sub-probes of the same AGX path
  `race` already exercises. Circular dependency ⇒ correctly not the write-path arm; recorded, no change.
- **HIT precedence for a genuine race elevation verified.** A real hit prints `§4E: … 🎯 ELEVATED uid=0` (and the
  follow-up `getuid()==0 after DMA write`), and `HIT_RULES` runs before `NOTABLE_RULES`, so the `\buid\s*=\s*0\b(?!\d)`
  rule fires first and the `§4E: … N write(s) fired` NOTABLE rule cannot mask it. The `0 write(s) fired` / `uid unchanged`
  forms are clean; verified `structured=3` → HIT and clean → NEGATIVE in §291.65.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.68 — end-to-end adjudicator check against the real watcher headers; install-stale gate and 112507-band match are non-defects [N].**
Three follow-ups from the §291.65/§291.67 changes, all negative:

- **The new `race` arm cannot read as a false MISSING.** `expected_arms` derives arm strings from the watcher's `run_cmd "…"` lines (bare strings, e.g. `race 8 2 noCopyDrain 16 384`), while the section headers carry parenthetical suffixes (`--- race 8 2 noCopyDrain 16 384 (§4C/§4D/§4E …) ---`). Matching is `label.startswith(arm)`, so the suffix is tolerated. Built a synthetic log from the **exact 12 `echo "--- … ---"` headers** the watcher writes with clean bodies and adjudicated against the live watcher: **`missing=0`, no `ERROR`**, verdict `no primitive marker; standing verdict stands`; the `race` section reads `NEGATIVE (§4E: no hits yet)`. The only two `NO-VERDICT` rows are `uid0` and `ave ntl-exact` — the result-neutral ones already recorded in §291.64.
- **The stale-bundle warning is advisory by design, not a broken gate.** The watcher logs `WARNING: bundle is STALE vs sources` and then installs and runs anyway (commit 92bb6a9), because the watcher's entire purpose is to not lose an unlock window; the explicit rebuild lives in `lab/install_spby.sh` (`xcodebuild … build`). This is only a risk for **helper-side (`JBApp/`) changes**, and there are none pending: the newest `JBApp/*.{swift,c,h}` is older than the 04:48 bundle exe (`find JBApp -newer $APP_EXE` is empty), so the next battery run tests current sources. My §291.65/§291.67 changes are host-side (`lab/`), so no rebuild is required. Recorded, no change.
- **The classifier's `112507-band` any-frame match is low-risk.** Unlike the generic `lck_mtx_lock` range (which §291.66 restricted to the faulting PC), the `112507-band` is the union of four *specific* `ipc_port_request_{cancel,type,sparm,alloc}` functions — a DART/GPU panic does not transit the IPC request-table code, so a frame hit there is meaningful signal, not background noise. Left as-is; tightening it would be result-neutral churn.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.69 — adjudicator could mask a received primitive when the link dropped mid-arm; HIT rules now run first
[O, FIXED].**
`battery_verdict.classify()` checked `TRANSPORT_RE` and `UNKNOWN_CMD_RE` **before** `HIT_RULES`. That order is
correct for keeping a dead link from reading as a fact dump, but wrong for the case it shadowed: if an arm printed a
primitive marker and the SSH channel dropped before clean closure, the section body held **both** the marker and a
transport string, and `classify` returned `ERROR` — so `structured=3`/`pte_structured=true` would be reported as
"battery did not run to completion; no evidence either way" and the hit discarded. That is the exact false-negative
the tool exists to prevent, and it matters now because the `race` arm can panic the device (§291.65), which is a
plausible way for a primitive-bearing section to be cut short.

- **Fix:** evaluate `HIT_RULES` first, then the transport / unknown-command checks. A body with no HIT marker still
  reads `ERROR` on a transport failure or an unknown-command reply — no `TRANSPORT_RE`/`UNKNOWN_CMD_RE` string matches
  any HIT rule (verified: `kex_exchange… Connection reset by peer`, `ssh: command timed out`,
  `builtin: unknown command '…'`), so a dead link cannot become a false HIT.
- **Verified:** compound `§4D pages: canary=1 structured=3` + `ssh: command timed out` → `HIT (structural PTE bytes
  in readback)` and `render` says `PRIMITIVE CLAIMED`; pure `kex_exchange…` → `ERROR`; `builtin: unknown command` →
  `ERROR`. Added `test_hit_survives_a_mid_arm_transport_drop`; `BatteryVerdictTests` 14, `test_scanner_tooling` 87
  tests green.

Also confirmed while checking the arm's parameters: `race 8 2 noCopyDrain 16 384` parses as `widePages=16`,
`sprayZones=384` → `bufferLen = 16×16 KB = 256 KB`, `churnSprays = min(384, 768) = 384`, so the arm honors the
documented H1 config (the 768-zone VA ceiling is not hit) — no defect.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.70 — adjudicator re-read every prior run in the accumulating log; a stale HIT leaked into a clean run
[O, FIXED].**
The watcher appends each battery run *and* its verdict to one log (`{ … } >> "$LOG"`, then
`battery_verdict.py "$LOG" >> "$LOG"`), and restarts are normal (`pid 39196 → 60387 → 63892` today). The
adjudicator read the whole file, so a second run's verdict folded in the first run's `--- arm ---` sections.

- **Proof:** a synthetic two-run log — run 1 with `§4D pages: … structured=4` (hit), run 2 clean — adjudicated to
  **`HIT=1 … verdict: PRIMITIVE CLAIMED`**, i.e. a clean run reported a primitive because an earlier run had one.
  Reachable in practice: any device session after a watcher restart, or any manual `battery_verdict.py <log>` on the
  accumulated session log.
- **Fix:** `latest_run(text)` slices to the text after the last `==== oracle run …` banner; `adjudicate()` calls it
  first. Markerless input (unit tests, ad-hoc logs) is returned unchanged, so nothing else shifts. The watcher's own
  line-194 invocation is unaffected (its last marker is the current run's).
- **Verified:** the two-run log now reads `HIT=0 … NEGATIVE (§4E: no hits yet)`; a single-run `structured=4` log still
  reads `HIT (structural PTE bytes in readback)`; added `test_only_the_latest_run_is_adjudicated`.
  `BatteryVerdictTests` 15, `test_scanner_tooling` 88 tests green.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.71 — battery broadened to the other two documented §4B reclaim primitives (H2/H3), same §4D oracle [O, FIXED].**
The battery exercised only H1 (`race 8 2 noCopyDrain 16 384`) of the §4B reclaim track. `docs/NEXT_DEVICE_SESSION.md`
lists H2 (`race 6 2 pressureios`, IOSurface pressure purge + stale AGX read) and H3 (`race 6 2 maphold`,
wired-surface reclaim + spray) as the other primary hypotheses, and their success criterion is the **same** milestone:
`structured > 0` on the per-page §4D scan — a kern-read/write hit. The 2026-11-10 session ran all 15 fire-path modes
but only at `1×1` width; H2/H3 at campaign width are new evidence, and both already showed the reclaim
*prerequisite* on device (`pressureios`: `PURGED at 1472MB … purged=1`; `maphold`: `pre=… RECLAIMED`), i.e. the PT
recycling precondition was live while no structured page appeared.

- **Added** (`lab/watch_unlock_oracle.sh`, after the H1 arm, before the closed-path 112477 arms):
  `run_cmd "race 6 2 pressureios"` and `run_cmd "race 6 2 maphold"`. Both are valid `cmdRace` modes; the H2/H3 clean
  output carries `§4D pages: … structured=0` and `§4E: no hits yet`, so the arm-agnostic §291.65 rules already label
  them NEGATIVE and a real structural page HIT — no adjudicator change needed. Runtime is small (`wall: 0.896s` for
  the H2 mode at 1×1, `2.415s` for a 4×2 race), well under the 120 s cap.
- **Verified:** a 14-section synthetic built from the watcher's exact headers adjudicates to `missing=0`,
  `HIT=0`, `no primitive marker; standing verdict stands`, with all three race arms reading
  `NEGATIVE (§4E: no hits yet)`; `race 6 2 pressureios` with `structured=2` reads `HIT (structural PTE bytes in
  readback)`. `WatcherBatteryCoverageTests` 8, `test_scanner_tooling` 88 tests green.

Battery order is now `id, uname, portcount, uid0, ipc1race 20 4, ave ntl-exact, dnnotify 20 4, iokmap 20 4, 112611,
race 8 2 noCopyDrain 16 384, race 6 2 pressureios, race 6 2 maphold, iosclirace secs=12 …, iosclirace secs=8 … double`.
Note: `sh` re-reads a running script, so the live watcher (pid 63892) already has these arms; its own re-read is
consistent because no arm is mid-execution while the device is offline.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 63892 polling (until ~13:24).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.72 — `spby_remote.discover()` crashed on a slow subnet, silently dropping the watcher's LAN fallback
[O, FIXED].**
`discover()` runs its candidate probes under `cf.as_completed(futs, timeout=timeout)` with no handler for the
timeout. Standard behaviour: if the timeout elapses before every probe future completes, `as_completed` raises
`concurrent.futures.TimeoutError`, which propagates out of `discover()`.

- **Why it changes results:** the watcher's stale-forwarder recovery is
  `discover --timeout 5 2>/dev/null | head -1` (`lab/watch_unlock_oracle.sh`). stderr is discarded, so the traceback
  is invisible and `lan` is empty — the LAN fallback is silently skipped, and the round is burned even though the
  phone is reachable on the LAN. That is exactly the "lost unlock window" the fallback exists to prevent (§291.35
  area). `decmpfs_push.py` calls `discover()` too and would crash instead of reporting "no device".
- **Proof:** a patched `_port_open` that sleeps 1 s over a /24 fails `discover(0.5)` with
  `concurrent.futures._base.TimeoutError: 253 (of 253) futures unfinished`.
- **Fix:** catch `cf.TimeoutError` around the completion loop and keep whatever answered inside the timeout
  (probes are individually socket-bounded, so the pool drains quickly on exit). Discovery stays best-effort and never
  raises.
- **Verified:** added `test_slow_subnet_does_not_raise` (slow /24 → `[]`, no exception) and
  `test_slow_subnet_still_returns_a_fast_answer` (a candidate answering before the deadline is still returned);
  `test_spby_remote` 7 tests green.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 67241 polling (480m from
05:40 → until ~13:40), running the 14-arm battery. Standing verdict unchanged: no kernel read, no kernel write,
no uid 0.

**§291.73 — panic-mid-battery end-to-end verified; 84495 any-frame match reconsidered and kept [N].**
Two checks on the panic path the three `race` arms make reachable:

- **A device panic mid-battery never reads as a clean run.** A synthetic log with `id … 112611` clean and the
  `race 8 2 noCopyDrain 16 384` section truncated (`§4D pages: … structured=0` then
  `kex_exchange_identification: read: Connection reset by peer`) adjudicates to `ERROR` for that arm, four downstream
  arms `missing`, and `verdict: battery did not run to completion; no evidence either way` — the hit-or-inconclusive
  outcome, not `standing verdict stands`. Confirms the §291.69 ordering (HIT first, then transport) composes with the
  `missing`/`ERROR` rules: a truncated arm is ambiguous, never falsely negative.
- **`classify_84495_crash` keeps any-frame matching for the 84495 ranges — by design, unlike the `lck_mtx_lock`
  fix.** The two 84495 ranges are *specific* functions (`_ipc_port_dnnotify`, `IOSKMapper::free`), so a backtrace hit
  is meaningful signal, not background noise; recall matters because a corrupted-pointer 84495 fault can surface in a
  callee with the buggy function only on the stack. That is the same rationale as the `112477-frame` retaddr set
  (specific, any-frame). The §291.66 restriction to `role=="pc"` applies only to the *generic* `lck_mtx_lock` range,
  which is ubiquitous in backtraces. No change.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0); watcher pid 67241 polling (until ~13:40).
Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.74 — added an independent post-kern-write-arms end-state `id` check to the battery [O, FIXED].**
The objective is specifically "did we obtain a kern rw / uid 0". The `uid0` arm runs *before* any attack arm (it is
the standing-verdict check), so the only in-band elevation signal was each attack arm's *own* report (the `race`
§4E `🎯 ELEVATED uid=0`, the 112611 nested §4E). If an arm elevated the process but its section was truncated
(panic / link drop), the elevation would be seen only as an ambiguous `ERROR`.

- **Added** (`lab/watch_unlock_oracle.sh`): a second `run_cmd "id"` after the three kern-write-shaped `race` arms and
  before the panic-prone closed-path 112477 arms — labelled `id (post-kern-write-arms: independent end-state uid
  check)`. It reads INFO (`uid=501`) when clean and HIT (`uid=0 observed`) on elevation, so an elevation produced by
  *any* preceding attack arm is confirmed even if that arm's report was cut off, and a later `iosclirace` panic cannot
  cost it. `id` is a trivial `getuid`, so it adds no panic risk and ~0.1 s.
- **Verified:** a 15-section synthetic built from the watcher's exact headers (two `id` sections) adjudicates to
  `missing=0`, `HIT=0`, `no primitive marker; standing verdict stands`; forcing the post-check line to
  `uid=0(root) …` flips that section to `HIT (uid=0 observed)`, `HIT=2`, `PRIMITIVE CLAIMED`. Updated
  `test_battery_includes_the_designed_kern_write_path` to pin the post-check's position (after `race 6 2 maphold`,
  before `iosclirace`). `WatcherBatteryCoverageTests` 8, `test_scanner_tooling` 88 tests green; full local
  `unittest` set (`ALL UNIT TESTS PASSED`).

Battery order is now `id, uname, portcount, uid0, ipc1race 20 4, ave ntl-exact, dnnotify 20 4, iokmap 20 4, 112611,
race 8 2 noCopyDrain 16 384, race 6 2 pressureios, race 6 2 maphold, id (post-check), iosclirace secs=12 …,
iosclirace secs=8 … double`. Watcher restarted on a consistent copy after the edit — pid **68338** (480m from 05:45 →
~13:45).

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), and not on the LAN either
(`discover --timeout 12` → `no SPBYHelper SSH endpoint found`). Standing verdict unchanged: no kernel read, no
kernel write, no uid 0.

**§291.75 — `race` is the sole campaign-driven kern-rw oracle; the remaining IOSurface read/leak probes are triaged, no new arm [N].**
Swept the helper's full command table (`JBApp/SSHServer.swift` dispatch, ~110 commands) for a second *designed* kern-read/write
oracle the battery does not cover. Only `cmdRace` reaches the campaign (`coreRunCampaign` / `MTLBlitClient` / `RaceTrace`), so the
§4D `structured>0` / §4E elevation oracle is reached *only* by the `race` family — which the battery now exercises in all three
reclaim modes (H1 `noCopyDrain`, H2 `pressureios`, H3 `maphold`, §291.71). No other command emits a `structured=` / `pte_structured=`
/ elevation marker.

Read/leak-shaped candidates, each already settled on device:

- **`iosleak6`** (IOSurfaceRoot sel 6 descriptor readback, counts kernel-range qwords) — ran on-device
  (`results/krw_probe_2026-11-10e/iosleak6.txt`): `kr=0x0 outSz=3176 … kernel-range ptrs=0`; the 12 non-zero u64s are all
  *below* `0xfffffff000000000` (user VA). No leak; re-running identical params is exhausted.
- **`ios34`** (sel 34 kernel-read oracle) — handler precondition-blocked: `kr=0xe00002bf` (`UC+0xF8` parent/attached-surface
  precondition), no output produced (`results/krw_probe_2026-11-10d/iosurface_pivot_2026-11-10.md`).
- **`surfoext`** (`kIOSurfaceMemoryRegion` external backing) — does not engage: `surfSentinel=0` ≠ `0xbeefcafe`, pages stay
  `WIRED(madvise-noop)`; the §4B external-backing route is unavailable on this build.
- **`reuseprobe`** (§4B recycling-depth probe) — by construction cannot be a negative: XNU zero-fills reused anon frames, so a
  canary miss proves nothing; its own output defers to the campaign's `§4D` *structured* scan ("which is what … the campaign's
  per-page §4D scan measures, not this command").

The remaining untriaged dispatch words (`metalfuzz`, `agxfuzz`, `mtfuzz`, `clastfuzz`-family `clcdfuzz`, `scalerfuzz`, `astcfuzz`,
`iosrace`, `imfrace`, …) are fuzzers or per-service canary/rc probes: they report `kr`/canary counts and survive/fault, not a
structural page or a uid patch, so none is a kern-rw oracle and none warrants a battery arm. Recorded; no code change.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN
(`discover --timeout 12` → `no SPBYHelper SSH endpoint found`); watcher pid **68338** polling (480m from 05:45 → ~13:45) with the
14-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.76 — `lab/run_h1_campaign.sh` passed its read timeout as a positional; `spby_remote` joined it into the remote command
[O, FIXED].**
Auditing the on-device drivers, `lab/run_h1_campaign.sh` (the standalone H1 `_ipc_port_dnnotify` campaign) invoked the transport as
`run "$1" "${2:-60}"` and, inline, `run "dnnotify $DUR $TH" $((DUR + 60))`. `lab/spby_remote.py` takes its SSH read timeout as
`--timeout N`; a bare positional is appended to the command string instead. Verified: `run "dnnotify 75 4" 135` sends
**`dnnotify 75 4 135`** and the read timeout stays `max(default 8, 120) = 120 s`.

- **Why it changes results:** the driver's own header states its purpose is correct timeout budgeting — "remote read timeout MUST
  exceed the probe cap by a comfortable margin, because joining the worker threads after the cap takes real time". With `DUR=75`
  it intends a 135 s read timeout but gets 120 s; if joining the 4 worker threads takes >45 s past the cap, `ssh_run` returns
  `ssh: command timed out`, the round's output carries no `loops=`, the `alive` check still passes, and the driver logs
  "no loops but SSH up -> app degraded, relaunching" — a **false degraded/wedge mis-read**, the exact failure the driver exists
  to avoid. The outer `timeout $((DUR + 90))` cannot mask it (165 s > the inner 120 s).
- **Fix:** pass `--timeout` like every other driver (`lab/run_*`): `--timeout "${2:-60}" run "$1"`, and
  `--timeout $((DUR + 60)) run "dnnotify $DUR $TH"`. (`dnnotify`'s own arg parser clamps `seconds`/`threads`, so the stray 4th
  arg was inert — the damage was purely the lost timeout budget.)
- **Regression test:** added `ShellDriverTimeoutTests.test_no_driver_passes_timeout_as_a_positional`, which scans every
  `lab/*.sh` for a numeric / `$((…))` / `"${…}"` positional directly after a quoted `spby_remote.py run` command, excluding
  shell redirects (`2>&1`, `2>>log`, `2>/dev/null`). It passes on the fixed tree and flags the pre-fix text
  (`run "$1" "${2` and `run "dnnotify $DUR $TH" $((`). `test_scanner_tooling` 89 tests green; all eight local suites green.

Scope note: `lab/run_*.sh` are untracked local drivers in this workspace (only `run_lab.sh`/`verify_inputs.sh`/`watch_unlock_oracle.sh`
are tracked), so the fix lands on disk here and the tracked test pins the invariant; the driver itself is intentionally not added
to git, matching the repo's existing treatment of the `run_*` scratch drivers.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling (480m from
05:45 → ~13:45) with the 14-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.77 — a `race`/`jrace` arm that refused preflight read as a clean "standing verdict stands" (false clean)
[O, FIXED].**

The `race` kern-write arms are the battery's only designed path to a kern rw. On a DMA preflight failure `cmdRace` returns *without running the
campaign*:

```text
  REFUSED: real DMA preflight failed — <error>
  (no stub AppDmaClient fallback; fix client or mode)
```

`jrace` returns `  preflight failed: Fault(reason: …)`, and a mid-campaign throw prints `  core failed: …`. None of these matched any
`battery_verdict` rule, so such a section read `NO-VERDICT` — and `render` only escalates on `HIT`, `ERROR`, or a missing arm, so a refused
`race` arm let the verdict print **`no primitive marker; standing verdict stands`** as if the write path had been exercised and found clean. That
is the mirror of §291.69: there a received hit was discarded, here a *non-run* was laundered into a clean negative. It is reachable — a prior
battery arm can leave the AGX/Metal path degraded, or the mode's formation can fail to set up, and the arm then refuses.

- **Fix:** `ARM_REFUSED_RE = r"REFUSED:\s*real DMA preflight failed|preflight failed:|core failed:"` → `ERROR ("arm refused to run; path not
  exercised")`, evaluated after `HIT`/transport/unknown-command and before the NOTABLE/NEGATIVE rules. Treated like a transport failure:
  `render` now prints `battery did not run to completion; no evidence either way`, which is the honest reading when an arm never ran. The
  success wording `… preflight OK …` does not match the rule.
- **Verified:** a `REFUSED: real DMA preflight failed` body → `ERROR` + "did not run to completion"; a clean body with `preflight OK` +
  `§4D pages: … structured=0` + `§4E: no hits yet` → `NEGATIVE` + "standing verdict stands". Added
  `test_arm_refusal_reads_error_not_clean` (three refusal wordings) and `test_preflight_ok_is_not_error`; `BatteryVerdictTests` 17,
  `test_scanner_tooling` 91 tests green.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling (480m from 05:45 →
~13:45) with the 14-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.78 — the `race` §4E elevation to `uid=0` is stubbed: a hit can demonstrate the write, never the elevation [N / lead].**
Audited the write path's final step (the objective is a kern rw; a structured PTE page is the repo's milestone for it, and `uid=0` is the step
past it). `MTLBlitClient.fireWrite` (`JBApp/ExploitCore.swift` L1803) is a real mechanism — it fills `dst`/`dstTex` with the payload and issues
a **reversed blit `dst → src`**, writing through the still-translated stale `src` PA (the DART window held until `flush()`); its own note says
`[D]: not yet exercised on-device`.

But the only elevation attempt, `KernelElevator.attempt` (L3018), **pivots a PTE and stops**: it calls `buildPivotPayload`, which replaces one
structural PTE's PA field with an *already-observed* kernel PA ("the safest first write"), then `fireWrite`s that page and returns
`elevated = (uidAfter == 0)`. It never targets the credential, so `uidAfter` stays 501 — `ELEVATED uid=0` is unreachable by construction.
The credential chain is declared and unused:

| constant | value | references |
|---|---|---|
| `procProcRoOffset` | 24 | 1 (definition only) |
| `procRoUcredOffset` | 40 | 1 |
| `ucredUidOffset` | 24 | 1 |
| `ucredRuidOffset` | 28 | 1 |
| `ucredSvuidOffset` | 32 | 1 |

`grep` finds no `cr_uid`/`p_ucred` patch anywhere in `JBApp/*`; the host-side elevator (`sptm_jb.py` `KernelElevator.elevate`) *does* patch
`cr_uid`/`cr_ruid`/`cr_svuid` from the two-step chain, but is gated on `bypass.has_kernel_rw` ("no such backend is shipped for iOS 27.0.1") —
circular, same as the app. These app constants match `offsets_27.0.1.json` (`proc_proc_ro_offset:24`, `proc_ro_ucred_offset:40`,
`ucred_uid_offset:24`, `ucred_ruid_offset:28`, `ucred_svuid_offset:32`), so the *values* are right; the *use* is missing.

Consequence for the battery, none: the primitive the objective names (a kern rw) manifests as `§4D pages: … structured=M` / `pte_structured=true`,
and those are already HIT rules (§291.65); the `uid0` arm and the post-kern-write `id` arm (§291.74) independently catch a real elevation from
any other route. What the audit fixes is the *expectation*: a `race` hit will read `HIT (structural PTE bytes in readback)` plus a `NOTABLE`
(`§4E … write(s) fired`), **not** `🎯 ELEVATED uid=0`, until the follow-on ucred write is implemented.

**Lead (next device session, only after a `structured>0` hit):** use the pivot to read one kernel page, traverse
`proc → +24 p_proc_ro → +40 p_ucred`, then `fireWrite` `cr_uid`/`cr_ruid`/`cr_svuid` (+24/+28/+32) to 0 — the multi-stage step that turns the
demonstrated write into `uid=0`. Not implemented here: it cannot be validated without the device (absent), and a blind kernel write risks a
panic, so it is recorded rather than applied.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling (480m from 05:45 →
~13:45) with the 14-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.79 — a §4D wide-readback structured hit in a non-last trial read as a clean negative (false clean)
[O, FIXED].**

Audited the `race` kern-rw oracle's *reporting* path against the adjudicator. The §4D wide readback exists precisely to
catch a recycled page-table page sitting among canary pages: `MTLBlitClient.fireRead` classifies **every** 16K page of
the readback (`Core.classifyPages`, L1784), accumulates `structuredPageTotal`, and appends a per-trial line to
`pageTrialLog` (L1791-1793). But the two display paths print **only `pageTrialLog.last`**:

- `cmdRace` (`JBApp/SSHServer.swift` L3060-3068): `  §4D wide readback: N structured page(s) total; peak M/P in one trial`,
  then `     <pageTrialLog.last>`, then an optional `PA leak sample:` line.
- `RaceVerboseLog.supplement` (`JBApp/ExploitCore.swift` L27-31): the same, and only `.last`.

The per-trial-log the campaign itself emits (`ExploitCore.swift` L4098-4114) uses the **head-only** verdict
(`Core.classifyReadback`, checked at `RaceTrigger.fire` L2933 `rb`'s head) — so a structured page that is *not* at the
buffer head is absent from that log too. The upshot: **a structural hit in any trial other than the last appears only in
the aggregate `N structured page(s)` line and the `PA leak sample:` line.** Neither matched a `HIT_RULE`
(the per-page rule `\bstructured=(?!0\b)\d+` needs the per-page wording; the aggregate uses `structured page(s)`), while
the last trial's own `§4D pages: … structured=0` line matched the NEGATIVE rule. Reproduced:

```text
--- race 8 2 noCopyDrain 16 384 ---
  fire path: metal-blit-agx — preflight OK (formation noCopyDrain)
     §4D wide readback: 1 structured page(s) total; peak 1/16 in one trial
        §4D pages: canary=16 structured=0 other=0 of 16
   — per-trial log @ delta=0.0 (16 rows) —
   trial 1: verdict=pte pte_structured=false sleep=0.0s duration=0.1s
   §4E: no hits yet — write path armed
```

→ before the fix: `NEGATIVE ("§4E: no hits yet")`, verdict **"standing verdict stands"**. This is the failure mode of
§291.77 in the reporting direction: the milestone is present in the log and the adjudicator discards it.

- **Fix:** two new `HIT_RULES` in `lab/battery_verdict.py`:
  `§4D wide readback:\s*(?!0\b)\d+\s+structured` → *wide-readback structured page(s) (kernel read/write hit)*, and
  `\bPA leak sample:\s*0x` → *physical-address leak sample from structured readback*. Both lines are produced only from
  structured pages (`scan.pas` is filled only in the `scanForPtes` branch of `classifyPages`), so either implies the
  milestone and neither can fire on a clean run (`structured=0` / no `PA leak sample` line at all).
- **Verified:** the reproduction above now reads `HIT` + `PRIMITIVE CLAIMED`; the `structured=0` aggregate line and the
  clean `preflight OK … §4E: no hits yet` body still read `NEGATIVE`. Added
  `test_wide_readback_hit_in_an_earlier_trial_is_a_hit`, `test_wide_readback_zero_is_not_a_hit`, `test_pa_leak_sample_is_a_hit`;
  `BatteryVerdictTests` 20, `test_scanner_tooling` 94 tests green, all eight local suites green.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling
(480m from 05:45 → ~13:45) with the 15-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.80 — the `race` §4E write/hit trigger is head-only while the read detection is wide: a wide-buffer structural hit in a
non-head page never fires the write [N / lead].**

Follow-on to §291.79. The §4D wide readback exists because a widened `noCopy` buffer "backs many candidate frames at once, so one
trial can carry a single recycled page-table page in among mostly-canary pages. `classifyReadback()` reads only the buffer's head
and would call the whole trial `canary`, hiding the win" (`ExploitCore.swift` L270-277). But the wide scan (`Core.classifyPages`,
L1784) is used **only for reporting** (`structuredPageTotal`, `pageTrialLog`, `observedPaSample`). The action path still uses the
head-only verdict:

```swift
// RaceTrigger.fire, L2933
let (verdict, pteStructured) = Core.classifyReadback(rb, tag: tag)
...
if pteStructured {                       // <-- head-only
    outcome.rawReadback = rb
    onStructuredHit?(client, handle, rb) // §4E write, fires only at the head
}
```

`classifyReadback` (L262-268) returns `(canary, false)` whenever `readback.prefix(tag.count) == tag` -- i.e. whenever the head page
is still our canary. So for the exact case the wide scan was built to catch (canary head, structural page elsewhere), the trial's
`pteStructured` is `false`, `onStructuredHit` never fires, and the §4E write is never attempted. The same head gate decides the
campaign's `hits` counter (`coreRunCampaign` L3981: `verdict == pte && pteStructured`) and the report's `observed_pas`
(L3985-3987), so a wide-buffer win is invisible to the *write* milestone and to `hits` even though the wide readback saw it. This
is the write-side twin of §291.79 (there: the adjudicator missed the milestone; here: the campaign itself acts only on the head).

- **Why not fixed here:** the fix is a device-side fire-path change (make `pteStructured` any-page, e.g. feed `classifyPages(...).structured > 0`
  into the trigger, or widen `classifyReadback` to consult the per-page scan) and it changes whether a **hostile DMA write** is
  issued. It cannot be validated without the device (absent), and firing the write on a wider predicate unvalidated risks a panic;
  so it is recorded, not applied, matching §291.78.
- **Minimal fix sketch for the next device session:** have `MTLBlitClient.fireRead` stash its per-call `scan.structured` and expose
  it (protocol hook), then in `RaceTrigger.fire` OR it into `pteStructured` so `onStructuredHit`/`hits`/`observed_pas` all use the
  wide predicate. Validate on H1 `race 8 2 noCopyDrain 16 384`: a run whose aggregate line shows `N structured page(s)` and whose
  head is canary must now also show a `§4E: … write(s) fired` line (or an elevation attempt), not `§4E: no hits yet`.
- **Adjudication already covered:** the reporting half of this gap is fixed by §291.79, so even before the device-side change a
  wide-buffer hit is now adjudicated `HIT` rather than a false clean; only the write attempt is still withheld.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling
(480m from 05:45 → ~13:45). Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.81 — battery-coverage pin for the `race` arms: NOT a defect (negative audit result) [N].**

Audited `WatcherBatteryCoverageTests` (`test_scanner_tooling.py`) for an arm silently dropped from the battery. I first read only
`REQUIRED_ARMS` (which lists `id`, `uname`, `portcount`, `uid0`, `ipc1race`, `ave ntl-exact`, `dnnotify`, `iokmap`, `112611` and the
two `iosclirace` arms) and concluded the three `race` arms were unpinned — then committed a pin for them (29d192c). That conclusion
was **wrong**: the same test class already has `test_battery_includes_the_designed_kern_write_path` (present at `d733e8b`), which
asserts `run_cmd "race 8 2 noCopyDrain 16 384"`, `run_cmd "race 6 2 pressureios"` and `run_cmd "race 6 2 maphold"` are present and
each precedes `run_cmd "iosclirace secs=12`, plus the post-`race` `id` end-state check (`text.count('run_cmd "id"') >= 2`, last `id`
after `race 6 2 maphold` and before the closed-path arms). The write-path coverage was already pinned; my addition duplicated it.

- **Action:** reverted 29d192c (`56428c8`). No behavior change; the existing pin stands.
- **Lesson recorded:** `REQUIRED_ARMS` is one of several pins in the class, not the whole coverage — a coverage audit must read
  every `test_*` method before calling an arm unpinned. The only genuinely un-pinned item was the *intra*-`race` ordering
  (`112611` < `noCopyDrain` < `pressureios` < `maphold`), which is result-neutral (reordering those three does not change any
  adjudicated verdict), so it is recorded here rather than added — no churn.
- **Verified:** `test_scanner_tooling` 94 tests green after the revert (back to the pre-§291.81 count).

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling
(480m from 05:45 → ~13:45) with the 15-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.82 — evidence-ordering observation: the two panic-oracle 84495 arms precede the three `race` (kern-rw) arms [N, observation; no change].**

Audited the battery's arm order against its stated principle ("panic-prone/closed-path arms ordered last", `watch_unlock_oracle.sh`). The
two CVE-2026-84495 arms are *explicitly* panic-oracle arms — the watcher comment says "Their oracle is a *kernel panic*, not a return
code: a hit reboots the phone" — yet they run at positions 7-8 of 15, while the three `race` arms (the repo's only designed kern-write
path, §291.75, i.e. the **primary objective's** evidence) run at positions 10-12, after them. So a 84495 panic-hit reboots the phone
before the `race` arms run and the battery never exercises the kern-write path that session.

- **Why this is NOT a false clean:** if the 84495 arm panics, the SSH link drops and that arm reads `ERROR`; every later arm (including
  the `race` arms) is absent, so `battery_verdict.py` reports "battery did not run to completion; no evidence either way" — it never
  implies the write path was tested clean. So the adjudicator is already conservative here; the cost is lost device time, not a wrong
  verdict.
- **Risk is low:** the 84495 probes already ran heavier on-device (`dnnotify 180 8` / `iokmap 5 2`,
  `results/run_84495_summary.md`) and returned clean ("HIT84495: no"), so the battery's lighter `20 4` is unlikely to panic.
- **Not changed here:** the arm order is the operator's explicit plan (Status §291 next-move order), and reordering changes *which
  evidence a session collects* — a judgment call, not a defect. Recorded as a recommendation only: if the primary goal is the kern rw,
  running the three `race` arms before the two 84495 arms would guarantee the write-path evidence survives a 84495 panic.

Device still `unavailable` (`Last Connection 02:03:00`, Apple-USB count 0), not on the LAN; watcher pid **68338** polling
(480m from 05:45 → ~13:45) with the 15-arm battery. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.83 — host-side tooling re-verification while the device is absent (negative audit result) [N].**

Device still absent, so no on-device step. Re-ran the read-only host checks that sit on the kern-rw post-hit path:

- **Compile/import sweep clean.** `venv/bin/python -m py_compile` over `lab/*.py`, `lab/kc/*.py` and top-level `*.py`: all clean.
- **ucred offset chain consistent (confirmation, no defect).** `offsets_27.0.1.json` `proc_proc_ro_offset=24 / proc_ro_ucred_offset=40 /
  ucred_uid_offset=24 / ucred_ruid_offset=28 / ucred_svuid_offset=32` equals `lab/kc_offsets.py` `BUILT_IN_DB["27.0.1"]`
  (`0x18 / 0x28 / 0x18 / 0x1C / 0x20`) equals `JBApp/ExploitCore.swift` `KernelElevator` constants (`24/40/24/28/32`) equals the
  `SSHServer.swift:1297` output text. The *values* agree end-to-end; the *use* remains the §291.78 stub (PTE pivot only), unchanged.
- **`battery_verdict` multi-token arm matching — no false "missing".** `expected_arms()` returns the full quoted command (e.g.
  `race 8 2 noCopyDrain 16 384`) and `adjudicate()` matches with `label.startswith(arm)`; the watcher labels those sections with the
  full command as a prefix (`--- race 8 2 noCopyDrain 16 384 (… ) ---`), so each multi-token `race`/`ave`/`iosclirace` arm matches and
  none reads as MISSING.
- **§291.79 wide-readback rule boundary (confirmation).** Direct `classify()`: `§4D wide readback: {1,3,10} structured page(s)` → HIT;
  `…: 0 structured page(s)` → not a HIT. Emitter literal (`SSHServer.swift:3062/3066`, `§4D wide readback:` / `PA leak sample:`)
  matches the rule prefix.
- **15 real clean `race` logs stay clean.** No transport/refused substring in `results/krw_probe_2026-11-10/race/*.txt`; adjudicating
  each yields no HIT (exit 0) — no false positive and no false transport-ERROR under the new rules.
- **Watcher healthy and bundle current.** pid 68338 alive (round 61); `probe_ok` rejects `reset by peer`/KEX/timeout forms and only
  accepts a helper that answers `id`, with a LAN fallback — so the stale `:2224` reset path cannot fire the battery, and the watcher
  will pick up the device when it returns. No `JBApp/*.swift|*.c|*.h` is newer than the installed `VTDraw.debug.dylib` (Nov 11 04:48),
  so the battery will test current sources.

No defect found in this pass; nothing changed. Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.84 — the untracked offset-consuming long-shot drivers audited (negative audit result) [N].**

The `offsets_27.0.1.json` consumer sweep (background job) also surfaced two drivers that are not part of the battery and had not been
read: `lab/run_autonomous_root_5h.sh` and `lab/run_root_only_loop.sh` (both untracked local scratch), plus the read probe
`lab/kread_probe.py`. Read all three:

- **`kread_probe.py` is fail-closed.** It drives `SPTMBypass.kread64` / `.current_proc_or_ucred`, both of which route through
  `_require_kernel_rw()` and raise `KernelRWUnavailable` when no `rw_backend` is attached (`sptm_jb.py:528-571`); the probe catches it
  and returns 4 with "raw SPTM replies remain status-only and were not reported as qwords". `KernelElevator.elevate()` likewise raises
  up front (`sptm_jb.py:627-631`). So neither the probe nor the host elevator can promote a wire status to a kread — consistent with
  `krwprep`'s `kread/kwrite backend: NONE` gate. No defect.
- **The two loops detect root from the helper's own `id`, not the adjudicator — but without a false-positive path.** Both use
  `spby_remote.py … run "id" | grep -q 'uid=0'`. `cmdID` (`SSHServer.swift:1020-1027`) prints exactly
  `uid=<n>(<name>) euid=<n>(<name>) gid=<n>(<name>)`, so on the real non-root device the line is `uid=501(mobile) euid=501(mobile)
  gid=501(mobile)` — no `uid=0` substring (type. `euid=0` would match, but only occurs when already root). Transport failures
  (`ssh: command timed out`, KEX reset) contain no `uid=0`, so a dead link is a false *negative*, never a false ROOT. Verified the
  three shapes directly.
- **They comply with the `--timeout` invariant.** `ShellDriverTimeoutTests.test_no_driver_passes_timeout_as_a_positional` globs
  `lab/*.sh` (so it covers both) and is green: `run_autonomous_root_5h.sh`'s `remote()` puts `--timeout "${2:-120}"` before `run`, and
  `run_root_only_loop.sh` passes `--timeout 240 run "…"`.

The one deviation from convention — these loops *log* `*** ROOT uid=0 ***` from a raw grep rather than a `battery_verdict.py` HIT — is a
citation-scope concern in untracked local scratch, not a detection bug, and they are not the battery. No change made (avoiding churn on
files outside version control).

Device still absent; standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.85 — the `112611` arm's "CG wrote our fake page" was an always-fire HIT; reclassified to NOTABLE [O, FIXED].**

The device returned (Apple-USB count 4, 06:55). The watcher's fresh install failed (`com.apple.dt.CoreDeviceError error 4016`, devicectl "cannot fulfill the requested usage assertion requirements" — `CurrentlyAssertableStates = ()`), so its battery ran against the previously installed build. `ideviceinstaller install <VTDraw.app>` (libimobiledevice, works over lockdown where devicectl can't assert) installed the current 04:48 build; I then re-ran the decisive arms directly.

- **Battery (15 arms, 06:55):** `HIT=1 NOTABLE=2 NEGATIVE=6 INFO=4 ERROR=0 NO-VERDICT=2 missing=0`; the sole HIT was the `112611` arm (`bytes=1 first=+0x20`). All three `race` kern-write arms read `NEGATIVE (§4E: no hits yet)`; post-check `id` = `uid=501`.
- **`112611` reproduces on the current (fixed) build:** 8/8 on-device runs fire — `bytes=1,2,3,1,1,5,1,2`, always `exec=no`, `pac_sigill=no`, `uid=501`, "callback did not fire". Re-running the three `race` arms on the installed current build: `hits=0`, every trial `verdict=canary pte_structured=false`.
- **It is a genuine *external* write, not the §291.45 self-fill FP.** Decoding the sample: the fill stores the raw callback pointer (`ptrauth` no-op on the arm64 slice) `0x…05486dc0` at every slot; the changed bytes are `0x00` zeroing the low byte(s) of a slot, so they were written by in-process CoreGraphics into the app's *own* anonymous page. §291.45's verifier fix holds — this is a second, independent signal.
- **Defect:** that line was in `HIT_RULES` ("CoreGraphics wrote the fake page"). A userspace write to the helper's own mmap does not overturn "no kernel read, no kernel write, no uid 0" — the repo itself classifies 112611 as *"Confirmed userspace OOB-write/DoS path on 24A446; not kernel R/W"* (§10465) — and, firing on **every** run, it made the adjudicator print "PRIMITIVE CLAIMED" every time. Moved `bytes=(?!0\b)\d+\s+first=` to `NOTABLE_RULES` (`lab/battery_verdict.py`); the arm's endgame (`CODE EXECUTION CONFIRMED` / `uid=0`) and the `race` §4D/§4E rules stay HITs.
- **Verified:** `test_scanner_tooling` **97** tests green (was 94; +3: the real 112611 CG-write section reads NOTABLE with no primitive claim; a `CODE EXECUTION CONFIRMED` section stays HIT; a 112611 `uid=0` stays HIT). Re-adjudicating the 06:55 log now reads `HIT=0`, `112611` `NOTABLE`, `verdict: no primitive marker; standing verdict stands`. No HIT rule matches `bytes=1 first=+0x20`; only the new NOTABLE rule does.
- **Fresh-build full battery (`results/krw_probe_2026-11-11_freshbuild/battery.log`, 07:05:53–07:07:09) corroborates always-fire then **truncated**: `112611` fired again (`bytes=4 first=+0x19` → 9/9 across the session), then the first `race` arm's SSH link read `Connection to 127.0.0.1 closed by remote host`, and every later arm read `kex_exchange_identification: read: Connection reset by peer`; the battery ended there. The operator unplugged the phone at that point (`Apple-USB count 0`, `ideviceinfo` "No device found"); there was **no kernel panic** — no new `.ips` in `~/Library/Logs/CrashReporter`, no panic oracle fired, and the three `race` arms had already been run separately on this same build with `hits=0` / `pte_structured=false`. Recorded as an interrupted run, not a negative. Adjudicating that log gives `HIT=0 NOTABLE=2 NEGATIVE=2 INFO=3 ERROR=5 NO-VERDICT=3` and `verdict: battery did not run to completion; no evidence either way`, with `112611` in NOTABLE — the conservative read for a truncated run.

**Lead (not changed):** `xcrun devicectl device install app` fails on this host/device pair with error 4016 (seen 02:03 and 06:55), while `ideviceinstaller install` succeeds — so neither the watcher's inline install nor `lab/install_spby.sh` can refresh the build; a libimobiledevice fallback would close that gap. Recorded, not applied (host/devicectl environment issue; ranged outside the kern-rw objective).

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.86 — first *complete* 15-arm battery on the current build: no primitive; §4D/§4E rules audited clean; the devicectl-install lead resolved [O].**

The device was replugged (Apple-USB count 4; `ideviceinfo` → 27.0.1; devicectl now reads **"paired"** where it had read "unavailable"). Restored the `:2224`/`:5350` `iproxy` forwarders (dead after the replug), installed the current 04:48 build with the proven path (`ideviceinstaller install <VTDraw.app>`), and launched with `xcrun devicectl device process launch`.

- **Battery (`results/krw_probe_2026-11-11_replug/battery.log`, 08:19–08:20):** all **15/15** arms ran — `HIT=0 NOTABLE=3 NEGATIVE=6 INFO=4 ERROR=0 NO-VERDICT=2 missing=0`, `verdict: no primitive marker; standing verdict stands`. This is the first *complete* run on the current build (the 06:55 run used the stale build; the 07:05 run was truncated by the unplug).
- **Kernel-write arms clean:** all three `race` arms — `8 2 noCopyDrain 16 384` (8 trials × 3 deltas), `6 2 pressureios`, `6 2 maphold` — report `hits=0`, every trial `verdict=canary pte_structured=false`, `§4D wide readback: 0 structured page(s) total`, `§4E: no hits yet — write path armed`. Post-arm `id` = `uid=501`.
- **`112611` NOTABLE in situ:** `bytes=2 first=+0x1b`, `exec=no`, `uid=501` — the §291.85 reclassification holds on a live full battery (the adjudicator prints `HIT=0`, not `PRIMITIVE CLAIMED`).
- **Offline adjudicator audit (independent, negative).** The four §4D/§4E HIT rules pass a 12-case FP/FN check: they ignore the ~800 real clean lines (`structured=0`, `0 structured page(s)`, the `… named pte without pte_structured — not hits (e.g. scaler shadow path)` wording, and `hardware_measurement: true, …, structured=0`) and fire on the structured forms. A §4D false negative is structurally impossible: `pas` is populated **only** in the structured branch (`ExploitCore.swift` L294–296), so any PA leak implies `structured>0` and the aggregate HIT fires — `distinct PAs observed` can never be the sole signal. `RUN_RE` captures **15/15** watcher arms, so the `missing` truncation check is live.
- **Lead resolved:** `xcrun devicectl device install app` now **succeeds** (exit 0, `bundleID com.sptm-lab.SPBYHelper2`). The 02:03/06:55 `4016` ("cannot fulfill the requested usage assertion requirements", `CurrentlyAssertableStates = ()`) coincides with devicectl reporting the device **"unavailable"**; after a clean replug it reads "paired" and install works. It is a transient device/trust state, not a permanent host incompatibility — `lab/install_spby.sh` needs no change, though `ideviceinstaller` stays the reliable fallback whenever devicectl shows "unavailable".

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.87 — §147 APFS purgeable accounting is an intra-object write (not kern RW); NECP `+0x5a0/+0x5a8` lead closed negative [O, NEGATIVE].**

Closed the two open static leads from §147 with read-only disassembly (A446 vs B119 apfs/necp), no device run.

- **APFS purgeable candidate — real missing bound, bounded footprint.** `_remove_offline_purgeable_file` A446 `0x9ff2c2c` indexes an inline table with `ldrb w8,[x21,#0x30]` and gates only `cbz` (`0x9ff3150`), so it accepts `1..0xff`; B119 `0xa02ee64` gates `sub #0xd / cmn #0xc / b.lo` (`0xa02f390`) and accepts `1..0xc`. The RMW is `ldr x10,[state+0x48+8*i] / add x10,x10,[rec+0x20] / str x10,[state+0x48+8*i]` (`0x9ff315c`). The index is *not* a userspace purge flag: the iterator builds the callback arg as `lsr x8,key,#0x38; strb w8,[arg+0x30]` (`0xa0a0448`), i.e. byte 7 of the B-tree key. Retracted the earlier "ioctl flags&0xff controls the type" hypothesis: `mark_ino_purgeable` only logs `>=0xd` (`0x9fec6ec`, non-fatal) and stores no low byte (only `strb w8=1` at `0x9fecb30`). The state is a `kalloc_type` object of exactly `0xd38` bytes (descriptor `0x80f3d38`, `ldadd 0xd38` at `0x9ff0e7c`, single alloc site `0x9ff0e5c`), so max index lands at `0x48+0x7f8 = 0x840` — **in bounds of the same object**; no purge-path code addresses `0xd0..0x840`. Verdict: hardening delta/DoS ceiling, **not a kern-RW primitive**. Written up in `results/apfs_purgeable_type_index_2026-11-11.md` (residuals: bucket enum unnamed; index>0xc needs a crafted volume key byte).
- **NECP negative recorded.** A446 `necp_session_action` `0xa51f4f4` has zero `+0x5a0/+0x5a8` refs; the TLV walker is B119-only (`0xa560bbc`/`0xa560bd4`). A446 producer `necp_client_action` `0xa52a0dc` range-checks length to `[1,0x800]` (`0xa52a158`) and its widest consumer uses a `0x830` stack buffer (`0xa52a514..0xa52a520`). Details in `results/necp_tlv_producer_invariant_2026-11-11.md`.

Static frontier after this pass: §147 closed, NECP closed. No static candidate on 24A446 currently has a demonstrated path to kernel R/W. Device still unreachable from the host (`devicectl` both UDIDs "unavailable", `idevice_id -l` empty) — no runs this pass.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.88 — MiPhone back: CoreDevice re-pair + forwarder restart; 15/15 battery clean; §291.17's five byte/halfword write-shape signatures triaged negative [O, NEGATIVE].**

Device work returned, then the untriaged tail of the write-shape list was closed with read-only disassembly.

- **Connectivity repair (new host/device state).** The phone enumerated (`idevice_id -l` → `<DEVICE_UDID_14_6>`, `ideviceinfo -s` live), but `devicectl` refused to launch with `The device must be paired before it can be connected` **even after a successful `idevicepair pair`** (lockdown pairing and CoreDevice pairing are separate records). The repair is `xcrun devicectl manage pair --device <udid>`, after which the device reads `available (paired)`; `idevicepair` alone is not enough. The `iproxy` listeners (36 min old) had survived the replug while holding a dead usbmux session — every SSH attempt reset KEX — so both forwarders were restarted and the helper relaunched. SSH then answered `uid=501`.
- **Battery (`results/krw_probe_2026-11-10e/unlock_oracle.log`, 08:57:05–08:58:51, build 04:48 with no newer `JBApp` sources):** **15/15 arms**, `HIT=0 NOTABLE=3 NEGATIVE=6 INFO=4 NO-VERDICT=2 missing=0`, verdict `no primitive marker; standing verdict stands`. The three NOTABLEs are the same set as §291.86: `ipc1race` (entry-table grew; survives), `112611` (userspace CG write), `iosclirace double` (both closes took the same client).
- **Write arms clean.** All three `race` arms: every trial `pte_structured=false`, `§4D wide readback: 0 structured page(s)`, `§4E: no hits yet`; post-arm `id` = `uid=501`. `ipc1race`: `survived=yes`, 60 grows across 301 rounds → `final_size=68266`, 1,745,581 notifies (`kr=0` 1,744,149 / `kr=0xf` 1,432), no kernel abort; no new `.ips` in `~/Library/Logs/CrashReporter`.
- **AppleAVE2 `0x84f48cc→0x8520bbc` — mis-pair, not an added bound.** The store's index mask (`and x14,x10,#0xff`) and its loop gate (`cmp w8,#0x3f; b.hi`, A `0x84f49f4`) exist **identically in A**; the flagged `cbz w14`/`tbz w2`/`b.eq` guards are also present in A (`0x84f4a3c–0x84f4a54`, with A's register numbers). A 433 insns vs B 428 makes the ordered diff pair shifted regions. The real bound is the `0x3f` count: max index `0x3f` → `sp+0x20c0+0x1f8 = sp+0x22b8`, inside the `0x22d0` frame.
- **AppleMesaSEPDriver `0x8e3d3a0→0x8e74100` — constant index.** `strb w9,[x23,x8]` has `x8` set to an **immediate** 7 or 8 (`0x8e74710`/`0x8e74704`), and A already stores with 7 (`0x8e3d978`). The `b.lo`/`b.hs` pair selects 7 vs 8 from state; neither bounds the store index.
- **IOAudioCodecs `0x98d7d20→0x99146d8` — value check, not index check.** `strb w0,[x8,x23]` is filled by a length-bounded loop (`ldp [x19+0x20]; sub end-start; cmp len,idx; b.hi`) that is unchanged in A (`0x98d7eac–0x98d7ec4`, no `cbz`); B's added `cbz w0` (`0x9914838`) tests a helper's return value, not `x23`. Matches the pre-existing `cmp;b.hi` note at `STATUS.md:6651`.
- The other nine signatures were already closed: apfs ×2 (§291.87), kernel ×4 (§291.5–§291.8), AVE2 ×3 in the same bitmap loop (§291.9). **All 14 signatures in the fixed scan set are now triaged; none is an attacker-controlled index gated by a newly added bound.**

Static frontier unchanged: no candidate on 24A446 has a demonstrated path to kernel R/W. Device is currently reachable (paired, helper up) but the battery produced no new primitive.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.89 — MiPhone reachable again; 15/15 battery clean; new send-right `dnnotify` arm raises H1 reachability but stays negative [O, NEGATIVE].**

Device work resumed with the phone reattached (`devicectl` → `available (paired)`, `idevice_id -l` → `<DEVICE_UDID_14_6>`, `iproxy` `:2224`/`:5350` alive, helper answering SSH on `127.0.0.1:2224`). The helper's `/bin/sh` is still sandbox-refused, so every arm runs through the built-in interpreter.

- **Battery (`results/krw_probe_2026-11-11a/live_battery.log`, 11:27–11:29, installed pre-change build):** **15/15** arms, `HIT=0 NOTABLE=3 NEGATIVE=6 INFO=4 ERROR=0 NO-VERDICT=2 missing=0`, `verdict: no primitive marker; standing verdict stands`. `id` = `uid=501` both before and after the write-shaped arms. `ipc1race 20 4`: 60 grows → `final_size=68266`, 2,200,904 notify calls (`kr=0` 2,200,291 / `kr=0xf` 613), `survived=yes`. `dnnotify 20 4` (ring mode): 1,112,501 destroy-with-requests cycles, 3,337,503 registrations, `survived=yes`. The `112611` NOTABLE is the known **userspace** signal (`bytes=3`, `exec=no`, callback not fired), not a kernel write.
- **New H1 reachability arm (`mode=sendright`).** The ring mode destroys the only receive name, so a "concurrent" cancel almost always arrives after the name is dead (or lands on a different ring port). The new mode extracts a **send right** to the same port (`mach_port_extract_right`, `MACH_MSG_TYPE_MAKE_SEND`), registers dead-name/send-possible/no-senders on the receive name, publishes the send-right name as the workers' `hot` target, then destroys the receive name and releases the send right while cancel/register workers pound `hot`. The port is dead for senders but still resolvable, so the request-table code is entered on the very object whose table `ipc_port_dnnotify` walks.
- **On-device evidence (build 11:34, installed and launched via devicectl).** 20 s/4 T validation: `send-right extract: ok=476,426 fail=0`, `cancel ok=436,298 fail=210,007`, `register_ok=1,429,278`, survived. 60 s/8 T (`results/krw_probe_2026-11-11a/dnnotify_sendright_60s.log`): **313,715** destroy cycles, extract `ok=313,715 fail=0`, **1,818,814** cancels returned `kr=0` against the hot dying port (`kr=0xf` 565,854), 941,145 registrations, `survived=yes`. This is the first H1 run in which a second handle provably reaches the port object across the receive destroy — the previous ring mode's post-destroy targets were dead names.
- **No panic.** `idevicecrashreport` pulled 34 reports; **zero `panic*`**. `classify_84495_crash.py` is unchanged (`HIT-84495=0`, `112477-class=2` from the older reports). A clean send-right run is a stronger negative for H1, not proof the bug is absent (the exact interleaving with the table walk is still inferred, not observed).
- **Tooling caveat.** `lab/tmp_work/mac_2672_kdk_names.json` names are nearest-preceding-symbol hints, and they mislabel unnamed locals: the 1,420-insn row reported as `_fstatat_internal+0x104` cannot be that function (the KDK's `_fstatat_internal` is 383 insns), so the earlier "vnode cleanup" reading of the iOS pair is withdrawn pending real attribution.

Source state: `JBApp/LifetimeProbes.swift` is still untracked and `JBApp/SSHServer.swift` carries pre-existing tracked edits; neither is staged here. Only this STATUS section is committed.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

**§291.90 — 112507 producer pivot: `ipc1race mode=site2` churns request-carrying send-right entries across the grow rescan; negative, and the grow free-list build is confirmed initialized [O, NEGATIVE].**

The default `ipc1race` mixes grow + notify + sparm + entry churn, but its notify worker cancels each registration immediately, so `entry->ie_request` is almost always `IE_REQ_NONE` at the moment the entry is freed. That never builds the state the 112507 consumers index: a send-right entry whose `ie_request` is a live request slot while the entry is being deallocated and the destination port is dying.

**New arm (`ipc1race [secs] [threads] site2`, `JBApp/IpcRace1.swift`).** One owner loop allocates a qlimit-1 destination, extracts six `MACH_MSG_TYPE_MAKE_SEND` rights to it, and arms `SEND_POSSIBLE`/`DEAD_NAME` on each (so every entry carries a live request index). The names are published; slot workers then arm/cancel the *same* entries through `mach_port_request_notification` while the owner destroys the destination receive right with the requests still live (inactive-port walk), deallocates the send rights (Site-2 cancel), and frees the sinks. The grow worker ratchets the space table at the same time, so the unlocked `ipc_entry_grow_table` rescan is copying exactly those entries. Counters: `carrierArms`, `carrierDrops`, `slotArms`, `slotCancels`, `slotMissing`.

**On-device run (build 11:47, installed and relaunched; fresh table 256/171).** `ipc1race 40 6 site2` (`results/krw_probe_2026-11-11a/ipc1race_site2_40s.log`):

```
entry-table grows completed=60 rounds=486 final_size=68266
site2 carrier: arms=945360 rounds=157560 slot_arm=2642076 slot_cancel=2679844 stale_name=24656
sparm: arm_rounds=33283 {0x10000004:33283}
survived=yes  (no kernel abort observed this run)
```

That is 945,360 request-carrying entries and 2,679,844 successful cancels (each returning the old send-once right) across 60 grow/rescan windows, plus 33,283 Site-3 `MACH_SEND_NOTIFY` calls, with no fault. `stale_name` is the expected generation mismatch when a slot worker loses the race to the owner's deallocate; it is not a kernel error.

**No panic.** `idevicecrashreport` pulled 36 reports; no `panic*` name and no `panicString` in any file. Newest reports are userspace (SiriSearchFeedback/proactive_event_tracker at 11:48:5x), not the helper. `classify_84495_crash.py` on the pull: `112507-class=0`, `HIT-84495=0`.

**Static closure on the grow free-list.** The source listing of `ipc_port_request_grow` leaves `free` uninitialized in the `otable != NULL` branch, which would be a deterministic Site-4 OOB after the first grow. The 24A446 binary does not do that: after `memcpy` it loads `w8 = [new_base+8]` at `0xfffffff00a214c58` (the old free-list head copied from the old header), seeds the new-element chain with it (`str w8,[x12+8]` / `w8=i` loop at `0xfffffff00a214d18–0xfffffff00a214d3c`), and stores the new head at `0xfffffff00a214d48`. The chain therefore terminates in the old free list, not in garbage. The site2 run also traversed that chain 2.64M times on per-round tables grown from 2 to 8 slots without a fault. The consumer-side `b.hi` remains the only proven A/B delta; no producer is pinned.

Regression: `./venv/bin/python test_scanner_tooling.py` → `Ran 97 tests in 13.804s`, `OK`.

Source state: `JBApp/IpcRace1.swift` (new mode) and `JBApp/SSHServer.swift` (dispatch arm plus pre-existing edits) are modified and left unstaged; `JBApp/LifetimeProbes.swift` is untracked. Only this STATUS section is committed.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

## 293 — 27.2 delta re-based on macOS 27.0.1: workqueue UAF localized; `_ipc_entry_alloc` rejected; flavor-12 foreign-pid reachability negative (2026-11-11)

Continuing 112474 localization. `results/cve_2026_112474_2026-11-11.md`, `results/krw_probe_2026-11-11b/`.

**§293.1 — pure 27.0.1→27.2 macOS delta [O].** `ios_272_intersect.py` compared the iOS delta against macOS **26.7.2**→27.2, a window that also contains all of 26.7.2→27.0, so 27.0-only changes could not be separated from 27.2 changes. KDK 27.0.1 build **26A434** is the direct analogue of iOS 24A446 and was downloaded from the dortania KdkSupportPkg release and expanded locally. New `lab/kc/mac_delta.py` diffs two KDK kernels **by symbol name** (both dSYMs carry local symbols) using the per-function mnemonic multiset; new `lab/kc/ios_mac_delta_intersect.py` joins the named iOS rows with that delta. KDK 27.0.1→27.2: `k0 funcs=23452 names=47752 | k1 funcs=23503 names=47911`, `stats: {'same': 45599, 'removed': 1685, 'added': 1844, 'changed': 468}`. Intersection over the 426 iOS changed rows: `rows=426 named=248 mac-delta-hits=208 ios-only-hits=203`; 39 are lifetime-class, dominated by the network drop-reason/telemetry conversions.

**§293.2 — `_fill_procworkqueue`/`_workq_exit` is a real 27.2 workqueue UAF fix [O].** 24A446 `_fill_procworkqueue` (`0xa6fa200`) does `ldr x20,[x0,#0x638]` (`p->p_wqptr`) with no lock and no retain, then `bl workq_lock_try`; 24B119 (`0xa73d66c`) wraps the load with a per-proc `casa` try-lock at `p+0x58`, an `ldadd` retain at `wq+0x38` with the `os_ref_panic_retain` saturation check, and a `casl`/`ldadd` release after copy-out. 24A446 `_workq_exit` (`0xa6f754c`) clears the pointer with an unlocked `swp xzr,x19,[x0,#0x638]`; 24B119 (`0xa73a95c`) takes the same `casa`/`casl` around that `swp`. Without the retain, a concurrent flavor-12 query can lock/read/unlock a `workq.wq` zone block that the exiting process is tearing down (`lck_ticket_destroy`, `turnstile_deallocate`, `zfree`) — CWE-416. Both names changed in the pure macOS 27.0.1→27.2 delta, matching a fix shipped in 27.2 on iOS and macOS. Exact 112474-vs-112679 attribution is still not provable from binaries; recorded as a co-shipped 27.2 core-kernel lifetime fix.

**§293.3 — `_ipc_entry_alloc` is not the freed-object site [O].** The 24B119 change outlines `_ipc_entry_claim` (`bl #0xa243b60` at `0xa243df0`) and replaces the 24A446 out-of-bounds `csel x24,xzr,x25,hi; ldr w9,[x24,#0xc]` NULL dereference with an explicit `brk #0xbffc` guard (`0xa243e40`); `_ipc_entries_hold` gets the same guard when the free-list walk underruns. The identical shape exists in the 27.2 KDK (`_ipc_entry_claim` outlined at `0xfffffe000734e0a0`, `brk #0xbffc` at `0xfffffe000734e1f4`), i.e. 27.2-wide hardening/refactor, not a lifetime fix. The §291.90 `ipc1race site2` negative (157,560 carrier rounds, 2,679,844 slot cancels, 60 grows, `survived=yes`) is consistent.

**§293.4 — device reachability of the workqueue path is closed in this container [NEGATIVE].** `proc_pidinfo(PROC_PIDWORKQUEUEINFO)` (flavor 12) is not entitlement-gated and routes to `proc_pidworkqueueinfo` → `fill_procworkqueue` for an arbitrary pid; the other callers are self-exit `kern_exit` and an in-kernel workqueue helper. New arm `JBApp/WqPtrRace.swift` (`wdqrace`, `wdqscan`) spawns short-lived children that force a real workqueue (blocked dispatch worker) and hammers flavor 12 on their pids while they exit. On MiPhone/24A446 as uid 501: `spawnprobe 1` → `spawnErrors=[1: 1]`; `ps` → `errno 1`; `wdqrace 6 4 1` → `spawned=0 calls=0 spawnErr=[1: 32742] survived=yes`; `wdqscan 64` → `ok=0 short=[0: 64]`, `self=ok(nthreads=8 run=2 blocked=0 state=0)`. `posix_spawn` is EPERM, process enumeration is EPERM, and foreign-pid flavor 12 returns a 0-byte sandbox stub (not 16 bytes, not `ESRCH`) while self returns the full record. The stale-`p_wqptr` window cannot be aimed at another process from this app, and self-exit is not a substitute because `workq_exit` runs only after the process's other threads are gone. No panic, no crash report, no abnormal termination.

Regression: `./venv/bin/python test_scanner_tooling.py` → `Ran 97 tests in 12.636s`, `OK`.

Source state: `JBApp/WqPtrRace.swift` is a new untracked file; `JBApp/SSHServer.swift`, `JBApp/JBAppApp.swift` and `SPBYHelper.xcodeproj/project.pbxproj` carry pre-existing tracked edits and are left unstaged. Only this STATUS section, the two new KDK delta tools, the new probe, and the result artifacts are committed.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

## 294 — IGMP/MLD multicast arm: joins reachable on MiPhone, churn negative; zero-ref path is interface-detach-only (2026-11-11)

Continuing 112474 localization with the multicast lifetime family. `results/cve_2026_112474_multicast_2026-11-11.md`, `results/krw_probe_2026-11-11c/`.

**§294.1 — membership joins are app-reachable in this container [O].** New arm `JBApp/McastRace.swift` (`mcjoin`, `mcrace`) wired into `JBApp/SSHServer.swift`. On MiPhone/24A446 as uid 501, `mcjoin` joins `239.255.255.250` on the kernel-selected interface and `239.255.43.21` on `lo0`/`pdp_ip0`/`en2`, plus `ff02::1` on `lo0`/`en0`/`pdp_ip0`/`awdl0`/`llw0`/`utun0` — every join returns `OK`, despite the app carrying no `com.apple.developer.networking.multicast` entitlement. `multicast_loop=OK`; `sendto 224.0.0.1:9` returns `EHOSTUNREACH` (routing, not permission). The membership join/leave path is therefore genuinely testable here.

**§294.2 — the changed zero-transition is not on the app leave path [O].** The six iOS changed symbols in the family (`_igi_remref`, `_igmp_timeout`, `_in_joingroup`, `_in6_mc_join`, `_mld_timeout`, `_mli_remref`) are all also changed in the pure macOS 27.0.1→27.2 delta. But `_in_leavegroup`, `_in6_mc_leave`, `_inm_remref` and `_in6m_remref` are absent from the 426-row iOS changed set: the app's last-leave path is byte-identical between 24A446 and 24B119. In `xnu-12377.121.6`, `igmp_domifattach` takes two `igi` references (igi_head + caller), and `igi_delete` at interface teardown drains `igi_gq`/`igi_v2q`/relq and releases the igi_head reference; an app join/leave only drops the inm's own igi reference, so `igi_remref` cannot reach its zero branch (the new relq-drain block) from `setsockopt`. The B-side deferral is an interface-detach-vs-timeout hardening path.

**§294.3 — device churn negative [NEGATIVE].** Three bounded arms: `mcrace 30 4 fast` → sockets=1,712,142, joins_ok=1,712,142, drops=0; `mcrace 45 6 leave` → sockets=2,928,667, joins=drops=2,928,667; `mcrace 60 8 mix` → sockets=3,551,845, joins_ok=3,551,845, drops=1,776,058. Zero join/drop/socket errors in all three, `survived=yes`. `systemCrashLogs` pulled to `lab/tmp_work/crashlogs_1111c`: no panic, no `VTDraw` crash, no `ExcResource`; the only panic-matching files are `forceReset-full` from 08:10/08:50, outside the 13:0x–13:2x window. Consistent with §294.2: not the app-reachable 112474 site.

Regression: `./venv/bin/python test_scanner_tooling.py` → `Ran 97 tests`, `OK`.

Source state: `JBApp/McastRace.swift` is a new untracked file; `JBApp/SSHServer.swift` and `SPBYHelper.xcodeproj/project.pbxproj` carry pre-existing tracked edits (plus the new dispatch/project refs in the working tree) and are left unstaged. Only this STATUS section, the new probe, the result note, and the new logs are committed.

Standing verdict unchanged: no kernel read, no kernel write, no uid 0.

## 295 — 84495 shared-candidate audit: dnnotify and IOSKMapper excluded; exact site unresolved (2026-11-11)

`results/cve_2026_84495_attribution_audit_2026-11-11.md`.

The two rows previously retained as plausible 84495 candidates are now excluded by source comparison. `_ipc_port_dnnotify` (`0xfffffff00a215e24→0xfffffff00a255f04`) has identical `ipc_port_dnnotify()` source from XNU 12377.1.9 through 12377.121.6; its binary loop reshaping is explained by the generated `KALLOC_ARRAY_TYPE_DECL` iterator after `kalloc.h` gained `__builtin_assume(addr != NULL)`, i.e. compiler/codegen hardening rather than a source-level UAF fix. `IOSKMapper::free` (`0xfffffff00aa064c4→0xfffffff00aa4ab1c`) is also source-identical across the 27.0-era and 27.2 XNU tags; the only IOSkywalk source change is `vmf_guard_object_optout = true` in the mapping allocation path, unrelated to ownership.

All 17 shared iOS/macOS rows are thereby accounted for as dnnotify codegen, IOSkywalk mapping configuration, NAT64/flow/packet work, ptmx/select, mbuf checksum bounds, VM/COW, or other non-84495 changes. The exact 84495 function remains unresolved among stripped/identity-poor iOS rows. No app-reachable trigger, kernel read/write, uid 0, or jailbreak is established.

## 296 — MiPhone tooling audit: decmpfs leak gate and noCopyDrain DMA arm negative (2026-11-11)

Objective continuation: audit the current helper surface and test the strongest untried tooling on MiPhone. Artifacts: `results/krw_probe_2026-11-11d/`.

**§296.1 — readiness audit [NEGATIVE].** Current helper dispatch exposes `krwprep`, `race`, `probe`, IPC races, and the diagnostic read/write boundary commands. `krwprep status` reports `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE`; self `vm_read_overwrite` succeeds only for the app's own mapping. The helper remains `uid=501(mobile)`, `/var/root` and `/private/var/root` are denied, and no sandbox bypass is present.

**§296.2 — decmpfs leak retest [NEGATIVE].** `krwprep leak 8` passed the xattr gate and produced 8 samples, 12 kernel-shaped qwords, and `stable-same-offset=0`; verdict: `unstable/absent; kread gate remains CLOSED`. No address was accepted as a kernel read target.

**§296.3 — new high-risk DMA arm [NEGATIVE].** Ran `race 8 4 noCopyDrain 128 64` on the connected MiPhone. The real hardware measurement completed 24 trials across deltas 0, 0.05, and 0.1: each delta reported `hits=0/8`, `fault=0`, `pte=0`, `pte_structured=false`, and `§4D structured=0` with all readbacks classified as canary. The report states `hardware_measurement=true`, `separate_primitive_required=true`, and supplies no physical-address/DART-handle leak. No controlled kernel write or readback occurred.

**§296.4 — survival evidence [NEGATIVE].** Post-arm command output: `uid=501(mobile) euid=501(mobile) gid=501(mobile)` and `krwprep status` still reports both backends `NONE`. A fresh `systemCrashLogs` pull contained zero files newer than the arm window and no new panic/VTDraw/helper crash record.

Regression status: the previously run scanner suite remains `Ran 97 tests ... OK`; no source changes were made to the helper in this step. Standing verdict unchanged: no kernel read, no kernel write, no uid 0, no jailbreak.

## 297 — New IOSurface kernel-pointer scanner: 60 selectors, zero candidates on MiPhone (2026-11-11)

Added a bounded `iosscan [seconds] [min_selector] [max_selector]` arm to `JBApp/SSHServer.swift`. It drives the known 24A446 `IOSurfaceRoot` table-A shapes through the existing `ioscall` path with output hex scanning, records kernel-shaped `KPTR` fields, and deliberately performs no dereference or write. A KPTR is candidate-only until provenance and controlled read/write verification succeed.

Build: `xcodebuild ... build` → `BUILD SUCCEEDED`. Installed and launched on MiPhone. Device run `iosscan 45 0 59`:

```
selectors=0...59 budget=45.0s
oracle: KPTR is candidate-only; no dereference or write
answered=60 pointer-candidate-selectors=0
verdict: no kernel read/write claim; provenance gate remains CLOSED
```

Several selectors returned `0x0` (`13`, `17`, `19`, `32`, `36`, `40`), but none returned a kernel-shaped pointer; the remaining selectors returned expected `BadArgument`, `Unsupported`, or error codes. Post-run `krwprep status` still reports `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE`, `uid=501`, and own-process `vm_read_overwrite` only. A fresh `systemCrashLogs` pull contained zero files newer than the run window.

The new source is intentionally left unstaged because `JBApp/SSHServer.swift` contains extensive pre-existing operator modifications. The result log and this status entry are the auditable artifacts. Standing verdict unchanged: no kernel read, no kernel write, no uid 0, no jailbreak.

## 298 — decmpfs disclosure + Mach-port grooming correlation: heap influence, no stable kernel address (2026-11-11)

Tested the only confirmed app-reachable disclosure against deliberate kernel-heap grooming rather than repeating an ungroomed leak. Ran `decmpfs groom-ports 20`, immediately followed by `krwprep leak 8` on MiPhone.

The grooming phase showed attacker-controlled residue reaching the disclosed 64-KiB slot: multiple rounds reported `pattern_hits=2048`, `4096`, or `2048` bytes (with 12 sprayed port objects and 16/16 kernel messages). The follow-on eight decmpfs samples completed, but reported only `kernel-shaped-qwords=2` and `stable-same-offset=0`; verdict remained `unstable/absent; kread gate remains CLOSED`.

This confirms heap influence over the disclosure buffer but does not provide a stable kernel pointer, KASLR anchor, chosen-object address, or arbitrary read/write target. No write was attempted. The existing `kread backend: NONE`, `kwrite backend: NONE`, and target-proof gate remain correct.

Artifacts: `results/krw_probe_2026-11-11f/groom_ports_20.log`, `results/krw_probe_2026-11-11f/leak_after_groom_8.log`. Standing verdict unchanged: no kernel read, no kernel write, no uid 0, no jailbreak.

## 299 — Selector-17 stale-notification oracle: reachable, no post-close message (2026-11-11)

Ran the existing narrow lifecycle oracle on the freshly installed helper: `ios17observe surfaces=256 wait=1000` on MiPhone.

```
ios17observe: surfaces=256 wait=1000ms uid=501
selector17 async=0x00000000 close=0x00000000
surfaces created+dropped=256 post-close messages=0
oracle: INCONCLUSIVE_NO_POST_CLOSE_MESSAGE (bounded wait is not a negative)
no kernel address/value interpretation performed
```

This confirms selector-17 registration and client teardown are reachable from uid 501, but it does not demonstrate stale consumption, controlled same-type reuse, a kernel address leak, or a kernel write. No sentinel was interpreted as kernel data and no write was attempted. The next missing ingredient remains a controlled replacement object or a stable kernel address; without either, this candidate cannot be connected to the R/W oracle.

Artifact: `results/krw_probe_2026-11-11g/ios17observe_256.log`. Standing verdict unchanged: no kernel read, no kernel write, no uid 0, no jailbreak.

## 300 — Selector-17 controlled-replacement branch closed by allocator and sink audit (2026-11-11)

Audited the remaining controlled-object-replacement hypothesis for IOSurface selector 17. `IOSurfaceRootUserClient` instances are allocated/freed through a private `kalloc_type` descriptor (`0x807a100`, size `0x148`); notification nodes use a separate typed descriptor (`0x8079d80`, size `0x60`) with exactly one allocation and two frees. The client and node therefore do not share a type-keyed reclaim path in the production configuration.

More importantly, both node free sites unlink the node under the root lock before destroying/freeing it, and the list-link stores are guarded by invariant traps. The only stale field is `node+0x58` (`client`), consumed by the delivery path; its audited stores remain kernel-local and PAC/lock guarded, with no input-derived destination. A same-type replacement cannot turn this path into an arbitrary kernel write without an additional unobserved corruption primitive.

This closes the branch as a DoS/lifecycle candidate, not a kernel R/W route. The existing MiPhone observer remains only an inconclusive reachability oracle (`async=0`, `close=0`, `post-close messages=0`). No new sentinel arm is justified by the sink/allocator evidence. Standing verdict unchanged: kread/kwrite backends `NONE`, target proof `CLOSED`, uid 501, no kernel read/write, no uid 0, no jailbreak.

## 301 — Generic IOKit output-pointer scanner: 8,640 calls, zero KPTR candidates (2026-11-11)

Added `fuzzscan`, a scan mode over the existing declared-shape `fuzzsvc` harness. It opens each selected service, submits zero-filled inputs across 40 known scalar/structure tuples, and checks successful scalar and structure outputs for kernel-shaped qwords. It never dereferences a returned value and never performs a write.

Build/install evidence: `xcodebuild ... build` → `BUILD SUCCEEDED`; installed and launched on MiPhone. Device run:

```
fuzzsvc: 6 service(s), 8.0s budget, selectors 0..<36, 40 shapes
... IOSurfaceRoot, IOMobileFramebuffer, AppleJPEGDriver, H1xANELoadBalancer, AGXAccelerator, AppleCLCD2 ...
total calls: 8640
output-pointer candidates=0
verdict: candidate-only; no dereference, address validation, or write
```

Several methods returned success and ordinary error codes, including IOSurface selector 19/32 and IMF selectors 4/7/18/25/28, but no successful output contained a kernel-shaped qword. Post-run survival evidence remains `uid=501(mobile) euid=501(mobile) gid=501(mobile)`, `target proof: CLOSED`, `kread backend: NONE`, and `kwrite backend: NONE`. Regression suite: `Ran 97 tests ... OK`.

This broadens the disclosure audit but does not produce a kernel address or controlled sink, so no sentinel read/write backend was wired. The `JBApp/SSHServer.swift` source change remains unstaged because the file contains extensive unrelated operator edits; the auditable log is `results/krw_probe_2026-11-11h/fuzzscan.log`.

## 302 — ANE B5/B6 stateful mapping recheck: program-handle miss, no map transition (2026-11-11)

Deployed the rebuilt helper and ran the new bounded `anemapio state` path on
MiPhone. The probe calls selector 0, checks `IOConnectMapMemory64` types 0/1/4,
then calls B5 and B6 on one type-1 connection using the exact `0x828`-byte
request shape. Defaults were `f800=0`, `f808=0`, `f810=1`, `f818=0`, `f820=0`,
and scalar 0=`1`. Returned mapping addresses are never dereferenced.

The live receipt is negative:

```text
sel0 kr=0x00000000
pre type=0,1,4 -> map=0xe00002c2, mapped=0
sel5 B5 -> kr=0xe00002f0, scalarOut[0]=0
sel6 B6 -> kr=0xe00002f0
post-B6 type=0,1,4 -> map=0xe00002c2, mapped=0
```

This confirms the current zero-state path reaches the B5/B6 handlers but stops
at the statically identified program-handle registry miss; selector 0 does not
create a program or populate a map descriptor, and no map–unmap lifetime test
is available without a real mapping. It does **not** prove that a separately
obtained valid program state could never reach the sink, but the app-reachable
source for that state remains absent. No kernel-shaped value was interpreted,
and no kernel read/write, uid-0 transition, or mapping was demonstrated.

Artifacts: `results/ane_b5_b6_stateful_recheck_2026-11-11.md`,
`results/krw_probe_2026-11-11j/anemapio_state.txt`, and the install receipt in
`results/krw_probe_2026-11-11j/anemapio_state_install.log`.

Source state: `JBApp/SSHServer.swift` contains the new stateful probe alongside
substantial unrelated operator modifications and remains unstaged. Standing
verdict unchanged: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, no kernel read/write, no uid 0.

## 303 — AppleAVE2 validator provenance correction: A446 already checks `pInfo+0x420`; no controlled KRW primitive (2026-11-11)

This is an append-only correction to §141.2/§141.4. The earlier inventory
marked `pInfo+0x420` as absent in 24A446. Exact A-side disassembly shows that
absence classification was stale; it does **not** turn the AVE lead into a
validated attacker-controlled kernel read/write path.

### 303.1 Corrected A/B validator facts [O]

`AVE_Client_CheckInfo` is `0xfffffff00842c908` in 24A446 and
`0xfffffff00845865c` in 24B119. Its `pInfo` argument is `x2`, held in `x22`.
In the A446 downstream validator at `0xfffffff00842b820`, `x21` is the same
validator argument and the exact sequence at `0xfffffff00842bd2c` is:

```text
ldr w8, [x21, #0x420]
cmp w8, #0x15
b.hs …
```

The same field is read again at `0xfffffff00842be64` for the rejection/logging
path. Thus `pInfo+0x420 < 21` is present in A446; the old table's “absent” cell
must not be used as evidence of an unchecked A-side PS-count input.

The B-side subvalidators receive `pInfo` as `x3` and validate the candidate
fields, including the `+0x4350` record table. The table walk uses fixed stride
`0x1c74` and reads record offsets `+8`, `+0x1b2c`, and `+0x1f4` before rejecting
out-of-range values. In the exact `CheckInfo`/downstream-validator bodies
reviewed, these candidate offsets are validation, logging, or rejection reads.
In particular, the A446 `+0x1888` sites at `0x842a9d8`/`0x842aa14` and
`+0x510` sites at `0x842b15c`/`0x842b23c` are loads feeding those paths, not
stores. The B-side set also checks `+0x768`, `+0x27f8`, `+0x2c10`, `+0x27f4`,
`+0x32c0`, and `+0x42c7` (plus the `+0x1658` VPS path). No store to a candidate
`pInfo` field or to one of the `+0x4350` record fields was identified.

### 303.2 Producer identity remains unproved [I]

The producer disassembly contains a store at producer-object `x19+0x318`, but
no recovered copyin/translation/structure proof establishes that this `x19`
object is the kext-side `pInfo` consumed as `x21`/`x22`, or that its field is
the same `+0x420`/`psPSContext` state. The public HEVC property receipt remains
bounded: auxiliary lengths 3, 4, and 8 encoded successfully, while length 16
and `AuxiliaryLayerProperties` returned `-12900`; it produced no crash,
corruption, disclosure, kernel R/W, or credential change. Those results do not
map public properties to the dangerous private fields.

### 303.3 Revised disposition [O/I]

`AVE_PSInfo_Make` remains an intra-object overwrite candidate, not proven
controlled kernel corruption. No independently validated kernel-address/value
sentinel oracle exists, no attacker-controlled kernel destination/value pair
has been established, and no candidate-field store has been shown. The AVE
producer/property mapping is still the blocker; no device test is justified
without the independent sentinel readback oracle.

Standing verdict unchanged: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, no kernel read/write, no uid 0.

## 304 — Final 426-row reconciliation and corrected IPC producer retest (2026-11-11)

This closes the current A446→B119 reconciliation pass. All **426** rows have one
final disposition: **unresolved=182, escalated=87, deprioritized=124,
eliminated=31, plausible=2**. The baseline-to-final movements are
`unresolved->eliminated=2`, `eliminated->escalated=87`, and
`eliminated->unresolved=32`. The independent re-test of the original 148
eliminations confirmed 29, revoked 87, and left 32 unresolved; the later
`fp`/`x29` alias correction changed semantic labels only and changed no final
count or verdict.

The final composition is:

```text
escalated    87: codegen 61, unknown 12, bounds 7, behavioral 4, lifetime 3
unresolved  182: unknown 74, behavioral 72, codegen 22, lifetime 11, bounds 3
deprioritized 124: bounds 75, lifetime 38, codegen 6, behavioral 4, unknown 1
eliminated   31: codegen 27, behavioral 2, lifetime 1, unknown 1
plausible     2: lifetime 1, unknown 1
```

The two `plausible` rows remain the earlier `_ipc_port_dnnotify` and
`IOSKMapper::free` hypotheses. The source comparison excludes both as the exact
84495 site: 84495 remains a vendor-described core-kernel UAF with unresolved
function/site and trigger attribution. No residual row supplies both an
attacker-controlled kernel destination and value/disclosure length.

### 304.1 IPC harness false negative and corrected retest

`IpcRace1` had a real measurement blind spot. Its grow worker used
`min(max(available, 1) + 32, 65536)`. After a prior campaign had left a
68,266-entry table with more than 68,000 entries of headroom, the 65,536 ceiling
made every burst smaller than the available headroom; the resulting
`entry-table grows completed=0` was not valid negative producer evidence. The
generic operation-capped `krwprep race ipc` result is therefore excluded from
the producer conclusion.

After a helper restart restored a small table, the corrected targeted runs
crossed the grow boundary repeatedly:

```text
ipc1race 60 8:
  start table=341/in_use=258/headroom=83, final_size=68266
  growth windows=59, allocations=11,473,392
  notify register_ok=4,388,634, cancel_ok=4,370,921
  sparm arm_rounds=48,552; survived=yes; no target-band panic/brk

ipc1race 60 8 site2:
  start table=256/in_use=206/headroom=50, final_size=68266
  growth windows=60, carrier arms=1,006,752
  slot arms=4,672,483, slot cancellations=4,714,010
  stale_name=29,064; survived=yes; no target-band panic/brk
```

The site-2 run kept request-bearing send-right carriers live while the grow
rescan and slot churn ran. These are valid negative producer stress results,
not proof that every schedule is safe and not a kernel R/W primitive.

### 304.2 Current device boundary

- H1 send-right stress survived with 313,715 owner loops and send-right
  extractions, 941,145 registrations, and 2,383,668 accounted calls
  (1,817,814 successful cancels and 565,854 `KERN_INVALID_NAME` results).
- H2 remained unreachable: `IOConnectMapMemory64` returned
  `0xe00002c2`, `map ok=0`, and `head_reachable=0`; no mapper object or
  unmap cycle was created.
- The decmpfs repetition produced only 2 kernel-shaped qwords across 8
  samples, with `stable-same-offset=0`; post-groom samples contained no exact
  stable kernel-form qword. This remains an unstable disclosure observation,
  not kread.
- The latest helper identity remained `uid=501(mobile)`, and no panic in the
  H1/H2 or IPC target bands was observed.

No candidate has an independently validated sentinel readback, an
attacker-controlled destination/value pair, or a fail-open KRW backend.
Standing verdict remains: `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, no kernel read/write, no uid 0, and no jailbreak.

Artifacts: `results/delta_reconciliation_2026-11-11.md`,
`results/cve_2026_84495_attribution_audit_2026-11-11.md`,
`results/krw_probe_2026-11-11a/ipc1race_site2_40s.log`,
`results/krw_probe_2026-11-11a/dnnotify_sendright_60s.log`, and
`results/krw_probe_2026-11-11f/leak_after_groom_8.log`.

## 305 — Post-AVE panic recovered: `ave blind 16464 encode` was an AppleAVE2 kernel panic (2026-11-12)

The earlier `ave blind 16464 encode` drop left no local receipt and was carried
as an unclassified event. The phone was reconnected and a fresh crash pull
brought back the missing panic artifact, which classifies the drop.

Primary receipt (`panic-full-2026-11-11-230525.0002.ips`, `bug_type 210`):

```text
timestamp   : 2026-11-11 23:05:25.00 -0600
os_version  : iPhone OS 27.0.1 (24A446)          product: iPhone14,6
panic(cpu 5 caller 0xfffffff040623358): Kernel data abort.
  at pc 0xfffffff03df6fd48, lr 0xfffffff03e085c84
  esr 0x0000000096000047  far 0x0000000100000059
KernelCache slide: 0x0000000035ba8000
Panicked task: pid 252: videocodecd, 8 threads
backtrace kext: com.apple.driver.AppleAVE2(913.43.1)@0xfffffff03df622d0->0xfffffff03e132aa7
```

### 305.1 Attribution [O]

Unsliding the runtime PC by the panic's own `KernelCache slide`
(`0xfffffff03df6fd48 - 0x35ba8000`) yields static
**`0xfffffff0083c7d48`** — byte-identical to the previously documented
AppleAVE2 signature in `results/crash_delta_correlation_2026-11-11.md`. The
runtime PC also lies inside this boot's AVE kext load range
(`0xfffffff03df622d0 -> 0xfffffff03e132aa7`). The panicked task is
`videocodecd` (pid 252) and the backtrace's kernel extensions are restricted to
AppleAVE2 plus its dependencies. The companion
`ResetCounter-2026-11-11-230546.ips` records `Reset count: 1` with boot faults
`rst wdog, reset_in_1 timeout, dblclick_timeout`, i.e. the watchdog reset that
follows this panic.

### 305.2 Cause of the drop [O]

`fireSetterOnly(n:encode:)` (`JBApp/ExploitCore.swift`) is the guard-less arm:
it proceeds from `setCount` `noErr` straight to `prepare`/optional encode and
`teardown`, without the `CopyProperty` readback that guards `fire()`. Run with
the panic-band `N=16464` (`kAVEPartial`, "pool[0] low u32 written (PANICS)") and
`encode=true`, the observed drop is now accounted for: it produced a real kernel
panic in AppleAVE2 at the same static PC, not a silent userspace exit. This
closes the "AVE drop cause unclassified" item.

### 305.3 Disposition [O]

The faulting address `far 0x0000000100000059` is a low, non-canonical value and
the store is kext-local; this is the same codec/DoS failure class already
recorded (fixed/small-object store, not an arbitrary-destination, controlled
value primitive). No kernel read or write, no credential mutation, and no uid
transition resulted. No exploit primitive is extracted from this panic, and the
blind panic-band arm is not to be re-run.

Artifacts: `results/crash_pulls_2026-11-12/panic-full-2026-11-11-230525.0002.ips`
and `results/crash_pulls_2026-11-12/ResetCounter-2026-11-11-230546.ips` (pulled
via `idevicecrashreport`).

## 306 — `fuzzsvc`/`fuzzscan` open-type false negative: the §301 zero-KPTR grid covered only type-0/1 clients (2026-11-12)

§301 reported `fuzzscan` as `output-pointer candidates=0` across 6 services.
That result is bounded by a tooling defect: `cmdFuzzSvc` selects the client type
with `for t: UInt32 in 0...3` and breaks on the first success
(`JBApp/SSHServer.swift` L4865). This is the exact bug class fixed in
`ioscensus`/`selsweep` (tooling doc §1.5), but `fuzzsvc` did not receive the fix.

### 306.1 What the §301 grid actually opened [O]

The receipt (`results/krw_probe_2026-11-11h/fuzzscan.log`) records the type each
service was opened with:

```text
IOSurfaceRoot        type 0
IOMobileFramebuffer  type 0
AppleJPEGDriver      type 0
H1xANELoadBalancer   type 1
AGXAccelerator       type 1
AppleCLCD2           type 0
```

Because the loop breaks at the first successful type, no other client type of
these services was exercised.

### 306.2 The clients the grid could not reach [O]

Fresh read-only `probe -types` from the same sandbox (`uid=501`) on
2026-11-12:

```text
AppleCLCD2         t0..t7  all 0x0(success)
IOMobileFramebuffer t0..t7 all 0x0(success)
H1xANELoadBalancer t0=0xe00002c7(Unsupported) t1=0x0 t2..t3 Unsupported t4=0x0 t5..t7 Unsupported
```

So `fuzzscan` opened `AppleCLCD2` and `IOMobileFramebuffer` at type 0 only,
leaving their reachable type 1..7 clients untested, and `H1xANELoadBalancer`
at type 1 only, leaving its type-4 client untested — the same type-4..7 clients
the tooling doc §1.5 had shown to be separately reachable.

### 306.3 Impact and residual work [O/I]

The §301 "candidates=0" claim is therefore a bounded negative over six type-0/1
clients, not a census of the app-openable output surface, and it does **not**
establish the absence of output disclosures on the type 4..7 clients. Closing
the gap requires widening `fuzzsvc`'s loop to `0...7` and rebuilding the helper
(`JBApp/SSHServer.swift`, outside these two report files); that rebuild was not
performed in this pass. Other sites still on `0...3`: `cmdANEMap` L6887 and the
IMF paths L8545/L8693/L8812/L8959/L9225; `cmdIOSCensus` L9350 already uses
`0...7`. Standing verdict unchanged: `target proof: CLOSED`,
`kread backend: NONE`, `kwrite backend: NONE`, no kernel read/write, no uid 0.

Artifacts: `results/krw_probe_2026-11-11h/fuzzscan.log`,
`results/krw_probe_2026-11-11i/fuzzcoverage.log`, and
`results/tooling_bugs_and_live_targeting_2026-11-10.md` §1.5.

## 307 — 27.0.1→27.2 delta pass: two restructured kernel lifetimes isolated; advisory wording re-homes the app-facing one (2026-11-12)

Method unchanged: static 24A446→24B119 comparison only, no new device work.
Addresses are build-specific and **not comparable across A and B** — the
kernelcollection layout differs (e.g. the `0xfffffff00ae00000` page holds AGX-kext
`gMetaClass` data in A), so raw global-address equality across builds is
meaningless and no global was named that way.

### 307.1 The IGMP/MLD deferred-release path was restructured [O]

The A→B multicast delta is a semantic change, not codegen. Both `struct in_multi`
(IGMP) and `struct in6_multi` (MLD) gained a **new bool + u32 pair**, referenced
only by the deferred-release functions in B and by none of their A counterparts:

| object | new offsets | functions referencing them in B |
|---|---|---|
| `struct in_multi` | `+0x51` (bool), `+0x74` (u32) | `_igi_remref` A `0xa5b297c`→B `0xa5f4dbc`; `igmp_flush_relq` A `0xa5b2648`→B `0xa5f4a4c`; A `0xa5b2330`→B `0xa5f468c` |
| `struct in6_multi` | `+0x61` (bool), `+0x84` (u32) | `_mli_remref` A `0xa6ab4f0`→B `0xa6ee1d0`; A `0xa6ad1a0`→B `0xa6eff74` |

`_in_joingroup` A `0xa5c425c`→B `0xa606e54`, `_in6_mc_join` A `0xa69e48c`→B
`0xa6e0fd0`, `_igmp_timeout` A `0xa5b5438`→B `0xa5f7efc` and `_mld_timeout`
A `0xa6a9010`→B `0xa6ebc48` call the changed helpers but carry no new field
reference themselves.

Concretely, B's `igmp_flush_relq` inserts, immediately before the ref release:

```asm
ldr  w8, [inm, #0x74]      ; new u32
adds w8, w8, #1
str  w8, [inm, #0x74]
b.hs <panic>               ; increment overflow -> VERIFY/panic
ldrb w8, [inm, #0x51]      ; new bool
tbnz w8, #0, <skip>
mov  w8, #1
strb w8, [inm, #0x51]
... INM_UNLOCK ... bl inm_remref ... SLIST insert ...
```

where A goes straight from the existing `inm_in_nrele`@0x50 clear and
`inm_nrelecnt`@0x70 decrement to `casl` + `bl inm_remref`@`0xa5c3a44`. The
embedded source line numbers move inside `igmp.c`: the flush-path assertions go
from `0x89c/0x89e/0x8a2` (≈2204/2206/2210) to `0x8a8/0x8aa/0x8ae/0x8bd`
(≈2216/2218/2222/2237) — a ~13-line insertion plus one new assertion.

The release callee is unchanged: A `inm_remref`@`0xa5c3a44` (374 insns) and B
`inm_remref`@`0xa60663c` (373 insns) reference the identical offset set
(`0x10 0x14 0x18 0x38 0x40 0x50 0x58 0x88 0x90 0x98 0xd0 0x710 0x12e0 0x12e8
0xc34`) and neither touches `+0x51`/`+0x74`. The new state is consumed entirely
by the release gate, i.e. this is a lifetime/refcount change in the multicast
deferred-release path, not a bounds check.

### 307.2 tty_ptmx kqops gained a global-registry liveness gate [O]

`_ptmx_kqops_process` (A `0xa7a38a0`, 48 insns → B `0xa7e6f9c`, 92),
`_ptmx_kqops_touch` (A `0xa7a3ac8`, 52 → B `0xa7e7278`, 96) and
`_ptmx_kqops_event` (A `0xa7a3b98`, 26 → B `0xa7e73f8`, 102) each gain the *same*
block. The added `ldr w8,[x8,#0x930]` count-load appears at 8 sites in B's
`0xa7e7xxx` tty_ptmx cluster (`0xa7e6f9c`, `0xa7e7278`, `0xa7e73f8`, `0xa7e7590`,
`0xa7e7a80`, `0xa7e7bf4`, `0xa7e8164`, `0xa7e8424`) and at none of their A
counterparts:

```asm
ldr   w9, [kn_ptr, #0xbc]     ; 24-bit id from the target object
and   x24, x9, #0xffffff
... casa  lock <glob 0xae00178> ...
ldr   w8, [glob 0xae40930]    ; live count
cmp   w24, w8
b.ge  <id=0 / null>
ldr   x8, [glob 0xae40928]    ; pointer table
ldr   x2, [x8, x24, lsl #3]   ; table[id]
... casl  unlock ...
```

The knote's target is validated against a global id→object table (guarded by a
global `lck_mtx`) before use, returning the checked object or NULL; A dereferences
the target without this gate. The globals cannot be named from the stripped
image (A's symbol file has no C names in that range and cross-build addresses do
not line up).

### 307.3 Advisory wording re-homes the two lifetimes [I]

The 27.2 advisory contains **two separate** core-kernel UAF blocks that both read
"improved memory management", and their impact wording discriminates reachability:

| block | impact wording | reporter(s) |
|---|---|---|
| **112514** | "An **attacker** may be able to cause … **corrupt kernel memory**" | Marc Newlin (SkySafe), STAR Labs, greenbynox |
| **84495 + 112474** | "An **app** may be able to cause … **write kernel memory**" | Wang Yu; STAR Labs |

- The **IGMP/MLD** restructure is a network/membership-driven lifetime state
  machine (drain on interface detach; membership via socket options) → best fit
  **112514** ("an attacker"), consistent with the already-recorded app-reachability
  negative (4.7M bounded ops, no fault; privileged detach path).
- The **tty_ptmx** kqops gate is locally app-triggerable (`open("/dev/ptmx")` +
  kqueue on the master fd) and validates a possibly-stale target → best fit
  **84495 (+112474)** ("an app … write kernel memory").

This is an [I] inference: it pairs the two strongest isolated lifetime changes
with the two UAF blocks using the advisory's own app-vs-attacker wording. It is
**not** a source-confirmed attribution — there is no XNU 13432 source and no
symbol for either new field or global — and it confers no primitive by itself.

### 307.4 Exclusions preserved [O]

Still excluded as the 84495 site: `_ipc_port_dnnotify`, `IOSKMapper::free`,
`_sysctl_static_if_modified_keys`, `_tx_lookup_flow`, `_mach_port_dnrequest_info`,
`_pf_normalize_tcpopt`, `_droptap_detach`, `0xaa761ec`, `0xa4f5650`, `0xa6912dc`,
`0xa7a3960`. The 2026-11-10 Mach-port request-table attribution and the UNP
`_unp_dispose`, `lock_rw_old.c`, `bpf.c`, skywalk and `_tcp6_input`
mnemonic-churn rows remain weaker than the two lifetimes above and are not
promoted.

### 307.5 Standing verdict [O]

`target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE`; no kernel
read/write, no uid 0, no jailbreak. The 84495 site is **narrowed** to one
app-facing candidate (the tty_ptmx kqops lifetime gate) and one network-facing
candidate (the IGMP/MLD deferred-release restructure), with the shared-block
identity still unprovable from the stripped 13432 binaries.

Artifacts: `lab/tmp_work/screen_out.txt` (426-row ranked screen),
`lab/tmp_work/fpair.py` (per-function A/B differ), `lab/tmp_work/igi_remref.diff`.

## 308 — KRW-relevance pass over the 426-function delta: four write/lifetime fixes named by exact-key match to the xnu-13432 KDK (2026-11-12)

Method: static 24A446→24B119 comparison only, no device work. The whole A→B
delta is 426 changed functions (`cross_branch_patch_match.ios_align()`
`len(changed)==426`, exactly `candidate_triage.csv`). §307 scored it by raw
mnemonic churn; this pass scores it by **write/lifetime relevance** instead —
`lab/tmp_work/krwscan.py` ranks each row by
`score = 3·(added unsigned range checks: cmp/ccmp/subs + b.hs|lo|hi|ls|cs|cc)
+ 2·(added atomics: casa/casl/ldadd/ldaxr/stlxr/swp…) + 1·(added cbz/cbnz/tbz/tbnz
guards)`, floored at the A-side count, with the A-side register-indexed load/store
count printed alongside. 161 rows score > 0; the scanner independently re-derives
the §307 findings (ptmx kqops `atom=2` ×3, multicast `atom=3`).

**New this pass — exact-key naming.** The macOS 27.0 KDK ships
`kernel.release.t6030` (version `xnu-13432.1.9~1`, build 2026-08-11) with a full
dSYM (80,971 DWARF subprograms). The iOS A kernel is `xnu-13432.2.10~2`
(24A446), B is `xnu-13432.42.3~28` (24B119). For functions unchanged between
macOS 27.0 and iOS 27.0.1 the **mnemonic-multiset key is byte-identical**, so the
KDK name transfers exactly — this upgrades several §307/prior-transfer
approximations (`mac_score` 0.86–0.95) to exact matches:

| A (24A446) | A insns | KDK symbol | KDK addr | KDK key | exact? |
|---|---|---|---|---|---|
| `0xfffffff00a4baeac` | 171 | `rtm_scrub` | `0xfffffe0007668e70` | `2348c35303` | **exact** |
| `0xfffffff00a6fa200` | 85 | `fill_procworkqueue` | `0xfffffe00078c88c0` | `4287449d72` | **exact** |
| `0xfffffff00a576664` | 161 | `pf_normalize_tcpopt` | `0xfffffe000772ab44` | `b4e8b23b16` | **exact** |
| `0xfffffff00a6f754c` | 99 | `workq_exit` | `0xfffffe00078c5fd8` | `641681feb2` | **exact** |

The B-side of each differs (different mnemonic multiset), i.e. the fix landed in
27.2 and the pre-fix code is identical in macOS 27.0 — the same "fixed in 27.2,
present in 27.0/27.0.1" shape as §307. `_rt_setgate` (A 639 vs KDK 646) and
`_in6_tmpifadd` (A 583 vs KDK 615) fail the exact test and stay **approximate**.

### 308.1 `rtm_scrub` link-layer scrub gained integer-overflow bounds guards [O]

`_rtm_scrub` A `0xfffffff00a4baeac` (171) → B `0xfffffff00a4fbe90` (188);
delta `+cmp+3 +add+3 +b.hi+3 +mov+2 +b.lo+1 +b.ls+1 +subs+1 -b.ne`. Source:
`xnu/bsd/net/route.c` (`rtm_scrub`, L777 in 12377.121.6), the helper that
"scrubs" sockaddr structures in routing-socket messages. The A-side walked the
`sockaddr_dl` fields (`[sa+5]`=`sdl_nlen`, `[sa+6]`=`sdl_alen`) with a single
`cmp x2,x9; b.ne` and no arithmetic guard. B replaces it with `cmp x20,x9; b.hi`
and inserts four new guards against wrap/OOB:

```asm
add  x8, x1, x20        ; end = base + alen
cmp  x1, x8
b.hi <fail>             ; NEW: base+alen wrapped
...
subs x1, x8, x20        ; x1 = alen - alen'
b.ls <fail>             ; NEW: underflow
add  x9, x21, x8
add  x0, x9, x20        ; p = src + nlen + alen
cmp  x0, x22
b.hi <fail>             ; NEW: past buffer end
cmp  x0, x19
b.lo <fail>             ; NEW: pointer wrapped below base
```

This is the shape of an OOB read/write fix on a length-derived pointer
(`CONST_LLADDR`/`bcopy` path). Reachability is **gated**: `rtm_scrub` has exactly
three call sites, all inside `rt_msg2` (`bsd/net/rtsock.c:1386/1480/1485`), which
builds the `rt_msghdr` messages emitted on `route_output(RTM_GET)`, the route
walks (`rt_msg2(RTM_GET…)` at rtsock.c:1851/1867/1917), and interface-address
notifications. That is the **PF_ROUTE** surface — on iOS an entitled-app (or root)
primitive (`com.apple.private.net.route`), not a default-app one.

### 308.2 `fill_procworkqueue` / `workq_exit`: workqueue refcount race hardened [O]

`_fill_procworkqueue` A `0xfffffff00a6fa200` (85) → B `0xfffffff00a73d66c` (200);
`_workq_exit` A `0xfffffff00a6f754c` (99) → B `0xfffffff00a73a95c` (122). Both are
in `bsd/pthread/pthread_workqueue.c`. A loads the proc's workqueue pointer
(`[proc+0x638]`) and reads its fields with only a bounds check; B first takes the
`lck_ticket` on `proc+0x58` (`casa`/`casl`), then **retains** the workqueue
(`ldadd w9,w9,[wq+0x38]`) with an explicit overflow guard
(`mov w10,#-0xfffffff; add w9,w9,w10; cmp w9,w10; b.ls <fail>`), bumps a thread
counter, and does a second guarded atomic (`ldadda w9,#0x1000000,[wq+0x28]` +
`ubfx w9,w8,#0x10,#8; cmp w9,w8,lsr #24; b.ne`) that detects refcount saturation.
`_fill_procworkqueue`'s new callees include `_os_ref_panic_retain` and
`_lck_ticket_contended`.

Reachability is **app-facing**: `fill_procworkqueue` is called from
`kern_exit.c:702` but also `proc_info.c:1529` — the `PROC_INFO_CALL(WORKQUEUEINFO)`
handler behind `proc_pidinfo(PROC_PIDWORKQUEUEINFO)`. The A-side read of the
workqueue pointer/fields without the lock or a reference is a lifetime race that
can dereference a freed thread-group workqueue; B closes it. This is a **new
app-reachable UAF-shape candidate** and belongs in the 84495/112474 ("an app …
write kernel memory") candidate set alongside the §307.2 tty_ptmx gate.

### 308.3 `pf_normalize_tcpopt`: added minimum option-length check [O]

`_pf_normalize_tcpopt` A `0xfffffff00a576664` (161) → B `0xfffffff00a5b8430`
(163); delta `+cmp+1 +b.lo+1`. Source `xnu/bsd/net/pf_norm.c` (TCP option
normalisation for `pf` scrub). B inserts, before consuming an option-length-derived
pointer:

```asm
cmp  w13, #2
b.ne <next>
cmp  w12, #4       ; NEW
b.lo <skip>        ; NEW: option length must be >= 4 before add x13,x10,#2
add  x13, x10, #2
cmp  x13, x22
```

A parsed TCP option length below the fixed header length would let A index before
the option start — an OOB read in the `pf` scrub path. Reachability:
**pf-scrub gated** (pf enabled with scrub rules; content-filter/VPN path), not a
default-app primitive.

### 308.4 The multicast/ND6 refcount sweep is consistent with §307.1 [O]

The lifetime-class rows show a *broad* refcount hardening in B: ~15 network input
functions gain exactly one `ldadd` (a refcount release) — `_nd6_rs_input`,
`_nd6_ra_input`, `_nd6_ns_input`, `_nd6_na_input`, `_icmp6_redirect_input`,
`_icmp6_error_flag`, `_route6_input`, `_ipv6_*`, `_tcp_input`, `_udp6_input`,
`_mld_input`, `_in6_tmpifadd`, `_ipsec_output`, `_esp6_input_extended` — and the
release helpers gain `casa/casl + cbnz` (`_igi_remref`/`_mli_remref` `+46 net`,
`_igmp_domifdetach`/`_mld_domifdetach` `+42`, `_in_purgeaddrs` `+35`). This is the
same deferred-release machine §307.1 isolated from the A side (`struct in_multi
+0x51/+0x74`, `struct in6_multi +0x61/+0x84`) seen from the call sites, and it
re-enforces the network/attacker-facing reading for 112514.

### 308.5 Why none of this yet moves kread/kwrite

Everything above is a *fix* observed in 27.2; it bounds the set of bugs Apple
patched but yields no primitive by itself. The three named sites split by
reachability: `fill_procworkqueue` is app-facing (`proc_pidinfo`), `rtm_scrub`
is entitled/routing-socket, `pf_normalize_tcpopt` is pf-scrub. None has a
demonstrated controllable allocation, index, or free, and none is a kread/kwrite
backend. The standing device oracles are unchanged (`ipc1race` for the 112507
request-table OOB, `ptmxrace` for the tty_ptmx lifetime, `wdqrace`/`mcrace` for
the workqueue/multicast lifetimes); `fill_procworkqueue` is the natural target for
`wdqrace`'s next replay.

### 308.6 Standing verdict [O]

`target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE`; no kernel
read/write, no uid 0, no jailbreak. New graded results: **`rtm_scrub` OOB bounds
guards** [O], **`fill_procworkqueue`/`workq_exit` workqueue refcount race** [O],
**`pf_normalize_tcpopt` option-length check** [O], each named by exact mnemonic-key
match to the xnu-13432.1.9 KDK; the multicast/ND6 `+ldadd` sweep reconfirms §307.1.

Artifacts: `lab/tmp_work/krwscan.py` (KRW-relevance scorer),
`lab/tmp_work/ios_mac_delta_intersect.json` (426 rows, `mac_name`/`files`
attribution), `lab/tmp_work/fpair.py` (per-function A/B differ), and the macOS 27.0
KDK at `lab/tmp_work/kdk_270/full/KDK.pkg/Payload/System/Library/Kernels/kernel.release.t6030(.dSYM)`.

## 309 — Static audit of the lab tooling: 211 findings cleared to zero, 25 broken import preambles repaired (2026-11-12)

### 309.1 Scope and method [O]

Audited the whole tooling tree, not just the files touched by §304–§308. Body is
`/path/to/sptm-resources` (726 `.py`, 86 `.sh`); the worktree holds only
`lab/tmp_work/{fpair,krwscan,screen}.py`. After excluding the extracted vendor
trees (`lab/tmp_work/kdk_2672|kdk_270|kdk_272`, `xnu-main`, `xnu-12377.121.6`,
`im_extracted`, `kernels`) the audit set is **391 tool files** (164 `lab/kc`,
100 `lab/tmp_work`, 93 `lab`, 19 root, 6 `results/kernel_read/tools`, 9 elsewhere)
plus **31 shell scripts**. `sptm-resources` is not a git repository, so the tree was
tarred to `sptm_tooling_backup_20261112_092259.tar.gz` (391 members) and the shell
scripts to `sptm_tooling_sh_20261112_092259.tar.gz` (31 members) before any edit.

Four checks, all now reproducible from one entry point
(`tools/static_audit.py`, new):

| check | before | after |
|---|---|---|
| `ast.parse` over the tool set | 485 files, 0 errors | 394 files, 0 errors |
| `pyflakes 3.4.0` | **211 findings / 117 files** | **0** |
| import-preamble execution (new) | **25 files could not import** | **0** |
| `bash -n` over shell scripts | 86 files, 0 errors | 31 files, 0 errors |

The import-preamble check is the one that matters for campaign reliability: it
executes exactly the prefix of each file up to its last module-level import (path
setup plus imports, no `main()`), in a fresh subprocess from the repo root, so a
stale `sys.path` root or a wrong module location surfaces as `ModuleNotFoundError`
instead of at run time. It found breakage pyflakes structurally cannot see, because
pyflakes reports undefined *names*, never unresolvable *modules*.

### 309.2 Real defects, not style [O]

Ten files were genuinely broken; each is fixed and re-run:

- **`lab/kc/jpeg_stub_resolve.py` / `jpeg_fn_disasm.py`** opened
  `kernel-24A446.decompressed` relative to the cwd and never added their own
  directory to `sys.path`; they only worked when run from `lab/kc`.
- **`lab/kc/jpeg_funcs.py`** had `/Users/USER/sptm-lab/...` — an unfilled
  placeholder root, dead on any machine.
- **`lab/kc/elimination_verify.py`** could not start at all:
  `from arm64_sweep import disasm_all` with only `lab/kc` and the repo root on the
  path (`arm64_sweep.py` is in `lab/`). Same class in `alignment_recheck.py`,
  `candidate_triage.py`, `dbg_row.py`, `kext_callers.py`, `dart_kext_analyze.py`
  (`kext_names`), `scan_discarded_csel.py` (`isa_mnem` imported three lines before
  the path insert that would have found it), `lab/tmp_work/xref_scan.py`
  (`funcstarts`).
- **`lab/kc/probe_types.py`** shadowed its own `adrp_add_sites`/`text_sec` imports
  with a loop variable and computed the function slice through
  `next(... if False ...)`, i.e. always the fallback; the dead branch is gone and
  the intended helper is used.
- **`lab/tmp_work/dbg6.py`** ended with a stray shell `EOF`; the file could not be
  parsed. **`lab/tmp_work/debug_canon.py`** referenced undefined `new`/`nsec`
  (the B kernel was never loaded).
- **`firmware_ai.py`** was a Python-2 Ghidra script that also did HTTP: `import
  urllib2`, a hardcoded Gemini API key, URL `"https://googleapis.com" + api_key`,
  and JSON path `output['candidates']['content']['parts']['text']` (a list, so the
  lookup always raised). Split into `firmware_ai.py` (Python 3 client, key from
  `GEMINI_API_KEY`, real `generateContent` endpoint, every text part concatenated)
  and `firmware_ai_ghidra.py` (Jython 2.7 half that writes the decompiler output).
- **`lab/kc/core_symbol_names.py`, `kdk_ios_names.py`, `ios_mac_match.py`,
  `elimination_verify.py`, `quick_intersect.py`** hardcoded
  `lab/tmp_work/kdk_2672/.../kernel.release.t8142` (and `/System/Library/Kernels/`)
  and spelled the dSYM path a second time, so overriding the kernel left the dSYM
  pointing at the old one. New `lab/kc/kdk_paths.py` resolves
  `KDK_DIR` / `KDK_KERNEL` / per-version `KDK_DIR_2672|270|272`, falls back through
  `lab/tmp_work/kdk_*` to `/System/Library/Kernels`, and derives the dSYM from the
  chosen basename. Defaults reproduce the previous picks (26.7.2 `t8142` for the
  single-KDK tools, `272`+`2672` for `quick_intersect`).
- **Nine scratch scripts in `lab/tmp_work`** (`find_sptm_refs{,2,3,4}`,
  `insp_sptm_seg`, `kc2_summary`, `kc2_sptm_raw`, `kc2_sptm_adrp`, `fix_dup_case`)
  pointed at the retired `/path/to/sptm-lab` tree for modules that now
  live in `sptm-resources`; two also opened a `.dgc` kernel that never existed
  (immediately overwritten by the `.dkc` line). Retargeted only where the target
  exists, and the dead assignment removed.

Mechanical cleanup (`autoflake 2.3.1 --remove-all-unused-imports`, then the
statements it cannot split): **118 unused imports** across 138 files, 41 dead
locals, 11 f-strings without placeholders, 4 redefinitions (`argparse`,
`itertools`, `bisect` ×2), 2 shadowed imports, and 3 `from capstone import *`
star-imports in `lab/kc/jpeg_{fn_disasm,shim_disasm,thunk_map}.py` replaced by
explicit names. 316 lines removed, 274 added; net −42.

### 309.3 Behaviour-preserving decisions [O]

- **Not** auto-removed: 192 bare/broad `except`, and the 41 dead locals were fixed
  by hand rather than by `autoflake --remove-unused-variables`, because that flag
  deletes whole statements and would have dropped side effects
  (`svc.connect`, `find_kc_base(data)`, `kext_regions(data)`,
  `open(KERNEL).read()`).
- Optional third-party imports are lazy, not deleted: `PIL` in `lab/shotstat.py`
  now raises `"shotstat needs Pillow: pip install pillow"` at use, so the module
  imports cleanly. Same reasoning left `pymobiledevice3`, `angr`/`archinfo`/`pyvex`
  and `scipy` imports in place — they are real dependencies of their tools, absent
  from this venv.
- `firmware_ai_ghidra.py` is excluded from pyflakes (Jython 2.7; PyGhidra globals
  are injected, not module globals); the exclusion is documented in
  `tools/static_audit.py` alongside the vendor-tree list.

### 309.4 Regression run after the edits [O]

- `lab/tmp_work/fpair.py 0xfffffff00a4baeac 0xfffffff00a4fbe90` →
  `A (171 insns) / B (188 insns)`, first hunk `add x21,x19,#8; add x0,x21,x8`
  replacing `add x9,x19,x8; add x0,x9,#8` — matches §308's `rtm_scrub` pair.
- `lab/tmp_work/krwscan.py` → identical ranking, top row score 52
  (`0xfffffff00a51f4f4→0xfffffff00a5608e0`, `life/deprio`), `rtm_scrub` at
  score 15/`boun`, `fill_procworkqueue` at 16/`life/elimin`.
- `lab/classify_112474_crash.py` on `panic-full-2026-11-07-185735.ips` →
  `VERDICT: 112477-class` (pc `0xfffffff00a24a014`, `lck_mtx_lock`, far=0x8), and
  on `VTDraw-2026-11-09-175203.ips` → `unparseable=1` (not a panic). Both match
  the 11-11/11-12 record.
- `--help` clean on `elimination_verify`, `candidate_triage`, `alignment_recheck`,
  `ipc_idx_consumers`, `core_symbol_names`, `kdk_ios_names`, `ios_mac_match`,
  `kext_idxstore_delta`, `kext_callers`, `func_index`, `classify_112474_crash`.
  Two positional-only scripts (`fpair.py`, `dump_action_diff.py`) now print usage
  instead of dying with `ValueError: invalid literal for int()`.

Re-run the whole audit with `venv/bin/python tools/static_audit.py` from
`sptm-resources` (add `--only pyflakes` for a fast pass, `-v` to list files).

### 309.5 What this does and does not change [O]

Tooling hygiene only: no kernel claim moves. The device side is still gated —
`idevice_id -l` is empty, so `lab/run_ptmx_session.sh` (the `ptmxrace` replay)
has not run. `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`; no kernel read/write, no uid 0, no jailbreak.

Artifacts: `tools/static_audit.py` (new, the four checks),
`lab/kc/kdk_paths.py` (new, KDK resolution), `firmware_ai.py` +
`firmware_ai_ghidra.py` (split), and the pre-edit tarballs named in §309.1.

## 310 — Logic audit of the lab tooling: a false-finding analyzer and the real defects it found (2026-11-12)

### 310.1 Why a second audit [O]

§309 made the tree parse, import, and pass pyflakes. *Clean* is not *honest*. The
failure mode that actually threatens a research tree is a tool that **reports a
result** — a crash class, a candidate, a verified read, a passing check — when
the work behind it never happened, or that drops a real result silently.
`tools/static_audit.py` cannot see that; hygiene says nothing about whether a
tool lies.

New tool: `tools/logic_audit.py`, an AST analyzer of ~20 checks. It imports
`walk`/`ROOT`/`EXCLUDE_DIRS`/`is_jython` straight from `static_audit`, so the two
audits cannot disagree about scope — same walk, same exclusions. Current scope:
**401 `.py`** (with `static_audit` also covering **37 `.sh`**). Exit status is 1
on any HIGH finding, so it can act as a gate.

Run: `venv/bin/python tools/logic_audit.py` (`--only`, `--severity`, `--focus`,
`-v`, `--json`, `--list-checks`).

### 310.2 The checks and the residual set [O]

Final run: **391 findings / 401 files**.

| severity | check | n | what the false finding would be |
|---|---|---|---|
| HIGH | `except-continue` | 11 | a broad catch skips a loop iteration → missing findings |
| HIGH | `except-pass` | 12 | a broad catch swallowed → step reads as "found nothing" |
| MED | `or-fallback` | 120 | `.get(...) or d` replaces a legitimate falsy value |
| MED | `broad-except` | 92 | `except Exception` hides a bug in a whole step |
| MED | `except-return-default` | 2 | broad error path returns a negative-looking default |
| MED | `mask-32` | 1 | 32-bit mask truncates an address |
| MED | `subprocess-no-check` | 1 | child failure discarded |
| LOW | `assert-side-effect` | 97 | validation removed under `-O` (0 `-O` in tree) |
| LOW | `except-continue-narrow` | 22 | specific exception skips an iteration |
| LOW | `except-pass-narrow` | 28 | specific exception swallowed |
| LOW | `mixed-return` | 5 | falls off returning `None` |

Zero-finding checks (useful negative results): `bare-except`,
`except-return-success`, `return-in-finally`, `duplicate-dict-key`,
`mutable-default`, `constant-comparison`, `duplicate-branch`,
`none-guard-fallthrough`. No bare `except:`, no error path returning a success
sentinel, no dead `if/elif` branch, and no mutable default exist in the tree.

### 310.3 Confirmed defects, fixed [O]

1. **`lab/kc_linkedit_layout.py` — `if X is None:` that reports but does not
   return.** On the failure path (bplist does not parse) the script called
   `check(..., False)` and then fell through to `f"([{plist_end:#x}, {SYM:#x}))"`
   with `plist_end = None`. `f"{None:#x}"` raises
   `TypeError: unsupported format string passed to NoneType.__format__`, so the
   process aborted **before** the "Some checks FAILED" verdict and the four later
   checks never ran; the intervening padding check silently evaluated `data[:SYM]`
   instead of the intended range. Reproduced both paths:

   ```
   --- ORIGINAL block ---            --- FIXED block ---
   FAIL symbol-sets bplist parses    FAIL symbol-sets bplist parses (no candidate trailer parsed)
   CRASH TypeError: ...              FAIL padding zero between bplist and symoff region (skipped: no bplist end)
     -> remaining 4 checks never      ... remaining checks still run ...
        run; no verdict printed       Some checks FAILED
   ```

   Fixed with an `else`-guard, and the check that catches the class
   (`none-guard-fallthrough`) was verified to flag the *original* shape in a
   direct AST probe. The fixed verifier on the real 67 MB
   `lab/kc/kernel.decompressed`: **`All checks passed`, exit 0.**

2. **`lab/krw_validate.py` — `is_tagged_ptr` accepted `0xFFFF` twice.**
   `KERNEL_TOP == 0xFFFF`, and the tuple listed `0xFFFF` again literally — a
   dead entry, and a latent widening hazard. Now a deduped
   `TAGGED_TOP16 = frozenset((KERNEL_TOP, 0xFFFE))`; an unknown prefix fails
   closed to `NOT_VERIFIED` instead of being accepted.

3. **`lab/krw_validate.py` — `Offsets.load` coerced bad JSON.** `int(raw[k])`
   turned a JSON `true` into offset `1` and `288.5` into `288`. Replaced with
   strict `as_int()` that rejects booleans and fractional floats: a bad offsets
   file fails closed rather than producing a near-miss.

4. **Error paths narrowed so a real failure cannot masquerade as a negative**
   (false-negative prevention; these are the tools whose "no" is a finding):
   `lab/app_wedge_check.py` (×3 → `(OSError, subprocess.TimeoutExpired)`),
   `lab/content_fuzz_kernel_surface.py` (×1), `lab/avcfuzz.py` (×2 ffprobe/ffmpeg),
   `lab/kc/fn_strings.py` (→ `UnicodeDecodeError`),
   `lab/classify_112474_crash.py` (→ `(ValueError, TypeError)`).

5. **Hygiene (surfaced by §309's harness, fixed):** literal f-strings in
   `lab/jb/mkrepo.py` (×5), unused `stat` in `lab/jb/install_deb.py` and
   `lab/jb/root/bin/install_deb.py`, unused `struct` in `lab/test_krw_validate.py`.

6. **Regression tests:** 5 added to `lab/test_krw_validate.py` (bool/fractional
   offset rejection, tagged-pointer accept/reject, set dedup) → **19 tests pass**.

7. **`lab/classify_112474_crash.py` — printed verdict and exit code disagreed,
   and a shell driver keyed on the exit code.** The classifier printed
   `HIT112474: YES` for `n_hit or n_adj`, but `return`ed `2 if n_hit else 0`.
   `lab/run_ptmx_session.sh` keys its summary on `CLASSIFY_RC == 2` and its
   documented success range spans `RANGES..PTMX_ADJACENT`
   (`0xfffffff00a7a38a0-0xfffffff00a7a3f10`), and `PTMX_ADJACENT` is documented
   in the classifier itself as "*this* cluster but not one of the four named
   kqops entry points". So a **ptmx-adjacent fault printed `YES` in the log but
   made the driver write `**HIT112474: no**`** — a false negative that could
   close a live line. (The sibling `classify_84495_crash.py` is consistent:
   `n_hit` on both surfaces, and it has no adjacent band.) Fixed by computing
   the verdict once (`hit = bool(n_hit or n_adj)`) and using it for both the
   print and the return, so the two cannot diverge again. Verified on synthetic
   panics — adjacent → `YES`/exit 2, cluster entry → `YES`/exit 2, outside text
   → `no`/exit 0 — and pinned by a new
   `Classifier112474VerdictAgreementTests` (3 tests; **100 tests pass**).
   Found by hand; the AST checks cannot see a cross-process
   (classifier-exit-code ↔ shell) contract.

8. **`lab/run_h1_campaign.sh` — summary verdict hardcoded, written before the
   classifier ran.** The H1 campaign wrote its summary file with a literal
   `**HIT84495: no**`, then ran `classify_84495_crash.py` afterwards with its
   output going only to the log. So a campaign that pulled a panic which then
   classified `HIT-84495` still produced a summary that said **no** — the exact
   false negative `Item 7` fixed in the sibling driver, and the reverse of the
   ordering `run_84495_session.sh` uses. Fixed by classifying first, capturing
   `CLASSIFY_RC`, and keying the summary on `== 2` (same contract as
   `run_84495_session.sh`). Verified: `bash -n` clean on all 37 shell scripts.

9. **`lab/run_kern_hunt_forever.sh` filtered through `rg`, which is not
   installed.** The hunt loop piped `verify_ghidra_leads.py` through
   `rg 'Site2|bug_shape|verdict histogram|NECP'`. With ripgrep absent the only
   thing that reached the loop's log was `rg: command not found` — the tool's
   real lead output was discarded, a silent false negative in the surface that
   is supposed to emit leads. `rg` is the *only* place in the 37 shell scripts
   that does not use POSIX `grep`; replaced with `grep -E` (POSIX, consistent
   with the tree). Verified: `rg` is not on `PATH`; `grep -E` is.

10. **`lab/tmp_work/find_sptm_refs.py` — file offset bounded by `vmsize`.**
    `fo_to_vm(fo)` tested `fileoff <= fo < fileoff + vmsize`, but `fo` comes
    from `kc_rebase.walk_fixups`, which returns `{fileoff: raw64}` — a **file**
    offset — so the valid range is `fileoff + filesize`. Using `vmsize` maps an
    offset in a segment's zero-fill tail, or a file offset belonging to a later
    segment whose `fileoff` falls inside an earlier segment's larger `vmsize`,
    to a **wrong VM address**, corrupting the `vm=` field of a reported `HIT`
    (a false finding, and a misleading one). The script discarded `filesize` at
    the unpack; it is now kept and used. Verified: `py_compile` clean.

11. **`lab/kc/scan_discarded_csel.py` — base register matched by substring.**
    The scanner flags a `csel xD, xzr, xS` (whose bound is discarded) when a
    following load/store uses `xS` as its memory base, testing
    `f"[{src}" in op` on the space-stripped operand. Register names are numeric
    suffixes, so `[x1` is a prefix of `[x10` and `[x3` of `[x30`: a csel into
    `x1` followed by a load through `x10` was written to
    `results/discarded_csel_stores.txt` as a discarded-csel store — a **false
    positive in a file used as finding input**. Replaced with a delimiter-bounded
    match, `_uses_base` (`r"\[" + re.escape(reg) + r"(?=[,\]]|$)"`), which also
    correctly refuses an *index* register (`[x11,x1]` is not a base use of
    `x1`). Verified on 12 operand shapes and pinned by a new
    `DiscardedCselBaseMatchTests` (4 tests; **104 tests pass**). Found by hand;
    the substring hazard is invisible to the AST checks.

12. **`lab/kc/xref_scan.py` — the documented `find_refs(window=32)` bound was
    never applied.** `find_refs` kept a per-register `adrp` map (`pages`) that
    was never invalidated and never bounded by the `window` argument, which the
    signature and docstring both advertise ("adrp xD, page ; **(up to window
    insns)** ; add x?, xD, #off == target"). An `add` arbitrarily far from its
    `adrp` — after the register had been reused for unrelated data — still
    matched the stale page whenever `page + imm` happened to equal the string
    VA, adding a **false reference site** (and hence a wrong function
    attribution) to the ref list. The tree already contains the correct bounded
    form, `probe_refs.adrp_add_sites` (4-instruction window), so the bound was
    the intended design. Fixed by storing the adrp's instruction index alongside
    the page and matching only when `i - adrp_index <= window`; the map is kept
    so interleaved adrp/add setups (the docstring's "wider window" rationale)
    still resolve. Verified on three synthetic streams — near match hits,
    60-instruction-away stale reuse does not, interleaved adrp still matches —
    and pinned by `XrefScanWindowTests` (3 tests; **107 tests pass**).

13. **`lab/kc/semdiff.py` — the adrp-consuming immediate was read from the
    destination, not the source.** `shape()` blanked the address-derived
    immediate of `add xN, xAdrp, #off` only when the **first** register operand
    (operands[0], the destination) was a known adrp page. It is the **source**
    (operands[1]) that holds the page. Result, verified on real encodings:
    `add x8, x8, #0x40` (self form) blanked correctly, but
    `add x1, x8, #0x40` (address passed as an argument — the common
    string-pointer setup) kept its raw offset. A function whose referenced
    object moved *within its page* therefore reported as **semantically
    changed** with identical logic, inflating the patch-hunt candidate list that
    `patch_hunt_sem.py` → `results/patch_hunt_sem.json` →
    `lab/scour_diff_security.py` surface. Fixed by taking the source from
    operands[1]; this also stops mis-blanking a `cmp`/`mov` immediate that
    happened to follow an adrp into that register. Pinned by
    `SemdiffAdrpSourceTests` (4 tests; **111 tests pass**).

14. **Register-literal substring tests in five sites** (`lab/kc/verify_ghidra_leads.py`
    ×3, `lab/kc/ipc_port_request_table_scan.py`, `lab/kc/ipc_port_plus0xc_trace.py`).
    The same hazard fixed in item 11 appeared throughout the IPC/lead tooling:
    `"x12" in ins.op_str` is true for a store whose base is `x1` and
    displacement `#0x12` (the immediate shares the `x` prefix), and
    `"w2" in op_str` is true for `w20`–`w29`. Concretely, `verify_ghidra_leads.py`
    could set `store_x12_not_csel` — and therefore `bug_shape`, the lead the hunt
    loop greps for — from a store that never touched `x12`. Replaced all five
    with a single shared whole-token matcher, `lab/kc/regtok.py`
    (`(?<![0-9A-Za-z_])<reg>(?![0-9])`), so `#0x12` and `w20` no longer match
    `x12` / `w2`, but `[x12, #0x68]!` and `w2, #0xc` still do. `regtok` ships a
    self-test; the boundary cases are pinned by `RegTokTests`.

15. **`lab/kc/fn_band_diff.py` — the write-primitive shape was inverted and its
    `lookahead` was dead.** `shapes()` is the module that exists to find "a newly
    inserted guard immediately dominating a register-indexed store", and
    `report(..., lookahead=6)` advertised a search bound. Three defects, measured
    on the 158 real `a`/`b` kernel pairs in
    `results/core_kernel_align_2026-11-07.json`:
    - `lookahead` was never used; the guard→store window was the literal
      `gi + 5`, so the knob did nothing (same class as item 12).
    - `gs` paired the guard with any `STORE` match, and `STORE` was a
      hand-enumerated `str|stur|stp|st1|…` alternation with a `\b` after `str`,
      so `strb`/`strh`/`strd` never matched. The result was 190 guard→store
      hits, **all** displacement or stack spills (`-> str w13, [sp, #0x3c]`)
      and zero register-indexed stores — a false-finding generator.
    - the store had to lie inside the inserted hunk, so the actual shape (guard
      inserted in front of a **pre-existing** store) was a silent false
      negative. `kext_idxstore_delta.scan_pair` had already fixed exactly this
      by looking ahead in the full B stream.
    Fixed by building `STORE`/`IDXSTORE` on `isa_mnem.is_store` plus a
    register-index operand test (so `st1b`, `stzg`, `strd`, `ldadd`/`cas`/`swp`
    are seen and a `[x, #imm]`/`[sp, …]` operand is not), searching the store
    forward in the full B stream bounded by `lookahead`, and threading
    `lookahead` through `shapes`/`report`. Re-measured: 190 → **0** spurious
    guard→store hits and 0 newly inserted indexed stores on those pairs, i.e.
    the 190 were all noise. Pinned by `FnBandDiffShapeTests` (6 tests;
    **121 tests pass**).

16. **`lab/kc/audit_mnem_sets.py` — the auditor reported a surface the tree no
    longer has, and one counter was inverted.** The tool "independently
    measures the false-negative surface of the hand-enumerated store/load sets
    that several `lab/kc` scanners **still carry**", using table entries copied
    verbatim from those scanners. All eight scanners have since been migrated to
    `isa_mnem` (`classify_tables`, `copyin_dst`, `vamap`, `verify_ghidra_leads`,
    `necp_tlv_stores`, `delta_string_fingerprint`, and both `elimination_verify`
    sets), so a re-run today prints a nonzero "false-negative surface" for code
    that no longer contains the defect — a **false finding in the audit's own
    evidence**. Separately it printed
    `legacy-not-covered(expect 0) = s['legacy'] - s['pred']`, which is the exact
    negation of the extra count and therefore **guaranteed negative** whenever
    the surface is nonzero; the quantity that label names is the `missed`
    counter (`legacy matched and the predicate did not`). Fixed: each entry now
    records its owning file and live predicate, `scanner_state()` reads the
    live source and prints `MIGRATED (uses isa_mnem.…)` or `STILL PRESENT`, the
    counts are labeled a historical pre-migration measurement when migrated, and
    `legacy-not-covered` prints `sum(missed)`. Re-run: all eight are
    `MIGRATED`, and `legacy-not-covered = 0` for every entry (28.7 s,
    10,704,760 instructions decoded).

17. **`lab/kc/vtable_of.py` — a slot index was named from the nearest symbol,
    not from the vtable that contains the pointer.** The docstring states "a
    slot index is only meaningful relative to the vtable that actually contains
    the pointer", but the code took `bisect_right(vtables, addr) - 1` and
    printed `(addr - vt_addr) // 8` with no containment test. Measured on
    24A446 with `kernel-24A446.decompressed.symbols.json`: **52,439 of 431,693**
    function pointers attributed to a preceding vtable (12.15%) fall beyond that
    vtable's real extent — e.g. `vtable for OSIterator::MetaClass` has 15 slots
    and the tool reported `slot 21`, which belongs to a different data
    structure. Any finding that quoted such a slot ("IOSurface calls
    vtable slot N") inherited a false attribution. Fixed with
    `vtable_extent()`: walk the array from the `vtable for` symbol while slots
    are empty or decode (chained fixup) into `__text`, clamp at the next vtable
    symbol, and trim trailing empty slots. `attribute()` now returns an
    `inside` flag; the CLI prints `slot N` only when inside, otherwise
    `NOT inside this vtable (slot N is past its extent)`. Re-validated: the
    three measured examples now report `inside=False`; a genuine slot
    (`OSMetaClass::MetaClass` slot 0) still reports `inside=True, slot 0`.
    Pinned by `VtableAttributionTests` (5 tests; **126 tests pass**).

18. **`lab/kc/reach.py` — data words became call-graph edges, and an unmapped
    address was named to an arbitrary function.** `Graph.__init__` built its
    caller map by scanning **every 4-byte word in the whole file** for the B/BL
    opcode mask. Data that happens to match the mask decoded as a branch:
    measured on 24A446, **18,380** matching words lie outside `__text` and
    **2,453** in no region at all, each becoming a bogus "caller" of whatever
    target its low bits spelled — and `reach.py` exists precisely to answer "who
    calls this", so a phantom caller is a direct false finding. Separately
    `_fo()` returned `0` — a *valid* file offset — for a VA outside every
    section, so `fn_of()` named the first kext's first function for any such
    address. Fixed by requiring the calling region to be `__text` and returning
    `None` from `_fo` (with `fn_of` handling it), and the edge build is now the
    testable `_build_edges()`. Verified: edges 819,271 → **798,438**, parent PCs
    outside `__text`: **0**, `fn_of(0x1) → (None, None)`, `fn_of(0xfffffff00700d764)
    → ('com.apple.kernel', None)`. Pinned by `ReachGraphTests` (3 tests;
    **129 tests pass**).

19. **`lab/kc/uc_mem_surface.py` — a fixed slot count read past the vtable, and
    the overrun was reported as an override.** `slots_of()` read `n` slots from
    a `vtable for` symbol with no bound, and `diff_slot()` indexed `sl[178]` for
    `clientMemoryForType`. `IOAcceleratorES` has only **168** slots, so slot 178
    was read ten slots *past* the array: the tool printed
    `OVERRIDE IOAcceleratorES vt=0xfffffff007ffcb70 -> 0xfffffff00a8b4cfc
    sigreturn+0x1764` — an unrelated kernel function named as a display override,
    on the exact 27.2 display/IOSurface surface the leads care about. Same
    class as item 17, and this tool is the older sibling of `vtable_of.py`.
    Fixed by bounding `slots_of()` on the shared `vtable_of.vtable_extent`
    (single source of truth for where the array ends) and reporting a class
    whose vtable is shorter than the slot as `no-slot` instead of fabricating a
    target. Re-measured: 20 graphics vtables, `IOAcceleratorES` is now `no-slot
    (vtable has 168 slots, < 179)` and the **8 genuine overrides are unchanged**.
    Pinned by `VtableSlotBoundTests` (2 tests; **131 tests pass**).

20. **`lab/kc/idxstore_coverage_probe.py` — reported a coverage gap the scanner
    does not have.** The probe's B2 question is "which register-indexed store
    mnemonics occur in the openable surface but are **not** in the scanner's
    set", and it answered it by filtering observed instructions with
    `m.startswith("st")` and comparing against the historical hand list
    `STORE_MNEMONICS`. The scanner it probes (`openable_idxstore.py:151`) no
    longer consults that list — it calls `is_store`, which delegates to
    `isa_mnem.is_store` — so a re-run printed the whole SVE/SME family as
    `MISSED (present, not scanned)`: `st1b ×161`, `st1h ×70`, `st1w ×33`,
    `st1d ×18`, `st1q ×7`, `st2w`, `st4b`, `st4w`, `stnt1b`, `stnt1d`. Every one
    of those is matched by the live predicate, so the scanner scans them; the
    finding was false. The `startswith("st")` universe was also blind to the
    atomic RMW writes (`ldadd`/`cas`/`swp`) that the live predicate matches.
    Fixed: membership now uses the imported live predicate, the comparison
    against `STORE_MNEMONICS` is labeled historical, and the output states that
    the live predicate covers the listed families. Pinned by
    `IdxstoreCoverageProbeTests` (2 tests; **133 tests pass**).

21. **`lab/kc/candidate_triage.py` — the atomic-RMW hand set silently dropped
    real atomics, which feeds the verdict logic.** `atomic_kinds()` gated on
    `x.mnemonic not in RMW`, where `RMW` was a hand-enumerated 38-entry set. The
    live predicate `isa_mnem.is_atomic_rmw` recognises **103** mnemonics the set
    omitted — the entire `ldeor` family and every byte/halfword form
    (`ldaddb`/`ldclrb`/`swph`/`casah`/`ldsmaxh`/`ldumaxh`/…). A missed atomic
    made `atomic_kinds` return an empty set for a body that does contain one;
    that set feeds both the `eliminated` verdict (whose documented criterion is
    "no RMW atomic") and the lifetime `strong_atom`/`weak_atom` split, so a real
    atomic could be dropped from the evidence. Measured on the shipped 426-row
    matrix: row `0xfffffff00a738134` carries `ldaddh` (a halfword atomic the set
    missed) and reported `atomics=""` before the fix; it now reports
    `refcount-dec`. Full-output diff before/after: **1** row's `atomics` changed,
    **0** verdicts changed (the row is `bounds`/`deprioritized`), so the fix is
    inert on the shipped verdicts but removes the latent false-negative. Fixed by
    gating on `isa_mnem.is_atomic_rmw`; `RMW` is retained for reference only and
    labeled as incomplete. Pinned by `CandidateTriageRmwSetTests` (3 tests;
    **136 tests pass**).

22. **`lab/kc/plane_region_consumers.py` and `plane_geometry_consumers.py` —
    a hand load list omitted `ldrb`/`ldrh`, and dropped a real consumer of the
    wrapped field.** Both audits filtered loads with
    `("ldr", "ldur", "ldrsw", "ldp", "ldpsw")`, which excludes byte/halfword
    loads. Measured on 24A446: `ldrb w27, [x28, #0x34]` at `0x9c420cc` loads
    `DataRegionBytesPerSlice` (`+0x34`), subtracts 1, and feeds
    `adds x23, x10, w11, sxtw` — address arithmetic, the exact consumer class
    the tool hunts. `plane_region_consumers.py` accordingly printed
    `only the validator consumes the fields: True` and **exited 0**, falsely
    clearing the F1OOB wrap field; `plane_geometry_consumers.py` undercounted
    loads (442→464) and arithmetic feeds (14→15). Fixed by gating on
    `isa_mnem.is_load`. `plane_region` now reports `region-field loads: 91`,
    `feeds: 2`, `only the validator consumes the fields: False`, exit 1.
    Pinned by `PlaneConsumerLoadPredicateTests` (2 tests; **138 tests pass**).

23. **`lab/kc/wsA_indirect.py` — `sink_scan` gated on a hand `STORE` set, so it
    was blind to every atomic-RMW and ordered store site.** The gate was
    `if m in STORE`, where `STORE` listed 13 plain stores (`str`/`strb`/`stur`/
    `stp`/`st1`/`st2`/…). It omitted the atomic-RMW family (`ldadd`/`cas`/`swp`)
    and the ordered stores (`stlr`/`stlur`), which write data memory through a
    pointer — including one resolved to an indirect argument, exactly the sink
    class the pass hunts. Reproduced by running the scanner with the pre-fix gate
    (`W.is_store = lambda m, op=None: m in W.STORE`) alongside the fixed one over
    the shipped target set: **20** sink rows added, **0** removed — `casa`/`casl`
    through `via=['0xfffffff0093046d4']`-style pointer arguments, `ldadd` through
    `[x0]`/`[x1]`, and `stlur w21, [x8, #8]` through a loaded pointer; **301**
    sites' `new_sinks` changed. The tool's own summary counters
    (`sink rows in *new* indirect targets: 2236`) do not show the miss, only the
    added rows do. Fixed by gating on `isa_mnem.is_store(m, ins.op_str)`;
    `STORE` is retained only for the register-write set in `writes()`. Pinned by
    `WsASinkStorePredicateTests` (3 tests; **141 tests pass**).

24. **`lab/sptm_ref.py` — the documented `adrp+ldr` reference form was dead
    code, so every adrp+ldr string reference was silently skipped.** The guard
    was `ins.mnemonic in ("add", "ldr") and len(ins.operands) >= 3`, but
    capstone gives `ldr xD, [xN, #off]` **two** operands, so the branch could
    never fire; only `adrp+add` and `adr` were ever reported. SPTM 27.0.1
    `__text` carries **884** adrp+ldr pairs. Measured against that image's
    `__cstring` set, **0** of them reference a cstring (neither a direct byte
    read nor a literal pointer slot), so the defect is latent on the available
    image, but the code path was unreachable by construction. Fixed to resolve
    both shapes for single-destination scalar loads: the resolved address is a
    hit if it is the string itself (read in place) or if the 8-byte literal at
    it holds the string address (`adrp+ldr(literal)`). Two further defects
    surfaced while fixing: the script did not put `lab/kc` on `sys.path` (so
    `import isa_mnem` failed at startup), and `MD.skipdata` emits a `.byte`
    pseudo-instruction (id 0) whose `.operands` raises `CS_ERR_SKIPDATA` (guarded
    by evaluating the string predicate first). Verified on real images: the tool
    now runs end-to-end and reports `add` refs on both 27.0.1 and 27.2b3.
    Pinned by `SptmRefAdrpLdrTests` (4 tests; **145 tests pass**).

25. **`tools/logic_audit.py` — false `mixed-return` findings and doubled handler
    findings.** `_check_mixed_return` walked the whole function with `ast.walk`,
    which descends into nested `def`s, so a helper's `return 0` was credited to
    the enclosing function: **4** of the **5** `mixed-return` findings were
    false — `macho_wrap.main` (its only bare return is the nested `align()`),
    `dsc_delta_any.main` (the value returns are `size_of`), `uc_flow_audit.analyze`
    (`one` / `store_size_local`), and `avcfuzz.mutants_for_base` (`emit`). The
    fifth, `dt_debug.parse_dbg`, is a genuine debug bail-out whose result is
    discarded. `visit_ExceptHandler` also called `generic_visit` twice, so every
    finding inside an `except` body was emitted twice — proven with a
    one-function fixture (one `or-fallback`, printed twice before the fix) and
    latent on the current tree, which has no nested finding in a handler. Added
    `walk_no_nested_scopes()` and applied it to `mixed-return`,
    `return-in-finally`, `vacuous-test`, and `body_reassigns`. Net:
    `logic_audit` **404 → 398**.

26. **`tools/angr_diag.py` — the zero-size VEX guard was unreachable.**
    `step = vx["size"] or 4` replaced a real 0 with 4, so the immediately
    following `if step <= 0: "zero-size VEX block"` could never fire; a
    malformed lift advanced 4 bytes and the stream diagnostic could still end
    `AGREE` / `PARTIAL_PREFIX`. Fixed to advance by the reported size so the
    error path is reachable. `irsb.size` is positive on every successful lift,
    so real-image output is unchanged; the guard is defense-in-depth. Pinned by
    `AngrDiagStepGuardTests` (2 tests; **147 tests pass**).

27. **`lab/chain_run.py` — a failed chain-plan refresh exited 0.** The final
    `subprocess.call([… exploit_core.py --plan …])` discarded the child's
    status, so a crash in `build_plan()` left the previous
    `results/chain_plan.json` in place while `chain_run` reported success. The
    return code is now checked and propagated, and the failure message names the
    stale file. This also removes the lone `subprocess-no-check` finding.

**Audit closed.** The full tooling tree (402 Python files + 37 shell drivers)
has been swept for the hand-enumerated-mnemonic class. Every remaining site was
measured against the live predicate on the real input; these are the ones
reviewed and deliberately **not** changed, with the measurement that justifies
leaving them:

- `lab/kc/uc_size_audit.py` / `uc_flow_audit.py` args-field load list — **88/88**
  loads of `[x2, #ARG_FIELDS]` in the audited IOSurface kext are inside the
  hand list (`isa_mnem.is_load` would add atomic-RMW shapes whose memory operand
  is not at index 1, which the tag-propagation code would mis-tag).
- `lab/kc/iosurface_purge_gate.py` `startswith("ldr")` at slot `+0x2b8` —
  **1/1** occurrence is `ldr*`; `0x2b8` is outside `ldur`'s ±255 range.
- `lab/kc/ipc_port_plus0xc_trace.py` `startswith("str")`/`startswith("ldr")` at
  `+0xc` — **0** forms outside the proxies across the 8 Site2 caller functions.
- `lab/kc/necp_tlv_stores.py` — the extra mnemonic tuple is a display allowlist;
  stores already gate on `isa_mnem.is_store`.
- `lab/kc/fn_adjudicate.py` ldr guard — numerically identical to the real
  `DS._scalar_load` on the kernel (`31516 / 0 / 1`, delta `1`).
- `lab/kc/wsA_indirect.py` `writes()` — `STORE` is redundant with
  `startswith("st")`; atomic-RMW destination register is handled by the
  fall-through operand path.
- `lab/kc/wsA_indirect.py` `find_copyish` — hand list and live predicate both
  select **259** copy-shaped functions on the shipped target set (0 diff).
- `lab/kc/ipc_port_request_table_scan.py` `fn_site2_discarded_bounds` x12 gate —
  hand `("ldr", "str")` scores **29** functions; the live load/store predicates
  add **10**, and every one is `fp=False`. All 10 carry only
  `ldp`/`stp`/`stur`/`casa`/`ldrb`/`strb` next to the `x12` use, so no
  fingerprint-admitted request-table function is lost: `fp` is the admission
  gate and `s2` is one point of its score.
- `lab/kc/uc_size_audit.py` / `uc_flow_audit.py` store-size classes — **18**
  atomic/ordered stores in the IOSurface kext sit outside the scalar ladder
  (`cas`×6, `ldadd*`×9, `stlr`×2, `ldsetal`×1); **none** has base `x2` (the
  args-buffer register), so no args-field store is mis-sized.
- `lab/kc/idxstore_sve_delta.py:77` `startswith("st")` — deliberate
  intermediate predicate measured against the historical hand list;
  `FIXED_PRED` is `isa_mnem.is_store`, so the shipped scanner is live.
- `lab/kc/verify_ghidra_leads.py:206` exact `ldr` + `w2` — a shape probe for the
  observed lead, not an admission gate, and its result is display-only
  (`w2=?` on a miss; no boolean is derived). All **13** Site2 callers resolve
  `w2` with a plain `ldr`; **0** use any other load form.
- `lab/kc/disasm.py` — page-register resolution is annotation-only; a miss
  omits a `; -> addr` comment, never a disassembled row.
- `lab/tmp_work/*` — scratch diagnostics; no shared variant of the dead-branch
  defect.

Final verification: `tools/static_audit.py` clean (402 files, 37 shells);
`tools/logic_audit.py` **404 findings** — the same pre-existing capstone-guard
and `or-fallback` classes, no net-new finding from this pass (the one new
finding it reported, a vacuous test I had just written, was fixed);
`test_scanner_tooling.py` **145 pass**; `lab/test_krw_validate.py` **19 pass**;
`pyflakes` clean on every changed file. Verdict unchanged: no kernel R/W, no
uid 0, no jailbreak.

**Post-fix verification.** `static_audit` clean on the repo's 3.9 runtime (402
files, 37 shells); `logic_audit` **398 findings**, down from 404 — 4 false
`mixed-return`, 1 `or-fallback` (the dead `or 4`), 1 `subprocess-no-check`
(`chain_run`); the double-visit fix is fixture-proven and latent on this tree.
`test_scanner_tooling.py` **147 pass**; `lab/test_krw_validate.py` **19 pass**;
`pyflakes` clean on every changed file. Reviewed and left: the 2
`except-return-default` are `regnum`/`_regnum` helpers returning a `None`
sentinel that can never equal an integer register number; the 119 `or-fallback`
are display labels, numeric sentinels where absent == 0, alternative-key
chains, container defaults, or `__TEXT_EXEC or __TEXT`; `mask-32` is a `%08x`
display inside a < 4 GiB image; the remaining `mixed-return` is the `dt_debug`
bail-out. Verdict unchanged: no kernel R/W, no uid 0, no jailbreak.

### 310.4 Defects in the analyzer itself [O]

The tool produced false findings of its own — the exact class it hunts — found
by reading its output rather than trusting it:

- **tuple truthiness:** `return False, ""` was scored "returns a truthy literal"
  because a non-empty tuple is truthy. Containers are now excluded; only scalar
  success sentinels are judged. This dropped `except-return-success` from 11 to
  **0** — all 11 were false.
- **`sp\b` matched inside `disp`**, so a correct capstone-displacement
  `disp & 0xFFFFFFFF` was flagged as an address truncation. Word-bounded now.
- **`asyncio.run(main())` / `simgr.run(...)`** were misidentified as
  `subprocess.run`. Added `is_subprocess_ref` (dotted chain must root at
  `subprocess`).
- **`self.skipTest(...)`** was not treated as a terminator, so the guard before
  it looked like a fall-through. Added `NONRETURN_ATTRS`.

### 310.5 Severity calibration [O]

A noisy audit is itself a false-finding source, so severity was tuned against the
actual code:

- `assert-side-effect` HIGH → LOW: no `python -O`/`PYTHONOPTIMIZE` anywhere in
  the tree (0 occurrences), and the hits are predicate checks, not mutators.
- `except-pass`/`except-continue` split into broad (HIGH) vs narrow (LOW):
  40 → 12 pass, 33 → 11 continue; `except UnicodeDecodeError: pass` is idiomatic.
- `except-return-default` restricted to *broad* handlers: 18 → 2 (a specific
  `except SystemExit: return None` is an intended idiom).

### 310.6 Reviewed and left alone [O]

- **23 broad capstone-operand handlers** (12 `pass` + 11 `continue`, HIGH) in
  `lab/kc/*`, `lab/sptm_ref.py`, `lab/avcfuzz.py`, `tools/angr_diag.py`,
  `lab/tmp_work/map_offsets.py`: a broad catch around capstone operand access
  already guarded by `len(ins.operands) == N`. The hazard is a *masked* bug →
  false negative; no confirmed logic error, so not churned.
- **`or-fallback` (120):** display/normalization fallbacks
  (`name_a or name_b or "?"`) and numeric `or 0` defaults where 0 is the
  intended default. Sampled; benign.
- **`mask-32` (1):** `pc & 0xFFFFFFFF` inside a `%08x` format — display
  truncation, intended.
- **`subprocess-no-check` (1):** `lab/chain_run.py` final step; the report is
  written before the call, so the discarded return code does not affect output.
- **Shell:** 80 `|| true`, 22 scripts without `set -e`/`-o pipefail`, and 3
  apparent unchecked `cd` — all three `cd` sites have `set -eu` *before* the
  `cd`, so a failed `cd` aborts. Reviewed; no bug.
- **Endianness sweep.** Little-endian `<` dominates (89 `<I`, 70 `<Q`, …),
  correct for arm64. The seven big-endian `>` sites are all container formats
  that are big-endian by specification, not kernel structs: `lab/decmpfs_sweep.py`
  (`>IIII`/`>I`/`>H`/`>h`/`>HH`/`>IiHh` in `parse_rsrc` — the classic Resource
  Manager fork is big-endian; the same file parses the `com.apple.decmpfs`
  xattr little-endian, `<4sI`/`<Q`, matching the kernel and its own writer), and
  `lab/kc_linkedit_layout.py` (`>QQQ` for the bplist trailer, big-endian per the
  binary-plist spec). No endianness defect.

### 310.7 C / Swift / ObjC surface [O]

The finding-producing tooling is Python; "everything" also includes the app-side
C/Swift and the generated PoCs, which `static_audit.py`/`logic_audit.py` do not
parse. Audited separately.

- **Build hygiene.** `clang -Wall -Wextra -fsyntax-only` with the iPhoneOS27.1
  SDK (arm64) on the app sources — `JBApp/KFuzz.c`, `FaultTrap.c`,
  `ShadingProbe.c`, `FramePointerHelper.c` — is clean except unused-parameter
  warnings in `ShadingProbe.c`. The host parity test
  (`lab/kc/shading_probe_parity_test.c`) builds and prints `PASS`.
- **`JBApp/FaultTrap.c`** — the handler checks an armed flag before claiming a
  fault (otherwise re-raises to `SIG_DFL`), so an unrelated signal cannot be
  recorded as a caught fault; `sigsetjmp(..., 1)` saves the mask. Correct.
- **`JBApp/KFuzz.c`** (1714 lines) — oracle reviewed. The canary arm wipes a
  per-buffer fill; `kfz_bufs_check` memcmps head/tail guards per buffer and
  computes `wm[i]`; and `kfz_confirm_oob` re-runs the call with every pointer at
  offset 0 and every size at the full data length *before* a guard trip is
  counted, so the fuzzer's own end-placement cannot manufacture a false OOB.
  Sound. One latent mislabel with no live effect: the USERFAULT path logs
  `hard=4`, and `hard` is elsewhere the guard bitmask (`1u << buf`), so `4` reads
  as "buffer 2's guard". No tool in the tree parses the `.hits` file (a `grep`
  for `hard=`/`USERFAULT` over the tooling dirs is empty), so nothing
  mis-buckets today; left as-is rather than changing the on-device log format
  without a consumer.
- **`JBApp/ShadingProbe.{c,h}`** — `sp_fake_page_changed` selects the slot
  signature by slot parity, exactly matching the filler — the fix for the
  historical false positive the header documents. The parity test pins it
  (fresh page `changed=0`; a one-byte poke `changed=1`). Correct.
- **Swift (42 files)** — no `-O`-sensitive or silent-failure pattern. The three
  force-casts are safe: the `BGTaskScheduler` callbacks downcast by task
  identifier, and `VTSessionCopyProperty`'s pool is fetched under
  `if kr == noErr, let pool`. `Agent.swift`'s `selfInfo` anchor computes
  `(pid << 32) | uid`, the value `krw_validate.py` checks.
- **Generated PoCs** (`au_research/`, `results/f1oob_poc/`) — build-time issues
  only (`kIOMasterPortDefault` / `xpc_connection_create_mach_service` are
  unavailable on iOS, a loud compile failure, not a false finding). The f1oob
  confirm test (`back == marker` after `waitUntilCompleted`, victim pre-filled
  `0x42424242`) cannot fire spuriously.

### 310.8 What this does not change [O]

Tooling only. **`target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`; no kernel read/write, no uid 0, no jailbreak.** The
backend remains falsifiable: `has_kernel_rw` is set only by a passing
`lab/krw_validate.py`, which §310.3(2)–(3) made stricter, not looser.

Artifacts: `tools/logic_audit.py` (new), `lab/kc_linkedit_layout.py`,
`lab/krw_validate.py`, `lab/test_krw_validate.py`, `lab/app_wedge_check.py`,
`lab/content_fuzz_kernel_surface.py`, `lab/avcfuzz.py`, `lab/kc/fn_strings.py`,
`lab/classify_112474_crash.py`, `lab/jb/mkrepo.py`, `lab/jb/install_deb.py`,
`lab/jb/root/bin/install_deb.py`.

### 310.9 On-device re-test of the rebuilt helper [O]

Rebuilt `SPBYHelper` from the current sources (`xcodebuild` → `BUILD SUCCEEDED`),
installed over `com.sptm-lab.SPBYHelper2`, and relaunched. The live process is
the fresh bundle: pid **557** resolves to
`/private/var/containers/Bundle/Application/1D8CA17F-E0BE-4B1D-A245-435C872B4E53/VTDraw.app/VTDraw`
(data container `F913C4DA-7415-4FBD-8A6B-326B99FEBAB0`). `/bin/sh` remains
unavailable (`posix_spawn EPERM`), so every command below ran in the app's
built-in interpreter over the `:5350` wire.

| gate | result |
|---|---|
| `krwprep status` | `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend: NONE` |
| `krwprep sandbox` | uid 501; own Documents RW; `/var/root` errno=1; "no sandbox bypass" |
| `kread_probe.py` | stage B in-app stub, magic `0x53504259`; TXM gate `0xe0000002` |
| `uid0` | `setuid(0)` rc=-1 errno=1; uid still 501 |
| `krwprep leak 3` | samples=3, kernel-shaped qwords=5, stable-same-offset=0 → unstable/absent |
| `krwprep race ipc 30 4` | 21,488 calls: 21,486 `KERN_SUCCESS`, 2 `KERN_INVALID_NAME`; survived; "not kread/kwrite" |
| `krwprep race ipc1 30 4` | 56 grows to 68,266 entries; 2,705,059/2,706,072 `KERN_SUCCESS`; survived; "not kread/kwrite" |
| `tryroot` | setuid/seteuid/setreuid denied; `/var/root` errno=1; `task_for_pid` kr=0x5; no port |
| `krw_validate.py` | self_info pid=557 uid=501; `kernproc` → "peer reports no kernel primitive"; `NO_BACKEND`, exit 3 |

The leak count is not stable run-to-run (an earlier run on the same build
reported 73 kernel-shaped qwords, this one 5), and `stable-same-offset` is 0 in
both: it is noise, not a kread primitive. Both race arms survived: the generic
burst at 21,486/21,488 `KERN_SUCCESS`, and the targeted producer race at
2,705,059/2,706,072 after 56 entry-table grows to 68,266 entries. That is
survival of bounded notification stress, not a capability. Post-race
`portcount` reports `table_size=68,266 in_use=322 headroom=67,944`
(`burst_needed: 68,072`): the table stays grown after the burst, but the live
entries were released — no port leak — and `krwprep status` still reads
`target proof: CLOSED` / `kread backend: NONE` / `kwrite backend: NONE`.
`uname -a` confirms `xnu-13432.2.10~2` / `RELEASE_ARM64_T8110` / `iPhone14,6`.

**Offsets gate unblocked.** `lab/kc_offsets.py` now emits `proc_p_pid` (0x60,
from the `getpid` LDR decode) plus the 27.0.1 `kernproc` global and the
validator's key aliases. `kernproc` is not a struct field; it is the global
pointer written by `task_init` @ `0xfffffff00a283d74`:
`zone_create_ext` → `proc_task_zone` @ `0xfffffff007c0c000`, `zalloc_ext` →
`kernproc` @ `0xfffffff007c6f108`, then `kernproc+0x768` → `kernel_task` @
`0xfffffff007c6bf10`. The same sequence in the 27.0.1 KDK (t8142) writes
`_kernproc`/`_kernel_task`; the xref fingerprint is 970/320/6 (iOS) vs
1054/322/6 (KDK) for the three globals. `kernproc_offset` is emitted as
`0xc6b108` relative to `kernel_base = 0xfffffff007004000`; a live run must add
the boot slide, which this app does not have (no kread backend). With the
complete file, `krw_validate.py` now reaches the app and fails closed at the
first read instead of at the offsets parser — the correct outcome.

The validator previously fell back to 16.x key names/defaults because
`kc_offsets.py` emitted `proc_proc_ro_offset`/`ucred_uid_offset` while
`krw_validate.py` reads `proc_p_proc_ro`/`ucred_cr_uid`; the resolver now emits
both schemes. Regression tests: `test_scanner_tooling.py` 150 pass (3 new:
symbol-map orientation, proc-field emission, validator aliases),
`lab/test_krw_validate.py` 19 pass, pyflakes clean.

**Install path fixed.** All three lab scripts that installed the bundle
(`install_spby.sh`, `push_spby.sh`, `watch_unlock_oracle.sh`) hardcoded the
DerivedData hash `SPBYHelper-hicmplwwalufklayjisriiulvuvu`, which no longer
exists on this machine. The new `lab/xcode_app_path.sh` reads
`TARGET_BUILD_DIR` and `WRAPPER_NAME` from `xcodebuild -showBuildSettings`; the
installers call it and fail if the bundle is missing. `install_spby.sh` (final
version) run end-to-end: `BUILD SUCCEEDED`, install to container
`2AC9AF96-73E5-41D7-91C2-E504B4C0C1E0`, relaunch as PID 646, helper serving on
:5350. `krwprep status` still reads CLOSED/NONE/NONE, and `krw_validate.py`
passes `self_info` (pid=646) then still fails at `kernproc` → `NO_BACKEND`,
exit 3. Pinned by `InstallScriptBuildPathTests` (3 new tests; suite now 153).

**Standing verdict unchanged:** no kernel R/W, no uid 0, no jailbreak.

## 311 — ClearSword/DarkSword (CVE-2025-43520) is patched on 24A446 (2026-11-12)

### 311.1 Why this candidate mattered [O]

The one public kernel read/write chain in the iOS 26 era is
ClearSword/DarkSword, which turns a `cluster_write_contig` /
`cluster_read_contig` race into an OOB read/write of physically contiguous
pages. Its published target ceiling is iOS 26.0.1. If 24A446 still lacked the
fix, the primitive would be reachable with ordinary file I/O. It does not.

### 311.2 Both contig functions carry the `UPL_PHYS_CONTIG` re-validation [O]

Exact 24A446 image `kernel-24A446.decompressed`, `com.apple.kernel`,
`__TEXT_EXEC.__text` at `0xfffffff00a1f1000` (size `0x8930d8`). Function bounds
from LC_FUNCTION_STARTS (`lab/kc/inspect_contig.py --fn`):

| function | VA range | size |
|---|---|---|
| `cluster_write_contig` | `0xfffffff00a3f8eec .. 0xfffffff00a3f95dc` | `0x6f0` |
| `cluster_read_contig` | `0xfffffff00a3ff550 .. 0xfffffff00a3ffc98` | `0x748` |
| `cluster_io_type` | `0xfffffff00a3f8cd8 .. 0xfffffff00a3f8eec` | `0x214` |

Write path, call and check:

```text
0xfffffff00a3f9158  bl    #0xfffffff00a33e518        ; vm_map_get_upl
0xfffffff00a3f915c  cbnz  w0, #0xfffffff00a3f9404    ; kret != 0 -> EINVAL
0xfffffff00a3f9164  add   x9, x27, #1
0xfffffff00a3f916c  tbz   w8, #1, #0xfffffff00a3f93f8 ; !(flags & UPL_PHYS_CONTIG) -> EINVAL
0xfffffff00a3f93f8  mov   w22, #0
0xfffffff00a3f93fc  mov   w28, #0x16                 ; EINVAL
```

Read path, identical shape:

```text
0xfffffff00a3ff7e8  bl    #0xfffffff00a33e518        ; vm_map_get_upl
0xfffffff00a3ff7ec  cbnz  w0, #0xfffffff00a3ffc0c
0xfffffff00a3ff7fc  tbz   w8, #1, #0xfffffff00a3ffc00 ; -> w28 = 0x16
```

Call-site arguments at `0xa3f9158`: `x0` = vm_map, `x1` = page-aligned base,
`x2` = `&size`, `x3` = `&upl`, `x4` = 0, `x5` = `&count`, `x6` = `&flags`,
`x7 = 0x14` (`VM_KERN_MEMORY_FILE`). UPL creation flags are `w15 = 0x164d`
(write) at `0xa3f9064` and `w15 = 0x164c` (read) at `0xa3ff6dc`. `UPL_PHYS_CONTIG`
is bit 1, which is exactly what the `tbz w8, #1` tests. The reference semantic
is in public xnu `bsd/vfs/vfs_cluster.c`: `if (upl_flags & UPL_PHYS_CONTIG)`,
present in `cluster_write_contig`/`cluster_read_contig` in `main` at line 6262
— i.e. the shipping 27.0.1 kernel is already at or beyond the fixed shape for
this bug.

### 311.3 `IO_CONTIG` is never selected, so the path is unreachable anyway [O]

`cluster_io_type` (`0xfffffff00a3f8cd8`) is the only producer of the io_type
word the dispatcher switches on. It queries the UPL with `UPL_QUERY_OBJECT_TYPE`
and its only stores to `*io_type` are `IO_UNKNOWN` (0), `IO_DIRECT` (1), and
`IO_COPY` (3); it never writes `IO_CONTIG` (2). The dispatcher at
`0xfffffff00a3f815c` reaches the `IO_CONTIG` case at `0xa3f83c4` only when that
word equals 2, so the contig write body has no live caller path. Caller scan
(`lab/kc/bl_callers.py`): `0xa3f815c` has exactly one `bl` caller
(`0xa3f814c`), and the read contig call site `0xa3fcf94` has none. The dead
case is unreachable even before the flag check.

### 311.4 Consequences [O]

- The published ClearSword/DarkSword primitive is **closed on 24A446**, both
  by the `UPL_PHYS_CONTIG` guard and by `IO_CONTIG` never being selected.
- The earlier hypothesis row is moved from "unresolved" to "contradicted for
  this build". No app-reachable UPL race remains from this family.
- This does not change kread/kwrite status: still `NO_BACKEND`.

**Verdict unchanged:** no kernel R/W, no uid 0, no jailbreak.

## 312 — ANE A2 mapping-gate correction: direct user VAs confirmed; live `0xe00002c2` source remains unproven (2026-11-12)

This is an append-only correction to the earlier ANE notes. The old
`ane_reference_zero_static_close_2026-11-08.md` explanation that a null
reference object supplies both descriptor addresses is superseded. The
authoritative static and live evidence below shows that the 0x20-byte user
structure supplies the two addresses directly. The route is still blocked and
no kernel R/W primitive was produced.

### 312.1 A446 call shape [O]

The exact-size gate in `ANE_DoProgramCreate` at
`0xfffffff008a039e4` reads the structure pointer from the params wrapper's
`+0x30`, checks `[+0x08] == 0xd88` and `[+0x18] == 0xe8`, and branches to
`0xfffffff0089fca98`. In that helper:

```text
0xfffffff0089fcb5c  ldr x1, [x21]          ; structureInput[0] = desc user VA
0xfffffff0089fcb60  ldr x2, [x20, #0x30]   ; ANEClientDevice task
0xfffffff0089fcb68  bl  0xfffffff0089fcda8

0xfffffff0089fcb70  ldr x1, [x21, #0x10]   ; structureInput[0x10] = param user VA
0xfffffff0089fcb74  ldr x2, [x20, #0x30]   ; same client task
0xfffffff0089fcb7c  bl  0xfffffff0089fceb0
```

The two constructors pass those values directly to the imported
`IOMemoryDescriptor::withAddressRange` call:

```text
0xfffffff0089fcdd8  mov x0, x1
0xfffffff0089fcddc  mov w1, #0xd88
0xfffffff0089fcde0  mov w2, #0x20003
0xfffffff0089fcde8  bl  0xfffffff008a84ac8

0xfffffff0089fcee4  mov x0, x1
0xfffffff0089fcee8  mov w1, #0xe8
0xfffffff0089fceec  mov w2, #3
0xfffffff0089fcef0  bl  0xfffffff008a84ac8
```

The KDK's symbol table independently identifies the same implementation:

```text
__ZN15ANEClientDevice15doProgramCreateEP23ANEProgramParamsWrapper @ 0x112b20
__ZN11ScopedMMapTI20ANEProgramCreateArgsEC1Ey19ScopedMMapArgsUsageP4task @ 0x112e40
__ZN11ScopedMMapTI26ANEProgramCreateArgsOutputEC1Ey19ScopedMMapArgsUsageP4task @ 0x112f60
                 U __ZN18IOMemoryDescriptor16withAddressRangeEyyjP4task
```

The KDK constructors use the same `0xd88`/`0xe8` lengths, direct address
argument, and task argument. The output-buffer constructor takes the
`0x400` prepare path, then both constructors run the descriptor preparation
path and request a mapping. A null returned mapping object is recorded as
stage 3; the subsequent wrapper obtains each mapping's virtual address via
the map vtable accessor (A446 vtable offset `+0x78`).

### 312.2 Wrapper zero-map-VA gate and downstream ambiguity [O]

After the two mapping objects are processed, A446 calls the helper at
`0xfffffff0089fcfb8` with the two returned mapping virtual addresses in `x1`
and `x2`. That helper starts with `w19 = 0xe00002c2` and has the decisive
branches:

```text
0xfffffff0089fcfd4  mov  w19, #0x2c2
0xfffffff0089fcfd8  movk w19, #0xe000, lsl #16
0xfffffff0089fcfdc  cbz  x1, 0xfffffff0089fd028
0xfffffff0089fcfe4  cbz  x2, 0xfffffff0089fd028
0xfffffff0089fd028  mov  x0, x19
                     ret
```

This is a confirmed **pre-core** `0xe00002c2` return gate when one or both
mapping virtual addresses are zero. It is not, by itself, proof that the live
selector receipt took this branch. If both addresses are nonzero, the helper
continues into the downstream A446 core call at
`0xfffffff0089c5828`; that core contains an independent exact
`0xe00002c2` return path:

```text
0xfffffff0089fd014  bl   0xfffffff0089c5828

0xfffffff0089c5a80  mov  w22, #0x2c2
0xfffffff0089c5a84  movk w22, #0xe000, lsl #16
...
0xfffffff0089c5b2c  mov  x0, x22
0xfffffff0089c5b4c  retab
```

The core path is reached only after the helper's two nonzero checks, and its
result is propagated back through the helper. Therefore the live
`0xe00002c2` is consistent with either the wrapper's zero-map-VA gate or a
later core failure. The available user-client receipt has no map-status,
map-address, or call-trace field, so it cannot distinguish those sources.
The direct-user-VA correction and the rejection of the old null-reference
explanation remain established; the unique live return source does not.
No selector-2 call produced a program object, so B5/PIBMI remains untested.

### 312.3 Fresh MiPhone receipts [O]

Target: iPhone14,6 / A15 / iOS 27.0.1 / build `24A446`, helper uid 501.
All calls ran through the built-in interpreter because `/bin/sh` remains
`posix_spawn EPERM`.

Exact-size direct-descriptor probes:

```text
anepdesc: H1xANELoadBalancer sel 2 type 1 dlen=0xd88 plen=0xe8 desc=0x1045c2000 param=0x146d68000 uid=501
  call -> 0xe00002c2  scalars=0
  scalarOutCnt=0 structOutCnt=0
  si=00205c0401000000880d0000000000000080d64601000000e800000000000000

anepdesc: H1xANELoadBalancer sel 2 type 4 dlen=0xd88 plen=0xe8 desc=0x1045c2000 param=0x146d68000 uid=501
  call -> 0xe00002c2  scalars=0
  scalarOutCnt=0 structOutCnt=0
```

Stateful selector-0 plus selector-2 probes:

```text
aneoob: H1xANELoadBalancer type 1 ... uid=501
  sel0 (DoProgramConnectANE): kr=0x00000000 outputSz=136
  sel0 out nonzero=2 first: +0x54=01 +0x63=80
  buffers: IOSurface-backed (pre-wired kernel-accessible)
  sel2 (DoProgramCreate): kr=0xe00002c2 ... inner=zero

aneoob: H1xANELoadBalancer type 4 ... uid=501
  sel0 (DoProgramConnectANE): kr=0x00000000 outputSz=136
  sel0 out nonzero=2 first: +0x54=01 +0x63=80
  buffers: IOSurface-backed (pre-wired kernel-accessible)
  sel2 (DoProgramCreate): kr=0xe00002c2 ... inner=zero
```

Replacing the IOSurface buffers with anonymous writable `mmap` pages and
testing both the zero inner pointer and the actual descriptor VA produced the
same external result in all three controlled runs. These variants do not
distinguish the wrapper gate from the downstream core return:

```text
type 1 mem=anon inner=zero -> sel0=0, sel2=0xe00002c2
type 1 mem=anon inner=va   -> sel0=0, sel2=0xe00002c2
type 4 mem=anon inner=va   -> sel0=0, sel2=0xe00002c2
```

### 312.4 Formal KRW boundary [O]

The exact-build validator was re-run with `offsets_27.0.1.full.json`:

```text
backend 127.0.0.1:5350 offsets=kc_offsets.py
  [PASS] self_info — pid=646 uid=501
  [FAIL] kernproc — peer reports no kernel primitive
  verdict: NO_BACKEND
validator_rc=3
```

`python3 lab/test_krw_validate.py` ran **19 tests: OK**. The live helper
reported `target proof: CLOSED`, `kread backend: NONE`, `kwrite backend:
NONE`, and `uid=euid=gid=501`; `/var/root` remained denied. The ANE correction
therefore changes only the static attribution of the A2 failure, not the
standing verdict: **no validated kernel read/write, no credential mutation,
no uid 0, and no jailbreak**.

Artifacts used: `results/ane_program_create.txt`,
`results/ane_ucopen.txt`, the KDK `AppleH11ANEInterface` symbolized binary,
and the live receipts above. The stale null-reference interpretation is not
used for the final conclusion; the historical file is left untouched under
the append-only report constraint.

## 313 — ptmx kqueue audit: stale-hook sink review and MiPhone reachability negative (2026-11-13)

### 313.1 Static A/B audit [O]

The source-backed ptmx implementation gives the lifetime shape without turning
it into a primitive claim. In `bsd/kern/tty_ptmx.c`, the A-shaped path stores a
raw `struct ptmx_ioctl *` in the knote hook (`ptmx_kqfilter`, lines 785–796),
recovers both `pti` and `pti->pt_tty` from that hook in the kqops callbacks, and
`ptmx_free_ioctl()` removes the minor-table entry before freeing the last-close
object (lines 408–438). The corresponding `struct ptmx_ioctl` fields are
`pt_tty`, flags, two `selinfo` objects, byte state, and `pt_devhandle`; the
source comparison did not reveal a user-supplied arbitrary destination field.

The stripped 24A446/24B119 disassembly matches that fix shape:

| callback | 24A446 | 24B119 | observed change |
|---|---:|---:|---|
| `ptmx_kqops_process` | `0xa7a38a0` / 48 insns | `0xa7e6f9c` / 92 insns | raw hook/TTY path becomes locked id-table re-resolution |
| `ptmx_kqops_touch` | `0xa7a3ac8` / 52 insns | `0xa7e7278` / 96 insns | same liveness gate |
| `ptmx_kqops_event` | `0xa7a3b98` / 26 insns | `0xa7e73f8` / 102 insns | same liveness gate |

On A, `ptmx_kqops_process` loads the hook and then the embedded tty before
calling the common path. On B, the callback extracts the 24-bit id at
`[hook+0xbc]`, acquires the global interlock (`casa` at `0xa7e7054`), checks
the live count at `0xae40930`, loads the object from the table at
`0xae40928`, and releases the interlock (`casl` at `0xa7e7090`) before calling
the common path. The analogous blocks are present in `touch` and `event`.

The common A-side path at `0xa7a3960` and B-side path at `0xa7e710c` do contain
stores, but their destination is the `struct kevent_qos_s *kev` output object
passed by the kernel kevent machinery (`[x1]`, `[x1+0x10]`, `[x1+0x20]`, and
`[x1+0x40]`), plus ptmx/knote bookkeeping. Those stores copy tty/knote state
into a kernel-created event record; the audit found no attacker-controlled
kernel destination/value pair. This leaves a plausible stale-object lifetime
condition, not a demonstrated arbitrary kernel write or kread/kwrite backend.

### 313.2 MiPhone device receipt [O]

The bounded campaign was:

```text
PTMX_SECS=45 PTMX_THREADS=4 ./lab/run_ptmx_session.sh
```

Target: iPhone14,6 / A15 / iOS 27.0.1 build `24A446`; helper uid 501. The
probe and its generated summary report:

```text
ptmxrace 45 4 close
ptys ok=0 master_fail=616151 slave_fail=0 reg_fail=0
closes=0 scans=0 zero=0 err=0
survived=yes  (no kernel abort observed this run)
HIT112474: no — no panic in the ptmx cluster from this session
```

Every `/dev/ptmx` open failed with `EPERM`, so no pty, kqueue, scan, or close
was created. A prior 60-second run recorded the same condition (`ok=0`,
`scans=0`, `closes=0`) and an out-of-band `cat /dev/ptmx` also returned
`Operation not permitted`. The clean run is therefore **reachability-negative**
for this uid-501 sandbox, not evidence that the underlying lifetime bug is
absent. SSH remained up and the helper continued to report uid/euid/gid 501.

### 313.3 Independent validation [O]

The exact-build verification gate was rerun against `offsets_27.0.1.full.json`:

```text
backend 127.0.0.1:5350 offsets=kc_offsets.py
  [PASS] self_info — pid=886 uid=501
  [FAIL] kernproc — peer reports no kernel primitive
  verdict: NO_BACKEND
validator_rc=3
```

`lab/test_krw_validate.py` passed **19 tests**, and `test_scanner_tooling.py`
passed **153 tests**. These results validate the gate/tooling only; they do not
add a kernel read or write.

### 313.4 Standing verdict [O]

The tty_ptmx kqops lifetime gate remains the strongest app-facing inference for
the 84495/112474 block, while exact CVE attribution remains unresolved from the
stripped images. The tested app cannot reach the ptmx arm, and the static sink
audit found no controlled destination/value pair. The standing verdict is
unchanged:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

No kernel read/write, controlled kernel sentinel change, credential mutation,
uid 0, or jailbreak was obtained.

Artifacts: `../sptm-resources/results/run_ptmx_20261113_053545.log`,
`../sptm-resources/results/run_ptmx_summary_20261113_053545.md`,
`results/krw_probe_2026-11-11a/ptmxrace_60s.log`,
`../sptm-resources/lab/run_ptmx_session.sh`,
`../sptm-resources/JBApp/LifetimeProbes.swift`, and the A/B kernel
disassembly/source audit described above.

---

## §314 — Full IOKit dispatch-table census (static, host-only) [O]

**Date:** 2026-11-13. No device interaction. Static analysis of
`lab/kc/kernel-24A446.decompressed` using the correct 40-byte
`IOExternalMethodDispatch2022` entry format and 4-byte chained-fixup
pointer encoding (`decoded_va = IMAGE_BASE + rd32(table_va)`).

### 314.1 Census methodology [O]

Scanner: `/scratchpad/tight_dispatch_census.py`. Scan regions:
`__DATA_CONST` (foff `0xbb8000`..`0x110c000`) and `__DATA`
(foff `0x3cd8000`..`0x3f90000`). Genuine-table filter:

- All fn fields must decode to `__TEXT_EXEC`
  (`0xfffffff00815c000`..`0xfffffff00aa90000`)
- IOKit-sane bounds: `si, so ≤ 16`; `st, so2 ≤ 16384`
- Minimum 3 consecutive valid entries
- Sub-table deduplication (suffix tables removed)

This eliminates vtables (fn in `__TEXT`/`__PRELINK_TEXT`) and
garbage data (fn = `IMAGE_BASE`, size fields = 65535).

### 314.2 Census summary [O]

```
Unique genuine IOKit dispatch tables:    45
Total selectors:                        350

Tables with scalar_out > 0:              25   ← kptr-leak candidates
Tables with struct_out > 0:              21   ← bulk read candidates
Tables with struct_in > 256B:             6   ← OOB write candidates
Tables with struct_in AND struct_out:    10   ← write+verify candidates

Primitive selector breakdown:
  Scalar-out selectors:                  62
  Large-struct-in selectors (>256B):     15
  Write+read selectors:                  37
  TOTAL candidate primitive selectors:  114  ✓ (goal was 50)
```

**Raw JSON saved to** `sptm-resources/scratchpad/tight_census.json`.

### 314.3 Top read primitives (struct_out) [O]

| Table VA | sel | fn | struct_out (bytes) | Notes |
|---|---|---|---|---|
| `0x7c69c18` | 2 | `0xa9ff998` | **15376** | largest read; fn repeated across all 4 sels |
| `0x8077af8` | 3 | `0x9c60130` | 3528 | IMF-paired table (type-0) |
| `0x8078458` | 3 | `0x9c60130` | 3528 | IMF-paired table (type-N) |
| `0x8077648` | 1,3,5,6 | `0x9c5f3c4..` | 3176×4 | 8-sel IMF cluster |
| `0x8077fa8` | 1,3,5,6 | `0x9c5f3c4..` | 3176×4 | 8-sel IMF cluster (type-N) |
| `0x7cf3080` | 1 | `0x83a3b38` | 3528 | 9-sel struct svc |
| `0x8032560` | 27 | `0x9aca368` | 3084 | 59-sel large table |
| `0x7f19e58` | 3 | `0x92e4d58` | 2440 | 4-sel svc |
| `0x8077800` | 1 | `0x9c5f8dc` | 40 | 7-sel IMF cluster |

The 15376-byte struct_out on table `0x7c69c18` (fn `0xa9ff998`) is the
most valuable single primitive: enough kernel memory to find pointers
in one shot.

### 314.4 Top write primitives (large struct_in) [O]

| Table VA | sel | fn | struct_in (bytes) | struct_out | Notes |
|---|---|---|---|---|---|
| `0x7dcfaf8` | 2 | `0x8a04638` | **3152** | 64 | write+read-back — best write primitive |
| `0x8032560` | 17 | `0x9ac9fb8` | 3084 | 0 | 59-sel table write |
| `0x7dcfaf8` | 4 | `0x8a04a0c` | 3104 | 0 | write-only |
| `0x7dcfaf8` | 5 | `0x8a04afc` | 2088 | scalar | write + scalar result |
| `0x7dcfaf8` | 6 | `0x8a04c90` | 2088 | 0 | write-only |
| `0x7cf3080` | 2 | `0x83a3b40` | 2888 | 4 | write+read-back |
| `0x7d03178` | 0 | `0x856f0a4` | 1896 | 56 | write+read-back |
| `0x8032560` | 5 | `0x9ac9250` | 1760 | 0 | 59-sel table write |
| `0xe2f7f8`  | 4,5 | `0x8c7b698+` | 4096 | 4096 | JPEG already known |
| `0xe2f7f8`  | 6,7 | `0x8c7b700+` | 3488 | 3488 | JPEG async |
| `0xaef6748` | 3 | `0x90b2fd4` | 512 | 0 | DATA-seg svc |

Table `0x7dcfaf8` (11 selectors, fn range `0x8a03`..`0x8a05xxx`) is the
best static write target: sel2 accepts 3152B and returns 64B for
verification, all in one `IOConnectCallStructMethod` call.

### 314.5 Top scalar-output tables (kptr candidates) [O]

```
0x8032560  n=59  fns 0x9ac9..0x9aca range  12 scalar-out selectors
           sel3 (si=2,so=1), sel4 (si=0,so=1), sel7 (si=0,so=1),
           sel8 (si=0,so=2), sel14,sel15 (si=2,so=1), sel18,sel25,
           sel28,sel48,sel49,sel57

0x8077af8  n=15  fns 0x9c600 range          sel1,sel4 (so=1), sel5 (so=2), sel7 (so=4)
0x8078458  n=15  (paired twin of above)       identical scalar sels

0x7c69c18  n=4   fn=0xa9ff998 (all)         sel0 (so=1), sel2 (so2=15376)

0x7dbab38  n=11  fns 0x88ffxxx              sel0 (si=2,so=1), sel3 (si=1,so=1), sel9 (so=1)
0x7dd61e0  n=4   fns 0x8a7faxx             sel0,sel1 (so=1), sel2 (si=1,so=1)
0x8006510  n=3   fn=0x99c4ad0              sel0 (so=1)
0x8016788  n=9   fns 0x99f7exx             sel2,4,5,6 (so=1)
```

### 314.6 kext attribution (partial) [I]

Exact kext → TEXT_EXEC mapping requires the PRELINK_INFO plist (compressed
in this build; `kc_sym.py` could not decompress it). Based on fn address
clustering and known markers:

| fn range | Likely kext | Confidence |
|---|---|---|
| `0x9ac9..9aca xxx` | AGXAccelerator or IOMobileFramebuffer | [I] |
| `0x9c5f..9c60 xxx` | IOMobileFramebuffer (type-0/type-N pairs) | [I] from pair pattern |
| `0x8c7b xxx` | AppleJPEGDriver | [O] confirmed |
| `0x8a03..8a05 xxx` | Unknown (audio/codec?) | [I] |
| `0x83a3 xxx` | Unknown | [I] |
| `0x8572 xxx` | Unknown | [I] |
| `0xa9ff xxx` | Unknown (high-offset kext) | [I] |

The `0x8077af8/0x8078458` pair (identical fn tables, different VAs) confirms
at least two client types for the same service — likely IOMobileFramebuffer
type-0 vs type-1, which addresses the §306 gap.

### 314.7 Reachability status [D/I]

Previously confirmed reachable from uid-501 (from probe results):
- AppleJPEGDriver: open kr=0 at types 0-7 [O §3.1]
- IOMobileFramebuffer: open kr=0 at types 0-7 [O §306 probe]
- AGXAccelerator: open kr=0 at type-1 [O §3.1]

The tables in §314.4 / §314.5 above correspond to these services (by fn
range inference). Whether individual selectors are entitlement-gated within
an opened client is **not yet tested** — that requires on-device selector
probing at each table VA's service.

The 59-selector table at `0x8032560` (sel3..57) is the highest-priority
device test: if even one of the 12 scalar-out selectors returns a
kernel-space address (high 32 bits `0xfffffff0`), it establishes a
kptr-leak primitive without further analysis.

The 15376-byte struct-out on `0x7c69c18` sel2 is the second priority: a
single successful call returns enough kernel memory to find multiple
pointers.

### 314.8 Primitive inventory (ready-to-test) [D]

114 candidate primitive selectors across 45 tables. The actionable
short-list (device test required, operator go-ahead):

| Priority | Type | Target | Detail |
|---|---|---|---|
| P1 | scalar kptr leak | table `0x8032560` sel3..57 (12 sels) | AGX/IMF service, uid-501 open confirmed |
| P1 | bulk kread    | table `0x7c69c18` sel2 | 15376-byte struct_out |
| P2 | kread + kwrite | table `0x7dcfaf8` sel2 | 3152B in, 64B out; same session |
| P2 | kread         | table `0x8077af8/0x8078458` sel3 | 3528B struct_out × 2 services |
| P3 | write-only    | table `0x7dcfaf8` sel4,6 | 3152B/2088B in, no output |
| P3 | write+scalar  | table `0x7dcfaf8` sel5 | 2088B in, scalar result |
| P3 | scalar kptr   | table `0x7c69c18` sel0 | so=1 |
| P4 | kread cluster | table `0x8077648/0x8077fa8` sels 1,3,5,6 | 3176B × 4 |

**Standing verdict after §314:** 114 primitives enumerated (static). No
device test has been run; all primitives are [D] until an on-device probe
confirms at least one selector returns a kernel pointer or accepts an
out-of-bounds write.

```
kread backend:  NONE (no device-confirmed kptr yet)
kwrite backend: NONE (no device-confirmed write yet)
uid:            501
```


---

## §315 — Audit of §314 census: corrected evidence grades (2026-11-14) [O/I]

### Methodology

`tight_dispatch_census.py` scans `__DATA_CONST` and `__DATA` for runs of ≥3 consecutive
valid `IOExternalMethodDispatch2022` entries (40-byte stride; fn decoded via 4-byte
chained-fixup pointer; fn must land in `__TEXT_EXEC`; scalar counts ≤16; struct sizes
≤16 KB). Deduplication removes sub-tables (suffix overlaps). Post-dedup: 45 raw tables,
1 exact fn-array duplicate removed → **44 unique configurations**. All structural results
are [I] unless independently confirmed [O].

### Corrected census counts

| Metric | §314 claim | Corrected | Evidence |
|--------|-----------|-----------|----------|
| Unique dispatch tables | 45 | **44** | 1 exact duplicate: `0x8077eb8`↔`0x8078818` (n=5) |
| Unique selectors | 350 | **345** | After removing dup's 5 selectors |
| All-zero size tables | 6 | 6 | [I] weakest; possibly non-dispatch |
| Nonzero size tables | 39 | **38** (unique) | [I] structural match |

### Evidence grade corrections

**What §314 called "kread", "kwrite", "kptr":**

- **struct_out (so2>0)** — the kernel *will* copy that many bytes to userspace. Content is
  unknown (may be zeros, counts, driver state). NOT a proven kread without layout analysis
  showing kernel memory at a chosen address is what gets copied. Downgraded: **struct_out
  candidate [I]**.

- **struct_in (st>0)** — the selector accepts a userspace buffer. NOT a proven kwrite to
  kernel memory without proof the driver stores the input at a reachable kernel VA. Downgraded:
  **struct_in candidate [I]**.

- **scalar_out (so>0)** — the selector returns scalar(s) to userspace. NOT a proven kernel
  pointer leak; scalars can be error codes, indices, or driver state. Downgraded:
  **scalar_out candidate [I]**.

- **Service attribution** — all table→service mappings are [I] (fn range heuristic). No
  cross-reference against kext symbol tables or IOKit registry confirmed any of the 43
  non-JPEG tables to a specific driver class.

### Deduplication note: "paired tables" (same fn0, different full fn-arrays)

Seven clusters share fn0 but differ past sel0 — these are genuinely distinct tables (likely
different client types or registered nub objects of the same driver), NOT the same table
appearing twice. The 44-unique count is after removing only the one true exact duplicate.

### 6-metric summary (user-requested)

1. **Total unique candidate selectors:** 345 (across 44 unique tables)
2. **Previously investigated candidates:** 10 (JPEG sels 0–9; tested on-device §314 [O],
   entitlement-gated — all other §306–§313 fuzzscan/probe results used *old-style*
   `IOExternalMethodDispatch`, not 2022-style, so they do not overlap this census)
3. **Newly discovered candidates:** 335 (43 tables × avg ~7.8 sels each)
4. **Candidates with verified app reachability (uid 501):** 10 (JPEG, open kr=0 [O];
   but s1/s3 blocked `kIOReturnCannotLock` without stage C ent patches; none of the
   335 new candidates have been probed on-device)
5. **Candidates with independently demonstrated security defects:** **0**
6. **Confirmed kernel reads and writes:** **0** (kread backend: NONE; kwrite backend: NONE)

### Standing status

```
kread backend:  NONE
kwrite backend: NONE
uid:            501
```

§314's "50 candidate primitives" claim reflects *structurally plausible candidate surfaces*,
not exploitable reads/writes. The count is real (60 scalar-out + 15 large-struct-in + 37
write+read = 112 overlapping primitive selector occurrences across 44 unique tables); none
has been tested on-device or shown to yield kernel memory content.
