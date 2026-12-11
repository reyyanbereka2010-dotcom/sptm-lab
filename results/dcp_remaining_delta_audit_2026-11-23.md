# Remaining DCP delta audit — 24A446 vs 24B156

<!--
[INPUT]: depends on the shipped iPhone SE (3rd generation) 24A446 and
24B156 IOMobileGraphicsFamily-DCP and AppleDCP kexts, plus REA function
evidence for the changed DCP functions and the new response handlers.
[OUTPUT]: records whether the remaining 27.0.1-to-27.2.1 DCP delta exposes
an attacker-selected kernel read or write primitive.
[POS]: static follow-up for the AppleCLCD2/DCP DMA-mapping investigation. It
complements the map_block_buf/set_block report and does not close G1.
-->

## Scope

This is a host-only audit of the remaining changed functions in
`com.apple.iokit.IOMobileGraphicsFamily-DCP` and the newly added response and
telemetry paths in `com.apple.driver.AppleDCP`.

The audit asks whether the delta extends the known AppleCLCD2/DCP denial of
service into arbitrary kernel read, arbitrary kernel write, a controlled DMA
destination, a controlled copyout, or a controllable indirect call.

No restore, flash, install, reboot, recovery transition, or device-side test
was performed. MiPhone remains on iOS 27.0.1 / 24A446.

### Inputs

| Build | Component | Path | SHA-256 |
|---|---|---|---|
| 24A446 | IOMobileGraphicsFamily-DCP | `/path/to/sptm-lab/.analysis/27.2.1_24B156/kexts_a446/com.apple.iokit.IOMobileGraphicsFamily-DCP` | `8daf52ca52da4949908e58cd7a6253a3c889f0e5db904032974150bbbf8456c2` |
| 24B156 | IOMobileGraphicsFamily-DCP | `/path/to/sptm-lab/.analysis/27.2.1_24B156/kexts/com.apple.iokit.IOMobileGraphicsFamily-DCP` | `afec529dca8d5e517c0da81c41da17f5eb189529cc80e3a686990e194e6ba9b9` |
| 24A446 | AppleDCP | `/path/to/sptm-lab/.analysis/27.2.1_24B156/kexts_a446/com.apple.driver.AppleDCP` | `205118a9c31c9a3db6c018fdee063dfcceda574821489433acbbcd6265e8a291` |
| 24B156 | AppleDCP | `/path/to/sptm-lab/.analysis/27.2.1_24B156/kexts/com.apple.driver.AppleDCP` | `75321e24b01caa0559fe346d8f52be6c3728d86b8a45cd237291c55bd4650b5a` |

REA used Ghidra 12.1.4 on the shipped Mach-O kext bytes. The function
addresses below are provider-normalized addresses in the corresponding
standalone kext images.

## IOMobileGraphicsFamily-DCP delta

The nine changed bodies were re-decompiled in both images. The A/B batch
evidence resolved all requested entries:

- 24A446 batch: `ev_476ed322ca769a38ae974408c9d2aba34d52b3c73a546c7d69158178b9e48874`
- 24B156 batch: `ev_5004c973c176fc481d44b34190580e3cc7aa483467a064537868f70d4b877c99`

### Initialization and property paths

`0xfffffff009a97880` → `0xfffffff009ad47e0` remains initialization. It
creates the command gate, work loop, locks, and internal state. It does not
consume an app-supplied address, length, or data buffer.

`0xfffffff009a99518` → `0xfffffff009ad648c` reads driver properties and
clamps the reset-loop values. The 24B156 body adds the
`BICSMigrationLastExpiry` property path. The property is read from the
existing provider/property object and passed to a fixed driver virtual
operation. No user pointer or user-controlled kernel destination appears in
the body.

These are clean static negatives for direct arbitrary R/W in the changed
initialization and property paths. The property object's internal provenance
is not a user-client R/W primitive.

### Response-size guard and indirect dispatch

`0xfffffff009a9a7fc` → `0xfffffff009ad78b8` is a short wrapper around the
DCP object's virtual slot `+0xa10`. The 24B156 body adds:

```text
if (param_3 > 0xbc) return 0xe00002c2;
return object->vtable[0xa10](...);
```

The new check constrains the third argument to at most `0xbc` before the
indirect call. The wrapper contains no direct memory write, direct
copyout, or attacker-selected address calculation. The virtual target is
not resolved in the standalone body, so the indirect callee remains a
separate residual unknown. This is a clean negative for a direct primitive
in the wrapper, not a proof about every implementation behind slot `+0xa10`.

### Notification registration

