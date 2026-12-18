# SPBY Helper (iPhone app)

> **Active target (branch `ios-26.4.1-t8140-root-16e`):** iPhone 16e
> (`iPhone17,5`, `t8140` / A18, iOS 27.0.1 / `24A446`, `AiPhone`, UDID
> `<DEVICE_UDID_16E>`). This helper is shared across branches; the
> `sptm_jb.py` / `sptm_core.py` drivers referenced below live on the
> sibling/archived `ios-27.0.1-t8110-iphone14,6` branch.

The on-device half of the sptm_jb tool: the "helper friend living inside
the phone", plus big buttons and a robot diary.

## Put it on your iPhone (free, no paid account needed)

1. On your Mac, open Xcode -> File > New > Project > iOS > App.
2. Name it `SPBYHelper`, interface SwiftUI, language Swift.
3. Delete the generated ContentView.swift, then drag the four files from
   this folder (JBAppApp.swift, ContentView.swift, Agent.swift,
   Info.plist) into the project; tick "Copy items if needed" and your
   app target. If Xcode already generated an Info.plist, instead copy
   the NSLocalNetworkUsageDescription key in via the target's Info tab.
4. Signing & Capabilities: pick your personal team.
5. Plug in the iPhone, select it at the top of Xcode, press Run.
   First time only: on the phone, allow the developer under
   Settings > General > VPN & Device Management.
6. A free Apple ID signs the app for 7 days — press Run again to refresh.

## Use it

1. Open SPBY on the iPhone and press **Jailbreak**. That's it — no
   computer needed. Everything runs on the phone: the app drives its own
   helper over loopback, replaying the same stage sequence that
   `sptm_jb.py` used to drive from the Mac.
   - stage A: preflight (device + helper checks)
   - stage B: secret knock (in-app only — **not** kernel exec; see `docs/OPERATIONAL_TRUTH.md`)
   - stage C/D: become the boss / make it stick — stage C runs the
     on-device exploit core (`ExploitCore.swift`, the §4A–§4D/§6 trial loop
     of `sptm_core.py`): canary → groom → fire → verdict campaign with a
     real mmap canary buffer and a real `madvise(MADV_FREE)` PT-churn
     groom. The fire path can drive real device clients (VideoToolbox
     `RequireHardware` decode through dart-avd, or a Metal/AGX blit); it
     falls back to a modeled app-mmap-churn client when the hardware
     preflight fails, and the report's `hardware_measurement` flag records
     which one actually ran — never assumed. Recorded on-device campaigns
     so far found **0 hits**; stage D records that the §4E write path is
     not implemented — nothing is faked
   - stage E: tweaks — stages an example tweak and reports the loader
     status (the loader starts injecting when the exploit core lands)

   The Mac tool still works for development (optional):

       python3 sptm_jb.py --app-host <phone ip>

2. The kernel patches (code-signing validation, launchd env) wait for
   the exploit core; the "Tweaks" card shows how many tweak files are
   staged.

## Stage E on the Mac (no device needed for the config bits)

    python3 sptm_jb.py --tweak-dylib example.dylib   # register a tweak
    python3 sptm_jb.py --tweak enable example        # or disable
    python3 sptm_jb.py --list-tweaks                  # show what is staged
