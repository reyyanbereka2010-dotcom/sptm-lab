/**
 * [INPUT]: the pinned 24A446 and 24B156 kernelcaches, the v2 shadow rows,
 *          and the v2 direct-branch CFG receipt.
 * [OUTPUT]: records bounded path-specific source, length, stack-coordinate,
 *           and direct-store coverage for the 39 recovered rows per build.
 * [POS]: host-only coverage companion. It preserves OPEN status and does not
 *        establish a kernel leak, kernel R/W, or exploit primitive.
 */

# Copyout SP path coverage

Date: 2026-11-27
Mode: host-only static analysis; no device operation
Machine result: `copyout_sp_path_coverage_2026-11-27.json`
Machine schema: `copyout-sp-path-coverage-v2`
Model: direct-branch-only path states with conservative store coverage
Machine-result SHA-256: `2d2c344651da1498151e8747fb33ed6cfd1c9d699cb85ebd2d0a841e4a69de19`

## 1. Scope and limits

This pass re-disassembles the 39 shadow-recovered rows per build. It carries
the current stack delta, simple stack-relative register values, the source
offset, `x1` definition state, exact constant `x2` lengths, direct initialized
bytes, and helper-call uncertainty through the shared direct-branch CFG.

The pass reuses the prior hash-validated CFG receipt for row membership. It
does not rebuild the full kernel call index. It bounds each row at 4,096
instructions, 256 worklist steps, 1,024 total path states, and 32 states per
join. A budget hit becomes `unknown` and `OPEN`.

The model does not prove indirect branches, tail calls, exception edges,
external entries, helper effects, all store encodings, caller reachability,
or device behavior. It does not write to MiPhone and it does not produce an
exploit or kernel R/W primitive.

## 2. Measured result

| Build | Rows | Scoped clean negative: stack initialization | Open rows | Some path uncovered | Candidates | Overall status |
|---|---:|---:|---:|---:|---:|---|
| 24A446 | 39 | 23 | 16 | 0 | 0 | `OPEN` |
| 24B156 | 39 | 23 | 16 | 0 | 0 | `OPEN` |

The 23 scoped negatives per build have complete modeled source, length, and
direct-store coverage on every modeled path. Their scope is limited to the
exact uninitialized-stack-copyout predicate. They are not negatives for
caller reachability, arbitrary source selection, kernel write, or arbitrary
kernel R/W.

Direct `bl` calls preserve modeled callee-saved registers `x19` through `x29`.
Indirect calls clear all tracked registers. This ABI distinction did not
change the row counts in the current receipt, but it removes an unsound source
of false unknowns for future rows.

Control-flow status is identical for both builds:

| Control-flow status | Rows per build |
|---|---:|
| Direct-branch reachable | 36 |
| Path-state budget | 2 |
| Entry-to-call unresolved under direct-branch model | 1 |

The dominant path-state reasons, counted across path summaries, are:

- `unmodeled-store-address`: 4 per build.
- `unknown-length`: 7 per build.
- `unknown-destination`: 3 per build.
- `unknown-source`: 3 per build.
- `direct-coverage-incomplete`: 5 per build.
- `path-state-budget`: 2 per build.

The `unsupported-store-width` count is now zero after normalizing Capstone's
`fp` and `lr` aliases while preserving 32-bit `w`-register pair widths. The
current-definition fix also removes stale `x0` source history when a later
definition is modeled. When every source byte is already covered by known
direct stores, the evaluator ignores unknown-store-address state because an
additional unknown store cannot make an initialized byte uninitialized. It
retains that state when bytes are missing. The remaining reasons are coverage
limitations of this pass. They are not vulnerability claims. No row received
a candidate classification.

## 3. Security interpretation

The path pass produced 23 scoped clean negatives per build for the exact
stack-byte initialization predicate and no clean positive. The other 16 rows
per build remain `OPEN`. The overall artifact verdict remains `OPEN` because
the scoped negative does not prove caller reachability, arbitrary source
selection, kernel write, or arbitrary kernel R/W.

The scoped clean-negative rows are:

- 24A446: `0xfffffff00a1fa1b0`, `0xfffffff00a1fa410`,
  `0xfffffff00a224e5c`, `0xfffffff00a2ce8d0`, `0xfffffff00a42e1a0`,
  `0xfffffff00a57b9a0`, `0xfffffff00a57ba30`, `0xfffffff00a57c798`,
  `0xfffffff00a719c0c`, `0xfffffff00a723d6c`, `0xfffffff00a723db0`,
  `0xfffffff00a723e04`, `0xfffffff00a74c5d4`, `0xfffffff00a75824c`,
  `0xfffffff00a75a9d0`, `0xfffffff00a75a9f4`, `0xfffffff00a772f84`,
  `0xfffffff00a781ae0`, `0xfffffff00a781b04`, `0xfffffff00a7ede84`,
  `0xfffffff00a7eeaa8`, `0xfffffff00a7fb7a8`, `0xfffffff00a7fb8b4`.
