<!--
[INPUT]: depends on the hash-pinned 24A446 kernelcache, the extracted
        current A446/B156 AppleM2Scaler images, the historical
        AUDIT-M2SCALER reports, and the local ARM64 address-mapping tools.
[OUTPUT]: records the historical artifact provenance of the three alleged
          AppleM2Scaler +0x1088 handlers and the limits of current validation.
[POS]: host-only provenance receipt. It separates historical evidence from
       the current pinned A446/B156 artifacts. It does not close this lead,
       and it does not classify unrelated variable-index or provider paths.
-->

# AppleM2Scaler `+0x1088` address-mapping recheck — 2026-11-28

## 1. Core implementation

This is a host-only, read-only correction pass. It does not construct an
input, build a trigger, install software, or operate MiPhone.

The abbreviated values `0x9082c8c`, `0x90f1ac8`, and `0x9100b1c` are not
image-relative offsets. The historical audit uses the canonical prefix
`0xfffffe000` and records them in historical `m2s` Mach-O files.

The historical report identifies these files and bases:

| Artifact | Status | `__TEXT_EXEC` base |
|---|---|---:|
| `/path/to/sptm-resources/ios27-iosurface-uaf/out/m2s.27.0.1.macho` | **Absent from the current workspace** | `0xfffffe00090457b0` |
| `/path/to/sptm-resources/ios27-iosurface-uaf/out/m2s.27.2.macho` | **Absent from the current workspace**; build is labeled only `27.2`, not verified as `24B156` | `0xfffffe000908c900` |

The historical address mapping is:

| Handler | Historical A446 VA | A446 relative offset | Historical 27.2 VA | 27.2 relative offset |
|---:|---:|---|---:|---:|
| T1 `0x9082c8c` | `0xfffffe0009082c8c` | `0x3d4dc` | `0xfffffe00090ca1cc` | `0x3d8cc` |
| T2 `0x90f1ac8` | `0xfffffe00090f1ac8` | `0xac318` | `0xfffffe00091391bc` | `0xac8bc` |
| T3 `0x9100b1c` | `0xfffffe0009100b1c` | `0xbb36c` | `0xfffffe0009148218` | `0xbb918` |

The historical audit reports that T1, T2, and T3 accept an approximately
`0x1090`-byte custom request and write a status value at `x2+0x1088`.
It also reports that the request-size source, allocation provenance, and
selector-to-handler reachability were not proven. Those observations remain
historical until the original Mach-O files are recovered.

The earlier local mapping to `0xfffffff009...` was a coordinate collision: it
used a different canonical prefix and therefore identified unrelated current
kernelcache regions. That mapping must not be used to refute the historical
AppleM2Scaler observation.

## 2. Current pinned-artifact evidence

The current extracted AppleM2Scaler images are different artifacts with these
text ranges:

| Build | `__TEXT_EXEC.__text` start | Size | End |
|---|---:|---:|---:|
| Current A446 | `0xfffffff008cad710` | `0x1407e8` | `0xfffffff008dedef8` |
| Current B156 | `0xfffffff008ce3e30` | `0x140e30` | `0xfffffff008e24c60` |

An exact displacement census over the current standalone `__text` sections
found no direct memory operands with these displacements:

```text
displacements checked: 0x1088, 0x108c, 0x1090, 0x1094, 0x1098
A446 AppleM2Scaler hits: 0
B156 AppleM2Scaler hits: 0
```

The same exact-displacement census over the current extracted A446 and B156
kext directories found zero hits. This is a narrow current-artifact census. It
does not recover the absent historical files, and it does not classify
variable-index stores or stores whose address is formed in registers.

## 3. Disposition

The historical audit supports an AppleM2Scaler `+0x1088` memory-safety lead,
but the original bytes are absent from the current workspace. The current
pinned A446/B156 standalone images do not contain the historical addresses,
and the historical B-side artifact is not established as 24B156.

| Question | Result |
|---|---|
| Do the historical reports place the three addresses in AppleM2Scaler? | **Yes, in the historical `m2s` artifacts.** |
| Are the historical instruction bytes revalidated from the original files here? | **No; the files are absent.** |
| Is the historical 27.2 artifact verified as 24B156? | **No.** |
| Does the current pinned standalone scan prove the historical lead false? | **No.** The artifacts and address bases differ. |
| Does this pass prove arbitrary kernel read/write? | **No.** |
| Status of the historical AppleM2Scaler lead | **OPEN / historical and not revalidated** |
| Unrelated AppleM2Scaler indirect/variable-index paths | **Separate and still scoped independently** |

The standing verdict is unchanged:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

## 4. Verification

- A446 kernelcache SHA-256: `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`.
- B156 AppleM2Scaler SHA-256: `b1c1bed030657996d4b7295592cafd985b86f12be2b0be7573a253692f14294f`.
- A446 AppleM2Scaler SHA-256: `ea5eef6992e661f75499953968176f35bb0fa56c357aa036c8f9b916b40701f9`.
- `check_tools.py --task ios` passed with 21/66 known tools and 4/5 iOS tools.
- `sh ../lab/verify_inputs.sh` passed.
- This pass changed only this report and its documentation indexes; unrelated
  existing worktree changes were preserved.
- No build, installation, flash, reboot, or MiPhone operation was performed.

