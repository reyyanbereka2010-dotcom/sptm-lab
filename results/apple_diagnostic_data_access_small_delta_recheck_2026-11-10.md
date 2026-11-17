# AppleDiagnosticDataAccessReadOnly small-delta recheck — 2026-11-10

Target: iPhone SE (3rd generation), iPhone14,6/A15, iOS 27.0.1 build
24A446. Comparison: 24A446 against 27.2 build 24B119.

## Verdict

**Classification:** privileged diagnostic-service refactor/hardening signal;
not a demonstrated memory-safety bug and not a kread/kwrite primitive.

**Confidence:** medium. The instruction-level mapping and device reachability
are clear. The stripped binary does not expose the complete diagnostic
protocol or all internal callers, so this is not a claim that every diagnostic
consumer is safe.

## Static comparison

The kext has 36 functions in both images. The order-based semantic diff
initially reported six changed pairs, but three are function-order/layout
effects. The relevant mapping is:

| Role | 24A446 | 24B119 | Observation |
|---|---:|---:|---|
| diagnostic vtable method | `0xfffffff008771f4c` | `0xfffffff00879f274` | Same 12-instruction shape; the returned descriptor size changes from `0x90` to `0xa4`. |
| main internal record helper | `0xfffffff0087717d0` | `0xfffffff00879e9a4` | Same selector bound and record-array calculation; B adds helper/lock/state handling and changes object-layout offsets. |
| adjacent internal helper | `0xfffffff00877175c` | `0xfffffff00879ee00` | Same-sized body after function reordering; no new external buffer is visible in the changed path. |

Both versions retain the top-level selector check equivalent to `selector <=
3`. Both compute the record address from an object base plus a bounded
selector-derived stride, with a fallback when the internal count is not
sufficient. The B119 helper loads the record fields with a pair load and
consolidated conditional checks, adds calls around internal state/lock
handling, and moves object-local array fields from approximately `+0xb18` to
`+0xb88` as part of the layout change.

The vtable method itself only constructs a diagnostic descriptor containing a
constant string and a size (`0x90` in A446, `0xa4` in B119) before calling the
internal registration routine. The inspected bodies do not show a user
pointer becoming a kernel destination, an unchecked user length, or a
copyout path. The `diagnostic-data-regions` and partial-region strings are
consistent with a diagnostic data provider, not a general sandbox IOKit
interface.

## Reachability

The class is present in the MiPhone registry, but a bounded uid-501 probe
returned `0xe00002c7 (Unsupported)` for `IOServiceOpen` types 0 through 7.
The related `CCDataPipe` and `CCLogPipe` checks were also unsupported. A live
service scan found no openable core diagnostic-data class. This establishes
registration, not sandbox access to the changed methods.

The service's diagnostic strings and the unsupported open results make a
privileged/internal consumer more likely than a sandbox-reachable attack
surface. No entitlement escalation, kernel pointer disclosure, crash, or
memory-integrity change was observed.

## Root-cause assessment

No old-build vulnerability class can be assigned from this diff. The visible
changes are compatible with state/lifetime hardening and a private structure
layout update. In particular, the preserved selector bound and internal
record calculation do not support an integer-overflow or arbitrary-index
claim. The changed size field is not, by itself, an overflow: no caller
controlled destination or copy length was identified.

## Next inspection target

Only reopen this lead if a diagnostic entitlement or internal caller is
obtained. The useful next artifacts would be the external provider's
`IOServiceOpen`/user-client table, the descriptor-registration callee at
`0xfffffff00879f424`, and the definitions of the record fields around the
`+0x88` base and `+0xb88` array. Do not infer a kernel read/write primitive
from the service's registry presence or from `KERN_SUCCESS` in an unrelated
diagnostic path.

## Result

This lead is closed for the current SE 3 sandbox objective. The authoritative
state remains `target proof: CLOSED`, `kread backend: NONE`, and `kwrite
backend: NONE`.
