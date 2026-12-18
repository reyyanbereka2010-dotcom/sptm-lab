# 24A446 SystemStatus data-access (domain 4) publisher and entitlement trace

Date: 2026-12-17 (CST)
Scope: CVE-2026-145421 assessment on authorized AiPhone
(iPhone17,5 / T8140, iOS 27.0.1 / 24A446). Read-only static binary,
entitlement, XPC listener, and live-process analysis. No target runtime
modification, injection, bypass, or state-bearing probe was performed.

Evidence tags:
  [O] observed in extracted/pulled bytes, target entitlements, or a recorded
      direct-USB helper receipt (not target systemstatusd runtime behaviour,
      unless explicitly stated)
  [I] inference from static evidence at the named build level
  [U] unverified on the target or unresolved

## 1. Build/source provenance and caveats

- [O] Live target: AiPhone UDID `<DEVICE_UDID_16E>`,
  iPhone17,5 / T8140, iOS 27.0.1 / 24A446. `systemstatusd` was running as
  PID 128 and was pulled read-only via the uid-501 helper to
  `/tmp/systemstatusd_target_24A446`:
  - path:
    `/System/Library/PrivateFrameworks/SystemStatusServer.framework/Support/systemstatusd`
  - size: 74944 bytes
  - sha256: `6851befc2c904970b619d0fc85e869b063e242109a101b0a313a9e1151875c7a`
  - Mach-O thin arm64e, identifier `com.apple.systemstatusd`, adhoc
    signature, CDHash `530da1ad4c599d1e9aa564e0ad0ed99f8587465b`
    (host `codesign -d --verbose=4` on the pulled target bytes).
- [O] Target `systemstatusd` embedded entitlements (pulled signature blob 5):
  `com.apple.private.sandbox.profile:embedded=temporary-sandbox`,
  `com.apple.rootless.critical`,
  `com.apple.runningboard.assertions.systemstatusd`,
  `com.apple.runningboard.process-state`,
  `com.apple.runningboard.terminateprocess`,
  `com.apple.security.exception.process-info`,
  `com.apple.security.exception.shared-preference.read-only=[com.apple.systemstatus]`,
  `com.apple.security.ts.read-any-bundle`, `platform-application`.
  It has neither `com.apple.systemstatus.publisher.domains` nor
  `com.apple.systemstatus.domains`.
- [O] `SystemStatusServer` (`/tmp/sss_24446_sym/SystemStatusServer`, raw sha256
  `026c567d1fb8c5b05150798f7f5e2a439401203aa7a47369a057833138870906`) and
  `SystemStatus` (`/tmp/ss_24446_sym/SystemStatus`, raw sha256
  `a2c68b53a803824732057e6d2ad04d03274c8adc37c92c88423c867ebdbbbac4`)
  are 24A446 build images extracted from the local iPhone14,6 shared cache.
  Addresses in those two dylibs are cache VM addresses for that 24A446
  build image, not T8140-pulled cache addresses. Target T8140 code identity of
  those dylib instructions is therefore build-level [I]. The T8140-pulled
  `systemstatusd` executable main was separately decoded [O].
- [O] Exhaustive entitlement scan of the locally mounted iPhone17,5
  24B156 rootfs (`/Volumes/RaveB24B156.V59OS`) covered 3771 Mach-O files
  (embedded XML signature blob 5, 4 KB to 200 MB). `/tmp/pub_ent_24B156.json`
  is the saved result. 24B156 is a comparison build; exact 24A446 daemon
  coverage is limited to files readable through the live helper sandbox.
- [O] Live 24A446 entitlement checks performed through the helper for
  `/System/Library/...` binaries (`/tmp/target_ent_results.json`):
  - `SpringBoard`: 530 entitlements; publisher domains =
    `[background-activities, status-bar-overrides, status-items, airplay,
    battery, telephony, wifi]`; read domains include `data-access`.
  - `systemstatusd`: 9 entitlements, no SystemStatus domains entitlements.
  - `StatusKitAgent`, `activitysharingd`, `ScreenTimeAgent`: no SystemStatus
    publisher or read domains entitlements.
  - `mediaremoted`: publisher domains =
    `[background-activities, status-items]`, no `data-access`.
  (The helper extractor's local CDHash computation is not used for report
  claims; target hashes/CDHash above are from `codesign` on the pulled bytes.)

## 2. Entitlement-to-domain mapping and external XPC publisher gate

