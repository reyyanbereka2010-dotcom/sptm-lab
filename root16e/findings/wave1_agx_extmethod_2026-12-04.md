/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254,
 *          iPhone17,5 / t8140 / arm64e); `lab/kext_callers.kext_regions`;
 *          capstone arm64; prior `findings/app_openable_uc_copy_audit_2026-12-03.md`;
 *          `findings/agx_002aa038_bitmap_stack_write.md`; `root16e/leads.md` row 2.
 * [OUTPUT]: the complete external-method table of the app-openable
 *           `AGXDeviceUserClient` (`com.apple.AGXG17P`): table VA, selector
 *           range, stride, every entry with structure-in/out size; per-handler
 *           copy/index/stride provenance; and the whole-table verdict on
 *           `leads.md` row 2.
 * [POS]: host-only static enumeration requested by wave 1. Anchors on the
 *        legacy `IOExternalMethod` layout and the AGXG17P `__const` table.
 *        Does NOT redo the 2022-dispatcher audit. No device interaction.
 */

# AGXG17P external-method enumeration + row-2 whole-table verdict — `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Host-only static disassembly. Every address is a
static VA in the flat kernelcache (KASLR-slide-relative at runtime). All facts
are **[O]bserved** in this build unless tagged **[H]**ypothesis.

Reproduce: `cd /path/to/sptm-lab && python3 root16e/findings/data/wave1_agx_extmethod.py`
(plus the inline `capstone` decode blocks recorded below).

---

## 1. One legacy table, one lookup routine `[O]`

`com.apple.AGXG17P` makes **no** call to the shared 2022 dispatcher
`0xfffffff00ae2e2c0` (`[O]`, zero `bl`/`b` sites in AGXG17P `__text`), and
`AGXG17P` `__const`/`__data` hold **no** `IOExternalMethodDispatch2022` table.
The only external-method table is one contiguous legacy `IOExternalMethod`
array:

- table VA **`0xfffffff007d4c4f0`** (`AGXG17P/__const+0x1fa0`);
- stride **`0x30`**: `object@0`, `func@8`, `flags@0x18`, `count0 (structIn)@0x20`,
  `count1 (structOut)@0x28`, `@0x10`/`@0x1c`/`@0x24`/`@0x2c` = 0;

Legacy layout matches `results/openable_uc_audit_2026-11-25.md`.

The lookup routine is `0xfffffff0082c0b4c` (`getExternalMethodForIndex`) `[O]`:

```
0x82c0b50  str  x0, [x1]          ; out->object = self
0x82c0b54  sub  w8, w2, #0x100    ; idx = selector - 0x100
0x82c0b58  cmp  w8, #0x12
0x82c0b5c  b.hi reject            ; selector MUST be in 0x100..0x112 (19)
0x82c0b60  mov  w9, #0x30
0x82c0b64  adrp x10, 0x7d4c000 ; add x10, x10, #0x4f0
0x82c0b6c  umull x9, w8, w9       ; idx*0x30 + overflow check
0x82c0b84  ldr  x9, [x8, #8]      ; entry->func
0x82c0b88  cbz  x9, reject        ; null func -> kIOReturnUnsupported
```

So the table is **19 selectors, `0x100`..`0x112`**, with four null
(unimplemented) slots at local indices 7, 8, 14, 17. The prior "7 + 5 two
tables" reading was an artifact of those holes; the region is one table.

---

## 2. Full selector map `[O]`

`stIn`/`stOut` are `count0`/`count1` from the entry. `body` = a real method;
`vtable+0xN` = a PAC thunk forwarding to `self->vtable+0xN` (the real logic is
the C++ method at that slot). `stub` returns `0xe00002c7`
(`kIOReturnUnsupported`) before reading any input.

