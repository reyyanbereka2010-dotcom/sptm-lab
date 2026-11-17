# decmpfs leak stability — 2026-11-09

## chunked-produce0-one (3 runs)
- offsets with a same nonzero qword in >= 2 runs: **0**
- class mix: {}
- most frequent kernel-ish qwords (any offset):
  - 0xffffffff00000000 ×1179 (kernel-high)
  - 0xffffffff0000001f ×9 (kernel-high)
  - 0xffffffff00000032 ×7 (kernel-high)
  - 0xffffffff0000002e ×4 (kernel-high)
  - 0xffffffff00000022 ×3 (kernel-high)
  - 0xffffffff00000029 ×3 (kernel-high)
  - 0xffffffff00000031 ×3 (kernel-high)
  - 0xffffffff0000002a ×2 (kernel-high)
  - 0xffffffff00000030 ×2 (kernel-high)
  - 0xffffffff00000028 ×2 (kernel-high)

