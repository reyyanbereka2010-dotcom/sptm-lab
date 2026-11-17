# iOS 27.2.1 A15 IPSW forensic diff

## 1. Patch vs. Feature Verdict

**Verdict: benign point-release at the kernel/driver layer, with the 27.2 security fixes already present; no 27.2.1-only kernel regression identified. Confidence: High for the kernel and inspected drivers; Medium for the entire IPSW because SEP was not semantically analyzed.**

The target is the production iPhone SE (3rd generation), `iPhone14,6` / A15 / `t8110`, build `24B156`. The exact IPSW and BuildManifest verification are recorded in `research_notes/iOS 27.2.1 A15 kernel diff/ipsw_retrieval.md`.

The controlling comparison is production 27.2 `24B119` → production 27.2.1 `24B156`:

- The generated diff README reports no updated kernel KEXT entries; only 53 filesystem Mach-O files, one SystemOS Mach-O, three firmware payloads (AOP/DCP), 35 dylibs, and an entitlement change are listed: `.analysis/27.2.1_24B156/diff/b119_to_b156/27_2_24B119_vs_27_2_1_24B156/README.md`.
- The corrected scan covers all 255 common KEXTs. Every entry has equal function counts and `cand=[]`; the aggregate is zero candidate added unsigned-bound functions: `.analysis/27.2.1_24B156/kext_delta_b119_b156_correct.json`.
- The extracted kernel `__TEXT_EXEC` bytes are identical. The kernel’s 1,824 differing bytes are metadata/data churn; the only changed code-or-const section identified is a 74-byte AppleFSCompression `__cstring` section containing build/source paths: `research_notes/iOS 27.2.1 A15 kernel diff/ipsw_retrieval.md`.

The material 27.0.1 `24A446` → 27.2.1 delta is therefore a **27.2** delta, not a new 27.2.1 delta. The 24B5099f and 24C5037i images show broad development-build churn and are useful controls only; their updated-KEXT inventories must not be attributed to 24B156.

## 2. Root Cause & Bug Class Analysis (If Patched)

The clear patched issue in the production lineage is the 24A446 decmpfs chunked-zlib disclosure, fixed by 27.2 `24B119` and inherited unchanged by 24B156. Its class is a **bounded kernel heap information disclosure caused by a missing output-validity check**, not an arbitrary kernel read or write.

On 24A446, a type-4 chunked decmpfs input could make a valid zlib chunk produce zero bytes. The decoder accepted the short output without rejecting the chunk or initializing the remainder of the 64 KiB slot. A subsequent `read()` copied that stale slot back to the sandboxed caller. The measured disclosure was one slot, read-only, unstable, and did not yield a stable kernel pointer, KASLR base, `ucred` address, or write target. The evidence and claim boundary are in `results/kernel_read/README.md`.

The A446→B156 KEXT diff records the corresponding AppleFSCompression version/size change and the added diagnostic string `chunk %u produced %lld of %lld expected bytes`; the local kernel-read record attributes the actual length validation to 24B119. The B119→B156 comparison contains no AppleFSCompression KEXT delta, so this fix is **27.2-only**, not a 27.2.1 change.

Apple’s published 27.2 advisory also lists AVE, ANE, IOSurface, IOMobileFrameBuffer, IOStorageFamily, IOHIDFamily, IOKit, and kernel issues. The public-writeup review in `research_notes/iOS 27.2.1 A15 kernel diff/security_writeups_v2.md` does not establish an A15/iPhone14,6 arbitrary kread+kwrite for any of them.

## 3. New Attack Surface & Regressions (If Introduced)

No new kernel or driver attack surface is identified in the B119→B156 diff. There is no observed removal of a bounds check, new unsigned indexed-store candidate, changed integer-width check, weakened entitlement gate, or altered kernel locking/reference-counting path in the inspected code. The equal `__TEXT_EXEC` results cover `com.apple.kernel`, APFS, IOSurface, AppleM2ScalerCSCDriver, AppleH11ANEInterface, AppleAVE2, AppleJPEGDriver, AppleDiskImages2, AppleT8110DART, and AppleMobileDispH14P-DCP.

The 27.2.1-only binary changes are limited to same-size AOP `__DATA.__data`, DCP `__DATA.__data`/`_rtk_data_uuid`, userland binaries/dylibs, and a new Setup intelligence-reporting entitlement. The generated firmware diffs do not show DCP instruction changes. These are changes worth tracking for product behavior, but they do not identify a kernel memory-corruption sink or a new app-reachable IOKit path.

The SEP payload changed substantially in the raw component comparison, but it was treated as opaque and was not assigned a vulnerability meaning. That is the main reason the whole-IPSW confidence is Medium rather than High; it is not evidence of an iPhone kernel regression.

## 4. Reachability & Privilege Boundary

The decmpfs issue was reachable from a sandboxed app through ordinary file-backed decompression and crossed into kernel heap disclosure, but only as a bounded read. On the tested 24A446 MiPhone path, the existing SPTM `kread64` route remained a stub, scaler/IOSurface probing did not produce a stable kernel pointer, and no kernel write or UID transition was demonstrated; those limits are recorded in `results/kernel_read/README.md` and the related MiPhone result logs.

