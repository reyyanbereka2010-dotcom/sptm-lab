# ipc_port Site-2 — host xrefs + device notify stress (2026-11-04)

Device: iPhone14,6 / 24A446. **uid still 501.**

---

## Host (24A446 kernel, not a diff)

**Write-shaped function [O]:** `0xfffffff00a215050`  
Bounds computed into `csel` → **x10**; **`str` uses unchecked x12**.

**Callers [O]** (`lab/kc/ipc_port_callers.py` / BL index, same job as Ghidra xrefs):

| BL site | Enclosing function |
|---------|--------------------|
| `0xa21b984` | `0xa21b840` (loads `w2` from object+0xc then calls Site-2 — ipc_right-shaped) |
| `0xa21bfd8` | `0xa21bf10` |
| `0xa21c20c` | `0xa21c128` |
| `0xa21c5c4`, `0xa21c850` | `0xa21c46c` |
| `0xa21cc78`, `0xa21ce50`, `0xa21cfec` | `0xa21c9b4` |
| `0xa21d494` | `0xa21d258` |
| `0xa21dd90`, `0xa21de04`, `0xa21df20` | `0xa21d968` |
| `0xa239bf8` | `0xa239b64` |

**13 BL sites / 8 functions.** First caller: `ldr w2,[x28,#0xc]; str wzr,[x28,#0xc]; mov x0,x22; bl Site-2`.

---

## Device `ipcfuzz` [O]

Command: `ipcfuzz 2500 2` then `ipcfuzz 8000 4`.

| Pass | Notify regs | Result |
|------|-------------|--------|
| First (wrong msgid `0o100000`) | 1375 × `KERN_INVALID_VALUE` | Did **not** hit request table |
| Fixed msgid (`MACH_NOTIFY_FIRST=0o100`) | **1407/1407 SUCCESS**, 125 live DEAD_NAME | **Process survived** |
| `ipcfuzz 8000 4` | **4288/4288 SUCCESS**, 256 live | **survived** |

**Reading [O]:** Userspace **can** register notifications from uid 501 (no entitlement). **No kernel abort** in this window — same class as duper/Cinder “racer survived / no bad index.”

**Not a kernel write. Not uid 0.**

---

## Commands

```
python3 lab/kc/ipc_port_callers.py
python3 lab/spby_remote.py --host 127.0.0.1 run "ipcfuzz 2500 2"
```
