<!--
[INPUT]: the host signing setup (`lab/sbx_build.sh` identity + the team-D74384M94C
         wildcard provisioning profile), `devicectl` to the 16e, and the public
         artifacts of Re13orn/IPA-Decrypt (release v1.2.5) and its engine
         dependency EthanArbuckle/fairplay-decrypt (commit d81d98b).
[OUTPUT]: the on-iPhone test of the IPA-Decrypt iOS build (signed, installed,
          launched on the physical 16e) and the host engine test, with the exact
          gate that blocks decryption: the 16-byte FairPlay account credential.
[POS]: answers "test it on iPhone too" for the 2026-12-11 IPA-Decrypt evaluation.
       Complements `results/trade_handover_class7_appinfo_appipa_2026-12-11.md`
       (the Bundle-read path that would supply the ciphertext).
-->

# IPA-Decrypt tested on the iPhone (16e) and on the host

**Date:** 2026-12-11 · **Device:** iPhone 16e, `iPhone17,5`, **build 24A446 (iOS 27.0.1)**
**Host:** Apple Silicon Mac, macOS 27.2.1 (26B131)
**Claims:** **[O]** observed on the named device/host, **[I]** inference

## 0. Result in one line

The iOS build of **IPA-Decrypt installs and runs on the physical 16e [O]**, and the
host engine runs [O]; but neither can decrypt here because the required input is a
**16-byte FairPlay *account* credential**, and obtaining it needs a **jailbroken
device with root SSH** (or a Mac App Store iOS-app model), which this 16e is not.

## 1. What the tool is (mechanism, not guesswork) [O]

- App: `IPA 解密`, bundle `local.ipalab.app`, v1.1.3, min iOS 16.0.
- Engine is **offline key derivation**, not a memory dump. In the on-device
  `IPADecrypt` binary: `task_for_pid` = 0 hits, `mach_vm_read` = 0 hits;
  `Unicorn` = 103 hits, `sinf`/`SINF` = 76, `SUPF` = 15, `ipatool` = 1439.
- The decrypt math (host `fairplay-decrypt/core.py`, commit `d81d98b`, matches the
  repo's pinned `d81d98b…`):
  `derive_work16(credential, sinf)` = `AES_dec(xor(credential, "0"*16), CBC(iv))`
  over the SINF `schi/priv` record, then AES over the arm64 `SUPF` page records,
  then clear `cryptid`.
- So a **credential** is a 16-byte AES key that unwraps the per-app key from the
  SINF `priv`; it is per **Apple Account** ("works with apps from the Apple Account
  it came from").
- Credential retrieval (`credential-retrieval/retrieve.py`) is a **native binary
  that needs root on a jailbroken device**: it reads `fairplayd`, `kill -TERM`s and
  restarts it, triggers an installed app's FairPlay path, and captures the derived
  credential. Not reachable at uid 501 with no kernel R/W.

## 2. On-iPhone test [O]

Release downloaded, bytes verified, re-signed, installed, launched on the 16e.

```
$ shasum -a 256 IPADecrypt.ipa
e65cf4d5b60a1a035d09f39fe9ddb4669234abe3aaac86a66787619ae1c22c5a   # == release digest
```

Re-sign (the app ships unsigned: no `_CodeSignature`, no `embedded.mobileprovision`):

- identity: `Apple Development: researcher (HWF8Y86594)` = `274012F1…` (signs VTDraw)
- profile: `iOS Team Provisioning Profile: *` = `11e0fd07-…` (team `D74384M94C`, **contains the 16e**)
- entitlements: `application-identifier=D74384M94C.local.ipalab.app`, team
  `D74384M94C`, `get-task-allow`, `keychain-access-groups`

```
$ xcrun devicectl device install app --device <DEVICE_UDID_16E> Payload/IPADecrypt.app
• bundleID: local.ipalab.app
• installationURL: …/E176028C-16F4-4A45-9091-92B66C157CA0/IPADecrypt.app/

$ xcrun devicectl device process launch --device … --console local.ipalab.app
Launched application with local.ipalab.app bundle identifier.
2026-12-11 20:38:43.688 IPADecrypt[9037:1425928] Successfully load keyboard extensions
```

Container state after launch (pulled with `devicectl device copy from`):

```
Library/Application Support/IPALab/accounts-v2.json  -> {"beta":[],"store":[]}      # no account
Library/Application Support/IPALab/jobs.json         -> 1 job: PosterLab, "本地 IPA",
                                                        state=imported, originalComplete=true
tmp/local.ipalab.app-Inbox/PosterLab.ipa             -> 5.2 MB, cryptid 0 (cleartext)
```

`Info.plist` advertises `UIFileSharingEnabled=true`, `LSSupportsOpeningDocumentsInPlace=true`,
document type "IPA 与 FairPlay 凭据" (`public.data`), and **no URL scheme** — so a file
is imported by the Files app / document-open only, and there is no headless trigger.

**On-device verdict [O]:** install + launch + file-sharing surface work; the app
has **no credential and no App Store account**, and the only IPA in its store is
already cleartext, so there is nothing for its engine to decrypt.

## 3. Host engine test [O]

```
$ git clone --depth 1 …/EthanArbuckle/fairplay-decrypt   # HEAD d81d98b (== repo pin)
$ head -c 16 /dev/zero > credential.bin
$ python3 decrypt.py ../pull/PosterLab.ipa ../pull/PosterLab.dec.ipa
ValueError: no encrypted arm64 binaries with supported SINF/SUPF
```

The pure-Python engine runs on the Mac and stops exactly at "no encrypted binaries"
— correct for a cleartext IPA (PosterLab ships no `SC_Info/*.sinf`, `cryptid 0`).
Every IPA already on the host is likewise cleartext (`HollowKnight`, `NXremote`,
`MobileHouseArrest`, `Erosion`, `PosterLab`: all `cryptid 0`, 0 `SC_Info`), so the
host has no decryption target either.

## 4. Why this is still the right engine for our goal [I]

The two halves of "tap an app → export a decrypted IPA" now have named owners:

| half | owner | state |
|---|---|---|
| read the app's **ciphertext** off the 16e | our class-7 Bundle read (`appipa`) | mint works; enumerator still 0 files |
| turn ciphertext → cleartext | `fairplay-decrypt` `derive_work16` + SUPF, or IPA-Decrypt | **[O] runs, needs a credential** |
| the **credential** | JB root SSH, or a Mac App Store iOS-app model | **not obtainable here** |

Notes:
- If the app is licensed to **our own** Apple Account, the flow can be fully
  host-side: `ipatool` (already installed, v2.8.1) downloads the IPA, then decrypt
  with a credential for that account — our Bundle read is then not needed.
- For a foreign app we do not license, no credential for that account exists to be
  had, so FairPlay holds regardless of tooling.
- The Mac-model route (IPA-Decrypt macOS / `subdiox/UnFairPlay`) is a different,
  non-convertible format; the iOS app accepts only 16-byte credentials.

## 5. Reproduce

```
TMP=/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/ipadec
curl -sL -o $TMP/IPADecrypt.ipa \
  https://github.com/Re13orn/IPA-Decrypt/releases/download/v1.2.5/IPADecrypt-iOS-1.1.3-unsigned.ipa
# unzip, embed the wildcard profile, codesign with 274012F1…, then
xcrun devicectl device install app --device <DEVICE_UDID_16E> Payload/IPADecrypt.app
xcrun devicectl device process launch --device <DEVICE_UDID_16E> --console local.ipalab.app
```
