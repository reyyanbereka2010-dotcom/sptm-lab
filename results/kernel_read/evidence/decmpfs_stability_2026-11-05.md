# decmpfs leak stability — 2026-11-05

## chunked-produce0-one (50 runs)
- offsets with a same nonzero qword in >= 6 runs: **0**
- class mix: {}
- most frequent kernel-ish qwords (any offset):
  - 0xfffffffe00000000 ×43 (kernel-high)
  - 0xffffffff00000000 ×13 (kernel-high)
  - 0xffffffff8001fbe8 ×6 (kernel-high)
  - 0xffffffff000801e9 ×4 (kernel-high)
  - 0xffffffff89abcdef ×4 (kernel-high)
  - 0xffffffff00000001 ×2 (kernel-high)
  - 0xffffffff000c01e9 ×1 (kernel-high)
  - 0xfffffff03e3c3223 ×1 (kernel-high)
  - 0xffffffff5e03fea0 ×1 (kernel-high)
  - 0xffffffff9ea62c80 ×1 (kernel-high)

## groom_ports (20 runs)
- offsets with a same nonzero qword in >= 6 runs: **0**
- class mix: {}
- most frequent kernel-ish qwords (any offset):
  - 0xfffffffd010020c2 ×1 (kernel-high)
  - 0xfffffff240001000 ×1 (kernel-high)
  - 0xfffffff240008303 ×1 (kernel-high)
  - 0xfffffff9000080b8 ×1 (kernel-high)
  - 0xfffffff042c4dac4 ×1 (kernel-high)

