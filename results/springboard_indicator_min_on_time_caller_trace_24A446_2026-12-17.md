# 24A446 SpringBoard / SensorAccess indicator minimum-on-time caller trace

Date: 2026-12-17 (CST)
Scope: CVE-2026-145421 assessment on authorized AiPhone (iPhone17,5 / T8140,
iOS 27.0.1 / 24A446). Static, build-targeted call-by-call trace; no target
runtime modification or state-bearing probe.

Evidence tags:
  [O] observed in extracted bytes, pulled target entitlements, or recorded
      direct-USB helper receipt (not target SpringBoard runtime, unless stated)
  [I] inference from static evidence at the named build level
  [U] unverified on the target or unresolved

## 1. Sources and build-level caveat

- [O] Static SpringBoard image used for instruction addresses:
  `.analysis/exclaves_indicator_24A446_sb_objc/SpringBoard`
  (sha256 437f6f26e5884d20c440039d47d140ade1d34840e8522dcccb05fe7cc92ac624).
  Extracted from the 24A446 iPhone14,6 dyld shared cache with ObjC symbols.
  The live target SpringBoard executable pulled read-only from the AiPhone
  (iPhone17,5/T8140, sha256 85dfb1b3...d7ffaee) supplies the target entitlement
  facts; the shared-cache caller-code image is not a T8140-pulled cache.
  T8140 code identity of these SpringBoard/SensorAccess instructions is
  therefore build-level [I].
- [O] Static SensorAccess source:
  `.analysis/exclaves_indicator_24A446/SensorAccess`
  (sha256 7c0272822b86ea933b239a1cfcd22f8958028fcfa5a4aece6c63e048bc2b1582);
  ObjC-symbol extraction `/tmp/sa_24446_sym/SensorAccess` (method at
  0x2a2d112e0, body 0x2a2d112f8).
- [O] Shared-cache wrapper/stubs read from
  `.analysis/glyph_24A446/24A446__iPhone14,6/dyld_shared_cache_arm64e` and
  split subcaches: stub 0x2a80a4c40 -> wrapper 0x237e59abc -> mach-trap stub
  0x237e42d8c.
- [O] T8140 24A446 kernel dispatch facts are from the prior T8140 kernelcache
  audit (`results/coretrust_trustcache_secure_exclaves_t8140_audit_2026-12-16.md`
  section 4.3): `_exclaves_ctl_trap` 0xfffffff00aba8e5c, table 0xabaa31c.
- [O] Target SpringBoard entitlements (pulled read-only over direct USB):
  `com.apple.private.exclaves.indicator_min_on_time = true`,
  `com.apple.private.exclaves.conclave-host = true`,
  `com.apple.systemstatus.domains` includes `data-access`,
  `com.apple.systemstatus.publisher.domains` does not list `data-access`;
  absence of `com.apple.private.exclaves.kernel-domain` and `get-task-allow`.
  Receipt: `results/springboard_target_24A446_probe_2026-12-17.txt`.
- [O] Upstream SystemStatus classes inspected in target 24A446-extracted
  SystemStatusServer (`/tmp/sss_24446_sym/SystemStatusServer`, raw sha256
  026c567d1fb8c5b05150798f7f5e2a439401203aa7a47369a057833138870906) and
  SystemStatus (`/tmp/ss_24446_sym/SystemStatus`, raw sha256
  a2c68b53a803824732057e6d2ad04d03274c8adc37c92c88423c867ebdbbbac4).
  Both are 24A446 iPhone14,6-extracted build images.

## 2. Instruction-level call chain

### 2.1 SpringBoard creates the sensor-activity provider

1. `-[SpringBoard _startSystemStatusServerPreApplicationController]`
   at 0x224d1285c:
   - 0x224d12d00: `ldr x2,[x19,x25]` loads the system status server ivar.
   - 0x224d12d04: `bl 0x2280d4e80` (selector stub)
     `SEL initWithSystemStatusServer:`.
   - 0x224d12d08-0x224d12d1c: stores the returned provider into the SpringBoard
     ivar at offset loaded from `0x26cfb6000+0xcf0`.
   - [O] This is the observed creation edge for
     `SBSensorActivityDataProvider` in the 24A446 SpringBoard image.

