# SPTM 27.3 alias/PTE-remap audit — kernel R/W gate

<!--
[INPUT]: depends on the shipped 27.3 beta 24C5037i SPTM image, its
         PAPT-registration and DART-configuration routines, REA function
         dossiers, the decoded 27.3 DeviceTree, and the host SPTM/IOMMU
         bootstrap sources.
[OUTPUT]: records whether the alias-registration, PTE-remap configuration,
          or IOMMU refcount-validation paths expose an attacker-selected
          address, PTE value, or metadata transition that can provide
          arbitrary kread, kwrite, or RW.
[POS]: host-only continuation for the kern-rw investigation. It closes this
       alias/configuration lead only and does not claim that all SPTM domains
       or all kernel R/W surfaces are closed.
-->

## Scope and device boundary

This audit follows the 27.3 beta alias and PTE-remap surfaces identified by
the new diagnostics `no primary range found for requested alias`,
`reserved VA range must not have a physical address`, and the configuration
checks for `allow-pte-remap`, `relaxed-rw-protections`, and
`pte-remap-carveout-only`.

The question is narrow:

> Can an untrusted caller select a physical alias, kernel PTE, or metadata
> transition that becomes arbitrary kernel read, kernel write, or RW?

The work was host-only. MiPhone was not installed to, flashed, restored,
updated, rebooted, or moved through recovery. No iOS image was put on the
device.

## Input identity and DeviceTree result

| Item | Value |
|---|---|
| Build | iOS 27.3 beta / `24C5037i` |
| SPTM image | `/path/to/sptm-resources/results/sptm_firmware_extract/27.3_24C5037i/sptm_24C5037i.bin` |
| SPTM SHA-256 | `caee8447264a644e31ea2e729dde3b1c74d19dc1ed547b29bfaa6b3d2ef2106e` |
| DeviceTree | `/path/to/sptm-resources/lab/dt/27.3/dtree.raw` |
| DeviceTree parse | `243828` input bytes, `243828` parsed bytes, `338` nodes |

The decoded DeviceTree was searched by property key. It contains zero
instances of `allow-pte-remap`, `relaxed-rw-protections`,
`pte-remap-carveout-only`, `issue-gmmu`, `pte-remap`, or `pt-remap`. The
absence is a signed-configuration observation for this artifact. It does not
prove that a different build or an unobserved runtime source has the same
configuration.

## PAPT alias registration

The PAPT registration routine is `FUN_fffffff0270d4fe0`, reached from the
bootstrap registration path `FUN_fffffff0270b2cc8`. Its registration-time
checks establish the following:

- a null name is rejected unless the reserved-VA flag permits it;
- a zero mapping count is accepted only with the required no-mapping flag;
- the bootstrap type and global range-count limit are bounded;
- the backward flag cannot be combined with the other registration flags;
- an alias range is accepted only when an existing non-reserved primary
  range fully covers `start + count * 0x4000`;
- a physical address is rejected for a reserved virtual range; and
- the range record is stored only after these checks pass.

The alias check therefore selects from trusted PAPT records. It does not
translate an app-supplied physical address, allocate a caller-selected PTE,
or copy a caller-selected value into a page-table entry. The registration
function's REA dossier is Evidence
`ev_83446c676452db9042ea43fc244febfa171eb2793b743dce33babfb0d46bd639`.

The observed caller is bootstrap code, not an app-facing service. This
limits the finding to the static registration path: the complete set of
possible SPTM domains is not enumerated by this audit.

## PTE-remap and relaxed-protection configuration

The large DART initialization/configuration routine beginning at
`FUN_fffffff0270ccad0` reads the DeviceTree booleans and applies mutually
exclusive policy checks:

1. `allow-pte-remap` requires a nonzero internal remap capability.
2. `pte-remap-carveout-only` cannot be true when PTE remap is disabled.
3. `relaxed-rw-protections` and `allow-pte-remap` cannot both be true.

The routine then builds internal DART state from DeviceTree data and hardware
registers. The reviewed code is configuration parsing and policy validation;
it does not accept a user pointer, arbitrary PTE payload, or user-selected
physical destination. The retained analysis is REA Evidence
`ev_ba93f8ebf1f759f40ab95ff20fbeef22ab4f88e2877207b679db4c65c4f02f9d`.

Because the signed 27.3 DeviceTree has none of the three relevant property
keys, the mutually exclusive configuration branch is not enabled by this
artifact. This is a build-specific reachability result, not a claim about
future firmware.

## IOMMU reference-count validation

The FTE/IOMMU validator beginning at `FUN_fffffff0270dda6c` verifies that the
type class is the expected class, that IOMMU read references do not exceed
ordinary read references, and that page flags and active references are
consistent. It rejects a nonzero write/execute reference count and an
unsupported flag before clearing the low page-flag bits.

These operations validate trusted metadata. They do not use a caller-selected
address or value as a write destination, and they do not expose a readback
buffer. The validator dossier is REA Evidence
`ev_723ac7f0895ee977fc1054ae08bf01f9c05a2af7e9d4faaf09f4cf01a12a368e`.

## Verdict

**Clean static negative for arbitrary kread, kwrite, or RW in the reviewed
27.3 alias/PTE-remap configuration lead.** Alias registration requires
coverage by a trusted primary PAPT range and rejects invalid reserved and
physical-address combinations. The DART configuration path only parses
trusted boot properties and enforces policy constraints. The 27.3 signed
DeviceTree does not enable the relevant remap or relaxed-protection keys. The
IOMMU validator checks reference-count invariants without an attacker-selected
address or value sink.

This closes this alias/configuration lead only. It does not close the master
kern-rw investigation, prove that no other SPTM dispatch domain is reachable
from an app, or turn the existing decmpfs disclosure into a write primitive.
No device test was justified because the installed device build is not the
27.3 beta artifact and flashing is prohibited.

