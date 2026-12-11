# G4 pkd exact annotation matrix — bounded parser negative, branch remains open

Date: 2026-11-21

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Client: temporary signed iOS probe, uid 501.

## Exact schema recovery

The exact 24A446 `PlugInKitDaemon` framework was disassembled and its exported
annotation constants were read on the same device. The runtime values were:

- request key: `annotations`
- annotation keys: `election`, `bootuuid`, `timestamp`, `extension`
- single annotation: dictionary of those fields plus a `uuids` XPC array
- bulk annotation: UUID-string to annotation-dictionary map

The first probe used `boot-instance`, which is not the 24A446 key, and omitted
the single-request UUID array. That run is not used as a closure result. A
separate probe-app crash caused by treating the exported C-string key as an
Objective-C object is also excluded; the crash was in the probe's logging
code, not in pkd. The corrected probe emitted a complete START/DONE record.

## Corrected device matrix

The corrected probe sent four variants to each of `annotate` and
`bulk-annotate`, all at protocol version 3, using an intentionally unknown
UUID. The variants were:

0. election number, bootuuid, timestamp, and extension dictionary;
1. election number only;
2. election string with the wrong type;
3. extension string with the wrong type.

All eight calls returned synchronously. The observable replies were:

- single `annotate`: empty dictionary for variants 0, 2, and 3; `no such
  plugin (uuid not found)` for variant 1;
- `bulk-annotate`: empty dictionary for variants 0, 2, and 3; `no plug-in with
  the requested uuid` for variant 1.

No timeout, XPC error event, incomplete log, or pkd crash occurred. The host
process table still showed `/usr/libexec/pkd` after the run, and the crash-log
inventory contained zero pkd reports.

## Post-run oracle

The resident helper answered after the probe was removed:

- uid/euid/gid 501/501/501;
- target proof CLOSED;
- kread backend NONE;
- kwrite backend NONE.

No credential mutation, privilege transition, kernel read, or kernel write was
observed.

## Grade

**CLEAN NEGATIVE for this exact-schema, unknown-UUID parser matrix [O].**

This is not a full G4 closure. The matrix does not exercise a successful
annotation mutation on an existing plug-in, and the empty replies for several
variants do not prove that every field was semantically consumed. The
entitlement-gated `add` path remains outside the matrix. Keep G4 in later
investigation rather than promoting it to CLOSED.

Receipt basis: exact 24A446 framework disassembly, device-resolved exported
key values, corrected probe START/DONE log, post-run process inventory, and
resident-helper identity/R-W status.