2. `-[SBSensorActivityDataProvider initWithSystemStatusServer:]`
   at 0x225168598:
   - 0x225168608: `bl 0x228079e10` `SEL initWithServerHandle:`; result stored at
     `[x20,#0x30]`.
   - 0x225168680: `bl 0x22807a550` `SEL observeDataWithBlock:` with block
     object at `sp`.
   - 0x2251686a4: `bl 0x228003780` `SEL data` on `[x20,#0x30]`.
   - 0x2251686b8: `bl 0x2280a21d0` `SEL _handleNewDomainData:` with the
     returned `STDataAccessStatusDomainData` in x2.
   - [O] Observer update block
     `___59-[SBSensorActivityDataProvider initWithSystemStatusServer:]_block_invoke_2`
     at 0x224b22d6c:
     - 0x224b22d90: `ldr x2,[x19,#0x20]` (new domain data).
     - 0x224b22d94: `bl 0x2280a21d0` `SEL _handleNewDomainData:`.
   - [O] Thus both initial data and observer callbacks enter
     `_handleNewDomainData:`.

### 2.2 `_handleNewDomainData:` fans out to minimum-on-time requests

3. `-[SBSensorActivityDataProvider _handleNewDomainData:]`
   at 0x224b50ef8:
   - 0x224b50f2c: `SEL activeAccessSensorActivityAttributions`.
   - 0x224b50f3c: `SEL recentSensorActivityAttributions`.
   - 0x224b50f54 and 0x224b50f6c:
     `SEL _attributionsWithSensorType:fromAttributions:` (w2=1 on the first
     call).
   - 0x224b50f78: `cbz x19,#0x224b51050`; nil domain data goes to the
     empty-set path at 0x224b51050-0x224b5108c (`set` and
     `setActiveAccessSensorActivityAttributions:` /
     `setRecentSensorActivityAttributions:`), then 0x224b51090.
   - Non-nil path: 0x224b50f80 `activeAttributionData`, 0x224b50f8c
     `dataAccessAttributions`, 0x224b50fb0 `bs_compactMap:`,
     0x224b50fc4 `setWithArray`, 0x224b50fdc
     `setActiveAccessSensorActivityAttributions:`; 0x224b50fe4
     `recentAttributionData`, 0x224b50ff0 `dataAccessAttributions`,
     0x224b51010 `bs_compactMap:`, 0x224b51024 `setWithArray`, 0x224b5103c
     `setRecentSensorActivityAttributions:`.
   - Removed microphone pending attributions path:
     - 0x224b510fc `microphoneMinimumOnTimeRegistration`;
     - 0x224b51108 `invalidate`; 0x224b51118
       `setMicrophoneMinimumOnTimeRegistration:0`;
     - 0x224b51124 `setMicrophoneAttributionsAwaitingMinimumOnTime:0`.
   - New microphone waiting path:
     - 0x224b51140 `setMicrophoneAttributionsAwaitingMinimumOnTime:`;
     - 0x224b5114c `minimumOnTimeCoordinator`;
     - 0x224b5119c-0x224b511a0: block setup and `w2=1`;
     - 0x224b511a4: `bl 0x2280e2350`
       `SEL performWhenMinimumOnTimeIsSatisfiedForIndicators:block:`;
     - 0x224b511bc `setMicrophoneMinimumOnTimeRegistration:` stores the result.
   - Removed/new camera path:
     - 0x224b511d4 `cameraMinimumOnTimeRegistration`; 0x224b511e0
       `invalidate`; 0x224b511f0/0x224b511fc clear camera registration and
       waiting attributions;
     - 0x224b51218 `setCameraAttributionsAwaitingMinimumOnTime:`;
     - 0x224b51220 `minimumOnTimeCoordinator`;
     - 0x224b51274-0x224b51278 block setup and `w2=2`;
     - 0x224b5127c: `bl 0x2280e2350`
       `SEL performWhenMinimumOnTimeIsSatisfiedForIndicators:block:`;
     - 0x224b51294 `setCameraMinimumOnTimeRegistration:` stores the result.
   - 0x224b512a0 `_updateActiveSensorActivityAttributions`; then
     `isEqualToSet:` at 0x224b512c0 and conditional
     `_notifyObserversOfActivityChange` at 0x224b512d8.
   - [O] Calls at 0x224b511a4 and 0x224b5127c are the only direct
     `performWhenMinimumOnTimeIsSatisfiedForIndicators:block:` edges in
     `SBSensorActivityDataProvider`.

