<!--
[INPUT]: the FairPlay-encrypted MiniMotorways payload, the phase-5 hotd0g
         unseal receipt, the host reassembly of the decrypted IPA, and the
         on-device launch/crash receipts for the re-signed decrypted app.
[OUTPUT]: the plaintext IPA result, the exact `mremap_encrypted` gate that
          produced it, the CloudKit entitlement crash, the UnityFramework
          patch that bypasses it, and the observed on-device run state.
[POS]: primary report for the 2026-12-15 IPA decryption lane on the 16e
       (`24A446`). Receipts sit in `receipts/`; reference kernel sources sit
       in `ref/`.
-->

# MiniMotorways plaintext IPA + patched on-device run — iPhone 16e / iOS 27.0.1

**Date:** 2026-12-15 (device receipts through 2026-12-16 UTC)
**Target:** `AiPhone` — iPhone 16e (`iPhone17,5`, `t8140`, A18), **iOS 27.0.1 / 24A446**
**UDID:** `<DEVICE_UDID_16E>`
**Claims:** **[O]** observed on the named device/host, **[I]** inference, **[U]** unverified

## Verdict

1. **Plaintext IPA produced [O].** Both FairPlay-encrypted arm64 Mach-Os in
   MiniMotorways 1.22 (`MiniMotorwaysIntro` and `UnityFramework`) were decrypted
   on the device through `mremap_encrypted` with `cryptid=2` over a
   `PROT_READ` mapping, and assembled into
   `MiniMotorwaysIntro_27.0.1_decrypted.ipa` (108 MB, both binaries `cryptid 0`).
2. **Re-signed decrypted app runs on the physical 16e [O].** The base re-signed
   decrypted build crashed in `CloudKit` because the development profile cannot
   carry the original app's iCloud entitlements. Patching two
   `CKContainer containerWithIdentifier:` call sites in `UnityFramework` to
   return `nil` makes the app take its existing error/local-save path. The
   patched app installs, launches, stays alive (`pid 9152`), writes player data
   and preferences, and its analytics log records
   `Startup → MainMenu → level_start (Tutorial) → InGame`.
3. **CoreTrust bypass is not achieved [O].** There is no kernel read/write or
   AMFI/CoreTrust primitive in this lane. Decryption works because the calling
   app's signed bundle can place `SC_Info` where `fairplayd` reads it; the
   resulting binaries are re-signed with a development certificate, not
   installed under an Apple/platform signature.

## 1. Plaintext binaries

Device unseal receipt: `receipts/phase5_result.json` and
`receipts/phase5_progress.log` (hotd0g `com.sptm-lab.hotd0g`, app bundle
`/private/var/containers/Bundle/Application/9B68859A-E16E-4438-A702-EA5D0F09FC2F/hotd0g_unseal.app`).

| binary | encrypted sha256 | decrypted sha256 | size | cryptoff | cryptsize |
|---|---|---|---|---|---|
| `MiniMotorwaysIntro` | `afba7ef8311540b76787d2bb3c41bca62dc3a8edef0ac13e1e62fc548303abca` | `8be68370e9d06b7f5cd6b0626075b19cfba905c6dfe3b9ad73a5b7736817f559` | 88,480 B | `0x4000` | `0x4000` |
| `UnityFramework` | `23283692b51cbbb2ac12844b9f1d03d0eb2ce5931ce5e81b92c2aa6462e3317d` | `90d0d3842170f5f0465c3720bc64149888a020df204a9df3767e540ac98a2125` | 68,347,424 B | `0x4000` | `0x3ab0000` |

`MiniMotorwaysIntro`: `cryptidOriginal=1`, `syscallRet=0`, `syscallErrno=0`,
`cipherChanged=true`, `plainHead=f657bda9f44f01a9fd7b02a9fd83009155000090a04240f9a2000094fd031daa`.
`UnityFramework`: `cryptidOriginal=1`, `syscallRet=0`, `syscallErrno=0`,
`cipherChanged=true`, output sha256 matches on retrieval.

Both decrypted files are valid arm64 Mach-O (`cryptid` zeroed at
`LC_ENCRYPTION_INFO_64` offset `0x2c+0x10` by the unsealer). Host-side
`llvm-objdump` disassembles `MiniMotorwaysIntro` at `0x4000` and
`UnityFramework` at `0x4930`; `UnityFramework` carries 155,807 strings and a
full symbol table.

### The gate that made it work [O]

