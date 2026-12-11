# Foreground reclaim-mode recheck — clean bounded negatives

**Date:** 2026-11-21  
**Device:** MiPhone, iPhone SE 3 / `iPhone14,6`, iOS 27.0.1 / `24A446`  
**App:** `com.sptm-lab.SPBYHelper2`, uid 501

The helper was explicitly foreground-activated. Both modes used the real
Metal/DART path with `hardware_measurement: true`, one iteration, one round,
and protect-access delays of 0, 0.05, and 0.1 seconds.

## `pressureios`

Command:

```text
race 1 1 pressureios
```

The formation reached `purged=1` in one of its eight formation records; the
other records reported `purged=0`. All three delay points returned:

```text
verdict=canary
pte_structured=false
hits=0/1
```

The aggregate readback was `canary=1 structured=0 other=0 of 1`, with zero
structured pages.

## `maphold`

Command:

```text
race 1 1 maphold
```

All eight formation records reached the documented floor with no reclaim:
`pre=1536MB (floor, no reclaim)`. All three delay points returned the same
canary result, with aggregate `canary=1 structured=0 other=0 of 1` and zero
structured pages.

## Grade

These are **clean negatives for the exact bounded pressureios and maphold
configurations**. Neither mode produced a structured page-table readback,
kernel read, kernel write, panic, or privilege transition. They do not prove
the entire timing space safe; longer campaigns and different schedules remain
separate questions.

## Documented wide schedules

The two documented wider configurations were then run with the helper still
foregrounded:

```text
race 6 2 pressureios
race 6 2 maphold
```

Both completed two rounds and all three delays. Each delay produced six
`canary` results, zero faults, zero PTE results, and zero hits. Each aggregate
readback remained `canary=1 structured=0 other=0 of 1`. The wide runs are clean
negatives for those exact schedules; the complete timing space remains open.
