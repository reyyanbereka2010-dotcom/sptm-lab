# Next device session — structured TOCTOU track

**Status pin:** `docs/OPERATIONAL_TRUTH.md`  
**Success for this session:** `structured > 0` on per-page §4D scan, or a falsifying [O] result — **not** `uid=0` unless kern rw already exists.

## Before you plug in

```sh
./lab/install_spby.sh          # after any JBApp/ change
iproxy 2224 22 <UDID> &       # if using USB
export SPBY_HOST=127.0.0.1
python3 lab/spby_remote.py --host "$SPBY_HOST" run "id"
python3 lab/spby_remote.py --host "$SPBY_HOST" run "helper start"
```

Or run the full driver (below).

## Automated driver (recommended)

```sh
chmod +x lab/run_next_experiments.sh
SPBY_SKIP_INSTALL=1 ./lab/run_next_experiments.sh
```

Log: `results/next_experiments_<timestamp>.log`

## Hypotheses (this session)

| ID | Hypothesis | Command | Pass | Fail (falsify) |
|----|------------|---------|------|----------------|
| H1 | Shallowing the free list before noCopy spray raises PT recycling | `race 8 2 noCopyDrain 16 384` | Any `structured=` in summary | All canary, `structured=0` (pool still disjoint [I]) |
| H2 | IOSurface pressure reclaim + stale AGX read | `race 6 2 pressureios` | `purged=1` in formation + any structured | `purged=0` always (foreground reclaim closed [O]) |
| H3 | maphold reclaim + spray on wired surface | `race 6 2 maphold` | formation shows RECLAIMED + structured | No reclaim at jetsam floor |
| H4 | JPEG path still blocked without kern rw | `jpeg` | s8=0 after stage C only | s8≠0 without kwrite (expected today) |

**Do not run:** bare IMF sel-15 loops, lockdown `--stage C` expecting root, autonomous 5h root spam (use structured driver).

## Manual background step [D] (optional, once)

For H2, after starting `race … pressureios`, **press Home** to background VTDraw for 30s mid-campaign is **not wired in code** — note in log if you try it; interpret purged= under bg separately.

## Phase 2 driver

```sh
SPBY_SKIP_INSTALL=1 ./lab/run_next_experiments_phase2.sh
```

H5–H7: `iosurface`, `dcp-register`, `scaler`. **2026-11-04 [O]:** all **hits=0**; scaler may show `pte` without `pte_structured` — ignore as win.

## After the session

See **`results/CAMPAIGN_20261104.md`** and **`results/next_experiments_summary.md`**.

Root still requires kern rw → stage C; see `docs/KERNEL_AGENT_SPEC.md` if building agent track.

## Host-only (parallel)

```sh
python3 lab/kc_got_resolve.py 0xfffffff007ff5c60 0xfffffff007ff5de0
# report: reports/iodart_got_helpers_24A446.md
```
