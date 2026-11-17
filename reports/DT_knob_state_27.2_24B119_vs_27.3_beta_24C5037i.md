# DeviceTree knob delta — 27.2 release vs 27.3 beta (iPhone14,6)

**Sources [O]:** `lab/dt/27.2/dtree.dtree.json` (from 24B5099f/27.2 train parse) vs
`lab/dt/27.3/dtree.dtree.json` (from `iPhone14,6_27.3_24C5037i_Restore.ipsw`,
`DeviceTree.d49ap.im4p` → LZFSE → `parse_devicetree.py`).

---

## Headline

| Knob | 27.2 (`/device-tree/arm-io/sgx`) | 27.3 beta (`/device-tree/arm-io/sgx`) |
|------|-------------------------------------|----------------------------------------|
| `verify-gmmu-tlbis-at-sync` | `1` [O] | **absent** [O] |
| `gmmu-tlbi-verification-reg` | `0x204017038` [O] | **absent** [O] |
| `gmmu-tlbi-verification-bit` | `16` (`0x10`) [O] | **absent** [O] |
| `issue-gmmu-tlbis-at-retype` | absent (both) | absent |

**[I]** SPTM **820.60.12** still ships TLBI verification **code and strings** (see
`reports/SPTM_diff_27.0.1_24A446_vs_27.3_beta_24C5037i.md`), but the **boot DT no
longer advertises** the sgx opt-in block that 27.2 beta/release used. Possibilities:
always-on verification inside SPTM for this train, knob moved to a different node not
yet parsed, or beta DT packaging drift — **needs confirm** on a 27.3 beta device
(`pymobiledevice3` IODeviceTree property read **[D]**).

---

## Dart inventory

- **19** `dart-*` nodes on both builds [O].
- Per-node `dart-options` / `remap` layout matches the 27.2 per-dart model (no
  arm-io–level aggregate in 27.3 parse).

---

## Regenerate

```sh
python3 lab/im4p_extract.py /path/to/DeviceTree.d49ap.im4p /tmp/dt.payload
python3 lab/lzfse_decompress.py /tmp/dt.payload lab/dt/27.3/dtree.raw
python3 lab/parse_devicetree.py lab/dt/27.3/dtree.raw
```
