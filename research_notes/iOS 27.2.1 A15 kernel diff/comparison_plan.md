# iOS 27.2.1 A15 kernel diff/comparison plan

## Workspace inventory and baseline

### Takeaway

The workspace already contains the three relevant A15/iPhone14,6 kernelcache baselines and most of the static diff/ranking machinery. The missing artifact is the production iOS 27.2.1 IPSW, which the installed `ipsw` feed resolves to build 24B156; no device-side work is needed for this comparison.

### Cited Findings

- The target identity is iPhone SE (3rd generation), product `iPhone14,6`, board `D49AP`, CPU `A15 Bionic / t8110`; local `ipsw info --json` reports 24A446 as iOS 27.0.1 production, 24B119 as iOS 27.2 production, 24B5099f as iOS 27.2 development, and 24C5037i as iOS 27.3 development. [24A446/27.0.1 IPSW](/path/to/sptm-lab/vuln-27.0.1.ipsw), [24B119 IPSW](/path/to/sptm-lab/iPhone14,6_27.2_24B119_Restore.ipsw), [24B5099f IPSW](/path/to/sptm-lab/iPhone14,6_27.2_24B5099f_Restore.ipsw), [24C5037i IPSW](/path/to/sptm-lab/iPhone14,6_27.3_24C5037i_Restore.ipsw)
- The decompressed kernelcache files are already present: `kernel-24A446.decompressed` is 67,403,776 bytes, `kernel-24B119.decompressed` is 67,698,688 bytes, and `kernel-24C5037i.decompressed` is 68,681,728 bytes. Their recorded SHA-256 values are `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71`, `61b0a7e7511993bed11d591654addd989da1876f95e0c34c9d8b73512a220974`, and `da21c56d0a2c38fc3615be26c71e17d44134f004938aa2430ca3512402818d0f`. [kernelcache directory](/path/to/sptm-lab/lab/kc)
- Fileset enumeration reports 256 entries in 24A446, 256 in 24B119, and 257 in 24C5037i. The requested driver names are present in all three, including `com.apple.driver.AppleM2ScalerCSCDriver`, `com.apple.iokit.IOSurface`, `com.apple.driver.AppleH11ANEInterface`, `com.apple.driver.AppleDiskImages2`, `com.apple.driver.DiskImages` and its backing-store variants, `com.apple.filesystems.apfs`, `com.apple.driver.AppleFirmwareKit`, `com.apple.driver.AppleAVD`, `com.apple.driver.AppleAVE2`, `com.apple.driver.AppleJPEGDriver`, `com.apple.iokit.IOMobileGraphicsFamily`, `com.apple.iokit.IOStorageFamily`, `com.apple.iokit.IOUSBHostFamily`, and `com.apple.iokit.IOHIDFamily`. [fileset mapper](/path/to/sptm-lab/lab/kc/kcfileset.py)
- The current SPTM baselines are `sptm_27.0.1.bin`, `sptm_24B119.bin`, and `sptm_24B5099f.bin`; DeviceTree JSON/raw material exists for 27.0.1, 27.2, and 27.3. [SPTM outputs](/path/to/sptm-lab/results/sptm_firmware_extract), [DeviceTree outputs](/path/to/sptm-lab/lab/dt)
- `ipsw` is installed as version 3.1.739. Its URL-only query resolved 27.2.1 to `iPhone14,6_27.2.1_24B156_Restore.ipsw`; remote `ipsw info --json` confirmed version `27.2.1`, build `24B156`, production, and the same iPhone SE/A15 identity. The IPSW has not been downloaded by this task.
- Existing IPSW-wide output is `27.0.1 24A446 → 27.2 beta 24B5099f`, not final 24B119. Treat it as a useful prior inventory, not as the final 27.2.1 control. [existing diff README](/path/to/sptm-lab/diff-out/27_0_1_24A446_vs_27_2_24B5099f/README.md)