### 2.3 Coordinator cache gate and provider dispatch

4. `-[SBSecureIndicatorMinimumOnTimeCoordinator performWhenMinimumOnTimeIsSatisfiedForIndicators:block:]`
   at 0x224bb81fc:
   - 0x224bb8238-0x224bb8274 normalizes the indicator mask: `mvn w8,w23;
     tst x8,#3; b.ne` -> bit tests produce w22=3, 1, or 2.
   - 0x224bb8278 loads cache `[x21,#0x18]`; 0x224bb8294
     `numberWithInteger:`; 0x224bb82a8 `objectForKey:`.
   - 0x224bb82bc: `cbnz x20,#0x224bb8398`.
   - [O] Cache hit -> branch to 0x224bb8398, which calls
     `_addRegistrationForIndicators:block:` at 0x224bb8408; no provider
     `remainingTime...` call is made on this path.
   - [O] Cache miss -> 0x224bb82c0 loads provider `[x21,#8]`; 0x224bb82c4
     moves normalized mask to x2; 0x224bb82c8 clears x3; 0x224bb82cc calls
     0x2280e6a00 `SEL remainingTimeToSatisfyMinimumOnTimeForIndicators:error:`.
   - [O] A non-empty cache entry therefore suppresses the provider call; a
     cache miss is required to reach the SensorAccess path.

5. `-[SBSecureIndicatorMinimumOnTimeCoordinator isMinimumOnTimeSatisfiedForIndicators:]`
   at 0x224c30514:
   - 0x224c30518 loads provider `[x0,#8]`; 0x224c30528 clears x3; 0x224c3052c
     calls `SEL remainingTimeToSatisfyMinimumOnTimeForIndicators:error:`.
   - [O] This direct path does not consult the coordinator's registration cache.

6. Timer path:
   `-[SBSecureIndicatorMinimumOnTimeCoordinator _scheduleTimerWithRemainingTime:forIndicators:]`
   at 0x224c29f3c schedules the block at 0x224c2b5f4; at 0x224c2b6b0 that block
   calls `SEL remainingTimeToSatisfyMinimumOnTimeForIndicators:error:`.

7. `-[SBSensorAccessMinimumOnTimeProvider remainingTimeToSatisfyMinimumOnTimeForIndicators:error:]`
   at 0x224b82cc4:
   - 0x224b82cd4-0x224b82ce4 forward the original x2/x3 to the class helper;
   - 0x224b82d00 tail-call stub 0x2280ac0b0
     `SEL _remainingTimeToSatisfyMinimumOnTimeForIndicators:error:`.

### 2.4 Mask and policy gates before SensorAccess

8. `+[SBSensorAccessMinimumOnTimeProvider _remainingTimeToSatisfyMinimumOnTimeForIndicators:error:]`
   at 0x224b78034:
   - 0x224b78054: `tst x2,#3`; 0x224b78058 `b.eq 0x224b780ec` returns zero when
     neither microphone nor camera bit is present.
   - 0x224b78064: `bl 0x2280fc010` `SEL sharedSensorAccessIndicator`.
   - 0x224b78070: `cbz x0,#0x224b780f4` returns zero when the shared provider is
     nil.
   - 0x224b78080: `bl 0x2280cc6d0`
     `SEL getRemainingTimeThrowsAndReturnError:` only when the provider is
     non-nil.

