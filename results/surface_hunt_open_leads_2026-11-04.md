# Open exploit surfaces (beyond closed IOKit census) — 24A446

**Context [O]:** App-reachable **IOKit user clients** (20 classes / 32 open pairs) were censused and statically audited through STATUS §135–§137: IOSurface, IMF/CLCD, M2 scaler, ANE, IOGPU/AGX, IOHID fast-path, AppleKeyStore — **no kernel-write primitive** found at mechanism level. This doc lists **where to keep hunting** anyway (different layer, incomplete reachability, or 27.2-delta hints).

---

## Tier 1 — Still tied to “kernel write → root” on this phone

| Lead | Layer | Why it stays open | Next step |
|------|--------|-------------------|-----------|
| **SPTM TOCTOU §4E** | SPTM + AGX DMA | Only in-repo design ending in cred patch; §4B stale read [O], no PTE write | Bounded `race` / maphold; pool/PT pool question |
| **decmpfs 113910 leak** | Kernel read | Works [O]; 27.2 size check | Groom + classify; pair with *any* new write bug |
| **IOSurface sel 17 async** | IOKit race class | 27.2 not-ready gate; table-A shape now pinned | `ioscall 17 pin async` + safe lifecycle churn (no double-close) |
| **IMF sel 5 / sel 15** | Display (via `AppleCLCD2`) | Large structs (`0x6e0`); sel15 NotOpen = setup gap not RE gap | `clcdfuzz` + `imfbringup`; recover **CLCDTransaction** layout |
| **112459 IMF race** | Provider vtable | Client code identical 24A446→27.2 [O]; fix likely provider-side | `imfrace` after bring-up; needs groomable victim [I] |

---

## Tier 2 — Syscall / daemon (not IOKit table audit)

| Lead | Reachability | 27.2 delta signal | Next step |
|------|--------------|-------------------|-----------|
| **NECP resolver TLV (112507)** | `[I]` `setsockopt` path | Parser rewrite + “Invalid TLV length” in 27.2 | Host: disasm `0xa51f4f4` (24A446); device: bounded TLV fuzz in app |
| **AVE `pInfo` / CheckInfo (112468+)** | Indirect — **VT/mediatoolboxd** | 27.2 adds `AVE_Client_CheckInfo` bounds on session config | Trace VT property → `pInfo+0x420` etc.; refuse silent NTL-style pins |
| **CoreMedia bytestream XPC (112706)** | **Direct** port 0x4527 [O] | Userspace daemon | `fdleak` / `cmsweep` — descriptor escape, not kernel RAM |
| **QuickLook shading (112611)** | In-extension OOB write [O] | Userspace | Needs kernel read/write partner or different target process |
| **videodecoder bundles** | Out-of-process decode | JPEGH1 path loads in daemon [O] | Fuzz **daemon** bitstream, not in-app VT NTL |

---

## Tier 3 — Firmware / upgrade-only

| Lead | Notes |
|------|--------|
| **SPTM 27.3 `REMAP_REGION_RNX`** | Offline on `sptm_24C5037i.bin`; not on 24A446 device |
| **27.2 SPTM three-legged fix** | Negative control on upgraded OS |

---

## Tier 4 — Low priority (measured inert or gated)

- **IOHID type-2 fast path** — CLOSED inert (STATUS §124)  
- **AppleKeyStore** — scalar-only, gated  
- **12× HID / sensor type-2 clients** — same 3-selector stub  
- **Stage B/C :5350** — in-app payload, not kernel  
- **AppleJPEGDriver** — needs kernel patch for ents (circular)  

---

## Device commands (non-destructive)

After signed helper install:

```text
surfhunt              # pinned battery: CLCD + scaler + ANE + IOSurface smoke
clcdfuzz              # AppleCLCD2 @ IMF table sizes
scalerfuzz            # AppleM2ScalerCSCDriver legacy 12-selector pins
iospin 0 59 45        # full IOSurface table A
ioscall 17 pin async  # 27.2 lookup / not-ready path
```

---

## Honest bottom line

**No new kernel-write surface was proven in this pass.** The hunt shifts to: (1) **correct IOKit shapes** (IOSurface/IMF/CLCD), (2) **syscall/NECP** and **daemon-side AVE**, (3) **SPTM chain**, (4) **leak pairing** — not re-fuzzing closed tables with wrong counts.
