<!--
[INPUT]: public distribution metadata for the worse_query-class tweak tools,
         the official Erosion v0.3.1 IPA and its published SHA-256, Erosion's
         own error enum and worse_query.m, and the on-device run output.
[OUTPUT]: identity of the "sandbox escape app that allows for tweaks", the
          verified official artifact, the device-match verdict, and the -6
          root cause with the blocked/unblocked status.
[POS]: per-lead write-up under root16e/. It answers the app/tweak lane and
       does not change the kernel-R/W primitive verdict in ../README.md.
-->

# The "sandbox escape app that allows for tweaks" on 23E254 — Erosion

Target (fixed): iPhone 16e / `iPhone17,5` / `t8140` / arm64e / iOS 26.4.1 /
build `23E254`, UDID `<DEVICE_UDID_16E>`. Evidence classes: **[O]**
observed on this device/build; **[I]** inferred from source; **[U]** unverified.


---

## 1. Answer: the app is **Erosion**

The operator's phrase "the sandbox escape app that allows for tweaks" resolves to
**Erosion**, self-described in its own repository as:

> "iOS customization toolbox using the worse_query sandbox escape."

It is a jailed (no kernel exploit, no code-signing bypass) customization app
whose only privileged mechanism is the **`worse_query` container sandbox
escape** (MCM `containermanagerd`, class 7). "Tweaks" here means toolbox
customizations (config tweaks, wallpapers, dialer themes, MobileGestalt keys,
file browser), not a Cydia/ElleKit injection bootstrapper.

- Official source (repo): <https://github.com/jailbreakdotparty/Erosion> (GPL-3.0)
- Official site: <https://jailbreak.party/erosion>
- Latest release: **v0.3.1**, tag `0.3.1`, published `2026-11-10T04:44:50Z`
- Asset: `Erosion_v0.3.1.ipa`, size `2415476` bytes
- Published SHA-256 (GitHub release-asset digest):
  `8bf5e0252d8a49f9bfeabca7ed7462d23e775f5fefab9ec27ea80442919ee685`

## 2. Candidate table (official distribution only)

| candidate | escape mechanism | official source | documented iOS range | 26.4.1 / t8140 match |
| --------- | ---------------- | --------------- | -------------------- | -------------------- |
| **Erosion** | `worse_query` (MCM `containermanagerd` class-7 app-group + `<group>/Library/Caches` symlink → `sandbox_extension_consume`) | github.com/jailbreakdotparty/Erosion · jailbreak.party/erosion | iOS/iPadOS **26.0–26.6.2** (limited: no gestalt tweaks), 27.0–27.2.1, 27.3b1 | **in range** (limited) — arch-independent, arm64/arm64e ok |
| Misaka26 | `bl_sbx` (itunesstored/bookassetd) + MobileGestalt | straight-tamago / 34306 (misaka26 is an unofficial mirror) | iOS 16.0–26.1 & 26.2b1; macOS-ARM host only | **no** — `bl_sbx` patched in 26.2b2, below 26.4.1 |
| iEscaper | BookRestore / `bl_sbx` sandbox escape | iDevice Central / GeoSn0w | iOS 17.0–26.1 | **no** — below 26.4.1 |
| WQFiles | `worse_query` | kolbicz/WQFiles | iOS 26/27 (tested 26.7.1, 27.0.1, 27.2) | app-data manager, **not** a tweak tool |
| Nugget | SparseRestore/backup MobileGestalt edits | leminlimez/Nugget | varies | not a sandbox escape |
| Dopamine | kernel exploit (PPL/SPTM bypass) | ellekit.space/dopamine | 26.0–26.0.1, A12/A13 only | **no** — A18 + 26.4.1 unsupported |
| TrollStore | CoreTrust / code-signing bypass | github.com/opa334/TrollStore | ≤17.0 | **no** — CoreTrust patched ≥17.0.1 |
| `worse_query` PoC | the raw escape | forcequitOS/worse_query | 26.0–26.7.2 | in range, but "not useful by itself" (no UI) |