9. `+[SBSensorAccessMinimumOnTimeProvider sharedSensorAccessIndicator]`
   at 0x224b78218 and its initializer block at 0x22522c950:
   - 0x22522c968: `bl 0x2280eb7e0` `SEL secureIndicatorPolicyEnforced`.
   - 0x22522c96c: `cbz w0,#0x22522c97c`; if policy is not enforced, stores zero
     into the singleton slot (`0x270ca2000+0x2b0`) and returns nil.
   - 0x22522c974-0x22522c978: only when policy is enforced, constructs the
     `SensorAccessIndicator`; a nil result then stops step 8 at 0x224b78070.
   - [O] Policy-not-enforced therefore prevents the SensorAccess call before
     dispatch.

10. `-[SensorAccessIndicator getRemainingTimeThrowsAndReturnError:]`
    at 0x2a2d112e0 (body 0x2a2d112f8):
    - 0x2a2d113b8: `bl 0x2a80207b0` stub
      `SEL secureIndicatorPolicyEnforced`.
    - 0x2a2d113bc: `cbz w0,#0x2a2d114a8` takes the error path (builds an error
      with immediate 0x35/53 as an argument) without calling the trap wrapper.
    - Policy-enforced path:
      - 0x2a2d113c4: `mov w0,#0`
      - 0x2a2d113c8: `mov x1,#0`
      - 0x2a2d113cc: `mov x2,x22`
      - 0x2a2d113d0: `mov x3,x28`
      - 0x2a2d113d4: `mov x4,x27`
      - 0x2a2d113d8: `bl 0x2a80a4c40` (shared-cache stub)
    - [O] x2/x3/x4 point to the three local output slots; the stub is the
      resolved shared-cache edge to `_exclaves_indicator_min_on_time`.

### 2.5 Shared-cache stub -> wrapper -> mach trap selector 0x12

11. Stub 0x2a80a4c40 (read from the 24A446 shared cache, not the
    SensorAccess image):
    - 0x2a80a4c40: `adrp x16,#0x237e59000`
    - 0x2a80a4c44: `add x16,x16,#0xabc`
    - 0x2a80a4c48: `br x16`
    - [O] Resolves directly to shared-cache wrapper 0x237e59abc.

12. Wrapper 0x237e59abc:
    - 0x237e59ad4-0x237e59ad8 save x2 (output pointer 1) and x0.
    - 0x237e59adc sets w0=4; 0x237e59ae0/0x237e59ae8/0x237e59af0
      `cbz x2/x3/x4` return 4 when any output pointer is null.
    - 0x237e59af4 moves original x1 into x2; 0x237e59af8-0x237e59b04 loads
      0x20 bytes from 0x237e78200 (qword 1, qword 0) onto the stack.
    - 0x237e59b08: `mov x3,sp`.
    - 0x237e59b0c: `mov x0,x8` (saved x0=0).
    - 0x237e59b10: `mov w1,#0x12000000` (selector 0x12 in the top byte).
    - 0x237e59b14: `mov w4,#0x20`.
    - 0x237e59b18-0x237e59b20: x5=x6=x7=0.
    - 0x237e59b24: `bl 0x237e42d8c`.
    - 0x237e59b28: nonzero w0 returns immediately at 0x237e59b40.
    - 0x237e59b2c-0x237e59b3c: on success copies three qwords from stack
      offsets 8/0x10/0x18 into the three output slots.
    - [O] The wrapper does not pass selector 0x21.

13. Mach-trap stub 0x237e42d8c:
    - 0x237e42d8c: `mov x16,#-0x58` (userland mach trap index -88; trap #88
      in the kernel dispatch convention used for `_exclaves_ctl_trap`).
    - 0x237e42d90: `svc #0x80`.
    - 0x237e42d94: `ret`.

14. Kernel dispatch on T8140 24A446 (`_exclaves_ctl_trap` at
    0xfffffff00aba8e5c, jump table 0xabaa31c):
    - [O] Table has 32 entries and bounds check accepts selectors 0x01..0x20
      only (`cmp w16,#0x1f; b.hi`).
    - [O] Selector 0x12 is inside the table and is already routed through the
      `com.apple.private.exclaves.indicator_min_on_time` permission check in
      24A446/24B156. The observed target SpringBoard carries that entitlement.
    - [O] Selector 0x21 is outside the table: after the generic type-4 check at
      0xabaa39c (bit 0x19 or `kernel-domain`) it returns KERN_INVALID_ARGUMENT
      (4) with no handler on 24A446. The 24C5058a 27.3 build adds a 33rd entry
      and a guarded selector-0x21 handler; attribution to CVE-2026-145421
      remains inferred [I].

