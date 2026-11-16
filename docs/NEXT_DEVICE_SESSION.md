# Next device session — surface-coverage runbook

**Status pin:** `docs/OPERATIONAL_TRUTH.md` · `STATUS.md`
**Part-1 gate (unchanged):** `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501 — no static primitive exists. A device pass does **not** start from a
primitive; it starts from the coverage sweeps below.
**Success for this session:** the coverage runbook
(`results/device_test_plan_2026-11-15.md` §4) executes and yields a decisive
per-surface result — a non-`kIOReturn` crash/panic, a leak-shaped output byte
count, or a clean [O] negative. **Not** `uid=0`.

> The old "structured TOCTOU track" (H1–H4 / H5–H7) that used to head this file is
> kept verbatim in the appendix below; it was **falsified** on-device (STATUS §206)
> and its drivers (`lab/run_next_experiments*.sh`, `lab/install_spby.sh`) are
> **absent from the tree**. Use the build/launch/runbook path above the appendix.

## Before you plug in

Build is only needed when a command token changed; the **2026-11-09 signed IPA**
predates the `WqPtrRace.swift` regression and installs today
(`results/device_test_plan_2026-11-15.md` §1.4).

```sh
# (a) install the known-good signed build
xcrun devicectl device install app --device <DEVICE_UDID_14_6> \
    build/SPBYHelper-probes-20261109.ipa

# (b) OR rebuild from source (needed only for new commands). This compiles HEAD in
#     an isolated scratch tree with the one-line visibility fix and never touches
#     the deliberately-dirty working tree:
lab/kc/verify_app_build.sh                       # → product VTDraw.app, 0 errors

# launch (needs an unlocked screen; devicectl is clumsy for logs, hence the SSH path)
xcrun devicectl device process launch \
    --device <DEVICE_UDID_14_6> --terminate-existing com.sptm-lab.SPBYHelper2

# SSH endpoint (Wi-Fi :2224, no cable/unlock once the app is alive)
iproxy 2224 2224 -u <DEVICE_UDID_14_6> &   # if using USB
python3 lab/spby_remote.py wait                   # poll until the helper answers
python3 lab/spby_remote.py run "id"
python3 lab/spby_remote.py run "helper start"
```

App: `VTDraw.app` / `com.sptm-lab.SPBYHelper2`, team `D74384M94C`.

## Runbook (the point of the session)

`results/device_test_plan_2026-11-15.md` **§4** (13 priority commands, whole plane
→ syscall surface), **§4.1** (device-resolvable grey items G1/G4/G7), **§6**
(2026-11-16: the 8 gap maps are now fully decoded and named — aim the gap probes).
Drive it with:

```sh
python3 lab/spby_remote.py run "<command>"   # e.g. "svcscan all" (no numeric arg)
python3 lab/spby_remote.py log N             # pull the last N device result logs
```

Priority order and oracles are tabulated in the plan. Gap close-out is generated
by `lab/kc/gen_svc_sweep.py … --svcscan svcscan.txt` — **`--generic <ServiceClass>`
for the five table-less gap kexts, `--add AppleSMC=com.apple.driver.AppleSMC` for
the one that carries a classic table** (routing verified 2026-11-16, plan §7). The
whole recipe — scratch HEAD tree + generator + `xcodegen` + `xcodebuild` — was
executed end-to-end and produced a linkable `VTDraw.app` (0 errors, arm64), so
wiring the regenerated `JBApp/SvcSweepTable.swift` is the only harness step a gap
run needs. `cmdSelSweep` consumes both `.services` and `.genericServices`, so
either route is swept.

## After the session

Record results in `STATUS.md` (append a numbered section) and fold any change into
`docs/GREY_AREAS.md` (no claim may sit between OPEN and CLOSED — branch with a
named decisive test). Root still requires kern rw → stage C; see
`docs/KERNEL_AGENT_SPEC.md` for the agent track.

## Host-only (parallel, no device)

```sh
python3 lab/kc_got_resolve.py <va> [--kc PATH] [--base HEX]
# report: reports/iodart_got_bind_decode_24A446.md
lab/kc/verify_app_build.sh          # confirm HEAD (+ one-line fix) still builds
```

---

## Appendix — superseded structured-TOCTOU track (falsified 2026-11-08; STATUS §206)

Kept for reference only. All four hypotheses below were measured and **falsified**;
their drivers are not in the tree.

| ID | Hypothesis | Command | Pass | Fail (falsify) |
|----|------------|---------|------|----------------|
| H1 | Shallowing the free list before noCopy spray raises PT recycling | `race 8 2 noCopyDrain 16 384` | Any `structured=` in summary | All canary, `structured=0` (pool still disjoint [I]) |
| H2 | IOSurface pressure reclaim + stale AGX read | `race 6 2 pressureios` | `purged=1` in formation + any structured | `purged=0` always (foreground reclaim closed [O]) |
| H3 | maphold reclaim + spray on wired surface | `race 6 2 maphold` | formation shows RECLAIMED + structured | No reclaim at jetsam floor |
| H4 | JPEG path still blocked without kern rw | `jpeg` | s8=0 after stage C only | s8≠0 without kwrite (expected today) |

Phase 2 (H5–H7: `iosurface`, `dcp-register`, `scaler`) — 2026-11-04 [O]: all
**hits=0**; scaler may show `pte` without `pte_structured` — not a win.

`lab/watch_unlock_oracle.sh` still cites the H1 config
(`race 8 2 noCopyDrain 16 384`) and H3 (`maphold`) from this table; those rows
stand as the historical parameter record.