The encrypted payload was copied into the hotd0g app bundle with its
`SC_Info` files (`MiniMotorwaysIntro.{sinf,supf,supp,supx,v4.supp,v5.supf}`,
`UnityFramework.{sinf,supf,supp,supx,v4.supp,v5.supf}`). Earlier runs proved:

- mapping a file `PROT_READ|PROT_EXEC` or `mprotect(PROT_EXEC)` is refused
  (`EPERM`/`EACCES`) for non-main images on `24A446`;
- `mremap_encrypted(..., cryptid=1, ...)` is rejected by
  `vm_map_apple_protected` unless `VM_PROT_EXECUTE` is present;
- `cryptid=2` (`CRYPTID_MODEL_ENCRYPTION`) skips that EXEC requirement, so a
  `PROT_READ` mapping plus `mremap_encrypted(addr, len, 2, cputype=0x100000c,
  cpusubtype=0)` succeeds;
- `fairplayd` denies `SINF` staged in another app's Documents, but accepts
  `SINF` inside the calling app's signed bundle. The earlier `out12` receipt
  (`receipts/out12_result.json`, `receipts/out12_progress.log`) records the
  first successful single-binary proof.

The call uses the C variadic shim `hd_mremap_encrypted` in
`results/hotd0g_24A446_2026-12-13/headless/hotd0g/Bridging-Header.h`; a
fixed-arity Swift function pointer to libSystem `syscall()` corrupted the
arm64 stack-passed varargs.

## 2. Assembled IPA

Path: `results/ipa_decrypt_24A446_2026-12-15/MiniMotorwaysIntro_27.0.1_decrypted.ipa`
Size: 113,060,865 B (108 MB)
SHA-256: `2264961865062f21c627cd82a1b9e82c89b2ebd90c197260da4491ae46f6bec3`

Built from `/tmp/mmi_full/Payload/MiniMotorwaysIntro.app` with both decrypted
binaries substituted. `unzip -t` reports no errors
(`receipts/unzip_test.txt`). Both embedded binaries parse as arm64 Mach-O with
`cryptid 0`. This IPA is the plaintext deliverable; it is unsigned/not
re-signed, matching the source IPA's encrypted binaries replaced by plaintext.

## 3. Re-signed decrypted app: CloudKit entitlement crash [O]

The decrypted app was re-signed with:

- identity `Apple Development: researcher (HWF8Y86594)`
- wildcard development profile team `D74384M94C`
- entitlements `/tmp/mmi_resign/ent.plist`
  (`application-identifier`, `com.apple.developer.team-identifier`,
  `get-task-allow`, `keychain-access-groups`)
- `CFBundleVersion` bumped to 20; `codesign --verify --deep --strict` passed.

Installed and launched on the 16e; the process reached UnityFramework decrypted
code, then died with `EXC_BREAKPOINT/SIGTRAP`. Crash report
(`receipts/crash_cloudkit_entitlement_225412.ips`):

- faulting PC `0x1b79b6e00` = `CloudKit +0xee00`
- call stack includes `UnityFramework +0x294e4`
- termination `Trace/BPT trap: 5`, signal `SIGTRAP`

Root cause **[O]**: the original Apple-signed binary carries
`com.apple.developer.icloud-services = CloudKit`,
`com.apple.developer.icloud-container-identifiers =
[iCloud.com.dinopoloclub.minimotorways.shared]`,
`com.apple.developer.ubiquity-container-identifiers`, team `GZ6MF9KQN5`, plus
Game Center and `aps-environment`. The development profile grants none of
those. Adding iCloud/Game Center/APS entitlements to the signature was rejected
at install with `0xe8008015 (A valid provisioning profile for this executable
was not found.)` / `ApplicationVerificationFailed`.

## 4. UnityFramework patch and observed run [O]

Disassembly of decrypted `UnityFramework`:

| call site (file offset) | original bytes | instruction | replacement bytes | patched instruction |
|---|---|---|---|---|
| `0x294e0` | `f01dd094` | `bl 0x3430ca0` (`containerWithIdentifier:`) | `000080d2` | `mov x0, #0` |
| `0x299e4` | `af1cd094` | `bl 0x3430ca0` (`containerWithIdentifier:`) | `000080d2` | `mov x0, #0` |

Both call sites are in `iCloudContext` login/fetch paths (`0x29448`
`initializeUserIdInConnection:withSuccessHandler:` and `0x299a4`
`retrieveFilesFromReadonlyContainer:`). Replacing the call with `mov x0,#0`
makes the returned `CKContainer` nil, entering the existing nil-container error
path (`debugString:`, `userInvalidated`, local-save path) instead of trapping
in CloudKit.

