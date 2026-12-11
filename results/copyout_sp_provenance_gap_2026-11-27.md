/**
 * [INPUT]: the pinned 24A446 and 24B156 kernelcaches, the copyout call
 *          index, and the baseline stack-source analyzer.
 * [OUTPUT]: records an independent linear SP-provenance comparison for
 *           copyout rows that the baseline analyzer classified as non-stack.
 * [POS]: host-only diagnostic for analyzer undercoverage. It does not assign
 *        a kernel leak, kernel R/W, or arbitrary R/W verdict.
 */

# Independent linear SP-provenance gap

Date: 2026-11-27
Mode: host-only static analysis; no device operation
Machine result: `copyout_sp_provenance_gap_2026-11-27.json`
Model: `linear-not-CFG`

## 1. Method

This diagnostic independently tracks a bounded set of SP-derived expressions
in address order. It records constant SP aliases, selected dynamic
expressions, explicit SP writes, stack-memory writeback, and call boundaries.
It does not merge control-flow predecessors and does not prove that a source
definition dominates the copyout call.

The result is an undercoverage measurement. It is not a replacement kernel
model and is not an exploit primitive.

## 2. Measured result

| Build | Copyout calls | Baseline non-stack | SP-constant missed | SP-dynamic missed | Total missed | Branch/call context | Candidates | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 24A446 | 550 | 258 | 39 | 4 | 43 | 43 | 0 | `OPEN` |
| 24B156 | 548 | 258 | 39 | 4 | 43 | 43 | 0 | `OPEN` |

The independent model therefore reproduces 43 missed SP-derived rows per
build: 39 constant rows and four dynamic rows. The `unknown` state remains
outside the missed total. It must not be interpreted as proof that a row is
non-stack.

The earlier 44-row classification is not used as the current count. The
conditional `csel` shape has one resolved SP-derived arm and one unresolved
arm, so the independent model keeps it `unknown` rather than claiming that
the source is definitely SP-derived.

## 3. Dynamic-row boundary

The four current dynamic rows per build are the two `orr` expressions based
on an SP-derived register, the `orr` expression based on a second SP-derived
register, and the conditional `csel` expression. The last row remains
unresolved in the strict classification when both selected operands are not
proven SP-derived; it is not a candidate.

The exact per-row addresses and expression records remain in the JSON receipt.
They are build-bound and must not be reused against another kernelcache.

## 4. Security interpretation

The result confirms a source-tracking coverage gap and preserves 43 rows per
build for later path-sensitive review. It does not show that any row copies
uninitialized kernel memory. It does not establish a user-reachable leak,
kernel read, kernel write, or arbitrary kernel R/W.

No row is a clean negative. No row is a clean positive. The entire result is
`OPEN`.

No MiPhone operation was performed. No install, launch, reboot, restore,
update, pairing, or firmware flash was performed.

