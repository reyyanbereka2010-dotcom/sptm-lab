<!--
[INPUT]: JBApp/ working tree (uncommitted: JitProbe.swift, PayloadExecutor.swift,
         SandboxProbes.swift), lab/sbx_build.sh, SPBYHelper.xcodeproj, the Xcode
         toolchain and the 16e Development provisioning profile.
[OUTPUT]: this receipt — the working tree builds for Release-iphoneos with the
          stripped (ANE-less) entitlements, refuting the "unbuildable WIP" note.
[POS]: host-only build verification for the sandbox-escape lane. It does not
       install, launch, or touch the device.
-->

# Working-tree SPBYHelper build check — 2026-12-11

## Claim

**The current JBApp working tree builds [O].** The CLAUDE.md note that the tree is
an "unbuildable WIP (missing `DnnotifyRace`/`PtmxKqueueRace` sources)" is stale: both
symbols are defined in-tree.

```text
$ grep -n 'enum DnnotifyRace\|enum PtmxKqueueRace' JBApp/SSHServer.swift
14310:enum DnnotifyRace {
14316:enum PtmxKqueueRace {
```

## Command (the documented path)

```text
$ bash lab/sbx_build.sh /private/var/.../opencode/sbx_build_check
== stripped entitlements (ANE dropped; app-sandbox=false kept; app group='group.com.sptm-lab.sbx')
== bumped Info.plist
   CFBundleVersion=1797010506
** BUILD SUCCEEDED **
APP=.../sbx_build_check/dd/Build/Products/Release-iphoneos/VTDraw.app
```

`sbx_build.sh` is build-only (no install, no launch). It overrides
`CODE_SIGN_ENTITLEMENTS` with a copy dropping `com.apple.ane.iokit-user-access` and
bumps `CFBundleVersion`, so a stock `SPBYHelper.entitlements` build is unaffected.

## What this verifies, and what it does NOT

- Verifies [O]: the three uncommitted edits compile — `JitProbe.swift` +
  `PayloadExecutor.swift` (the `sys_icache_invalidate` / `jitFlushICache` dedup) and
  `SandboxProbes.swift` (the `matrix` sweep + `ioProof` helper).
- Does NOT verify: any runtime behavior. The `.app` was not installed or launched.
  A device probe is a separate, operator-gated step.

## Doc correction

`CLAUDE.md` "Commands" note updated to match: the tree builds via `lab/sbx_build.sh`;
`lab/krw_build.sh` still pins commit `cacdf228` for harness reproducibility (that pin
is not a build workaround). The stock `SPBYHelper.entitlements` build still stops on the
ANE key — unchanged.

## Verdict

Working tree: **builds**. kread/kwrite gates: unchanged (`NONE`). No device activity.

## Next concrete step

If a fresh `sbmcm`/`matrix` device run is wanted, install this signed tree with the
16e UDID `<DEVICE_UDID_16E>` — pending explicit operator go-ahead.