### Existing tools and roles

| Tool | Role and output | Path caveat |
|---|---|---|
| `ipsw download`, `info`, `extract`, `kernel dec`, `kernel extract`, `diff` | Acquire/verify IPSW, extract kernelcache/DT/SPTM, decompress kernelcache, carve kexts, and produce IPSW-wide Markdown/JSON diffs | Safe to use only with a new staging/output directory |
| `firmware_deep_diff.py` | Offline SPTM Mach-O, DeviceTree JSON, and TXM diff; writes `SUMMARY.md`, asymmetric strings, format-string deltas, `text_exec_diff_runs.json`, and DT property/path JSON | Takes decompressed SPTM/DT inputs, not an IPSW for SPTM/DT |
| `sptm_ipsw_diff.py` | Extracts SPTM from two IPSWs or compares `.bin` files | Direct IPSW route for SPTM only |
| `kcfileset.py`, `funcstarts.py`, `extract_kext_slice.py` | Resolve fileset entries, sections, VA/file mappings, exact function starts, and optional kext slices | Prefer these over raw VA arithmetic |
| `kext_delta_scan.py`, `kext_idxstore_delta.py`, `kext_delta_3way.py` | Rank added guards, indexed stores, and “changed in C but unchanged A/B” candidates | The first two are hardcoded to A/B paths; the 3-way tool is hardcoded to A/B/C. Use `runpy` path rebinding or a separate copy; do not overwrite the source or baseline files |
| `kext_func_diff.py`, `kext_pair_view.py`, `guard_classify.py`, `memcmp_guards.py` | Focused function/diff-window inspection and guard-to-access classification | `kext_func_diff.py` accepts paths; the others use hardcoded A/B globals |
| `kctriage.py`, `openable_audit.py`, `openable_idxstore.py`, `handler_scan.py`, `uc_flow_audit.py` | Enumerate external-method tables, audit declared buffer sizes, and rank indexed stores in reachable handlers | `kctriage.py` accepts a kernel path; `openable_audit.py`, `uc_flow_audit.py`, and `handler_scan.py` have A446 path/segment assumptions |
| `uc_paths.py`, selector mappers, `copyin_dst.py`, IPC scanners | Map user-client tables, selector shapes, copyin destinations, and IPC request-table candidates | Use as static evidence; do not interpret a store or `KERN_SUCCESS` as arbitrary kernel R/W |
| `scour_diff_security.py`, `ipsw_advisory_rank.py` | Rank IPSW KEXT metadata churn and Apple security-content entries | `scour_diff_security.py` hardcodes the old diff directory; invoke it through a path-rebinding wrapper for 27.2.1 |

### Inferences

- The strongest comparison is four-way: A446→B156 for what changed relative to the vulnerable build, B119→B156 for the 27.2.1-only delta, B5099f→B119 for beta/final noise, and the existing A/B/C set for context. This avoids mistaking beta-only relinking or an already-fixed 27.2 issue for a new 27.2.1 sink.
- The existing static workflow is sufficient to rank new kernel-writing candidates without running an exploit or touching MiPhone. Any candidate still needs an explicit user-controlled address/length path and a destination classification before it can be called a kread/kwrite primitive.

### Gaps

- No 27.2.1 kernelcache, SPTM, DeviceTree, TXM, or IPSW-wide diff output exists locally yet.
- The current `handler_scan.py`/`ax.py` path and segment constants are A446-specific; do not run them directly on B156 until a temporary path-parameterized analysis wrapper is supplied.

## Acquisition, extraction, and static diff procedure

### Takeaway

Run the following only after choosing a fresh staging directory. These commands are intentionally host-only: no install, restore, SSH, `devicectl`, MiPhone campaign, fuzzing, or source-file edit is part of this plan.

### Cited Findings

