# AppleCLCD2 / iOS 27.0.1 `24A446` panic archive

Historical evidence archive for the AppleCLCD2/DCP assertion-style kernel panic.
This folder was assembled from existing files only. No trigger was run, and no
device was flashed, restored, rebooted, or otherwise operated while assembling
it.

## Exact target

| Item | Value |
|---|---|
| Product | `iPhone14,6` |
| SoC / architecture | `8110` / `RELEASE_ARM64_T8110` |
| OS | iPhone OS `27.0.1`, build `24A446` |
| Kernel | Darwin `27.0.0`, `xnu-13432.2.10~2` |
| Kernel UUID | `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577` |
| Fileset kernelcache UUID | `33AEA4ED-4609-712B-A2AC-C3D58A8EF00E` |
| SPTM | `SPTM-820.0.22` |
| Security state | `roots_installed=0`, secure boot enabled |
| Static kernelcache used by the follow-up | `lab/kc/kernel-24A446.decompressed` |
| Static kernelcache SHA-256 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |

The product/build values above come from the panic reports and the later
MiPhone replay receipts. Do not substitute the `23E254` / `iPhone17,5` target
used by the related `root16e` wave-1 report.

## Trigger surface

The historical trigger was an unprivileged (`uid=501`) `SPBYHelper2` request
(the panicked task is reported as `VTDraw`) using:

```text
IOServiceOpen("AppleCLCD2", type=0)
IOConnectCallMethod(selector=27,
                    scalarInputCount=0,
                    structInputSize=16,
                    scalarOutputCount=1,
                    structOutputSize=0)
```

The original sweep command was `clcd2 strsweep 127`. It tried selectors
`0..127` with 16 struct-input shapes and zero-filled struct bytes. The
decisive call was selector `27` with the second shape (zero-based shape index
`1`): `(si=0, sis=16, so=1, sos=0)`. The 16-byte request is interpreted by the
corrected static analysis as a `{u64 address, u32 length, u32 pad/options}`
memory-descriptor request; the historical input was `{address=0, length=0}`.
Selectors `0..26` completed with `0xe00002c2` in the instrumented boundary
run.

## Observed panic evidence

All three archived reports have the same panic class and message:

```text
panic(cpu 5 caller ...): "IOReturn map_memory_dart(IOMapper *, IOMemoryDescriptor *, IODirection, IODMACommand **, dva_t *): IODMACommand::genIOVMSegments failed with 0xe00002e8\n" @DCPUtils.cpp:57
```

`0xe00002e8` is `kIOReturnOverrun`; the failure reaches an unconditional
`panic()` in `map_memory_dart`. The reports identify `IOMobileGraphicsFamily`
and `IOMobileGraphicsFamily-DCP` in the backtrace and classify the result as a
kernel DoS, not a kernel read/write primitive.

| Evidence | Timestamp | Incident | Kernel-cache slide | Slid panic caller |
|---|---|---|---:|---:|
| `evidence/panic_clcd2_strsweep_2026-11-16_220129.ips` | `2026-11-16 22:01:29 -0600` | `69F50151-C84A-424F-86CB-CC3BAEBE250B` | `0x45cb0000` | `0xfffffff04f77dd24` |
| `evidence/panic_clcd2_strsweep_2026-11-16_220342.ips` | `2026-11-16 22:03:42 -0600` | `5E5F2D04-7A5C-4C7E-B109-18DE95F4A2FE` | `0x32770000` | `0xfffffff03c23dd24` |
| `evidence/panic_clcd2_poc_2026-11-17_strsweep127.ips` | `2026-11-16 23:17:01 -0600` | `FCFC2FAA-29B8-4D3E-BBFB-94336AAC285E` | `0x4aa6c000` | `0xfffffff054539d24` |

After removing the slide, each caller is the same unslid VA:
`0xfffffff009acdd24`. The corresponding panicked task PIDs were `347`, `362`,
and `744`; the PoC report is the third row above.

## 24A446 static addresses and call chain

