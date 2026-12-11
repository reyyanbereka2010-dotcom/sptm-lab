# CLCD2 selector-27 bounded shape replay — 2026-11-18

## Target and procedure

- Device: MiPhone, `iPhone14,6`, iOS `27.0.1` (`24A446`), booted.
- SPBYHelper identity round-trip: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.
- Command: `clcd2 strsweep 27 min=27` (selector 27 only; helper's bounded 16 struct-input shapes and fsync journal).
- Pre-run journal was copied to `strsweep_journal_before.txt`; post-run journal was copied to `strsweep_journal_after.txt`.
- Panic inventory was captured before and after in `panics-before-strsweep.txt` and `panics-after-strsweep.txt`.

## Result

The journal records a complete run at `2026-11-18 15:54:08 +0000`:

```text
=== RUN maxSel=27 minSel=27 conn=0x520f ===
...
=== DONE maxSel=27 minSel=27 ===
```

All 16 selector-27 shapes returned `0xe00002c2` (`kIOReturnBadArgument`). In particular, the target shape `(si=0, sis=16, so=1, sos=0)` returned `0xe00002c2`; no call panicked or hung. The device remained booted on the same build. The before/after panic inventories are identical and contain only the already-retired `panic-full-2026-11-17-072702.0002.ips`.

## Assessment

This is a clean non-reproduction of the historical CLCD2 panic for this helper replay. It does not change the existing classification of the historical panic as an assertion-style DART mapping failure, and it establishes no memory corruption or kernel read/write primitive. Standing kread/kwrite status remains `NONE`.

## Preserved evidence

- `strsweep_journal_before.txt` — full pre-run journal snapshot.
- `strsweep_journal_after.txt` — full post-run journal snapshot, including the complete new run.
- `panics-before-strsweep.txt` and `panics-after-strsweep.txt` — panic inventory snapshots.
- The standalone CLCD2 harness sources and prior run directories in this result folder were not modified.

The panic inventory snapshots diff identically. The helper run output recorded
the journal path and run range; the durable full PRE/POST record is in the
captured journal snapshots above.
