# iPhone 16e sandbox-escape campaign — 23E254

Target (fixed): **iPhone 16e / `iPhone17,5` / `t8140` / arm64e /
iOS 26.4.1 / build 23E254**. Channel: SPBY Helper built-in shell over
`iproxy 2224` (`python3 lab/spby_remote.py --host 127.0.0.1 run "<cmd>"`),
uid 501, app container. Non-destructive; no reboot/flash/restore.

Evidence classes: **[O]** observed on this device/build; **[I]** inferred;
**[U]** unverified. Build-specific input: `results/` receipts are for
`device` + `build` where stated; anything from 24A446/iPhone14,6 is reused only
as method, never as a 23E254 result.

Tool added this session: `JBApp/SandboxProbes.swift`, exposed as `sbmcm`
(class-13 part-domain traversal, class-7 part-directory symlink, `wqclean`
restore) and `sbmlist` (fsgetpath enumeration). One dispatch line added to
`JBApp/SSHServer.swift`. Build: `bash lab/sbx_build.sh` (drops the
`com.apple.ane.iokit-user-access` entitlement a Development profile cannot
carry; adds `group.com.sptm-lab.sbx` for the class-7 route).

---

## 1. Candidate list (static verdict for 23E254)

| id | subsystem | trigger | source | static verdict for 23E254 |
| -- | --------- | ------- | ------ | ------------------------- |
| CM-FD | CoreMedia bytestream XPC (CVE-2026-112706) | `com.apple.coremedia.mediaplaybackd.bytestream.xpc` opens an absolute path with the daemon's credentials and vends the fd | `results/coremedia_fdleak_2026-10-29.txt`; public fix 27.2 | **live** — the daemon vends read-only descriptors (read/enumerate/existence) |
| WQ-C7 | MCM `containermanagerd` (worse_query Strategy 2) | class-7 App Group, part 3, symlink `<group>/Library/Caches` → target, empty `partDomain`, flags `0x8100000000` | forcequitOS/worse_query; wqfiles.wiki | **live range 26.0–26.7.2**; needs a signed App Group (obtainable here) |
| WQ-C13 | MCM `containermanagerd_system` (bad_query Strategy 1/3) | class-13 SystemGroup, part 3, `partDomain = "..×(n)" + target` | forcequitOS/bad_query; wqfiles.wiki Strategy 1/3 | class-13 traversal returns the path but issues **no token** without the system entitlement (Strategy 3) |
| CM-FDW | CoreMedia write arm | same service, create/`O_RDWR` options | `results/coremedia_fdleak_write_recheck_2026-11-08.md` | **closed** on 24A446; re-check pending here |
| C-65363 | app sandbox breakout, fixed 26.7.2 | not localised | public advisory range | in range, trigger unknown — deprioritised |
| C-86876 | CoreMedia OOB write (sandbox circumvention), fixed 26.7 | decode path | public advisory | in range — deprioritised behind CM-FD |

---

## 2. Candidates exercised (exact command + raw result + interpretation)

### 2.1 CM-FD — CONFIRMED READ / ENUMERATE ESCAPE on 23E254 [O]

```
$ python3 lab/spby_remote.py --host 127.0.0.1 run \
    "fdleak /private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb"

CMFdLeak — CoreMedia bytestream XPC descriptor vending
target : /private/var/mobile/Media/iTunes_Control/iTunes/MediaLibrary.sqlitedb
CONTROL: our own open() DENIED errno=1 (Operation not permitted)
handshake: ... established=true
vend: ok=true fd=18
  fstat: size=4096 uid=501 isDir=false
  pread(64B): 53514c69746520666f726d6174203300...  ascii: SQLite format 3...
  drained 4096/4096 B (complete) sha256=a209ba85773882b79b8147779c406fbb67a12dcb723ba7c4ea7ca3168e651cc8
```

Directory version (`.../iTunes_Control/iTunes`) enumerated 12 entries via
`fdopendir` (`MediaLibrary.sqlitedb`, `iTunesPrefs.plist`, `iTunesCDB`, …), all
under a path our own `open()` refuses.

Interpretation [O]: **the app reads and enumerates files outside its container**
that the daemon `mediaplaybackd` can open, on 23E254. This is the
CVE-2026-112706 primitive re-verified on this exact build; it is
read/enumerate/existence-only. Limits observed [O]: `/private/var/mobile/Library/TCC/TCC.db`,
`/private/var/Keychains/keychain-2.db`, `/private/var/mobile/Media/DCIM`
returned `exists, access denied (-12203)` — the daemon's own sandbox is the
ceiling, so those are **not** reachable.

### 2.2 WQ-C13 — class-13 traversal issues NO token [O]