`0xfffffff009a9c748` → `0xfffffff009ad9818` is the notification-list path.
The comparison evidence is:

- 24A446: `ev_947217b47cb238f61594bffd7fb0a7af7d971615cab6bce656253d99e715e79f`
- 24B156: `ev_a84e550a39e95a71cd03419f91c74f80da84e417974cefbe15c40b34d266b485`
- A/B comparison: `ev_5e06c0243450b4d898a795e062efd65131e258887808506497f3df279af173ab`

The 24B156 body adds an external check on `*param_4` before it reads
`param_4[1]`, `param_4[2]`, `param_4[3]`, and the object field at `+0xe8`.
The check returns `0xe00002d9` on failure. Its exact external semantics are
not named by the shipped image, so this report does not overstate it as a
proven pointer-validation API.

The list index is bounded by `param_2 < 0xc`. The derived table offset is
`(param_2 << 4) | 8`, which selects one of twelve fixed list heads. The
function links the caller-provided notification node into that bounded list
and sets its state byte. No variable-length copy, user-selected destination,
or kernel-address dereference appears in the body.

The static result is a clean negative for direct arbitrary R/W in this
function. The node and provider-object provenance remains an indirect-call
unknown, so the broader notification implementation is not globally closed.

### Link-service and power-state changes

`0xfffffff009ab0c48` → `0xfffffff009aedd2c` updates an internal power byte,
resets an internal flag, calls the existing state probe, and invokes the
fixed virtual slot `+0x2b0`. The 24B156 change adds a failure log and returns
`0xe00002bc` when the restart fails. It does not introduce a user pointer,
copy length, or address-derived store.

`0xfffffff009ab27b4` → `0xfffffff009aef8a4` adds a log when an endpoint
power-down wait cannot complete. The wait condition is an internal byte at
`param_2 + 0x5c4`; the only indexed cleanup loop iterates exactly four
entries with a fixed stride of `0x68`. No user value controls the loop bound
or the destination.

`0xfffffff009ab9380` → `0xfffffff009af649c` is the DART/link power-state
transition. It reads internal state, calls fixed virtual slots, and updates
fixed fields in the service object. The changed branch structure does not
expose an attacker-selected address, value, copy length, or copyout target.

These three bodies are clean static negatives for a direct kernel R/W
primitive. Their provider virtual calls remain outside the body-level proof.

### Already audited map path

The changed `map_block_buf` / `set_block` path was separately rechecked and
is recorded as a clean static negative in
[`dcp_map_block_buf_static_recheck_2026-11-22.md`](/path/to/sptm-lab/results/dcp_map_block_buf_static_recheck_2026-11-22.md).
Both builds retain the block-size guard and bounded address/size-field reads.
The helper does not directly dereference the supplied address or perform a
kernel copyout through it.

## AppleDCP response and telemetry additions

The 24B156 AppleDCP body adds fixed-size EPI response handlers and a bounded
telemetry setup path. The new handlers were inspected in the shipped B156
image.

### EPI response handlers

`FUN_fffffff0087924a4` (`ev_da78607102f9aa89f80ea9a68cc4ae8cc67603d9873515228d263c1bca8a8bcc`)
dispatches the two response types:

- response `0xc3`: accepts exactly 8 bytes and stores the value at the
  fixed expert-object field `+0x4b1`;
- response `0xc2`: accepts exactly `0x158` bytes and copies exactly `0x158`
  bytes to the fixed expert-object field `+0x330`.

On a size mismatch, the handler logs and sets the caller-visible response
status to `0xe00002c9`. The copy length is a constant. The destination is a
fixed field in the expert object. The body has no attacker-selected kernel
address or variable copy length.

`FUN_fffffff0087925bc` (`ev_41ab1ff8df8746853719d7a6359007ab30267f2c817a0c63643ec270ffc2869d`)
handles the health-monitor response. It requires status zero and an exact
`0x158`-byte response before copying to the same fixed `+0x330` field. A
mismatch writes only the fixed error code `0xe00002c9` to the response-status
slot.

`FUN_fffffff008792644` (`ev_28e780c1724082b702b629d5bbd735f879e5543df3606c01e3ea12f2001cbe5f`)
handles the DPTX FIFO response. It requires status zero and an exact
8-byte response before storing one 64-bit value to the fixed `+0x4b1` field.

The response handlers are clean negatives for variable-length kernel writes,
arbitrary copyout, and attacker-selected destinations. Their surrounding
message transport remains an indirect protocol boundary, not a demonstrated
R/W primitive.

### Telemetry setup