- [O] `_STStatusDomainNameForEntitlementValue` maps 16 entitlement strings to
  domain numbers: `airplay`=0, `background-activities`=1, `battery`=2,
  `calling`=3, `data-access`=4, `focus`=5, `location`=6, `media`=7,
  `playgrounds`=8, `stewie`=9, `telephony`=10, `voice-control`=11, `wifi`=12,
  `status-bar-data-additions`=13, `status-bar-overrides`=14,
  `status-items`=15; unknown values return `-1`.
  `_STEntitledDomainsForEntitlementValue` accepts an `NSString` or `NSArray`,
  maps each string to its domain `NSNumber`, and returns the resulting
  `NSMutableSet`.
- [O] Target `systemstatusd` launchd plist:
  - Label: `com.apple.systemstatusd`
  - `MachServices`: `com.apple.systemstatus`,
    `com.apple.systemstatus.activityattribution`,
    `com.apple.systemstatus.publisher` (conditional on
    `SystemStatus/EmbeddedDaemon`)
  - Receipt: `/tmp/systemstatusd_launchd.plist` (1139 bytes).
- [O] `-[STLocalStatusServer init]` (24A446 `SystemStatusServer`, cache VA
  `0x2adc2da50`) constructs `STStatusDomainXPCClientListener` at ivar `+0x30`
  and `STStatusDomainPublisherXPCClientListener` at `+0x38`, each with
  `initWithServerHandle:` self.
- [O] The publisher XPC listener service string decodes to
  `com.apple.systemstatus.publisher`; the client listener service string
  decodes to `com.apple.systemstatus`.
- [O] External XPC publisher path is entitlement-gated:
  - `-[STStatusDomainPublisherXPCClientListener listener:shouldAcceptNewConnection:]`
    at cache VA `0x2adc3e398` allocates
    `STStatusDomainPublisherXPCClientHandle` and calls
    `initWithXPCConnection:serverHandle:`.
  - `-[STStatusDomainPublisherXPCClientHandle initWithXPCConnection:serverHandle:]`
    at cache VA `0x2adc401a8` calls `valueForEntitlement:` with
    `com.apple.systemstatus.publisher.domains`, passes the result to
    `_STEntitledDomainsForEntitlementValue`, and returns `nil` when the
    resulting domain set is empty.
  - Thus XPC publishing is limited to the mapped domains listed in the
    caller's publisher entitlement.
- [O] On 24B156, 39 executables carry
  `com.apple.systemstatus.publisher.domains`; none lists `data-access`.
  The holders by domain are:
  - `background-activities`: 13 processes, including SpringBoard,
    mediaremoted, locationd, nearbyd, replayd, healthd, several UI services.
  - `media`: 19 processes, including cameracaptured, appleh16camerad,
    audiomxd, corespeechd, replayd, biometrickitd, Diagnostic extensions.
  - `status-items`: 5 processes: SpringBoard, mediaremoted, sharingd,
    CheckerBoard, ClarityBoard.
  - `status-bar-overrides`: SpringBoard and Preferences.
  - `calling`: callservicesd; `focus`: donotdisturbd; `location`: locationd;
    `airplay`/`battery`/`telephony`/`wifi`: SpringBoard; `stewie`: SOSBuddy;
    `voice-control`: CommandAndControl.
  - `data-access`: zero holders.
  Exact per-process list is in `/tmp/pub_ent_24B156.json` (`hits`).
- [O] On 24B156, 17 executables carry `com.apple.systemstatus.domains`
  (read entitlement). Only `SpringBoard`, `ClarityBoard`, and `CheckerBoard`
  include `data-access`; live 24A446 SpringBoard matches this exact split
  (publisher list excludes `data-access`, read list includes it).
- [I] No external XPC process is entitled to publish domain `4`
  (`data-access`); this holds exactly on 24B156 and on the accessible live
  24A446 candidates (SpringBoard, systemstatusd, mediaremoted, StatusKitAgent,
  activitysharingd, ScreenTimeAgent). The target daemons under `/usr` could
  not be read directly; 24B156 coverage is the build-difference basis.
- [U] No `data-access` publisher entitlement holder was found. If one exists
  on 24A446 only, it would have to differ from 24B156 and live outside the
  readable `/System/Library` set; no evidence of such a holder was observed.

## 3. In-process domain-4 publisher in systemstatusd

- [O] Target `systemstatusd` main (`/tmp/sysstatusd_main_annot.txt`, pulled
  arm64e executable VAs) creates `STLocalStatusServer` from GOT slot
  `0x100004430`, configures providers/transformers, obtains
  `internalQueuePublisherServerHandle` at `0x100001754`, constructs
  `STDataAccessStatusDomainDataProviderTransformer` with
  `initWithDataProvider:publisherServerHandle:` at `0x100001774`, and adds it
  as data transformer for domain `6` at `0x1000017e0` and domain `7` at
  `0x1000017f8`.
