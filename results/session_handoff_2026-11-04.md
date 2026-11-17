# Session handoff — 2026-11-04

**Single source of truth:** `docs/OPERATIONAL_TRUTH.md`

## Device

- iPhone14,6, iOS 27.0.1 (24A446), SPBY Helper / VTDraw, SSH via iproxy → `lab/spby_remote.py`

## Outcomes [O]

- **No root** — campaigns ended at `uid=501`
- **No kernel read/write** via SPTM app path
- IMF sel-15 / bridges — not a root path
- `race noCopy` — stale user mappings observed; **0** structured PTE hits

## Rules for follow-up work

1. Root success = **`uid=0` only**
2. App stage B magic = **in-app knock**, not kernel exec
3. **`com.apple.sptm-jb.staging`** = planned lockdown name — **not** something to install on stock iOS
4. Sim hit rates ≠ device measurements

## Useful commands

```sh
./lab/install_spby.sh
python3 lab/spby_remote.py --host 127.0.0.1 run "id"
python3 sptm_jb.py --app-host 127.0.0.1 --stage B
SPBY_SKIP_INSTALL=1 ./lab/run_root_only_loop.sh
```
