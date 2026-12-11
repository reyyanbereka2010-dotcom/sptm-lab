# Original Erosion on iPhone 16e / iOS 27.0.1 (24A446) — setup receipt

Target: iPhone 16e `iPhone17,5` (`t8140`, arm64e), UDID `<DEVICE_UDID_16E>`,
iOS **27.0.1 / 24A446**, uid 501. Host: macOS, Xcode 27.1, team `D74384M94C`.

Source artifact: `Erosion_v0.3.1.ipa` (pristine upstream release,
sha256 `8bf5e025…9ee685`, `CFBundleIdentifier = com.jbdotparty.Erosion`,
minos 26.0, cryptid 0, unsigned). Upstream entitlements = exactly one:
`com.apple.security.application-groups = [group.com.jbdotparty.Erosion.WQ]`.

## The hard constraint

Two requirements — **original bundle id** and **working app group** — cannot both
hold on our team:

1. `com.jbdotparty.Erosion` is registered to another team. Automatic signing:
   *"cannot be registered to your development team because it is not available."*
   Only the wildcard profile `iOS Team Provisioning Profile: *`
   (`application-identifier = D74384M94C.*`) can host it. The wildcard profile
   carries **no** `com.apple.security.application-groups` key.
2. The upstream group `group.com.jbdotparty.Erosion.WQ` is likewise owned by the
   other team: *"An Application Group with Identifier … is not available."*
3. An explicit (non-wildcard) profile is required to authorize an app group, and
   an explicit profile requires a bundle id we can register.

Proof: signing the original bundle id **with** the app-group entitlement installs
as `0xe8008015` / *"A valid provisioning profile for this executable was not
found"*; removing the app-group entitlement from the same binary installs.

## Final state (operator choice)

Kept **variant B** (`com.sptm-lab.Erosion`, pristine upstream code + working app
group). Variant A (`com.jbdotparty.Erosion`) was installed, launched, then
uninstalled — the operator chose the group-capable build.

Final device app list:

```
Erosion       com.sptm-lab.Erosion                0.3.1     1
SPBY Helper   com.sptm-lab.SPBYHelper2            1.0       1796335783
```

## Two installs produced (during evaluation)

| # | Bundle id | Binary | Entitlements | App group | Profile |
|---|-----------|--------|--------------|-----------|---------|
| A | `com.jbdotparty.Erosion` | pristine upstream | app-id, team-id, get-task-allow, keychain | — (dropped; wildcard) | wildcard `D74384M94C.*` |
| B | `com.sptm-lab.Erosion` | pristine upstream | app-id, team-id, get-task-allow, keychain, **app-group** | `group.com.sptm-lab.Erosion` (authorized) | explicit `iOS Team Provisioning Profile: com.sptm-lab.Erosion` |

Both signed with cert sha1 `70:79:96:8F…` (identity
`7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC`), the same cert the embedded wildcard
profile lists. Both launch on 24A446:

```
Launched application with com.jbdotparty.Erosion bundle identifier.
Launched application with com.sptm-lab.Erosion bundle identifier.
```

Variant B replaces the earlier CoreMedia-port build that occupied
`com.sptm-lab.Erosion`.

## App-group note

Erosion reads its group at runtime from its own entitlement
(`WorseQuerySwift.swift`: `SecTaskCopyValueForEntitlement(… "com.apple.security.application-groups")`),
falling back to the literal `group.com.jbdotparty.Erosion.WQ`. Variant B is signed
with the authorized group `group.com.sptm-lab.Erosion`, so `worse_query` uses our
group; the upstream group name is unclaimable.

Minting the explicit profile (host-only, no device):

```
xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -configuration Release \
  -destination 'generic/platform=iOS' -allowProvisioningUpdates \
  -derivedDataPath /tmp/erosion_orig_prov/dd2 \
  CODE_SIGN_ENTITLEMENTS=<ErosionGrp.entitlements with group.com.sptm-lab.Erosion> \
  INFOPLIST_FILE=<Info.plist bundle id com.sptm-lab.Erosion> \
  PRODUCT_BUNDLE_IDENTIFIER=com.sptm-lab.Erosion PRODUCT_NAME=ErosionGrp build
# → iOS Team Provisioning Profile: com.sptm-lab.Erosion
```

Sign + install:

```
codesign --force --sign 7079968F2234ADAFC74ADFEC8A88B82B5FB8FABC \
  --entitlements <entitlements.plist> --generate-entitlement-der Erosion.app
xcrun devicectl device install app --device <DEVICE_UDID_16E> Erosion.app
```
