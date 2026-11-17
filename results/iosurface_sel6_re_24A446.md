# IOSurface sel 6 Static RE — 24A446 KC

**Date:** 2026-11-05  
**Binary:** `lab/kc/kernel-24A446.decompressed`  
**Method:** capstone disassembly of IOSurface dispatch table, fn VA extraction from `results/iosurface_table_a_24A446.json`  
**Claim labels:** [O] = observed in binary, [I] = inferred

---

## Key finding: sel 6 = `create_surface_fast_path` [O]

**Selector table [O]:**
```
sel 6:  fn_va=0xfffffff009c5f424  si=0  st=32  so=0  sto=3176  async=0
```

**Thunk at 0xfffffff009c5f424 [O]:**
```asm
bti c
ldr x1, [x2, #0x30]  ; x1 = args->structureInput  (32 bytes)
ldr x2, [x2, #0x58]  ; x2 = args->structureOutput (3176 bytes)
b   #0xfffffff009c62478  ; tail-call real handler
```

**Handler at 0xfffffff009c62478 [O]:**  
Source file string at handler site: `SurfaceRootUserClient.cpp`, function: `create_surface_fast_path` [O string refs].

**Input struct layout (32 bytes) [O 2026-11-05 — verified by handler loop disasm + string dump]:**

Handler loop `0xfffffff009c625a0-0x62620` [O]: for idx 0..5, reads `inBuf[8 + idx*4]` as u32; key string chosen from stack array at `sp+0x18/0x20/0x28/0x30/0x38/0x40` = `0xfffffff0078a2000` + {0x632, 0x641, 0x68E, 0x619, 0x5EE, 0x6A3}. Strings dumped via `lab/dump_sel6_keys_24A446.py`:

```
bytes  0-7   parent handle (u64, 0 = standalone surface)
bytes  8-11  IOSurfaceWidth           ("IOSurfaceWidth")
bytes 12-15  IOSurfaceHeight          ("IOSurfaceHeight")
bytes 16-19  IOSurfacePixelFormat     ("IOSurfacePixelFormat")
bytes 20-23  IOSurfaceBytesPerElement ("IOSurfaceBytesPerElement")
bytes 24-27  IOSurfaceBytesPerRow     ("IOSurfaceBytesPerRow")
bytes 28-31  IOSurfaceAllocSize       ("IOSurfaceAllocSize")
```

NOTE: an earlier draft of this doc had the order (BPR,BPE,W,H,PF,Alloc) — WRONG. Correct order confirmed on device: the swapped order yields 0xe00002c2 (PixelFormat received 0x80 → invalid), correct order yields kr=0.

Loop behavior [O]: u32 value == 0 → key omitted from dict (cbz skip). Value != 0 → OSSymbol/string built (call 0xfffffff009c703dc) and inserted via UC+0x100 vtable call.

**Surface-creation factory [O]:** `0xfffffff009c5a5a4(ucObj@+0xE8, dict, 0)` where dict = created OSDictionary; parent ref = PAC'd UC+0xF8 (inBuf parent u64 is consumed earlier at 0x62510, non-zero triggers 0xfffffff009c703dc on it). Returns null → NoMemory path.

**Privilege check at 0xfffffff009c624b0-b8 [O]:**
```asm
ldr w8, [x0, #0x128]    ; w8 = UC+0x128 (some UC state/counter field)
cmp w8, #0x4000         ; 16384
b.lo -> main_body       ; if < 0x4000: proceed (uid=501 path takes this)
; else: log + return 0xe00002be (kIOReturnNoResources)
```
This is NOT an entitlement check — it's a quota/state check on the UC object. For uid=501 with a fresh connection, `UC+0x128` is 0 < 0x4000, so we proceed [I].

**iospin observed result [O 2026-11-05]:**
```
sel 6  si=0 st=32 so=0 sto=3176 sync  SYNC  sel 6 -> 0xe00002bd
```
0xe00002bd = `kIOReturnNoMemory` — the selector ran but failed because the zero-filled input (parent=0, all dims=0) can't allocate a 0-byte surface. This is NOT an entitlement rejection; it's an argument-content rejection. All other selectors returned 0xe00002c2 (BadArgument) — meaning their size checks failed before the handler ran. **Sel 6 is reachable from uid=501 without any entitlement bypass** [O].

## Security assessment

**Info-leak candidate [I]:**  
On a successful call with valid surface dimensions:
- The 3176-byte output is the full surface descriptor, freshly allocated
- If the kernel doesn't pre-zero the output buffer before writing, padding bytes in the struct contain stale heap content — potential kernel pointer leak
- If ANY kernel virtual addresses (e.g., backing buffer kVA, IOSurface object kVA) appear in the descriptor, that defeats KASLR

**Pending device test: `iosleak6`** — command added to SSHServer.swift 2026-11-05 (built successfully):
```
iosleak6 128 128  — creates 128×128 BGRA surface via sel 6, scans 3176-byte output for kernel-range ptrs
```

## On-device result — 2026-11-05 [O]

`iosleak6 <w> <h>` (JBApp/SSHServer.swift, correct field order after fix ibid.) on MiPhone 24A446, uid=501, no entitlements:

