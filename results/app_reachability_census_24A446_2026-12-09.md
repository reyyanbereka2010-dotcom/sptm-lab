# App-reachability census — uid-501 → IOKit user clients (iPhone17,5 / 24A446)


## 1. Method [O]

`svcscan` walks the whole IOService plane (`IOServiceMatching("IOService")` →
`IOServiceGetMatchingServices`), snapshots every node, then attempts
`IOServiceOpen(node, task, type)` for `type ∈ 0..7`, recording which `(class,
type)` pairs open. No method is called. Non-destructive.

## 2. Live result [O]

```
svcscan: scanned 1173 nodes, 318 unique classes (attempts 1)
OPENABLE (17):
  AGXAcceleratorG17P                    types=[1]
  AHSTemperatureReporter                types=[2]
  AOPTouchHIDDriver                     types=[2]
  AppleARMPMUPowerSensor                types=[2]
  AppleARMPMUTempSensor                 types=[2]
  AppleCLCD2                            types=[0,1,2,3,4,5,6,7]
  AppleEmbeddedNVMeTemperatureSensor    types=[2]
  AppleJPEGDriver                       types=[0,1,2,3,4,5,6,7]
  AppleKeyStore                         types=[0,1,2,3,4,5,6,7]
  AppleM2ScalerCSCDriver                types=[0,1,2,3,4,5,6,7]
  AppleM68Buttons                       types=[2]
  AppleProxHIDEventDriver               types=[2]
  AppleSPUHIDDriver                     types=[2]
  AppleSPUVD6287                        types=[2]
  H1xANELoadBalancer                    types=[1,4]
  IOHIDEventDriver                      types=[2]
  IOSurfaceRoot                         types=[0]
```

Explicit `ioscall` confirmations (`IOServiceOpen kr=0x0`):

| service | type | open | note |
| --- | --- | --- | --- |
| `IOSurfaceRoot` | 0 | `kr=0x0 conn=0x16f3` | control |
| `AppleKeyStore` | 0 | `kr=0x0 conn=0x3bc3` | control |
| `AppleM2ScalerCSCDriver` | 0 | `kr=0x0 conn=0x1743` | all types open |
| `H1xANELoadBalancer` | 1 | `kr=0x0 conn=0x5560b` | ANE user-client entry |
| `AGXAcceleratorG17P` | 1 | `kr=0x0 conn=0x49d0b` | GPU entry |
| `AppleJPEGDriver` | 0 | `kr=0x0 conn=0x49e07` | — |
| `AppleH16ANEInterface` | — | **not found** | not the app-facing ANE node |

## 3. Interpretation [O]

- **All campaign candidate stacks are app-reachable.** The ANE path is
  `H1xANELoadBalancer` types `[1,4]` (not `AppleH16ANEInterface`, which is not a
  matchable service for the app); M2Scaler, JPEG, KeyStore, CLCD2 open on **all**
  types; AGX on type 1; IOSurfaceRoot on type 0.
- **Reachability is therefore NOT the blocker** for the ANE/M2Scaler/AGX/JPEG
  leads. Those leads are gated only on the primitive half (a free-without-
  invalidate or an OOB that lands usefully), which the condition-1 audit found
  absent for the ANE command data-only types.
- This reproduces the set already recorded in
  `root16e/findings/wave1_sensors_misc_2026-12-04.md` and
  `root16e/findings/app_openable_uc_copy_audit_2026-12-03.md`, now re-confirmed
  on the live `24A446` device.

## 4. Verdict against the objective [O]

Reachability gate: **OPEN** for the candidate stacks. It does not by itself yield
a kernel read/write primitive; the live verdict stays `kread backend: NONE`,
`kwrite backend: NONE`, uid 501. Advancing the ANE/M2Scaler/AGX leads past their
primitive-half gap requires a destructive trigger (kernel panic → reboot), which
is held pending explicit operator authorization.