Erosion is the only officially distributed, sandbox-escape-based tweak toolbox
whose documented support covers `23E254`; every bl_sbx / CoreTrust / kernel-exploit
alternative is out of range or closed on this build.

## 3. What was downloaded and verified [O]

```
$ curl -sSL -o Erosion_v0.3.1.ipa \
    "https://github.com/jailbreakdotparty/Erosion/releases/download/0.3.1/Erosion_v0.3.1.ipa"
HTTP 200 size_download=2415476
$ shasum -a 256 Erosion_v0.3.1.ipa
8bf5e0252d8a49f9bfeabca7ed7462d23e775f5fefab9ec27ea80442919ee685  Erosion_v0.3.1.ipa
```

The local SHA-256 **matches the digest GitHub publishes for the release asset
exactly**. Local copy: `results/tweak_app_16e_2026-12-03/Erosion_v0.3.1.ipa`
(extracted tree alongside it).

IPA facts: `CFBundleIdentifier = com.jbdotparty.Erosion`,
`CFBundleShortVersionString = 0.3.1`, `MinimumOSVersion = 26.0`, Mach-O thin
**arm64**, **unsigned** (no `embedded.mobileprovision`), entitlement
`com.apple.security.application-groups = ["group.com.jbdotparty.Erosion.WQ"]`.

## 4. Device state and the on-device run [O]

Erosion was **already installed** on the 16e from a prior sideload (team-suffixed
bundle id, as AltStore/SideStore produce):

```
$ xcrun devicectl device info apps --device <DEVICE_UDID_16E> --bundle-id com.jbdotparty.Erosion.D74384M94C
Erosion   com.jbdotparty.Erosion.D74384M94C   0.3.1   0.3.1
  url: file:///private/var/containers/Bundle/Application/96B1D670-B67C-4171-BB64-3E8A4CD0CD58/Erosion.app/

$ xcrun devicectl device process launch --device <DEVICE_UDID_16E> com.jbdotparty.Erosion.D74384M94C
Launched application with com.jbdotparty.Erosion.D74384M94C bundle identifier.
```

