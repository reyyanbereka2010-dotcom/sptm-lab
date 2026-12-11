<!--
[INPUT]: the 23E254 target kernelcache and the 26.5/23F77 reference kernelcache
         under lab/kc/; a whole-file printable-string diff (set(B) - set(A));
         lab/kext_callers.py for file-offset -> kext/section attribution.
[OUTPUT]: the inventory of validation-shaped strings that exist only in 23F77,
          each attributed to its owning kext/section with a reachability
          verdict, as a fast localizer for the 26.5 "improved input validation"
          fixes.
[POS]: reusable index for the CVE-2026-28972 localization. It lists candidates;
       it does not claim any of them is the fix.
-->

# New validation-shaped strings: 23E254 -> 23F77

Date: 2026-12-03
Method: extract printable strings (len >= 6) from each kernelcache, subtract,
then keep entries that look like asserts (contain `%`, `@%s:%d`, `:%d`, end in
`.c`, or contain `assert`). `kext_regions` maps each file offset to its owner
kext and section.

Out of 2681 new strings in 23F77, 36 are validation-shaped. The
security-relevant ones, with verdicts:

| string (23F77-only) | owner | verdict |
|---|---|---|
| `AGXk: ... submitBuffer: context_id is negative/out of range` | `com.apple.AGXG17P` | AGX slot-17 lead; fields are kernel-owned (leads row 2). **deprioritized** |
| `AGXk: ... submitBuffer: priority_type out of bounds` | `com.apple.AGXG17P` | same |
| `AGXk: ... submitBuffer: event_flag_idx out of bounds` | `com.apple.AGXG17P` | same |
| `schedulingPriority (%u) out of range [0, %u)` | `com.apple.driver.AppleM2ScalerCSCDriver` | new clamp on a **trace argument**; consumer is kdebug `0x31b000d0`. **closed** - see `m2scaler_schedulingpriority_closure_2026-12-03.md` |
| `zalloc_ro_mut failed: source ... not from RO zone map ... or const memory` | `com.apple.kernel` (zone) | `_zalloc_ro_mut` source validation; kext API, not app-reachable; tracked as `CVE-2026-28952`. separate |
| `recount: cannot map cluster type %d to CPU kind @%s:%d` | `com.apple.kernel` (`recount.c`) | AMP cluster-topography recount; driver input is `[x0+8]` from a platform descriptor. **not app-reachable** |
| `recount: invalid topography %d @%s:%d` | `com.apple.kernel` (`recount.c`) | same; `recount.c` is a wholly new file in 23F77 |
| `%s:%d: Volume role 0x%x is not allowed on this container` | `com.apple.kernel` (APFS) | volume-key/role checks; root/entitled path. not app-reachable |
| `%s:%d: %s caching volume key is only supported on the boot container` (+5 siblings) | `com.apple.kernel` (APFS) | SEP-wrapped volume-key caching; root/entitled |
| `%s:%d CFIL: UDP(%s) ... existing connections are to be preserved` | `com.apple.kernel` (cfil) | CFIL UDP state change; content-filter entitlement gate. not app-reachable |
| `%06ld.%06d %s::%s: [%s] Protocol size (%u) is too small (minimum: %lu)` | `com.apple.kernel` (Skywalk) | protocol-size validation on the Skywalk necp path; ref via assert table. **unresolved** |
| `%s@%s: %s::%s: invalid descriptors` | `com.apple.kernel` (Skywalk) | descriptor validation |
| `ERROR: [%s:%d] EXC_GUARD AST: ...` / `ERROR: [%s:%d] FATAL exception: ...` | `com.apple.kernel` (exception) | crash/exception reporting; not a memory-safety fix |
| `hfs_getxattr` / `hfs_setxattr: %s has a malformed overflow extent` | `com.apple.kernel` (HFS) | HFS extent validation; mount-time/root |
| `len <= cpx_max_key_len(vek)` | `com.apple.kernel` (AppleKeyStore CPX) | key-length assert; already covered by AppleKeyStore NO-ISSUE-FOUND |
| `node >= 0 && heap->size > node` | `com.apple.kernel` (heap) | dummynet `dn_heap` invariant; refactor (leads churn note) |
| `id >= kPMPDomainIDBegin` | `com.apple.kernel` (PMP) | page-table domain assert |
| `NIOMaxPacketSize` | `com.apple.kernel` | networking constant |

## Note on reference style

Every one of the `com.apple.kernel` strings above is referenced through an
assert descriptor table (no direct `adrp`+`add` in any executable section),
so linking string -> function needs a `__const` table walk. The M2Scaler
string is the exception: its assert thunk is in M2Scaler `__text` with a
direct `adrp`+`add`.

## Net

The 26.5 validation additions that are both **app-reachable** and
**memory-relevant** reduce to: the AGX `submitBuffer` bounds (kernel-owned
fields, deprioritized) and the M2Scaler `schedulingPriority` clamp (trace
argument, closed). No app-reachable candidate here is a kernel OOB write.
`CVE-2026-28972` stays unpinned from the string signal.

