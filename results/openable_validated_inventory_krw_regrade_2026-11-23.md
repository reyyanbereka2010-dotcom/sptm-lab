# Validated app-openable inventory: KRW regrade

<!--
[INPUT]: depends on `lab/kc/kernel-24A446.decompressed`, the validated
         0x18 kctriage inventory, `openable_audit.py`, `openable_idxstore.py`,
         and the A446-to-24B156 guard/indexed-store comparison.
[OUTPUT]: records the exact static findings produced by the larger validated
          inventory and classifies each finding for arbitrary kernel R/W.
[POS]: scoped static regrade for app-openable IOKit dispatch paths. It sits
       below the 24A446 kernel hunt and does not claim to close indirect,
       privileged, or hardware-firmware paths.
-->

Date: 2026-11-23

Target: iPhone14,6 / A15 / iOS 27.0.1 / `24A446`

Compared host image: iOS 27.2.1 / `24B156`
Device action: none. No app install, flash, restore, update, reboot, or
recovery transition was used.

## Scope and commands

The validated `0x18` inventory contains 36 tables and 436 selectors in the
configured app-openable kext set. The interprocedural buffer audit reported:

```text
selectors analyzed: 436
selectors with findings: 10
```

The taint-aware indexed-store walk reported 427 reachable indexed-store rows.
Those rows are dominated by internal ANE tables and repeated helper bodies.
The inventory result is a candidate list. It is not a proof of an out-of-bounds
write because `0xffffffff` means variable structure size, not unlimited kernel
destination control.

The A446-to-24B156 guard-delta sweep produced 21 guard-to-indexed-store
signatures. The reviewed user-facing signatures use internal arrays, stack
records, or object fields. None supplied both a caller-selected kernel address
and a caller-selected kernel value.

## Regrade of the ten audit findings

| Surface | Static finding | Proven destination/value provenance | KRW classification |
|---|---|---|---|
| AppleSPU selector 0, handler `0xfffffff009279214` | `stp q0, q1, [x8]` at `0xfffffff009279284` | `x8` is loaded from the client method context at `[x19+0x58]`; the handler stores 32 bytes and records `0x20` at `[x19+0x60]` | Clean static negative for arbitrary kread/kwrite. This is a framework-owned output/context buffer. |
| AppleSPU selector 4, handler `0xfffffff009250228` | Callee `0xfffffff00928add0` stores `str x8, [x23]` at `0xfffffff00928aee4` | Internal length checks compare `[x19+0x10]` and `[x21]` against the object length at `[x20+8]`; `x23` is an internal object argument, not an app-selected address | Clean static negative for arbitrary kread/kwrite. Keep the variable-size producer path as a non-KRW residual. |
| IOHIDFamily variable-size handlers | Helper `0xfffffff009a6db4c` stores `str x0, [x20,#0x18]`, then initializes the allocated object | The store is a fixed field in an internally allocated object; the helper then zeros and links that object through internal state | Clean static negative for arbitrary kread/kwrite. |
| IONVMeFamily selector 9, handler `0xfffffff009b31f8c` | `str w8, [x21]` at `0xfffffff009b32424` | `x21` is the framework-provided structure-output destination; `w8` comes from `[x27+0x18]` after an internal completion call | Clean static negative for arbitrary kread/kwrite. This is ordinary output filling. |
| IOSurface selectors 10 and 70, handler `0xfffffff009c5f59c` | Helper `0xfffffff009c4b8dc` stores `str w8, [x2]` at `0xfffffff009c4b920` | `w8` is read from the internal object at `[client+0x178]+0x20`; `x2` is the output descriptor pointer. The store is the known four-byte state return documented in STATUS §169 | Clean static negative for arbitrary kread/kwrite. The broader selector-17 UAF remains a separate lifecycle residual. |

The repeated IOHID entries in the ten-count are multiple table/selector
instances reaching the same helper family. They do not represent ten distinct
arbitrary destinations.

## Delta-signature regrade

The 21 A446-to-24B156 signatures were narrowed to these families:

| Family | Representative store | Why it is not arbitrary KRW |
|---|---|---|
| AppleAVE2 | `str x17, [x12, x14, lsl #3]`; `strb w10, [x13, w9, uxtw]` | Bases are session-derived arrays or internal buffers. Indices are derived from internal counts/bitmaps. The public encoder route reaches hardware but does not populate the private context required by the suspected state. |
| AGXG14P | `strh w14, [x9, x4, lsl #1]` | The reviewed branch uses a stack-local base and an internal state index. It is not a caller-selected kernel address. |
| AppleMesaSEPDriver | `strb w9, [x23, x8]` | The index is selected from a small internal state value (`7` or `8`) and the base is an internal object. |
| ApplePPMCPMS | `str w13, [x23, x9, lsl #2]`; `str x27, [x10, x9, lsl #3]` | The loop and pointer bases are internal power-management records. No app pointer or app value reaches the destination pair. |
| AppleT8110CLPC | `strb w13, [x12, x8]`; `strb w10, [x11, x8]` | `x11` and `x12` are fixed offsets from an internal object. The index is an internal state slot. |
| ApplePhoneBTM | `str w0, [x9, x8, lsl #2]` | The base pointers are loaded from the internal request context and the index is an internal slot value. |
| APFS | `str x9, [x10, x26, lsl #3]` and the sibling store | The bases are fields of internal APFS records. This is an internal array-index question, not an arbitrary address/value pair. |

The duplicate `AppleFSCompressionTypeZlib` and `DiskImages.UDIFDiskImage`
signatures are the same compression/metadata helper family. Their indexed
stores remain internal buffer operations and do not establish a caller-chosen
kernel destination.

## Verdict

This pass is a **clean static negative for arbitrary kread and kwrite in the
reviewed validated app-openable inventory and the reviewed A446-to-24B156
delta-sink families**. It is not a clean negative for every kernel path.

No selected kernel address, selected kernel value, controlled copyout,
credential mutation, UID transition, or privilege transition was demonstrated.
No device test is justified by these static results because the remaining
uncertainty is producer provenance and indirect dispatch, not a missing bounded
input value.

The following remain listed for later investigation rather than closed:

1. IOSurface selector-17 typed replacement and the broader UAF schedule.
2. AppleCLCD2/DCP indirect transport and unscanned provider classes.
3. AppleAVE2 private session-context producers.
4. IPC1 higher-duty reachability, whose last long arm was resource-fatal.
5. Indirect virtual calls and privileged/daemon-only callers outside this
   direct-call audit.

`kread backend: NONE`
`kwrite backend: NONE`
`arbitrary KRW: NOT DEMONSTRATED`

