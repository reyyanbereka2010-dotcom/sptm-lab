# Device-side test plan & surface-coverage matrix (2026-11-15)

**Objective (part 2):** "prep all surfaces/primitives for device side testing."
**Part 1 status (unchanged):** `target proof: CLOSED`, kread `NONE`, kwrite
`NONE`, uid 501 — no static primitive exists.
**Device status:** both A15 units (`MiPhone` `<DEVICE_UDID_14_6>` and
`Ab. B` `<DEVICE_UDID_ALT>`) show `unavailable` in
`xcrun devicectl list devices`; no device run is possible this pass. Everything
below is host-side prep that is verifiable *now* and executable the moment the
phone is online.

Inputs: `results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json` (14
maps); `git show HEAD:JBApp/SSHServer.swift` (on-device dispatch);
`git show HEAD:JBApp/SvcSweepTable.swift` (selsweep services); tool
`lab/kc/device_surface_matrix.py`; machine output
`results/device_surface_matrix_2026-11-15/matrix.json`.

---

## 0. The prep had two jobs: does the harness build, and is every surface wired to a command

**Result of job 1 — the harness did not build as committed, and now does — [O].**
**Result of job 2 — 8 of the 14 census selector maps have no on-device command — [O].**

The selector-map family is app-reachable and fully audited statically
(`T-CENSUS-SELMAP`, `T-ACCEL-TABLE`, `T-ACCEL-VCALL`), so it is the natural
device target set. But the on-device harness has no command for 6 of its 10
kexts. Both findings are recorded below as actionable gaps, not silent holes.

---

## 1. Harness readiness: the app compiles once one regression is fixed — [O]

### 1.1 The committed harness does not build (1-line regression)

`git archive HEAD JBApp project.yml SPBYHelper.xcodeproj` → `xcodegen generate`
→ `xcodebuild … CODE_SIGNING_ALLOWED=NO build` fails with **0 vs 3 errors**:

```
JBApp/WqPtrRace.swift:137:13: error: 'c_proc_pidinfo' is inaccessible due to
                              'private' protection level
JBApp/WqPtrRace.swift:161:17: error: …
JBApp/WqPtrRace.swift:243:25: error: …
** BUILD FAILED **   (xcodebuild rc=65)
```

Cause: `JBApp/SSHServer.swift` declares `private func c_proc_pidinfo` (Swift
file-private), while `JBApp/WqPtrRace.swift` calls it. `WqPtrRace.swift` was
added in commit `620a9b11` (2026-11-11), **after** the last successful build
(`build/SPBYHelper-probes-build.log`, 2026-11-09), so the regression was never
caught — the last IPA on disk predates it.

### 1.2 The fix is one line, and the harness then compiles clean

De-privatising the function in a scratch copy
(`sed 's/^private func c_proc_pidinfo/func c_proc_pidinfo/'`):

```
$ lab/kc/verify_app_build.sh HEAD
xcodebuild rc : 0
errors        : 0
verdict       : ** BUILD SUCCEEDED **
product       : …/VTDraw.app
…/VTDraw.app/VTDraw: Mach-O 64-bit executable arm64
```

The working tree already carries exactly this change (its `SSHServer.swift`
line 428 is `func c_proc_pidinfo`), so the maintainer reached the same fix
independently. `lab/kc/verify_app_build.sh` reproduces the build in an isolated
scratch tree and **never touches the working tree**.

### 1.3 The working tree is a larger, unbuildable work-in-progress

The tracked `JBApp/SSHServer.swift` in the working tree is **newer and larger**
than HEAD's (it folds probe code in and adds commands), but it references
symbols that exist **nowhere** — not in HEAD, not on disk:

