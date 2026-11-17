# AstraSaw SE 3 indexed-store recheck — 2026-11-08

Target image: iPhone14,6 / A15 / t8110 / iOS 27.0.1 / 24A446.

## Scan

The openable-user-client indexed-store scanner was rerun at direct-call depth
6 over `results/kctriage_all_24A446.json`:

```text
reachable indexed stores: 116
unique (kext, function) pairs: 21
```

All 116 rows are in `com.apple.driver.AppleH11ANEInterface`. No additional
openable kext contributes an indexed store in this deeper direct-call closure.

## Triage

- The additional selector-2 rows are internal initialization/record-table
  operations and zeroing loops.
- The selector-1 rows are bounded bitmap/stack or internal record paths already
  covered by the ANE reachability audit.
- No row establishes an attacker-controlled kernel destination, an arbitrary
  address load, or an arbitrary address store.
- The sandbox registration-array lead remains outside the app-openable dispatch
  set; its index is a kernel-global counter and its callback reachability is not
  app-backed.

## Result

The t8110/A15 adaptation does not need another selector-map change. The built
IPA remains a diagnostic candidate probe: it must not report `kreadWorks`,
`kwriteWorks`, or `uid=0` from changed output, a surviving transform, or a
userspace alias. A verified kernel primitive still requires an address-
dependent read/write observation or a credential transition.

The scan was host-only; no install, launch, or device campaign was performed.
