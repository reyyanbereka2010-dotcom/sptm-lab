# STATUS 399: IOGPUFamily / AGXG14P delta-candidate A-side scan — CLOSED NEGATIVE
**Date:** 2026-11-17  
**Method:** 24A446→24C5037i (27.3) kext delta (255 kexts, `kext_delta_24A_vs_24C.json`), A-side unguarded-store scanner, manual disassembly via capstone.  
**Device:** None. Host-only, read-only.

---

## AGXG14P `0xfffffff00819541c` — CLOSED

**Candidate:** ub=5 (B adds `umulh + adds + b.lo` 64-bit overflow guards to accumulation loop), B-side `0xfffffff0081c54e8`.

**A-side accumulation:** 32-bit `madd w10, w5, w1, w10` loop, then `umaddl x8, w10, w26, x8` extend to 64-bit.

**Feasibility arithmetic [O]:**
```
type_size_table[1..15]: [1024,1024,1024,1024,4096,4096,4096,16384,
                         16384,65536,65536,262144,262144,1048576,4194304]
type_count_table[1..15]: [1,2,3,4,2,3,4,2,4,2,3,1,2,2,1]
max_descriptor_value = 0x10d (269) — existing cmp bound in A
w10_max = Σ(size[i] * count[i] * 269, i=1..15) = 2,031,212,544
2^32 = 4,294,967,296
```

**Result:** 2.03 B < 4.29 B. The 32-bit accumulator **cannot overflow** with the existing descriptor-value bound `cmp w1, #0x10d; b.hi`. B-side guards are defensive refactoring, not a live-bug fix. **CLOSED: not exploitable [I].**

---

## IOGPUFamily `0xfffffff009987c58` (nA=126, ratio=0.818, ub=1 `b.lo`) — CLOSED

**Analysis:** B-side `b.lo` guard at `0x9a8baf8` protects `cmp w8, #4; b.lo; str wzr, [x20, #0x138]` — a counter threshold check before zeroing a **fixed-offset** field. No register-indexed store; no array OOB path. **CLOSED: false positive [O].**

---

## IOGPUFamily `0xfffffff00998ee20` (nA=1354, ratio=0.897, ub=1 `b.hs`) — BITMAP ALIASING, NOT HEAP OOB

**Candidate:** A adds 1 new `b.hs` (count: A=4, B=5). The new guard appears at B-side index [65]: `cmp w8, w22; b.hs skip_grow2` before `bl grow(array2, new_size)`.

**A-side gap [O]:**
- A checks **array1** capacity (`[x19, #0xa8]`) and conditionally grows array1 (`add x0, x19, #0x80; bl grow`) [A: b.hs at index 58]
- A does **not** check **array2** capacity (`[x19, #0x100]`) — no second `b.hs` guard before array2 insertions

**Write pattern in both A and B:**
```arm64
ldr  x11, [x19, #0xf0]       ; array2 base ptr
ldr  w10, [x19, #0x108]      ; array2 capacity_mask (capacity - 1, power-of-2)
and  w10, w10, w25, lsr #6   ; word_index = capacity_mask & (bit_index / 64)  ← BOUNDED
ldr  x11, [x11, w10, uxtw #3]; load word
bic  x8,  x11, x8            ; clear bit
str  x8,  [x11, w10, uxtw #3]; store word  ← WITHIN BOUNDS (AND-masked)
```

**Conclusion:** Writes are bounded by `AND capacity_mask`. When element count > array2 capacity, new indices wrap (`w10 = capacity_mask & (new_index / 64)` circles through [0, capacity-1]). This causes **bitmap aliasing** — two logical entries share a bit position — but no heap OOB write. Impact: potential double-use of a GPU resource mapped to the same bit.

**Not a direct kernel memory corruption primitive. Logical/state corruption only. CLOSED for direct kwrite use [I].**

---

## IOGPUFamily `0xfffffff009993bf0` (nA=324, ratio=0.329, ub=1 `b.ls`) — CANNOT ISOLATE

A-side has 1 `b.ls` at index [110] (`cmp x9, x23`). B-side has 1 `b.ls` at index [148] (`cmp x19, x0`). Both counts are equal. The delta-scanner `added_ub` reflects that the **guarded condition changed**, not that an unguarded path in A was found. With ratio=0.329 (67% of the function rewritten), no clean A-vs-B attribution is possible from the delta. **CLOSED: cannot isolate an unguarded path [I].**

---

## AppleH11ANEInterface (3163 total UB) — CLOSED (prior session)

All 252 candidates show uniform `b.hi #0xA` added across the entire kext. Already closed: uid-501 sandbox cannot create the required state via `uc_flow_audit` gate [O prior session].

---

## Net result

No new kernel memory corruption primitive found in this scan.  
**Standing: `kread backend: NONE`, `kwrite backend: NONE`, `target proof: CLOSED`.**

## Remaining paths not attempted this session

| Path | Evidence | Next step needed |
|------|----------|-----------------|
| A5 (`wdqrace`) | B adds proc lck + saturated refcount guard [O]; `WqPtrRace.swift` implemented | Operator go-ahead for device probe |
| B1 (IOHIDFamily caps) | 4/6 OOB read sites confirmed [O]; entitlement gate confirmed [O] | Enumerate non-gated descriptor constructors in IOHIDFamily |
| A4 (tty_ptmx kqops) | Fix-revealed UAF delta [O]; exact A-side UAF [I] | XNU 13432.42.x source or KDK DWARF |