1. Resolve and verify the exact IPSW without downloading first:

   ```sh
   /opt/homebrew/bin/ipsw download ipsw --device iPhone14,6 --version 27.2.1 --urls
   /opt/homebrew/bin/ipsw info --remote 'https://updates.cdn-apple.com/2026FallFCS/79176c45-132f-44d8-8f2b-7d8330ece2c3/iPhone14,6_27.2.1_24B156_Restore.ipsw' --json
   ```

   Expected output is the 24B156 URL followed by JSON containing `"version":"27.2.1"`, `"build":"24B156"`, `"product":"iPhone14,6"`, `"board":"D49AP"`, and `"cpu":"A15 Bionic ... t8110"`.

2. Download into a new, isolated directory and record identity/hash. This command is documented here but was not run:

   ```sh
   LAB_ROOT=/path/to/sptm-lab
   STAGE="$LAB_ROOT/.analysis/27.2.1_24B156"
   mkdir -p "$STAGE/ipsw" "$STAGE/extracted" "$STAGE/diff"
   /opt/homebrew/bin/ipsw download ipsw --device iPhone14,6 --version 27.2.1 --output "$STAGE/ipsw" --confirm
   NEW_IPSW="$STAGE/ipsw/iPhone14,6_27.2.1_24B156_Restore.ipsw"
   /opt/homebrew/bin/ipsw info "$NEW_IPSW" --json
   shasum -a 256 "$NEW_IPSW"
   unzip -Z1 "$NEW_IPSW" | rg 'kernelcache\.release\.iphone14c|Firmware/(all_flash/)?DeviceTree\.d49ap\.im4p|Firmware/(sptm|txm)\.iphoneos?\.release\.im4p'
   ```

   Expected archive members are `kernelcache.release.iphone14c`, `Firmware/all_flash/DeviceTree.d49ap.im4p`, `Firmware/sptm.t8110.release.im4p`, and `Firmware/txm.iphoneos.release.im4p`. Preserve the IPSW SHA-256 in the final report.

3. Extract and normalize the new artifacts:

   ```sh
   /opt/homebrew/bin/ipsw extract --device iPhone14,6 --kernel --dtree --sptm --json --json-format artifacts --output "$STAGE/extracted" "$NEW_IPSW"
   NEW_RAW="$STAGE/extracted/kernelcache.release.iphone14c"
   NEW_KC="$STAGE/kernel-24B156.decompressed"
   /opt/homebrew/bin/ipsw kernel dec "$NEW_RAW" --output "$NEW_KC"
   /opt/homebrew/bin/ipsw kernel extract "$NEW_KC" --all --output "$STAGE/kexts"
   ```

   Expected outputs are a kernelcache JSON artifact record, a decompressed Mach-O kernelcache, an extracted kext directory, and the SPTM/DT/TXM IM4P members. If `ipsw extract` names the kernel differently, use the path returned by its JSON rather than guessing.

4. Convert the new SPTM and DeviceTree with the existing host-only helpers:

   ```sh
   NEW_SPTM_IM4P="$STAGE/extracted/sptm.t8110.release.im4p"
   NEW_SPTM_PAYLOAD="$STAGE/sptm_24B156.payload"
   NEW_SPTM_BIN="$STAGE/sptm_24B156.bin"
   python3 lab/im4p_extract.py "$NEW_SPTM_IM4P" "$NEW_SPTM_PAYLOAD"
   python3 lab/lzfse_decompress.py "$NEW_SPTM_PAYLOAD" "$NEW_SPTM_BIN"
   python3 lab/im4p_extract.py "$STAGE/extracted/DeviceTree.d49ap.im4p" "$STAGE/dtree.raw"
   python3 lab/parse_devicetree.py "$STAGE/dtree.raw"
   ```

   Expected SPTM output is a Mach-O image accepted by `firmware_deep_diff.py`; expected DT output is a `dtree.dtree.json` next to the raw blob plus printed SPTM/DART/GMMU-relevant properties.

