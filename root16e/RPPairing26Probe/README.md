<!--
[INPUT]: build pin, endpoint rules, and automatic setup behavior.
[OUTPUT]: reproducible build, signing, and on-device verification instructions.
[POS]: semantic contract for the RPPairing26Probe module. It mirrors the app's
       automatic configuration and fail-closed pairing behavior.
-->

# RPPairing26Probe

This is an iOS RPPairing file generator for the iPhone 16e. The app is
automatic-first: it starts Bonjour discovery on launch, selects a resolved
`_remotepairing._tcp` endpoint when one is visible, remembers the last endpoint,
and otherwise prepares the `10.7.0.1:49152` LocalDevVPN fallback. The companion
path runs on a second iPhone or iPad and uses the advertised dynamic port.

The generator does not synthesize a plist. It calls the pinned `idevice` FFI
function `tunnel_create_rppairing`, which is the iOS path that performs the
Remote Pairing exchange and updates the generated file in place. It writes the
file only after the library returns complete tunnel handles and the file passes
a read-back parse. A refused endpoint, missing consent, unresolved service, or
incomplete exchange produces an error and leaves no output file.

After the write succeeds, the app reads the plist back through
`rp_pairing_file_read`. A file that cannot be parsed by the pinned library is
deleted before the export control appears.

The self-connection route requires LocalDevVPN because iOS rejects a direct
connection from an app to the same device. The app detects an active `utun`
interface and reports the VPN state, but it cannot silently create or approve a
VPN profile. The Wi-Fi companion route does not require LocalDevVPN on the
companion, but it still requires the target service to be reachable.

## Target pin

The intended test target is:

| Field | Value |
| --- | --- |
| Model | iPhone 16e (`iPhone17,5`) |
| SoC | `t8140` / A18 |
| OS | iOS 26.4.1 |
| Build | `23E254` |
| Self-connection | Automatically discovered, otherwise `10.7.0.1:49152` |
| Wi-Fi discovery | `_remotepairing._tcp` and `_remotepairing-manual-pairing._tcp` |
| Manual fallback | `10.7.0.1:49152` or another resolved endpoint |

The manual address comes from the LocalDevVPN route used by the 26.4+ Remote
Pairing stack. The app resolves the advertised host and port when Bonjour is
available, so it does not assume that `49152` remains stable. Manual controls
remain available under Advanced → Connection overrides. This repository
contains no pairing credentials, no existing pairing file, and no device
installation step.

## Dependency pin

The app links the arm64 iOS static library and `idevice.h` from the checked
StikDebug source revision used for this probe:

`63713ea2100660dc7066ee0e8d962858026f97aa`

Set `IDEVICE_FFI_DIR` to the directory that contains `idevice.h` and
`libidevice_ffi.a`. The static library must be built for `arm64-apple-ios`.

## Build

```sh
cd /path/to/sptm-lab/root16e/RPPairing26Probe
IDEVICE_FFI_DIR=/path/to/StikDebug/StikDebug/idevice xcodegen generate
xcodebuild \
  -project RPPairing26Probe.xcodeproj \
  -scheme RPPairing26Probe \
  -sdk iphoneos \
  -configuration Release \
  -destination generic/platform=iOS \
  IDEVICE_FFI_DIR=/path/to/StikDebug/StikDebug/idevice \
  CODE_SIGNING_ALLOWED=NO \
  build
```

The deployment target is iOS 26.0, so the source can run on the companion and
the target's 26.4.1 runtime after it is signed by the user's normal sideloading
path.

The current signed artifact is
`build/RPPairing26Probe-Auto-signed-release.ipa`. It uses the local
Xcode-managed development profile and is limited to devices provisioned by
that profile. The unsigned artifact is
`build/RPPairing26Probe-Auto-unsigned-release.ipa`.

## On-device test

1. Install the signed app on the iPhone 16e. Do not delete the current consumer pairing file.
2. Enable the loopback VPN that routes the iPhone to `10.7.0.1` if the app reports
   that LocalDevVPN is not active.
3. Open the app and wait for Automatic setup to select an endpoint. Tap
   `Refresh automatic setup` only if the target was not visible when the app opened.
4. Tap `Generate pairing file`, review the app's confirmation dialog, and choose `Start Pairing`.
   Enter the target's trust PIN when required. Leave it blank to use the pinned library's normal iOS
   PIN behavior.
5. Export only if the app reports a completed authenticated exchange.
6. Validate the exported file in the intended consumer before replacing any
   existing pairing file.

For the companion fallback, install the app on the companion iPhone or iPad and
keep both devices on the same Wi-Fi. Automatic setup selects the resolved
companion service. Advanced → Connection overrides can select `Nearby device`
to inspect or override that choice. No computer is required during either
pairing run. The app does not bypass code
signing, Developer Mode, the target's pairing consent, or an entitlement gate.

## Current verification boundary

The source, C ABI, arm64 Release build, signed profile, and IPA integrity are
host-verified. The target and companion device path are not verified in this
workspace because the iPhone 16e is not currently visible to the device bridge.
No device install or run was done here. The signed IPA is provisioned for the
local development devices; it is not evidence that the pairing exchange has
completed successfully on the 16e.
