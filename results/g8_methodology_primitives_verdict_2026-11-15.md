# G8 — METHODOLOGY §1 extra primitives (host-only grade)

Grey item **G8** (`docs/GREY_AREAS.md`): real-world impact of the SPTM/DART
retype TOCTOU needs two additional primitives beyond the timing window
(`docs/design/METHODOLOGY.md` §1). Each fork graded independently from
evidence already on disk. No device re-runs.

| Fork | METHODOLOGY name | Grade |
|---|---|---|
| (1) | physical-address / DART-handle disclosure (stable-offset oracle) | **CLOSED** |
| (2) | DMA-capable client (app-reachable fire) | **OPEN** |

---

## (1) PA / DART-handle disclosure — CLOSED

**OPEN criterion [D]:** a stable-offset oracle that yields a usable PA or DART
handle for aiming. **CLOSED criterion [O]:** measured negative on the only
app-reachable kernel-memory disclosure, with no later stable-offset win.

| Claim | Label | Citation |
|---|---|---|
| decmpfs type-4 under-production returns a 64 KiB stale kernel chunk slot | [O] | `results/kernel_read/README.md` §1; `results/decmpfs_disposition_2026-11-05.md` |
| **0 offsets** hold the same nonzero qword in ≥6 of 50 `chunked-produce0-one` runs; same for 20 `groom-ports` | [O] | `results/decmpfs_stability_2026-11-05.md`; `results/kernel_read/README.md` §1 |
| Later pointer-shape audit: 0 known A446 image-range matches; fresh 3-run sample still 0 stable | [O] | `results/decmpfs_pointer_shape_audit_2026-11-09.md` |
| OPERATIONAL_TRUTH: decmpfs **CLOSED as a lead** — shaping works, stability does not; not a KASLR/`ucred` oracle | [O] | `docs/OPERATIONAL_TRUTH.md` (decmpfs pin 2026-11-05) |
| IOSurface sel6 output: **ZERO** kernel-range pointers (2 device runs) — KASLR via sel6 dead | [O] | `docs/OPERATIONAL_TRUTH.md` (IOSurface pin) |
| IMF sel15 permanently gated / not a pre-Pwn leak | [O] | `docs/OPERATIONAL_TRUTH.md` (IMF pin); `results/imf_sel15_closed_2026-11-05.md` |
| SPTM `:5350` `kread64` is a stub (`0xff`), not a kernel dump | [O] | `results/kernel_read/README.md` §2 |
| DART/AGX stale-mapping campaigns: **0** structured 16K PTE read-backs | [O] | `results/kernel_read/README.md` §3; `results/kernel_read/evidence/CAMPAIGN_20261104.md` |

No newer `[O]` file on disk reports a stable-offset win that would re-open this
fork. Grade: **CLOSED**.

---

## (2) DMA-capable client — OPEN (literal METHODOLOGY)

### Reading lock

METHODOLOGY §1 names two *separate* exploitation prerequisites next to the
TOCTOU itself: (a) PA/handle disclosure, (b) **controlling a DMA-capable
client**. That wording is fire/control of a DMA issuer, not “client that has
already completed the full §4B→§4D→§4E bypass chain.” The PA oracle is fork
(1); the chain’s aimed-read half depends on (1) plus formation, not on whether
a client can fire.

G8’s note tying (2) to GOT-helper symbolication conflates this fork with G9
(DART-side hardening inference). `reports/iodart_got_helpers_24A446.md`: GOT
VAs resolved `[O]`, human-readable names still open — that does not negate
measured userspace DMA fire.

### DMA fire exists — measured [O]

| Evidence | Label | Citation |
|---|---|---|
| `AppleJPEGDriver` + `IOMobileFramebuffer` open=`0x0` from uid-501 container | [O] | `results/probe_reachability_2026-10-26.txt` |
| Type sweep: JPEG/DCP open types 0–7; `AGXAccelerator` opens at type 1 | [O] | `results/probe_typesweep_2026-10-26.txt` (CLAUDE.md §3.1) |
| `AVEDmaClient` preflight PASS — VideoToolbox `RequireHardware` via dart-avd; 36 trials, `hardware_measurement: true` | [O] | `results/race_campaign_2026-10-26.txt` |
| `MTLBlitClient` Metal blit path: clean fires, `hardware_measurement: true` | [O] | `results/race_formation_modes_2026-10-26.txt` (CLAUDE.md) |
| `noCopy`/munmap: GPU blit after unmap delivered canary ⇒ device mapping outlived CPU release (first half of §4B) | [O] | `results/madvprobe_reclaim_primitive_2026-10-28.txt` |

### Bypass-chain sufficiency — still unproven [O/I]

Under a *stricter* reading (“client sufficient for the full bypass chain”),
this would stay **CLOSED / unproven**:

| Limit | Label | Citation |
|---|---|---|
| VT reference-read never touches canary’d pool buffers — VT §4B route CLOSED | [O] | CLAUDE.md pref-mode close; race formation notes |
| Widened Metal spray: stale mapping holds, **0** structured PTE pages | [O] | `results/madvprobe_reclaim_primitive_2026-10-28.txt` §7–§8 |
| JPEG encoder session needs poweron entitlement / stage-C patches; without them `jrace` refuses | [O] | CLAUDE.md JPEG/jrace notes; OPERATIONAL_TRUTH JPEG surface |
| Aimed §4D / §4E never demonstrated; 0 structured hits across campaigns | [O] | `results/kernel_read/README.md` §3–§4; OPERATIONAL_TRUTH Path A |

That stricter grade is recorded here for clarity; it is **not** what
METHODOLOGY §1 names as primitive (2). Literal grade: **OPEN**.

---

## Honest limits

- Host-only re-grade of prior `[O]` evidence; no new device numbers invented.
- Sim / stub runs are not hardware rates and were not used as hit evidence.
- Fork (1) re-opens only on a new measured stable-offset run; fork (2)’s
  literal OPEN does not imply a demonstrated SPTM bypass.

VERDICT_PA_ORACLE: CLOSED
VERDICT_DMA_CLIENT: OPEN
