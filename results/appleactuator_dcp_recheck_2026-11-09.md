# AppleActuatorDriver and DCP recheck — A15 / 24A446 → 24B156

## AppleActuatorDriver

The only changed AppleActuatorDriver routine is:

```text
24A446: 0xfffffff00858ec8c  (416 instructions)
24B156: 0xfffffff0085bb1fc  (740 instructions)
```

The old routine obtains a report identifier from the report object, reads the
requested length at `report + 0x204`, and passes the destination and length
through an authenticated virtual HID callback.  It has no equivalent maximum
length or post-callback consistency check in the function body.

The new routine adds three materially relevant checks:

- reject a report length of `0x201` or greater before the callback;
- compare the callback's produced length with the requested length and reject
  an underrun or overrun;
- log the failure and return an I/O error instead of continuing with the
  mismatched report.

The new strings are explicit: `Invalid length`, `UNDERRUN`, and `OVERRUN`.
This is high-confidence evidence of a pre-patch report-buffer memory-safety
bug class, most plausibly an OOB write when a lower-level HID provider wrote
more bytes than the destination report buffer could hold.  The exact
provider-controlled input and the final destination ownership are not
recoverable from the stripped kext alone, so exploitability is medium
confidence rather than a claimed working crash or primitive.

Reachability is the blocker for the current goal.  A fresh MiPhone `ioscensus`
run scanned 1081 services and found 32 openable class/type pairs; no
`AppleActuatorDriver` or `AppleActuatorDeviceUserClient` entry was in that
set.  The routine is therefore in the hardware/system HID path, not a
sandbox-openable user-client path on this device.  It does not provide a
sandbox-to-kernel read/write route for MiPhone.

## IOMobileGraphicsFamily-DCP `map_block_buf`

The changed routine is:

```text
24A446: 0xfffffff009a99924
24B156: 0xfffffff009ad68f8
```

Both versions look up a block descriptor, compute
`max(addr_offset + 8, size_offset + 4)`, compare it against `block_size`, and
only then perform the 8-byte address read and 4-byte size read.  24B156 adds
failure logging and rearranges the two offset loads; it does not remove or
weaken the pre-existing bound.  The new `map_block_buf` and `set_block`
strings are diagnostic/refactoring evidence, not a newly fixed OOB.

The display provider remains reachable indirectly through `AppleCLCD2`, but
the bounded MiPhone AppleCLCD2 campaigns produced typed IOKit errors or the
previously recorded input/state-dependent helper hang.  No arbitrary
destination, kernel pointer readback, credential change, or kread/kwrite
primitive was observed.

## Current conclusion

AppleActuatorDriver is the strongest newly confirmed security-fix-shaped
delta, but it is not sandbox-reachable on MiPhone.  The DCP lead is closed as
an existing-check/logging change.  The only remaining kernel-write-shaped
family in the current evidence remains the core IPC request-table path; it
still lacks a demonstrated app-controlled index and no arbitrary kernel read
or write has been verified.

Static evidence came from the A446/B156 Mach-O disassemblies and the exact
diff files under `.analysis/27.2.1_24B156`.  Device evidence came from the
fresh `ioscensus 30` run over the MiPhone SSH helper.
