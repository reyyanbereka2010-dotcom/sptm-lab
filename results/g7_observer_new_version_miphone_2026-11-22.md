# G7 observer — new minimal version on MiPhone

Date: 2026-11-22  
Device: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446  
Bundle installed: `com.example.g7observer.miphone.20261122`  
Run user: uid 501

## Valid run

The new minimal observer built as arm64, passed codesign verification, and was
installed as a separate bundle. Its one-shot run completed normally with exit
code 0. The device stayed booted and no new `panic-full` or `G7Observer` crash
file appeared.

The result was:

```text
ios17observe-mini: surfaces=256 wait=10000ms uid=501
selector17 async=0x00000000 close=0x00000000
surfaces created=256 post-close messages=0
callOK=true closeOK=true
no kernel address/value interpretation performed
```

This proves reachability and a clean 10-second no-message observation. It does
not prove that no stale notification can arrive outside the bounded receive
window, so it remains **later investigation**, not a clean negative.

## Foreground-toggle attempt

For a second run, the observer launched and `com.sptm-lab.worsequery` launched
0.8 seconds later. The companion launch succeeded. The observer was then
suspended before writing a new result and remained present until it was
terminated with device PID 643. The app's result path reused the previous
run's file, so that file is not evidence for the toggle run and was not used in
the verdict.

No new panic or observer crash appeared. The toggle run is **harness-
inconclusive**, not a kernel negative or positive.

## Verdict

**G7 remains open for later investigation.** The new version is installed on
MiPhone as requested. The valid bounded observer run is a clean lifecycle
observation, but the harness's own oracle correctly refuses to close on a
zero-message window.

## Artifacts

- [new observer source](/tmp/spby-ios17-mini.cigxoR/Mini/main.swift)
- [installed build](/tmp/g7-mini-dd/Build/Products/Release-iphoneos/G7Observer.app/)
- [valid run console](g7_observer_new_version_miphone_2026-11-22/launch-console.log)
- [valid run result](g7_observer_new_version_miphone_2026-11-22/ios17observe_10s.txt)
- [toggle observer console](g7_observer_new_version_miphone_2026-11-22/launch-toggle-observer.log)
- [toggle companion console](g7_observer_new_version_miphone_2026-11-22/launch-toggle-companion.log)
- [toggle result path](g7_observer_new_version_miphone_2026-11-22/ios17observe_toggle.txt)

The toggle result path is retained only to show the stale-file hazard. It is
not a fresh toggle transcript.
