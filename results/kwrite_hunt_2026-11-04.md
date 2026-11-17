# Kernel write primitive hunt — 2026-11-04

Device: **24A446** (non-destructive fuzz only). Goal: **kernel write**, not read/leak alone.

---

## Closest to what you asked for (plain language)

Nothing on the phone yet **changes kernel memory** or gives **uid 0**. Closest **building blocks**, ranked:

| Rank | What | How close | Why it is not root yet |
|------|------|-----------|-------------------------|
| **1** | **SPTM / GPU “race” path (in-repo design)** | **Only end-to-end plan** whose last step is literally “write kernel, then fix creds.” | **Closest in intent**, farthest in proof: GPU can read memory you released, but we never saw **page-table bytes** or a **write**—only your own canary data. |
| **2** | **decmpfs leak (113910) + groom/groom-ports** | **Real kernel bytes** in a normal file read; repeatable on MiPhone; grooming changes what appears. | **Read only.** 27.2 added size checks so it is **not** a write bug. Useful to **learn addresses** for a **different** write bug—not a write by itself. |
| **3** | **IOSurface (27.2 patch target)** | **Nine** real code changes old→new; teardown/helper-list logic identified; app **can open** the driver; census shows some selectors **answer OK** with specific sizes. | **Lifecycle / race class** Apple hardened—not a proven write on 24A446. Our `ioscall` harness often sends the **wrong packet shape** (BadArgument), so we have **not** fully exercised the surface. |
| **4** | **IMF / display driver (sel 20, etc.)** | Heavy **IOKit** traffic works after setup; good for **stress**, not creds. | **NotOpen** on the selectors that matter for display setup; **no** kernel write seen. |
| **5** | **JPEG driver (4 KB IOKit buffers)** | Kernel exposes **huge** in/out buffers—natural place for **memory corruption** if anything slips. | App cannot run the real encoder path without **kernel patches** (chicken-and-egg with root). |
| **6** | **112611 “shading” / QuickLook** | Real **controlled write—but in the app/extension’s own memory**, not the kernel. | Useful for **userspace** exploitation in another process, **not** `ucred` patch. |
| **7** | **Stage B/C over Wi‑Fi (:5350)** | Looks like “run code, get root.” | Payload runs **inside the app**, not in the kernel; stage C **does not** grant root today. |
| **8** | **SPTM 27.3 beta “remap” API (offline)** | **New** firmware API—plausible **future** write/race class on **upgraded** OS. | **Not on your 24A446** device; not tested live. |

**Single honest sentence:** The **closest to “kernel write → root” in design** is still the **SPTM TOCTOU write step**; the **closest thing that actually works on the phone today** is the **decmpfs kernel heap read**, which is only a **helper for aiming** a write we **do not have yet**.

---

## 27.2 surgical patches (semantic semdiff) — write-relevant [O]

| Kext | Changed funcs | Notes |
|------|---------------|--------|
| **IOSurface** | **9** | Includes teardown @ `0x9c613ac` (27.2 not-ready gate) — **lifecycle**, not obvious copyin |
| **AppleFSCompressionTypeZlib** | **15** | New string: `chunk %u produced %lld of %lld expected bytes` [O] — **under-production check** (113910 class); **closes write-via-leak pairing**, not a write primitive |
| **IODARTFamily** | 38 | DART remap hardening sibling to SPTM |
| **AppleMobileDispH14P-DCP** | 1542 | IMF/DCP churn — mostly VA motion |

## Static hunts run today [O]

| Tool | Result |
|------|--------|
| `copyin_dst.py --class MEM,ARG --all` | **~3 MEM + few ARG** sites kernel-wide; **none** in IOSurface/Zlib/DART kexts |
| `uc_size_audit.py` IOSurface `@ 0x8077800` | **0** OOB-write candidates (constant/user-index stores) |
| Ghidra KC full image | **Timeout** (67 MB KC); use **per-kext** or capstone offline |
| **Zlib fn @ 0x8ce65c** [O capstone] | Validates chunk sizes / logs via `0x8cfc48`; overflow checks on `x3/x4` vs buffer — **hardening path**, not attacker write |

## Device fuzz [O]

