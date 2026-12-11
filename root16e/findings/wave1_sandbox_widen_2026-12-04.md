<!--
[INPUT]: the device-verified CoreMedia bytestream escape receipts
         (results/sandbox_escape_16e_2026-12-03.md,
          root16e/findings/coremedia_into_erosion_2026-12-03.md,
          results/coremedia_fdleak_2026-10-29.txt); the device IOKit openable
         list (root16e/findings/data/dev_svcscan_all.txt); the reachable-service
         map and ping surface (results/mediaplaybackd_ping_surface_2026-11-08.md);
         and the mediaplaybackd Mach-O + LaunchDaemon plist extracted host-only
         from the nearest obtainable OS image
         (.analysis/27.2.1_24B156/ipsw/iPhone14,6_27.2.1_24B156_Restore.ipsw).
[OUTPUT]: mediaplaybackd's sandbox profile name, complete entitlement set,
          vended Mach services, filesystem allow set, and IOKit user-client
          allow set; the incremental privilege the escape grants over a
          fully-sandboxed app; a negative on ASLR/kernel-address disclosure;
          and the table of newly-reachable primitives that could seed a kernel
          bug. Raw artifacts saved under findings/data/.
[POS]: per-lead write-up under root16e/, extending lead 14 (sandbox escape) of
       ../leads.md. It widens reach but does not change the kernel-R/W verdict
       in ../README.md: the primitive remains a read-only sandbox-boundary
       crossing.
-->

# mediaplaybackd sandbox widening — what the bytestream escape can reach

Target (fixed): iPhone 16e / `iPhone17,5` / `t8140` / arm64e / iOS 26.4.1 /
build `23E254`, UDID `<DEVICE_UDID_16E>`.
Evidence classes: **[O]** observed on this device/build; **[I]** inferred from a
named host artifact; **[U]** unverified.

**Build-attribution caveat.** The target build `23E254` is not signed and no
image is obtainable, so its `/usr/libexec/mediaplaybackd` and LaunchDaemon plist
cannot be extracted. The daemon material below is extracted host-only from the
nearest obtainable image, **iOS 27.2.1 / `24B156` / `iPhone14,6`**, and is applied
to `23E254` as **[I]** (structurally identical CoreMedia daemon and sandbox
family; not the target build). The device-observed reach **[O]** is from the
`23E254` receipts. No new device command was run for this wave.


---

## 0. Verdict

The escape borrows **`mediaplaybackd`'s sandbox profile**, not its uid: both sides
run as `uid 501` (`mobile`). The profile is named **`temporary-sandbox`** and is
selected by the entitlement `com.apple.private.sandbox.profile:embedded`. The
daemon ships **no** `__TEXT,__sandbox` blob, so the effective allowance set is the
base `temporary-sandbox` profile (a kernel-resident named profile) **augmented by
the `com.apple.security.exception.*` entitlements**.

Three things the daemon has that a fully-sandboxed app does not, and which the
escape therefore lays in front of:

1. **TCC-forced read** of Photos and MediaLibrary (`com.apple.private.tcc.allow`),
   which is why `Media/iTunes_Control/**` reads through the escape. **[O]**
2. A **home-relative read-write** set that includes `/Library/ProVideoStorage/`.
   **[I]**
3. A **wide IOKit user-client allow set (18 classes)** and a **~65-service
   mach-lookup allow set**, including kernel drivers the app cannot open —
   `AppleAVDUserClient`, `AppleAVE2UserClient`, `AppleProResUserClient`,
   `AppleD5500UserClient`, `AppleVXD393UserClient`, `IOMobileFramebufferUserClient`,
   `AUC/AUCUserClient`, `AppleSRSDriverUserClient`, `IOGPUDeviceUserClient`,
   `RootDomainUserClient`, `H11ANEInDirectPathClient`,
   `AppleVideoToolboxParavirtualizationUserClient`. **[I]**

The escape itself is **descriptor-vending only** (read/enumerate/existence), so it
grants privilege **1** and the read half of **2** — nothing else. Privilege **3**
is reachable only if *code* runs inside the daemon or one of its peer media
daemons; the escape gives no such execution. Very explicit: **item 3 is a reach
fact, not a primitive the escape hands over.**

**Negative:** no file in the daemon's readable set reveals ASLR or kernel
addresses (see §5). The escape widens **content** reach, not address reach.

---

## 1. Sandbox profile and entitlements `[I — 24B156 image]`

