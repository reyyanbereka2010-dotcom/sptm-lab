# 24B156 small-delta kernel audit — iPhone SE 3 / A15

## Scope

Read-only comparison of the locally available
`iPhone14,6_27.2.1_24B156_Restore.ipsw` against the existing 24B119 kernelcache.
The IPSW identifies the target as iPhone SE (3rd generation), iPhone14,6,
`t8110`/A15, with `kernelcache.release.iphone14c`. No device install, launch,
crash pressure, memory corruption, credential modification, or exploit
construction was performed.

## Inputs

| Build | Artifact | SHA-256 |
|---|---|---|
| 24B119 | `lab/kc/kernel-24B119.decompressed` | `61b0a7e7511993bed11d591654addd989da1876f95e0c34c9d8b73512a220974` |
| 24B156 | `firmware_27_2_1/kernel_extract/24B156__iPhone14,6/kernelcache.release.iPhone14,6` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The raw kernelcache hashes differ, but the difference is not functional code.

## Results

### Functional code

All 256 fileset entries have byte-identical `__TEXT_EXEC.__text` sections
between 24B119 and 24B156. This includes the kernel and the prior KRW-relevant
surfaces:

| Component | `__text` bytes compared | Differing bytes |
|---|---:|---:|
| `com.apple.kernel` | 9,010,852 | 0 |
| `com.apple.iokit.IOSurface` | 214,580 | 0 |
| `com.apple.driver.AppleAVE2` | 1,916,664 | 0 |
| `com.apple.driver.AppleH11ANEInterface` | 1,391,540 | 0 |
| `com.apple.driver.AppleM2ScalerCSCDriver` | 1,314,352 | 0 |
| `com.apple.driver.AppleDCP` | 36,644 | 0 |
| `com.apple.filesystems.apfs` | 1,393,084 | 0 |
| `com.apple.driver.AppleFirmwareKit` | 327,156 | 0 |

The kernel `__DATA_CONST.__const` section is also byte-identical (719,608
bytes). The prior 24A446→24B119 guard changes therefore remain the relevant
code delta; 24B156 does not add or remove a guard, indexed store, copy boundary,
lock operation, or reference-counting operation in these components.

### Non-functional differences

The raw differences are confined to kernelcache metadata/build products:

- Mach-O/header UUID material and embedded build identifiers;
- XBS/Xcode source-root strings;
- prelink plist build values and digests;
- the decmpfs kext's two embedded source paths.

`kext_func_diff.py` reports 113 functions on both sides for
`com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`, with no function
delta; its two added and two removed strings are only source paths.

## Verdict

**24B156 is not a new KRW lead for the SE 3.** Confidence: **High** for the
compared kernelcache code. It is effectively a metadata/build-product refresh
relative to 24B119 for the kernel and relevant drivers. There is no new
security fix, regression, or newly reachable kernel write sink in this delta.

The current non-weaponized frontier remains unchanged:

1. decmpfs: confirmed read-side disclosure, no verified kernel pointer or write;
2. IOSurface selector 17: reachable lifecycle/UAF hypothesis, no controlled
   replacement or arbitrary destination/value;
3. IPC request-table: write-shaped static code, but producer invariant remains
   unbroken.

`kread backend: NONE`, `kwrite backend: NONE`, and `target proof: CLOSED` remain
the evidence-backed status. A MiPhone run is not justified by this specific
delta because the new build contains no changed executable code to validate.
