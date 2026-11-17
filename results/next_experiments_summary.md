# Next experiments summary (2026-11-04) — complete

**Rollup:** `results/CAMPAIGN_20261104.md`

| Phase | Log |
|-------|-----|
| 1 | `results/next_experiments_20261104_212313.log` |
| 2 | `results/next_experiments_p2_20261104_212906.log` |

## Phase 1 [O]

- **H1 noCopyDrain:** munmap+spray after ~1.5 GB drain — **structured=0**
- **H2 pressureios:** **purged=1** often — still **canary** readback
- **H3 maphold:** **RECLAIMED** on some trials — still **canary**
- **jpeg / stage B:** blocked / knock only — **uid=501**

## Phase 2 [O]

- **H5 iosurface:** EMPTY reclaim, `src-post emptied` — **canary**, hits=0
- **H6 dcp-register:** **canary**, hits=0
- **H7 scaler:** all trials `verdict=pte` but **`pte_structured=false`** (identical content_class) — **not a PT hit**, hits=0

## What’s next

Only **kern rw** unlocks stage C / JPEG / root. See `docs/KERNEL_AGENT_SPEC.md`.

Re-run drivers (after JBApp edits → `./lab/install_spby.sh`):

```sh
SPBY_SKIP_INSTALL=1 ./lab/run_next_experiments.sh
SPBY_SKIP_INSTALL=1 ./lab/run_next_experiments_phase2.sh
```