## 3. Other observed production callers reaching the same provider methods

All addresses below are in the extracted 24A446 SpringBoard image [O static].

- Recording-indicator aperture update:
  - `-[SBRecordingIndicatorSystemApertureElement didUpdateIndicatorViewAlpha:]`
    at 0x224b51b38 calls `_ensureMotRequirements` at 0x224b51bc8.
  - `-[SBRecordingIndicatorSystemApertureElement didUpdateFixedIndicatorViewAlpha:]`
    block `___78-..._block_invoke_2` at 0x22530b3fc calls `_ensureMotRequirements`
    at 0x22530b42c.
  - `_ensureMotRequirements` at 0x224c30e24:
    - 0x224c30e44 `mov w2,#3`; 0x224c30e48 calls
      `isMinimumOnTimeSatisfiedForIndicators:`.
    - 0x224c30fb4 `mov w2,#3`; 0x224c30fb8 calls
      `performWhenMinimumOnTimeIsSatisfiedForIndicators:block:`.
    - Its own block at 0x224c2a79c calls `_ensureMotRequirements` at
      0x224c2a7b8.
  - [O] This path reaches the coordinator with indicator mask 3.

- Recording-indicator data-provider update observer:
  - `-[SBRecordingIndicatorManager activityDidChangeForSensorActivityDataProvider:]`
    at 0x224bf1e0c calls `_dataProviderDidUpdate:` at 0x224bf1eb4.
  - `-[SBRecordingIndicatorManager _dataProviderDidUpdate:]`
    at 0x224db3108 updates indicator UI state; [O] no direct
    `remainingTime...` or `performWhen...` call is present in this method.

- Backlight/proximity path:
  - `-[SBSecureIndicatorBacklightCoordinator proximitySensorManager:crudeProximityDidChange:]`
    at 0x224c25610: 0x224c25628 `allowsBacklightChanges`, tail call
    `_setObjectWithinCrudeProximity:` at 0x224c25650.
  - `-[SBSecureIndicatorBacklightCoordinator _handleObjectWithinCrudeProximityChanged]`
    at 0x22533a5b8: 0x22533a5d0 `_isObjectWithinCrudeProximity`; when nonzero,
    0x22533a5f8 calls `_schedulePowerAssertionCancellation`.
  - `_schedulePowerAssertionCancellation` at 0x224b7cde4:
    0x224b7ce9c `mov w2,#3`; 0x224b7cea0 calls
    `performWhenMinimumOnTimeIsSatisfiedForIndicators:block:`.
  - `_scheduleReleaseOfPreventSystemSleepAssertion` at 0x22533aafc:
    its block `___86-..._block_invoke` at 0x22533ac84 sets `w2=3` at
    0x22533acdc and calls `isMinimumOnTimeSatisfiedForIndicators:` at
    0x22533ace0.

- Recording-indicator view controller:
  - `-[SBRecordingIndicatorViewController _isInMinimumOnTime]`
    at 0x225524244: 0x225524264 `mov w2,#3`; 0x225524268 calls
    `isMinimumOnTimeSatisfiedForIndicators:`.
  - [U] No direct production `objc_msgSend` caller of `_isInMinimumOnTime`
    was found; classification remains unresolved.

- Test-only class:
  - `SBTestSecureIndicatorMinimumOnTimeProvider` has no production
    xref/instantiation found; treat as test-only.

## 4. Runtime evidence and limits

