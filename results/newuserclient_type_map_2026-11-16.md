# `newUserClient(type)` type → client-class map for the app-openable services (T-NUC-TYPE)

Host-only static analysis. No device run; no primitive claim. Standing gate
unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

**Question.** An app passes a `type` to `IOServiceOpen(node, self, type, &conn)`.
The kernel routes it to the service's `newUserClient(task, ref, type, dict,
&client)`. If `type` selects *which* user-client class is built, a type the
census never probed could build a client whose method table is outside the audited
set — a type-confusion surface. The on-device censuses (`ioscensus`/`svcscan`)
opened types 0–7, so the empirical "app-openable" set is type-limited; the static
census is not, but this class was never checked.

**Method.** Every `*::newUserClient` symbol in the app-openable kext set
(`openable_audit.OPENABLE_KEXTS`, 21 kexts) was disassembled in full
(`kernel-24A446`), the incoming `type` register (w3, and its callee-saved copy)
tracked, and every comparison on it resolved (immediate or `movz`/`movk`
constant). **15** functions:

| service (`kext`) | type handling |
|---|---|
| `IOSurfaceRoot` (IOSurface) | `cbnz w3` — **rejects any nonzero type**; only type 0 |
| `AppleJPEGDriver` | no compare on the type reg (pass-through to logging) |
| `IOMobileFramebufferLegacy` (IOMobileGraphicsFamily) | no compare on the type reg |
| `ANEDriver` (AppleH11ANEInterface) | no compare on the type reg |
| `ANEHWDevice` (AppleH11ANEInterface) | no compare on the type reg |
| `AppleEmbeddedNVMeController` (IONVMeFamily) | `cmp wType, 0x4e565543` ("CUVN") magic |
| `IONVMeController` (IONVMeFamily) | no compare on the type reg |
| `IOHIDDevice` / `IOHIDDeviceInternal` / `IOFastPathService` (IOHIDFamily) | no compare on the type reg |
| `IOHIDEventService` (IOHIDFamily) | `cmp w3, 0x65737563` ("cuse") magic, else `cmp wType, #2` |
| `AppleSPUHIDEventDriver` (AppleSPU) | no compare on the type reg |
| `AppleSPUHIDDevice` (AppleSPU) | `cmp wType, 0x61736864` ("dhas") magic |
| `AppleSPUHIDDriver` (AppleSPU) | `cmp wType, 0x61736864` magic, else `cmp wType, #4` |
| `AppleNVMeFWNamespaceDevice` (IONVMeFamily) | no compare (tail-called) |

**Result — bounded negative [O, static].** The `type` argument is never used as an
index into an unvalidated array. It is one of: (a) **rejected** when nonzero
(`IOSurfaceRoot`); (b) compared against a **32-bit magic signature** (a 4-char
tag the caller must supply); (c) compared against a **small integer** (2 in
`IOHIDEventService`, 4 in `AppleSPUHIDDriver`); or (d) not compared at all. In
every case the class(es) reachable by *any* `type` are classes defined in the same
app-openable kext, so their `IOExternalMethodDispatch` tables are enumerated in
`kctriage_all_24A446_0x18_validated.json` (the 183-table census) and their
selectors were rooted by the **T-INPUT-BASE** sweep (`results/input_base_deref_2026-11-16.md`,
446 handlers). No `type` value reaches a dispatch table outside the swept set.

**Limits.** 15 symbols; the type comparison was resolved over each full body, but
a *non-immediate, non-constant* comparison would have been reported as raw-reg and
none was. This does not by itself prove a table's selectors are safe — that is
what T-INPUT-BASE / G11 / G13–G16 already did. It only closes the "a magic/other
`type` builds an *un-audited* class" question.

**Not claimed.** No primitive. This is a completeness negative on the
`newUserClient` entry, not a new surface.
