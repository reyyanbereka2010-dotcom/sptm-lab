# SPTM 27.3 `REMAP_REGION_RNX` dispatch audit — direct R/W gate

<!--
[INPUT]: depends on the shipped 27.3 beta 24C5037i SPTM image, its
         authenticated function-id table, REA/Ghidra function dossiers,
         and the host XNU SPTM/IOMMU bootstrap sources.
[OUTPUT]: records whether the new `REMAP_REGION_RNX` handler accepts an
          attacker-selected kernel address, frame range, PTE value, or
          destination that can provide arbitrary kread, kwrite, or RW.
[POS]: host-only SPTM continuation for the kern-rw investigation. It
       grades the new 27.3 remap path and does not claim that all SPTM
       dispatch domains or all kernel R/W surfaces are closed.
-->

## Scope and device boundary

This audit follows the 27.3 beta-only
`SPTM_FUNCTIONID_REMAP_REGION_RNX` entry from its function-id table into the
handler, region validator, frame-retype routine, PTE update helper, and TLB
maintenance. The question is narrow:

> Does this new SPTM path accept an attacker-selected address or value that
> can be turned into arbitrary kernel read, kernel write, or RW?

The work was host-only. MiPhone was not installed to, flashed, restored,
updated, rebooted, or moved through recovery. No iOS image was put on the
device.

## Input artifact and table identity

| Item | Value |
|---|---|
| Build | iOS 27.3 beta / `24C5037i` |
| SPTM image | `/path/to/sptm-resources/results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` |
| SHA-256 | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| Architecture | arm64 |
| Function-id table entry | code pointer `0xfffffff027022728`; name pointer `0xfffffff027022738` |
| Resolved name | `SPTM_FUNCTIONID_REMAP_REGION_RNX` |
| Resolved handler | `0xfffffff0270b29ec` |

The table entry is a normal code/name record. The earlier suspicion that the
new name was an orphan was incorrect: the code pointer immediately before the
name resolves to the remap handler. The table bytes and the resolved incoming
data reference are retained in REA Evidence `ev_2be8127b555d480886473f5d2ad86d23895ac17d6924a173a26788a63dad6951`,
`ev_0933edb33bd0d1f93ab98cc567f93e584133d96cf9dd3011765a3096e3b346f`, and
`ev_1e2cf36ea56234f6a1ab09f25af2514b8257682651c66f9b43177fc19329c993`.

## Handler path

The handler at `0xfffffff0270b29ec` performs these steps:

1. It requires the bootstrap-stage bit for the post-bootstrap remap path.
2. It calls `FUN_fffffff0270b2788` with the caller-supplied start and frame
   count.
3. It rejects the result unless the selected PAPT record has the required
   remap flag, observed as bit 11 of the PAPT flags field.
4. It derives the physical-frame start from the validated PAPT record.
5. It calls `FUN_fffffff0270d4138` with that derived frame address, the
   validated frame count, the build-global expected frame type, and the fixed
   new frame type `3`.

The handler does not pass a caller-supplied value as the new frame type. It
does not accept a caller-supplied physical address separate from the PAPT
record. It has no user-buffer copy, copyout, indirect-call target, or
caller-selected persistent destination. The handler dossier is REA Evidence
`ev_1e2cf36ea56234f6a1ab09f25af2514b8257682651c66f9b43177fc19329c993`.

## Range validation

`FUN_fffffff0270b2788` is the helper named by the new diagnostic strings
`sptm_prepare_region_for_remapping`, `target_papt.start`, and
`target_papt.num_mappings`. It writes only a local result record supplied by
its caller. Before doing so it:

- rejects a zero frame count;
- checks the start against the SPTM-managed virtual interval;
- checks addition of `count * 0x4000` for carry;
- checks the final frame against the same managed interval;
- requires a `0x4000`-aligned start; and
- searches the trusted PAPT array for a record that covers the complete
  requested range.

The helper's output is therefore a selected trusted PAPT record plus the
validated interval. It is not an address translation of an arbitrary kernel
virtual address. The dossier is REA Evidence
`ev_3d86ae490ac26531034b911b84cd4a7f44143bc4bd83ec0952a0e73c19f52cfc`.

## Frame retype and PTE update

`FUN_fffffff0270d4138` performs the state change after the handler has derived
the frame range. It repeats the managed-frame interval and overflow checks,
then walks each 16-KiB frame. For each frame it:

- locates the trusted frame-type metadata entry;
- accepts the frame only when the current type equals the expected type, or
  the expected type is the internal wildcard `0x46`;
- writes the fixed handler-supplied new frame type `3` to the metadata byte;
- derives the PAPT address through the existing SPTM PAPT lookup; and
- calls the existing PTE update and TLBI helpers.

The PTE helper `FUN_fffffff0270d3cc4` masks the resulting PTE bits and uses
the new type's trusted descriptor value. The TLBI helper
`FUN_fffffff0270d320c` only invalidates translations. Neither helper receives
an attacker-selected destination or arbitrary PTE payload from this handler.
The retype dossier is REA Evidence
`ev_6c9496eeffb8e891537f8732eae28cb492e7b5ba151c9bdb24cc7503a41a7a69`.
The PTE and TLBI dossiers are REA Evidence
`ev_5f9a833f50379b94541e75980414e112ce7d7c9b05b1d561f485fcb91efb66ba` and
`ev_dd7ce5fe851aa0df9dcc7e9f023f612576d7a237d96e1bbe850262a4d4f046b2`.

The expected frame-type global is stored in runtime data, so its concrete
value is not established by the file-only read of the BSS-backed address.
That is a residual runtime-state fact, not a caller-controlled input: the
handler loads it from a fixed SPTM global and still fixes the new type to `3`.

## Dispatch reachability

The handler is reached through SPTM's indirect function-id dispatch table, so
the absence of an ordinary direct caller is not a reachability proof. The
host-side SPTM analysis does establish the following narrower fact:

- `register_sptm_iommu_dispatch_table` accepts a table id, a table pointer,
  and fixed entry permissions only before the enforce-before bootstrap stage;
- it calls the trusted domain-registration routine, which validates the
  registered PAPT range before storing the entry; and
- its observed XNU-side caller is `iommu_init_driver`, which obtains the
  IOMMU driver table during bootstrap and registers the XNU-facing dispatch
  table.

The relevant registration dossiers are REA Evidence
`ev_4ebc657fe65ffbe32f057ad7e0e97ad4fcf8daeda44c7e9904421fb757c5fd3a` and
`ev_270414eb60f7fc0ec6995368c8c79efd5ca341b7da76731242566580e5284ceb`.
This constrains the observed registration path to trusted bootstrap state,
but it does not enumerate every possible SPTM domain that could later issue a
function-id dispatch. A device-side reachability test on 24A446 would not
exercise this 27.3-only entry, and flashing is prohibited.

## Verdict

**Clean static negative for arbitrary kread, kwrite, or RW in the reviewed
27.3 `REMAP_REGION_RNX` handler path.** The handler's selected range must be
page-aligned, lie inside the SPTM-managed interval, be fully covered by a
trusted PAPT record, and carry the required PAPT flag. The subsequent frame
retype uses a trusted frame metadata table, a build-global expected type, and
the fixed new type `3`. The PTE helper masks its update, and the TLBI helper
only performs invalidation.

This closes this static remap-path lead as a direct arbitrary-R/W negative. It
does not close the master kern-rw investigation or prove that no other SPTM
dispatch domain is reachable from an app. The remaining follow-up is the
domain-specific dispatch reachability map, not an unexplained address/value
sink in this handler. No device test was justified because the tested image is
not installed and the device must not be flashed.

