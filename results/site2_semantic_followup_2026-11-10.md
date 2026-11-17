# Site-2 semantic follow-up — A15 / 24A446

## Scope

This is an independent semantic pass over the 48 functions emitted by
`lab/kc/ipc_port_request_table_scan.py` for the discarded-bound heuristic. It
checks whether the register selected by a `csel` is subsequently used as a
store base, rather than treating any nearby load through `x12` as an IPC
request-table access. No device activity, crash pressure, memory corruption,
or credential modification was used.

## Results

The scan produced 48 heuristic functions and 102 selected-register
load/store rows. The only functions with the characteristic request-table
fingerprint (`movk #0xb9dc` plus the 16-byte `ubfiz` index form) are the
already-known IPC request paths:

| Function | Observed sink shape | Assessment |
|---|---|---|
| `0xfffffff00a21475c` | selected request-table base reaches loads/stores | known `ipc_port_request_alloc` path |
| `0xfffffff00a21482c` | selected request-table base reaches loads | sibling IPC request path; producer remains internal |
| `0xfffffff00a215050` | selected request-table base reaches read/zero/free-index stores | known `ipc_port_request_cancel` path |
| `0xfffffff00a214fe4` | 16-byte index arithmetic without a selected-base store | known request-table read path |

The remaining rows do not have the IPC table fingerprint. The direct-store
examples were checked as follows:

- `0xfffffff00a261884`, `0xfffffff00a31eed4`, and
  `0xfffffff00a3660c0` use object-local or fixed kernel-table state and have
  explicit range/comparison checks before the indexed operations.
- `0xfffffff00a30704c` uses fixed object offsets and checks the relevant
  small state values against `0x3f`.
- `0xfffffff00a352d54` and `0xfffffff00a3a6c1c` select internal records after
  object/table comparisons; no raw user pointer or user-sized destination is
  materialized.
- `0xfffffff00a801aac` is initialization/debug-global setup and is reached as
  a boot-time root, not from an app-supplied buffer.

The other heuristic rows are read-only or use stack/allocated/object-local
destinations. They are false positives for an attacker-controlled kernel
write, not newly discovered primitives.

## Reachability and verdict

The IPC family remains the only Site-2 result with both the matching request
index arithmetic and a write-shaped access. Its `ie_request` producer is still
the previously audited internal IPC state, and the MiPhone campaigns did not
produce an out-of-range index. The semantic pass therefore adds coverage but
does not change the exploitability grade.

No new MiPhone test is justified: the non-IPC rows lack an app-controlled
destination/value, while the IPC oracle has already been exercised with the
bounded request/port campaigns.

```text
new app-controlled kernel destination: none
kread backend: NONE
kwrite backend: NONE
uid-0: not observed
```
