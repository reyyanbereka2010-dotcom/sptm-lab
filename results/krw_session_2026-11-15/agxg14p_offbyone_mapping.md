# AGXG14P off-by-one — selector-surface mapping (§324 decisive step)

**Date:** 2026-11-15. Host-only static work; target `0xfffffff0082014fc` (24A446).
**Scanner:** new `lab/kc/agx_map.py` + `lab/kc/method_table.py` + verified
fixup walker `lab/kc_rebase.py` (518,100 chained-fixup entries walked).

## 1. Ownership [O]

`kext_locate.py`: VA `0xfffffff0082014fc` → `com.apple.AGXG14P`
`__TEXT_EXEC` (0xfffffff008175300..0xfffffff008226f7c).
`AGXG14P` registers personalities `AGXArmFirmwareMapper`,
`AGXAcceleratorG14P`, `AGXAcceleratorG14P_A0` (PRELINK_INFO).

## 2. The bug (disassembly at entry) [O]

```
0x82014fc: bti c
0x8201510: ldr  w9, [x0, #0x1518]     ; checkpoint count, cap
0x8201514: cmp  w9, #0xdf
0x8201518: b.hi reject
0x820151c: ldrb w11, [x1]             ; attacker index, byte 0 of input
0x8201520: ldr  w8, [x3, #0x48]       ; runtime table count
0x8201524: cmp  w8, w11               ; BUG: idx == count accepted (b.lo)
0x820152c: ldr  x8, [x3, #0x40]       ; runtime table base (NOT the static vtable)
0x8201530: ldr  x10, [x8, w11, uxtw #3]  ; OOB slot [count]
0x8201534: ldr  w8, [x10, #0x14]      ; deref OOB value
0x8201578: ldp  w14, w12, [x10, #4]   ; OOB-sourced bounds
```

The runtime table at `x3+0x40` (count `x3+0x48`) is a heap/runtime structure —
**not** the static image array (no static reference to it found).
27.3-beta `0xfffffff0082316b4` tightens to `b.ls` (rejects `==`).

## 3. Reachability [O — negative for app-driveability]

- `agx_map.py` BL census over all 64,401 AGXG14P `__TEXT_EXEC` insns:
  **0 BL callers** of `0x82014fc`.
- `method_table.py` over AGXG14P: 3 shape-only classic tables
  (0x7c96c28/22, 0x7ca2d20/4, 0x7ca30b0/4) — **none reference the target**.
  AGXG14P contains **no** IOExternalMethodDispatch(2022) table entry whose
  fn field decodes to the target or its call chain.
- Verified fixup walker (`kc_rebase.py`, all 518,100 chained entries):
  exactly **one** pointer to `0x82014fc` in the whole image — the vtable slot
  at `0xfffffff007ca2000` (fileoff 0xc9e000, raw `0x801140af011fd4fc`,
  auth=1, cacheLevel=0). **Zero** pointers to the vtable region
  [0x7ca1fe0, 0x7ca2038) from anywhere.
- adrp+add/adrp+ldr scan over the full 43 MB `__TEXT_EXEC` (43.2 M insns):
  the only references to page `0x7ca2000` are **constructor isa stores**
  (`adrp/add/add +0x10 → pacda x16,x17 → str x16,[x0]`, diversifier
  `#0xcda1`), storing vptrs of *other* slots (e.g. 0x7ca2010, 0x7ca2898,
  0x7ca23a0) — 34 sites, all class-constructor `this->isa = &vtable[2]`
  assignments. None stores a vptr that makes `0x7ca2000` a header slot of a
  *different* class.

**Verdict:** the vulnerable code is a **vtable slot (idx 4 from 0x7ca1fe0) of
an AGX class, reachable only through virtual dispatch** — not through any
app-drivable IOExternalMethodDispatch selector. An app can only reach it if
some *other* app-openable user-client method virtual-dispatches into this
slot, which the static scan does not show.

## 4. Consequence if fired [O]

At `idx == count` the OOB slot value `x10` feeds only **validation
constants**: `w8 = [x10+0x14]` (status mask for `tst w15,w8`),
`w14/w12 = ldp [x10,#4]` (bounds for byte[1]/byte[2] 16-alignment ≤ 0x40
checks). All subsequent stores (`str x13,[x3]`, `strb …` at 0x82016a4+) go
into the queue object at `x0+0x18 + 24*w9` with `w9 = [x0+0x1518] ≤ 0xdf` —
**in-object, bounded; no OOB store**. Nothing OOB-sourced is returned.

The vtable slots following the 12-entry run are **zero** (0x7ca2038..0x7ca204c),
so the most likely `x10` at idx==count is 0 → `ldr w8,[x10,#0x14]` = NULL-page
read → **deterministic kernel panic** (DoS invariant), the same
panic-not-primitive grade the repo assigned to 112477.

**Not a kern-rw lead as it stands.** The residual [D] items: (1) confirm the
runtime table backing (`x3+0x40`) — if it is kalloc'd and growable, slot[count]
becomes groom-dependent and the grade could rise to bounded-read-oracle;
(2) device-side: no way to call the slot was found, so no in-situ test is
currently justified.

## 5. Session note (device side, same day) — superseded by STATUS §325

Fresh VTDraw bundle (rebuilt 08:14, contains `clcd2 strsweep`/`bringup`,
§323) installed via devicectl at 08:23. Standing verdict re-confirmed live:
`kread backend: NONE`, `kwrite backend: NONE`, `uid=501`. `clcd2 bringup`
closed negative (sel15/20 = `0xe00002bc` after full bring-up). `clcd2 strsweep`
is a reproducible kernel-panic trigger (3/3 watchdog resets, ResetCounter
`.ips` under `crashpull*/`); localization pending (sel 0..1 battery hangs,
does not panic). See **STATUS.md §325** for the authoritative record.
