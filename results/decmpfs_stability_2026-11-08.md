# decmpfs leak stability — 2026-11-08

## chunked-produce0-one (8 runs)
- offsets with a same nonzero qword in >= 6 runs: **0**
- class mix: {}
- most frequent kernel-ish qwords (any offset):
  - 0xffffffff7c000000 ×18 (kernel-high)
  - 0xffffffff50000000 ×18 (kernel-high)
  - 0xffffffffffff2a00 ×17 (kernel-high)
  - 0xffffffff5c000000 ×17 (kernel-high)
  - 0xffffffffffe90000 ×16 (kernel-high)
  - 0xffffffffffff1700 ×12 (kernel-high)
  - 0xffffffffffab0000 ×5 (kernel-high)
  - 0xffffffffffffd000 ×5 (kernel-high)
  - 0xfffffffff8000000 ×5 (kernel-high)
  - 0xffffffffff500000 ×4 (kernel-high)

