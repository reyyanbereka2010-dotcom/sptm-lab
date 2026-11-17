# IOSurface selector-17 observer recheck — 2026-11-09

## Scope

This is a bounded, read-only observer for the 24A446 IOSurface selector-17
lifecycle lead. It registers one async callback on a fresh Mach receive port,
closes the client connection, creates and drops 64 small IOSurfaces, and waits
250 ms for messages on that private port. It does not interpret message data as
addresses, dereference a supplied address, write kernel memory, or run a race.

The observer now uses explicit result classes:

- `NOT_REACHED`: selector registration failed; no vulnerability conclusion.
- `INCONCLUSIVE`: close failed; lifecycle state is unknown.
- `ASYNC_MESSAGE_AFTER_CLOSE_RETURN`: a message was received after the close
  call returned, but it may have been queued immediately before close; this is
  inconclusive and not a stale-node proof or kernel R/W.
- `INCONCLUSIVE_NO_POST_CLOSE_MESSAGE`: no message arrived in the bounded wait;
  this is not a negative result.

## Device evidence

Target: MiPhone, iPhone14,6 / A15, iOS 27.0.1 (24A446), app process UID 501.

Command: `ios17observe surfaces=64 wait=250`

| Run | Async KR | Close KR | Surfaces | Post-close messages | Classification |
|---:|---:|---:|---:|---:|---|
| 1 | `0x00000000` | `0x00000000` | 64 | 0 | inconclusive-no-post-close-message |
| 2 | `0x00000000` | `0x00000000` | 64 | 0 | inconclusive-no-post-close-message |
| 3 | `0x00000000` | `0x00000000` | 64 | 0 | inconclusive-no-post-close-message |
| 4 | `0x00000000` | `0x00000000` | 64 | 0 | inconclusive-no-post-close-message |
| 5 | `0x00000000` | `0x00000000` | 64 | 0 | inconclusive-no-post-close-message |

Post-run liveness: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.

## Verdict

The observer is functioning and its five runs are internally consistent. They
do **not** establish a stale notification, kernel read/write, UID 0, or a
negative security result. The correct stored conclusion is a bounded
non-observation: no post-close message was seen during five 250 ms windows.
The five-run sample was repeated after the timing-ambiguity wording change;
the result remained identical.

The host-side kernel-R/W boundary and payload-encoding tests also passed:
`python3 -m unittest -v test_kernel_rw_boundary.py test_payload_guards.py`
reported 7/7 tests passing. Those tests verify fail-closed behavior when no
real backend is attached; simulated adapters are explicitly labeled as tests,
not device evidence.

## Tooling-note checkpoint

At the final check, `TOOLING_FIXES_2026-11-09.txt` was 476 lines with SHA-256
`2dafeeb48ab6dbce5f971ba85c1e42f72fba966787c2997b8ddea02d9a73a9f5`.
