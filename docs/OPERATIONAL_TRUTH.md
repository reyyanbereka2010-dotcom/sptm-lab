# Operational truth (single reference — no contradictions)

Use this when docs, logs, or UI disagree with older text.

## SPTM on the phone today

| Claim | True? |
|--------|--------|
| Firmware / SPTM diff analysis (27.0.1 vs 27.2) | **Yes** — host-side evidence |
| Lab simulator hit rates | **Model only** — not device measurements |
| Device `race` / TOCTOU campaigns got **root** | **No** — `uid=501` [O 2026-11-04] |
| Device got **kernel read/write** via SPTM path | **No** [O 2026-11-04] |
| App stage B magic `SPBY` = kernel compromise | **No** — in-app knock test only |

**SPTM device exploitation is not working without kernel read/write first.**

## `com.apple.sptm-jb.staging`

- **Not** an Apple service on stock iOS.
- **Not** something missing from your phone because you forgot to install it.
- A **planned lockdown service name** in `sptm_jb.py` for a **kernel agent that was never implemented or shipped** in this repo.
- Do not tell operators to “start the staging stub” as if it were a real daemon.

## SPBY Helper (VTDraw) app

- Talks the same **wire protocol** as `sptm_jb.py` on port **5350**.
- **Is not** a kernel agent. **Cannot** `kwrite` / `kread` kernel memory (`errNoKernelPrimitive`).
- Stage B over `--app-host` = **connectivity test**, not kernel payload execution.
- Stages C/D/E **require kernel rw**; the app stops honestly.

## Root

Success = **`uid=0`** on device after a **real** kernel memory write and ucred patch (stage C or §4E elevator).

## Path to uid 0 (main line, 2026-11-05)

```text
find kernel write on 24A446  →  patch ucred (stage C / §4E)  →  uid 0
```

- **Primary track:** Path B in `results/paths_to_root_24A446_2026-11-04.md` (kwrite hunt + optional decmpfs leak to aim).
- **SPTM TOCTOU (Path A):** still the in-repo **design** for stale-map → PTE → write; **not** the active main path — device campaigns never got §4D/§4E; 0 structured PTE hits [O].
- **CLOSED — latent, not pinnable from uid 501:** `ipc_port_request_*` family (CVE-2026-112507, Tim Michaud). Full instruction-level vuln↔fix and producer proof: `results/verdict_ipc_port_request_24A446_2026-11-05.md`. 24A446 has discarded-bound OOB **read** (`type` `0xfffffff00a214fe4`), **write** (`cancel` `0xfffffff00a215050`, `alloc` `0xfffffff00a21475c`), and **RMW** (`sparm` `0xfffffff00a214eac`); B119 adds `b.hi`→`brk #0xbffc`. Every `ie_request` producer is space+port locked and in-range; the only unlocked writer (`ipc_entry_grow_table` rescan, ipc_entry.c:743) **converges** because `ipc_entry_dealloc`/all modifiers call `ipc_entry_modified` (forces another pass). Not fired on device (`ipcfuzz` 11439/11439 kr=0; `ipclong` 40k×6). Even if fired: constrained primitives (PAC pointer / 8×zero / OR-1), needs leak+groom — not a uid-0 path.
- **Blocker unchanged:** no demonstrated **kernel write** → Stage C / app return `errNoKernelPrimitive` [O].

## Grey areas — explicit branch rule (2026-11-15)

No claim in this file may sit between OPEN and CLOSED. Items that were
ambiguous ("unclear", "inconclusive", "TBD", "under test") are catalogued in
`docs/GREY_AREAS.md`, each with the OPEN branch, the CLOSED branch, and the
one decisive test that picks between them. The kern read/write fork
(G1/G2 there) is branch-pinned in git: **`kern-read-open`** and
**`kern-read-closed`** carry per-branch decision docs under `docs/paths/`.
`main` stays CLOSED-leaning until a decisive test flips a grade.

## IMF pin (2026-11-05) [O]

- **sel 15 CLOSED** (`results/imf_sel15_closed_2026-11-05.md`): sel15 = masked-mod + readback of provider u32 `+0x378` via F(0x9aa424c). F's gate is u32 `0xfffffff007c6e448`, copied at boot from DTB `/chosen` `debug-enabled` into the AppleARMSMP SoCD config struct (`/chosen` parse at 0xfffffff00aa3644c, memcpy 0xaa84d30). Zero runtime writers in all text; stock iPhones = 0 → permanent `0xe00002bc` (matches 40k device calls). Not reachable pre-Pwn.
- sel 5 (v0, `0x6e0` struct) still 100% sequence success; only IMF path we own.
- Device reachable via SSH `192.0.2.50:2224` (phone IP flips 192.0.2.50 ↔ 192.0.2.20; re-probe both).

