# IPC request-table index-consumer scanner — false-negative audit (2026-11-10c)

**Tool:** `lab/kc/ipc_port_request_table_scan.py`
**Image:** `lab/kc/kernel-24A446.decompressed` (com.apple.kernel `__TEXT_EXEC` base
`0xfffffff00a1f1000`).
**Question:** can the scanner miss an `ipc_port` request-table **index consumer** — the shape a
kernel-write primitive would need (attacker-controlled index → `base + idx*16` deref/write)?

## Finding: the scanner is blind to the `add …, uxtw #4` index form

The scanner scores each function with three predicates:

- `fn_has_b9dc_table` — a `movk #0xb9dc` (the request-table pointer auth fingerprint) — worth 2
- `fn_stride16_index` — `ubfiz` with `#4` **and** `#0x20` — worth 1
- `fn_site2_discarded_bounds` — requires `"ubfiz" in text` **and** `"csel" in text`, then a
  `csel` followed within 9 insns by an `ldr`/`str` through `x12` — worth 4

A function is a candidate only at `score >= 3`.

Measured against the four known sibling sites of the `..._*` request-table family:

| site | VA | b9dc | ubfiz16 | site2 | score | candidate? |
|---|---|---|---|---|---|---|
| Site-2 free `..._cancel` | `0xfffffff00a215050` | ✓ | ✓ | ✓ | **7** | yes |
| Site-4 alloc `..._alloc` | `0xfffffff00a21475c` | ✓ | ✗ | ✓ | **6** | yes |
| Site-2b | `0xfffffff00a21482c` | ✓ | ✗ | ✓ | **6** | yes |
| **Site-3 send/arm `..._sparm`** | `0xfffffff00a214eac` | ✓ | ✗ | ✗ | **2** | **NO — missed** |

Site-3 is the site STATUS §143 calls the **strongest** write-shape: an *unconditional* OOB read
plus a conditional OOB bit-set write. Its disassembly:

```text
0xfffffff00a214f04  add    x8, x8, w2, uxtw #4    ; stride-16 index math, via add+uxtw
0xfffffff00a214f08  ldr    x9, [x8]                ; OOB read
0xfffffff00a214f14  str    x9, [x8]                ; OOB write (entry update)
```

It has **no `ubfiz`**. The stride is computed by `add x8, x8, w2, uxtw #4`, so:

- `fn_stride16_index` → False (it only matches `ubfiz …, #4, #0x20`).
- `fn_site2_discarded_bounds` → its first line `if "ubfiz" not in text … return False`
  short-circuits to False before it ever looks for the `csel`/`ldr`/`str` shape, even though the
  pattern is present.

Only `movk #0xb9dc` fires (2 points), below the `>= 3` threshold, so Site-3 is never emitted.

**Root cause.** Both the stride predicate and the Site-2 predicate are hard-coded to the `ubfiz`
encoding of an index×16 scale. The sibling Site-3 uses the equally-valid `add Xd, Xn, Wm, uxtw #4`
encoding (the same one STATUS §143 records for Site-3: `add x8,x8,w2,uxtw #4`). A register-shifted
`add` with `uxtw #4` / `lsl #4` is not `ubfiz`, so the whole class is invisible.

**Impact.** For the "index producer" question — is there any reachable `base + idx*16` consumer
whose index is attacker-controlled? — this scanner's negative answer is unsound for the
`add+uxtw` form. Any audit that relied on "the scanner found no other candidates" must be
re-checked with a predicate that also accepts `add Xd, Xn, Wm, uxtw #4` and
`add Xd, Xn, Xm, lsl #4`.

**Not a device result.** This is a host-side tool defect only; it does not by itself give a
primitive. It means the scanner cannot be used to *exclude* an attacker-indexed consumer of the
`add+uxtw` form (Site-3 is itself such a consumer, and it is reachable from the notify/sparm path
the on-device `ipc1race` oracle exercises).

## Reproduction

```text
./venv/bin/python lab/kc/ipc_port_request_table_scan.py lab/kc/kernel-24A446.decompressed
# -> candidate list contains 0xfffffff00a215050 (score 7), 0xfffffff00a21475c (6),
#    0xfffffff00a21482c (6), ... but NOT 0xfffffff00a214eac
```
