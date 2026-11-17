# Device session 2026-11-16 — §4 runbook executed after container migration

** scope.** First full device pass since the app reinstall; §4 rows 1–6 and
9–14 executed on-record, rows 7/8 documented as prerequisite-absent (per the
runbook's own false-negative rule), row 2 closed after characterizing a
previously unknown `selsweep` wedge. Helper identity verified before every
phase. Read-only: no KRW label anywhere, no kernel write attempted.

## Identity and container migration (resolved, flagged)

- `MiPhone` <DEVICE_UDID_14_6> (iPhone14,6) online at Wi-Fi 192.0.2.30
  (SSH :2224); helper `XPC_SERVICE_NAME=UIKitApplication:com.sptm-lab
.SPBYHelper2[8510]`; `id` = uid 501 throughout ("stage C kernel-write ucred
  patch has not landed").
- The pinned data container `712CCE55-8197-4E5B-8867-361AB57976CB` is **gone**
  (`ls: No such file or directory`); the helper now runs from
  `BF41D0E3-FA99-4485-90CA-9DB1B38E6C81` with all historical files present and
  mtimes preserved (journals from Nov 9 onward intact). `selsweep.txt` still
  referenced the old path (written pre-migration); **fresh sweeps resolve the
  journal path to the new container** — i.e. the path is now recomputed, not
  pinned. Classified: **app-update container migration**, not a hijack; the
  delta is recorded, work proceeded read-only.

## Row 1 — `svcscan all` (bare)

**1081 nodes, 312 unique classes, 20 openable** (prior capture: 1649 nodes —
plane is state-dependent). Captured: `lab/tmp_work/svcscan_all_2026-11-16.out`.
Openable: AGXAcceleratorG14P[1], AppleCLCD2[0-7], AppleJPEGDriver[0-7],
AppleKeyStore[0-7], AppleM2ScalerCSCDriver[0-7], H1xANELoadBalancer[1,4],
IOHIDEventDriver[2], IOSurfaceRoot[0], and 11 sensor/HID type-2 services
(AHSTemperatureReporter, AppleARMPMUPowerSensor, AppleARMPMUTempSensor,
AppleEmbeddedNVMeTemperatureSensor, AppleICA60, AppleM68Buttons, AppleMesaShim,
AppleProxHIDEventDriver, AppleSPUButtonDriver, AppleSPUCT709,
AppleSPUHIDDriver, AppleSPUMesaDriver). All runbook surfaces present.

## Row 2 — `selsweep`: a two-sided result

**Negative finding (tool/attack surface):** the 90 s whole-sweep wedged the
sweep thread. Three reproductions, all on the same shape:

```
PRE svc=AppleCLCD2 sel=6 si=3 st=0 so=0 sos=0 pat=3   ← last journal line, ×3 runs
```

- Failure signature: journal PREs continue normally through the sequence, then
  the process stops issuing (no further PREs, no POST, no crash; SSH lifetime
  is innocent — the in-process budget never completes after the wire budget
  expires). Upper bound on the block: **≥330 s** (third probe capped at 15 s
  + overhead; process stayed wedged that long).
- Device stays healthy: `id` responds throughout; `probe AppleCLCD2`
  open/close = `0x0` while a wedged sweep call was torn down mid-flight.
- Existing precedent was **not** evidence of harm: the 17:34 targeted run had
  `si=3 st=0 so=0 sos=0` at sel6 → `0xe00002d5 (3p)` in its digest — that
  shape is blocked at 4 patterns but survives 3.
- Everything else in the 85-shape/60-selector matrix completes (85 shapes,
  363 calls at 3 patterns, 60.6 calls/s), so the wedge is one
  (svc, sel, si, ioc, pattern) tuple: a blocking call — the previously
  unknown failure mode this run was designed to surface.

**Completion method:** per-service slices sized to the SSH window (the sweep
does not survive disconnect; only detached campaigns do):

| slice | calls | worst outcome |
|---|---|---|
| AppleKeyStore | 1800 | all `0xe00002e2/0xe00002f0` |
| AppleM2ScalerCSCDriver | 8 | `0xe00002c7` |
| AppleJPEGDriver | 40 | sel0/sel2 `0x0`; rest `0xe00002bc/0xe00002cc` |
| AGX+IOSurface+H1xA+IOHIDEvent | 2832 | all kIOReturn-class |
| 12 type-2 sensor/HID services (one batch) | 19800 | all `0xe00002c5/0xe00002cd/0x0` |
| AppleCLCD2 pats=3 | 363 | 3 reached shapes: sel5, sel6, sel48 |
| AppleCLCD2 sel5 pats=4 | 8 | `0xe00002bc/0xe00002c1` |
| AppleCLCD2 sel48 pats=4 | 4 | completed; digest shows `3p` (pat3 outcome not surfaced) |

Denial census (23,132 sweep calls this pass, one device):
`: 0x0=8, 0xe00002bc/_cc/_bd/_c7/_cd/_c2/_c1/_c8/_d5/_e2/_f0, 0xfffffecd, 0x1…`
— every observed kr is a documented kIOReturn, **no novel oracle code, no
crash/panic anywhere in the sweep**. Row 2 closed: face pass complete except
the single documented wedge tuple.

## Row 3 — `ioscall` / `iospin` (IOSurfaceRoot table A)

`iospin 0 59 40` full table A: all selectors return documented kIOReturn
codes (`0xe00002c2/c1/bf`, successes at sel32/36/40); row-10 oracle reached
explicitly via `iospin 10 10` → `sync sel 10 shape si=0 st=24 so=0 sto=256
→ 0xe00002c2` — the variable-size-in-and-out dispatch executed and denied
cleanly. No crash, no leak-shaped kr.

## Row 4 — `f1test` (IOSurface compressed-plane wrap)

wrap `kr=0x0` ACCEPTED (id=16, `sliceCount=0x4 headerPerSlice=0x40000000
dataPerSlice=0x4000 planeSize=0x40` echoed in the sel0 reply, `outSz=0xc68`),
ctrlw correctly rejected `0xe00002c2`, normal control `0x0`. Matches the
documented-live 24A446 state: wrap accepted at creation, **no cross-object
OOB**, no crash. (`f1test agx` — row-6 substitute — additionally: AGX open
type 1 `0x0`; sel8 type-0x82 for normal sid=13 `gpuVA=0x1500000000
span=0x4000` and wrap sid=16 `gpuVA=0x1500008000 span=0x10000` — the wrap
resource maps at the wrapped span; no misvalidation observed.)

## Row 5 — `scalerfuzz` (M2ScalerCSCDriver)

All 12 exact-size selector pins returned: sels 5/10/11 → `0x0`, sel7 → `0x1`
(bool success with `st_in=0x8`), sel9 → `0xe00002bd`, sel6 → `0xe00002e2`,
rest `0xe00002c2/0xe00002c7/0xe00002f0`. Consistent with the pre-closed
T-M2S-PLANES negative: no caller-supplied surface delivery, no corruption.

## Row 6 — `agxfuzz` / `metalfuzz`: **runbook delta — commands absent**

`agxfuzz` and `metalfuzz` do not exist in helper build SPBYHelper2
(`help` lists no such commands; the runbook predates this helper iteration).
Nearest covered surface executed instead: `f1test agx` (above). The runbook
row should be updated to either name the replacement or note the gap.

## Row 7 — `jpeg` / `jrace`: prerequisiteAbsent, not a negative

`jpeg` output matches the runbook's predicted false-negative signature:
`s8 poweron(1) → 0xe00002bc` (ent-gate bit clear / delegate NULL) — the stage
C JPEG entitlement bypass patch was not applied, so `jrace` was not run. Any
"clean" row-7 verdict would be a false negative; recorded as
**prerequisite-absent**.

## Row 8 — `probe -didevice` / `dirace`: prerequisite-absent

`svc=0x0` — no `AppleDiskImageDevice` instance present (no disk image
mounted); `DIDeviceIOUserClient unreachable`. Recorded as
**prerequisite-absent**, per the runbook.

## Row 9 — `anefuzz` + `anecall` sweep (H1xANELoadBalancer)

`anefuzz`: sel0 (st 0x88 in/0x88 out) and sel1 (`0x0`); sels 2–10 all
`0xe00002c2` (exact sizes `0x20/0x38/0x10/0x18`). `anecall` shape-aware
sweep: type 4 sel 5 shape `si=1 st=0x828 so=1 sos=0` — baseline
`0xe00002f0`, **fill sweep val=0x00000000 distinct=0/522** (no fill value
moves the baseline outcome). No crash.

## Row 10 — `imfrace5 200`: gate negative, not a survived-race

Ran twice (default AppleCLCD2 fallback and explicit IOMobileFramebuffer —
both, since the plane census shows IMF not openable today): sel5 bring-up
`ok/fail 400/0`, but **all 1600 sel15 bursts → 0xe00002bc** (kr histogram
`0xe00002bc=1600`), `sel15 ok: 0`. `imfbringup` corroborates: post-setup
sel5 all five variants → `0xe00002bc`, sel15 w0=0x125e/0/0x1 →
`0xe00002bc`, sel20 → `0xe00002bc`. The race oracle never arms — a
prerequisite/gate negative, recorded as such.

## Row 11 — `portcount` + `ipc1race 30 4`

`portcount`: table_size=1365 in_use=200 headroom=1165; burst threshold
computed at start 1227 (ratcheted per round). `ipc1race`: 386 rounds, 55
entry-table growths, final_size=**68266** (50× growth), alloc ok=6,632,488
fail=0, notify register_ok=2,636,770 cancel_ok=2,627,796, sparm
arm_rounds=25648; kr histogram over 2,663,434 notify calls: `kr=0
count=2662418, kr=0xf count=1016` only. **survived=yes (no kernel abort)**.
The oracle is a panic at `0xa214000-0xa216000` captured from the console
after reboot — no panic occurred. Strong negative.

## Row 12 — `necpfuzz`

All probes errno-class (EFAULT/EINVAL/EPERM/ENOBUFS per option; TCP_MULTIPATH
opt 0x20 OK; loopback connect OK; PF_SYSTEM socket opens, opt 0x1120 →
EINVAL). The tool's standing `[O] BTJ dispatch pinned; reachability from
uid=501 requires device run` note is recorded. No crash.

## Row 13 — `ksysfuzz`: fdprobe + detached full campaign

`fdprobe`: 13 descriptors (inet/inet6 ×stream+dgram, unix ×stream+dgram,
route:raw, system:ctl, null/zero/random/urandom, aes_0). Campaign
`ksysfuzz all 400 0 20261116` detached, ran to completion (polling
confirmed `running=0`, phase 8 = ioctl terminal phase):
**26,844 calls** (seq 26844), errno spread EFAULT 2019 / EINVAL 2437 /
ENOSYS 223 / EPERM 5278 / EBADF 1265 / other 13384, ok=2238;
**oob=0 weak_overrun=0 userfault=0 slow_calls=0**; `ksysfuzz hits` →
1 record = **empty file** (pulled `ksysfuzz_journal.bin.hits`, 0 bytes).
No crash during or after. Row 13 = clean full-sweep negative.

## Row 14 — `probe ApplePPMCPMS -types`

All eight open types → `0xe00002c7 Unsupported` (expected: not
app-openable, `com.apple.private.ppm.client` required). No success-open ⇒
no sel[30] follow-up. Expected negative.

## Session artifacts

Local: `lab/tmp_work/svcscan_all_2026-11-16.out`,
`slice_{keystore,m2scaler,jpeg,batch_small,batch_sensors}_2026-11-16.out`,
`slice_clcd2_{sel0,pats3,sel5p4,sel48p4}_2026-11-16.out`,
`probe_{clcd2,ppmcpms,didevice}_2026-11-16.out`,
`ioscall/iospin10/iospin_full/f1test/f1test_agx/scalerfuzz/anefuzz/
anecall_sweep/imfrace5_200/imfbringup/portcount/ipc1race/necpfuzz/
ksysfuzz_{fdprobe,all_start,hits}_2026-11-16.out`,
`selsweep_journal_{,eod_}2026-11-16.log` (5.5 MB / 7.0 MB pulled).
Device: `selsweep_journal.log` (cumulative, now resolving to the new
container), `selsweep.txt` (pre-migration path string, stale), journals for
ksysfuzz/cfuzz/ipclong.

Remaining §4 items: the row-2 wedge tuple (`AppleCLCD2 sel=6 si=3 st=0 so=0
sos=0 pat=3`) is documented and reproducible ≥330 s — worth a standalone
confirmation at next access with a fresh device boot (rules out an
accumulated-state factor); rows 7/8 rerun after their prerequisites land.

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE` · uid 501
