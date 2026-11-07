# leak_samples — decmpfs CVE-2026-113910 read-backs

Each file is one 128 KiB read-back from `decmpfs repeat 50 chunked-produce0-one`
on MiPhone (24A446): two 64 KiB slots. Slot `[0x00000,0x10000)` is the
produce-0 chunk the kernel leaves unwritten; slot `[0x10000,0x20000)` is the
valid chunk-1 slot.

| File | Nonzero qwords | Kernel-range qwords | Note |
|---|---|---|---|
| `chunked-produce0-one_r1.bin` | 2797 (all in slot 0) | 1 | typical run; slot 1 entirely zero |
| `chunked-produce0-one_r36.bin` | 5486 (all in slot 0) | 43 | mostly `-1` / stride residue |
| `chunked-produce0-one_r40.bin` | 3892 (all in slot 0) | 105 | lone structured run of 99 monotonic pointers at `+0xd220…+0xd530` |
| `chunked-produce0-one_r42.bin` | 4971 (all in slot 0) | 73 | mostly `0xffffffffffffffff` / `0xfffffffe00000000` |

Measured property across all 70 pull runs: slot 1 is zero in every run; the
disclosure is confined to the produce-0 slot. The r40 pointer array appears in
1 of 50 runs at a non-repeating offset — residue, not a stable object pointer.
`decmpfs repeat 50` produced **0** offsets holding the same nonzero qword in
≥6 runs (see `evidence/decmpfs_stability_2026-11-05.md`).

Full 70-bin pull remains at `results/decmpfs_pull_2026-11-05/` in the repo.
