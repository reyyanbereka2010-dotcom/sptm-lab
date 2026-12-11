/**
 * [INPUT]: the pinned 24A446 and 24B156 kernelcaches, the copyout call
 *          index, the shared direct-branch CFG helper, and the shadow rows.
 * [OUTPUT]: records path-state summaries for recovered copyout source rows,
 *           including mixed x0 origins and unresolved control-flow edges.
 * [POS]: host-only CFG companion report. It preserves OPEN status and does
 *        not establish a kernel leak, kernel R/W, or exploit primitive.
 */

# Copyout SP control-flow review

Date: 2026-11-27
Mode: host-only static analysis; no device operation
Machine result: `copyout_sp_cfg_review_2026-11-27.json`
Machine schema: `copyout-sp-cfg-review-v2`
Model: `direct-branch-only CFG with finite path-state join`
Machine-result SHA-256: `29d5ed8cd0c0bd2dfa01878a6eb813fd9d00fea3b0ee2a0da10376014c1c0b82`

## 1. Scope and limits

This pass rechecks the 39 shadow-recovered rows per build with the shared
ARM64 basic-block CFG helper. It merges a finite path state at direct-branch
joins and records the possible `x0` source origin, `x1` definition, `x2`
definition, and stack-change state at the copyout call.

The CFG helper models direct branches and treats indirect transfers as exits.
It does not prove behavior through an indirect branch, tail call, exception
edge, or external entry. The result is therefore a stronger path check than a
linear listing, but it is not a complete function proof.

## 2. Measured result

| Build | Rows | All-path direct source | All-path source before stack change | Direct source with stack change | Mixed or unknown origin | Unresolved control flow | Post-source change | Candidates | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 24A446 | 39 | 35 | 22 | 13 | 3 | 1 | 1 | 0 | `OPEN` |
| 24B156 | 39 | 35 | 22 | 13 | 3 | 1 | 1 | 0 | `OPEN` |

The status groups are mutually exclusive for this receipt:

- 22 rows per build have direct `mov x0, sp` origin and no modeled
  pre-source stack change on any path.
- 13 rows per build have direct origin but at least one modeled stack change
  before the source definition or along the source path.
- Three rows per build have mixed or unknown possible `x0` origins at the
  call join.
- One row per build is not reachable from the function entry under the
  direct-branch-only model because the call lies behind an unresolved indirect
  transfer.

The 16 rows per build with a possible pre-source stack change and the one row
per build with a possible post-source change are overlapping diagnostic
signals. They are not additional rows.

## 3. Argument-definition result

The pass records definition addresses, not proven argument values. A single
definition address is stronger than a linear last-write observation, but it
does not prove that the instruction supplies a safe pointer or length.

| Build | Single `x0` definition on all paths | Single `x1` definition on all paths | Single `x2` definition on all paths | Unknown `x1` on some path | Unknown `x2` on some path |
|---|---:|---:|---:|---:|---:|
| 24A446 | 33 | 33 | 33 | 2 | 0 |
| 24B156 | 33 | 33 | 33 | 2 | 0 |

Six rows per build have more than one modeled `x2` definition address even
though every modeled path has an `x2` definition. The receipt keeps those
rows OPEN because definition agreement is not the same as length agreement.
Two rows per build have multiple direct `x0` definition addresses while still
having direct-source origin on every modeled path. The unresolved indirect
transfer is counted separately.

## 4. Security interpretation

This pass reduces one class of false confidence: a source that appears last
in linear address order is not treated as path-complete unless the modeled
paths agree. It does not prove initialization coverage, a safe length bound,
caller reachability, a kernel disclosure, a kernel write, or arbitrary kernel
R/W.

No row is a clean negative. No row is a clean positive. All 78 reviewed rows
remain `OPEN`, and the unresolved indirect-transfer rows require a separate
control-flow review before any narrower conclusion is possible.

No MiPhone operation was performed. No install, launch, reboot, restore,
update, pairing, or firmware flash was performed.