- [O] Target main also allocates `STDataAccessStatusDomainDataProvider` from
  GOT slot `0x100004410`, stores it at `[x24+0x58]`, and sets its
  `dataChangedHandler` at `0x1000017d8`. No direct
  `registerPublisherClient:forDomain:` call for domain `4` appears in main.
- [O] `-[STLocalStatusServer internalQueuePublisherServerHandle]` (cache VA
  `0x2adc2dec4`) allocates `_STInternalQueueLocalStatusServerWrapper`
  (`0x2ce666dd8`) and calls `initWithServerHandle:` self. This is an
  in-process wrapper, not the XPC server handle.
- [O] `_STInternalQueueLocalStatusServerWrapper` forwards directly to
  `STLocalStatusServer`:
  - `registerPublisherClient:forDomain:fallbackData:` cache VA `0x2adc31160`
    tail-forwards to
    `-[STLocalStatusServer _internalQueue_registerPublisherClient:forDomain:fallbackData:]`
    at `0x2adc2e33c`.
  - The local-server registration method inserts the publisher client into a
    per-domain `NSMutableSet` at `[server+0x18]` keyed by domain `NSNumber`,
    generates the client key, and calls `setFallbackData:forClientKey:domain:`
    on the record from `[server+0x28]`. No entitlement lookup is present.
- [O] `STDataAccessStatusDomainPublisher`:
  - `+statusDomainName` cache VA `0x2030a2a24` is `mov w0, #4; ret`, so its
    domain is `4`.
  - `+emptyData` is at `0x2030d9a08`.
- [O] `-[STStatusDomainPublisher initWithServerHandle:]` cache VA
  `0x2030b40ac` invokes `statusDomainName`, `emptyData`, and then
  `[serverHandle registerPublisherClient:... forDomain:domain fallbackData:...]`
  at `0x2030b413c`. Publisher-client registration therefore occurs
  automatically during publisher initialization, including for domain `4`.
- [O] `-[STStatusDomainPublisher setVolatileData:]` cache VA `0x20309f380`
  calls `_setVolatileData:withChangeContext:completion:` at `0x20309f390`.
  That method checks invalidated, validates change context through
  `_validatedChangeContext:`, copies the data, and calls
  `[serverHandle publishVolatileData:forPublisherClient:domain:withChangeContext:completion:]`
  at `0x20309f484`.
- [O] The internal wrapper's `publishVolatileData:...` (`0x2adc250a8`) reaches
  local-server
  `_internalQueue_publishVolatileData:forPublisherClient:domain:withChangeContext:completion:`
  (`0x2adc2515c`). That method loads the per-domain publisher set from
  `[server+0x18]`, checks `containsObject:` for the publisher client, and on
  membership success loads the record from `[server+0x28]` and calls
  `_internalQueue_publishData:forPublisherClient:domain:inDataChangeRecord:withChangeContext:completion:`
  (`0x2adc24e44`). No entitlement check is present in this path.
- [I] Conclusion: domain `4` (`STDataAccessStatusDomain`) is published by
  `systemstatusd` in-process through
  `_STInternalQueueLocalStatusServerWrapper`. The client is registered
  automatically by `STStatusDomainPublisher initWithServerHandle:` using
  `+statusDomainName = 4`; no `com.apple.systemstatus.publisher.domains`
  entitlement is consulted on this internal path.

## 4. How the domain-4 data is produced

- [O] `STDataAccessStatusDomainDataProviderTransformer` (24A446
  `SystemStatusServer`) has ivars `_dataAccessPublisher` +0x8,
  `_locationData` +0x10, `_mediaData` +0x18, `_dataProvider` +0x20,
  `_publisherServerHandle` +0x28; init at cache VA `0x2adc43bdc`.
- [O] `transformedDataForData:domain:` cache VA `0x2adc28558` only acts on
  domain `6` (location) or `7` (media):
  - copies incoming data into `_locationData` (`+0x10`) for domain `6` or
    `_mediaData` (`+0x18`) for domain `7`;
  - calls `[dataProvider setLocationData:mediaData:]` at `0x2adc285b4`;
  - lazily allocates `STDataAccessStatusDomainPublisher` from GOT slot
    `0x2c80b8dd0` -> `0x2700e0800` if `_dataAccessPublisher` is nil, calls
    `initWithServerHandle:` with `_publisherServerHandle`;
  - calls `setVolatileData:` on the domain-4 publisher with the returned
    data, then returns the original input data to the caller.
