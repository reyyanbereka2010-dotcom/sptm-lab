# Tooling audit and negative-finding rerun — 2026-11-09

## Scope

Audited the repository's runnable first-party tooling in `/path/to/sptm-lab`:

- 228 Python files compiled successfully, excluding generated/build output, virtual environments, analysis caches, and the vendored Python-2 XNU tree under `lab/tmp_work/xnu-main`.
- 49 shell files passed the interpreter-appropriate syntax check.
- `SPBYHelper.xcodeproj` built for `iphoneos` with signing disabled.
- Device-command harnesses, payload builders, SPTM model/parity tooling, decmpfs capture/pull/scoring, IPC accounting, scaler selector accounting, and the fail-closed kernel-R/W boundary were reviewed.

The two Python-2 files in the vendored XNU tree are not current first-party tooling and were not changed.

## Bugs found and fixed

### 1. Strict decmpfs pull validation

`lab/decmpfs_pull_score.py` previously used permissive base64 decoding and did not make the remote command's exit status part of sample validity. A failed or malformed SSH response could therefore be saved and scored as a capture, contaminating a negative leak result.

The pull path now:

- requires a successful remote return code;
- rejects `readfile:` error records;
- decodes with strict base64 validation;
- quotes the remote filename;
- treats write failures as failed pulls;
- validates the run range and scoring arguments;
- supports an explicit output directory/report path.

### 2. Collision-resistant decmpfs stability scoring

`lab/decmpfs_leak_pair.py` previously used a fixed historical report name and only a truncated digest for stability. That could overwrite or collide across reruns and could misidentify distinct captures as equal.

The scorer now uses a dated or explicitly selected report path and retains full SHA-256 digests for equality while keeping the short hash only for display.

Regression coverage was added in `test_decmpfs_tooling.py` for valid captures, malformed output, remote failure, and full-digest retention.

## Host validation

- `python3 -m unittest discover -s . -p 'test_*.py' -v`: **74 passed**.
- `python3 test_sptm_payload.py`: **passed**.
- `python3 test_stage_e.py`: **passed**.
- `python3 lab/test_swift_core_parity.py`: **passed**; 39 harness checks and Python/Swift parity passed.
- `python3 lab/decmpfs_gen.py gen ...`: **passed**; generated configurations and manifest/content cross-check passed.
- `python3 lab/decmpfs_leak_pair.py --dir results/decmpfs_reads --out results/decmpfs_leak_pair_2026-11-09.md`: **passed**.
- `python3 lab/decmpfs_pull_score.py --host 127.0.0.1 --vec chunked-produce0-one --runs 1..3 --min-hits 2 ...`: **3/3 pulls succeeded; 0 stable nonzero qwords**.
- `xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -configuration Debug -sdk iphoneos CODE_SIGNING_ALLOWED=NO ... build`: **BUILD SUCCEEDED**.

## Post-fix MiPhone rerun

Target: iPhone SE (3rd generation), iPhone14,6/A15, iOS 27.0.1 build 24A446, through the existing USB SSH tunnel. No install or code deployment was performed during this audit.

The post-fix round ran `id`, `uid0`, `krwprep status`, `krwprep leak 3`, `krwprep race ipc 8 4`, `probe AppleM2ScalerCSCDriver`, and `scalerfuzz`.

Observed results:

- `id`: `uid=501`, `euid=501`, `gid=501`.
- `uid0`: `setuid(0)` returned `EPERM`; UID remained 501.
- `krwprep status`: target proof **CLOSED**; kread backend **NONE**; kwrite backend **NONE**; root paths denied; self `vm_read_overwrite` only.
- `krwprep leak 3`: 3 samples, 1249 kernel-shaped qwords, `stable-same-offset=0`; kread gate remained **CLOSED**.
- IPC race: 17,480 calls, 17,478 `KERN_SUCCESS`, 2 `KERN_INVALID_NAME`, process survived; the tool correctly reports this as stress/survival, not a memory primitive.
- Scaler reachability: `AppleM2ScalerCSCDriver` opened and closed successfully.
- Scaler selectors: the same 12-selector status vector was reproduced; no write or memory disclosure was established.

## Verdict

No known result-affecting bugs remain in the audited first-party tooling scope. The two fixed bugs could have produced false negative-leak evidence; the affected host scorer and the device-side negative findings were rerun after the fixes. The reruns still do not demonstrate kernel read, kernel write, UID 0, sandbox escape, or a controlled kernel-address change.

Generated evidence:

- [decmpfs stability rerun](decmpfs_stability_2026-11-09.md)
- [decmpfs leak-pair rerun](decmpfs_leak_pair_2026-11-09.md)
- [repeated device KRW verification](miphone_repeated_krw_verification_2026-11-09.md)
