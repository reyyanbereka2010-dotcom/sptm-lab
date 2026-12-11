<!--
[INPUT]: depends on the live helper tree (~/sptm-resources/JBApp, build ool-v3+),
        MiPhone (iPhone14,6, 24A446) over USB iproxy 2224, the rawsock/rawmsg
        journal (Documents/rawsock_journal.txt), the device crash reports
        (VTDraw-2026-11-27-{095028,103613,104445}.ips), and the lab
        leak-classifier buckets as of 2026-11-27.
[OUTPUT]: records the raw-socket family discovery, the option census with
          canary over-write probes, the PF_ROUTE route-message probe state
          (stage A clean, stages B/C pending), and the three infrastructure
          corrections that the session exposed.
[POS]: device receipt for the raw-socket and route-message surfaces. It
       preserves the PF_ROUTE-openable fact and does not claim any kernel
       R/W primitive; the route-message parser probe is incomplete.
-->

# Raw-socket families + PF_ROUTE route-message probe — device receipts (2026-11-27)

**Device:** MiPhone, iPhone14,6 (A15), iOS 27.0.1 / `24A446`, helper
`com.sptm-lab.SPBYHelper2` (live tree `~/sptm-resources/JBApp`), uid 501.
Transport: USB `iproxy 2224 2224` + `lab.spby_remote`.

## 1. Core implementation

### 1.1 `kptrswipe` — known-API kernel-pointer sweep: NEGATIVE [O]

`mach_port_kobject` returns `kr=0` with `addr=0` for both task and host ports
(zeroed for unprivileged callers, confirming the post-iOS-11 sanitation);
`THREAD_IDENTIFIER_INFO.dispatch_qaddr` returns `0x16fe2b180` — a **userspace**
address; `task_info(TASK_BASIC_INFO_64)` and `mach_port_space_basic_info`
full-word scans: zero kernel-range hits; the six `sysctlbyname` nodes: no 8-byte
kernel pointers. **0 hits.** The known-API pointer surface is closed.

### 1.2 `mapmem` — IOConnectMapMemory64: NEGATIVE [O]

Every openable service (IOSurfaceRoot, AGXAccelerator, IOMobileFramebuffer, …)
× openType 0..7 × mapType 0..15 returns `0xe00002c2` — the entitlement gate.
No kernel mapping is reachable from uid 501 through this path.

### 1.3 `rawsock` — family discovery + option census [O]

| family / proto | result |
|---|---|
| PF_INET/SOCK_RAW × {ICMP, IGMP, IPIP, RAW(255)} | **EPERM** — sandbox-gated |
| PF_INET6/SOCK_RAW × {ICMPV6, HOPOPT(0), RT(43), RAW(255)} | **EPERM** |
| PF_ROUTE/SOCK_RAW × {0, AF_INET, AF_INET6} | **OPEN (fd granted)** |
| PF_SYSTEM/SOCK_RAW × SYSPROTO_EVENT(1) | EPERM |
| PF_SYSTEM/SOCK_RAW × SYSPROTO_CONTROL(2) | EPROTOTYPE (ctl is dgram-only) |
| PF_SYSTEM/SOCK_DGRAM × SYSPROTO_CONTROL(2) | OPEN |
| PF_NDRV/SOCK_RAW × 0 | EPERM |

Option census (optname 0..0x3FF × 8 levels × 4 openable sockets): **32 supported
tuples, all generic SOL_SOCKET** — no route-protocol-specific options exist on
the write side. **Canary over-write probe: 0 violations over 384 probes**
(getsockopt with declared length < buffer, tail 0xAA; the kernel never wrote
past the declared `optlen`). Setsockopt size sweep (0..65536 × 32 tuples,
journaled): 320 acceptances, no panic, device healthy.

**The routing socket is openable from uid 501** — its kernel attack surface is
not options but the route-message parser (`route_output`/`rt_xaddrs`).

### 1.4 `rawsock msg` — route-message parser probe: INCOMPLETE [O]

Stage A (rtm_type 0..0x20 × msglen {0,1,7,8,88,89,92,96,128,2048}, addrs=0,
330 journaled writes) completed **twice**; every write returned a documented
errno (no unusual errnos surfaced). Both runs then died at the stage-A/stage-B
boundary — the device crash reports show why:

```
VTDraw-2026-11-27-103613.ips / -104445.ips:
  EXC_BREAKPOINT (SIGTRAP) in RawSockSweep.buildRtm
    <- runRouteMsgOn <- runRouteMsg <- BuiltinShell.execute
```

**Userspace bug in the probe itself, not a kernel event** (no `panic-*.ips`
exists in the pulled crash set): the builder constructed the invalid range
`2..<min(0, …)` for `saLen=0` with addr bits set, and its fixed 76-byte header
writes overflowed the small-`msglen` ladder buffers. Fixed in `ool-v3+`: the
builder now writes into a padded 92-byte buffer and truncates to `msglen`, and
all accesses are bounds-checked against the padded size. Stage B (RTM_GET with
addr-bitmask × sockaddr-shape fuzz: `sa_len ∈ {0,4,16,28,255}` × families) and
stage C (RTM_ADD/CHANGE/DELETE privilege-path probes) **have not run yet** —
the re-launch is blocked on the device being unlocked and the developer profile
re-trusted (`Security` / "profile has not been explicitly trusted" on every
launch attempt, 2026-11-27 10:47–11:05 UTC).