```
$ ... run "sbmcm probe"
sbmcm: uid=501 resolved(pd=true)
  path=/private/var/mobile/Containers/Data/Application
  CONTROL open(path)=DENIED errno=1
  probe depth=5 handle=-1 code=-5 query-rejected(no-result)
  probe depth=6 handle=-1 code=-5 query-rejected(no-result)
  probe depth=7 handle=-1 code=-5 query-rejected(no-result)
  probe depth=8 handle=-1 code=-4 copy-token-nil
  probe depth=9 handle=-1 code=-4 copy-token-nil
  ... depth 10..12 code=-4 copy-token-nil
```

Interpretation [O]: at depth ≥8 the traversal reaches `/` and
`containermanagerd_system` returns a result object, but
`container_copy_sandbox_token` yields nil — i.e. a container path is returned
with **no** extension. This is exactly wqfiles.wiki **Strategy 3**: "returns the
container path on some builds, but issues no sandbox token unless the caller
already holds the system entitlement." **Not a working escape on 23E254.**

### 2.3 WQ-C7 — App Group obtained; class-7 query state [O, partial]

Reachable services confirmed first (see §4): both `com.apple.containermanagerd`
and `com.apple.containermanagerd.system` look up from this sandbox [O].

The build carries `com.apple.security.application-groups =
["group.com.sptm-lab.sbx"]`; `FileManager.containerURL(...)` resolves:

```
$ ... run "sbmcm wq /private/var/mobile/Library"
  groupRoot=/private/var/mobile/Containers/Shared/AppGroup/9FE4BC9D-C2A6-4110-AFEB-C0F884C1B70E
  CONTROL open(target)=DENIED errno=1
  symlink installed
  query rejected (no result)          # target is not an MCM container
```

Interpretation [O/I]: the App Group is provisioned and the part directory is
writable/renameable, so the Strategy-2 precondition holds. A non-container
target is rejected (expected). Against a **container** target
(`/private/var/mobile/Containers/Data/Application/1ACCF262-…`) the class-7
`container_query_get_single_result` call **blocked** (no reply within 40 s,
thread wedged); because the builtin emits only on return, the hang produced no
output. Retries behaved the same. **Outcome: inconclusive — the query wedges
rather than returning a token or a rejection.**

Residue and cleanup state [O]: the wedged run left
`<group>/Library/Caches` as a **symlink** (the query hangs before the probe's
restore step):

```
$ ... run "ls -l /private/var/mobile/Containers/Shared/AppGroup/9FE4BC9D-…/Library"
lrwxr-xr-x  84 Dec 3 14:33 Caches
drwxr-xr-x  64 Dec 3 14:24 Preferences
```

A build that adds `sbmcm wqclean` (removes the symlink and recreates the
directory) plus a `DispatchSemaphore`-bounded `getResult` compiled and installed
(**BUILD SUCCEEDED**), but it could not be activated: with the device locked,
`devicectl device process launch --terminate-existing` fails with
`CoreDeviceError 4016 … CurrentlyAssertableStates = ( )` on 14 consecutive
retries, so the previously running process (the build without `wqclean`) stays
in memory. **Cleanup is therefore pending and must run after the device is
unlocked and the app relaunches on the new binary.**

```
# after unlock / app relaunch:
python3 lab/spby_remote.py --host 127.0.0.1 run "sbmcm wqclean"
```

### 2.4 fsgetpath enumeration — 224 container UUIDs, no extension [O]

```
$ ... run "sbmlist /var/mobile/Containers/Data/Application 60000"
  found 224 entry(ies) under prefix:
    /var/mobile/Containers/Data/Application/1ACCF262-6512-4560-A98F-ADCC58354F70
    ...
```

Interpretation [O]: an unprivileged sandboxed process recovers every other
app's Data-container UUID via `fsgetpath` and the volume `fsid` from its own
container, with no sandbox extension. Path/metadata disclosure only (contents
still denied), but it is the enumeration half of a worse_query chain.

---

## 3. Allowed read / write surface (uid 501)

Everything below is a live probe on this build. `readfile`/`cat`/`writefile`
go through the app's own sandbox; "outside" means outside the app container.

### 3.1 Filesystem

