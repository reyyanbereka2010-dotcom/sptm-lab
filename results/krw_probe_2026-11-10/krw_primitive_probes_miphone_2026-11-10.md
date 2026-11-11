# Kernel R/W primitive probes — MiPhone, 2026-11-10

Run of the updated kernel-read/write primitive probes on the live MiPhone.
Every probe is a bounded diagnostic; none produced a kernel read, a kernel
write, a credential change, or uid 0.

## Target

| Field | Value |
|---|---|
| Device | iPhone SE (3rd generation), `iPhone14,6` (A15/T8110) |
| Build | `24A446` (ideviceinfo), iOS `27.0.1` |
| Kernel | `Darwin 27.0.0 … xnu-13432.2.10~2/RELEASE_ARM64_T8110` |
| App | `com.sptm-lab.SPBYHelper2` (product `VTDraw`) |
| App uid | `501(mobile)` throughout |
| Transport | USB `usbmuxd`: host `iproxy 2224 2224 -u <DEVICE_UDID_14_6>` → device app SSH:2224; `iproxy 5350 5350` → SPTM agent |

The device's Wi-Fi IP was not used. `192.0.2.10` is this Mac's own LAN
address; the `spby_remote.py` discovery cache had recorded it as the "device"
and all traffic actually went over the USB tunnel, which is the correct path.

## Probes exercised ("all of them")

Uncommitted, updated probe surface (app `JBApp/SSHServer.swift` build of
2026-11-10 16:26, already installed on the device; host `lab/kread_probe.py`
+ the fail-closed `KernelRWBackend` boundary in `sptm_jb.py`).

### In-app readiness gates — `krwprep`

| Invocation | Result |
|---|---|
| `krwprep status` | identity + sandbox + entitlements; backend NONE |
| `krwprep leak 3` | 3 decmpfs samples, `kernel-shaped-qwords=16`, `stable-same-offset=0` → kread gate **CLOSED** |
| `krwprep race ipc 30 4` | 21488 calls, 21487 `KERN_SUCCESS` / 1 `KERN_INVALID_NAME`; survived |
| `krwprep race ipc1 10 2` | 5,283,663 notify calls all `kr`; entry table grew to 34133; survived, no brk |
| `krwprep race sptm 2 1 maphold` | 0/2 hits per delta, all `pte_structured=false`; 0 structured pages |
| `krwprep all` | sandbox + leak(3) + race ipc; same nulls as the individual gates |

### Privilege probes

| Invocation | Result |
|---|---|
| `uid0` | `setuid(0)` → `rc=-1 errno=1`; uid stays `501` |
| `tryroot` | `setuid/seteuid/setreuid(0)` all `EPERM`; `/var/root` `errno=1`; `task_for_pid(0/1)` `kr=0x5`; `host_get_special_port(HOST_PRIV/LOCAL)` `kr=0x10000003`; **still uid 501** |

### Host SPTM channel — `lab/kread_probe.py` (`:5350`)

```
[*] stage B … [+] B: in-app knock validated — magic readback 0x53504259 (not kernel exec)
[*] opening TXM handoff gate
[!] gate: call gate probe failed: 0xe0000002
[O] app helper returns 0xe0000002 for queryLayout/txmHandoff — not a kernel stub
```

The updated probe hits the `KernelRWBackend` boundary and, correctly,
**refuses to report a kread**: with no backend attached the TXM gate returns
`0xe0000002` (`ERR_NO_KERNEL_PRIMITIVE`) and no value is promoted to kernel
data. This is the intended fail-closed behavior.

### Exploit-core campaign — `krwprep race sptm 1 1 <mode>` (all 16 fire paths)

| Mode | Fire path | Hits |
|---|---|---|
| `classic` | videotoolbox-avedecode (AVE) | 0/1 (`pte` but `pte_structured=false`) |
| `purgeable` | AVE + purgeable | 0/1 (canary) |
| `volatile` | AVE + volatile | 0/1 (canary) |
| `poolflush` | AVE + poolflush | 0/1 (`pte`, not structured) |
| `pref` | AVE + pref | 0/1 (`pte`, not structured) |
| `metal` | metal-blit-agx (mtl) | 0/1 (canary) |
| `pressure` | metal-blit-agx (pressure) | 0/1 (canary) |
| `pressureios` | metal-blit-agx (pressureios) | 0/1 (canary) |
| `noCopy` | metal-blit-agx (noCopy, munmap arm) | 0/1 (canary) |
| `noCopyDrain` | metal-blit-agx (noCopyDrain) | 0/1 (canary) |
| `maphold` | metal-blit-agx (maphold) | 0/2 per delta (canary) |
| `iosurface` | metal-blit-agx (iosurface) | 0/1 (canary) |
| `dcp` | iomobilefb-dcp | 0/1 (canary) |
| `dcp-register` | iomobilefb-dcp | 0/1 (canary) |
| `scaler` | dart-scaler/IOSurfaceAccelerator | 0/1 (`pte`, not structured) |
| `iosurfacc` | dart-scaler/IOSurfaceAccelerator | 0/1 (`pte`, not structured) |

All four clients' preflight succeeded; every mode reported
`hardware_measurement: true` with `hits=0`, `§4D wide readback: 0 structured
page(s)`, and `§4E: no hits yet`. Where a trial was named `pte` it carried
`pte_structured=false` and the tool itself flagged it as **not a hit** — the
tool does not promote the shadow-cache artifact to a primitive.

## Verdict

- **No arbitrary kernel read.** The decmpfs disclosure remains the only real
  app-reachable kernel read, and it is unstable (`stable-same-offset=0`), so
  the kread gate stays CLOSED.
- **No arbitrary kernel write.** All 16 formation/fire paths returned zero
  pte-structured hits; survival and `KERN_SUCCESS` are explicitly not writes.
- **No credential change, no uid 0.** `getuid()`/`geteuid()` stayed `501`
  across every probe.

These are null results, not proof that no primitive exists: the SPTM gate is
unimplemented (`0xe0000002`), and the DMA campaign lacks the
physical-address/DART-handle leak its own `separate_primitive_required` field
names. The probes were bounded (single iteration per race mode); they do not
exhaust the search space.

## Operational finding

At the start of the session the app's SSH server accepted TCP but reset every
handshake (`kex_exchange_identification: read: Connection reset by peer`),
consistent with the previously diagnosed app-side FD exhaustion
(STATUS §170: pipe-FD leak, fix built but not deployed). Terminating and
relaunching `VTDraw` via `devicectl` restored service and all probes then ran
cleanly. The SSH channel must be restarted after heavy probe campaigns, or
the FD fix must be deployed, before a long campaign can complete in one pass.

## Artifacts

- `results/krw_probe_2026-11-10/krwprep_status.txt`, `krwprep_all.txt`,
  `krwprep_leak3.txt`, `krwprep_race_ipc.txt`, `krwprep_race_ipc1.txt`,
  `krwprep_race_sptm_maphold.txt`
- `results/krw_probe_2026-11-10/uid0.txt` (via `krwprep status`),
  `tryroot.txt`, `uname_-a.txt`
- `results/krw_probe_2026-11-10/kread_probe_sptm.txt`
- `results/krw_probe_2026-11-10/race/<mode>.txt` — full output for all 16
  race fire paths

Nothing existing was overwritten; this is a new directory.
