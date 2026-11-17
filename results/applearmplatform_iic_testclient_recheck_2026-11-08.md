# AppleARMPlatform IIC test-client recheck — iPhone14,6 / 24A446

## Scope

Host-only static review of the AppleARMPlatform portion of
`lab/kc/kernel-24A446.decompressed`, focused on the previously untriaged
`VictimUserClient` / `AggressorUserClient` classes associated with
`AppleARMIICDevice`.

## Observed surface

- `results/svcscan_openable_24A446.txt` lists `AppleARMIICDevice` as an
  openable service (type 2).
- The kernelcache contains separate `VictimUserClient` and
  `AggressorUserClient` classes and vtables, but they do not appear as
  openable services in the existing service inventory.
- The Victim initializer at `0xfffffff0082fe758` checks the owning task against
  the private entitlement string `com.apple.private.SACTestFrameworkRunner`
  and the `root` credential path before proceeding.
- The Victim start path at `0xfffffff0082fe6b0` resolves the `arm-io` provider;
  the surrounding test-client strings also require
  `sac-test-framework-node` and attach the node to `arm-io`.

## Handler review

The visible test callbacks are the following static entry points:

| Operation | Address | Static result |
|---|---:|---|
| `sRegisterVictim` | `0xfffffff0082fea60` | Validates the supplied record length/characters, then passes a parsed record to the SAC object. |
| `sGetFreqList` | `0xfffffff0082feaf4` | Copies an internally sized frequency list to the caller's output structure. |
| `sGetNumFreqs` | `0xfffffff0082feb44` | Returns the internal count through the caller's output slot. |
| `sAddFreqs` | `0xfffffff0082feb94` | Parses frequency records and uses checked internal allocations/array indices. |
| `sRemoveFreqs` | `0xfffffff0082febe4` | Removes validated records and updates internal arrays. |
| `sClearFreqs` | `0xfffffff0082fec34` | Clears the internal SAC-backed list. |

The handlers' stores target fields such as `this+0xe8`, `this+0xf0`, temporary
buffers, or checked array elements. The reviewed paths do not form an
attacker-controlled kernel destination, arbitrary kernel load, user-controlled
DMA mapping, or ucred/PTE write.

## Verdict

This is not a viable kernel read/write route for an ordinary MiPhone app on
iPhone SE 3 / iOS 27.0.1. The private entitlement and SAC-node dependency are
the primary reachability blockers, and the reachable-looking record handlers
do not contain a kernel-memory primitive in the 24A446 static image.

The adapted AstraSaw artifact remains a fail-closed device-side diagnostic;
it does not claim a kernel primitive. No device installation or launch was
performed in this pass.