- [O] `-[STDataAccessStatusDomainDataProvider setLocationData:mediaData:]`
  cache VA `0x2adc27948` dispatches synchronously onto the provider's
  internal queue `com.apple.systemstatus.data-access.internalqueue` and calls
  `_internalQueue_handleLocationData:mediaData:` at `0x2adc26474`, which
  computes domain-4 data (`_currentData` +0x38).
- [O] `systemstatusd` main registers the transformer for domains `6` and `7`;
  therefore location or media status-data updates processed by
  `systemstatusd` drive the transformer, which updates the provider and
  republishes domain-4 data through the internal wrapper.
- [U] The exact upstream trigger that makes `systemstatusd` process a
  location/media update was not exercised. No ordinary-app reachability,
  XPC message, or UI/camera/mic activation was observed.

## 5. Live target/XPC runtime checks and limits

- [O] Direct USB helper connectivity was present (`iproxy 2224 2224 -u
  <DEVICE_UDID_16E>`, `spby_remote.py` uid 501); live process list
  included `systemstatusd` PID 128, `SpringBoard` PID 15825,
  `mediaremoted` PID 6103, `sharingd` PID 6100, `locationd` PID 79.
- [O] Helper XPC probes from the uid-501 app process:
  - `xpcprobe com.apple.systemstatus com.apple.systemstatus.publisher`
    returned `Connection invalid` for both names.
  - `svclookup com.apple.systemstatus com.apple.systemstatus.publisher
    com.apple.systemstatus.activityattribution` reported bootstrap port
    `0x807`, 3 names tried, `reachable: 0/3`.
- [O] Helper sandbox limitations: `/bin/sh` spawn returns `EPERM`, `/usr`
  daemon binaries under `/System/Cryptexes/OS` are not readable, and no
  task port/root/kernel R/W is available (`tryroot 15825` returned
  `task_for_pid(...) kr=0x5 port=0x0`; raw trap 88 / prior indicator probes
  returned `ret=53`, `KERN_DENIED`).
- [U] Target runtime execution of the in-process domain-4 publish chain was
  not verified. No bypass or exploit success is claimed. Reachability by an
  ordinary app, and any XPC send path to `systemstatusd` for the
  location/media trigger, remain unverified.

## 6. Reproduction commands

Direct USB device + helper:

```sh
iproxy 2224 2224 -u <DEVICE_UDID_16E> &
~/pwnenv/bin/python lab/spby_remote.py --host 127.0.0.1 run "id"
~/pwnenv/bin/python lab/spby_remote.py --host 127.0.0.1 run \
  "statfile /System/Library/PrivateFrameworks/SystemStatusServer.framework/Support/systemstatusd"
~/pwnenv/bin/python lab/spby_remote.py --host 127.0.0.1 run "ps"
```

Extract target `systemstatusd` bytes via helper `readfile` (base64 chunks) to
`/tmp/systemstatusd_target_24A446`, then verify:

```sh
shasum -a 256 /tmp/systemstatusd_target_24A446
codesign -d --verbose=4 /tmp/systemstatusd_target_24A446
codesign -d --entitlements :- /tmp/systemstatusd_target_24A446
```

Live candidate entitlement/stat extraction was performed with
`~/pwnenv/bin/python /tmp/target_ent.py` and saved to
`/tmp/target_ent_results.json`.

24B156 exhaustive rootfs scan was performed with
`~/pwnenv/bin/python /tmp/scan_pub_ent.py`; saved results are in
`/tmp/pub_ent_24B156.json`. Example confirmation:

```sh
codesign -d --entitlements :- /Volumes/RaveB24B156.V59OS/usr/libexec/sharingd
codesign -d --entitlements :- /Volumes/RaveB24B156.V59OS/System/Library/CoreServices/SpringBoard.app/SpringBoard
```

## 7. Bottom line

- [O] Domain `4` is `data-access` (`_STStatusDomainNameForEntitlementValue`).
- [O] External XPC publishing requires
  `com.apple.systemstatus.publisher.domains`; 24B156 has 39 holders and none
  includes `data-access`; live accessible 24A446 candidates agree.
- [O]/[I] `systemstatusd` hosts the in-process domain-4 publisher path:
  `STDataAccessStatusDomainDataProviderTransformer` (domains `6`/`7`) ->
  `STDataAccessStatusDomainDataProvider` -> lazily created
  `STDataAccessStatusDomainPublisher` (`statusDomainName = 4`) ->
  `_STInternalQueueLocalStatusServerWrapper` -> `STLocalStatusServer`.
  Registration and publication on that path have no entitlement gate.
- [U] Runtime trigger proof for a domain-4 update or any external XPC
  publishing remains absent because the helper cannot attach, inspect target
  task memory, reach the mach services, or bypass the sandbox; no exploit or
  bypass is claimed.