## IOSurface pin (2026-11-05) [O]

- **sel 6 (`create_surface_fast_path`) kr=0 from uid=501, no entitlements** — working surface-creation primitive; field order fixed to [W,H,PF,BPE,BPR,Alloc] (was wrong in first RE draft).
- **sel 6 output (3176 B) has ZERO kernel-range pointers** in 2 device runs (128×128, 64×64) — IOKit zero-fills; **KASLR leak via sel6 output is dead**.
- sel 34 (fn 0xfffffff009c60130, si=1 → 3176 B out): **CLOSED — entitlement-walled.** UC attach (+0xF8) requires `com.apple.private.iosurfaceinfo` / `com.apple.private.gpu-restricted` (checked at 0xfffffff009c60c30, flags UC+0x122/0x123). All scalars incl. real official surface ID → 0xe00002bf. Not exploitable unentitled.
- sel 13 (sto=40, no input, kr=0): free getter, undumped.
- Devices reachable via SSH `192.0.2.50:2224` (phone IP flips; re-probe `.142`/`.206`).

## decmpfs pin (2026-11-05) [O]

- **CLOSED as a lead.** 113910 is a **read-only** uninit-heap disclosure (type-4
  chunk that inflates to 0 bytes leaves the 64 KiB chunk slot unwritten; 27.2
  adds the under-production check). No kernel write.
- **Shaping works, stability does not:** `groom-ports` puts attacker fill bytes
  into the leaked slot, but **0 offsets** hold a same nonzero qword in ≥6 of 50
  runs. Pointer-shaped content appears **once at moving offsets** (best:
  `chunked-produce0-one_r40` = monotonic run of 99 kernel pointers at
  `+0x0d220`). Leak region is always `[0x00000,0x10000)`; the valid chunk slot is
  all-zero in all 50 runs.
- Cannot aim and cannot write → **not a path to uid 0**. Detail:
  `results/decmpfs_disposition_2026-11-05.md`, `results/decmpfs_stability_2026-11-05.md`.

Full ranking and side leads: `results/paths_to_root_24A446_2026-11-04.md`.

## Lead ranking update (2026-11-07) [O/D]

- **IOSurface 112477 CLOSED as a write lead.** Fix = `NotReady` byte flag at
  `client+0xf1`; reclaim blocked at `kalloc_type` (typed zones are per-signature
  and separate from the data zone; the client signature is unique in the image —
  1 occurrence — so only another IOSurface client can reuse a freed slot →
  same-type reuse is benign). No leak to aim a write either.
- **WS-A depth-1 syscall dispatch (`0xa79db24`, `ldrsw [x19+0xb8]`×64) CLOSED
  negative** — the 24B119 fix left it **structurally identical** (no clamp added),
  so the field is a bounded internal enum, not an OOB index.
- **Multicast IGMP/MLD** shares the 112477 typed-`kalloc_type` reclaim blocker
  (`in_multi`/`in6_multi` are `kalloc_type`).
- **SPTM 27.2 fix localised**: bounded-spin **Dekker gate** (`uat_dekker_gate_lock`)
  around UAT page-table ops + `VIOLATION_T8110_DART_UNGANG_GAPF_RACE`, in
  `gate_helper 0xfffffff0270b0eb8`. Real fix; not app-drivable without kern rw.
- **No kern rw.** Independent core-kernel A/B aligner
  (`results/core_kernel_align_2026-11-07.*`) reproduces §142: the 27.2
  `com.apple.kernel` delta is an additive net/VM/NECP validation pass with no
  app-reachable store.

## Lead closure update (STATUS §168, 2026-11-07) [O]

- **AppleDiskImages2 `DIDeviceIOUserClient` (prior F1) CLOSED.** Owner is
  `com.apple.driver.AppleDiskImages2`; `initWithTask` gates on entitlement
  `com.apple.diskimages.io-uc` (`IOTaskHasEntitlement`, 0x8785e74), and the
  on-device `ioscensus 60` shows **no `AppleDiskImageDevice` instance exists and
  the class is not openable** from uid 501. Both sel[5]/sel[6] index the record
  array by the internal `record_count` (`<9`), so neither is OOB — it was never
  a write anyway.
- **App-openable IOKit method surface write-shape audit exhausted.** On-device
  census: **21 openable classes / 33 (class,type) pairs** (AGX, HA/HID sensors,
  AppleCLCD2, JPEG, KeyStore, Scaler, Buttons, Mesa, Prox, SPU×5, ANE, HID,
  IOSurface). Exact-length `uc_size_audit` over all their 2022 tables → **0**
  constant/user-offset OOB stores; `openable_idxstore` → register-indexed stores
  exist **only** in `AppleH11ANEInterface` (excluded). No app-openable kernel
  write shape remains on this surface.

## Variable-size surface closure (STATUS §169, 2026-11-07) [O]