Source: `codesign -d --entitlements :- /usr/libexec/mediaplaybackd` on the
extracted `24B156` Mach-O. Saved raw to
`findings/data/mediaplaybackd_entitlements_24B156.plist` (10,219 B, lints OK).

### 1.1 Profile

| item | value |
| ---- | ----- |
| sandbox profile | `com.apple.private.sandbox.profile:embedded` = **`temporary-sandbox`** |
| embedded Mach-O section | **none** (`__TEXT` sections: `__text __auth_stubs __const __cstring __oslogstring __info_plist __unwind_info`; `__TEXT` slack is 99.94% zero) |
| where `temporary-sandbox` is defined | kernel-resident named profile — its name string is present in `kernel-24B156.decompressed`, alongside sibling `temporary-sandbox-warning`; the daemon does not ship a `.sb` and `/System/Library/Sandbox/Profiles/` on the image holds only `com.apple.doorsd.sb` |
| daemon uid | `UserName = mobile` in the LaunchDaemon plist (matches the escape's observed `uid=501` **[O]**) |

Consequence: the base profile is fixed by the OS; the **operative** widening is
carried by the `com.apple.security.exception.*` entitlements below.

### 1.2 Complete entitlement set (75 keys)

Full raw copy: `findings/data/mediaplaybackd_entitlements_24B156.plist`. The
sandbox-relevant keys:

**Filesystem (read-write):**
```
com.apple.security.exception.files.home-relative-path.read-write:
  /Library/ProVideoStorage/
  /Library/Caches/com.apple.mediaplaybackd/
  /Library/HTTPStorages/com.apple.mediaplaybackd/
com.apple.security.ts.tmpdir                    = com.apple.mediaplaybackd
```

**Filesystem / privacy:**
```
com.apple.private.tcc.allow                     = [kTCCServicePhotos, kTCCServiceMediaLibrary]
com.apple.private.tcc.manager.check-by-audit-token = [kTCCServicePhotos, kTCCServiceMediaLibrary]
com.apple.medialibrary.media-access             = true
com.apple.private.MobileContainerManager.userManagedAssets = true
com.apple.private.MobileGestalt.AllowedProtectedKeys = [UniqueDeviceID]
com.apple.private.memory.ownership_transfer     = true
com.apple.private.CacheDelete                   = [CLIENT_ENTITLEMENT, PURGEABLE_ENTITLEMENT]
```

**IOKit user clients** (`com.apple.security.exception.iokit-user-client-class`, 18):
```
RootDomainUserClient              IOMobileFramebufferUserClient   AppleAVDUserClient
AUCUserClient                     AUC                             AppleAVE2UserClient
AppleAVEUserClient                AppleProResUserClient           AppleD5500UserClient
IOSurfaceRootUserClient           IOSurfaceAcceleratorClient      AppleSRSDriverUserClient
AGXDeviceUserClient               AppleVXD393UserClient           AppleJPEGDriverUserClient
AppleVideoToolboxParavirtualizationUserClient
IOGPUDeviceUserClient             H11ANEInDirectPathClient
```

**Mach lookup** (`com.apple.security.exception.mach-lookup.global-name`, 65):
the full CoreMedia media stack (`mediaparserd.*` ×11, `videocodecd.*` ×3,
`samplebufferconsumer.xpc`), the AirPlay/endpoint stack (`endpoint*.xpc`,
`airplay.endpoint.xpc`, `bufferedairplayglobalroutingregistry.xpc`,
`nerotransportconnectionxpc`), audio (`AudioSession`, `AudioQueueServer`,
`AudioUnitServer`, `AUHostingService.arm64e`, `AudioComponentRegistrar`), and
private/system services (`com.apple.lskdd[.xpc]`, `com.apple.fairplayd.versioned`,
`com.apple.powerlog.plxpclogger.xpc`, `com.apple.photos.service`,
`com.apple.ve.cvcalibrationd.xpc`, `com.apple.cache_delete`, `PurpleSystemEventPort`,
`com.apple.timesync.*` ×3, `com.apple.wifi.manager`,
`com.apple.private.corewifi.mobilewifi-xpc`, `com.apple.rtcreportingd`,
`com.apple.identityservicesd.embedded.auth`, `com.apple.backboardd.virtualframebuffer`, …).

**Other capability keys of note:**
```
com.apple.developer.hardened-process / .hardened-heap = true
com.apple.security.network.client        = true
com.apple.videotoolbox.{decode,encode}-in-process = true
com.apple.videotoolbox.hardwarevideodecoder = true
com.apple.videotoolbox.leghorn           = true
com.apple.private.FairPlayIOKitUserClient.access = true
fairplay-client = 883412483   lskdd-client = 898061433
FairPlay-Classic-Client = true
keychain-access-groups = [com.apple.airplay, com.apple.cfnetwork]
com.apple.private.ids.messaging = [com.apple.private.alloy.fignero]
com.apple.rtcreportingd / com.apple.power.notifications / com.apple.private.proreshw
com.apple.private.corewifi / com.apple.wifi.manager-access / com.apple.wirelessinsightsd.manager-access
com.apple.private.network.socket-delegate / com.apple.private.cfnetwork.har-capture-delegation
com.apple.private.ids.link-preferences / .self-session / .urgent-priority
com.apple.security.exception.process-info = true
com.apple.private.mediaAccessibility.customBundle = true
com.apple.private.ids… (fig nero transport)   com.apple.translation.can-override-client-pid
com.apple.trial.client = [311, 312, 313]   com.apple.telephonyutilities.callservicesd = [modify-activity-session-airplay, access-calls]
com.apple.tap… (TapToRadarKit) / diagnosticpipeline.request / tailspin.dump-output
com.apple.coreaudio.{allow-amr,allow-vorbis,private.ProcessingTap,register-internal-aus}
com.apple.security.script-restrictions / com.apple.security.ts.play-audio / .springboard-services
```

---

## 2. Mach services vended by the daemon `[I — LaunchDaemon plist]`

Source: `findings/data/mediaplaybackd_LaunchDaemon_24B156.plist`
(`Label com.apple.mediaplaybackd`, `ProcessType Interactive`, `UserName mobile`).
The daemon vends **30 MachServices** (29 unconditional, `neroid` feature-flagged):

```
.asset .assetcacheinspector .assetdownloader .assetimagegenerator
.audioprocessingtap .bytestream .controlcommands .coremediatestfoundation
.cpe .cpeprotector .customurlloader .figcontentkeyboss .figcontentkeysession
.figcpecryptor .figmetriceventtimeline .formatreader .mutablecomposition
.mutablemovie .player .remaker .samplebufferaudiorenderer
.samplebufferrendersynchronizer .samplegenerator .sandboxserver
.videocompositor .videoqueue .videotarget .visualcontext .samplebufferprovider
(.neroid)
```

**Reachable from uid 501 [O]:** `bytestream.xpc` is confirmed reachable and
vends descriptors (`results/coremedia_fdleak_2026-10-29.txt`: `reachable 1/7`,
with `formatreader.xpc` on the *mediaparserd* side refused). Independently, the
repo ping surface reached six mediaplaybackd services from uid 501 —
`asset, formatreader, videocompositor, videotarget, samplegenerator, player`
(`results/mediaplaybackd_ping_surface_2026-11-08.md`) — i.e. the media XPC
surface is broader than the bytestream hole alone. The remaining 23 services are
**[U]** one-by-one. The plist also declares
`com.apple.coremedia.mediaplaybackd.sandboxserver.xpc`, a service specifically for
issuing sandbox extensions **[I]**.

---

## 3. Places the sandbox allows read and write `[I — entitlements; O — reach]`

The daemon's home is `/private/var/mobile` (`UserName mobile`,
`__set_user_dir_suffix("com.apple.mediaplaybackd")`).

