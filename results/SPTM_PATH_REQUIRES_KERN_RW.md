# SPTM device path — operational status [O, 2026-11-04]

**Canonical companion:** `docs/OPERATIONAL_TRUTH.md`

## Verdict

**The on-device SPTM bypass / TOCTOU campaign path is NOT working for root or exploitation unless we have kernel read/write (`kern rw`).**

Firmware analysis and lab models remain valid. **Device execution does not close the loop without a real kernel memory primitive.**

## What still works [O]

| Piece | Status |
|--------|--------|
| Firmware / handler analysis (24A446 vs 24B5099f) | Valid |
| Synthetic sim (`lab/sptm_toctou_sim.py`) | **Model only** — not hardware hit rate |
| Stage B over app (`--app-host`) | **In-app knock only** — not kernel execution |
| `race` / Metal noCopy on 24A446 | Stale **user** reads; **0** structured kernel PTE hits → **no** kwrite |

## What does not work without `kern rw` [O]

| Piece | Blocker |
|--------|---------|
| **Stage C–E** (`sptm_jb.py`) | Needs SPTM bypass **kwrite** — app returns `errNoKernelPrimitive` |
| **Lockdown path** | Service name `com.apple.sptm-jb.staging` is **planned only** — **no kernel agent shipped** in this repo (not Apple software) |
| **Root** | **Not reached** — `uid=501` after all 2026-11-04 campaigns |

## Dependency (plain)

```text
kern rw first → ucred patch (stage C) or §4E elevator → uid 0
```

Without the first step, the SPTM **device** path is analysis + lab tooling only.

## Re-open criteria

Mark the device path **working** only when hardware shows **at least one**:

1. Verified **kernel read/write**, then **`uid=0`**, or  
2. Structured PTE hit + successful §4E write + **`getuid()==0`**.

## Do not claim

- App stage B magic = kernel compromise  
- Sim hit counts = device hit rates  
- “Start the staging stub” — **there is no such daemon in this package**
