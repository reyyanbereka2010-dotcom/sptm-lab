# Non-weaponized kernel R/W frontier recheck — A15 / 24A446

## Scope

Focused static recheck of the remaining kernel-write-shaped candidates after
the decmpfs pointer audit. No exploit construction, memory corruption, crash
pressure, credential modification, or new device run was performed.

## Results

| Candidate | Static shape | Boundary that remains | Current verdict |
|---|---|---|---|
| IPC request-table family (`0xa21475c`, `0xa215050`, `0xa214eac`) | A446 has unchecked `base + index*0x10` read/write/RMW paths; B119 adds point-of-use bounds traps. | All known `ie_request` producers remain in range; the unlocked grow-table rescan is proven to converge, and the corrected device run crossed 43 growth windows without the fault. | Strongest write-shaped code, but not an app-controlled KRW primitive. |
| IOSurface selector 17 / 112477 | A stale node can carry a freed client; the consumer reads `[client+0xd8]` as a lock pointer and teardown performs stale-list unlink stores. | `IOSurfaceRootUserClient` is a typed allocation; generic caller-controlled objects do not reclaim it. Same-type reuse preserves the valid layout, and no controlled replacement was observed. | Reachable UAF candidate; write-shaped consequence, not arbitrary KRW. |
| AppleAVE2 configuration | A446 lacks several B119 validation checks around configuration fields. | Public VideoToolbox inputs are normalized/rejected before the suspected fields; the private submission path remains incompletely mapped. | Static hardening delta; no proven address/value-controlled store. |
| AppleFirmwareKit selector 1 | Static counted store shape exists. | AFK service/user client is absent from the SE 3 registry. | Not an SE 3 reachable primitive. |
| NECP resolver TLV | B119 contains parser changes and an added invalid-length diagnostic. | The bounded socket probes reached option machinery but not the resolver parser state. | Reachable surface, vulnerable path unproven. |

## Conclusion

No candidate currently demonstrates both attacker-controlled kernel destination
and attacker-controlled kernel value on the SE 3 / 24A446 target. The honest
frontier is:

1. **IPC request-table:** best static write shape, producer invariant still
   blocks reachability.
2. **IOSurface 112477:** best lifecycle bug, allocator/type separation blocks
   controlled replacement.
3. **AVE/NECP:** incomplete private-path reachability, not yet a sink.

The current KRW state remains `kread backend: NONE`, `kwrite backend: NONE`,
and `target proof: CLOSED`. A MiPhone run is not justified by this static
recheck; the next useful work is mapping the unresolved AVE/NECP producer paths
or obtaining independent evidence that changes one of the two boundary facts.