These are unslid VAs from the 24A446 kernelcache; they must not be paired with
the addresses in the 23E254 wave-1 report.

| Component | Address / value | Meaning |
|---|---:|---|
| Kernelcache base | `0xfffffff007004000` | chained-fixup decode base |
| Selector-27 dispatch cell | `0xfffffff0080334d8` | resolves to the handler below |
| Selector-27 handler | `0xfffffff009ac9bf4` | accepts only `structInputSize == 0x10`; `scIn=0`, `scOut=1` |
| `[client+0xd8]` vtable `+0x770` | `0xfffffff009a9ad6c` | `IOMobileFramebufferAP::create_lpr_metadata` |
| DCP map veneer | `0xfffffff009ab1130` | loads the DART mapper, then branches to the mapper helper |
| `map_memory_dart` | `0xfffffff009acdac8` | corrected `LC_FUNCTION_STARTS` function start |
| Stage-5 panic LR | `0xfffffff009acdd24` | printed as the panic caller |
| Panic auth stub | `0xfffffff009ae3560` | enters kernel `panic()` |

The accepted handler path is:

```text
sel 27
  -> handler 0x9ac9bf4
  -> [client+0xd8]->vtable+0x770
  -> create_lpr_metadata 0x9a9ad6c
  -> DCPLink::allocateDescWithAddressRange
  -> MemDescRelay::withAddressRange
  -> DCP map veneer 0x9ab1130
  -> map_memory_dart 0x9acdac8
  -> genIOVMSegments() == 0xe00002e8
  -> panic at DCPUtils.cpp:57
```

The descriptor is created over the calling task's address range. The static
follow-up found no cross-task mapping, out-of-bounds arithmetic, stale state,
or CPU kread/kwrite primitive on this path. The existing caller-side error
branch is unreachable because `map_memory_dart` panics instead of returning an
error.

## Provenance and reproducible checks

Evidence in `evidence/` is a byte-for-byte copy of:

```text
/path/to/sptm-lab/results/panic_clcd2_poc_2026-11-17_strsweep127.ips
/path/to/sptm-lab/results/panic_clcd2_strsweep_2026-11-16_220129.ips
/path/to/sptm-lab/results/panic_clcd2_strsweep_2026-11-16_220342.ips
```

Verify the archive without touching a device:

```sh
cd /path/to/sptm-lab/results/clcd2_24A446_panic
shasum -a 256 -c SHA256SUMS
```

The existing host-only static command from the related report is also
non-destructive, but it analyzes **23E254**, not 24A446:

```sh
cd /path/to/sptm-lab
~/pwnenv/bin/python root16e/findings/data/wave1_clcd2_dcp_2026-12-04.py
```

The historical trigger implementation is in
`JBApp/SSHServer.swift:7717-7947` (`cmdCLCD2`, especially the `strsweep`
branch at `:7840-7947`). It was not copied here because it is a destructive
kernel-panic trigger and the working file already had pre-existing user changes.
`lab/overnight_dcp_probe.sh` documents a `strsweep_va` mode as safe, but that
command is not present in the current `SSHServer.swift`; it was not run or
copied as a verified harness. The standalone `apclcd2-dma-panic-dos/` folder
contains logs only in this checkout.

Do **not** use `clcd2 strsweep 127` or `clcd2 strsweep 27 min=27` as a safe
reproduction command. They are retained here only as historical provenance;
no destructive trigger is included in the runbook.

## Related build-separated static audit

`root16e/findings/wave1_clcd2_dcp_2026-12-04.md` is a host-only audit of
`23E254` / iPhone17,5. It found the 23E254 custom dispatcher
`0xfffffff009d53a44`, table `0xfffffff0081359b8` with `0x18` stride, and
selector-6 handler `0xfffffff009d540fc`; selectors 52 and 81 remained
unproven scalar-to-pointer candidates on that different build. Those addresses
and conclusions are included here only to preserve provenance and must not be
used as 24A446 offsets.
