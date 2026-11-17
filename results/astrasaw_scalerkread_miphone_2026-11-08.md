# AstraSaw ScalerKRead MiPhone run — 2026-11-08

## Target

- Device: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446
- Process identity: device app, not a privileged helper
- Path: `AppleM2ScalerCSCDriver` t8110 selector-11 state readback

## Device evidence

```text
opened scaler connection
readBack 664B, 0 kptrs
warm-up 12/12
reverse warmup 8/8
post-warmup readBack 664B, 0 kptrs
pre vs post-warmup: 0 byte diffs out of 664
setClientProperty(type=0): kr=0
transform: accepted
calibrate found 0 changed QWORDs
calibration FAILED
```

The returned 664-byte buffer began with ordinary scaler state bytes and did not
contain a kernel-shaped pointer. The address-dependent marker calibration did
not identify an output offset, so the candidate readback cannot be promoted to
`kread64`.

## Verdict

The scaler readback path is reachable on MiPhone, but this run produced no
kernel read, kernel write, credential change, or uid-0 transition. The probe
exited normally with no device fault.