| location | read | write | source |
| -------- | ---- | ----- | ------ |
| `/private/var/mobile/Library/ProVideoStorage/` | yes | **yes** | `files.home-relative-path.read-write` |
| `/private/var/mobile/Library/Caches/com.apple.mediaplaybackd/` | yes | **yes** | same |
| `/private/var/mobile/Library/HTTPStorages/com.apple.mediaplaybackd/` | yes | **yes** | same |
| `/private/var/mobile/tmp/com.apple.mediaplaybackd/` | yes | **yes** | `ts.tmpdir` + `MallocStackLoggingDirectory` |
| `/private/var/mobile/Media/**` (Photos/MediaLibrary) | yes | (no write arm) | `tcc.allow` + `medialibrary.media-access`; **[O]** `Media/iTunes_Control/iTunes/**` read + 12–17 entries enumerated through the escape |
| `com.apple.coremedia`, `.bag`, `.bag.airplay`, `.bag.crabs`, `com.apple.celestial` prefs | yes | **yes** | `shared-preference.read-write` |
| coreaudio/corevideo/airplay/mediaaccessibility/coreanimation/avfoundation prefs | yes | no | `shared-preference.read-only` |
| `/private/var/Keychains/keychain-2.db` (groups airplay, cfnetwork) | (group-scoped) | no | `keychain-access-groups` |
| `/private/var/mobile/Library/TCC/TCC.db` | **no** | no | **[O]** `-12203` |
| `/private/var/mobile/Media/DCIM` | **no** | no | **[O]** `-12203` (profile ceiling despite Photos TCC) |
| `/var/containers/Shared/SystemGroup/…configurationprofiles…` | **no** | no | **[O]** `-12203` |

