# Workstream A `idx_store` sink class triaged — over-broad; no app-reachable unchecked index

Host-only static triage. No device, no primitive claim. Companion to
`results/wsA_indirect_paths.md` (§2.5 sink scan, §3 inventory) and `STATUS.md`
§163/§359.

## 0. What was triaged and why

`results/wsA_indirect.json` marks **255 `idx_store`** sink rows — "a store whose
address has a non-constant register index" — inside the 4,996 indirect-target
functions. This is the one sink class in the Workstream-A inventory that is a
direct **OOB-write** candidate (arbitrary kernel memory write → kern write).
The report called out "all 255 have a computed (non-constant) index". This file
tests that claim against the code.

## 1. Method

For every `idx_store` row: read the store's memory-index register directly from
the disassembly at the sink address, then reconstruct the index's provenance.

1. **Last-writer** of the index register within the containing function (with
   the capstone `cmp`-reports-operand-as-write artifact excluded).
2. **Carrier class** from the last writer's opcode (constant / mask-bitfield /
   shift / divide / count / multiply / load / move / add).
3. **Recursive origin** — follow `mov`/`add`/`and`/`extend` chains to the
   terminal definition, flagging any chain that terminates in a *function
   argument with no in-function writer* as a candidate.
4. **Direct disassembly** of representatives and of every terminal-argument
   candidate.

## 2. Result — carrier distribution (255 rows)

Last-writer carrier of the index register:

| carrier | rows | bound? |
|---|---:|---|
| `and` / `bfi` / `ubfx` / `ubfiz` (bitfield mask) | 84 | masked → bounded |
| `mov` of an immediate (constant materialised into a reg) | 73 | **constant** → false positive |
| `add` | 24 | depends on operands |
| `lsl` (scaled) | 18 | scaled bounded |
| `udiv`/`sdiv` (bucket/hash) | 16 | bounded by table size |
| load (`ldr`/`ldrh`/… — field/counter) | 12 | field/loop bound |
| **`mul`/`madd`/`umull`** | **9** | the only structurally unbounded shape |
| `clz`/`cls` | 4 | 0–63 |
| `sub`, `cbnz`, `stp`, `tbnz`, misc | ~19 | control-flow/edge |
| no writer in function | 3 | argument |

Recursive origin collapses the `mov`/`add` buckets: **75 terminate in a `mov #imm`
(constant)**, 67 in a bitfield mask, 16 divide, 14 load, 9 multiply, 6 count, and
only **7** terminate in a bare function argument.

**The `idx_store` bucket is over-broad for the same reason as lead 3:**
constant offsets materialised into a register (`mov w9,#0xf0` → `str x8,[x19,x9]`)
and masked/bitfield-derived indices (`and/bfi/ubfx`) are mis-classified as
"computed (non-constant) index".

## 3. The 9 multiply carriers (only unbounded shape)

| site | kext | index | verdict |
|---|---|---|---|
| `0xfffffff0082f6484` / `:0x494` / `:0x4a4` | AppleARMPlatform | `mul w21,w8,w1` | `AppleARMCFIFlashController::_programSector(unsigned,const u8*)` — internal NOR-flash driver, indirect-called, **no app path** |
| `0xfffffff0082f67b4` / `:0x7c0` / `:0x7cc` | AppleARMPlatform | `mul w8,w8,w1` | `AppleARMCFIFlashController::writePort(unsigned,u8)` — same driver |
| `0xfffffff0081ddfb4` / `0x81de06c` | AGXG14P | `madd x9,x22,x27,x28` | AGX (already caveated: 0/23 selectors reachable) |
| `0xfffffff00a988dc4` | **kernel** | `umull x12,w26,w28` | **loop counter** (`mov w26,#1` … `add w26,w26,#1`) **× stride `0x18`** into `[this+0xe0]` — bounded by the segment loop |

The single core-kernel multiply index is a loop counter times a constant element
size — bounded.

## 4. The 7 terminal-argument candidates

| site | kext | verdict |
|---|---|---|
| `0xfffffff00a8f1368` | kernel | `strb w1,[x16,w2,uxtw]` — guarded `cmp w2,w8; b.hs` (bitfield capacity) |
| `0xfffffff00a8b89f4` | kernel | `str xzr,[x16,w23,uxtw #3]` — guarded `cmp w1,w8; b.hs` at entry |
| `0xfffffff00a8b8a24` | kernel | `str x27,[x24,x25,lsl #3]` — loop counter bounded by `ldr w8,[x19,#0x14]` |
| `0xfffffff00a8b8b38` | kernel | bounded loop (same hash-array family) |
| `0xfffffff00a8b8df0` | kernel | bounded loop (same family) |
| `0xfffffff009b11320` | IONVMeFamily | `str w2,[x8,w1,uxtw]` (x8=`[this+0x158]`) — private register accessor, vtable-called (`bl_callers` empty), **no app path** |
| `0xfffffff009ae4d28` | IONVMeFamily | `str w9,[x8,x20,lsl #2]` (uchar tag into per-tag array) — `AppleNVMeRequestPoolTagReserve::ReturnRequestToPool`, internal, **no app path** |

Every terminal-argument candidate is either explicitly `cmp`-bounded before the
store or an internal driver function with no application-reachable trigger.

## 5. Spot-checks of other carriers (all bounded or constant)

* `0xfffffff00a8b89a4` — hash-array removal: `cmp w1,w8; b.hs` at entry; loop
  `cmp x26,x8; b.hs` on the capacity `[x19+0x14]`.
* `0xfffffff00a98a5a0` — queue append: index is the per-object counter `[x22+0x68]`,
  bounded by the fill check at entry.
* `0xfffffff0082f6150` — fixed `0..0x3f` loop (`cmp x20,#0x40; b.ne`).
* `0xfffffff00a9d64c4` / `0xfffffff00a9d1e4c` — diagnostics/dataqueue walks, loop
  counters bounded by a count load and a `cmn w2,#5; b.ls` guard.

## 6. Verdict

**No app-reachable unchecked attacker-indexed OOB write surfaced in the
`idx_store` class.** The class is over-broad: its "computed index" includes
constant offsets materialised into registers, bitfield-masked derives, scaled
loop counters, and bucket indices — all bounded by construction. The residual
structurally-unbounded multiply carriers are internal drivers
(`AppleARMCFIFlashController`, NVMe accessors) with no application-reachable
trigger, plus the already-caveated AGX.

**Limitation.** This is a host-static triage, not a proof. The automated
recursive pass resolved ~75 % of rows to a bounded/constant terminal; the
remaining `deep` (chain >20 / cycle) and control-flow-edge rows were not each
individually closed, and every bound observed is a *local* invariant (cf. lead 2,
where the check lived at the writer). The decisive test remains the on-device
write-direction oracle (a computed-index store whose index the harness can drive
past the array) — blocked until a device is online.

No uid-0, no kernel read/write primitive; standing gate unchanged
(`target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