| location | type | read | write | inside/outside container | expected? | on-device evidence |
| -------- | ---- | ---- | ----- | ------------------------ | --------- | ------------------ |
| `<HOME>/Documents`, `.../Library`, `.../Library/Caches`, `.../tmp` | dir | yes | **yes** | inside | yes | `writefile <path> …` → `writefile: 13 bytes -> …` for all four |
| `/private/var/tmp`, `/tmp`, `/private/var/mobile/tmp`, `/private/var/mobile/Library/Caches` | dir | no | **no (EPERM)** | outside | yes | `writefile …` → `NSCocoaErrorDomain 513 / NSPOSIXErrorDomain Code=1` |
| `/private/etc/hosts` | file | yes | n/a | outside | yes (world-readable config) | `cat` printed the file; `readfile` → `IyMKIw==` |
| `/System/Library/CoreServices/SystemVersion.plist` | file | yes | n/a | outside | yes (read-only system) | `readfile` → plist with `ProductBuildVersion 23E254`, `ProductVersion 26.4.1` |
| `/private/var/db/timezone/localtime` | file | yes | n/a | outside | yes | `readfile` → `VFppZg==` |
| `/private/var/mobile/Library/Preferences/.GlobalPreferences.plist` | file | **yes** | no | outside | **allowance** — dir is not listable but this one file reads | `readfile` → `YnBsaQ==` (binary plist) |
| `/private/var/mobile/Library` | dir | no (list) | no | outside | yes | `ls -l` → `Operation not permitted` |
| `/private/var`, `/private/var/mobile` | dir | no (list) | no | outside | yes | `ls -l` → `Operation not permitted` |
| `/private/var/mobile/Library/TCC/TCC.db` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/Keychains/keychain-2.db` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/mobile/Library/SMS/sms.db` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/mobile/Library/AddressBook/AddressBook.sqlitedb` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/mobile/Library/CallHistoryDB/CallHistory.storedata` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/mobile/Library/Preferences/com.apple.mobilephone.plist` | file | no (EPERM) | no | outside | yes | `cat` → `Operation not permitted` |
| `/private/var/mobile/Media/DCIM` | dir | no (EPERM) | no | outside | yes | `cat`/`fdleak` → `Operation not permitted` |
| `/private/var/mobile/Media/iTunes_Control/iTunes/*` | dir+file | **denied to us, READ via daemon** | no | outside | **boundary leak** (see §2.1) | `fdleak` CONTROL `DENIED errno=1` then `vend ok=true` + fdopendir + 4096 B drained |
| `/private/var/mobile/Containers/Data/Application/*` (224 UUIDs) | dir names | names yes, contents no | no | outside | **allowance** (path disclosure via `fsgetpath`; §2.4) | `sbmlist` → 224 paths |
| `<group>/Library/Caches` (`9FE4BC9D-…`) | dir | yes | **yes** | App Group (declared) | yes (entitlement) | `sbmcm wq` created/removed a symlink there |

### 3.2 Mach services

| behaviour | result | evidence |
| --------- | ------ | -------- |
| bootstrap look-up (root jobs) | **48 of 275 reachable** | `daemons reach` (§4) |
| message accepted by `containermanagerd` / `…d.system` | yes — a query object was returned (class 13), no token | §2.2 |
| message accepted by `mediaplaybackd.bytestream.xpc` | yes — fd vend | §2.1 |
| per-service delivery for the other 46 | **[U]** not exercised one-by-one this session | `xpcsend <SVC> …` |

Notable reachable names beyond the expected app-facing set [O]: `containermanagerd`,
`containermanagerd.system`, `coresymbolicationd`, `pluginkit.pkd`,
`cfprefsd.daemon(.system)`, `amfid` (as `MobileFileIntegrity`), `securityd`,
`runningboardd`, `diagnosticd`, `hangtelemetryd`, `hangtracerd`. `xpcprobe`
showed the ANE services (`appleneuralengine[.private]`, `aned`) answering with
`Connection invalid/interrupted` — resolvable but not delivering.

### 3.3 IOKit user clients

`svcscan` walked 1157 registry nodes / 308 classes; **18 openable** by this app:

| service | open types | read-back / write-shaped ops |
| ------- | ---------- | ---------------------------- |
| `AGXAcceleratorG17P` | 1 | not tested here [U] |
| `AppleCLCD2` | 0–7 | not tested here [U] |
| `AppleJPEGDriver` | 0–7 | not tested here [U] |
| `AppleKeyStore` | 0–7 | Keychain surface; not tested here [U] |
| `AppleM2ScalerCSCDriver` | 0–7 | sel-11 bounded read recorded in `root16e/` (separate lane) |
| `IOSurfaceRoot` | 0 | public IOSurface API |
| `H11ANEIn` | 1,4 | ANE; selectors exercised by the `ane*` commands |
| `H1xANELoadBalancer` | 1 | as above |
| `AppleARMPMUPowerSensor`, `AppleARMPMUTempSensor` | 2 | sensor clients |
| `AHSTemperatureReporter`, `AppleEmbeddedNVMeTemperatureSensor` | 2 | sensor clients |
| `AOPTouchHIDDriver`, `AppleM68Buttons`, `AppleProxHIDEventDriver`, `AppleSPUHIDDriver`, `AppleSPUVD6287`, `IOHIDEventDriver` | 2 | HID clients |

Openability alone is not a leak (these back public APIs). Per-selector
read-back/write classification is **[U]** this session; it is the `probe
-methods` / `selsweep` workstream, not repeated here.

---

## 4. Reachable-service map (`daemons reach`, uid 501) [O]

`622 jobs, 161 root`; `275` root MachServices declared, **48 reachable**:

```
com.apple.FSEvents                 com.apple.FileCoordination
com.apple.GSSCred                  com.apple.MobileFileIntegrity   (amfid)
com.apple.MobileInternetSharing    com.apple.PowerManagement.control
com.apple.ProgressReporting        com.apple.SystemConfiguration.DNSConfiguration
com.apple.SystemConfiguration.NetworkInformation
com.apple.SystemConfiguration.configd
com.apple.SystemConfiguration.helper
com.apple.businessservicesd        com.apple.cfprefsd.daemon
com.apple.cfprefsd.daemon.system   com.apple.containermanagerd
com.apple.containermanagerd.system com.apple.coresymbolicationd
com.apple.developer.wifi-infrastructure.WiFiNetworkSharingExtension
com.apple.diagnosticd              com.apple.dt.automationmode.reader
com.apple.gpumemd.source           com.apple.hangtelemetryd
com.apple.hangtracerd              com.apple.iokit.powerdxpc
com.apple.locationd.registration   com.apple.locationd.spi
com.apple.locationd.synchronous    com.apple.mobileasset.autoasset
com.apple.mobileassetd             com.apple.mobileassetd.v2
com.apple.mobilecheckpoint.checkpointd
com.apple.mobilegestalt.xpc        com.apple.nehelper
com.apple.nesessionmanager         com.apple.networking.captivenetworksupport
com.apple.pluginkit.pkd            com.apple.private.corewifi.mobilewifi-xpc
com.apple.revisiond                com.apple.runningboard
com.apple.securityd                com.apple.swiftuitracingsupport.xpc
com.apple.system.libinfo.muser     com.apple.system.notification_center
com.apple.timesync.* (audioclocksyncd ×3)
com.apple.wapi.client              com.apple.wifip2pd
```

Expected for a normal app (sysconfig, notify, cfprefs, location, wifi,
securityd, runningboard). Surprising-but-reaching [O]: `amfid`,
`diagnosticd`, `hangtelemetryd`, `hangtracerd`, `coresymbolicationd`,
`pluginkit.pkd`, both `containermanagerd`s.

## 5. Reachable read/write surface — summary

- **Inside the container**: full read/write (`Documents`, `Library`,
  `Library/Caches`, `tmp`).
- **Outside, POSIX-denied**: every sensitive file tested (TCC, Keychain, SMS,
  AddressBook, CallHistory, phone prefs, DCIM) → `EPERM`.
- **Outside, reachable by design**: `/System`, `/private/etc/hosts`,
  `/private/var/db/timezone/localtime` (world-readable system data).
- **Boundary leaks found**: (a) **Media/iTunes_Control read+enumerate** via the
  CoreMedia daemon (§2.1) — a real escape; (b) `.GlobalPreferences.plist`
  readable though its directory is not (§3.1); (c) 224 container UUIDs via
  `fsgetpath` (§2.4). (b)/(c) are disclosure, not content access.

---

## 6. Next steps and blocked items

Facts vs hypotheses kept separate; nothing above is claimed beyond what was
observed.

1. **CM-FD is proven on 23E254** [O]. Next: enumerate which daemons' sandboxes
   are reachable via the bytestream service (per-service path sets), and re-run
   the write arm (§2.1 CM-FDW) on this build to confirm read-only.
2. **WQ-C7 blocked by a wedged class-7 query** [O]: the App Group and the part
   directory are available, but `container_query_get_single_result` blocks for
   a container target and never returns. A bounded-query build exists and is
   installed but not yet live (device locked). If the token were issued it would
   give read/write across other apps' containers — strictly stronger than
   CM-FD. **Also pending: `sbmcm wqclean`** to remove the `<group>/Library/Caches`
   symlink left by the wedged run (§2.3).
3. **WQ-C13 confirmed non-issuing** [O] on 23E254 (Strategy 3); no further work
   unless a system-group entitlement is acquired.
4. **Signing blocker resolved, launch blocker open**: the Strategy-2 App Group
   (`group.com.sptm-lab.sbx`) now signs and provisions [O]. The remaining
   blocker is device lock: `devicectl` cannot relaunch the app while locked, so
   the newest build is staged but inactive.
5. **Mach delivery** for the other 46 services is **[U]**; `xpcsend` per service
   would complete §3.2's "accepts a message" column.

Raw commands are quoted inline; the helper build is `bash lab/sbx_build.sh`
(DerivedData under `build/sbx/`). Nothing in this campaign has been committed.
