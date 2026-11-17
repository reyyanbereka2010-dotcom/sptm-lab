# duper-cves lead tests — 2026-11-04 [O]

Runs: `lab/run_duper_leads_test.sh`, device `dupertest` + `necpfuzz`.  
Log: `results/duper_leads_test_20261104_213510.log` (+ post-fix `dupertest` output below).

---

## 1. ipc_port request-table (112507 / duper `09_kernel_uaf`) — **host [O]**

Tool: `lab/kc/ipc_port_request_table_scan.py` on `kernel-24A446.decompressed`.

| Finding | Result |
|---------|--------|
| Site-2-shaped functions (movk **0xb9dc** + ubfiz stride-16 + csel/ldr **x12**) | **48** hits |
| Top candidate (free-path shape) | **`0xfffffff00a215050`** (55 ins, score 7) |
| `ipr != ((void*)0)` assert string | **ABSENT** on 24A446 [O] |
| `table != ((void*)0)` | present (older/debug asserts) |

**Reading [I]:** Same fingerprint family as duper-cves Site 2 on 17,5 (`0x…ab86cd0`); **24A446 VA differs** but pattern matches. Supports treating **112507 as ipc_port table index**, not only NECP TLV.

**Not device-tested:** no `k_ipc1_racer` in repo; needs mach_port notification stress harness [D].

---

## 2. IOHID caps-table (112515) — **host [O] + device reach [O]**

Tool: `lab/kc/iohid_caps_table_scan.py` A/B.

| Build | caps-table-shaped fns | idx≥count gates | unguarded |
|-------|----------------------|-----------------|-----------|
| **24A446** | 8 | 4 | **4** |
| **24B119** | 8 | **8** | **0** |

Unguarded on 24A446 (duper “sibling” shape):  
`0x9a078ec`, `0x9a07b50`, `0x9a0cc28`, `0x9a0cd14`.

**Device `dupertest` [O]:** `IOHIDEventService` / `IOHIDEventDriver` types **1–3** return **`0x1000000a`** (not the historical type-2 `0x0` success from STATUS §123 — re-verify decode); type **0** = BadArgument. **No kernel parse triggered** from open alone.

**112515 exploit still [I]:** needs **`"hid "` preparsed blob** fed on kernel parse path, not IOServiceOpen smoke.

---

## 3. CoreMedia DOVI RPU (112688) — **device [O]**

**Device `dupertest` [O]:**

- `CMGetDMVersionLevelFromRPU` **exported** and **callable**.
- **512-byte stub** → **SIGSEGV** trapped: **pc=`0x190da0820`**, **addr=`0x828`** (userspace parser fault, not kernel).
- No DOVI MP4 in Documents → file path not exercised.

**Not a bypass:** stub is incomplete grammar; duper-cves marks full seed **WIP**. Next step = craft ≥5 ext block-id-1 per `05_coremedia_112688/FINDINGS.md` or push sample + `avread`.

---

## 4. NECP TLV arm — **device [O]**

`necpfuzz`: 5/5 bounded `setsockopt` **OK**; `PF_SYSTEM` opens. **Does not** prove TLV parser or ipc_port write [I].

---

## Commands

```sh
./lab/run_duper_leads_test.sh
python3 lab/kc/ipc_port_request_table_scan.py lab/kc/kernel-24A446.decompressed
python3 lab/spby_remote.py --host 127.0.0.1 run "dupertest"
```

**uid=501** throughout — no root.
