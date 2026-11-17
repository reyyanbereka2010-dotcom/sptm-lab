# Tiny driver second pass — A15 / iOS 27.0.1 / 24A446

## Scope

This pass checked the remaining smallest A446→B119 guard-shaped deltas after
the first driver sweep. The goal was to find a new app-reachable kernel
destination/value pair, not to repeat closed selector tests or increase crash
pressure. Static addresses are build-specific and are not treated as live
kernel pointers.

## Reachability gate

The A446 dispatch inventory in `results/kctriage_all_24A446.json` contains
tables for the known app-facing families (including IOSurface, AppleAVD,
AppleFirmwareKit, ANE, AGX, and AppleCLCD-related paths), but no table whose
`kext` is `IOTimeSyncFamily`, `IOgPTPPlugin`, `AppleT8110CLPC`,
`IOHIDPowerSource`, or `tmpfs`. That does not prove that every framework API
is unreachable, but it removes the direct external-method route for these
five tiny candidates. The candidate bodies were therefore checked for
indirect service or callback evidence before considering a device probe.

## Candidate review

| Component / static site | What changed or was observed | Assessment |
|---|---|---|
| `IOTimeSyncFamily`, A `0xfffffff009ca2198`, B `0xfffffff009cddb90` | The A site is a 17-instruction setup/error stub. The B counterpart is a larger internal object/callback path with authenticated vtable calls and a new `cmp w0,#6; b.hi` bit-range check. No user buffer, external length, or arbitrary store is present. The only direct reference to the A stub resolves into a large init/vtable-stub region at `0xfffffff009c83aec`. | Internal state validation; no kread/kwrite sink. |
| `IOgPTPPlugin`, A `0xfffffff009f2e8b0`, B `0xfffffff009f69b4c` | The A site is a 17-instruction setup/error stub. The B body is an internal cleanup/setup routine with authenticated object/list operations and a bounded state comparison. The direct reference at `0xfffffff009f00e88` is in an initialization/vtable-stub region. No app-sized copy or user-controlled destination appears. | Module initialization/lifecycle code; no app-reachable write primitive. |
| `AppleT8110CLPC`, A `0xfffffff009388e68`, B `0xfffffff0093c2c5c` | B reads byte fields from one object, packs them, checks them against object-local maxima, and stores only back to fixed fields at `this+0x14`, `+0x19`, `+0x1b`, and `+0x24`. The downstream pointer is loaded from `this+8`; no raw user pointer or attacker-selected index is materialized. | Internal configuration validation; no arbitrary destination/value. |
| `IOHIDPowerSource`, A `0xfffffff009a70f4c` | The surrounding path is constructor/destructor-style fixed-object handling. Existing caller/reference review found no direct callers and one constant-pool reference. | Lifecycle code / pairing noise; not a sink. |
| `tmpfs`, A `0xfffffff00a1e820c` | The body fills a table through a fixed `0x100`-iteration loop, using a fixed global base and fixed pointer/state values. No caller-provided index, length, pointer, or copy target is involved. | Filesystem initialization bookkeeping; not a kernel write primitive. |

## Device decision

No new MiPhone test was run. Each surviving-looking site failed the
reachability gate or was statically shown to operate only on internal objects;
an `ioscall`/selector probe would not exercise the changed body and would add
no evidence. Existing MiPhone checks remain limited to bounded reachability
and typed-error observations; they showed no uid transition, pointer
readback, corruption, or kernel abort.

## Verdict

This second pass found no new kernel read/write primitive and no candidate that
justifies a device-side malformed-input test. The remaining useful frontier is
still the previously documented IOSurface lifecycle hypothesis, the NECP
parser reachability question, and the AppleAVD decode-command hardening lead.
Those require separate evidence and should not be conflated with these tiny
internal driver deltas.