- `iosleak6 128 128`: **kr=0x00000000** — surface created successfully via fast path.
- `iosleak6 64 64`: **kr=0x00000000** — confirmed, not a one-off.
- Output = 3176 bytes; scanned all 8-aligned u64s: non-zero u64s = 12, **kernel-range (0xfffffff0...) pointers = 0** in both runs.
- First bytes show the descriptor as a zero-padded property blob: width/height/pixel-format echoes, "ARGB" string at +0x46, and 3 userspace VAs in the 0x100xxxxxx–0x101xxxxxx range (caller-process surface mappings — normal copyout content, not kernel text/heap).

**Conclusion [O]: sel 6 output does NOT leak kernel pointers; KASLR-leak-via-output theory is dead.** IOKit zero-fills the output buffer before the handler writes.

**What sel 6 remains useful for [I]:** a binary-less surface-creation primitive with full attacker control of {Width, Height, PixelFormat, BytesPerElement, BytesPerRow, AllocSize} and selector-reachable `0xfffffff009c5a5a4` creation factory — pairable with racy/UAF consumers (e.g. imfrace5-style sel churn, 112477 double-fetch work).

## Selector census 11–59 (3s budget) — 2026-11-05 [O]

Full log: `iospin 11 59 3` output below (in session). Notable:
- sel 13 (si=0 sto=40): kr=0 with zero input — info getter worth dumping.
- sel 17 async (st=24): kr=0 (insert surface; previously exercised).
- sel 19 (st=24): kr=0. sel 32 (so=1): kr=0. sel 36 (si=1 so=2): kr=0. sel 40 async: kr=0.
- **sel 34 (fn_va=0xfffffff009c60130, si=1 so=0 sto=3176): 0xe00002bf kIOReturnNoMemory with scalar=0** — same failure family as sel 6 zero-input: shape gate passed, content rejected. Takes 1 scalar (likely surface ID) → returns the full 3176-byte descriptor. **Next probe: pass a real surface ID.**

## sel 34 follow-up — 2026-11-05 [O]

Static (direct, ground-truth from disasm):
- Thunk reads **sub_34 = low32(scalar[0])** passed in w1 (upper bits zeroed); handler @0xfffffff009c62108.
- First action (before any ID lookup): helper call `0xfffffff009c7017c(parentSurface@UC+0xF8 autda'd (0 if none), w1, &out)`. If it returns nonzero, **that value IS the kr** (epilogue at 0x62330 returns x19 verbatim).
- Helper is a PAC-auth branch stub (`braa` into `__DATA_CONST` slot 0xfffffff00807b108 → signed ptr 0x80110000039c3aac → code not in main kernel segment — per-kext stub island). Not resolvable in this file.
- Later branches (never reached by us): global-surface-dict lookup → found → `UC+0x3d2` bit3 + 0x6599c gate → if owner mismatch: `w19 += 5` (0xe00002c2 BadArgument). So **owner check exists** for foreign surfaces.
- Failure marker path writes `out[0] = -1` with kr=0.

Device (post Swift-radix crash fix — arg parse bug was OUR app; device console: `Swift/IntegerParsing.swift:128: Fatal error: Radix not in range 2...36`):
- scalars {0, 1, 2, 0x100, 0x3e8, 0x1000}: **all → 0xe00002bf**, scalarIn irrelevant at current state.
- With sel 6 create primed on the SAME connection (kr=0): **still 0xe00002bf** → sel 6 success does NOT populate `UC+0xF8`.

**Hypothesis update [O 2026-11-05, later same day]:** the UC attach (UC+0xF8 = PAC(surface)) is set by a helper at `0xfffffff009c60c30` whose logic:
```
x19 = UC; blraa(GOT@0x807b0b8, x17=0x43aa-sig)(x0=UC, x1=x3?, x2=str)
→ check1 string "com.apple.private.iosurfaceinfo"  @0xfffffff0078a44ce
→ check2 string "com.apple.private.gpu-restricted" @0xfffffff0078a44ee
→ stores bool at UC+0x122 / UC+0x123; and PAC-signs surface obj into UC+0xF8 (0xc60c94)
```
**→ sel 34's descriptor-introspection path is gated on `com.apple.private.iosurfaceinfo` (private, not obtainable unmodified).** No BL/B/vtable ref to `0xc60c30` was found anywhere in the kcache file — the attach entry is reached only through that PAC'd indirect helper chain; static ownership unmapped. Official `IOSurfaceCreate` works unentitled (gave ID=24 via `IOSurfaceGetID`) but creates via the framework's own connection and does NOT attach to our manual UC.

Device state after experiments: sel 34 = 0xe00002bf for scalars {0,1,2,0x100,0x3e8,0x1000, official ID 24} with and without sel-6 priming [O].

**Consequences [I]:**
- Sel 34 lead CLOSED for unentitled exploitation — surface-internals introspection is entitlement-walled at the UC-attach boundary, before any ID lookup.
- The 0x3d2-bit3 / +5(BadArgument) ownership branch deeper in sel34 remains academic.
- IOSurfaceFamily quirk relearned: entitlement strings live in code-adjacent const not plist; check helper consumes them via PAC-indirect slot 0xfffffff00807b0b8.

**Rule-of-thumb relearned [O]:** all app-side crashes from probes so far were Swift parser bugs (radix 0); device console (`pymobiledevice3 syslog live`) names the fault in seconds — check there before blaming the kernel.
- sel 30 → 0xe00002c1 (unsupported); sel 37/38/39/45 → 0xe00002bf (NoMemory family, si>0); everything else 0xe00002c2 (argument/shape rejected).
