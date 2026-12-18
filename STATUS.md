# STATUS — sptm-lab summary (2026-12-17)

One-page repository state. Full append-only session log (2026-10-28 to 2026-12-15,
1,546,274 bytes, 25,091 lines) is preserved verbatim at
[`docs/archive/STATUS_archive_2026-10-28_to_2026-12-15.md`](docs/archive/STATUS_archive_2026-10-28_to_2026-12-15.md)
(SHA-256 `6d05ad626fa1cfd5fa4c1e8d05b98cbb4891bca8918802906313a17db80b213c`).

## Active branch and target

| Field | Value |
|---|---|
| Branch | `ios-26.4.1-t8140-root-16e` *(historical branch name)* |
| Device / SoC | iPhone 16e (`iPhone17,5`, `AiPhone`) / `t8140` (A18) |
| Device UDID | `<DEVICE_UDID_16E>` |
| Target OS / build | iOS 27.0.1 (`24A446`) — rebased from `23E254` on 2026-12-04 |
| Sibling branch | `ios-27.0.1-t8110-iphone14,6` *(sibling / archived; iPhone14,6 / `t8110`, SPTM/DART track)* |
| Shared paths | `lab/`, `JBApp/`, `CLAUDE.md` |

> **Device-branch split (2026-12-11):** Commits `6b57e8e5` and `6b9e06e4`
> separated the `t8140` (16e) and `t8110` (14,6) campaigns. Raw `sptm_27.*`
> binaries are preserved at tag `pre-device-split-2026-12-11` (`133fe0d2`), and
> the `sptm_*.py` / `test_sptm_*.py` suites live on `ios-27.0.1-t8110-iphone14,6`.
> Because `24A446` is shared by both devices, verify image identity via
> `LC_FILESET_ENTRY` (`lab/kc/kcimage.py`), never by build number alone.

## Bottom line

- **No end-to-end kernel R/W or privilege escalation is established [O].**
  No arbitrary `kread`/`kwrite`, no `ucred` patch, and no CoreTrust/AMFI bypass
  exists on target `24A446`.
- `STATUS.md` stays a concise summary; dated receipts, probes, and detailed
  analyses live under `results/`, `reports/`, and `root16e/findings/`.

## Active tracks (high level)

1. **`root16e` lead tracker** — [`root16e/leads.md`](root16e/leads.md)
   (**33 entries**). Rebased against `24A446` on 2026-12-04; most rows authored
   on `23E254` are already patched on target. Remaining `24A446`-relevant items
   are tracked per row with no arbitrary kernel R/W primitive demonstrated.
2. **CoreTrust / Exclaves / UI-indicator traces (2026-12-16 to 2026-12-17)** —
   Static audits and probe traces recorded under `results/`:
   - `results/coretrust_trustcache_secure_exclaves_t8140_audit_2026-12-16.md`
   - `results/exclaves_rerun_24A446_2026-12-17/` and `exclaves_*_24A446_2026-12-17.txt`
   - `results/systemstatus_data_access_publisher_trace_24A446_2026-12-17.md`
   - `results/springboard_indicator_min_on_time_caller_trace_24A446_2026-12-17.md`
3. **Userspace / container / IPA tracks (2026-12-11 to 2026-12-15)** —
   Completed logs and receipts are in the verbatim archive and dated folders
   under `results/` (e.g., `results/cve_2026_132412_24A446_2026-12-15/`,
   `results/ipa_decrypt_24A446_2026-12-15/REPORT.md`).
4. **Shared tooling & helper (`lab/`, `JBApp/`)** —
   Ongoing host-side `lab/kc/` static-analysis scripts and `JBApp/` helper
   maintenance. Note: building `JBApp/SPBYHelper.entitlements` requires
   stripping `com.apple.ane.iokit-user-access` via `CODE_SIGN_ENTITLEMENTS`
   (see `CLAUDE.md`).

## Historical SPTM/DART & `t8110` archive

All pre-split entries (2026-10-28 through 2026-12-15), including `iPhone14,6`
SPTM/DART and kernel-R/W sessions, are preserved unmodified in
[`docs/archive/STATUS_archive_2026-10-28_to_2026-12-15.md`](docs/archive/STATUS_archive_2026-10-28_to_2026-12-15.md).