`FUN_fffffff00878fddc`
(`ev_1845acf19495920a12824b4c1a2f0e781f3aa74a32b072670d9917e33cf5fb3d`)
reads device-tree properties for health and DPTX telemetry and creates a
periodic work item only when the feature flags are enabled.

`FUN_fffffff0087928f4`
(`ev_1fc6fffeac9d5c2e9e23be6ff6ab4c9ae63d3b5dda03711751aed056733f1849`)
builds the failsafe telemetry arrays. The category loop is capped at 20
entries, the allocation size is fixed at `0x14`, and the later category
loop also stops at 20. Inputs come from device-tree/property objects and
internal telemetry objects. No app-supplied buffer, address, or length is
used as a kernel destination.

These are clean negatives for direct kernel R/W in the new telemetry setup.

## Alternate provider clusters behind DCP slot `+0xa10`

The full 24B156 iPhone SE (3rd generation) kernelcache contains three real
`com.apple.driver.AppleMobileDispH14P-DCP` vtable clusters whose slot
`+0xa10` points to the same response-size wrapper at
`0xfffffff009ad78b8`. Their provider slots are not identical, so the
wrapper alone does not close the provider branch.

The three vtable starts are `0xfffffff007e86e60`,
`0xfffffff007e87be0`, and `0xfffffff007e889a0`. The first cluster's
reviewed `+0xb8`, `+0xe8`, `+0xf0`, `+0x108`, `+0x128`, and `+0x1a8`
implementations return fixed status values or load fixed object fields.
They contain no pointer dereference supplied by the caller.

The second and third clusters contain bounded state-marshalling methods.
The second cluster's `+0xf0`, `+0x108`, and `+0x128` bodies read and write
fixed-width halfword, 64-bit, and 32-bit fields through their arguments.
The third cluster's `+0xf0` body has the same fixed-width record shape, and
its `+0xe8` body is the same bounded 32-bit record marshal. These methods
forward fixed message identifiers, fixed record sizes, and the internal
`+0x5e30` transport object to the downstream wrapper at
`0xfffffff009af4bcc`.

The in-image callers do not supply an app-selected kernel address. The
AppleMobileDisp `+0xe8` call passes a state value. The IOMobileGraphics
callers pass zero, one, a stack-local record, or an object field. The
IOMobileGraphics parser path at `0xfffffff009aeec3c` passes an internal
packet, a stack-local status word, and fixed flags. The `+0xb8` callers
likewise pass singleton, object, or stack-local state. The reviewed
callers therefore use these methods as bounded protocol-state marshaling,
not as arbitrary kernel-memory accessors.

This closes the three discovered 24B156 provider clusters as a clean static
negative for arbitrary kread, kwrite, controlled copyout, and controlled DMA
destination. It does not close provider classes that are absent from this
three-cluster scan, privileged or non-app callers, or other DCP virtual
slots.

## Verdict

**Clean static negative for direct arbitrary kernel R/W in the remaining
24A446-to-24B156 DCP delta.** The audited changes add bounds checks, error
logging, exact fixed-size response copies, fixed-size telemetry arrays, and
bounded list indices. No audited body contains an attacker-selected kernel
destination, attacker-selected kernel value, unbounded copy length, direct
copyout, or user-data-as-address operation.

This does not close the whole AppleCLCD2/DCP branch. The following remain for
later investigation:

1. provider classes or runtime vtable tables not represented by the three
   24B156 clusters reviewed above;
2. the provider implementations reached from the notification and power
   state paths;
3. the transport-level provenance of the AppleDCP EPI response buffer; and
4. whether any privileged or non-app DCP task can reach a mapping path that
   the uid-501 caller scan cannot reach.

None of those residuals is a demonstrated kread, kwrite, DMA-to-kernel
primitive, or privilege transition. No device test is justified for this
host-only negative because MiPhone is on 24A446 while the audited delta is
24B156, and testing the new code would require changing the installed iOS
image, which is out of scope.


## Taste self-check

- The four kext files were hashed before analysis.
- The nine changed DCP bodies were resolved in both builds.
- Fixed-size response copies are separated from variable-length copy claims.
- Indirect virtual-call limitations are recorded instead of being treated as
  clean negatives for the entire provider.
- No device image was installed or flashed.
- No kread or kwrite claim is made without a demonstrated primitive.

## Suggestions for improvement

1. Resolve the provider-class implementations behind DCP slot `+0xa10` and
   the notification-list virtual calls in the matching standalone or
   kernelcache image.
2. Correlate the EPI response transport with its caller and task provenance
   before considering a bounded device-side response test.
3. Keep MiPhone on 24A446 and use only non-flashing tests for any follow-up.
