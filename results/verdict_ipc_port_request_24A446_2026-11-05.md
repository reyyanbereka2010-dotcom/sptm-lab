# Verdict — `ipc_port_request_*` family on 24A446 (iOS 27.0.1)

Date: 2026-11-05
Builds: **A446 = 24A446 / iOS 27.0.1** (target, `lab/kc/kernel-24A446.decompressed`)
vs **B119 = 24B115 / iOS 27.2 RC** (`lab/kc/kernel-24B119.decompressed`)
CVE: **CVE-2026-112507** — *"An app may be able to cause unexpected system termination
or write kernel memory"*, *"out-of-bounds write ... improved bounds checking"*,
fixed in iOS/iPadOS **27.2**, credited **Tim Michaud (@TimGMichaud)**.

VA→fileoff: `fileoff = VA - 0xfffffff007004000`. B119 kernel-text region is VA-shifted
**+0x400d0** vs A446 in the ipc area; pair functions **by content, never by VA**.

---

## 1. Verdict (short)

24A446 contains a genuine class of **point-of-use out-of-bounds accesses** in the
`ipc_port_request_*` family, removed in B119 by explicit `b.hi` → `brk #0xbffc`
bounds traps. The accesses are **read** (`ipc_port_request_type`), **write**
(`ipc_port_request_cancel`, `ipc_port_request_alloc`) and **read-modify-write**
(`ipc_port_request_sparm`).

The source-level invariant is *"`entry->ie_request` is a valid index into
`entry->ie_port->ip_requests`"*. The compiler **deleted** the `ipc_port_request_table_get()`
bound check because the accessors unconditionally dereference the result
(the classic "discarded bound"); A446 therefore emits the raw unchecked pointer.

**Producer not pinnable from uid 501 by static analysis, and not fired on device.**
Every writer of `entry->ie_request` runs under the space write lock **and** the port
lock and produces an in-range index. The one unlocked path
(`ipc_entry_grow_table` rescan) provably **converges** (proof in §4). Even if a
trigger existed, the write primitives are constrained and need an info leak +
heap groom — **not a direct uid-0 primitive**.

---

## 2. Vulnerable ↔ fixed, instruction-level

### 2.1 `ipc_port_request_type` — OOB **read**
A446 `0xfffffff00a214fe4` (fileoff `0x3210fe4`):
```
ubfiz  x9, x2, #4, #0x20     ; x9 = index*16
ldr    x8, [x8, x9]          ; x8 = base + index*16   <-- NO bound check at all
```
B119 `0xfffffff00a255060`:
```
ubfiz x8, x2, #4, #0x20
add   x8, x8, #0x10          ; x8 = index*16 + 16
... decode size -> x11 ...
cmp   x8, x11
b.hi  #0xfffffff00a255100    ; index*16+16 > size  -> brk #0xbffc
```
The source has `ipr = ipc_port_request_table_get(table,index); assert(ipr->ipr_name==name);`
— the `ipr` deref makes the NULL branch dead, so clang drops the check entirely.
x2 = `entry->ie_request`.

### 2.2 `ipc_port_request_cancel` — OOB **write**
A446 `0xfffffff00a215050` computes `index*16+0x10 <= size` into a `csel` but then
`ldr x9,[x12]` / `str w11,[x12,#8]` / `str xzr,[x12]` use the **unchecked** `x12`.
Writes 8 bytes of 0 at `base+index*16` and the free-list head at `+8`.
B119 `0xfffffff00a255120`: `b.hi #trap` before any store.

### 2.3 `ipc_port_request_sparm` — OOB **read + RMW**
A446 `0xfffffff00a214eac`: `add x8,base,index*16; ldr x9,[x8]; orr x9,x9,#1; str x9,[x8]`
— OR-in of `IPR_SOR_SPARM_MASK` into `ipr_soright`. Guarded only by `cbz w2`
(`index != IE_REQ_NONE`) + `require_ip_active`. B119 `0xfffffff00a254ed4` adds the
size compare + trap (content-pair ratio 0.780).

