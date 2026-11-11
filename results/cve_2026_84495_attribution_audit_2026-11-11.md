# CVE-2026-84495 attribution audit — remaining shared candidates

Date: 2026-11-11

## Result

The two rows previously retained as plausible 84495 candidates are excluded by source comparison. The exact patched function remains unresolved in the stripped iOS kernel; no kernel R/W, uid 0, or jailbreak is demonstrated.

## `_ipc_port_dnnotify` — excluded

The iOS pair was `0xfffffff00a215e24 → 0xfffffff00a255f04`; the matching macOS pair was `0xfffffe000b7a1478 → 0xfffffe000b7a5574`. The binary body changes its request-table loop from an older pointer-arithmetic form to an explicit bounds, NULL, and entry-type reload form.

However, the XNU source function `ipc_port_dnnotify()` is identical in `xnu-12377.1.9`, `xnu-12377.41.6`, `xnu-12377.81.4`, `xnu-12377.101.15`, and `xnu-12377.121.6`. Its generated iterator comes from the `KALLOC_ARRAY_TYPE_DECL` macro in `osfmk/kern/kalloc.h`. Between the older and current tags, that macro gained `__builtin_assume(addr != NULL)` in the array helpers. This explains the generated loop reshaping as compiler/codegen hardening, not a source-level dead-name lifetime fix.

The source-level host-notify race remains real in the generic sense: `host_notify_all()` can leave an entry for `ipc_port_dnnotify()` while `host_notify_cancel()` removes and frees it. But this binary row cannot be credited to 84495 from the available evidence, because the named source body did not change in the relevant XNU history.

## `IOSKMapper::free` — excluded

The iOS pair was `0xfffffff00aa064c4 → 0xfffffff00aa4ab1c`; the matching macOS pair was `0xfffffe000c078910 → 0xfffffe000c07d9d0`. The B binary adds release and refcount-decrement instructions, which initially made this the strongest ownership-shaped candidate.

The source `IOSKMapper::free()` is identical between the 27.0-era and 27.2 XNU tags. The only `IOSkywalkSupport.cpp` change is the unrelated `vmf_guard_object_optout = true` argument in the mapping allocation path (rdar://171661345). There is no source-level retain/release or free-order change corresponding to the binary delta. This is therefore build/codegen or object-layout noise, not an identified 84495 UAF fix.

## Remaining status

The 17 shared iOS/macOS rows are now accounted for: `_ipc_port_dnnotify` and `IOSKMapper::free` are excluded; the others are NAT64 feature work, ptmx/select changes, mbuf checksum bounds fixes, flow/packet changes, VM/COW rows, or non-lifetime kext changes. The remaining 84495 candidate set is the unresolved stripped iOS rows, for which no exact function identity or app-reachable trigger is established.

Standing verdict: no kernel read, no kernel write, no uid 0, no jailbreak.
