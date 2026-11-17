# iOS 27.0.1 driver recheck — USB, DART, serial, Orion

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446. Host-side static review only;
no install, launch, or device execution was performed in this pass.

## Result

No relevant driver currently supplies an app-reachable kernel read/write path.

| Surface | Evidence | Result |
|---|---|---|
| USB / DART / serial / Orion | 40 matching fileset entries in `lab/kc/kernel-24A446.decompressed` | 0 external-method tables in `kctriage_all_24A446.json`; 0 exact app-openable classes in the 21-service census |
| `AppleUSBSerial` / `AppleUSBACMData` | `au_research/appleusbserial_sel1_output_record_oobwrite_26A5421a/REPORT_DRAFT.md` | macOS 27.0 / 26A5421a only; the provider and bundle are absent from the iOS kernel image |
| `AppleOrion` / `AppleHSAIDSerialUserClient` | iOS kernel strings and IO personality | Requires `hsaid-uart` under `AppleOnboardSerialSync`; absent from the exact app-openable census. The custom user-client slot has no mapping override; the memory slot resolves to the base stub |
| `IODARTFamily` / `IODARTMapperClient` | `reports/dart_userclient_audit_24A446.md` | Introspection-oriented selectors only; the mapper client is not openable and exposes no user-controlled map/unmap route |

The exact app-openable census remains:

```text
AGXAcceleratorG14P AHSTemperatureReporter AppleARMPMUPowerSensor
AppleARMPMUTempSensor AppleCLCD2 AppleEmbeddedNVMeTemperatureSensor
AppleICA60 AppleJPEGDriver AppleKeyStore AppleM2ScalerCSCDriver AppleM68Buttons
AppleMesaShim AppleProxHIDEventDriver AppleSPUButtonDriver AppleSPUCT709
AppleSPUHIDDriver AppleSPUMesaDriver AppleUserHIDEventService H1xANELoadBalancer
IOHIDEventDriver IOSurfaceRoot
```

There is no USB, DART, serial, or Orion class in that list.

## kread/kwrite correction

The previous `SPTMBypass.kread64()` implementation sent an
`SPTM_UPDATE_PTE` request with a read flag and returned the raw 8-byte wire
reply. That reply is also used for status codes, so values such as
`0xe0000002` or `0xff` were not kernel reads. `kwrite32()` and `kwrite64()`
had the same unverified transport assumption.

The root `sptm_jb.py` now requires an explicit `KernelRWBackend` for
`current_proc_or_ucred`, `kread64`, `kwrite32`, and `kwrite64`. With no backend,
it raises `KernelRWUnavailable` before opening the wire gate. This is a
fail-closed repair of the interface, not a newly discovered kernel primitive.

`SPTMKernelAgentBackend` is provided as an opt-in adapter for a future,
operator-supplied kernel-side peer using the existing wire format. It is not
attached by the CLI and it rejects the helper's `errNoKernelPrimitive` reply.

`test_kernel_rw_boundary.py` verifies that raw SPTM replies are never promoted
to kernel data and that a future verified backend can receive the operations.

## Remaining driver lead

`AppleM2ScalerCSCDriver` is still the only app-openable driver with a serious
structural UAF similarity to the public scaler research. Its 24A446 teardown
layout differs from later builds, but no arbitrary read, write, pointer leak,
or uid-0 result has been demonstrated. It remains a crash/root-cause lead,
not a kread/kwrite backend.
