# Device surface close-out — MiPhone 24A446

**Date:** 2026-11-21  
**Device:** MiPhone, iPhone SE 3 / `iPhone14,6`, iOS 27.0.1 / `24A446`  
**App:** `com.sptm-lab.SPBYHelper2`, uid 501

## Whole-plane census

`svcscan all` completed with:

```text
scanned 1685 nodes, 390 unique classes (attempts 1)
OPENABLE (20)
```

The 20 openable classes were:

```text
AGXAcceleratorG14P
AHSTemperatureReporter
AppleARMPMUPowerSensor
AppleARMPMUTempSensor
AppleCLCD2
AppleEmbeddedNVMeTemperatureSensor
AppleICA60
AppleJPEGDriver
AppleKeyStore
AppleM2ScalerCSCDriver
AppleM68Buttons
AppleMesaShim
AppleProxHIDEventDriver
AppleSPUButtonDriver
AppleSPUCT709
AppleSPUHIDDriver
AppleSPUMesaDriver
H1xANELoadBalancer
IOHIDEventDriver
IOSurfaceRoot
```

The selector-map gap classes `FairPlayIOKit`, `IOAudio2Family`,
`IOStreamFamily`, `AppleMultitouchDriver`, `AppleActuatorDriver`, and
`AppleSMC` did not appear in the openable set. This is a clean device
reachability result for this uid-501 container. It does not prove that the
corresponding kernel code is safe for an entitled platform client.

## ApplePPM external-method lead

The exact open-type probe was:

```text
probe ApplePPMCPMS -types
```

Types 0 through 7 all returned:

```text
0xe00002c7 (Unsupported)
```

No `ApplePPMUserClient` was created. This is a clean negative for the app-facing
G19 reachability branch. The large-output external-method follow-up was not
run because its required client cannot be opened from this app.

## Bounded selector control

The narrow bridge-safe control was:

```text
selsweep svc=IOSurfaceRoot sel=10 pats=1 secs=1
```

It exercised one service, one pattern, 60 declared shapes, and 12 calls, with
zero reached handler calls and no crash. This is only a bounded reachability
readout. It is not a negative for the whole selector family because the helper
reported zero reached calls.

## CoreTrust/amfid mutation control

The helper ran:

```text
amfid control
amfid fuzz 40 20261121
```

The control was rejected with the expected invalid-code-signature result. The
40-mutation run reported `loaded/unusual surfaced: 0`, and the helper remained
responsive. This is a clean negative for the bounded mutation corpus and its
root-parser anomaly oracle. It is not a proof that every amfid/CoreTrust input
path is safe.

## Scope boundary

These results close only the named device branches above. They do not close
the kernel read disclosure recorded in
`results/g14_decmpfs_read_positive_2026-11-21.md`, and they do not establish
arbitrary kernel read/write or uid 0.
