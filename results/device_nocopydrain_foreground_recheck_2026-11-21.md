# noCopyDrain foreground recheck — clean bounded negative

**Date:** 2026-11-21  
**Device:** MiPhone, iPhone SE 3 / `iPhone14,6`, iOS 27.0.1 / `24A446`  
**App:** `com.sptm-lab.SPBYHelper2`, uid 501

## Run

The helper was relaunched with explicit foreground activation before running:

```text
race 1 1 noCopyDrain 16 128
```

The real Metal/DART preflight passed:

```text
fire path: metal-blit-agx — preflight OK (formation noCopyDrain)
hardware_measurement: true
```

The formation reached the intended release path: a 1536 MiB pre-hold, `munmap`
release, 128 page-table-zone spray objects, and the 512 MiB churn phase.

## Oracle

The run tested protect-access delays of 0, 0.05, and 0.1 seconds. Every delay
produced the same result:

```text
verdict=canary
pte_structured=false
hits=0/1
```

The aggregate readback was:

```text
§4D wide readback: 0 structured page(s) total
§4D pages: canary=16 structured=0 other=0 of 16
§4E: no hits yet
```

## Grade

This is a **clean negative for the exact one-trial, three-delay noCopyDrain
configuration**. The device reached the real DMA path and returned the live
canary rather than a structured page-table readback. No kernel read, kernel
write, panic, or privilege transition occurred.

It is not a proof over all schedules. Wider iteration counts, other reclaim
modes, and the `pressureios`/`maphold` arms remain separate leads.

## Documented wide schedule

With the helper still foregrounded, the documented wide configuration was then
run:

```text
race 8 2 noCopyDrain 16 384
```

The real preflight again passed. It completed two rounds, 8 trials per round,
and all three delays. Every delay reported `canary=8`, `structured=0`,
`fault=0`, and `pte=0`. The formation observed 50/50 groom events, and the
aggregate readback remained `canary=16 structured=0 other=0 of 16`.

This is a clean negative for the documented wide noCopyDrain schedule. The
unbounded timing space remains open.