The write-capable places that the app cannot itself write: the three
`home-relative` read-write directories and the shared-preference read-write set.
The escape reaches **none** of them for writing (descriptor vending only, and the
`Curl` write arm is refused `-12878` on `24A446`,
`results/coremedia_fdleak_write_recheck_2026-11-08.md`; not re-run here).

---

## 4. Incremental IOKit privilege vs the app `[I vs O]`

The app's device-measured openable set (`dev_svcscan_all.txt`, 18 classes) and the
daemon's entitlement allow set (18 classes) barely overlap — the daemon reaches a
set of **kernel driver user clients the app cannot open**:

| daemon iokit class | app-openable? | kernel surface |
| ------------------ | ------------- | -------------- |
| `AppleAVDUserClient` | **no** | AVFoundation decode (AppleAVD) — the in-kernel video decoder |
| `AppleAVE2UserClient`, `AppleAVEUserClient` | **no** | AVE2 encoder |
| `AppleProResUserClient` | **no** | ProRes codec |
| `AppleD5500UserClient` | **no** | display/codec DCP path |
| `AppleVXD393UserClient` | **no** | video decode accelerator |
| `AppleSRSDriverUserClient` | **no** | secure render / SRS |
| `IOGPUDeviceUserClient` | **no** | IOGPU family |
| `RootDomainUserClient` | **no** | `IOPMrootDomain` (power mgmt) |
| `H11ANEInDirectPathClient` | **no** | ANE direct path (H11ANEIn family) |
| `AppleVideoToolboxParavirtualizationUserClient` | **no** | VT paravirtualization |
| `IOMobileFramebufferUserClient` | **no** | display framebuffer |
| `AUC` / `AUCUserClient` | **no** | AppleAUC codec |
| `IOSurfaceRootUserClient`, `IOSurfaceAcceleratorClient`, `AGXDeviceUserClient`, `AppleJPEGDriverUserClient` | partial (app opens `IOSurfaceRoot` type 0, `AGXAcceleratorG17P` type 1, `AppleJPEGDriver` 0–7, `AppleM2ScalerCSCDriver` 0–7) | overlap on IOSurface/AGX/JPEG only |

This is the widest single increment: the daemon may open ~10 kernel user clients
the app is denied. **But the escape does not let the app open them** — it only
vends file descriptors. Reaching them needs a bug in a media service that runs in
the daemon's process (or in `videocodecd`/`mediaparserd`, which the daemon
mach-looks-up **[I]**).

---

## 5. ASLR / kernel-address disclosure — negative `[I]`

No file in the daemon's readable set is a kernel- or ASLR-address disclosure:

- The read-write set is three of its **own** caches plus `/Library/ProVideoStorage/`
  — media scratch data, not build/kernel metadata.
- The TCC-forced read set is **Photos + MediaLibrary content** (media DBs, media
  files). Media files carry no kernel pointers.
- The daemon is **not** granted CrashReporter, `/private/var/db/**`, `sysdiagnose`,
  or kernel `.ips` read; the device receipts show TCC, keychain, DCIM and
  ConfigurationProfiles all denied through the escape **[O]**.
- `com.apple.private.MobileGestalt.AllowedProtectedKeys = [UniqueDeviceID]` yields a
  device identifier, not an address.

Therefore the escape's incremental privilege is **content disclosure of the media
library**, not an address-leak channel. This closes the "read a file that reveals
kernel addresses" hypothesis for `mediaplaybackd`.

---

## 6. Table — newly-reachable primitives/services that could seed a kernel bug

Ranks are for "could seed a kernel memory bug if code or a parser path
materialises in that process"; none is an app-callable kernel read/write today.

