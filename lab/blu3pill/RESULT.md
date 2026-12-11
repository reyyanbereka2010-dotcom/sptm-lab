# Blu3P1llXscap3 v13.1 — on-device test, iPhone 16e (26.4.1 / 23E254)

Target: iPhone17,5, iOS 26.4.1 (23E254), arm64e, Developer Mode on.
Build: `xcodebuild -destination id=<DEVICE_UDID_16E>`, iOS Team profile.
Artifact: `build/Build/Products/Debug-iphoneos/Blu3Pill.app` (bundle `com.sptm-lab.Blu3Pill`).
Harness: `-autorun` starts `Engine.run()`; app exits 1 s after the run finishes.
Device stayed booted after both runs; no panic.

## Run 1 — original constants (`run1.log`)

```
[+] IOSurfaceRoot: 0x6a43
[+] ★ STALE-READ HIT #1 at groom #0!
[+] ★★★ KERNEL LEAK: 0xfffffe003a354000 ★★★
[+] ★ STALE-READ HIT #2 at groom #1!
[+] ★★★ KERNEL LEAK: 0xfffffe0050098000 ★★★
[+] ★ STALE-READ HIT #3 at groom #2!
[+] ★★★ KERNEL LEAK: 0xfffffe0037a28000 ★★★
[PHASE 2] Calculating KASLR...
[+] ★ KASLR slide = 0x33350000
[+] ★ Kernel base = 0xfffffe003a354000
[PHASE 3] Testing arbitrary read...
[+] ★★★ ARBITRARY READ WORKS! Value: 0x0 ★★★
[PHASE 4] Finding our process...
```

Hit n equals `vCandidates[n]` — the value the groom just wrote into the
fake struct at `fake[0x20]`. `kernelBase` is that same value by construction:
`0xfffffe003a354000 - 0xfffffe0007004000 = 0x33350000`.

`kread(kbase)` returned `0x0`; the code treats non-nil as success.
`findOurProcess` then failed inside `kread`, silently, and the app exited.

## Run 2 — sentinel constants (`run2_sentinel.log`)

Control patch: `control/sentinel_candidates.patch` (candidates replaced by
`0x414243440000000N`, hit log prints the readback offset).

```
[+] IOSurfaceRoot: 0x6a23
[+] ★ STALE-READ HIT #1 at groom #0!
[+] ★★★ KERNEL LEAK: 0x4142434400000001 at rb offset 0x20 ★★★
[+] ★ STALE-READ HIT #2 at groom #1!
[+] ★★★ KERNEL LEAK: 0x4142434400000002 at rb offset 0x20 ★★★
[+] ★ STALE-READ HIT #3 at groom #2!
[+] ★★★ KERNEL LEAK: 0x4142434400000003 at rb offset 0x20 ★★★
[PHASE 2] Calculating KASLR...
App terminated due to signal 5.
```

Offset `0x20` is exactly where the payload is written. The "leak" is the
input echoed back by selector 51.

Crash: `Blu3Pill-2026-12-02-220522.ips`, `EXC_BREAKPOINT` / `SIGTRAP`,
faulting frame symbolicated to `Blu3PillXscap3.swift:328`:

```swift
let slide = (first - self.UNSLID_BASE) & ~UInt64(0x3FFF)
```

Swift traps on the unsigned underflow because the sentinel is below
`UNSLID_BASE`. The author used `&+` on the next line but plain `-` here.

## Verdict

The app builds, installs, opens IOSurfaceRoot, and selector 0 returns a
surface id. The rest is not a primitive:

1. "Kernel leak" = readback echo of the fake struct at `fake[0x20]`.
2. "KASLR" = arithmetic on that echo.
3. "Arbitrary read" accepts `0x0`; no address or pointer validation.
4. No write primitive exists; `getRoot()` only reads `cred->uid` and then
   prints ROOT.
5. `PROC_NEXT_OFFSET = 0x8` walks `p_list.le_prev`; `le_next` is `+0x0`.
6. `ALLPROC_OFFSET` is text-base relative while `UNSLID_BASE` is the data
   base; offsets are for a different build than 23E254.

Not working. No kernel memory was read on the device.
