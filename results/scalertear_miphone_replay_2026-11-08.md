# Scaler teardown MiPhone replay — 2026-11-08

Target: `MiPhone` / `iPhone14,6` / A15 / iOS 27.0.1 / build `24A446`.

The adapted `scalertear` command was rebuilt and installed through
`lab/install_spby.sh`. It uses the local 24A446 ABI: selector 10 with three
scalars and a 0x18-byte structure, valid state values 0/1, and selector-1
requests containing real IOSurface IDs and the async flag at `+0x8`.

## Device result

One initial iteration and a bounded three-iteration repetition completed. The
three-iteration run produced:

```text
victim submissions:       150/150
replacement connections:  150/150
replacement submissions: 15,000/15,000
result: survived — no panic in scalertear run
```

The device remained connected and the helper remained:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

## Verdict

This validates that the adapted scaler sequence is accepted and survives on
24A446, but it does not reproduce a crash or stale-object oracle. It provides
no kernel read/write, credential mutation, or uid-0 transition. The scaler UAF
remains a structural/static lead only; the archive’s ANE path is independently
closed in `results/ane_miphone_replay_2026-11-08.md`.
