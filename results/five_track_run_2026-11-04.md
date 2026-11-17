# Five-track probe run — 2026-11-04 [O device + host]

Device: MiPhone **24A446**, SPBY Helper over SSH `:2224`.  
Log: `results/five_track_20261104_192940.log`

**Install gap:** On-phone binary predates `necpfuzz`, `astcfuzz`, `fivetrack`, and `iospin`. Xcode **build succeeded** with those commands; **re-sign and install** to run tracks 2 and 5 on-device. Track 5 host fallback: `results/astc_host_imageio_2026-11-04.txt`.

---

## 1 — SPTM TOCTOU (`race 4 2 classic`)

| Metric | Result |
|--------|--------|
| Trials | 12 (4×2 rounds × 3 δ) |
| **hits** | **0** |
| Verdicts | all `pte`, **pte_structured=false** |
| hardware_measurement | true (VT RequireHardware) |
| §4E write arm | armed, no structured PTE |

**[O]** Same as prior campaigns: no stale page-table observation, no kernel write.

---

## 2 — NECP / 112507 (`necpfuzz`)

**Not run on device** — command missing on installed app.

**[D]** After install: `necpfuzz` tries bounded `setsockopt` TLV blobs + `PF_SYSTEM` control socket. Kernel string on 24A446: *"Only platform-signed binaries can open NECP sessions"* — expect **EPERM** for uid 501; value is mapping which opts accept TLVs before entitlement wall.

---

## 3 — IOSurface / 112477

| Probe | Result |
|-------|--------|
| `ioscall 17 async pin` | **kr=0** (success) |
| `ioscall 5 pin sync` (legacy 24 B) | BadArgument |
| `ioscall 5 … si=2 st=0` | BadArgument |
| `ioscall 19 pin st=8 sto=256` | BadArgument |
| `iosclirace secs=12 churn=2 storm=2 sel17=24` | **No panic**; 4.26M sel17 inserts, **1.1M errors** (mostly `other` + 30k BadArgument) |

**[O]** Heavy lifecycle + sel17 storm did not trigger 112477 panic window. Sel **17 async** is the live path; sel 5/19 shapes still need **IOUserClient2022** dispatch on this helper build (pin table present but sel 5 still rejects).

---

## 4 — IMF / CLCD 112459

| Step | Result |
|------|--------|
| `imfbringup` | sel 4/7/8/18/25/20 **OK**; **sel 5 → Error (0x2bc)** all variants; **sel 15 → Error**; sel 17 Unsupported |
| `imfrace 200` | sel20 **400/400 OK**; sel15 **0 OK**, **400× Error** |

**[O]** Race loop runs clean; **no kernel corruption signal** (no panic). Blocker unchanged: **sel 5 / CLCD transaction** not reaching provider (Error, not NotOpen).

---

## 5 — ImageIO ASTC (ABrake27 class)

| Probe | Result |
|-------|--------|
| `astcfuzz` on device | **Not run** (missing command) |
| Corpus push | Failed (no `astc_vectors/` mkdir on old `writefile`) — **fixed in source** for next install |
| `avcfuzz` 8 entries (bonus OOP) | **8/8 decode OK**, hardware decoder, **no new .ips** |
| Host `sips` on 3 corpus files | See `results/astc_host_imageio_2026-11-04.txt` |

**[I]** In-process ImageIO on device pending install; zero-click path remains **mediaanalysisd**, not exercised here.

---

## Bottom line

All **five tracks were attempted** within install limits:

| Track | Executed? | Exploit signal |
|-------|-----------|----------------|
| SPTM race | Yes | **None** (0 hits) |
| NECP | Blocked on old app | — |
| IOSurface | Yes | **None** (no panic; sel17 OK) |
| IMF race | Yes | **None** (no panic; sel15 blocked) |
| ASTC | Host only + avc clean | **None** |

**No kernel write, no uid 0, no new crash oracle.**

---

## Next step (one command after signed install)

```bash
lab/run_five_track.sh
# or on device: fivetrack quick
```

Ensure SPBY Helper is rebuilt from current tree and installed with your dev cert.
