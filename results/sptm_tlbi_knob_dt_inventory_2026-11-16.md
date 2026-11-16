# SPTM 27.2 TLBI-verification knob — DeviceTree inventory (iPhone14,6 / d49ap)

**Re-pin of** `defensive_unpatched_audit_27.2_2026-11-14.md` §6 item 2 (audit §2.2:
"SPTM TLBI verify knob DT opt-in"). Read-only host work on the shipped 27.2 IPSW.
No device run.

## Method

1. `iPhone14,6_27.2_24B119_Restore.ipsw` → `Firmware/all_flash/DeviceTree.d49ap.im4p`
   (the device's own tree, build EmbeddedDeviceTrees-12661.42.3).
2. `lab/im4p_extract.py` → 48,253-byte payload, magic `bvx2` (lzfse family).
3. `lab/lzfse_decompress.py` → 243,828-byte serialized DeviceTree.
4. `lab/parse_devicetree.py` full knob walk (the repo's own SPTM/DART knob
   inventory tool) + raw `grep -a` over the decoded blob.

Controls: `chosen` matches ×2; tree parses cleanly to `/device-tree/arm-io/...`.

## Result — knob ABSENT

| DT property (SPTM 27.2 format strings) | In 24B119 d49ap DT |
|---|---|
| `verify-gmmu-tlbis-at-sync` | **absent (0 matches)** |
| `gmmu-tlbi-verification-reg` | **absent (0 matches)** |
| `gmmu-tlbi-verification-bit` | **absent (0 matches)** |

Full parsed walk shows the only IOMMU/secure-channel knobs present are
`txm-secure-channel = 1`, `iommu-present`, `iommu-parent`, and
`dart-options = 0x25` on each t8110 DART node — no `gmmu-*` or `tlbi*`
property of any spelling anywhere in the tree.

## Disposition

- SPTM 27.0.1→27.2rel adds the GMMU-TLBI verification code path [O —
  `format_strings_only_new.txt`: the two knob/error strings], gated on
  DeviceTree opt-in [O — the strings themselves name the properties].
- **The shipped 24B119 DeviceTree for this device does not set the knob** — the
  verification is dormant in stock configuration. The SPTM/DART-retype TLBI
  race surface (fixed only where the knob is set) is unchanged in shipped
  config on iPhone14,6.
- This is a hardening-coverage finding, not a bug claim: the A-side race was
  never demonstrated on-device (§4B stale-read negative, 0 structured PTE
  hits), and SPTM exploitability requires kernel R/W first
  (`OPERATIONAL_TRUTH.md`). **No KRW label — none evidenced.**

Receipts: `lab/tmp_work/dt_272/` (im4p, blob, decoded tree; untracked scratch).

`kread backend: NONE`, `kwrite backend: NONE`, `target proof: CLOSED` — unchanged.
