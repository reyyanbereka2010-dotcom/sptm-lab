# Premise correction + decmpfs KASLR app direction (2026-11-04)

Saved for continuation after the interrupted “weaponize kernel read” thread.

---

## What does **not** exist [O]

| Claim | Evidence |
|-------|----------|
| **No kernel read primitive** | `lab/kread_probe.py`: `kread64()` = `SPTM_UPDATE_PTE` over `:5350`; probe @ `0xfffffff007004000` returns stub (`0` / `0xff` / unimplemented) when exploit core absent. |
| **App admits no kread** | `JBApp/Agent.swift` ~394: “no kernel read primitive yet”. |
| **Stage B ≠ kernel** | `PayloadExecutor.swift`: RX mmap **in-app**; magic in scratch ≠ KASLR. |
| **112611 “read”** | `ShadingSelftest` / `shading` — **user VA** via SIGSEGV fault address [O STATUS]; not kernel memory. |
| **112706 fdleak** | Cross-sandbox **descriptor** domain [O]; not kernel heap. |

Do **not** ship UI that labels `:5350` kread or stage B as “kernel dump”.

---

## What **does** exist [O]

| Primitive | Role | Limits |
|-----------|------|--------|
| **CVE-2026-113910 decmpfs** | Uninit **kernel heap** in transparent decompression read-back | **Read-only**; repeatable on device (`decmpfs repeat`, `DecmpfsSweep.swift`). |
| **Groom levers (in VTDraw today)** | `groom`, `groom-ports`, mach port spray, 128 KiB-class holes | Goal: influence **what** lands in the hole; **freed kmsg zero-fill** may sit between spray and read [I STATUS ~437–446]. |
| **Host vectors** | `lab/decmpfs_gen.py` + `results/decmpfs_vectors/` | `chunked-produce0-one` = primary hostile trigger. |

---

## KASLR step status [I]

- Disclosed qwords are often **sign-extended / -1 residue**, not stable `0xfffffff0xxxxxxxx` text pointers [O scorecard `results/decmpfs_leak_pair_2026-11-04.md`].
- **8 distinct hashes** on `chunked-produce0-one` across runs ⇒ **heap/ASLR noise**, not a single clean slide [O].
- **Pairing** with a write bug: decmpfs-only write path **closed negative** [O]; leak is a **sidecar** for aiming a **separate** primitive.

---

## Buildable product (honest scope)

**Standalone app:** turn **113910** into a **measurement + grooming lab** for kernel-pointer disclosure — not root, not fake kread.

### Must ship

1. **Step-0 gate** — `setxattr(com.apple.decmpfs)` from container [O gate in `DecmpfsSweep`].
2. **Bundled vectors** — at least `chunked-produce0-one` + controls; manifest matches `decmpfs_gen.py`.
3. **One-tap campaigns** — repeat N×, groom N×, groom-ports N× (reuse `DecmpfsSweep` logic).
4. **Artifact export** — `decmpfs_reads/*.bin`, `decmpfs_results.log`, share sheet / Files.
5. **On-device classifier** — same buckets as sweep (kernel-text?, small-int, zero, …); **no dereference**.
6. **Copy-paste report** — run id, build, config, pointer candidates @ offset, stability hint (hash of first 4 KiB).

### Must not ship

- “Kernel read” or “ucred dump” buttons wired to `:5350` / SPTM stubs.
- Claims of root or write from decmpfs alone.

### House style

- Match **VTLadder** pattern: small SwiftUI app, single purpose, journal to Documents, host pushes optional extra vectors via Files/iTunes sharing (VTDraw uses `spby_remote.py push` — optional for this app).

### Suggested code layout

| Piece | Source to fork |
|-------|------------------|
| Core | `JBApp/DecmpfsSweep.swift` (move or shared file) |
| UI | New `DecmpfsLab` target (or extend VTLadder with a “Heap leak” tab — prefer **separate** bundle id for App Store / install clarity) |
| Host gen | Keep `lab/decmpfs_gen.py`; CI embed vectors into app bundle at build time |

---

## Relation to root paths

See **`results/paths_to_root_24A446_2026-11-04.md`**. Decmpfs advances **Path B** only as **info leak**; root still needs **kernel write** (SPTM §4E, IOSurface, IMF, etc.).

---

## Next implementation steps [D]

1. Xcode target `DecmpfsLab` + copy `DecmpfsSweep.swift` + thin `ContentView` (Run repeat / groom / export).
2. Build-phase script: `python3 lab/decmpfs_gen.py gen …` → `DecmpfsLab/Resources/decmpfs_vectors/`.
3. Optional: Wi-Fi export server (minimal HTTP) — only if Files share is awkward; not required v1.
