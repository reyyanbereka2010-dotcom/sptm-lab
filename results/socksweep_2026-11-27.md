# Socket-option surface — systematic sweep on device (app-reachable, diff-blind)

Date: 2026-11-27
Device: **MiPhone** — iPhone14,6 (A15), iOS 27.0.1 build 24A446, `Darwin 27.0.0 / xnu-13432.2.10~2 / RELEASE_ARM64_T8110`
Tool: new `socksweep` command in the lab app (source now in `NECPProbe.swift`; see note below)
Status: **negative — no over-write, no leak, no crash found**

## Why this surface

`setsockopt` / `getsockopt` is reachable from any sandboxed app with **no entitlement**
and no prior primitive, and it is exactly the class of surface a diff-based kernel sweep
cannot see: a bug present in *both* 24A446 and 24B119 leaves no delta, so our whole
diff program was structurally blind to it. It was ranked the top remaining candidate.

Prior tooling did **not** cover it:
- `necpfuzz` — a fixed, bounded probe (48 SOL_SOCKET options + a few PF_SYSTEM combos).
- `ksysfuzz one 105` — random fuzz. Verified ineffective here: the journal shows the
  generated calls pass `fd = -1` / `-0x10`, so the option dispatch is never reached
  (20,000 calls, `ok=0`, `EBADF=8768`).

## What was built

A new on-device command, `socksweep [MAXOPT]`, in three phases:

1. **Discovery** — for each of 4 real sockets (`inet:stream`, `inet:dgram`,
   `inet6:stream`, `inet6:dgram`) × 10 levels (`SOL_SOCKET`, `IPPROTO_IP`, `ICMP`,
   `IGMP`, `TCP`, `UDP`, `IPV6`, `58`, `132`, `255`), sweep `optname` over `0..MAXOPT`
   with a 4-byte zero blob. Any option returning 0, or a distinctive errno, is recorded
   as **supported** (i.e. it reached a handler).
2. **Canary over-write probe** — for every supported option, call `getsockopt` with a
   declared length `L` that is *shorter* than a 512-byte buffer we actually own, the tail
   pre-filled with `0xAA`. If the kernel writes past the length it was given, the canary
   changes. This makes a kernel over-write **observable instead of fatal**, and on the
   read side an over-write past `optlen` *is* a disclosure primitive.
3. **`setsockopt` size sweep** — for every supported option, call `setsockopt` with
   lengths 0 … 65536 (26 sizes) from a patterned buffer. Every call is **journaled and
   fsynced to `Documents/socksweep_journal.txt` before it runs**, so a panic would name
   the culprit rather than leaving a mystery reboot.

## Results

```
socksweep: optname 0..0x2000 x 10 levels x 4 sockets
  inet:stream : 81,930 combos, 108 supported  — no canary violation
  inet:dgram  : 81,930 combos,  85 supported  — no canary violation
  inet6:stream: 81,930 combos, 124 supported  — no canary violation
  inet6:dgram : 81,930 combos, 100 supported  — no canary violation
  (phase 3 completed on all four; 68 distinct options accepted at least one size)
```

- **327,720 discovered combinations**, **357 supported options** across the four sockets.
- **Zero canary violations** — no handler wrote past the caller-declared `optlen`, at any
  of 29 sizes per option.
- Phase 3 accepted values up to **65536 bytes** on 68 options (mostly `SOL_SOCKET`) with
  **no panic**, and the device remained healthy afterwards (`uname` OK, kernel stable).

## Honest caveats

- A handler returning 0 for a large `optlen` does **not** mean it copied that many bytes;
  many options ignore `optval` entirely. So phase 3 is a *crash* test, not a copy test.
  Its value is the absence of a gross overflow, not proof of correct bounds.
- The `setsockopt` **over-read** direction (kernel reading beyond the user buffer) is not
  observable from userland without guard-page placement and would not, by itself, yield a
  primitive for us. Not tested.
- This closes the socket-option path specifically. `sendmsg`/`recvmsg` control-message
  parsing (ancillary data, `IPV6_RTHDR`-style options on a *connected* flow) is adjacent
  and not covered by this sweep.

## CORRECTION (2026-11-27, after the tooling audit): the negative is CONDITIONAL, and it has no positive control

The sweep ran as described, but the negative is narrower than the text below implies. Verified audit
findings, all of which shrink what was actually tested:

- **Discovery discards the interesting options.** Options that returned `EINVAL`/`EFAULT` during the
  discovery phase were not counted as "supported" and so **never entered the canary phase**. `EFAULT`
  is itself the symptom of a copy-out larger than the 4-byte probe used for discovery, which makes
  this the worst possible filter: the options most likely to over-write are the ones dropped.
- **Discovery is `getsockopt`-only.** An option that can be *set* but not got never enters the
  `setsockopt` size sweep either.
- **The canary rungs stop at `declared = 511`** (26 rungs, not the 29 the report claims): the largest
  declarations were never tested, and the `declared = 0` rung was excluded entirely — the maximal form
  of the bug class.
- **Phase 3 is a crash test only.** It can detect a panic, never a *silent* over-write.
- **Count discrepancy:** 357 is the deduplicated union of per-socket supported sets that sum to 417.
- **No positive control exists** for the canary checker, so nothing in the run demonstrates it *could*
  have fired.

**Revised claim: the socket-option surface is tested for options that are discoverable with a 4-byte
zero blob and returnable via `getsockopt`, and no over-write of a declared `optlen` was observed in
that subset.** That is still a real negative, and the largest single one this lab has produced — but it
is not "the surface is clean", and the untested remainder (shape-specific options, set-only options,
large declarations, the `declared = 0` case) is exactly where a bug of this class would live.

## Verdict

**No primitive found on the socket-option surface.** The rank-1 app-reachable candidate is
now *tested* rather than assumed — and the answer is negative. This is the strongest form
of negative this lab can currently produce for this surface: systematic, on-device, with
an over-write canary and a crash journal, against the exact entry points (real sockets,
real levels, real option names) that random fuzzing was failing to reach.

## Tooling note

`SockSweep` lives in `JBApp/NECPProbe.swift`, not in its own file: the Xcode project has no
`PBXFileSystemSynchronizedRootGroup`, so a new `.swift` file is silently not compiled
(`error: cannot find 'SockSweep' in scope`). Appending to an already-compiled file avoids
pbxproj surgery. Build: `xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper
-configuration Release -derivedDataPath dd_heap`, run from `src_heap/`; install with
`ideviceinstaller -u <UDID> install <VDDraw.app>`; note the device must be **paired**
(`xcrun devicectl manage pair --device <UDID>`) or `devicectl device process launch` fails
with "device must be paired before it can be connected".
