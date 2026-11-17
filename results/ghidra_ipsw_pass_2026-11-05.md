# Ghidra pass — vuln-27.0.1.ipsw (24A446, iPhone14,6)

**Method:** Ghidra 12.2 `analyzeHeadless`, **`-noanalysis`** (listing scripts only, no decompiler).  
**Project:** `/tmp/ghidra-sptm/k24a` (kernel), `/tmp/ghidra-sptm/s24a` (SPTM).

---

## What is in the IPSW vs what Ghidra can use

| Artifact | In IPSW | Ghidra this pass |
|----------|---------|------------------|
| `kernelcache.release.iphone14c` (~21 MB) | Yes | **Yes** — same bytes as `lab/kc/kernel-24A446.decompressed` (67 MB fileset) in `k24a` |
| `Firmware/sptm.t8110.release.im4p` | Yes | **Yes** — via repo `sptm_27.0.1.bin` (Mach-O arm64e) imported to `s24a` |
| `Firmware/txm.iphoneos.release.im4p` | Yes | Not imported this pass (same class as SPTM) |
| `Firmware/all_flash/iBoot*.im4p` | Yes | Not imported (bootloader, not app→kernel write path) |
| `*.dmg.aea` (~10 GB) | Yes | **No** — encrypted filesystem; not disassemblable from zip alone |

---

## Kernel (`k24a` / `kernel-24A446.decompressed`) [O]

| Script | Result |
|--------|--------|
| `LookCopyin.java` | **416** `bl copyin`; **15** sites with mem-loaded dst or len (same VA list as capstone pass) |
| `LookIpcSite2.java` | **13** `bl` to ipc Site2 `@ 0xfffffff00a215050`; index at typical caller `@ 0xa21b974` = `ldr w2,[x28,#0xc]` then `cbz w2` |

**Kern-write takeaway:** Ghidra listing matches Python/capstone — no new uncapped `copyin` candidate. Site2 bug shape confirmed in listing; callers load index from port object `+0xc`, not directly from user argument at those sites.

---

## SPTM (`s24a` / `sptm_27.0.1.bin`) [O]

| Script | Result |
|--------|--------|
| `LookCopyin.java` | **0** `copyin` (expected — not XNU, no app syscall surface) |

SPTM is in the IPSW for completeness; it is **not** where uid‑501 gets kernel write.

---

## Scripts (host)

- `/tmp/ghidra-scripts/LookCopyin.java`
- `/tmp/ghidra-scripts/LookIpcSite2.java` (new this pass)

Re-run kernel:

```sh
/opt/homebrew/opt/ghidra/libexec/support/analyzeHeadless /tmp/ghidra-sptm k24a \
  -process kernel-24A446.decompressed -noanalysis \
  -postScript LookCopyin.java -scriptPath /tmp/ghidra-scripts
```

---

## Bottom line

Ghidra on the **open** IPSW code (kernel + SPTM) does **not** surface a new app-reachable kernel-write primitive. Main path unchanged: Path B in `results/paths_to_root_24A446_2026-11-04.md`.