### 2.4 `ipc_port_request_alloc` — OOB **write**
A446 `0xfffffff00a21475c`:
```
... decode base -> x9, size -> x10 ...
ldr  w8,  [x9, #8]           ; index = base->ipr_next
cbz  w8,  no_space
lsl  x11, x8, #4
add  x11, x11, #0x10
cmp  x11, x10
csel x10, xzr, x12, hi       ; checked ptr -> x10   (dead)
...
str  x9,  [x12]              ; ipr_soright = options|soright  <-- UNCHECKED x12
str  w?,  [x10, #8]          ; +8 stores use the checked x10
```
B119 `0xfffffff00a25475c`: adds `b.hi #trap` + `cbz x10`, and switches the final
store to `str x9,[x10]`. The written value is a **PAC-signed send-once-right
pointer** (`IPR_SOR_MAKE(soright,options)`), not attacker bytes.

### 2.5 Unchanged
`ipc_port_request_grow` (`0xfffffff00a21493c`) is **content-identical** between builds
(ratio 1.000). Ground-truth check of its free-list build: the new elements are chained
onto `nbase->ipr_next` **copied from the old header** (`ldr w8,[x25,#8]` after the
`memcpy`), so the tail links to a valid old index — the "uninitialized `free`" seen in
the `/tmp/xnusrc` listing does **not** produce a garbage index on this binary.

Global hardening sweep: **787** `brk #0xbffc` sites across **264** B119 functions
(reference `__assert`/`__kalloc_type` descriptors, not plain strings). Broad noise;
the ipc sites above are the ones the advisory corresponds to.

`discarded_csel_stores.txt` also lists **`0xa2147d8 csel x10,xzr,x12,hi → str x9,[x12]`**
— same shape, a sibling store on the `alloc` path.

---

## 3. Producer enumeration (every writer of `entry->ie_request`)

| Writer | Location | Lock | Value written | In range? |
|---|---|---|---|---|
| `ipc_entry_claim` | ipc_entry.c | space-write | `IE_REQ_NONE` | yes (0) |
| `ipc_entry_alloc_name` | ipc_entry.c | space-write | `IE_REQ_NONE` | yes (0) |
| `ipc_entry_grow_table` rescan | ipc_entry.c:743 | **space UNLOCKED** | `osnap_request` | see §4 |
| `ipc_right_request_cancel` | ipc_right.c:423 | space-write + port | `IE_REQ_NONE` | yes (0) |
| `ipc_right_request_alloc` | ipc_right.c:567 | space-write + port | `new_request` from `ipc_port_request_alloc` | yes |

`grep` over the whole tree: `ie_request` is confined to `ipc_entry.c`, `ipc_kmsg.c`,
`ipc_right.c`, `ipc_entry.h` (no other writers).

`ipc_port_request_alloc` returns `base->ipr_next`; the free list is built by
`ipc_port_request_grow` (§2.5) and by `cancel` pushing back to the head — all indices
are `< count`. Growing the request table **never invalidates** an existing index
(it only grows; frees only at port dealloc, and the port is required active).
So `new_request` is always in range.

`ipc_entry_dealloc` `assert(entry->ie_request == IE_REQ_NONE)` (and a hard
`panic("ipc_entry_dealloc()")`) — a live request cannot outlive its entry.

Every accessor (`type`/`cancel`/`sparm`) is called with the **port lock held**:
`ipc_right_info` `1877/1889`, `ipc_right.c:725`, and `ipc_kmsg.c:2154 sparm`
(preceded by `ip_mq_lock_held(st.dest_port)` at `:2110`) → no `ip_requests` UAF.

**Result: no non-racy producer.** The only unlocked writer is the rescan.

---

## 4. Rescan convergence proof (`ipc_entry_grow_table`, ipc_entry.c)

The grower drops the space write lock (`ipc_entry.c:689`), allocates the new table,
and copies old→new (`:715-745`) **with the lock still dropped**; it re-locks at `:771`
and re-runs the pass iff `space->is_low_mod < ocount` (`:792`).

The snapshot at `:717-719` reads `ie_object`, `ie_bits`, `ie_request` separately. Each
is an atomic load, but the **trio can be torn** across the short free window: in
`ipc_entry_dealloc` the stores are ordered `ie_bits` (`:528`) → `ie_next/ie_request`
(`:529`) → `ie_object = NULL` (`:530`), so a reader can mix `{object=ptr (live),
bits=live, request=j (free index)}`.

