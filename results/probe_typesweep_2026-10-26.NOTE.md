# Note on results/probe_typesweep_2026-10-26.txt (not edited)

Line `AppleUSB20XHCILightningP svc=0x720b ...` is the probe's display of
`AppleUSB20XHCILightningPort`. The display padded names to 24 characters with
`String.padding(toLength: 24, ...)`, which truncates longer names. Matching always
used the full name, so the instance was real. The padding is fixed in
JBApp/SSHServer.swift (2026-11-09) and the app was rebuilt and reinstalled.

Rechecked 2026-11-09 with the full name: `AppleUSB20XHCILightningPort` and
`AppleT8101USB20XHCILightningPort` match the same instance and return
Unsupported (0xe00002c7) on all eight types. See
results/miphone_recheck_2026-11-09/SUMMARY.md.