- 24B156: `0xfffffff00a23a1b0`, `0xfffffff00a23a410`,
  `0xfffffff00a265004`, `0xfffffff00a30ecd8`, `0xfffffff00a46f0c8`,
  `0xfffffff00a5bd794`, `0xfffffff00a5bd824`, `0xfffffff00a5be58c`,
  `0xfffffff00a75d11c`, `0xfffffff00a76727c`, `0xfffffff00a7672c0`,
  `0xfffffff00a767314`, `0xfffffff00a78fc24`, `0xfffffff00a79b8a8`,
  `0xfffffff00a79e054`, `0xfffffff00a79e078`, `0xfffffff00a7b66b4`,
  `0xfffffff00a7c51c8`, `0xfffffff00a7c51ec`, `0xfffffff00a831a5c`,
  `0xfffffff00a832680`, `0xfffffff00a83f374`, `0xfffffff00a83f480`.

The two budgeted rows require a smaller function-specific model or a wider
bounded review. The one indirect-transfer row requires an indirect-control
flow review. The four remaining store-address events occur only on rows with
missing source bytes, so those rows remain OPEN pending broader store and
source semantics.

### 3.1 Dedicated-receipt reconciliation

A report-keyed reconciliation was performed after this path pass. Every one of
the 16 aggregate-OPEN rows per build has a dedicated manual receipt for a
narrower predicate:

| Build | Residual family | Dedicated receipt | Narrow predicate closed |
|---|---|---|---|
| 24A446 / 24B156 | `a38bef4` / `a3ccab8` | `copyout_const_fill_recheck_2026-11-27.md` | Fixed constant source initialization |
| 24A446 / 24B156 | `a3dceac` / `a41dcc0` | `copyout_bounded_length_recheck_2026-11-27.md` | Dominating bound and zero-fill |
| 24A446 / 24B156 | `a420980` / `a4617bc` | `copyout_csel_length_recheck_2026-11-27.md` | Finite length selection and source coverage |
| 24A446 / 24B156 | `a420ab8` / `a4618f4` | `copyout_budget_csel_recheck_2026-11-27.md` | Loop-invariant length and zero-fill |
| 24A446 / 24B156 | `a421540` / `a46237c` | `copyout_helper_fill_recheck_2026-11-27.md` | Exact helper-backed initialization |
| 24A446 / 24B156 | `a5bdd40` / `a600930` | `copyout_clamped_zero_recheck_2026-11-27.md` | Clamped length and complete zero-fill |
| 24A446 / 24B156 | `a687d10` / `a6ca7f4` | `copyout_clamped_zero_1a8_variant_recheck_2026-11-27.md` | Variant clamp and complete zero-fill |
| 24A446 / 24B156 | `a74c5fc` / `a78fc4c` | `copyout_mixed_source_recheck_2026-11-27.md` | Zero-entry source path only |
| 24A446 / 24B156 | `a7551b0` / `a798800` | `copyout_switch_dispatch_recheck_2026-11-27.md` | Bounded dispatch and initialized 12-byte source |
| 24A446 / 24B156 | `a774220` / `a7b793c` | `copyout_overlap_zero_recheck_2026-11-27.md` | Complete overlapping zero-fill |
| 24A446 / 24B156 | `a7972c8` / `a7da9b0` | `copyout_clamped_zero_190_recheck_2026-11-27.md` | `0x190` clamp and complete zero-fill |
| 24A446 / 24B156 | `a7ed710`, `a7ed7d8`, `a7edcc4`, `a7edf18` / `a8312e8`, `a8313b0`, `a83189c`, `a831af0` | `copyout_helper_fill_recheck_2026-11-27.md` | Exact helper-backed initialization |
| 24A446 / 24B156 | `a835004` / `a878e34` | `copyout_path_budget_20_recheck_2026-11-27.md` | Bounded 32-byte initialization |

These receipts do not change the machine result. The aggregate JSON remains
`OPEN` because it covers a broader question that includes caller reachability,
source and destination provenance, allocation capacity, lifetime, and indirect
control flow. The reconciliation found zero concrete candidates and no kernel
R/W claim.

## 4. Targeted budget-row check

A separate in-memory run raised the local limits to 64 states per join, 2,048
worklist steps, and 4,096 total states for the two stored budget rows. Both
functions still reached the bounded state cap and remained `OPEN`.

| Build | Copyout call | Instructions | CFG blocks | Final length instruction | Result |
|---|---|---:|---:|---|---|
| 24A446 | `0xfffffff00a420ab8` | 277 | 45 | `0xfffffff00a420aac: csel x2, x21, x8, eq` | `OPEN` |
| 24B156 | `0xfffffff00a4618f4` | 277 | 45 | `0xfffffff00a4618e8: csel x2, x21, x8, eq` | `OPEN` |

The selected `x2` values are not fixed constants in this bounded model. The
one-off run did not change the authoritative JSON receipt and did not produce
a candidate or a kernel R/W claim.

No MiPhone operation was performed. No install, launch, reboot, restore,
update, pairing, or firmware flash was performed.

