# ANE archive audit — 2026-11-08

## Verdict

`/Users/USER/Downloads/ane_ane_ane.zip` does not provide a verified
kernel read/write primitive or uid-0 path for the current target
`iPhone14,6 / A15 / iOS 27.0.1 / 24A446`.

The archive is a source-only ANE reachability and heap-corruption PoC written
for a different service/layout: its headers identify iPhone 15 Pro/A17 Pro on
iOS 26.1, and its direct path requires the entitlement
`com.apple.ane.iokit-user-access`. Its `ane_overflow_exploit` phase is an
unverified heap-corruption attempt that was not executed.

## Artifact

- Archive SHA-256: `fd73549f09b09f3157a957dbd1b2f721260f34d6d3969916f06e400fd42900bc`
- Contents: `ane_probe.c/.h`, `ane_overflow.m/.h`, and macOS metadata only.
- No compiled binary, model bundle, provisioning profile, or entitlement file
  is included.
- Host syntax checks passed with the iPhoneOS SDK. The Objective-C file emitted
  seven deprecation warnings for `mach_port_destroy`; this is not a device
  compatibility result.

## What the source actually does

`ane_probe.c` enumerates ANE service names and tries user-client types 0
through 8. It treats any successful `IOServiceOpen` as proof that the CVE
overflow is exploitable. That conclusion is too strong: opening a service is
only reachability evidence, not proof of the vulnerable selector, a corrupting
write, arbitrary kernel memory access, or privilege escalation.

`ane_overflow.m` has two trigger paths:

1. A CoreML path that expects model resources such as `ane_variant_*` and
   `ane_conv_overflow` in the app bundle, then interprets CPU-success/ANE-error
   differences as an overflow boundary. The archive contains none of those
   model resources, and an ANE error alone does not establish an OOB write.
2. A direct IOKit path that opens `H11ANEIn`/`H16ANEIn`, uses the old ANE
   selector and request layout, and explicitly logs that it requires
   `com.apple.ane.iokit-user-access`.

The exported `ane_overflow_exploit` function additionally performs a large
Mach OOL allocation spray and scans for apparent heap corruption before
claiming that the next step is to shape a kernel-R/W payload. That is a
corruption experiment, not a demonstrated kread/kwrite primitive, and was not
run.

## Target mismatch

The repo’s device and firmware evidence closes this lead for the current A15
target:

- `H11ANEIn` is not openable for types 0–8 (`0xe00002c7`).
- Only `H1xANELoadBalancer` and `ANEDriver` types 1/4 open; these are the
  bounded data-plane clients, not the archive’s Table-A control plane.
- The local selectors reject the archive’s closest request shapes with
  `0xe00002c2` before program creation.
- The 24A446 AppleH11ANEInterface audit covered 57 functions, 11,005
  instructions, and 988 store sites with zero declared-size or user-offset
  store violations.
- The reachable indexed stores are bounded by kernel-internal state; the
  previously identified indexed-store paths are in the excluded,
  entitlement-gated control-plane component.

These observations are recorded in `STATUS.md` §§117, 129, 146.3–146.4 and
180, `reports/cve_priority_triage_27.0.1.md` §8.1,
`docs/OPERATIONAL_TRUTH.md`, and
`results/external_ane_direct_trigger_2026-11-08.md`.

## Result

No archive code was added to the app, no heap spray or overflow trigger was
run, and no MiPhone execution was performed. The ANE archive is therefore
closed as a target-mismatched source lead for A15/24A446; it yields neither
kernel R/W nor uid 0.