5. Produce the IPSW-wide comparison against 24A446 and final 24B119. Keep the old beta diff separate:

   ```sh
   BASE_IPSW=/path/to/sptm-lab/vuln-27.0.1.ipsw
   REL_IPSW=/path/to/sptm-lab/iPhone14,6_27.2_24B119_Restore.ipsw
   /opt/homebrew/bin/ipsw diff "$BASE_IPSW" "$NEW_IPSW" --device iPhone14,6 --fw --files --ent --feat --starts --strs --output "$STAGE/diff/a446_to_b156" --markdown --title '27.0.1 24A446 vs 27.2.1 24B156'
   /opt/homebrew/bin/ipsw diff "$REL_IPSW" "$NEW_IPSW" --device iPhone14,6 --fw --files --ent --feat --starts --strs --output "$STAGE/diff/b119_to_b156" --markdown --title '27.2 24B119 vs 27.2.1 24B156'
   ```

   Expected output is a `README.md` plus `KEXTS/`, `MACHOS/`, `DYLIBS/`, `FIRMWARE/`, `IBOOT/`, and `FILES/` trees where applicable. The target KEXT metadata files should include the requested driver names.

6. Run the existing SPTM/DT/TXM diff generator without changing its source:

   ```sh
   python3 lab/firmware_deep_diff.py --sptm /path/to/sptm-lab/sptm_27.0.1.bin "$NEW_SPTM_BIN" --label-old 27.0.1 --label-new 27.2.1 --out-dir "$STAGE/deep_diff/sptm_a446_to_b156"
   python3 lab/firmware_deep_diff.py --sptm /path/to/sptm-lab/results/sptm_firmware_extract/sptm_24B119.bin "$NEW_SPTM_BIN" --label-old 27.2 --label-new 27.2.1 --out-dir "$STAGE/deep_diff/sptm_b119_to_b156"
   python3 lab/firmware_deep_diff.py --dt-json /path/to/sptm-lab/lab/dt/27.0.1/dtree.dtree.json "$STAGE/dtree.dtree.json" --label-old 27.0.1 --label-new 27.2.1 --out-dir "$STAGE/deep_diff/dt_a446_to_b156"
   ```

   Each output directory should contain `SUMMARY.md`, asymmetric string lists, `strings_offset_moved.json`, `format_strings_only_*.txt`, and `text_exec_diff_runs.json`; the DT directory should additionally contain `dt_prop_changes.json` and `dt_paths_only_*.txt`.

### Inferences

- Use content hashes and section/VA mappings, not raw addresses, to pair functions. The existing [deep-diff index](/path/to/sptm-lab/reports/SPTM_deep_diff_index_2026-11-04.md) shows why relinked addresses and large byte churn need semantic follow-up.
- A 27.2.1-only change is most interesting when it is present in B119→B156, absent from A446→B119, and localized to a user-client handler or kernel copy/translation path. A changed version string, relocation, or `__auth_ptr` delta alone is not a sink.

### Gaps

- The download URL is known and remotely metadata-verified, but the IPSW bytes and B156 kernelcache have not yet been acquired in this task.
- DeviceTree and SPTM output paths depend on the exact `ipsw extract --json-format artifacts` response; use that response as the authoritative path record.

## Security writeups and driver-sink ranking

### Takeaway

The existing 27.2 advisory baseline prioritizes ANE, AVE, IOSurface, IOMobileFramebuffer, IOKit, and IOStorageFamily, while naming no SPTM/DART/GMMU, AppleM2Scaler, AppleFirmwareKit, DiskImages, or APFS entry. The 27.2.1 security delta must therefore be taken from an official Apple article when published and then matched to the B119→B156 binary delta; third-party summaries are not sufficient evidence.

### Cited Findings

