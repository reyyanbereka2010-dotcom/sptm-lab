# AppleM2Scaler teardown recheck — 2026-11-09

Target: MiPhone, iPhone14,6 / A15 / iOS 27.0.1 / build 24A446, SPBYHelper2,
uid 501.

Command: `scalertear 2`

Both iterations completed the adapted public sequence:

- selector 1 synchronous setup: success;
- selector 10 state setup: success;
- async selector 1 submissions: 50/50 per iteration;
- immediate victim close: completed;
- replacement clients: 50/50 per iteration;
- replacement scheduler submissions: 5,000 per iteration;
- no panic, helper loss, device reset, or crash oracle hit.

Post-run checks:

- `selftest`: 14/14 passed;
- `id`: uid/euid/gid `501/501/501`;
- `krwprep status`: target proof CLOSED, kread backend NONE, kwrite backend
  NONE;
- root paths remained denied and the sandbox verdict remained measurement-only.

## Verdict

The scaler sequence is reachable and stable under this bounded replay, but the
run does not reproduce a stale-object effect and supplies no kernel read/write,
credential mutation, or uid-0 transition. The public scaler UAF similarity
remains a crash/root-cause lead only on 24A446; it is not a KRW primitive.
