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
