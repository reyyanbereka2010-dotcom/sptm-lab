# H2 reachability — device evidence that `IOSKMapper::free` is not reachable from this app

**Date:** 2026-11-10 · **Device:** MiPhone, iPhone SE 3 / A15 (`iPhone14,6`), iOS 27.0.1 (`24A446`)
**App:** `com.sptm-lab.SPBYHelper2` (product `VTDraw.app`), runs as `uid=501(mobile)`
**Scope:** the second CVE-2026-84495 candidate only. See `docs/DEVICE_TEST_84495.md`.

This note exists so the H2 result is not carried as "tested and clean". H2 was
**not exercised**: the probe could not construct the object the candidate lives in.
That is a *reachability* result, not a negative safety result.

---

## 1. The candidate

`IOSKMapper::free`, static `0xfffffff00aa064c4–0xfffffff00aa065fc` (24A446). The
24A446→24B119 delta adds a release of `[x19+0x18]` and an `ldaddl -1` on
`[x19+0x10]` inside `free` — an ownership/refcount adjustment in teardown, the
shape of a last-release race.

## 2. Why `IOSurfaceRoot` was the wrong object (static proof)

`IOSKMapper` is not an IOSurface type. It is a **skywalk** lifetime handle. In the
source tree the only construction site reachable from userland is:

```
iokit/bsddev/skywalk/IOSkywalkSupport.cpp:1749   IOSKMapperCreate( IOSKArenaRef arena, task_t task )
      └─ called only by  bsd/skywalk/mem/skmem_arena.c:1517  skmem_arena_mmap()
```

`skmem_arena_mmap` is called from exactly two userland-facing paths:

| Caller | Path | Gate |
|---|---|---|
| `bsd/net/necp_client.c:10650` | NECP NAI stats arena | NECP client (entitlement / root) |
| `bsd/net/necp_client.c:10861` | NECP sysctl arena | NECP client (entitlement / root) |
| `bsd/skywalk/nexus/nexus_adapter.c:2663` | custom nexus channel bind | `necp_skywalk_priv_check_cred`, `PRIV_NET_CUSTOM_PROTOCOL` |

`IOSKMapperDestroy` (→ `IOSKMapper::free`) is called from
`skmem_arena_munmap_common` (`bsd/skywalk/mem/skmem_arena.c:1562`) on unmap of the
arena. So `free` runs only when a **NECP / custom-nexus client** tears down an
arena map — an operation a sandboxed `uid=501` app cannot start.

## 3. Device observation: no IOSurface/IPC mapping path yields a mapper

`iokmap <SERVICE> <TYPE_LO> <TYPE_HI>` sweeps `IOConnectMapMemory64` over a
service's memory types and prints the `kern_return_t` per type. Observed:

```
$ python3 lab/spby_remote.py --host 127.0.0.1 run "iomap IOSurfaceRoot 0 15"
type 0 … type 15    kr=0xe00002c2      (kIOReturnBadArgument)
```

`0xe00002c2` = `kIOReturnBadArgument`. IOSurfaceRoot rejects literal memory
**types**; its mapping path needs a real *surface ID*, so no literal sweep can
create a mapper.

Sweep over candidate services (all `uid 501`, openType 0):

| Service | Result |
|---|---|
| `IOSurfaceRoot` | opens; every type `0xe00002c2` |
| `IOMobileFramebuffer` | opens; every type `0xe00002c2` |
| `AppleCLCD2` | opens; every type `0xe00002c2` |
| `AppleJPEGDriver` | opens; every type `0xe00002c2` |
| `AppleAVE2Driver` | open fails `0xe00002bd` |
| `AGXAcceleratorG14` | open fails `0xe00002c7` |
| `AppleM2ScalerCSCDriver` | opens; every type `0xe00002c2` |
| `AppleDiskImageDevice` | not present |
| `H1xANELoadBalancer` | open fails `0xe00002c7` |
| `AppleH1xANELoadBalancer` | not present |
| `AppleA7IOP` / `AppleANS2NVMeController` | not present |

No service returned a successful mapping, so `IOSurfaceRootUserClient` /
frame-buffer / codec / ANE are all dead ends for `IOSKMapper`.

The skywalk/network user clients that *would* host a NECP arena are also closed to
this app:

| Service | Result |
|---|---|
| `AppleUSBDeviceNCM` / `AppleUSBDeviceEthernet` / `AppleThunderboltPCIeDownAdapter` / `AppleEthernetAquantiaAqtion` / `AppleBCMWLANCore` / `AppleBasebandPCIPort` | not present |
| `AppleUSBDeviceMux` | open fails `0xe00002c7` |
| `IOUserNetworkEthernet` | open fails `0xe00002bc` |
| `AppleUSBEthernetDevice` | open fails `0xe00002c7` |
| `AppleOLYHAL` | open fails `0xe00002c7` |
| `AppleConvergedIPCInterface` | open fails `0xe00002c7` |

(`0xe00002c7` = `kIOReturnUnsupported`, `0xe00002bc` = `kIOReturnNotPermitted`.)

Reproduce:

```sh
iproxy 2224 2224 -u <UDID> &
for svc in IOSurfaceRoot IOMobileFramebuffer AppleCLCD2 AppleJPEGDriver; do
  python3 lab/spby_remote.py --host 127.0.0.1 run "iomap $svc 0 4"
done
```

## 4. Consequence

- `iokmap` reports `map ok=0` on every run: **no `IOSKMapper` is ever created and
  `IOSKMapper::free` never executes.** The probe is inert on this surface.
- A clean `iokmap` result is **"not exercised"**, not **"not vulnerable"**. H2
  remains a static hypothesis.
- To exercise H2 an **entitled** surface is required: an app holding
  `com.apple.private.network.*` (NECP) or `PRIV_NET_CUSTOM_PROTOCOL` (custom nexus),
  i.e. a network-extension / platform-signed client — out of scope for a
  sandboxed helper without a jailbreak or a signed entitlement.
