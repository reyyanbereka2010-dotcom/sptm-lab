# 5-hour root hunt (operator note)

**Success = `uid=0` only.** See `docs/OPERATIONAL_TRUTH.md`.

## Running

```sh
chmod +x lab/run_autonomous_root_5h.sh
SPBY_SKIP_INSTALL=1 ./lab/run_autonomous_root_5h.sh
```

Log: `results/autonomous_root_5h_*.log`

## What each cycle tries

1. `id` — root check  
2. Occasionally lockdown stage C — **always fails** (no kernel agent shipped)  
3. App stage B knock — **not root**  
4. App stage C — **needs kern rw** (app cannot)  
5. jpeg / jrace / race — long shots  
6. `tryroot`, `id` again  

## Phone

VTDraw open, helper on, SSH via iproxy 2224.
