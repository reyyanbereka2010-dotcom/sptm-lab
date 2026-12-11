<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the AMFI parser-bearing
        function ranges, exact LC_FUNCTION_STARTS, vtable regions, relative
        dispatch tables, and encoded static-pointer scans.
[OUTPUT]: records direct and indirect inbound-entry coverage for the AMFI
          functions that contain shared-parser calls.
[POS]: host-only reachability receipt for the AppleSEPKeyStore parser lead.
       It narrows statically recoverable entry forms without claiming that
       runtime PAC/provider dispatch is fully classified.
-->

# AppleSEPKeyStore AMFI indirect-dispatch recheck — 2026-11-27

Date: 2026-11-27  
Baseline: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## Parser-bearing function ranges

The AMFI functions containing direct calls to the shared parser are:

| Build | Function range | Parser callsites |
|---|---|---|
| 24A446 | `0xfffffff008ed5ecc`–`0xfffffff008ed6060` | `0xfffffff008ed5f60` |
| 24A446 | `0xfffffff008ede674`–`0xfffffff008ee0020` | `0xfffffff008edef2c`, `0xfffffff008edefe8` |
| 24B156 | `0xfffffff008f0e12c`–`0xfffffff008f0e2c0` | `0xfffffff008f0e1c0` |
| 24B156 | `0xfffffff008f16938`–`0xfffffff008f182e4` | `0xfffffff008f171f0`, `0xfffffff008f172ac` |

## Direct and ordinary branch entries

The smaller parser-bearing function has five direct `BL` entries per build.
They are all inside the AMFI caller family already identified:

| Build | Direct entry targets | Containing callers |
|---|---|---|
| 24A446 | `0xfffffff008ed806c`, `0xfffffff008ed8324`, `0xfffffff008edacc0`, `0xfffffff008edaee8`, `0xfffffff008edafd4` | `0xfffffff008ed7fec`, `0xfffffff008ed82c4`, `0xfffffff008edab40` |
| 24B156 | `0xfffffff008f102cc`, `0xfffffff008f10584`, `0xfffffff008f12f84`, `0xfffffff008f131ac`, `0xfffffff008f13298` | `0xfffffff008f1024c`, `0xfffffff008f10524`, `0xfffffff008f12e04` |

No direct `BL` enters either large-function range. Direct `B`, conditional
branch, `CBZ/CBNZ`, and `TBZ/TBNZ` scans found no external branch target into
those ranges; the matching unconditional branches are internal control-flow
edges.

## Vtable coverage

Eight named AMFI vtable regions were scanned in 24A446:

```text
0xfffffff007e7e370  0xfffffff007e7e958  0xfffffff007e809d0
0xfffffff007e80f28  0xfffffff007e81110  0xfffffff007e811a0
0xfffffff007e812e8  0xfffffff007e81378
```

The scan covered 2,049 consecutive slots. Zero slots point into either
parser-bearing range.

The corresponding 24B156 regions were derived using the measured `__const`
relocation delta `0xd440`:

```text
0xfffffff007e8b7b0  0xfffffff007e8bd98  0xfffffff007e8de10
0xfffffff007e8e368  0xfffffff007e8e550  0xfffffff007e8e5e0
0xfffffff007e8e728  0xfffffff007e8e7b8
```

The same 2,049-slot scan found zero target slots. The B156 vtable identities
are structural inferences because a matching B156 symbol map was not
available.

## Relative dispatch tables

Four AMFI relative dispatch tables were decoded per build. Their valid entry
counts were `21`, `21`, `16`, and `12`. No entry targets either parser-bearing
range.

| Build | Branch/table pairs |
|---|---|
| 24A446 | `0xfffffff008ed43e4` → `0xfffffff008ed4588`; `0xfffffff008ed46f0` → `0xfffffff008ed47ec`; `0xfffffff008ee0090` → `0xfffffff008ee0a54`; `0xfffffff008ef3878` → `0xfffffff008ef4410` |
| 24B156 | `0xfffffff008f0c644` → `0xfffffff008f0c7e8`; `0xfffffff008f0c950` → `0xfffffff008f0ca4c`; `0xfffffff008f18354` → `0xfffffff008f18d18`; `0xfffffff008f2bb3c` → `0xfffffff008f2c6d4` |

## Static function-pointer data

No aligned direct pointer to either parser-bearing range was found in the
24A446 data segments. The 24B156 scan produced one unaligned numeric
coincidence in FairPlayIOKit at `0xfffffff0077ce4b0`, with raw word
`0x835f3a1601f140f1`; its low 32 bits decode to the unaligned address
`0xfffffff008f180f1`, so it is not a callable function pointer.

AMFI `__auth_got`, `__got`, `__auth_ptr`, `__mod_init_func`, and
`__mod_term_func` scans produced zero target pointers in both builds.

Outbound `BLRAA`/`BLRAAZ` calls inside the parser-bearing functions are not
inbound entries. They remain relevant to object contracts, but their targets
were not statically resolved as entries into either parser-bearing range.

## Verdict

| Question | Result |
|---|---|
| Does the smaller parser-bearing function have direct external entries? | **Yes, five per build, all AMFI-internal.** |
| Does the larger parser-bearing function have a recovered direct or table entry? | **No, not in the scanned forms.** |
| Were vtable slots, relative dispatch tables, or aligned static pointers found for either range? | **No.** |
| Is runtime PAC-authenticated provider registration fully classified? | **No.** |
| Does this demonstrate an app-reachable OOB, disclosure, `kread`, or `kwrite`? | **No.** |

This narrows statically recoverable AMFI entry forms. It does not prove that
the larger function is unreachable at runtime because PAC-authenticated object
contents, provider registration, and other computed indirect forms remain
outside this bounded scan. The parser table-span, source-capacity, and object
lifetime questions remain OPEN.

No exploit code, device trigger, install, reboot, restore, flash, or firmware
operation was performed.