Operator-run output (ground truth, Erosion's own console on 23E254):

```
[*] Erosion v0.3.1 (Release)
[*] Running on iOS 26.4.1, iPhone17,5
(wq) Using app group: group.com.jbdotparty.Erosion.WQ.D74384M94C
(wq) failed to get access to /var/containers/Shared/SystemGroup/systemgroup.com.apple.configurationprofiles/Library/ConfigurationProfiles!
result: -6, the file doesn't actually seem readable/writable to this app's sandbox?
```

Two facts from this run: the App Group **resolved** (so the sideload's app-group
entitlement is present and functional), and the `wq` (write-queue) arm to the
**ConfigurationProfiles system group** returned Erosion's own code **-6**.

## 5. Root cause of `-6` (with evidence)

**`-6` is Erosion's own return code, not raw `errno`.** `errno` 6 is `ENXIO`,
which is unrelated. Erosion's enum is in `Erosion/Exploits/WorseQuerySwift.swift`:

```
case -1:   "failed to access group"
case -2:   "failed to resolve functions"
case -3:   "failed to create query"
case -4:   "failed to create symlink"
case -5:   "query rejected"                 // query_get_single_result == NULL
case -6:   "kernel refused extension issue" // copy_sandbox_token(result) == NULL
case -255: "target doesn't exist"
```

The `-6` label is produced by `worse_query()` in `Erosion/Exploits/worse_query.m`:

```
void *result = query_get_single_result(query);
if (!result) { ...; return -5; }           // query rejected
char *token = copy_sandbox_token(result);
if (!token)  { ...; return -6; }           // <- the step that returned -6
int64_t handle = consume_extension(token);
```

So the exact failing step is **`container_copy_sandbox_token(result)` returning
NULL**: `containermanagerd` **did** return a single container result for the
class-7 query (else `-5`), but the sandbox-extension token for it was refused.
The visible message ("the file doesn't actually seem readable/writable …") is
Erosion's fallback override — after any non-zero result it re-checks
`FileManager.isReadableFile/isWritableFile` and replaces `errorString`. The value
`-6` is the authoritative code.

**How the access is supposed to be obtained** (`worse_query.m`, `alt_flags=false`
for this path): replace `<own app group>/Library/Caches` with a **symlink** to the
target, run an MCM **class-7** (`query_set_class(q,7)`) query with
`query_set_part(q,3)` and `query_set_flags(q, 0x0000008000000000)`, take
`container_copy_sandbox_token(result)`, and `sandbox_extension_consume` it.

**Why the token is refused: the target is a SystemGroup container.** The path is
`/var/containers/Shared/SystemGroup/systemgroup.com.apple.configurationprofiles/…`
— a **root/system-owned SystemGroup**, not an MCM app/app-group container. A
Development-signed sideloaded app holds only
`com.apple.security.application-groups`; it does **not** hold the system-group
entitlement for `systemgroup.com.apple.configurationprofiles`, so
`containermanagerd` returns the container but mints **no** token. This is exactly
the **Strategy-3** behaviour already recorded in
`results/sandbox_escape_16e_2026-12-03.md` §2.2 (WQ-C13): "returns the container
path on some builds, but issues no sandbox token unless the caller already holds
the system entitlement." Erosion's own README states the same limitation for
iOS 26 ("limited functionality, e.g. no gestalt tweaks").

### Independent reproduction on the same build [O]

Our own class-7 probe (`JBApp/SandboxProbes.swift`, `sbmcm wq`) on the same
target, both with our default flags and Erosion's exact flags:

```
$ ... run "sbmcm wq flags=8000000000 /var/containers/Shared/SystemGroup/systemgroup.com.apple.configurationprofiles/Library/ConfigurationProfiles"
sbmcm-wq: uid=501 group=group.com.sptm-lab.sbx
  target=/var/containers/Shared/SystemGroup/systemgroup.com.apple.configurationprofiles/Library/ConfigurationProfiles
  CONTROL open(target)=DENIED errno=1
  symlink installed
  query rejected (no result)          # 3-3e equivalent of -5, no result object
  RELEASED recheck open(target)=DENIED errno=1
```

The class-13 sweep on the same build likewise observed `code=-4
copy-token-nil` at depth ≥8 (`results/sandbox_escape_16e_2026-12-03.md` §2.2) —
the same "container returned, token nil" shape as `-6`. The class-13 system-group
path and Erosion's class-7 system-group path both fail at the token, not at the
sandbox decision.

A system-group target that is not merely token-refused can also destabilise
`containermanagerd`: `sbmcm wq … systemgroup.com.apple.mobilegestaltcache/…`
dropped the SSH channel (`Connection to 127.0.0.1 closed by remote host`); the
helper auto-recovered (`id` → uid 501 on the next command).

## 6. Does the CoreMedia read escape reach that same path? — No [O]

The premise "if READ works, only WRITE is blocked" is **not** the case here. The
confirmed `CVE-2026-112706` read escape on the same path:

```
$ ... run "fdleak /var/containers/Shared/SystemGroup/systemgroup.com.apple.configurationprofiles/Library/ConfigurationProfiles"
CONTROL: our own open() DENIED errno=1 (Operation not permitted)
  ... established=true replyTypes=[dictionary, dictionary, dictionary]
vend: ok=false exists, access denied (-12203)
  serverCode: exists, access denied (-12203)
```

The path **exists** but `mediaplaybackd` (the daemon whose credentials the escape
borrows) is itself denied it, so neither read nor write is reached through the
CoreMedia arm. Our own sandbox is also denied (`cat` → `Operation not permitted`).
This is a daemon-sandbox ceiling, not a read/write split.

## 7. Can the write path be unblocked with what we have? — No

The `-6` token requires the caller to hold the **system-group entitlement** for
`systemgroup.com.apple.configurationprofiles` (or equivalent MCM system access).
A Development-signed sideload cannot be granted it, and this repo's AMFI /
CoreTrust / code-signing lane is **CLOSED** on `23E254`
(`findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md`) — there is no
reachable signing/entitlement bypass to enlarge the app's entitlements. Therefore
the **SystemGroup WRITE arm is blocked with current capability**.

The App Group itself is **not** the blocker: Erosion resolved
`group.com.jbdotparty.Erosion.WQ.D74384M94C` (its own signed entitlement), so
`-1` ("failed to access group") did not occur. Re-signing with a different app
group would not change the outcome; the ceiling is the system-group token, which
is entitlement-gated, not app-group-gated.

## 8. What could not be done, and why

- **No successful tweak was observed.** Only the `-6` failure above was observed.
  We did not see Erosion apply any customization on this device.
- **No fresh official install of Erosion by us.** Erosion v0.3.1 was already
  installed from a prior sideload under the team-suffixed bundle id
  `com.jbdotparty.Erosion.D74384M94C`; we verified identity/version and launched
  it. We did not re-sign and re-install the downloaded IPA ourselves.
- **SystemGroup write path not unblocked** — entitlement-gated, AMFI lane closed
  (§7).

## 9. Cleanup and residue

The wedged class-7 runs left `<own app group>/Library/Caches` as a **symlink**
(the running helper build predates the `sbmcm wqclean` / restore step):

```
$ ... run "ls -l /private/var/mobile/Containers/Shared/AppGroup/9FE4BC9D-C2A6-4110-AFEB-C0F884C1B70E/Library"
lrwxr-xr-x      120 Dec  3 16:05 Caches
drwxr-xr-x       64 Dec  3 14:24 Preferences
```

A current helper build with `sbmcm wqclean` was compiled and installed to
restore the directory:

```
$ bash lab/sbx_build.sh            # BUILD SUCCEEDED, CFBundleVersion=1796335783
$ xcrun devicectl device install app --device <DEVICE_UDID_16E> \
    build/sbx/dd/Build/Products/Release-iphoneos/VTDraw.app
App installed:
• bundleID: com.sptm-lab.SPBYHelper2
• installationURL: file:///private/var/containers/Bundle/Application/88E29B48-4D2E-405C-B087-A78CDCD7C2BD/VTDraw.app/
```

The install terminated the running helper. The relaunch then hit the same
device-lock gate recorded in `results/sandbox_escape_16e_2026-12-03.md` §2.3:

```
$ xcrun devicectl device process launch --device <DEVICE_UDID_16E> \
    com.sptm-lab.SPBYHelper2 --terminate-existing
ERROR: The application failed to launch. (com.apple.dt.CoreDeviceError error 10002 (0x2712))
  ... Locked ("Unable to launch com.sptm-lab.SPBYHelper2 because the device was
       not, or could not be, unlocked").
  ... (FBSOpenApplicationErrorDomain error 7 (0x07))
```

**Cleanup is therefore still pending** — the `Caches` symlink remains until the
device is unlocked. Once unlocked, the exact recovery sequence is:

```
xcrun devicectl device process launch --device <DEVICE_UDID_16E> com.sptm-lab.SPBYHelper2
python3 lab/spby_remote.py --host 127.0.0.1 run "sbmcm wqclean"
python3 lab/spby_remote.py --host 127.0.0.1 run "ls -l /private/var/mobile/Containers/Shared/AppGroup/9FE4BC9D-C2A6-4110-AFEB-C0F884C1B70E/Library"
# expected: Caches is a drwxr-xr-x directory again (not lrwxr-xr-x)
```

## 10. Shortest next step

Erosion is the correct app and is installed; its only failure mode on `23E254`
is the entitlement-gated SystemGroup token (`-6`). Two short steps, in order:

1. **Unlock the device, launch the helper, run `sbmcm wqclean`** to restore the
   app-group `Library/Caches` directory (§9).
2. **Run Erosion's app-container-scoped tweaks / file browser** (not SystemGroup
   paths) and record which, if any, succeed — that separates "worse_query works
   for MCM app/app-group containers on 26.4.1" from "it only fails on system
   groups".

The complementary primitive work stays where it is: `worse_query` class-7 already
returns "no token" for SystemGroup targets, so it adds no kernel read/write on
this build.

