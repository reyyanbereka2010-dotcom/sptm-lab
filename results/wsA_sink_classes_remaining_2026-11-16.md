# Workstream A remaining sink classes triaged — `copy_loop` and `ptr_store`

Host-only static triage. No device, no primitive claim. Companion to
`results/wsA_indirect_paths.md` (§2.5 sink scan, §3 inventory) and `STATUS.md`
§163/§360. Completes the sink-class triage begun in
`results/wsA_idxstore_triage_2026-11-16.md` (`idx_store`).

The wsA inventory has three sink kinds inside the 4,996 indirect-target
functions: `ptr_store` (2,004), `idx_store` (255), `copy_loop` (100). After this
file and the idx_store triage, all three are characterised.

## 1. `copy_loop` (100 rows) — calls into the closed copy family / generic library

Definition: "callee whose body contains a load/store/subs/branch copy shape and is
called with a register-derived length". Each row is a `bl` to such a callee.

The 100 rows resolve to **20 distinct callees**, all generic helpers:

| callee | rows | identity |
|---|---:|---|
| `0x…a24ca88` / `0x…a24bed8` | 30 / 16 | mach-message memcpy cluster (near `thread_*_trap`, `0xa23f744+`) |
| `0x…a9228ac` | 22 | `IOWorkGroup` cluster |
| `0x…a1f5550` / `0x…a1f55d0` | 7 / 5 | **copy-engine cluster** (`0xa1f4xxx–0xa1f5xxx`; adjacent to `copyin`/`fuword64`) |
| `0x…a8b7b9c` / `0x…a8b7db4` | 3 / 1 | `OSMetaClass` cluster |
| `0x…a92f490`, `0x…a9919f8`, `0x…a990334`, `0x…a985aa4`, `0x…a9d65e8`, `0x…a9d6a70`, `0x…a92ecd8` | 1–2 each | `IOConditionLock` / `IOLittleMemoryCursor` / `IOSharedDataQueue` init bodies |
| AGX/IOGPU vtables (`0x…81b7cf4`, `0x…8200aa4`, `0x…81769b0`, `0x…99933c4`) | 1 each | class init / `IOGPUCommandDescriptor::free` |

No callee is an attacker-facing length-copy. The copy-engine-cluster and
mach-memcpy entries are the **already-closed copy family** (G5, G13–G16,
`results/copy_family_completeness_2026-11-16/`); the rest are C++ library
constructors/init loops that merely *contain* a copy shape. **No new class.**

## 2. `ptr_store` (2,004 rows) — the generic "store through a loaded pointer"

Definition: "store through a pointer that was itself fetched from memory". This
is the ubiquitous C++ member-write shape `t = obj->field; *t = v`. Store opcodes
are ordinary: `str` 1,671, `stur` 111, `stp` 84, `strb` 113, `strh` 22, `sturh` 3.

Distribution: AGXG14P 1,151 (already caveated: 0/23 AGX selectors reachable),
kernel 411, IOMobileGraphicsFamily-DCP 98, IOGPUFamily 85, IOAccessoryManager 45,
IOHIDFamily 43, … 

A fixed-offset store through a pointer loaded from memory carries no OOB signal
on its own: whether it is safe depends on the *provenance* of the base pointer
(was it bounds-checked / freshly allocated?). The class is therefore a ranking
sink (§2.5 (d)), not a discriminating vulnerability shape. It contains no
attacker-controlled index (those are the `idx_store` class, triaged separately).

## 3. Verdict

**All three Workstream-A sink classes are characterised.** None yields an
app-reachable, unchecked attacker-controlled write:

* `idx_store` (255) → over-broad; carriers are constants, masks, scaled loop
  counters, or internal drivers (`results/wsA_idxstore_triage_2026-11-16.md`).
* `copy_loop` (100) → calls into the closed copy family and generic library init.
* `ptr_store` (2,004) → normal member writes with no index.

Combined with lead (2) (§357: tty line-discipline, bounded) and lead (3) (§358:
IOAccessoryDock9Pin vtable, tool artifact), the Workstream-A indirect-path
inventory is **exhausted** for the unchecked-write hunt: its apparent survivors
are the AGXG14P rows (app trigger unproven, §160 = 0/23) and the kernel
core-vtable rows, which are ordinary `[obj]→vptr→[vptr+const]` virtual dispatch
(`instance_vtable`), not an index class.

**Limitation.** Host-static characterisation, not a proof of absence. The
decisive tests remain device-side (write-direction oracle, G14 read-leak oracle),
blocked until a device is online.

No uid-0, no kernel read/write primitive; standing gate unchanged
(`target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
