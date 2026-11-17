# MiPhone live probe — 2026-11-08

Device: MiPhone, iPhone14,6, iOS 27.0.1 / build 24A446.

## Deployment

- Built the current checkout with Xcode signing enabled into `build/miphone-current/Build/Products/Debug-iphoneos/VTDraw.app`.
- `codesign --verify --deep --strict` passed.
- `devicectl` installed the app and launched `com.sptm-lab.SPBYHelper2` with `-startHelper`.
- The helper stayed alive as `VTDraw.app/VTDraw` (PID 494 at the final check).
- USB `iproxy` reached the built-in SSH service on port 2224.

## Privilege oracle

The helper reported `uid=501`, `euid=501`, and `mobile` after the run.

- `uid0`: `setuid(0) -> rc=-1, errno=1`; uid remained 501.
- `tryroot`: `setuid`, `seteuid`, `setreuid`, `task_for_pid`, and host special-port probes all failed; verdict remained uid 501.
- `taskinfoprobe 64`: 64/64 full `proc_info(PROC_PIDTASKINFO)` responses, no short responses or errors; this is ordinary self-inspection, not kernel memory access.

## Kernel-path probes

### IPC request-table race

Earlier command: `ipc1race 30 12`

- 13,074,983 allocations, 1,181,987 notify registrations, and 1,157,796 cancellations.
- `entry-table grows completed=0`, final table size 34,133.
- `sparm` arm rounds: 25,557; all returned `0x10000004`.
- Kernel-return histogram: `kr=0` (1,207,544) and `kr=0xf` (538).
- Process survived; no panic or abnormal kernel return occurred.
- Follow-up `portcount`: table size 34,133, in-use 176, headroom 33,957; the race did not reach the grow condition.

Follow-up commands on the same installed build: `ipc1race 20 8` twice.

- Pass 1 started at table size 34,133 and completed 4 grow windows, ending at 65,536 entries; it survived with 5,295,980 allocations, 696,841 notification registrations, 688,935 cancellations, and 16,290 send-possible arms.
- Pass 2 started at 65,536 entries, did not cross another growth window within the 20-second bound, and survived with 8,301,744 allocations, 816,508 notification registrations, 801,407 cancellations, and 17,738 send-possible arms.
- Both passes returned only normal `kr=0`/`kr=0xf` notification results. No panic, helper loss, abnormal kernel return, kernel read/write, credential mutation, or uid-0 transition occurred.
- Final `portcount`: table size 65,536, in-use 179, headroom 65,357; the next growth requires roughly 65,485 additional ports.

### Scaler scheduler/UAF reachability

Command: `scalertear 1`

- AppleM2ScalerCSCDriver opened successfully.
- sel-1 synchronous call succeeded; sel-10 state setup succeeded.
- 50/50 async submissions succeeded, followed by 50 replacement connections and 5,000 pressure submissions.
- The process survived and the command reported no panic.

This is a crash-only reachability test. It did not expose a kernel read or write, and no credential or kernel pointer mutation was observed.

## Verdict

The current signed build is runnable on MiPhone and both live paths are reachable, but this session still has **no verified kernel read/write primitive and no uid 0**. The IPC race crossed one table-growth boundary in the first follow-up pass but did not produce the suspected request-index fault; the second pass did not reach another boundary. The scaler path survived without an observable UAF consequence. The existing SSH transport fix is verified only at the app/lifecycle level and is unrelated to privilege elevation.

## Additional MiPhone pass — ANE and CVE-2026-112611 chain

The helper was relaunched from the current signed build and the SSH transport was
reconnected through `iproxy 2224:2224`.

### ANE PIBMI candidate

Command: `aneoob type=4 lc=32`

- `DoProgramConnectANE` selector 0 returned `kr=0`.
- `DoProgramCreate` selector 2 returned `0xe00002c2` with the expected
  `0xd88`/`0xe8` descriptor sizes and real user virtual addresses.
- The table-B PIBMI selector was not reached because no program object was
  created. The helper remained alive.

### CVE-2026-112611 chain

Command: `112611`

- The probe reported `exec=no`, `pac_sigill=no`, `uid=501`.
- A fault was caught, but the fake callback was not reached; the in-process
  OOB marker changed 4 bytes at `+0x19`.
- Follow-up `id`, `uid0`, and `tryroot` remained `uid=501`; userspace and Mach
  privilege shortcuts all failed.

These results add no kernel read/write or credential mutation. The ANE path is
still blocked at the program-create mapping gate, and the 112611 path is not a
kernel-write primitive on this A15 build.

### SPTM/DART TOCTOU campaign

Command: `race 12 4 noCopyDrain 32 512`

- All 36 trial/delay combinations completed; the helper survived.
- `groom-observed=74/74`, but `readout=0` and `structured page(s)=0`.
- Every trial classified as `verdict=canary`; `pte_structured=false` for all
  trials, with zero faults and zero hits.
- The report explicitly states that a valid physical-address/DART-handle leak
  and a DMA-capable client are still required; this campaign supplied neither.

The SPTM write path therefore remains armed but untriggered on this A15 device.

### Root-daemon broker sweep and clocksyncd protocol probe

The current app was installed and relaunched repeatedly from
`build/miphone-tsync/Build/Products/Debug-iphoneos/VTDraw.app`, with the
console attached during the typed probe.

- `svclookup` reached `com.apple.timesync.manager` and
  `com.apple.accessories.transport-server`; the listed storage, inbox-update,
  power-experienced, online-auth, BICS, and hdiejectd names were unavailable or
  entitlement-gated from this app.
- Generic `xpcsend com.apple.timesync.manager` timed out, so the endpoint was
  reachable but the dictionary was not a valid request for its NSXPC protocol.
- Static decoding of the actual 24A446 `clocksyncd` export confirmed the
  protocol method `callMethodForDaemonClient:clientMethodSelector:scalarInputs:structInput:scalarOutputCount:reply:`. It forwards a bounded scalar-array count and an `NSData` byte buffer to the daemon-side `IOTimeSync` service, but requires a daemon-client object first; static presence is not a kernel read/write finding.
- A typed `NSXPCConnection` probe for the non-mutating
  `isMSGServiceAvailable:` method was exercised on MiPhone with both ordinary
  and privileged bootstrap options. Both runs timed out without a reply. The
  helper remained alive after the final run, and the post-run oracle reported
  `uid=501`, `euid=501`, `gid=501`.

This closes the current clocksyncd broker attempt as a usable live path: the
Mach name is visible, but no NSXPC method reply or daemon-client handle was
obtained, and no kernel state or credential changed.