- The local 27.2 snapshot contains 138 parsed CVE entries; `lab/ipsw_advisory_rank.py --min-score 50` ranks 24. The high-priority component rows include Apple Neural Engine (`CVE-2026-112696`, `CVE-2026-84494`), AVEVideoEncoder (`CVE-2026-112705`, `CVE-2026-112689`, `CVE-2026-112470/469/468`, `CVE-2026-112466`), IOSurface (`CVE-2026-112477`), IOMobileFrameBuffer (`CVE-2026-112459`), IOStorageFamily (`CVE-2026-112554`), and IOKit (`CVE-2026-65385`). [local advisory snapshot](/path/to/sptm-lab/reports/apple_ios_27.2_security_content.snapshot.txt), [ranking tool](/path/to/sptm-lab/lab/ipsw_advisory_rank.py), [existing cross-reference](/path/to/sptm-lab/reports/IOS27.2_advisory_crossref.md)
- The local cross-reference explicitly says the 27.2 advisory has no SPTM/DART/GMMU/IODARTFamily entry and does not establish that any listed CVE is the SPTM retype issue. Preserve that claim boundary in the 27.2.1 report. [27.2 advisory cross-reference](/path/to/sptm-lab/reports/IOS27.2_advisory_crossref.md)
- The existing A446→B119 metadata shows the requested kexts were updated, including AppleM2ScalerCSCDriver, IOSurface, AppleH11ANEInterface, AppleDiskImages2, AppleFirmwareKit, and APFS, but metadata version/size churn is not a vulnerability finding. [existing KEXT metadata](/path/to/sptm-lab/diff-out/27_0_1_24A446_vs_27_2_24B5099f/KEXTS)
- Apple’s official security-release index currently lists iOS 27.2 and links its security-content article, but does not currently list an iOS 27.2.1 security-content article. [Apple security releases](https://support.apple.com/en-us/100100), [iOS 27.2 security content](https://support.apple.com/en-us/149230)

### Exact security-writeup comparison commands

Run the official-index check first; do not guess a 27.2.1 article URL:

```sh
SEC_INDEX="$STAGE/security_releases.html"
curl -fsSL 'https://support.apple.com/en-us/100100' -o "$SEC_INDEX"
rg -n 'iOS 27\.2\.1|iOS 27\.2|security content' "$SEC_INDEX"
```

Once Apple publishes the article, set its exact URL and compare the saved text to the local 27.2 snapshot:

```sh
SEC_URL='https://support.apple.com/en-us/REPLACE_WITH_OFFICIAL_2721_ARTICLE'
SEC_NEW="$STAGE/ios_27.2.1_security_content.txt"
curl -fsSL "$SEC_URL" -o "$SEC_NEW"
python3 lab/ipsw_advisory_rank.py "$SEC_NEW" --min-score 50 --json "$STAGE/ios27.2.1_cve_rank.json"
diff -u reports/apple_ios_27.2_security_content.snapshot.txt "$SEC_NEW" > "$STAGE/security_27.2_to_27.2.1.diff" || test $? -eq 1
rg -n -i 'Apple Neural Engine|AVEVideoEncoder|IOSurface|IOMobileFrameBuffer|IOKit|IOStorageFamily|AppleFirmwareKit|DiskImages|APFS|AppleM2Scaler|Kernel|IPC|sandbox|write kernel|read kernel|corrupt kernel' "$SEC_NEW"
```

Expected outputs are either no 27.2.1 article link yet, or an official saved article, a ranked JSON record, a textual 27.2→27.2.1 advisory diff, and a focused component/CVE list. Any CVE must be retained with Apple’s component, impact, description, and affected-device wording.

### Static sink-ranking sequence

1. Re-run the IPSW metadata signal scan against the new diff directory through a temporary path-rebinding wrapper; the existing script otherwise reads only the old hardcoded directory:

   ```sh
   DIFF_KEXTS="$STAGE/diff/a446_to_b156/KEXTS" PATCH_SEM="$STAGE/diff/a446_to_b156/patch_hunt_sem.json" "$PY" - <<'PY'
   import os, runpy, sys
   m = runpy.run_path('lab/scour_diff_security.py')
   from pathlib import Path
   m['DIFF'] = Path(os.environ['DIFF_KEXTS'])
   m['PATCH_SEM'] = Path(os.environ['PATCH_SEM'])
   sys.argv = ['scour_diff_security.py']
   raise SystemExit(m['main']())
   PY
   ```

   Expected output is a non-graphics candidate ranking plus any semantic-function-churn rows. Run direct target-driver scans separately because the default regex intentionally skips graphics/ANE/Scaler/IMF/JPEG families.

2. Enumerate the new dispatch tables, then restrict analysis to the requested drivers and other app-openable kexts:

   ```sh
   "$PY" lab/kc/kctriage.py "$NEW_KC" --json "$STAGE/kctriage_b156.json" --min-entries 3 --require-starts
   rg -n 'AppleM2ScalerCSCDriver|IOSurface|AppleH11ANEInterface|AppleDiskImages2|DiskImages|APFS|AppleFirmwareKit|AppleAVD|AppleAVE2|AppleJPEGDriver|IOMobileGraphicsFamily|IOStorageFamily|IOUSBHostFamily|IOHIDFamily' "$STAGE/kctriage_b156.json"
   ```

   Expected stdout begins with the kernel path, fileset-entry count, candidate-table count, and distinct-handler count; JSON records table style, stride, VA, selector count, handler, scalar counts, and structure sizes. A table is reachability evidence, not a vulnerability verdict.

3. Run the guard and indexed-store comparisons twice: A446→B156 and B119→B156. The existing delta tools can be reused without editing source by rebinding their module globals:

   ```sh
   KC_A=/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed KC_B="$NEW_KC" OUT="$STAGE/kext_delta_a446_b156.json" "$PY" - <<'PY'
   import os, runpy, sys
   m = runpy.run_path('lab/kc/kext_delta_scan.py')
   m['A_PATH'] = os.environ['KC_A']
   m['B_PATH'] = os.environ['KC_B']
   sys.argv = ['kext_delta_scan.py', '--top', '120', '--min-added', '1', '--json', os.environ['OUT']]
   raise SystemExit(m['main']())
   PY
   KC_A=/path/to/sptm-lab/lab/kc/kernel-24B119.decompressed KC_B="$NEW_KC" OUT="$STAGE/kext_delta_b119_b156.json" "$PY" - <<'PY'
   import os, runpy, sys
   m = runpy.run_path('lab/kc/kext_delta_scan.py')
   m['A_PATH'] = os.environ['KC_A']
   m['B_PATH'] = os.environ['KC_B']
   sys.argv = ['kext_delta_scan.py', '--top', '120', '--min-added', '1', '--json', os.environ['OUT']]
   raise SystemExit(m['main']())
   PY
   ```

   Expected output reports common kext count, functions per kext, candidate counts, and newly added unsigned guards. Prioritize target rows where the added guard is adjacent to an indexed store, `copyin`/`copyout`, `memmove`, `IOMemoryDescriptor`, or user-controlled length/address use. A guard added only in B119→B156 is a 27.2.1 fix candidate; a guard already present in B119 is not new.

4. Use `kext_idxstore_delta.py` for the cross-kext write-shape pass, with the same A/B path rebinding pattern, and use `kext_pair_view.py`, `guard_classify.py`, and `memcmp_guards.py` only on shortlisted functions. Do not compare raw VAs across builds; resolve both sides through `kcfileset.Kext` and `funcstarts.py`. [kext delta tools](/path/to/sptm-lab/lab/kc)

5. Audit actual app-openable handlers on B156 using the triage JSON. `openable_audit.py` and `openable_idxstore.py` import `uc_flow_audit.py`, whose `DATA` is A446-specific; rebind `UA.DATA` in a temporary wrapper before calling `main()`:

   ```sh
   KC_NEW="$NEW_KC" TRIAGE="$STAGE/kctriage_b156.json" OUT="$STAGE/openable_b156.json" "$PY" - <<'PY'
   import os, runpy, sys
   m = runpy.run_path('lab/kc/openable_audit.py')
   m['UA'].DATA = os.environ['KC_NEW']
   sys.argv = ['openable_audit.py', os.environ['TRIAGE'], '--depth', '4', '--json', os.environ['OUT']]
   raise SystemExit(m['main']())
   PY
   ```

   Expected output states tables in openable kexts, selectors analyzed, and selectors with findings. A finding is only a static candidate until the buffer tag, declared size, destination object, and caller-controlled field are all established.

6. For IPC, run the direct-path scanner on both A446 and B156 and compare the candidate fingerprints; do not use the A446-only caller/trace scripts on B156 without rebinding their kernel path and target symbol addresses:

   ```sh
   "$PY" lab/kc/ipc_port_request_table_scan.py /path/to/sptm-lab/lab/kc/kernel-24A446.decompressed --top 12 > "$STAGE/ipc_a446.txt"
   "$PY" lab/kc/ipc_port_request_table_scan.py "$NEW_KC" --top 12 > "$STAGE/ipc_b156.txt"
   diff -u "$STAGE/ipc_a446.txt" "$STAGE/ipc_b156.txt" > "$STAGE/ipc_a446_to_b156.diff" || test $? -eq 1
   ```

   Expected output is a ranked list of kernel functions matching the request-table fingerprints and discarded-bounds shape. This is a candidate comparison, not evidence of an exploitable IPC write.

### Driver priority and decision rule

| Priority | Component set | What to retain as a real lead |
|---|---|---|
| P0 | `AppleH11ANEInterface`, `AppleM2ScalerCSCDriver`, `IOSurface`, `AppleAVD`, `AppleAVE2`, `AppleJPEGDriver`, `IOMobileGraphicsFamily`, `AppleMobileDispH14P-DCP` | B119→B156 or A446→B156 code change at an app-openable handler, with a user-influenced length/index and a kernel-object destination or leak source |
| P1 | `AppleDiskImages2`, `DiskImages.*`, `IOStorageFamily`, `com.apple.filesystems.apfs`, `AppleFirmwareKit` | A changed parser/user-client path plus a reachable external method or file-backed operation; static `memmove`/indexed-store evidence alone is insufficient |
| P1 | `com.apple.kernel`, IPC/MIG/request-table code, `AppleFirmwareKit`, `IOUSBHostFamily`, `IOHIDFamily` | New/removed guard or bounds check localized to the exact user-controlled field and a meaningful read/write destination |
| P2 | `AppleT8110DART`, `IODARTFamily`, SPTM/DeviceTree knobs | Security-state or mapping changes that explain reachability or mitigation; do not label a kread/kwrite without a separate data-plane primitive |

### Inferences

- The security writeup is a prioritization source, not a substitute for the binary diff. A 27.2.1 advisory entry saying “write kernel memory” should cause a component-focused diff and handler audit, not an assumption that the existing 24A446 path works unchanged.
- The minimal evidence package for any claimed sink is: IPSW/build identity, old/new kext hashes or section fingerprints, paired function bodies, dispatch-table/selector record, user-controlled input field, destination classification, and the unresolved limitations. No device run is required for this package.

### Gaps

- Apple’s official index had no 27.2.1 security-content link at the time of this plan; the 27.2.1 CVE/writeup delta remains unresolved until that official page is published or its exact URL is supplied.
- The new B156 binary may add or remove fileset entries, change kext VA layouts, or alter dispatch tables; all counts and candidate addresses must be treated as unknown until the staged kernel is processed.
- This plan intentionally does not test a primitive, build an exploit chain, install anything, or run MiPhone/device-side fuzzing.