| symbol referenced by worktree `SSHServer.swift` | defined in |
|---|---|
| `DnnotifyRace` | nowhere |
| `PtmxKqueueRace` | nowhere |
| `IokMapperProbe` | nowhere |
| `AVEKernelWriter.dpbPropertyMatrix` / `.externalPropertySurface` / `.dpbEncoderUsageSweep` / `.dpbPublicMatrix` / `.ntlSafeLadder` / `.ntlExactSetterReadback` | nowhere (newer API than HEAD's `AVEKernelWriter`) |
| `spby_shading_112611` | `HEAD:JBApp/ShadingProbe.c` (deleted from the working tree) |

Building HEAD's companion files with the working-tree `SSHServer.swift`
produces many `cannot find X in scope` / "incorrect argument labels" errors.
So:

* **buildable harness now** = **HEAD + the one-line visibility fix** (§1.2,
  verified); and
* the working-tree consolidation cannot be completed from the repo alone — it
  needs the operator's missing sources for the six symbols above.

The 39 deleted `JBApp/` paths and the modified `SSHServer.swift` are part of the
pre-existing dirty set and were left untouched.

### 1.4 There is also an already-built, installable harness (predates the regression)

`build/SPBYHelper-probes-20261109.ipa` (2026-11-09) is a complete signed build:
`Identifier=com.sptm-lab.SPBYHelper2`, `TeamIdentifier=D74384M94C`, signed with
an **XC Wildcard** profile expiring **2027-09-19** (not a 7-day free profile).
It predates the `WqPtrRace.swift` regression (2026-11-11), so it is a working
binary that installs today. Fallback for a device pass that needs no rebuild:

```bash
xcrun devicectl device install app --device <DEVICE_UDID_14_6> \
    build/SPBYHelper-probes-20261109.ipa
```

Rebuilding from source (the §1.2 recipe) is preferred only when new commands
are added; for the §4 runbook's existing commands the Nov-9 IPA suffices.

---

## 2. Surface → command coverage: the 14 census selector maps — [O]

`lab/kc/device_surface_matrix.py` joins the census maps to the on-device
dispatch (106 shell commands at HEAD) and to `selsweep`'s exact-shape service
list (7 services + 14 generic). Every command token below was validated against
the live dispatch set (a stale name aborts the run).

| census kext | map base | sels | on-device command(s) | covered |
|---|---|---:|---|---|
| `AppleM2ScalerCSCDriver` | `0x7e42e70` | 12 | `scalerfuzz`, `selsweep svc=AppleM2ScalerCSCDriver` | ✅ |
| `IOSurface` (×2 maps) | `0x8078a18` | 13 | `ioscall`,`iospin`,`ioscensus`,`iosclirace`,`iosrace`,`f1test`,`surfhunt`,`selsweep svc=IOSurfaceRoot` | ✅ |
| `IOGPUFamily` (×2) | `0x7ff9720`/`0x7ff9870` | 14 | `metalfuzz`,`metalblit`,`agxfuzz`,`race` (indirect via AGX/Metal) | ◑ indirect |
| `DiskImages` | — | 2 | `probe -didevice`, `dirace` | ✅ |
| `FairPlayIOKit` | `0x7f79a50` | 21 | — | ❌ gap |
| `IOAudio2Family` (×2) | `0x7fd72b0`/`0x7fd7580` | 16+2 | — | ❌ gap |
| `IOStreamFamily` (×2) | — | 8+2 | — | ❌ gap |
| `AppleMultitouchDriver` | `0x7e885c0` | 12 | — | ❌ gap |
| `AppleActuatorDriver` | `0x7d0cf48` | 10 | — | ❌ gap |
| `AppleSMC` | `0x7ee64a8` | 3 | — | ❌ gap |

**6 of the 14 maps (in 4 kexts) have a command; 8 maps (in 6 kexts) are gaps.**
(The IOGPU maps are reached only *indirectly* — through the Metal/AGX path, not
by a direct `IOGPUDeviceUserClient` selector sweep.)

**Handler legibility (2026-11-15).** The 24A446 symbol resource names **48/142**
of these census handlers, demangled, via
`lab/kc/selmap_census.py --symbols …` (new additive `handler_names` field). Three
of the gap services are now fully named — `AppleM2ScalerCSCDriver` (12/12),
`AppleMultitouchDriver` (12/12), `AppleActuatorDriver` (10/10) — so their device
probes can be aimed (e.g. a `user_kernel_tests` / `injectFrame` / `setWaveform`
selector is a writer; `reservedMethod` is not). `IOGPUFamily` is partly named
(`t_group_add_resources`, …), while `AppleSMC`, `IOAudio2Family`,
`IOStreamFamily` and `DiskImages` stay opaque (stripped). Per-service table:
`results/selmap_census_24A446_2026-11-15/handlers_named_2026-11-15.md`.

### 2.1 Non-census app-openable surfaces already covered

| surface | commands | note |
|---|---|---|
| `AGXAcceleratorG14P` | `agxfuzz`,`metalfuzz`,`metalblit`,`race` | GPU accelerator (G11 sibling) |
| `AppleCLCD2` | `clcdfuzz`,`imfbringup` | shares the IMF user client |
| `IOMobileFramebuffer` | `imffuzz`,`imfbringup`,`imfrace`,`imfrace5`,`imfrace5b` | 112459 sel15/20 race |
| `AppleJPEGDriver` | `jpeg`,`jrace`,`bgrace`,`madvprobe` | DMA sels 1/3/4/5/6/7 |
| `H1xANELoadBalancer` | `anefuzz`,`anemap`,`anetype`,`aneasync`,`anecall`,`anecseq`,`aneprobe`,`aneprog`,`anepdesc` | ANE sels 0..10 |
| IPC/mach-port | `ipcfuzz`,`ipclong`,`ipc1race`,`portcount` | 112507 ipc_port OOB index |
| NECP | `necpfuzz` | 112507 reach |
| VideoToolbox | `avcfuzz`,`avread`,`avplay`,`avthumb`,`vtprobe`,`vtjpeg` | out-of-process decode |
| ImageIO/CG | `astcfuzz`,`cfuzz`,`lpheic`,`qltest`,`pdfdraw`,`pdfpreview`,`fontprobe`,`cgbias`,`shading` | content decoders |
| IOKit plane | `svcscan`,`selsweep`,`fuzzsvc`,`selftest` | app-openable census |

Oracles and per-command prerequisites for these surfaces: **§2.2** — commands
alone are not coverage.

### 2.2 Non-census surfaces: oracle + prerequisite per command — [O]

Every fact below is read from HEAD (`JBApp/SSHServer.swift`,
`JBApp/ExploitCore.swift`, `JBApp/LPHeicProbe.swift`, `JBApp/AstcProbe.swift`,
`JBApp/DuperLeadsProbe.swift`). Rule: for a command with a pushed-input
prerequisite, a run **without the input is a MISS** ("not exercised"), never a
negative result.

| group | command | oracle (what a hit is) | prerequisite |
|---|---|---|---|
| AppleCLCD2 | `clcdfuzz` (HEAD: exactly `imffuzz AppleCLCD2` — IMF exact-size sels 0..35) | non-`kIOReturn` outcome / crash on a pinned shape; a full run of `kIOReturn*` statuses = bounded negative | none |
| AppleCLCD2 | `imfbringup` (IMF setup sels 4/7/8/18/25/17, then probe 15/20) | bring-up readout: which setup sels succeed — gates the IMF race family (row 10) | none |
| AppleSMC-fm | `dupertest` (DuperLeadsProbe: leads crosswalk smoke — minimal RBSP stub, avasset parse-reach, NECP setsockopt smoke) | a fault in one of the stubs (112688 trap oracle; the SSH shell must survive the trap) — otherwise a bounded leads readout, not a negative proof | none |
| VideoToolbox | `vtprobe [SLICES]`, `vtjpeg` (built-in seeds; loaded-image snapshot diff before/after the decode) | placement readout: decode in-process vs out-of-process helper (`vtjpeg` → JPEGH1.videodecoder, sel7 3488 B); a crash or an unexpected image diff is the hit | none |
| VideoToolbox | `avread R [native]` / `avplay R` / `avthumb R` (AVURLAsset decode of a Documents video) | decode crash = hit; `no such file` / `no video track` = **MISS** | **push a small H.264/HEVC video** (Documents-relative `R`) |
| VideoToolbox | `avcfuzz [CORPUS] [START] [COUNT] [BUDGET_S] [SETTLE_S] [hw]` | **a NEW `.ips` CrashReporter report while the loaded-image list is unchanged** — a bad decode status is NOT a hit; baseline 0 reports ⇒ the run prints `ORACLE VOID` and "clean" is meaningless. Writes `avcfuzz.log` | **push `Documents/corpus.bin`** (34-entry AVCF container: unmutated I_PCM control + one-field mutants). Build host-side: `python3 lab/avc_corpus_gen.py gen --out /tmp/corpus.bin` (the rebuilt generator — the historical `lab/avcfuzz.py` was never committed; STATUS ~1288) then `python3 lab/spby_remote.py push /tmp/corpus.bin corpus.bin` |
| ImageIO/CG | `astcfuzz [DIR] [N]` (CGImageSource status histogram, in-process) | parse/decode crash = hit; a status histogram alone is a readout, **not** a negative proof | **push the corpus flat into `Documents/astc_vectors`**: `python3 lab/astc_corpus_gen.py gen --out results/astc_corpus`, then push the `ktx/`, `astc/`, `dds/` files (24: 3 controls incl. an ImageIO-decodable PNG + 21 one-field mutants) — `lab/astc_vectors/*` are empty placeholders and the on-device hint's generator path is stale; the **manifest stays host-side** (the probe parses every non-hidden file it finds) |
| ImageIO/CG | `cfuzz svc=NAME sel=N st=… [iters=…] [seed=…]` (randomized content, declared shape kept) | return-code drift vs the zeroed-content baseline; journal `cfuzz_journal.log` for bisection; crash = hit | none (shape from args; `selsweep` covers shape coverage, `cfuzz` adds content depth per selector) |
| ImageIO/CG | `lpheic [NAME.heic]` (default `trigger_112621.heic`; LPMetadataProvider via a local `og:image` HTTP page) | in-process transcode fault = in-app crash (112621; honest boundary — not QuickLook); explicit miss line = **MISS** | **push `Documents/trigger_112621.heic`** (not committed) |
| ImageIO/CG | `qltest FILE [CTRL]` (default `crash_shading_type5.pdf`) | **new `.ips` count delta per file + each new report's own `userID`/`procName`**: uid 0 = escalation evidence, uid 501 = refuted; `MISSING` = **MISS** | **push the previewable file** — committed alternative: `lab/glyph_grift/fonts/trigger.pdf` |
| ImageIO/CG | `pdfdraw [NAME]` (in-process `CGPDFDocument` draw; PRE/POST lines to `cg_journal.txt`) | draw crash = hit (112611 in-process arm); `SURVIVED` = control negative | **push the PDF** |
| ImageIO/CG | `pdfpreview [NAME]` (system QuickLook render of the same file) | in-process draw kills us while the system render survives and a **new `.ips` appears from another process** = out-of-process render confirmed (attribution readout) | **push the PDF** (same file as `pdfdraw`) |
| ImageIO/CG | `fontprobe [SRC]` (fontservicesd port reach + font parse smoke) | parser crash on the fed font = hit; control = system font (`TimesNewRoman.ttf`) by default | optional: push a mutated font |
| ImageIO/CG | `cgbias` | none — CoreGraphics slide readout (diagnostic only) | none |
| ImageIO/CG | `shading [BASEHEX] [COUNT] [BASESLOT] …` (CVE-2026-112611 ShadingSelftest; subs `sent`, `rd <abs|rel>`, `fm`, `fm3`–`fm5`) | the 112611 **fault-address channel**: a trap whose fault address encodes the probed value (`rd rel` self-calibrates the draw fp in-band, no stale absolute) | none |

Composite: `chain [quick|quick-noheic|full]` runs the linked CVE chain — decmpfs
leak + qltest shading + fdleak sanity + lpheic (112621) — where `quick-noheic`
skips `lpheic` so the SSH session survives automation. Fast pinned battery for
the CLCD/scaler/ANE/IOSurface shapes: `surfhunt` (runs `clcdfuzz` + `scalerfuzz`
+ `anefuzz` + `ioscall` pins).

### 2.3 Device input prep — push runbook (once per session) — [O]

Every pushed-input command in §2.2 MISSes without its file in the app's
Documents. This is the copy-paste prep sequence (after `spby_remote.py wait`).

**Build generated corpora in scratch, not `results/`.** A new directory under
`results/` adds an untracked entry to the protected dirty set (the count must
return to 681 after every commit); the committed generators are the record,
their output is disposable:

```sh
SC="$TMPDIR/spby_inputs"; mkdir -p "$SC"
```

**VideoToolbox decode inputs** (`avread` / `avplay` / `avthumb`; committed,
ffprobe-verified H.264 Constrained Baseline, 10 frames):

```sh
python3 lab/spby_remote.py push results/push_inputs/sample_h264_320x240.mp4 sample_h264.mp4
python3 lab/spby_remote.py push results/push_inputs/sample_h264_64x64.mp4  sample_h264_64.mp4
# then: avread sample_h264.mp4  |  avread sample_h264.mp4 native
#       avplay sample_h264.mp4  |  avthumb sample_h264.mp4
```

More inputs when wanted:
`ffmpeg -f lavfi -i testsrc2=duration=1:size=WxH:rate=10 -c:v libx264 -profile:v
baseline -pix_fmt yuv420p -movflags +faststart -y out.mp4`

**`avcfuzz` corpus** (one AVCF file; `Documents/corpus.bin`):

```sh
python3 lab/avc_corpus_gen.py gen --out "$SC/corpus.bin"
python3 lab/spby_remote.py push "$SC/corpus.bin" corpus.bin
# then: avcfuzz corpus.bin 0 0 120 0.35 hw
```

**`astcfuzz` corpus** (flat files; **manifest stays host-side** — the probe
parses every non-hidden file it finds):

```sh
python3 lab/astc_corpus_gen.py gen --out "$SC/astc_corpus"
for f in "$SC"/astc_corpus/ktx/* "$SC"/astc_corpus/astc/* \
         "$SC"/astc_corpus/dds/* "$SC"/astc_corpus/control-*; do
  python3 lab/spby_remote.py push "$f" astc_vectors/"$(basename "$f")"
done
# then: astcfuzz astc_vectors 40
```

**112611 PDFs** (`qltest` / `pdfdraw` / `pdfpreview`): the real trigger +
control exist on disk, **untracked** (`results/shading_pdfs/` is inside the
protected dirty set — push FROM it, never commit it):

```sh
python3 lab/spby_remote.py push results/shading_pdfs/crash_shading_type5.pdf  crash_shading_type5.pdf
python3 lab/spby_remote.py push results/shading_pdfs/control_shading_type5.pdf control_shading_type5.pdf
# then: pdfdraw crash_shading_type5.pdf ; pdfpreview crash_shading_type5.pdf
#       qltest control_shading_type5.pdf crash_shading_type5.pdf
# committed fallback for a structural run: lab/glyph_grift/fonts/trigger.pdf
```

**112621 HEIC** (`lpheic`): a static-HEIC sample exercises the
fetch/transcode path only — the CVE trigger is an *animated*-HEIC mismatch and
no generator for it is in the repo (the historical trigger file must come from
the operator's PoC copy):

```sh
python3 lab/spby_remote.py push results/push_inputs/sample_static_1x1.heic trigger_static.heic
# then: lpheic trigger_static.heic
```

**`fontprobe` mutated-font input** (optional — the system-font control needs no
push). Note: a *relative* arg resolves against the app's working directory, not
Documents — get the absolute Documents path from `env` first:

```sh
python3 lab/spby_remote.py run env                  # read docDir
python3 lab/spby_remote.py push lab/glyph_grift/fonts/trigger.ttf trigger.ttf
# then: fontprobe <docDir>/trigger.ttf
```

**decmpfs vectors** (the §9.1 read-oracle prerequisite): the full generate+push
block lives in **§9.1** — that is the canonical copy, not duplicated here.

**No push needed:** `svcscan`/`selsweep`/`fuzzsvc`, `ios*`, `f1test`,
`scalerfuzz`, `agxfuzz`/`metalfuzz`/`metalblit`/`race`, `clcdfuzz`/`imf*`,
`ane*`, `jpeg`/`jrace` (stage-C gated), `probe` (all), `dirace` (needs a
mounted disk image, not a push), `dupertest`, `ipc*`, `necpfuzz`, `ksysfuzz`,
`vtprobe`/`vtjpeg` (built-in seeds), `cfuzz`/`shading`/`cgbias`, `amfid`
(builds its container on-device), `fdleak`, `xpcsend`, `daemons`, `env`.
`chain` needs only the PDF + HEIC pushes above.

---

## 3. Gaps and how to close them — [O]/[TBD]

The gap is a *coverage* gap, and whether it is closable depends on whether the
kext exposes an app-openable IOUserClient (the census is the *selector-map*
family, not the app-openable set):

1. **`FairPlayIOKit` (21 selectors)** — the largest gap. Two-level dispatch
   (stride-8 pointer array → `0x30` struct pool, `T-CENSUS-SELMAP` §). No harness
   command. *Close:* add a `FairPlayIOKit` entry to `gen_svc_sweep.py`
   `CLASS2KEXTS` **iff** `svcscan` finds an app-openable client for it.
2. **`IOAudio2Family` (18 selectors) / `IOStreamFamily` (10)** — media/data
   streaming clients. *Close:* same — confirm app-openability via `svcscan`
   first; if openable, generate exact-shape rows.
3. **`AppleMultitouchDriver` (12)**, **`AppleActuatorDriver` (10)**,
   **`AppleSMC` (3)** — human-interface / haptics / power clients. These are
   **expected to be non-app-openable** (no user client reachable from a sandboxed
   app); `svcscan all` will confirm. If confirmed, the gap is *correct* and these
   maps stay host-only.
4. **`IOGPUFamily` (28)** — reached only indirectly. A direct
   `IOGPUDeviceUserClient` selector sweep would be a new `gen_svc_sweep` entry
   (class → `com.apple.iokit.IOGPUFamily`); today only the Metal/AGX path tells
   us anything.

The decisive perkext check is one command, already in the harness:
`svcscan all` — it walks the whole IOService plane and opens every node at
types 0-7, i.e. the definitive app-openable census. The plan is: run `svcscan`
first, then wire only the kexts it reports as openable.

**Correction (2026-11-15) — the close-out mechanism is not uniform [O].** The
literal plan ("add the kext to `CLASS2KEXTS`") only works for a gap kext that
has a **classic `IOExternalMethodDispatch` table** (stride `0x18`/`0x28`,
handler at `+0x00`) in the `kctriage` inventory, because that is the only source
`gen_svc_sweep.py` reads. Checked against
`results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json`
(183 tables, 68 kexts):

| gap kext | census map kind (stride) | classic tables in `kctriage` | close-out |
|---|---|---:|---|
| `AppleSMC` | `getTargetAndMethodForIndex` (`0x30`) | 1 | `--add` may emit; else `--generic` |
| `IOGPUFamily` ×2 | `getTargetAndTrapForIndex` (`0x18`) | 3 | `--add` (its method tables) |
| `FairPlayIOKit` | `getTargetAndMethodForIndex` (`0x30`) | **0** | `--generic` only |
| `IOAudio2Family` ×2 | trap `0x18` + method `0x30` | **0** | `--generic` only |
| `IOStreamFamily` ×2 | trap `0x18` + method `0x30` | **0** | `--generic` only |
| `AppleMultitouchDriver` | `getTargetAndMethodForIndex` (`0x30`) | **0** | `--generic` only |
| `AppleActuatorDriver` | `getTargetAndMethodForIndex` (`0x30`) | **0** | `--generic` only |

So six of the eight gap kexts have **no** `kctriage` tables at all, and their
census maps are the C++ **selector-map** family (`getTargetAndTrapForIndex`
stride `0x18`, handler at `+0x08`; `getTargetAndMethodForIndex` stride `0x30`,
handler at `+0x08`) — **not** `IOExternalMethodDispatch` records, so there is no
declared `(scalarIn, structureIn, scalarOut, structureOut)` tuple to emit.
(Confirmed: `AppleM2ScalerCSCDriver` is already in `CLASS2KEXTS` yet the
generator emits **0** shapes for it — it has 0 `kctriage` tables — so the matrix's
`selsweep svc=AppleM2ScalerCSCDriver` column is backed by `scalerfuzz`, not by the
table.) The trap/method-index path validates sizes inside the handler, so the
exact-shape treatment does not apply; such a service must be **probed** with a
size ladder instead. `gen_svc_sweep.py` now supports this directly:

```bash
# run svcscan on device first, then (write to a SCRATCH path, not the working
# tree — JBApp/SvcSweepTable.swift is deleted in the dirty set and must stay
# untouched; diff the generated file against HEAD before committing it):
OUT=/tmp/SvcSweepTable.swift
python3 lab/kc/gen_svc_sweep.py <kctriage.json> $OUT \
    --svcscan svcscan.txt                       # show openable vs wired
python3 lab/kc/gen_svc_sweep.py <kctriage.json> $OUT \
    --generic <ServiceClass>                     # probe grid (selector-map family)
python3 lab/kc/gen_svc_sweep.py <kctriage.json> $OUT \
    --add <ServiceClass>=<kext.name>             # exact shapes (classic tables only)
git show HEAD:JBApp/SvcSweepTable.swift | diff - $OUT   # what changed
```

The generator regenerates the whole table from `CLASS2KEXTS` + the `kctriage`
inventory, so a scratch `$OUT` is self-contained; copying it back to
`JBApp/SvcSweepTable.swift` is a separate, deliberate step (and would touch a
currently-deleted path, so it is left out of the device-time close-out).

---

## 4. Runbook (exact commands, in priority order) — [O]

When the phone is online, from this Mac (Wi-Fi SSH :2224, no cable/unlock):

```bash
python3 lab/spby_remote.py wait                 # poll until the helper answers
python3 lab/spby_remote.py run "<command>"
```

| # | command | surface | oracle (what a "hit" is) |
|---|---|---|---|
| 1 | `svcscan all` | whole plane | baseline: the app-openable service list; validates §3 |
| 2 | `selsweep secs=90` | 7 exact-shape services | per-shape status codes; a non-`kIOReturn` crash/panic |
| 3 | `ioscall` / `iospin` | IOSurfaceRoot table A (60 rows, 0..59) | table-A **row 10** (`si:0, st:-1, so:0, sto:-1` = variable-size struct in **and** out, the info-leak shape); `iospin 10 10` reaches it |
| 4 | `f1test` | IOSurface | compressed-plane 32-bit wrap; F1OOB (documented live: no cross-object OOB on 24A446) |
| 5 | `scalerfuzz` | M2ScalerCSCDriver | 12-selector pins. `T-M2S-PLANES` is **CLOSED (negative) [O, static]** *before* the run: no static dispatcher of `setTransformFormat` (`0x8d5bc2c`) delivers a caller-supplied surface (G10, STATUS §361) — so the oracle's expected outcome (surface never reaches the method) is already known. **Note 24A446 uses the plane count raw** (the 27.3 `min(n,3)` clamp is *absent*); the expectation is therefore **not** a "defensive clamp". A *hit* here would be `array1[3]`→`array2[0]` / `array2[3]`→`obj+0x2b0` corruption — which would reopen the branch — but no such path is reachable. |
| 6 | `agxfuzz` + `metalfuzz` | AGXAcceleratorG14P | off-by-one bound probe |
| 7 | `jpeg` / `jrace` | AppleJPEGDriver | s1 DMA with our frames; §4B reclaim. **Prerequisite:** both need stage C's JPEG entitlement bypass patch — without it `jpeg` reports s8→`0xe00002bc` and `jrace` preflight fails (`JPEG session blocked (ent gate) … No campaign run`). A CLEAN row-7 verdict is then a false negative, not a negative result. |
| 8 | `probe -didevice` / `dirace` | DiskImages | sel6 `0xc58` output non-zero byte count (F1 leak). **Prerequisite:** an `AppleDiskImageDevice` instance must be present (mount a disk image first). With none, both commands report the absent-service case — a CLEAN row-8 verdict is then a false negative, not a negative result. |
| 9 | `anefuzz` / `anecall` | H1xANELoadBalancer | exact-size sels 0..10 |
| 10 | `imfrace5 200` | IOMobileFramebuffer | 112459 sel15/20 race → crash is the oracle |
| 11 | `portcount` then `ipc1race 30 4` | IPC | kernel panic at `0xa214000-0xa216000` is the oracle |
| 12 | `necpfuzz` | NECP | bounded setsockopt reach |
| 13 | `ksysfuzz fdprobe`, then `ksysfuzz all 400 0 <seed>` | BSD syscall / 30 mach traps / per-fd ioctl (whole syscall surface) | `ksysfuzz hits` OOB/overrun log non-empty, or a crash (bisect via `ksysfuzz bisect LO HI` / `jbisect`) |
| 14 | `probe ApplePPMCPMS -types` | ApplePPMCPMS (F2/F3 external-method delegation, G19) | expect `NoDevice`/`NotPrivileged` on every open type — the client requires `com.apple.private.ppm.client` and the kext is not app-openable. A **success-open** is the OPEN branch: follow up with `IOConnectCallMethod` sel[30] and byte-count the output |

`ksysfuzz` is the broad syscall-surface campaign (detached thread; `mode=
sweep\|rand\|all\|sysctl\|attr\|proc\|mach\|ioctl`; default `maxn=557`). It is
the one device surface the runbook otherwise omits, so run it after the IOKit
sweeps: start it detached, poll `ksysfuzz status`, then tail `ksysfuzz hits` and
`ksysfuzz journal`.

Everything runs out-of-process on the phone and survives a lock/SSH drop
(`ipclong`); results land in `~/Documents/*.log` on the device and are pulled
with `python3 lab/spby_remote.py log N`.

> **Run `svcscan all` with no numeric argument.** `cmdSvcScan` parses the first
> bare integer as the **node cap** (`cap = args.compactMap { Int($0) }.first ??
> 20000`; help: `svcscan [all] [CAP]`), so `svcscan all 30` walks only 30 nodes —
> the §1.2 footgun in `results/tooling_bugs_and_live_targeting_2026-11-10.md`, not
> a whole-plane census. The bare form (default cap 20000) is what produced the
> 1649-node capture used as bounded evidence in §10.

### 4.1 Other device-resolvable grey items (route or name the gap) — [O]

The runbook above covers the G12 coverage gap. Five further grey items in
`docs/GREY_AREAS.md` are also resolvable on a device; each is routed to its
command below, or — where HEAD's dispatch has **none** — named as a gap that
needs harness work, so the session does not silently skip it. (The generated
coverage matrix `lab/kc/device_surface_matrix.py` prints the same split: the 14
census kexts *and* the non-census entry-class surfaces, marking the no-command
ones as explicit gaps.)

| grey item | command (HEAD) | oracle / decisive read |
|---|---|---|
| **G1** read half — CVE-2026-113910 decmpfs chunked-zlib | `decmpfs` (then `decmpfs leak-summary`; `decmpfs repeat N`, `decmpfs groom N`, `decmpfs groom-ports N`) | a *stable* kernel-classified qword across runs (the 2026-11-07 run: **0** offsets held in ≥6/50) — re-check on a cold boot for a stable offset |
| **G4** amfid branch (already CLOSED) | `amfid control`, then `amfid fuzz N [seed]`, `amfid load <name>`, `amfid raw <hex>` | a root-parser anomaly (non-`E*` verdict / crash) — re-confirmation only |
| **G4** pkd branch (OPEN, unterminated) | **none** — no `pkd` dispatch in HEAD | the named decisive test (structure-aware fuzz of the `request`-type dispatch: `add`/`remove`/`bulk`/`match`/`ready`/`access`/`annotate`/`find`) is **unbuilt**; needs harness work |
| **G7** MiPhone PF observer (inconclusive) | **none** — no observer/post-close dispatch in HEAD | instrumented post-`close` messages on the observer port during a fg/bg toggle; needs harness work |
| **G17** property deserialization (CLOSED negative-with-caveat) | **none** — no `IOConnectSetCFProperties`/`setProperties` dispatch in HEAD | fuzz `io_connect_set_properties` on an openable client with adversarial / deeply-nested CF payloads; a non-`kIOReturn` crash/panic or a leak-shaped output count flips OPEN — needs harness work (plan §12) |
| **G18** MIG `io_connect_*` scalar entry (CLOSED negative-with-caveat) | **none** — no `IOConnectSetNotificationPort`/`AddClient`/`GetService` dispatch in HEAD | drive `IOConnectSetNotificationPort(conn,type,port,ref)` at/just past the count boundary (`type` index vs `this+0x78`) on an openable client, plus `IOConnectAddClient`/`GetService`; a non-`kIOReturn` crash is the hit — needs harness work (plan §12) |
| **G19** `ApplePPMUserClient` external-method (F2/F3) (CLOSED unreachable-with-caveat) | `probe ApplePPMCPMS -types` | open the provider from the app; expect `NoDevice`/`NotPrivileged` on **every** type (the client requires `com.apple.private.ppm.client`). A success-open is the OPEN branch → then `IOConnectCallMethod` sel[30] and byte-count the 9984-byte output (needs a fixed-size follow-up case) |

**Out of scope for a device run:** G8/G9 (DART retype inference) are host
questions that need the two helper offsets re-derived on the **27.2** build
(they do not resolve on 24A446, §G8/G9) — not a device test.

---

## 5. Verdict

* **Part 2 (prep), job 1 — done and verified.** The device harness **builds**
  from `HEAD` + a **one-line** visibility fix (0 errors, `VTDraw.app` arm64).
  `lab/kc/verify_app_build.sh` reproduces it in an isolated tree without touching
  the dirty working tree. The committed HEAD alone does **not** build; the
  working tree's consolidation does not build either (six undefined symbols,
  §1.3).
* **Part 2 (prep), job 2 — done with named gaps.** Every surface the static
  passes named is now mapped to its on-device command; **6/14 census maps
  covered, 8/14 are explicit gaps** with a one-command decisive check
  (`svcscan all`) and a **mechanism-correct** close-out
  (`gen_svc_sweep.py --generic` for the selector-map family, `--add` for kexts
  that carry classic tables — see the §3 correction; the flat "fill
  `CLASS2KEXTS`" was a no-op for six of the eight gap kexts).
* **No primitive; standing gate unchanged.** `target proof: CLOSED`, kread
  `NONE`, kwrite `NONE`, uid 501. The last remaining host item with a real
  memory-corruption shape, **G5** (identify the allocator structurally → the
  undersized-alloc `copyin` trace), has now **run and closed
  negative-with-caveat** (STATUS §345, `results/g5_alloc_undersize_2026-11-15/`).
  No static host lead with a real corruption shape remains.

**Blocked on the operator (device access):** the two A15 units are `unavailable`
to `devicectl`; §4 cannot execute until one is plugged in / paired. **Blocked on
the operator (source):** the working tree's `SSHServer.swift` consolidation
needs the missing sources for `DnnotifyRace`, `PtmxKqueueRace`, `IokMapperProbe`
and the newer `AVEKernelWriter` members to build as the maintainer intended.

---

## 6. Update (2026-11-16) — the 8 gap maps are now fully decoded and every handler is named [O]

Supersedes the "stay opaque (stripped)" half of §2's *Handler legibility* note.
The eight uncovered census maps were decoded end-to-end
(`results/g12_gap_map_inventory_2026-11-16.md`): **all 74 gap selectors now have
a named sweep target**, and each adapter's receiver class is pinned by the
dispatcher (the only code that references the map base).

| gap map | map base | receiver class | handler shape | named? |
|---|---|---|---|---|
| AppleActuatorDriver | `0x7d0cf48` | `AppleActuatorDeviceUserClient` | direct methods | 10/10 [O] |
| AppleMultitouchDriver | `0x7e885c0` | `AppleMultitouchDeviceUserClient` | direct methods | 12/12 [O] |
| AppleSMC | `0x7ee64a8` | `AppleSMCClient` | mix (1 adapter) | 3/3 [O] |
| FairPlayIOKit | `0x7f79a50` | `FairPlayIOKitUserClient` | 14 adapters + 7 methods | 21/21 [O]/[I] |
| IOAudio2Family | `0x7fd72b0` | **`IOAudio2Device`** (provider) | 14 adapters + 2 methods | 16/16 [O]/[I] |
| IOAudio2Family/trap | `0x7fd7580` | `IOAudio2Device` | 2 methods | 2/2 [O] |
| IOStreamFamily | `0x8074630` | `IOStreamUserClient` | 8 adapters | 8/8 [O]/[I] |
| IOStreamFamily/trap | `0x80747b0` | `IOStreamUserClient` | 2 adapters | 2/2 [O]/[I] |

Entry format corrected: the handler is the chained fixup at `entry+8`
(`target = base + qword_lo32`), not `entry+0`. Two handler shapes: direct
`*UserClient` method bodies vs authenticated vtable-dispatch adapters
(`bti; ldr x16,[x0]; movk #0xcda1; autda; add x16,#slot; ldr x8,[x16]; braa`),
whose real target is `[receiver_vptr + slot]`.

**Aiming the probes (writers vs readers).** With names in hand the runbook's gap
probes can be aimed rather than blind: writer-shaped selectors include
`AppleMultitouchDeviceUserClient::injectFrame` / `postKeyboardEvent` /
`setReport`, `AppleActuatorDeviceUserClient::setWaveform` /
`setHostClickControlRequested`, `IOStreamUserClient::openMethod` / `setModeMethod`,
and the FairPlay `ucEncrypt*` / `ProcessEncryptedData` family;
`reservedMethod` / `clientDied` / `recacheProperties` are not writers. (Class is
[O]; the exact method name is [O] where the vtable slot lands on a `+0x0` symbol
start, else [I] — see the inventory's §6 caveat.)

**Unchanged:** openability is still device-gated (`svcscan all`), and the G12
coverage count stays **6/14 covered, 8/14 gaps** until the device run executes §4.
Standing gate unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501.

---

## 7. Gap close-out is one verified-safe step (2026-11-16) — [O]

Dry-run of the §3 close-out (output to a temp path; harness untouched),
`gen_svc_sweep.py <kctriage.json> /tmp/out.swift --generic` for all six gap
classes, confirms two things a device session needs before it regenerates in anger:

**End-to-end verified (2026-11-16) [O].** The *whole* recipe below was executed
against the real whole-plane capture (`results/svcscan_openable_24A446.txt` copied
in as `svcscan.txt`), not just the generator: the scratch tree was regenerated,
`xcodegen generate` run, and `xcodebuild … -sdk iphoneos -configuration Release
CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build` **SUCCEEDED with 0 errors**,
producing `VTDraw.app` (Mach-O 64-bit executable arm64). The generated table =
**6 exact-shape services / 302 shapes / +20 generic services**, with `--add
AppleSMC=com.apple.driver.AppleSMC` contributing `AppleSMC shapes=7 maxsel=6` (the
`--generic`-only run would have shown 5 / 295 / 20). So the close-out recipe is
verified from `svcscan.txt` through a linkable device binary — nothing about it is
untested but the device run itself.

* **The regeneration preserves the wired table.** `gen_svc_sweep.py` rebuilds the
  whole file from the module constants `CLASS2KEXTS` + `NO_TABLE`, so passing only
  `--generic` cannot drop an existing service. Verified: the 5 non-empty
  exact-shape services survive (`AppleCLCD2`, `AppleJPEGDriver`,
  `H1xANELoadBalancer`, `IOMobileFramebuffer`, `IOSurfaceRoot`; `AGXAcceleratorG14P`
  and `AppleM2ScalerCSCDriver` are in `CLASS2KEXTS` but emit **0** shapes — they
  carry no `kctriage` tables, see §3), and the generic list is the **15** base
  `NO_TABLE` services (14 original **+** the two 2026-11-16 coverage fixes, which
  swapped the phantom `AppleARMPMTempSensor` for the real `AppleARMPMUTempSensor`
  and added `AppleUserHIDEventService`) **+** the **5** `--generic` gap classes
  (`AppleSMC` is `--add`, not `--generic`) = **20**.
* **Apply from a HEAD-based scratch tree, not the canonical working tree.** The
  wiring target `JBApp/SvcSweepTable.swift` is **deleted** in the canonical
  working tree (it is one of the frozen dirty paths). Regenerate + build in the
  same isolated fashion `lab/kc/verify_app_build.sh` uses:

  ```sh
  # (device already ran `svcscan all` -> svcscan.txt)
  mkdir -p /tmp/gapapply/src && cd /tmp/gapapply/src
  git -C /path/to/sptm-lab archive HEAD JBApp project.yml SPBYHelper.xcodeproj | tar -x
  sed -i '' 's/^private func c_proc_pidinfo/func c_proc_pidinfo/' JBApp/SSHServer.swift
  python3 /path/to/sptm-lab/lab/kc/gen_svc_sweep.py \
      /path/to/sptm-lab/results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json \
      JBApp/SvcSweepTable.swift --svcscan svcscan.txt \
      --generic FairPlayIOKit --generic IOAudio2Family --generic IOStreamFamily \
      --generic AppleMultitouchDriver --generic AppleActuatorDriver \
      --add AppleSMC=com.apple.driver.AppleSMC
  xcodegen generate --spec project.yml
  xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -sdk iphoneos \
      -configuration Release -derivedDataPath /tmp/gapapply/dd \
      CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build
  # then install VTDraw.app and run `selsweep` per §4
  ```

  (Flags mirror the *tested* `lab/kc/verify_app_build.sh` recipe — that script is
  the one verified to build HEAD + the one-line fix with 0 errors; keep the two in
  sync so the gap rebuild cannot differ from the verified one.)

  Wire only the classes `--svcscan` reports **openable** that are still un-wired
  (§3: `AppleMultitouchDriver`/`AppleActuatorDriver`/`AppleSMC` are expected to be
  *non*-app-openable; if `svcscan` confirms, those maps correctly stay host-only
  and their flags are simply not passed).

  **Route per kext, verified (2026-11-16).** Of the six gap kexts, five carry no
  classic `kctriage` table at all (`FairPlayIOKit`, `IOAudio2Family`,
  `IOStreamFamily`, `AppleMultitouchDriver`, `AppleActuatorDriver`) → `--generic`
  (the blind size-ladder grid). **`AppleSMC` is the exception**: `com.apple.driver.AppleSMC`
  *does* carry a classic table (7 entries, sels 0..6), so `--add
  AppleSMC=com.apple.driver.AppleSMC` emits **7 exact declared shapes** (`sel0
  so=1; sel1/2 sos=60; sel3 st=88; sel4-6 so=1`) — the precise surface, not a
  probe. `--add` was dry-run-verified: it injects the class into `CLASS2KEXTS`
  and emits its shapes (a control run `--add ProbeSvc=…AppleJPEGDriver` produced
  a `ProbeSvc` block). This matches the §3 table's "`--add` may emit; else
  `--generic`" row for `AppleSMC`.

The `--generic` grid (sels 0..9 × scalar/struct size ladder) is a *probe*, not an
exact-shape reproduction — the selector-map family validates sizes inside the
handler (§3), so a hit is a non-`kIOReturn`/crash, not a shape-match.

Still device-gated: openability (`svcscan all`), and the actual gap sweep.
Standing gate unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501.

---

## 8. Runbook tokens re-validated against HEAD (2026-11-16) — [O]

Independent check that §4/§4.1 are runnable **as written** at HEAD (`a stale name
aborts the run`, §2). Source of truth: `HEAD:JBApp/SSHServer.swift` (166 `case "`
tokens) plus the probe enums it calls.

| check | result |
|---|---|
| §4/§4.1 first-tokens (`svcscan`, `selsweep`, `ioscall`/`iospin`, `f1test`, `scalerfuzz`, `agxfuzz`/`metalfuzz`, `jpeg`/`jrace`, `probe`/`dirace`, `anefuzz`/`anecall`, `imfrace5`, `portcount`/`ipc1race`, `necpfuzz`, `ksysfuzz`, `decmpfs`, `amfid`) | **21/21 present** |
| §4/§4.1 argument sub-tokens (`all`, `fdprobe`, `secs=`, `status`, `hits`, `journal`, `bisect`, `leak-summary`, `repeat`, `groom`, `groom-ports`, `control`, `fuzz`, `-didevice`, `svc=`) | **all present** |
| `amfid load <name>` / `amfid raw <hex>` | present as **modes inside `AmfidProbe.run(mode:arg:)`** (`HEAD:JBApp/ExploitCore.swift`), not dispatch `case` tokens |

No §4/§4.1 command or argument token is stale at HEAD. (The `JBApp/SvcSweepTable.swift`
gap-close-out path is separate and covered by §7.)

---

## 9. Primitive oracles (read/write) — procedure, runnable on existing commands [O]

The "primitives" half of the objective: what a device pass runs to *confirm or
falsify* a kread/kwrite primitive, given the static passes closed negative. Both
oracles use **existing** §4 commands — no harness edit — so they add no
build dependency beyond §7.

### 9.1 Read-leak oracle (G14) — `leak_classify.py`

`results/kernel_read/tools/analyze_reads.py` proved the method (Cinder27
fingerprint) but was decmpfs-only with hard-coded paths. Generalised this session
into **`lab/kc/leak_classify.py`** (unit-tested: `lab/test_leak_classify.py`, 13/13
pass). Given one or more device-returned buffers it reports:

| signal | meaning |
|---|---|
| kernel-range qword (offset + value) | a user buffer holding a raw kernel pointer is, by itself, a disclosure |
| run-to-run fingerprint | output differing across repeat runs = uninitialised memory |

and a named verdict: **STABLE-DISCLOSURE** (kernel qword at a fixed offset across
runs → re-readable kernel value), **UNSTABLE-DISCLOSURE** (kernel qwords move →
heap/stack leak), **UNINITIALISED-NO-POINTER**, or **CLEAN**.

**Prerequisite — the vectors must be generated and pushed first.** `decmpfs
repeat` reads `Documents/decmpfs_vectors/manifest.json`; with none present it
logs `no vectors in Documents/decmpfs_vectors — push blobs from host first`
(`JBApp/DecmpfsSweep.swift` `loadVectors`, HEAD line 561) and writes **nothing**.
The on-disk `results/decmpfs_vectors/` is a partial review copy (`decmpfs.hex` +
`original.sha256` only), so the host must regenerate and push. The generator's
source is committed at `HEAD:results/kernel_read/tools/decmpfs_gen.py` (the
`lab/decmpfs_gen.py` path in older notes is stale) and is **deleted in the dirty
working tree** — extract it, with its `decmpfs_sweep.py` sibling, to scratch:

```sh
T=/tmp/decmpfs-tools; mkdir -p $T
git show HEAD:results/kernel_read/tools/decmpfs_gen.py   > $T/decmpfs_gen.py
git show HEAD:results/kernel_read/tools/decmpfs_sweep.py > $T/decmpfs_sweep.py
( cd $T && python3 decmpfs_gen.py gen --out /tmp/decmpfs_vectors )   # manifest.json + per-config blobs
# the manifest is read FIRST — push it, then the config's blobs
python3 lab/spby_remote.py push /tmp/decmpfs_vectors/manifest.json \
    decmpfs_vectors/manifest.json
for f in decmpfs.hex rfork.bin original.bin original.sha256; do
  [ -s /tmp/decmpfs_vectors/chunked-produce0-one/$f ] || continue   # skip absent/0-byte (inline rfork)
  python3 lab/spby_remote.py push /tmp/decmpfs_vectors/chunked-produce0-one/$f \
      decmpfs_vectors/chunked-produce0-one/$f
done
```

(Verified: the HEAD generator emits `manifest.json` + 8 configs, each with
`decmpfs.hex`/`original.bin`/`original.sha256` and — for chunked configs —
`rfork.bin`; `chunked-produce0-one` is the primary hostile trigger. `manifest.json`
must be pushed **and** each config's blobs; the bridge cannot push a zero-byte
file, so skip `rfork.bin` for inline configs — absent means empty, and
`loadVectors` treats a missing `rfork.bin` as empty. Push **all** hostile configs
the oracle should score, not just one.)

Procedure (uses the decmpfs read-back surface, which the G1 read-half already
exercises):

```sh
python3 lab/spby_remote.py run "decmpfs leak-summary"   # in-app kernel-qword tail
python3 lab/spby_remote.py log 40                   # tail decmpfs_results.log
# repeat captures the raw read-backs to Documents/decmpfs_reads/<vector>_r<k>.bin
# (a DIRECTORY — the per-run files are inside it; the sweep above only logs):
python3 lab/spby_remote.py run "decmpfs repeat 2"
python3 lab/spby_remote.py pull Documents/decmpfs_reads/chunked-produce0-one_r1.bin reads_r1.bin
python3 lab/spby_remote.py pull Documents/decmpfs_reads/chunked-produce0-one_r2.bin reads_r2.bin
python3 lab/kc/leak_classify.py reads_r1.bin reads_r2.bin --json verdict.json
```

`pull` (host-side, `lab/spby_remote.py`) is the read half of this oracle: it runs
`statfile <name>` for the byte count, then `readfile <name> <off> <len>` in
~18 KB windows (so each base64 reply is one `CHUNK`-sized line), decodes them back
to exact bytes, and writes the local file. Pure-layer unit-tested without a device
by `lab/test_spby_pull.py` (8/8: size parse, base64 decode, error-line rejection,
multi-window chunking, empty file). It pulls one **file**, so the path is the
per-run `<vector>_r<k>.bin` inside the `decmpfs_reads/` directory, not the
directory itself (`decmpfs repeat N` produces `r1..rN` per hostile vector).

The same tool scores any `ioscall`/`iospin`/`selsweep` blob captured to a file. A
**STABLE-DISCLOSURE** is the only outcome that is a read primitive; the others are
leak candidates or noise. The static complement (`results/g14_stack_leak_2026-11-15/`)
found **0** candidates in the 251 decidable constant-length sites; this oracle is
the dynamic complement for the **41** non-constant-length sites it left undecided.

**Real-data validation [O] (2026-11-16).** Run against the four recorded device
read-backs (`HEAD:results/kernel_read/leak_samples/chunked-produce0-one_{r1,r36,r40,r42}.bin`),
the tool reproduces the independent `README.txt` table exactly — per-run
kernel-range qword counts **1 / 43 / 105 / 73** — finds the r40 monotonic pointer
array at `+0xd220` (`0xffffffff5e03fea0…`), and returns **UNSTABLE-DISCLOSURE** with
`stable=[]`, i.e. "kernel pointers appear but move across runs", matching the
documented "**0** offsets held the same nonzero qword in ≥6/50 runs". So the oracle
is validated on real buffers, not just the synthetic unit cases.

### 9.2 Write-direction oracle (G15/G16) — pattern + guard boundary + panic

`results/g15_stack_copyin_2026-11-16/` left the write class negative-with-caveat:
the **26** computed-length `copyin` sites were each matched to a guard/bound by
hand, and the intra-frame caveat was closed statically by `local_extent.py`. The
dynamic test drives those surfaces past the guard:

```sh
python3 lab/spby_remote.py run "ksysfuzz fdprobe"
python3 lab/spby_remote.py run "ksysfuzz all 400 0 <seed>"   # detached
python3 lab/spby_remote.py run "ksysfuzz status"             # then: hits / journal
```

Oracle: pattern-fill the user source and drive lengths **at** the guard boundary
(the 26 hand-matched sites) and just past it; a kernel panic / corrupted return is
the hit, bisected with `ksysfuzz bisect LO HI`. Attribution to a specific copy-in
site requires the panic frame from `panic_pulls_*`. No new command is needed; a
clean run is a negative, not a proof (the guard-boundary set is hand-matched).

**Not claimed:** either oracle having been run, or any primitive. Both require the
device; the static passes stand at `target proof: CLOSED`, kread `NONE`, kwrite
`NONE`, uid 501.

---

## 10. `svcscan all` cap footgun + the existing whole-plane capture as bounded evidence (2026-11-16) — [O]

### 10.1 The decisive command carried a silent cap (corrected)

Every citation of the G12 decisive command in this tree said **`svcscan all 30`**,
which is wrong: `cmdSvcScan` (`HEAD:JBApp/SSHServer.swift`) reads the first bare
integer as the node cap —

```swift
let cap = args.compactMap { Int($0) }.first ?? 20000   // help: svcscan [all] [CAP]
```

so `svcscan all 30` walks **30 nodes**, not the whole plane. This is exactly the
footgun already logged in `results/tooling_bugs_and_live_targeting_2026-11-10.md`
§1.2 ("*any* bare number on the command line becomes the node cap" — the "180
node" figure there was the same self-inflicted truncation). Corrected this session
across `docs/GREY_AREAS.md`, `docs/NEXT_DEVICE_SESSION.md`,
`results/g12_gap_map_inventory_2026-11-16.md` and here: the decisive command is the
**bare `svcscan all`** (default cap 20000), which is what produced the existing
captures below. A census run as `svcscan all 30` would have silently missed
~98.7% of the plane and reported the gap as "closed" on near-empty data.

### 10.2 The existing capture is a real whole-plane census — bounded evidence

`results/svcscan_openable_24A446.txt` (MiPhone, 2026-11-07) is a genuine
`svcscan all` capture: **1649 nodes, 392 unique classes, attempts=1, 21
openable**. The independent 2026-11-10 capture
(`results/toolfix_live_svcscan_2026-11-10.txt`, **1081 nodes, 312 classes,
attempts=1, 20 openable**) agrees on the shape.

Against the six G12 gap kexts (`FairPlayIOKit`, `IOAudio2Family`,
`IOStreamFamily`, `AppleMultitouchDriver`, `AppleActuatorDriver`, `AppleSMC`):

| observation | count | detail |
|---|---|---|
| gap kexts openable | **0/6** | none of the six ever appears in the OPENABLE block |
| gap kexts whose `*UserClient` class is present in the plane | 4/6 | `AppleMultitouchDeviceUserClient`, `AppleSMCClient`, `IOAudio2DeviceUserClient`, `com_apple_driver_FairPlayIOKitUserClient` |
| those clients openable | **0/4** | present as nodes, but `IOServiceOpen` fails for all types 0-7 |
| gap kexts entirely absent (no service, no client) | 2/6 | `IOStreamFamily`, `AppleActuatorDriver` |
| un-wired openable classes flagged by `gen_svc_sweep.py --svcscan` | **0** (after the §tool fix) | was 2 (`AppleARMPMUTempSensor`, `AppleUserHIDEventService`); see the tool commit |

`svcscan` decides openability the way G12 asks — from the app's own task (uid 501,
sandboxed), trying `IOServiceOpen(node, mach_task_self, type)` for `type` 0-7 — so
this is the *app-openable* surface, not a name-match.

### 10.3 Why coverage stays OPEN

This is evidence **toward** the G12 CLOSED branch, not the close-out:

* **attempts=1** — the harness's own robustness loop retries the walk; the census
  is a single pass and the runbook's decisive run should be fresh.
* **single app context** — a uid-501 sandboxed client; a differently-entitled or
  root client could see a larger set (out of scope for the app-openable question,
  but it bounds the claim's scope).
* **the close-out is the sweep, not the census** — even if all six are confirmed
  non-openable, coverage closes by *not* wiring them (§7: the `--generic` flags
  are simply not passed), which is a device run.

**Coverage: OPEN.** The decisive test is a fresh bare `svcscan all` (default cap)
on an online device plus the `--generic` sweep (§4, §7). Standing gate unchanged:
`target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

---

## 11. Runbook argument *semantics* re-validated (not just token presence) (2026-11-16) — [O]

§8 checked that every token **exists**; this checks that each numeric/positional
argument **means** what the table says — the failure class §10.1 exposed
(`svcscan all 30` parsed `30` as the node cap). Each parser read at HEAD
(`HEAD:JBApp/SSHServer.swift`):

| runbook form | parser | meaning | verdict |
|---|---|---|---|
| `svcscan all` | `cap = args.compactMap{Int}.first ?? 20000` | `all` = show-all; no bare int → default cap 20000 | ✅ (the old `all 30` capped at 30, §10.1) |
| `selsweep secs=90` | `secs=` → `Double` | 90 s budget | ✅ |
| `iospin 10 10` | first two ints = minSel,maxSel; guard `maxSel < rows.count(60)` | table-A row 10 | ✅ (row 10 is `st/sto=-1`, the variable-SOUT shape) |
| `ioscall` | first int = sel (default 5); `svc=`/`type=` key=val; only bare `async` is positional | sel 5 | ✅ |
| `imfrace5 200` | `[iters] [name] [bursts] [secs]` | iters=200, name=AppleCLCD2, bursts=4, 90 s | ✅ |
| `ipc1race 30 4` | `[secs] [threads]` | 30 s, 4 threads | ✅ |
| `ksysfuzz all 400 0 <seed>` | `mode=maxn iters seed` | mode=all, maxn=400, iters=0 (whole-mode), seed 4th | ✅ |
| `anefuzz` / `anecall` | no args (fixed 11-probe list) | exact-size sels 0..10 | ✅ |
| `scalerfuzz` | no args (fixed 12-probe list) | 12 selector pins | ✅ |
| `dirace [IT] [RD] [COUNT]` | positional | iters / rounds / count | ✅ |
| `probe -didevice [TYPE]` | `-didevice` consumed; optional trailing type | disk-image probe | ✅ |

**Result:** the `svcscan all 30` cap was the **only** numeric-argument footgun in
§4/§4.1; every other argument parses as the table intends. One descriptive
imprecision is fixed: row 3 said "sel10/70"; table A has **60** rows and its
variable-SOUT row is index **10**, so the row now reads "row 10 of 60 / `iospin 10
10`". No §4/§4.1 command or argument is now semantically stale or misleading at
HEAD. Standing gate unchanged: `target proof: CLOSED`, kread `NONE`, kwrite
`NONE`, uid 501.

---

## 12. G17/G18 device path — gated on one harness dispatch case (2026-11-16) — [O]

The two newest input classes each have a bounded-negative **static** resolution
and an oracle, but **no HEAD command reaches them**. At HEAD
(`git show HEAD:JBApp/SSHServer.swift`) the harness calls `IOServiceOpen`,
`IOConnectCallMethod` and `IOConnectCallAsyncMethod` only — it never calls
`IOConnectSetCFProperties` (G17, `results/iokit_property_path_2026-11-16.md`) or
`IOConnectSetNotificationPort` / `IOConnectAddClient` / `IOConnectGetService`
(G18, `results/mig_scalar_dispatch_2026-11-16.md`). Both are therefore named gaps
(`lab/kc/device_surface_matrix.py`, entry-class section), not silently dropped.

The moment one `case` exists in the harness dispatch, the device procedure is:

| class | API the token adds | argument vector | oracle (what a hit is) |
|---|---|---|---|
| **G17** | `IOConnectSetCFProperties(conn, cf)` | adversarial / deeply-nested CF containers, plus a payload just over the static **4 MiB** cap (`cmp w20,#0x400,lsl#12`) | a non-`kIOReturn` crash/panic, or a leak-shaped output byte count |
| **G18** | `IOConnectSetNotificationPort(conn, type, port, ref)` | `type` swept across `[0, count]` **and** `[-1, count+1]` on an openable client that indexes at `+0x548` (AHSPowerInterfaceUserClient `0xa9349a8`, AppleSMCSensorDispatcherUserClient `0xa934d5c`, IOHIDEventServiceUserClient `0xa935054`); plus `IOConnectAddClient`, `IOConnectGetService` | a non-`kIOReturn` crash is the hit; a clean `kIOReturn` across the boundary is the negative |

**G19 differs: it is reachable in HEAD — no harness change needed.**
`ApplePPMUserClient` (F2/F3) has the same static verdict (CLOSED,
unreachable-with-caveat — `docs/GREY_AREAS.md` G19), but its decisive test is
*opening the provider*, and HEAD's `probe <name> -types` already runs
`IOServiceGetMatchingService` + `IOServiceOpen(type 0..7)` on an arbitrary name.
So `probe ApplePPMCPMS -types` (runbook §4, **row 14**; campaign row in
`lab/kc/device_campaign.py`) is drivable today: expect `NoDevice`/`NotPrivileged`
on every type (the class requires `com.apple.private.ppm.client`). A success-open
is the OPEN branch; it then needs the sel[30] fixed-size follow-up (byte-count
the 9984-byte output), which *would* be a new case.

Both are one-line additions to the forbidden dirty `JBApp/SSHServer.swift` (the
objective's "prep" half); until that file is resolved they stay catalogued as
gaps and the runbook above executes without them. **Not claimed:** either test
having been run, or any primitive. Standing gate unchanged: `target proof:
CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.
