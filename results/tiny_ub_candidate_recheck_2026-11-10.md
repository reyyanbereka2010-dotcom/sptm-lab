# Tiny added-UB candidate recheck — A15 / iOS 27.0.1 / 24A446

Date: 2026-11-10  
Target: iPhone SE 3 / iPhone14,6 / A15 / 24A446  
Comparison: 24A446 → 24B119

## Scope

This is an exact-function follow-up to the 103-row small-function inventory
from the full-kext guard scan. It prioritizes six short functions whose
24B119 pairing added a range-style branch and whose component names suggested
a possible device or data-path boundary. Closed selector sweeps, malformed
inputs, crash pressure, credential changes, and kernel-memory corruption were
not used.

The question was narrower than “does the branch look security-related?”:

1. Does the old body perform a memory access whose address or value can be
   selected by a sandboxed process?
2. Does the changed body cross a user/kernel copy boundary or alter object
   lifetime?
3. Is there a safe MiPhone observation that would distinguish the candidate?

## Exact candidate review

### `com.apple.driver.usb.networking`

Pair: A446 `0xfffffff0094c35ac` → B119 `0xfffffff0094fd880`.

The A446 body is a 117-instruction packet/descriptor construction path. Its
inputs are carried in driver-owned records (`x22`, `x26`, `x28`), and it checks
the computed end against both record limits before calling the authenticated
helper at `0xfffffff0094c4e7c`. Its stores write the output record at `x21`,
the associated bookkeeping at `x19`, and optional result pointers supplied by
the same driver call chain.

B119 adds a minimum-size check (`cmp x25,#0x10; b.lo`) and makes the descriptor
and end-position checks explicit before the same style of authenticated
callback and fixed-record stores. The old body therefore looks like a parser
validation weakness candidate, but the diff alone does not prove an OOB access:
the old body already contains the relevant `x20 <= x26` / `x20 <= x28` checks,
and no copyout, raw user pointer, or arbitrary destination appears in the
reviewed slice.

The only direct A446 branch into the function is a tail dispatch from
`0xfffffff0094c3564`, inside `0xfffffff0094c3094`. That caller selects one of
four internal record formats from the first word of `x0`; it is not an
app-facing external-method table in `results/kctriage_all_24A446.json`.
The likely boundary is USB-device/driver traffic, not a normal sandboxed
IOKit user client. This remains a configuration- and hardware-dependent
memory-safety hypothesis, not a kread/kwrite sink.

### `com.apple.iokit.IOUSBHostFamily`

Pair: A446 `0xfffffff009d46e8c` → B119 `0xfffffff009d827fc`.

This function computes a one-byte USB descriptor-derived value. B119 adds
null checks for `x2`/`x3`, separates the type cases, and validates the
descriptor fields before the division path. It performs no store at all.
The five direct A446 callers store the returned byte into object fields such
as `[x19+0xc]`, `[x28]`, and `[x21+0xc]`; those are caller-owned kernel
records, not user buffers. The candidate is validation hardening, not an OOB
write or read primitive.

### `com.apple.driver.IOAudioCodecs`

Pair: A446 `0xfffffff0098dec40` → B119 `0xfffffff00991b784`.

Both versions validate the surrounding buffer/record endpoints before reading
the audio format and writing the result to `x21`. Both loop over a bounded
halfword region and update a caller-provided kernel output record. B119
reorders the initial endpoint validation and adds a second length-sensitive
path; it does not introduce an unchecked user-sized copy or a user-controlled
kernel destination. This is the same ring/format handling family previously
closed by the repository's audio review.

### `com.apple.driver.AppleInputDeviceSupport`

Pair: A446 `0xfffffff008c4f364` → B119 `0xfffffff008c85984`.

A446 computes a ring distance from two counters and adds the internal ring
base when the first counter is below the second. B119 compares both counters
against `this+0xc34` and uses a fallback calculation before calling the ring
helper. The visible store is the fixed field `[this+0xc3c]`; the other value is
passed to an internal method. No user pointer or externally sized destination
is present. This confirms the earlier assessment: internal ring consistency
hardening, not a sandbox-to-kernel write primitive.

### `com.apple.driver.AppleOLYHAL`

Pair: A446 `0xfffffff008f3fb40` → B119 `0xfffffff008f77f0c`.

B119 changes field loads to paired loads and clears bit 8 in an object-local
flag before the existing state/size checks. The body then writes fixed fields
at offsets `+0x1c`, `+0x2c`, `+0x34`, and `+0x44` of the internal record. The
single direct caller is in the same driver and no app-facing dispatch table
was identified. This is firmware/driver state normalization, not arbitrary
memory access.

### `com.apple.driver.ApplePMGR`

Pair: A446 `0xfffffff008fc3208` → B119 `0xfffffff008ffb694`.

A446 accepts the internal selector range 1–5, masks a state word, and passes
the result to authenticated PMGR callbacks. B119 expands the state machine,
adds explicit selector checks for the new cases, and retains the same
object-derived callback arguments. The stores are `[x19]` and fields derived
from the PMGR object; `x19` is an internal callback/state record, not a
demonstrated user pointer. There are no direct A446 `bl` callers in the raw
call scan, and no PMGR external-method table is present in the app-openable
inventory. This is internal power-management protocol validation.

## Reachability and MiPhone check

The app-openable dispatch inventory contains no table for these six kexts.
The previously completed bounded MiPhone session confirmed the target as
`iPhone14,6`, Darwin 27.0.0, uid/euid/gid `501/501/501`. The SPBY endpoint
exposes a built-in interpreter rather than `/bin/sh`; it did not expose
`pfctl` or a general selector runner. No candidate above supplied a safe,
distinguishing input that justified a new device action, so no malformed USB,
audio, networking, or PMGR traffic was sent.

## Verdict

| Candidate | Old-build issue supported by the diff | Reachability | KRW relevance |
|---|---|---|---|
| USB networking | Possible parser-length weakness; existing bounds prevent calling it proven OOB | USB/driver path; sandbox route unproven | No arbitrary base/value; no KRW |
| IOUSBHostFamily | Descriptor validation hardening | Hardware/driver path | No store; no KRW |
| IOAudioCodecs | Reordered endpoint checks / bounded format loop | Audio driver path | Fixed output record; no KRW |
| AppleInputDeviceSupport | Internal ring-counter consistency hardening | Input driver path | Fixed fields/internal ring; no KRW |
| AppleOLYHAL | Object-flag normalization | Firmware/driver path | Fixed object fields; no KRW |
| ApplePMGR | Expanded internal selector/state validation | Privileged power-management path | Authenticated internal callback; no KRW |

No reviewed candidate demonstrates a kernel read primitive, a kernel write
primitive, a pointer disclosure, a use-after-free, or a uid transition.
Current evidence remains `kread backend: NONE`, `kwrite backend: NONE`, and
`target proof: CLOSED`.