| Probe | Result |
|-------|--------|
| `fuzzsvc sweep 12` | **0 calls** (no openable services in sweep set / budget) |
| `ioscall sel 5` IOSurfaceRoot | Opens OK; sel 5 → **BadArgument** (24-byte struct shape) |

## Heap feng shui (read-only today)

- **decmpfs groom / groom-ports**: still **read** leak; 27.2 zlib check blocks turning leak into **controlled write** via same bug [I].
- **No kwrite** observed from IMF sel20 / Metal TOCTOU on prior runs.

## Best remaining write lanes [I]

1. **IOUserClient2022** tables with **large structOut** + manual audit (`uc_flow_audit`) — prioritize kexts app can open (IOSurface, JPEG, AGX, IMF).
2. **IOSurface 9 funcs** — capstone diff old vs new @ `0x9c5c1c0` (helper list / client+0x188 narrative); need **UAF→write** second stage, not sel5 BadArgument alone.
3. **SPTM §4E** on 24A446 — only designed **kernel write** path; still blocked at §4D.
4. **112611 shading** — **userspace** write in extension; pair with separate kwrite if found.
5. **Per-kext Ghidra** — extract IOSurface / Zlib kext slice from KC, analyze remap on **27.3 SPTM** separately (not on phone).

## IOSurface sel 58 — only uc_flow hit [O]

`uc_flow_audit` flagged **sel 58** (`0x9c5f59c`, variable struct sizes): store to **user output struct** via helper @ `0x9c4b920` (`str w8, [x2]`). **[I]** This is the normal **copy-to-userspace** pattern, not arbitrary **kernel** write — still worth exact-size fuzz on device (non-destructive).

Large **structOut 0xc68** on sels 1/3/5/6 → shared handlers `0x9c60b34` / `0x9c5f424`; **uc_size_audit: 0 candidates**.

## JPEG 4 KiB structs [O kctriage]

Sels 4–7 declare **0x1000 in/out** — blocked on-device without ent + session (`jrace` preflight). **uc_size_audit @ 2022 table: 0 candidates.**

## 24A446 vs 24B119 IOSurface capstone [O]

- **Helper list @ client+0x188** (`0x9c5c1c0` → `0x9c98390`): old path walks list keyed on struct+8 vs `[node+0x20]` / `[node+0x58]`; **27.2 rewrite** at same logical site (55/70 4-byte words differ in first 280 B).
- **Teardown @ `0x9c613ac`**: old **`[x0+0xf0]` not-ready gate** `tbz` before teardown chain; **27.2 reorders** clear of `+0xf8` / cookie sweep (37 diff words) — matches iosclirace/double-close narrative.

## Device ioscall sweep [O] (non-destructive)

| Call | Result |
|------|--------|
| sel **58** `st=64 sto=3176` | BadArgument (variable-size table; need 2022 externalMethod path?) |
| sel **5** async + 24 B struct | BadArgument |
| sel **19** `st=8/16 sto=3176` | BadArgument (ioscensus had **kr=0** for st=8/16/24/64 with smaller sto?) |

**[O — 2026-11-04 host]** Live dispatch is **table A @ `0x8077620`** (60×0x28), not the orphan 7-row block @ `0x8077800`. Key correction: **sel 5 = `si=2` struct none**; the **24-byte async lookup** path is **sel 17** (`st=24`, `async=1`). **sel 19** = variable struct-in (probe with `st=8/24`). Artifacts: `results/iosurface_table_a_24A446.json`, `JBApp/IOSurfaceRootTableA.swift`, shell **`ioscall SEL pin`** / **`iospin [range] [budget]`** (build succeeded; device needs signed install to run).

**[O — Ghidra slice]** `lab/kc/iosurface_24A446__text.bin` (214556 B, VA `0x9c3b890`) via `lab/kc/extract_kext_slice.py`.

## Next automated pass [D]

- `kctriage` → filter app-reachable classes → `uc_size_audit` + `uc_flow_audit` per table
- `ioscensus sweep` on device (non-destructive) → map responsive selectors → exact-size fuzz
- Extract `__TEXT_EXEC` only for IOSurface kext → REA/Ghidra under 5 min budget