| # | primitive / surface | provenance | app-callable now? | kernel-bug value | status |
| - | ------------------- | ---------- | ----------------- | ---------------- | ------ |
| W1 | `AppleAVDUserClient` (in-kernel video decoder) | daemon entitlement **[I]** | no (daemon-only open) | high — decoder input is attacker media via `videocompositor/formatreader/player` XPC (reachable **[O]**) | reach fact |
| W2 | `AppleAVE2UserClient` / `AppleAVEUserClient` | `[I]` | no | high — encoder (`HEVC`/AVE2) is a known bug family | reach fact |
| W3 | `AppleProResUserClient`, `AppleVXD393UserClient`, `AppleD5500UserClient`, `AppleSRSDriverUserClient` | `[I]` | no | medium–high codec/display parsers | reach fact |
| W4 | `IOGPUDeviceUserClient`, `AGXDeviceUserClient` | `[I]` (AGX also app-openable type 1 **[O]**) | partial | high — IOGPU/AGX already the lead-2/lead-12 family | reach fact |
| W5 | `H11ANEInDirectPathClient` | `[I]` | no | medium — ANE direct path | reach fact |
| W6 | `RootDomainUserClient`, `IOMobileFramebufferUserClient`, `AUC/AUCUserClient`, `AppleVideoToolboxParavirtualizationUserClient`, `AppleJPEGDriverUserClient`, `IOSurfaceAcceleratorClient` | `[I]` | partial | medium — power/display/audio/VT/JPEG/scaler | reach fact |
| W7 | media XPC services `formatreader / videocompositor / videotarget / samplegenerator / player / asset` | LaunchDaemon plist **[I]** + ping **[O]** | **yes (reachable from uid 501)** | medium — attacker-typed Fig objects drive parsers in the daemon; the ping envelope already returns `ErrorReturn=0` | reachable, untyped-input only |
| W8 | `mediaplaybackd.sandboxserver.xpc` | plist **[I]** | **[U]** | medium — a service whose purpose is issuing sandbox extensions; worth one delivery probe | unprobed |
| W9 | media-library READ (Photos + MediaLibrary TCC) | **[O]** | yes (via the escape) | zero for kernel R/W — content disclosure only | pinned read |
| W10 | home-relative READ-WRITE dirs (`ProVideoStorage`, own caches, own tmp) | `[I]` | no write via escape | low — only if a daemon parser writes to an input-derived cache path | reach fact |

**Highest-value next hop:** W1/W2/W7 together — the app can already deliver typed
media to `mediaplaybackd`'s `videocompositor`/`formatreader`/`player` services
**[O, ping]**, and that process is the one that opens `AppleAVDUserClient` /
`AppleAVE2UserClient` **[I]**. That is the only route in this table from an
app-reachable entry to an in-kernel driver the app itself cannot open. It requires
the app to speak the typed Fig pixel-buffer / memory-recipient protocol (the
generic `xpcsend` cannot construct those objects — `results/mediaplaybackd_ping_surface_2026-11-08.md`).

---

## 7. What this is not, and what is unresolved

- Not a kernel read/write primitive and not code execution. The escape is
  descriptor-vending (read/enumerate/existence) **[O]**; §6 items W1–W6 are
  privileges of the daemon **identity**, reachable only with execution in that
  process.
- Not a write primitive: `FileOpenOptions` write arms are refused (`-12878`) and
  were not re-run on `23E254`.
- **`temporary-sandbox` profile body not decoded.** It is a kernel-resident named
  profile; its compiled `sbpl` was not extracted. The §3 allow set is derived from
  entitlements plus device observation, not from the profile bytecode. Decoding it
  (from `Sandbox.kext`/`kernel-24B156.decompressed`) is the open item that would
  turn §3 from `[I]` to a byte-exact rule list.
- **23E254 vs 24B156 drift.** All §1/§2/§4 entitlement and plist facts are from the
  `24B156` image. A profile/entitlement delta between `26.4.1` and `27.2.1` is
  possible and unmeasured; the `24B156` daemon is the **post-fix** (27.2) build.

## 8. Reproduce (host-only)

```sh
# daemon + plist + entitlements from the local image
ipsw extract --files --pattern '.*mediaplaybackd.*' \
  -o /tmp/mpd_extract .analysis/27.2.1_24B156/ipsw/iPhone14,6_27.2.1_24B156_Restore.ipsw
codesign -d --entitlements :- /tmp/mpd_extract/*/usr/libexec/mediaplaybackd
plutil -p /tmp/mpd_extract/*/System/Library/LaunchDaemons/com.apple.mediaplaybackd.plist
# the profile name is kernel-resident:
strings -a .analysis/27.2.1_24B156/kernel-24B156.decompressed | grep temporary-sandbox
```

Saved artifacts: `findings/data/mediaplaybackd_entitlements_24B156.plist`,
`findings/data/mediaplaybackd_LaunchDaemon_24B156.plist`.

