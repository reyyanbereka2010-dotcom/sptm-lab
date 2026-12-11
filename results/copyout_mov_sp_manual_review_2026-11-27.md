/**
 * [INPUT]: the pinned 24A446 and 24B156 kernelcaches and the
 *          writeback-aware shadow receipt.
 * [OUTPUT]: records artifact-bound row review, argument-write provenance,
 *           stack-writeback classification, and explicit OPEN status.
 * [POS]: host-only companion report for the recovered mov x0, sp rows. It
 *        does not establish a kernel leak, kernel R/W, or arbitrary R/W.
 */

# Copyout `mov x0, sp` manual review

Date: 2026-11-27
Mode: host-only static analysis; no device operation
Machine result: `copyout_mov_sp_manual_review_2026-11-27.json`
Input shadow result: `copyout_mov_sp_shadow_2026-11-27.json`
Machine-result SHA-256: `0dcad3c824565d01a20e28862133ee4e439652070c5d8b5bf056c419f9464ba2`

## 1. Review contract

The reviewer binds every row to the configured build, kernel SHA-256,
copyout endpoint, and current copyout-call index. It rejects stale hashes,
wrong endpoints, duplicate rows, and rows outside the current call population.

The instruction window is linear evidence. It is not a control-flow proof.
The review therefore keeps every recovered row `OPEN`.

The review schema is `copyout-mov-sp-review-v2`. It separates the persisted
receipt predicate from the current review predicate:

- `receipt_coordinate_model_exact` is the value stored by the shadow receipt.
- `linear_coordinate_model_exact` is the current linear predicate before the
  writeback rule.
- `reviewed_coordinate_model_exact` is false when a stack-memory writeback
  occurs before the source definition.
- `has_stack_writeback_before_source` is an explicit manual-review signal.

## 2. Current row population

| Build | Rows | Reviewed exact | Row anomalies | Pre-source writeback | Post-source writeback | Uncovered bytes | Candidates | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 24A446 | 39 | 25 | 5 | 5 | 0 | 0 | 0 | `OPEN` |
| 24B156 | 39 | 25 | 5 | 5 | 0 | 0 | 0 | `OPEN` |

The five pre-source writeback rows per build are retained as review rows.
They use stack-memory writeback forms such as pre-indexed stores. The review
does not treat the analyzer's broad call-coverage rule as proof that the
source bytes were initialized.

The writeback rule emits both of these independent facts where applicable:

- `stack-writeback-before-source-requires-review` means the current
  coordinate review is not a proof.
- `receipt-coordinate-predicate-mismatch` means the persisted predicate and
  the current reviewed predicate differ.

The first signal remains present after the receipt is regenerated. It is not
only a stale-receipt detector.

## 3. Evidence recorded per row

Each row records the artifact identity, copyout target confirmation, last
writes to `x0`, `x1`, and `x2`, all explicit stack writes, all stack-memory
writebacks, the source and length states, missing and uncovered bytes, the
instruction window, and the anomaly list.

The current review does not merge predecessor paths. A later textual write
can belong to a different branch, and a stack change can be path-local. The
row evidence is therefore suitable for triage only.

## 4. Security interpretation

The review confirms analyzer coverage and provenance conditions. It does not
confirm a kernel disclosure, a kernel write, a kernel read, or arbitrary
kernel R/W. It does not establish unprivileged reachability.

No row is a clean negative. No row is a clean positive. All 78 reviewed rows
remain `OPEN` until path-sensitive source, length, stack-coordinate, and
caller reachability checks are complete.

No MiPhone operation was performed. No install, launch, reboot, restore,
update, pairing, or firmware flash was performed.

