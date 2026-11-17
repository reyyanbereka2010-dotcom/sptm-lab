# Registry probe ABI fix and DART recheck — 2026-11-09

## Defect found

The SPBY `reg NAME` command declared `IORegistryEntryCreateCFProperties` with
the output-dictionary and allocator arguments reversed. The call site passed
`nil` as the output pointer and `&propsRef` as the allocator. On MiPhone this
crashed the helper while CoreFoundation decoded the returned registry data.

The device crash report was a userspace `VTDraw` fault, not a kernel panic:
`EXC_BAD_ACCESS` / `SIGBUS`, faulting at `0x30002`, with the stack through
`IOCFUnserializeBinary`, `IORegistryEntryCreateCFProperties`, and
`BuiltinShell.cmdRegistry`.

## Fix

`JBApp/SSHServer.swift` now matches the imported IOKit ABI:

```text
IORegistryEntryCreateCFProperties(entry, &properties, allocator, options)
```

The allocator is passed as `kCFAllocatorDefault`, and the output is retained
from the correctly typed `Unmanaged<CFMutableDictionary>?` pointer.

## Verification

- `git diff --check`: passed.
- Signed device build for MiPhone: `BUILD SUCCEEDED`.
- Reinstalled and relaunched `com.sptm-lab.SPBYHelper2`.
- `reg IODARTMapper`: returned class and `IOClass` without crashing.
- `reg AppleT8110DART`: returned class and `IOClass` without crashing.
- `reg IODARTMapper -full`: returned without crashing.
- DART open-type sweep 0–7: all returned `0xe00002c2` (`BadArgument`), no
  successful user-client open.
- Post-check: uid/euid remained 501; `krwprep` still reports kread/kwrite
  backends `NONE` and target proof `CLOSED`.

## Security boundary

This was a harness ABI bug and a userspace crash only. It did not produce a
kernel read/write, privilege transition, or new DART reachability. The fixed
registry probe makes subsequent negative DART results trustworthy.
