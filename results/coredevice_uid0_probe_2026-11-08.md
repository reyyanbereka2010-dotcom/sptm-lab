# CoreDevice uid-0 probe — 2026-11-08

Target: iPhone14,6 / iOS 27.0.1 / 24A446.

The repository's `lab/core_device_spawn.py` was made compatible with the
current host Python by allowing a current-environment `pymobiledevice3` rather
than forcing the stale Python 3.9 site-packages directory. The physical device
advertises `com.apple.coredevice.feature.spawnexecutable`.

Two root-user encodings were tested against that feature:

1. `user={"uid": XpcUInt64Type(0)}` → `Expected to find key shortName.`
2. `user={"shortName": "root"}` → CoreDevice error code 5,
   `NSDebugDescription: This operation cannot be performed.`

The same service also rejects `listroots` with code 5. No root process was
created and the SPBY app remains uid 501. This is a developer-service
capability check, not a kernel exploit or ucred transition.