| sel | handler VA | kind | stIn | stOut |
| --- | --- | --- | --- | --- |
| `0x100` | `0xfffffff0082c1ec4` | vtable+`0x5e8` | 0 | `0x98` |
| `0x101` | `0xfffffff0082c1e90` | vtable+`0x5f0` | 0 | `0xa0` |
| `0x102` | `0xfffffff0082c1e5c` | vtable+`0x5f8` | 0 | `0x1c8` |
| `0x103` | `0xfffffff0082c1e28` | vtable+`0x600` | 0 | `0x20` |
| `0x104` | `0xfffffff0082c1df4` | vtable+`0x608` | 0 | `0x10` |
| `0x105` | `0xfffffff0082c15c4` | **body** | **`0x48`** | **`0x48`** |
| `0x106` | `0xfffffff0082c1590` | vtable+`0x610` | 0 | `0x8` |
| `0x107` | — | null | — | — |
| `0x108` | — | null | — | — |
| `0x109` | `0xfffffff0082c10e4` | **body** | **`0x8`** | **`0x8`** |
| `0x10a` | `0xfffffff0082c10b0` | vtable+`0x618` | 0 | `0x10` |
| `0x10b` | `0xfffffff0082c10a0` | stub | `0x10` | `0x10` |
| `0x10c` | `0xfffffff0082c1090` | stub | `0x10` | 0 |
| `0x10d` | `0xfffffff0082c0c4c` | **body** | **`0x8`** | **`0x8`** |
| `0x10e` | — | null | — | — |
| `0x10f` | `0xfffffff0082c0c18` | vtable+`0x620` | 0 | `0x20` |
| `0x110` | `0xfffffff0082c0be4` | vtable+`0x630` | `0x8` | 0 |
| `0x111` | — | null | — | — |
| `0x112` | `0xfffffff0082c0bb0` | vtable+`0x628` | 0 | `0x1b0` |

**No `count0`/`count1` equals `0xffffffff` (`kIOUCVariableStructureSize`).**
Every dispatched structure buffer is a fixed declared size. This is the direct
contrast with the JPEG-class precondition (`AppleJPEGDriver` sel-5/7).

Handler argument convention (read off the bodies): `x0 = self`, `x1 =
structureInput` pointer, `x2 = structureOutput` pointer. Confirmed by `cbz x1`
input guards and byte stores to `[x2]`/`[x2+k]`.

---

## 3. Handler copy/index/stride provenance `[O]`

**Pure thunks (no data touch):** `0x100`,`0x101`,`0x102`,`0x103`,`0x104`,`0x106`,`0x10a`,`0x10f`,`0x110`,`0x112`.
Each is `bti; ldr x16,[x0]; autda; add x16,#imm; ldr x8,[x16]; braa` — a PAC
virtual call on `self`; no copy, no index from args.

**Stubs (no data touch):** `0x10b` `0xfffffff0082c10a0`, `0x10c`
`0xfffffff0082c1090` — `mov w0,#0xe0002c7; ret`.

**`0x109` `0xfffffff0082c10e4` (in8/out8):** reads `in[0]` (byte, bounded by
`cmp #3`) and `in[1]` (byte, bounded by `sub #1; cmp #3`). Writes output bytes
at **fixed** offsets `0`..`4`. No length/index/offset derived from input.

**`0x10d` `0xfffffff0082c0c4c` (in8/out8):** reads `in[0]` (bounded to `{1,2}`
by `sub #1; cmp #1; b.hi`) and `in[1]` (compared `cmp #4` for dispatch, stored
as a byte to `out[3]`). All other addressing is fixed-offset
(`[self+0x120]`, `obj+0x48`, `+0x608`, `+0x618`, `+0x620`). No input-derived
offset.

**`0x105` `0xfffffff0082c15c4` (in`0x48`/out`0x48`) — the only rich body:**
- Copies a **fixed `0x48`** bytes from `in` to the stack (`ldp q0,q1,[x22,#0x20]` /
  `[x22]` + `ldr x8,[x22,#0x40]`), matching `count0=0x48`. Self-bounded.
- Command word `in[0]` is bounded: `cmp #0xc` at entry, then `lsl 1,w22; tst #0x7f6`
  as a small bitmask dispatch.