- **IOSurfaceRoot variable-size (`kIOUCVariableStructureSize`) handlers CLOSED.**
  The 15 table-A selectors with a VAR field decode to handlers
  `0xfffffff009c5f1e4` … `0xfffffff009c608b4` (correct VAs: `KC_BASE + (word &
  0xffffffff)`). sel19's only input-derived access is `ldrb [x8, inSize-1]`
  under `cmp w9,#0x1ff`; the rest funnel into whole-struct helpers with no
  attacker offset. An exhaustive scan of `IOSurface.__text` found **19**
  register-indexed stores, **all** bounded by internal counters or a device-flag
  constant. `openable_idxstore --depth 3` over every openable kext: **46**
  reachable indexed stores, **all** in `AppleH11ANEInterface` (excluded), i.e.
  **0** on the app-openable non-excluded surface.
- **Async dispatch path driven, negative.** `iospin 0 59` called all 60 table-A
  selectors using the per-row async flag (sel17/sel40 via
  `IOConnectCallAsyncMethod`), no panic. No app-reachable kernel read/write
  primitive remains on the timer-and-IOKit method surface.


## Dynamic content-fuzz closure + app harness wedge (STATUS §170, 2026-11-07) [O]

- **`ioscall` selector is positional.** `cmdIOSCall` ignores `sel=`; the
  selector is the first positional argument. Corrected JPEG codes: sel1/sel3 →
  `0xe00002cc`, sel4 → `0xe00002bc`, sel5 → `0xe00002cc`.
- **`aneprog` drives only async-declared entries** (`IOConnectCallAsyncMethod`);
  on a sync entry the trap is `kIOReturnBadArgument` before the handler. Deep
  arbitrary content is reachable only on async struct selectors (JPEG sel6/7).
- **Randomized content → 0 drift.** `lab/content_fuzz_kernel_surface.py` ran 90
  random-content iterations against JPEG sel1/sel3 with **0** return-code
  changes off the zeroed-content baseline — content-independent rejection,
  consistent with §168/§169.
- **The SSH `TIMEOUT` was an app wedge, not a panic.** `ShellProcess.spawn`
  opens two pipes and throws on the sandbox's EPERM `posix_spawn` before
  closing them → **2 FDs leaked per command**; after ~540 commands the
  NWListener can no longer accept and connections stall at banner exchange.
  Evidence: app journal (546 conns / 538 spawn-failures, hard stop at
  `07:29:23.859Z`), device up (`idevicedate`, `ideviceinfo` 24A446), app alive
  (`idevicesyslog` VTDraw pid 755). **Not** kernel corruption; not a DoS
  primitive. Source fix committed (close pipes + `deinit`; `xcodebuild` →
  BUILD SUCCEEDED); not yet deployed — a rebuilt/reinstalled app is required
  before any long dynamic campaign can run.

## Static IOKit entry-class closure — all negative (STATUS §376, 2026-11-16) [O]

- **`ApplePPMUserClient` (prior F2/F3) CLOSED — unreachable.** sel[30]
  (9984-byte `structureOutput`, no pre-zeroing observed) and sel[24] (39912-byte
  `structureInput`, passed to an unknown delegate) both require
  `com.apple.private.ppm.client` (+ `com.apple.private.ppm.superclient`), declared
  on the client metaclass; the provider `com.apple.driver.ApplePPMCPMS` is **not**
  in the uid-501 `ioscensus` openable set (`OPENABLE_KEXTS`), and
  `initWithTask` (`0x9000f5c`) gates on the same entitlement. No app path
  instantiates the client → both leads unreachable. Detail:
  `docs/GREY_AREAS.md` G19, `docs/VULN_SCAN_24A446_IOUSERCLIENTS.md` F2/F3.
- **Every app-reachable IOKit entry class is now a bounded negative.** The
  selector-map method surface (§168/§169), variable-size handlers (§169), the
  copy family (G13–G16), the property path (G17), the MIG `io_connect_*` scalar
  entry (G18 + addendum §375), and the external-method delegation surface (G19)
  are all CLOSED. No static kernel read/write primitive.
- **Residual is device-side only, and one completeness question is OPEN:** G12
  (does the `ioscensus` census map cover all app-openable clients?) has its
  coverage branch unresolved — it needs a device, not more static work. The
  G13–G16 dynamic write/read oracles and the G17/G18/G19 dynamic gaps (adversarial
  CF payloads, `type` boundary sweep, large-output byte-count) are likewise
  device-gated. All device units currently `unavailable`.

## Historical logs

Files under `results/*.log` may contain outdated wording (“kernel execution validated”, “start the staging stub”). Treat them as timestamps, not policy — see `results/README.md`.

## Pin for SPTM path status

`results/SPTM_PATH_REQUIRES_KERN_RW.md`