For 24B156 specifically, no install, restore, exploit execution, or device-side trigger was performed. A read-only MiPhone recheck was performed on the currently connected `27.0.1 / 24A446` device (`iPhone14,6`, `kern.osversion=24A446`): `uid=501/euid=501`, `setuid(0)` returned `EPERM`, the IOKit reachability probe opened only AppleJPEGDriver and IOMobileFramebuffer successfully, and the scaler selector battery returned only bounded status codes. The existing `krwprep` gate reported `kread backend: NONE` and `kwrite backend: NONE`; two three-sample decmpfs runs reported `stable-same-offset=0` (one with 4 kernel-shaped qwords and one with 121), so the output remains an unstable bounded disclosure, not a primitive. A `KERN_SUCCESS` return, a reachable selector, a fixed-offset write, a crash, or a device survival result would not by itself establish arbitrary address-and-value control. The public-writeup review explicitly keeps that distinction for AVE, IOStorageFamily, CoreGraphics, IOSurface, and kernel IPC.

## 5. Code-Level Breakdown

- **24A446 → 24B119/24B156:** AppleFSCompression changed from version `182.0.0.0.0` to `182.40.4.0.0`; `__TEXT_EXEC.__text` grew from `0x8cd8` to `0x8d88`, the function count changed from 67 to 66, and the new diagnostic string records expected versus produced bytes. This is the missing short-output validation fix described above.
- **24B119 → 24B156 kernel:** both kernelcaches report version `13432.42.3~28`; raw kernel size is `67,698,688` bytes in both; `cmp` finds 1,824 differing bytes across 124 runs, but only metadata/source-path strings are present in the changed code-or-const section. No paired instruction-level function change was identified.
- **24B119 → 24B156 KEXT scan:** all 255 common KEXTs have equal `nA`/`nB` function counts and zero candidates in `kext_delta_b119_b156_correct.json`. No new `copyin`/`copyout`, `memmove`, `IOMemoryDescriptor`, indexed-store, lock, retain/release, or pointer-validation delta was localized to a user-controlled handler.
- **AppleFSCompression control:** the extracted B119 and B156 kext files differ in 90 bytes of Mach-O metadata/data, but their `__TEXT_EXEC.__text` sections are both 36,232 bytes with identical SHA-256 `647ac25505831b6aec060686d56847ee5d6b4edfb685cc07cfdae042cf6b8511`. The added `chunk %u produced ... expected bytes` check is therefore present in B119 and unchanged in B156.
- **Targeted code sections:** `__TEXT_EXEC.__text` is byte-identical for the kernel, APFS, IOSurface, scaler, ANE interface, AVE2, JPEG, DiskImages2, T8110DART, and H14P-DCP pairs, with sizes and zero-byte diffs recorded in `ipsw_retrieval.md`.
- **Firmware/userland:** the B119→B156 generated README lists AOP/DCP data changes, 53 updated filesystem Mach-Os, 35 updated dylibs, and one Setup entitlement addition. The DCP diff is confined to data/UUID sections in the generated firmware report; no DCP text change is shown.
- **Development controls:** 24B5099f and 24C5037i have much larger KEXT inventories in their comparisons to B156. Those are development-build controls for recognizing branch/relink churn, not evidence of a B156-only fix or regression.
- **MiPhone device-side recheck:** the live app bridge was reachable, but the process remained `uid=501/euid=501`; `krwprep status` explicitly kept both backends closed. The bounded decmpfs repeat and `AppleM2ScalerCSCDriver` selector probes completed without a crash or controlled-address change. These observations corroborate the static boundary; they do not validate kernel R/W.

No function name, caller, callee, struct definition, lock transition, or reference-counting change is invented here; the generated B119→B156 diff does not expose such a change.

## 6. Next Inspection Targets

1. **For the confirmed 27.2 fix:** extract the paired AppleFSCompression type-4 chunked-zlib decode and decmpfs `read()` callers from 24A446 and 24B119, then verify the produced-length check, slot initialization, error path, and copy-out size. Do not treat this bounded disclosure as kread without a stable address oracle.
2. **For 27.2 security fixes rather than 27.2.1 changes:** inspect the A446→B119 paired paths for AVE2/AppleAVD, AppleH11ANEInterface, IOSurface, IOMobileFrameBuffer, IOStorageFamily, IOHIDFamily, IOKit, and kernel IPC. For each, record the external-method table, selector, input structure size, caller-controlled length/index, destination/source object, and whether both address and value are controlled.
3. **For driver reachability:** enumerate B156 user-client/external-method tables in AppleM2ScalerCSCDriver, IOSurface, AppleAVE2, AppleH11ANEInterface, AppleDiskImages2, DiskImages backing stores, AppleFirmwareKit, APFS, IOStorageFamily, and IOMobileGraphicsFamily. The zero-delta result means this is a reachability audit, not a patch hunt.
4. **For 27.2.1-only firmware changes:** inspect AOP RTKit message handlers and DCP data consumers around the changed `__DATA` and `_rtk_data_uuid` sections. Confirm whether any data is externally selected or copied into a kernel object; do not infer a sink from data-only changes.
5. **For the remaining confidence gap:** treat SEP as a separate firmware-security target and perform semantic, version-paired analysis. It is not an app-reachable kernel kread/kwrite result and cannot be resolved from the current opaque byte delta.

