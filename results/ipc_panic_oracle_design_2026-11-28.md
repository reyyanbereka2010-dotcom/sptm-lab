# Panic-tolerant ipc oracle — design only (not executed)

<!--
[INPUT]: the localized ipc free path (24A446 0xa2150e0/0xa2150e8/0xa2150ec; 24B119 gate
         0xa25517c), the single caller (0xa20c29c, index = u32 at [x27+0xc]), and the
         session's surviving constraints.
[OUTPUT]: a concrete, bounded test design so that either user decision (grant/deny
          panic tolerance) is immediately actionable.
[POS]: round-29 — nothing here has been run. This document exists because the static
       route is exhausted without symbols, and a device attempt needs the operator's
       explicit panic tolerance.
-->

Date: 2026-11-28
Status: **DESIGN ONLY — no device operation performed.**

## 1. What the oracle would test

The free path indexes the per-space request table with a 32-bit value taken from
`[obj+0xc]` and, on 24A446, uses the unchecked `table + idx*16` for a 16-byte read+write.
27.2 adds `cmp idx*16+16, size; b.hi → trap`.

The open question is whether `idx ≥ table_entries` can occur in practice. Two outcomes are
observable:

| outcome | evidence |
|---|---|
| the index never exceeds the table | no anomaly after a bounded run → the lead re-grades to prophylactic hardening |
| the index exceeds the table | a data abort whose PC lands inside `0xa2150b0–0xa2150f8` (or a later heap-corruption panic) → the mapping is live |

There is no way to observe the write *silently* from userspace: the corrupted memory is
kernel-side and the app has no read primitive. So the oracle's signal is a **panic**, not a
clean A/B difference.

## 2. Why that is a decision for the operator

A panic reboots the device. The standing rule for this workspace forbids flashing, restore
and reboot. So the oracle cannot be scheduled by me; it needs an explicit
"panic-tolerant window" granted for `MiPhone` (`<DEVICE_UDID_14_6>`).

## 3. Minimal design (if granted)

1. **Preconditions.** Device charged, nothing unsaved, `devicectl` reachable, helper
   (`com.sptm-lab.SPBYHelper2`) installed and launched with `-startHelper`.
2. **Stimulus** (helper builtin, new code — not yet written): a `ipcrace` command that, in
   a tight loop on one thread,
   - creates a port with `mach_port_allocate`,
   - registers a dead-name notification request (`mach_port_request_notification`) and
     drops it (`MPO_DEAD_NAME` / `MPO_SEND_POSSIBLE` teardown),
   - concurrently sends to that port from a second thread so the send-path free executes
     while the request table may have been reallocated,
   - repeats N times with a small random delay to sweep interleavings.
3. **Observation.** Per iteration the helper logs iteration index and success/failure to a
   file; after a crash, `devicectl device info` plus the panic log (`~/Library/Logs/CrashReporter`
   or `devicectl diagnose`) gives the PC. The PC range `0xa2150b0–0xa2150f8` is the signature.
4. **Budget/abort.** Fixed iteration cap (e.g. 200k) and a wall-clock cap; abort on the
   first anomaly.
5. **What it does NOT do.** No kernel-address input, no spraying, no privilege escalation.
   The stimulus is ordinary Mach IPC; the only risk is the bug itself.

## 4. Risk statement

If the race is real, the first hit writes 16 bytes at an address determined by a stale
index — likely inside the freed/next allocation, possibly near a page boundary. A panic is
the expected failure mode; silent corruption that survives is possible and would be harder
to attribute. Both are acceptable only inside an explicitly granted panic window.

## 5. Alternative that needs no panic tolerance

Supply the `24A446` KDK or the `kernel.release.t8110` dSYM
(UUID `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`) into `lab/kdk/`. Then the object at `x27`,
its `+0xc` field and every writer become nameable, and the determinism question is settled
statically — no device risk at all.
