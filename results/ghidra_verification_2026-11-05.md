# Ghidra lead verification — 24A446 kernel [O]

**Method:** Capstone listing on `lab/kc/kernel-24A446.decompressed` (same bytes as Ghidra `k24a`). Tool: `lab/kc/verify_ghidra_leads.py` + manual disasm of Site2 and two “UNCLEAR” copyout sites.

---

## 1. IPC Site2 `@ 0xfffffff00a215050` — **CONFIRMED bug shape [O]**

Disassembly (excerpt):

```text
0xa2150c4  add   x12, x8, x10, lsl #4      ; table + index*16
0xa2150d8  cmp   x11, x9                   ; bound compare
0xa2150dc  csel  x10, xzr, x12, hi         ; if OOB, x10=0 else x12
0xa2150e0  ldr   x9, [x12]                 ; uses x12, not x10
0xa2150e8  str   w11, [x12, #8]
0xa2150ec  str   xzr, [x12]
```

**Verdict:** Bounds result goes to **x10**; memory ops use **x12** (pre-check pointer). Matches prior duper-cves / `ipc_port_request_table_scan.py` (score 7).

**Callers (13) [O]:** All but one load `w2` from `[port+0xc]` (or `[x22,#0x18]` @ `0xa239bf8`) and **12/13** have **`cbz w2`** immediately before the call (skip if index 0). Index is **not** a user argument register at the `bl` site.

**Device [O]:** `ipcfuzz` 4288/4288 success — primitive **not demonstrated** from app.

---

## 2. Sibling `@ 0xfffffff00a21475c` — **mixed [O]**

- `csel x10, xzr, x12, hi` after `cmp x11, x10`; **`ldr w11, [x10, #8]`** uses guarded **x10**.
- **`str x9, [x12]` @ `0xa2147ec`** still stores through **x12**.

**Verdict:** Same family; not fully “all stores ignore csel,” but at least one store ignores the csel output.

---

## 3. NECP TLV `@ 0xa507dec` — **bound check present [O]**

`cmp` + **`b.lo`** @ `0xa508238` / `0xa50823c` in walker — rejects when remaining length &lt; claimed TLV length.

**Verdict:** This walker path **not** an obvious underflow copy on 24A446.

---

## 4. Nineteen flagged `copyout` sites — automated + manual

| Verdict | Count | Meaning |
|---------|-------|---------|
| BOUNDED | 8 | `cmp` on len + conditional branch before `bl` |
| LIKELY_OK | 6 | helper `bl`, `csel`/min pattern, or branch without full auto match |
| STRUCT_FIELD_LEN | 2 | Stack src; len from struct field with compare |
| CONST_OR_MOVK_LEN | 1 | Fixed small len (`#16`) |
| UNCLEAR (auto) → manual | 2 | See below |

**Manual on “UNCLEAR”:**

| Site | Manual verdict [O] |
|------|---------------------|
| `0xa72f414` | `x2` = computed `x12` from frame-size arithmetic; dest/len tied to in-kernel buffer math — **not a raw user len** |
| `0xa7ef924` | `w2` ← `w8` after `cmp w9, w8; b.hs` and `cbz w8` — **bounded** |

**Verdict:** **0/19** confirmed user-controlled **copyout** overflow/leak from this pass.

---

## 5. `copyin` MEM class (6 sites) — spot-check [O]

`copyin_dst.py --class MEM`: e.g. `0xa37dd7c` — `cmp w22, #0x11; b.lo` and further size caps before copy. Consistent with prior “all MEM closed” claim.

---

## Bottom line

| Lead | Verified? | Exploitable from uid 501? |
|------|-----------|---------------------------|
| Site2 discarded bounds | **Yes [O]** | **Not shown** (callers + ipcfuzz) |
| 19 copyout flags | **Triaged [O]** | **No** confirmed issue |
| NECP TLV walker | **Bounded [O]** | N/A |
| copyin MEM | **Still capped [O]** | **No** |

Main path unchanged: need a **demonstrated** kernel write; Site2 remains best **static** shape only.
