# Tiny driver-path hunt — A15 / iOS 27.0.1 / 24A446

## Scope

This pass narrowed the 24A446→24B119 guard-delta inventory to very small
functions and one-byte/short-structure paths, then checked the corresponding
MiPhone services with the repository's bounded probes. The target remained a
sandboxed `uid=501` process; no kernel read/write or credential mutation was
attempted or observed.

## Static findings

The delta scanner reported 334 functions with an added branch-shaped guard.
The small driver-facing subset was checked by exact A/B disassembly rather
than by the scanner's pairing alone.

| Component | Old→new shape | Assessment |
|---|---|---|
| `IOMobileGraphicsFamily-DCP` | `cmp w2,#0xbc; b.ls` before the authenticated vtable call; otherwise returns `0xe00002c2` | Real selector/range hardening. No store, load, or user-controlled destination in this thunk. |
| `AppleInputDeviceSupport` | paired comparisons of two ring positions against `this+0xc34`, with a fallback path before the ring operation | Real consistency/bounds change around internal counters. Stores are fixed object fields or an internal ring slot; no user pointer reaches the destination in the reviewed body. |
| `IOUSBHostFamily` | added null checks and explicit type/descriptor validation before the small arithmetic path | Validation hardening; no kernel write-shaped instruction. |
| `AppleDiagnosticDataAccessReadOnly` | added null handling, a four-entry status check, and a one-byte state clear after the callback | Fixed-size internal callback/state handling; no attacker-sized index or destination. |
| `AppleOLYHAL` / `IOAudioCodecs` | small guard-delta matches, but the relevant fixed-size checks and copy bounds already exist in A446 | Pairing false positives / refactoring, not a newly exposed A446 write primitive. |

The existing app-openable dispatch audit still finds only the known ANE and
AppleFirmwareKit indexed-store shapes. The AFK service is absent on this A15
registry, and the ANE path is blocked before the program mapping stage. The
same-version sandbox registration array remains kernel-internal: its index is
an atomic counter, not an app-supplied address/value pair, and no direct app
dispatch path was found.

## Full indexed-store cross-check

The repository's 255-kext A446→B119 indexed-store scan reported six paired
hits. I rechecked each hit in the actual A and B instruction streams; none is
a new A446 app-reachable write sink:

| Component | Exact shape | Re-grade |
|---|---|---|
| `AppleH11ANEInterface` | B rewrites fixed-offset zeroing as short loops; the index is initialized to `0x4242`/`0x4246` and runs three iterations | B-side initialization rewrite; not an A446 user-controlled index |
| `ApplePPMCPMS` | The indexed store exists in both builds at the same logical site; the index is a byte loaded from an internal state record | Pairing artifact; not an inserted A-side sink |
| `AppleT8110CLPC` | The candidate store exists in both builds among 20 internal indexed stores; adjacent indices are compared with `0x3f` or derived from bounded state | Pairing artifact / bounded internal tables |
| `IOAudioCodecs` | Existing ring/bitfield update; A already has the surrounding length checks, and B only relocates the logical site | Refactoring/hardening, not arbitrary destination control |
| `RTBuddy` | B adds a loop clearing `0x400` bytes from `object+0x6288`; index starts at zero and advances by `0x10` | Fixed-size object initialization |
| `com.apple.security.sandbox` | Store target is a kernel-global registration array; index comes from `ldaddal` on an internal counter, and the entries are fixed kernel callback addresses | Internal registration bookkeeping; no app-supplied pointer or index |

The 22 “new-in-B function” hits are additions in the fixed build and cannot
explain a primitive on 24A446. Together with the zero indexed-store delta in
the DCP/IMF kexts, this closes the remaining small-driver delta candidates at
the static level.

## MiPhone checks

Exact-shape sweep:

```text
AppleDiagnosticDataAccessReadOnly: cannot open (t0..t3)
IOTimeSyncDaemonUserClient: not present
RTBuddy: cannot open (t0..t3)
total calls: 0
```

The openable display path was exercised with `clcdfuzz` on `AppleCLCD2` type
0. Thirty-six exact-size selectors completed normally. Selectors 4, 6–8,
12–14, 18–19, 25–26, 28–29, 31, and 33 returned `KERN_SUCCESS`; the other
selectors returned typed IOKit errors. This is reachability evidence only:
the run produced no kernel pointer readback, output corruption, credential
change, or uid transition.

After the display checks, a follow-up `selsweep svc=AppleCLCD2` did not return
within the requested ten-second budget and the SSH endpoint began resetting.
`devicectl` then reported MiPhone as `unavailable`; repeated SSH attempts
received `kex_exchange_identification: read: Connection reset by peer`.
There is no panic log or reboot oracle in this observation, so it is recorded
as an interrupted/possibly hung helper session, not as a kernel crash or
security finding. A later `uid0` check before the endpoint became unavailable
still returned `EPERM` and uid 501.

## Verdict

No tiny driver path in this pass supplies the missing kernel read/write
primitive. The strongest new item is the DCP thunk's explicit `w2 <= 0xbc`
guard, but it is a pre-dispatch range check rather than a write sink. The
next useful step requires restoring MiPhone availability and, if desired,
bisecting the `AppleCLCD2` hang with one selector at a time; the current
evidence does not justify adding a kread/kwrite stage or claiming uid 0.
