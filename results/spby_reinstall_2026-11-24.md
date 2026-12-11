# SPBY Helper reinstall — 2026-11-24

**State: installed ✅ launched ✅ SSH reachable at 127.0.0.1:2224 ✅**

- Built app: `/path/to/sptm-lab/build/spby_reinstall_2026-11-24/VTDraw.app`
  (canonical copy of the signed build output, also at
  `/Users/USER/.hermes/cache/scratch/spby_verify/dd_signed/Build/Products/Release-iphoneos/VTDraw.app`)
- Bundle id: `com.sptm-lab.SPBYHelper2` (product name `VTDraw`, display "SPBY Helper")
- Device: MiPhone `<DEVICE_UDID_14_6>` (iPhone14,6, iOS 27.0.1)

## Why a rebuild was needed

- The app was not installed (`ideviceinstaller … list` had no `com.sptm-lab.SPBYHelper2`); the
  previous free-provisioning signature had expired.
- `JBApp/` at HEAD was incomplete: commit `14046d00` ("STATUS 400", 2026-11-17) had deleted every
  app source except `SSHServer.swift`, the 4 C headers, `README.md`, `Assets.xcassets`, and had
  deleted `project.pbxproj` + `project.yml`. Nothing in the repo could build.

## What was done

1. **Restored the last complete source set from git** (`14046d00^` = `cacdf228`): every
   `JBApp/*` file (Swift, C, headers, Info.plist, entitlements, bridging header, assets),
   `project.yml`, and `SPBYHelper.xcodeproj` were written back to disk via
   `git ls-tree`/`git show` loops (now untracked additions in the repo).
   The newer working-tree `JBApp/SSHServer.swift` (Nov 21 WIP with a `kernleak` command) was
   **kept** — but it does **not** compile (it references symbols whose companion files were never
   committed: `DnnotifyRace`, `PtmxKqueueRace`, `IokMapperProbe`, `AVEHEVCProbe`,
   `AVEKernelWriter.dpb*/ntl*/hevc*/avc*/fireSetterOnly`, `DecmpfsSweep.groomPipeSweep/OolSweep`,
   a changed `ShadingProbe` call signature, `Darwin.csops`, an `Int`/`Int32` mismatch). It was
   not installed.
2. **Verified the buildable recipe with the lab's own script**
   (`lab/kc/verify_app_build.sh`, which applies the documented 1-line fix — de-privatising
   `c_proc_pidinfo` in `SSHServer.swift`, required by `WqPtrRace.swift`):

   ```
   bash lab/kc/verify_app_build.sh "14046d00^" <scratch>   → BUILD SUCCEEDED, 0 errors
   ```

3. **Signed Release build** (same recipe, signing enabled):

   ```
   cd <scratch>/src && xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
     -configuration Release -destination 'generic/platform=iOS' \
     -allowProvisioningUpdates -derivedDataPath <scratch>/dd_signed build
   → ** BUILD SUCCEEDED **
   ```

   Signing: `Apple Development: researcher@example.invalid (HWF8Y86594)` +
   `iOS Team Provisioning Profile: *` (12e441c0-f9ad-4e0f-9740-448afc3eb1b5, team `D74384M94C`,
   expires 2027-09-19). Entitlements identical to the previously working archive.
   (No credentials were invented or requested; automatic signing resolved from the existing
   Xcode account/keychain state.)
4. **Install** (ideviceinstaller 1.2 subcommand syntax; `-i` is the old form):

   ```
   ideviceinstaller -u <DEVICE_UDID_14_6> install build/spby_reinstall_2026-11-24/VTDraw.app
   → Uploading VTDraw.app package contents... DONE. / Install: Complete
   ```

5. **CoreDevice pairing** (devicectl reported "must be paired"):

   ```
   xcrun devicectl manage pair --device <DEVICE_UDID_14_6>
   → MiPhone <DEVICE_UDID_14_6> (UDID)  available (paired)
   ```

6. **Launch** (auto-starts the agent + SSH server via `-startHelper`, per ContentView.onAppear):

   ```
   xcrun devicectl device process launch --device <DEVICE_UDID_14_6> \
     --terminate-existing com.sptm-lab.SPBYHelper2 -- -startHelper
   → Launched application with com.sptm-lab.SPBYHelper2 bundle identifier.
   ```

   Live process confirmed: pid running `/private/var/containers/Bundle/Application/
   FBEE0851-F7C5-4D7D-8D3F-C66BBA764506/VTDraw.app/VTDraw`.

## Verified on device (Mac → existing iproxy :2224 → in-app SSH server)

```
$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "uname -a; id"
[spby] /bin/sh unavailable (posix_spawn EPERM) — built-in interpreter active
Darwin
    (built-in interpreter executes one command per line; "-a;" is not a "-a" token,
     so this compound form degrades to bare `uname` → "Darwin". /bin/sh spawn is denied
     (posix_spawn EPERM), so all commands run in the app's built-in interpreter.)

$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "uname -a"
Darwin localhost 27.0.0 Darwin Kernel Version 27.0.0: Thu Aug 13 21:40:46 PDT 2026;
root:xnu-13432.2.10~2/RELEASE_ARM64_T8110 iPhone14,6

$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "id"
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)
```

## Notes

- The app runs and answers over the pre-existing `iproxy 2224 2224` tunnel; the tunnel was not
  touched. `/bin/sh` remains unavailable (posix_spawn EPERM) — expected; the built-in
  interpreter is the working path.
- The installed build is `14046d00^` sources + the `c_proc_pidinfo` visibility fix (applied in the
  build tree only). The repo's working-tree `SSHServer.swift` (Nov 21 WIP) is preserved untouched
  but is not buildable as-is.
- Repro: re-run `lab/kc/verify_app_build.sh "14046d00^" <scratch>` for an unsigned check, then
  the same tree with signing enabled; or rebuild in `SPBYHelper.xcodeproj` after restoring.
- Nothing under `lab/` or `results/` was modified except this report; no flash/restore/reboot.