Why a torn write cannot persist:
- `ipc_entry_dealloc` calls **`ipc_entry_modified`** (`:534`); so do claim, alloc_name,
  and every `ipc_right_*` `ie_request` change.
- `ipc_entry_modified` clamps `space->is_low_mod`/`is_high_mod` to the touched index.
- The grower set `is_low_mod = ocount`, `is_high_mod = 0` before unlocking, so **any**
  modification during a pass re-arms the range and forces another pass.
- Each pass overwrites the whole changed range from a fresh snapshot. The loop exits
  only on a pass during which **no** modification occurred → no tear → the final table
  is consistent with the old table.

The torn pass therefore always gets overwritten by the next pass. **Converges.**

---

## 5. On-device result

- `ipcfuzz` (DEAD_NAME / NO_SENDERS notify storm) — 20000 ops × 6 threads:
  **11439/11439 KERN_SUCCESS, no abort, no panic** (`results/ipcfuzz_site2_2026-11-05.txt`).
- `ipclong` — 40000 ops × 6 threads, 24 h watchdog, re-started repeatedly:
  **no abort** (`results/ipclong_start_2026-11-05.txt`, phone `ipclong.log`).
- The harness allocates hundreds of ports → many entry-table **and** request-table
  grows, yet the discarded bound never fired.

---

## 6. Exploitability if it *did* fire

Even assuming a trigger, the primitives are weak and non-deterministic:
- `alloc`: writes `options | (PAC-signed soright)` → a kernel pointer, not bytes.
- `cancel`: writes 8 zero bytes at `base+index*16` + a small free index at `+8`.
- `sparm`: OR `0x1` into a qword at `base+index*16`.
- `type`: a read only.

None is an arbitrary write; all need (a) a KASLR/heap leak to aim, (b) grooming of the
`kalloc` element adjacent to the request table, and (c) the index to be attacker-influenced
(which §3 says it is not). **Not a uid-0 path as-is.**

---

## 7. Residual leads / recommendation

1. **Rescan race** — the only unlocked candidate; §4 shows it converges *if* every
   modifier bumps `is_low_mod`. A definitive device test would hammer concurrent
   `mach_port_request_notification` (DNREQUEST) churn on one port while another thread
   forces entry-table growth, then call `mach_port_type`. Expected: no abort. Low value.
2. **Other users of `ie_request`-adjacent tables** — none found (grep-clean).
3. **The two remaining `discarded_csel_stores.txt` user-index candidates are benign:**
   - `0xfffffff00aa61fbc` (`fn 0xaa61ee4`): `csel x12,xzr,#0x80,eq` then
     `ldrh [x0+x12, (x11&0x3f)<<1]` → offset ∈ [0,0x7e] inside a 0x100-byte struct. **BOUNDED.**
   - `0xfffffff00aa768c0` (`fn 0xaa767a4`): boot/init routine; index derived from
     `clz` clamped to [9,0x1f] (or 0). Not attacker-steered. **BOUNDED / boot-time.**
   So the discarded-bound store list yields no reachable user-controlled OOB.
4. **Do not treat this family as a Kwrite source.** Rank it BELOW the SPTM/entitlement
   paths already pinned in `docs/OPERATIONAL_TRUTH.md`.

**Recommendation:** close the `ipc_port_request_*` OOB as *latent / not pinnable from
uid 501 on 24A446*, keep the disasm pins as evidence, and spend further effort on
paths that yield an actual read/write primitive rather than a torn-index OOB.

---

## 8. Reproduction

```sh
# disasm a site (A446)
python3 - <<'PY'
from capstone import *
BASE=0xfffffff007004000; md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
d=open("lab/kc/kernel-24A446.decompressed","rb").read()
va=0xfffffff00a214fe4
for i in md.disasm(d[va-BASE:va-BASE+0x70],va): print(hex(i.address),i.mnemonic,i.op_str)
PY

# score discarded-bound functions
python3 lab/kc/site2_family_audit.py
```
Evidence also in: `results/ipc_port_device_20261104.md`,
`results/kwrite_search_24A446.md`, `results/discarded_csel_stores.txt`,
`lab/kc/site2_family_audit.py`.