Rollback: restore original bytes `f01dd094` at `0x294e0` and `af1cd094` at
`0x299e4` (host-side backup `/tmp/phase5/UnityFramework.decrypted`; the
encrypted source remains `/tmp/mmi_full/...`). Patched
`UnityFramework` sha256:
`d24acd369b6499a9bbb620890787edf23b686a6ab65cc60a2e49adc810540c36`.

The patched app (`CFBundleVersion 22`, same wildcard signing, patched framework
re-signed first, then app-level signature with entitlements) was installed
successfully (`receipts/patched_install.log`) into
`/private/var/containers/Bundle/Application/4E0750D4-791D-4AB9-B1A2-8D43ACE6F2DB/MiniMotorwaysIntro.app/`
and launched (`receipts/patched_launch.log`).

**Runtime evidence [O]** (`receipts/runtime_snapshot.txt`, captured 2026-12-16
05:00:42 UTC):

- process `9152` still alive:
  `/private/var/containers/Bundle/Application/4E0750D4-791D-4AB9-B1A2-8D43ACE6F2DB/MiniMotorwaysIntro.app/MiniMotorwaysIntro`
- no new crash log after `22:54:12` (the prior crash was the unpatched run);
  the system crash-log listing still ends at `MiniMotorwaysIntro-2026-12-15-225412.ips`
- app data container has 40 files written at 22:59 UTC, including
  `Documents/players/local/deviceSettings_…json`,
  `extendedUserProfile_…json`,
  `Library/Caches/com.apple.metal/*`,
  `Library/SplashBoard/Snapshots/…`,
  `Library/Preferences/com.dinopoloclub.minimotorways.arcadeintro.plist`
- the preferences analytics stream (base64 JSON events in
  `receipts/appdata_preferences.plist`) records:
  `ui_screen_id=Startup`, `ui_screen_id=MainMenu`,
  `level_start` with `game_mode=Tutorial`,
  `ftux_step_start`/`complete` steps `Start Stage: Draw/Delete`,
  `0.5 second delay`, `WelcomeMessage`, and `ui_screen_id=InGame`.

The decrypted/patched app therefore boots past the CloudKit crash into the
actual game UI and tutorial on the physical 16e.

**Foreground screenshot [O].** `receipts/patched_runtime_screenshot.png`
(2532×1170 landscape, captured 2026-12-16 ~05:03 UTC via `devicectl device
capture screenshot`) shows the rendered Mini Motorways Arcade intro screen:
“Enjoy the beginning of Mini Motorways for free! Subscribe to Apple Arcade to
unlock the full game and continue right where you left off.” with the
`Continue` button. After a relaunch (`receipts/patched_relaunch.log`) the
process was `pid 9156`, the screenshot showed the game foreground, and the
system crash-log list still ended at the pre-patch 22:54:12 UTC file.

[U]: long-session stability, audio/rendering behavior, and any iCloud-save
path are not verified; the CloudKit path is intentionally disabled by the
patch.

## 5. What was not achieved [O]

- **No CoreTrust / AMFI bypass.** Re-signed binaries require a valid
  development profile; the original Apple team's iCloud entitlements cannot be
  added here.
- **No kernel read/write or `task_for_pid` into `fairplayd`.** The decryption
  path uses the process's own signed bundle and the public `mremap_encrypted`
  syscall; it does not extract a FairPlay account credential or defeat AMFI.
- **Original app was uninstalled** during re-sign testing. The device currently
  has the patched, development-signed decrypted MiniMotorways installed, not
  the original App Store binary.

## Receipts

- `receipts/phase5_result.json`, `receipts/phase5_progress.log` — full device
  unseal of both binaries.
- `receipts/out12_result.json`, `receipts/out12_progress.log` — first
  `PROT_READ` + cryptid-2 proof.
- `receipts/hashes.txt`, `receipts/unzip_test.txt` — encrypted/decrypted
  hashes and IPA integrity.
- `receipts/crash_cloudkit_entitlement_225412.ips` — unpatched CloudKit crash.
- `receipts/patched_install.log`, `receipts/patched_launch.log`,
  `receipts/patched_relaunch.log`, `receipts/patched_runtime_screenshot.png`,
  `receipts/runtime_snapshot.txt`, `receipts/appdata_*` — patched install,
  launch/relaunch, live process, foreground game screen, app data and
  preferences.
- `ref/` — XNU/dyld and kernel-function reference snippets used for the gate
  analysis.