- **One input-derived index** `in[4]`: `w20 = [sp,#0x34]`, then
  `cmp w8, w20; b.ls reject` with `w8 = [self+0x1f0]` (kernel count) — i.e.
  `in[4] < [self+0x1f0]`, then `ldr x8,[[self+0x1e8], w20, uxtw #3]`. It is
  **guarded** by a kernel-owned bound (`leads.md` row-2 style, and the same
  `0x8338264` helper re-checks `in[4]*0x68 + 0x68 <= [x0+0x40]`).
- **Input-derived address/length pair** `in[8]` (x21) and `in[0x10]` (x22) on the
  `in[0]=3` path: `x22` is checked `>= (2 << kernel_var)` (lower bound only) and
  passed with `x21` to `0xfffffff008338308`. That helper forwards to
  `0xfffffff009c458b4` (`IOGPUFamily/__text+0x3c494`), which requires the pair
  **page-aligned** (`tst x9, mask`) and **length-bounded** (`cmp x4, x8; b.hi
  reject`) before creating an `IOMemoryDescriptor`-style object. The memmove
  reached later (`0xfffffff00a658af0`, via `0xfffffff00a832f4`→`0xa832ff4`) is
  reached only after an explicit `src >= lo && src+len <= hi && src<2^48` gate
  (`0xfffffff00a832f74-0xa832f98`) — a **bounded** copy, and its length is a
  kernel/virtual-method return (`[x21+0xb8]`), not a raw input field.
- All `structureOutput` stores are fixed-offset (`out[0]`, `out[4]`,
  `out[0x44]`, and a `memset` over `out[4..0x47]`).

No handler passes an unbounded `in` field as a copy length, index, stride, or
destination offset.

---

## 4. `leads.md` row 2 — whole-table verdict `[O]`

Row 2 claimed the slot-17 `submitBuffer` index terms are kernel-owned. That
claim is about the channel vtable method `0xfffffff0082aa038`, which is
**outside** this external-method table. For the **whole external-method table**:

- every selector declares a **fixed** structure-in/out size; none is
  `kIOUCVariableStructureSize`;
- the only input-derived index (`0x105`, `in[4]`) is bounded by a kernel field
  (`self+0x1f0`) before use;
- the only input-derived address/length (`0x105` `in[8]`/`in[0x10]`) is
  page-aligned and length-bounded by `IOGPUFamily 0x9c458b4` before any use;
- no entry funnels a raw input field into a `memmove`/`memcpy`/stride store.

So row 2's "kernel-owned index terms" finding **generalises to the whole
external-method table**: this surface adds no input-derived unbounded length or
index. The AGX primitive, if any, is not in the external-method dispatch.

---

## 5. Negatives (explicit)

- No AGX call site into the 2022 dispatcher `0xfffffff00ae2e2c0` (`[O]`, count 0).
- No `0xffffffff` size key in the table (`[O]`).
- No `memmove`/`memcpy` in any body handler; the one reachable memmove
  (`0xa832ff4`) is range-gated and driven by a virtual-method return (`[O]`).
- The `0x10b`/`0x10c` selectors declare sizes but return `kIOReturnUnsupported`
  before touching the buffers (`[O]`).
- `0x8338308`/`0x9c458b4` was **not** proven to accept a kernel VA; only that
  the length is bounded and the pair page-aligned. Not a demonstrated primitive.

---

## 6. One next step

For the `0x105` `in[0]=3` path only: disassemble `IOGPUFamily 0xfffffff009c45774`
(the callee of `0x9c458b4`) and check whether it distinguishes a **user** VA from
a **kernel** VA for the `in[8]` address argument. If a kernel VA is accepted, that
path is a candidate kernel-address descriptor primitive (**[H]** until shown);
if it rejects non-user addresses, close `0x105` and the AGX external-method
surface stays negative.

RUNG: NONE (below CRASH — no fault, leak, write, or exec primitive confirmed)
