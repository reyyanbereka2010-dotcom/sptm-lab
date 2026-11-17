# Root track — stage C / jrace (2026-11-04)

**Canonical status:** `docs/OPERATIONAL_TRUTH.md`

## What we tried [O]

| Step | Outcome |
|------|---------|
| `--app-host 127.0.0.1 --stage B` | Verify knock OK when app uses safe stub; ucred/RX path can drop :5350 |
| Lockdown `com.apple.sptm-jb.staging` | **Fails** — service name is **planned only**; no kernel agent in repo |
| `--stage C` / `jrace` / `jpeg` | **Blocked** — app has no kernel kwrite |

## Why no root [O/I]

SPBY Helper on :5350 speaks the wire protocol but returns `errNoKernelPrimitive` for `updatePte`, `txmHandoff`, `spawnShell`. Stage C needs **SPTM bypass kwrite** (kernel agent or proven §4E write from a race hit). App `PayloadExecutor` runs in-process only; `--app-host` stage B magic is a **connectivity test**, not kernel compromise.

## Ladder

```text
firmware TOCTOU analysis  ──OK──  (host)
device race / noCopy      ──OK──  stale user reads; 0 structured PTE hits
kernel write              ──X──  (no kern rw demonstrated)
uid 0                     ──X──
```

## Next (design)

1. **Kern rw first** (TOCTOU §4E hit, or implement kernel agent + stage B in kernel), then `sptm_jb.py --stage C`.
2. Do **not** treat app stage B magic or TCP drop as kernel execution.
