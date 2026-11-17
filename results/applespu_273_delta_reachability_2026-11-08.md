# AppleSPU 27.3-only delta reachability check — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

## Static comparison

The three-way IPSW comparison (`24A446 == 24B119`, changed in `24C5037i`)
reported four AppleSPU guard candidates. The two larger candidates map in the
24A446 image to internal packet/firmware helpers at:

* `0xfffffff009266214` (24B119 `0xfffffff00929f5fc`, 27.3 adds a post-length
  upper-bound branch)
* `0xfffffff00928add0` (24B119 `0xfffffff0092c41b8`, 27.3 adds
  `subs x9, x8, #0xc; b.lo` before the copy path)

The other two map to `0xfffffff0092775a0` and `0xfffffff009286fb0`; they are
small internal helpers, not entries in an `IOExternalMethodDispatch` table.
`handler_scan.py` found zero indexed-store dispatch handlers for
`com.apple.driver.AppleSPU` in the 24A446 kctriage inventory.

## Live reachability

The full live registry census found 20 app-openable class/type pairs. The
AppleSPU interface children from the device tree (`AppleSPUAppInterface`,
`AppleSPUHIDInterface`, and their named nodes) were not app-openable. The only
app-openable SPU-family classes were the generic type-2 drivers below:

```text
AppleSPUHIDDriver        sel 0/1/2 reached; 1800 calls; no variable input
AppleSPUButtonDriver     sel 0/1/2 reached; 1800 calls; no variable input
AppleSPUCT709            sel 0/1/2 reached; 1800 calls; no variable input
AppleSPUMesaDriver       sel 0/1/2 reached; 1800 calls; no variable input
AppleProxHIDEventDriver  sel 0/1/2 reached; 1800 calls; no variable input
```

Each returned the same shape: selector 0 `0xe00002c5`, selector 1 `0`, and
selector 2 `0xe00002cd`. No panic, reset, kernel read/write, credential
mutation, or unexpected identity transition occurred. A direct post-check
still reported `uid=501 euid=501 gid=501`; `setuid(0)` returned EPERM.

Conclusion: the 27.3-only AppleSPU changes are not an app-reachable uid-0
primitive on the 24A446 A15 target. The evidence is a reachability negative,
not a claim that the internal firmware helpers are bug-free.