- [O] Direct-USB helper runtime (uid 501, no Exclaves indicator entitlement):
  - `ksysfuzz indicator` (documented API call) returned `ret=53 errno=0`
    (`KERN_DENIED`), all three outputs zero.
  - `ksysfuzz indicator-raw` (trap 88, args `0,0x21000000,0,0,0,0,0,0`, zero
    payload) returned `ret=53 errno=0`.
  - Pre/post `ksysfuzz status`: calls=0 ok=0 err=0 oob=0 weak_overrun=0
    userfault=0; journal remained the single baseline record
    `seq=0 ph=6 n=646(_exclaves_ctl_trap) pat=0 decl=0 wrote=0`; hits remained
    header-only; helper stayed uid=501; uname/build unchanged.
  - Receipt: `results/exclaves_indicator_rerun_24A446_2026-12-17.txt`.
- [O] Target SpringBoard control gate:
  - pid 15825; `tryroot 15825` returned `task_for_pid(15825) kr=0x5 port=0x0`;
    no uid/euid elevation; no privileged host port.
  - Receipt: `results/springboard_control_gate_recheck_24A446_2026-12-17.txt`.
- [U] No target SpringBoard debugger attach, XPC send, UI trigger, or
  state-bearing call was performed. The instruction-level path above is static
  evidence on the 24A446 build image plus live entitlement facts; the target
  SpringBoard runtime execution/result of this chain is unmeasured. No
  bypass/exploit success is claimed.

## 5. Unresolved upstream SystemStatus / ordinary-app reachability

- [O] Target 24A446-extracted `SystemStatusServer` contains:
  - `-[STDataAccessStatusDomainDataProvider setLocationData:mediaData:]`
    at 0x2adc27948;
  - `-[STDataAccessStatusDomainDataProvider init]` at 0x2adc3311c;
  - `-[STDataAccessStatusDomainDataProviderTransformer initWithDataProvider:publisherServerHandle:]`
    at 0x2adc43bdc;
  - `-[STStatusDomainPublisherXPCClientListener listener:shouldAcceptNewConnection:]`
    at 0x2adc3e398 and `-[STStatusDomainPublisherXPCClientHandle ...]` methods;
  - entitlement constants including `_STStatusDomainEntitlementValueDataAccess`,
    `_STStatusDomainEntitlementValueLocation`, `_STStatusDomainEntitlementValueMedia`,
    and `_STStatusDomainPublisherEntitlement`.
- [O] Target 24A446-extracted `SystemStatus` contains
  `+[STDataAccessStatusDomain statusDomainName]` at 0x2030a7d30,
  `+[STDataAccessStatusDomainPublisher statusDomainName]` at 0x2030a2a24,
  and `STStatusDomainPublisherXPCClientHandle`/`STStatusDomainPublisherXPCClient`
  protocol/interface symbols.
- [U] The exact process that publishes camera/microphone
  `STDataAccessStatusDomain` updates into SpringBoard's
  `SBSensorActivityDataProvider` was not established. `systemstatusd` appears
  in the 24A446 dyld image listing, but extraction of that image failed with
  `image ... not found in cache` (`/tmp/systemstatusd_24446` empty); no
  target-process observation identified the publisher or verified its
  entitlement check.
- [U] Ordinary-app reachability to trigger this SpringBoard chain (including
  whether an unentitled app can cause camera/microphone data-access updates
  that reach the provider call) is not established.

## 6. Bottom line

- [O] On target build 24A446 (build-level shared-cache code), the traced
  SpringBoard minimum-on-time path ends at `SensorAccessIndicator
  getRemainingTimeThrowsAndReturnError:` -> stub 0x2a80a4c40 -> wrapper
  0x237e59abc -> mach trap #88 with `w1=0x12000000` (selector 0x12), not
  selector 0x21.
- [O] The path is gated by: indicator mask bits 1/2; coordinator cache hit
  bypassing the provider; `secureIndicatorPolicyEnforced` in both
  `sharedSensorAccessIndicator` and SensorAccess; and target
  SpringBoard's `indicator_min_on_time` entitlement for selector 0x12.
- [U] Target SpringBoard runtime execution, upstream data-access publisher
  identity/entitlement, and ordinary-app reachability remain unverified.
- [I] On 24A446, selector 0x21 has no dispatch handler; the observed shared
  wrapper uses selector 0x12. The CVE-2026-145421 selector-0x21 attribution
  remains an inference, and no arbitrary kernel read/write or bypass is
  established.