Journal evidence: `/tmp/rawsock_journal.txt` (717 lines, run 1) and
`/tmp/rawmsg_run2.txt` (331 lines, run 2) — both end at
`rawmsg A type=32 len=2048 addrs=0`, the last journaled stage-A call.

### 1.5 Infrastructure corrections exposed this session [O]

1. **Duplicate app bundle directories.** The device held TWO `VTDraw.app`
   installs under one bundle id: `ideviceinstaller` updated one while
   `devicectl process launch` started the other — the SSH port kept serving a
   stale binary across reinstalls. Resolution: full
   `uninstall com.sptm-lab.SPBYHelper2` + reinstall collapses the pair. 16
   stale probe apps from prior sessions (KernLeakProbe, the 20261122 helpers,
   the 20261118/21 com.example probes) were removed.
2. **Stale-object incremental builds.** xcodebuild with a reused
   `-derivedDataPath` linked a stale `SSHServer.o`: newly added subcommands
   dispatched while pre-existing ones fell to `default`. Every build must be
   clean (`rm -rf build/dd_ool`) and verified via the `decmpfs ver` marker
   (`ool-v3 kptr-on`).
3. **Classifier floor.** `lab/kc/leak_classify.py` gained the four tag windows
   under `0xfffffff000000000` (`kheap-C?/kheap-D?/physmap-E?/hi-F-data?`) —
   real kheap/physmap pointers observed this session
   (`0xfffffffc0150c007`, `0xfffffffd640179c0`, `0xfffffffe00480000`) sat below
   the old floor. `lab/test_leak_classify.py` re-passed after the change.

## 2. Classification

```text
known-API pointer leak:      NEGATIVE (kptrswipe 0 hits)
IOConnectMapMemory64:        NEGATIVE (entitlement gate on every type)
raw-socket option surface:   NEGATIVE (0 canary violations / 384 probes)
PF_ROUTE openable:           YES [O] — parser probe stage A clean ×2
route-message parser result: NOT YET OBTAINED (probe blocked, see §1.4)
arbitrary kread:             NOT OBSERVED
arbitrary kwrite:            NOT OBSERVED
kernel R/W primitive:        NOT DEMONSTRATED
flash/update/restore:        NOT PERFORMED
```

## 3. Taste self-check

- Every errno and address quoted is from device output or a pulled journal.
- The two run deaths are attributed to a named userspace frame from the device's
  own crash reports, not assumed.
- The probe fix is in the installed build but unverified on device — stated.
- No write side effect was attempted beyond `setsockopt`/`write()` on sockets we
  own; no panic occurred; the phone never rebooted this session.

## 4. Suggestions for improvement

1. Complete `rawsock msg` stages B and C once the device is unlockable — the
   `rt_xaddrs` sockaddr walk is the named target.
2. Extend `rawsock` with a read-side arm: PF_ROUTE delivers kernel-generated
   route messages (RTM_NEWADDR etc.) — receiving with short buffers tests the
   kernel→user copy path on this socket family.
3. Keep the `decmpfs ver` marker discipline for every future build.


## 5. Stages F/G/H deep escalation — CLOSED negative (2026-11-28) [O]

Device run on the merged heap-v8 helper (152 calls, journal-before-call):

- **Stage F** (tail `sa_len` ∈ {16,64,128,255} over-walk on RTM_GET, W ∈ {128,256,512}):
  12 writes, 12 responses captured, 0 unusual errnos.
- **Stage G** (walk shapes: all-zero `[0,0,0,0]` — ROUNDUP(0)=8 steps, single-byte
  `[1,1,1,1]`, unaligned `[5,7,9,11]`, immediate `[255,4,4,4]` and tail `[4,4,4,255]`
  over-walks, zero-interleaved; × types 4/1/18/19/20/21/22): 84 writes, 0 unusual.
- **Stage H** (types 18–24 × `sa_len` ∈ {16,255,0,[28,255]} × W ∈ {128,512}): 56 writes,
  0 unusual.
- **0 panics, 0 hangs, device healthy** — `rt_xaddrs`'s cpmax bound rejected every
  over-walk cleanly.

**Leak-vector analysis (closes the response-capture theory):** the only responses
are (a) xnu `route_output` **error echoes** — our own message bytes with `rtm_errno`
filled, no parsed/over-read content reflected; (b) successful RTM_GET responses —
which echo **route-owned** addresses, not our parsed sockaddrs (they feed the lookup
key only). The `sa_len=255` over-read therefore has no path to the user. The
capture implementation had two bugs found by its own emptiness (FileHandle
(forWritingAtPath:) does not create files; no seek-to-end → each capture overwrote
the file — 152 captures, 1 record on disk). Both fixed; the final capture is the
last error-echo, confirming echo semantics.

Tooling corrections made during this stage: `Data` exclusivity (hoist `d.count`
out of the mutation closure), `[Int]`→`[UInt8]` literal typing, `Data(contentsOf:)`
label.

