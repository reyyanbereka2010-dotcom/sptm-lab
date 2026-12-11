/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254,
 *          iPhone17,5 / t8140 / arm64e); `lab/kext_callers.kext_regions`;
 *          capstone arm64; shared dispatch2022 dispatcher `0xfffffff00ae2e2c0`;
 *          prior `findings/app_openable_uc_copy_audit_2026-12-03.md`;
 *          `results/iosurface_selector17_field_provenance_2026-11-10.md`;
 *          `results/iosurface_112477_allocator_resolution_2026-11-10.md`;
 *          `findings/wave1_zone_reclaim_2026-12-04.md`.
 * [OUTPUT]: a per-selector census of every IOSurfaceRootUserClient external
 *           method on 23E254 — the 64-entry dispatch2022 table, structure-
 *           input/output sizes, the input-derived memory operation of each
 *           handler, and the verdict — and the answer to whether a caller can
 *           put a kernel pointer on a write-destination path (sel-17/UAF class).
 * [POS]: host-only static audit requested by wave 1. Single kext
 *        (`com.apple.iokit.IOSurface`, `IOSurfaceRootUserClient`) covering all
 *        external-method selectors, including the ones not fully traced before.
 *        Reuses the shared dispatcher/table ABI; does not redo the row-12
 *        null-lock panic. No device interaction; every address is a
 *        KASLR-slide-relative static VA in the named build.
 */

# Wave 1 — IOSurfaceRootUserClient external-method per-selector audit, `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Host-only capstone disassembly. `[O]bserved` in
this build unless tagged `[H]ypothesis`. Reproduce:
`cd /path/to/sptm-lab && python3 root16e/findings/data/wave1_iosurface.py`
(add `--dis` for per-handler bodies).

Clients: `IOSurfaceRootUserClient` (class `IOSurfaceRootUserClient`, parent
`IOSurfaceRoot`, service `IOSurfaceRoot`) is the user client through which the
`IOSurface` object graph is managed. Its external methods are dispatched by the
shared 2022 dispatcher `0xfffffff00ae2e2c0` (stride `0x28`; `+0x0c`
`structureInputSize == 0xffffffff` = `kIOUCVariableStructureSize`). `[O]`

## 0. Scope and method

Every selector in the table (`0..63`, of which `60..63` alias `0..3`) was
disassembled: the handler stub, its tail-branch target, and each in-kext helper
the tail calls. Inputs are classified by provenance from the
`IOExternalMethodArguments` block `args`:

| arg offset | field |
| --- | --- |
| `args+0x20` | scalarInput ptr |
| `args+0x28` | scalarInputCount |
| `args+0x30` | structureInput ptr |
| `args+0x38` | structureInputSize |
| `args+0x40` | structureInputDescriptor |
| `args+0x48` | scalarOutput ptr |
| `args+0x50` | scalarOutputCount |
| `args+0x58` | structureOutput ptr |
| `args+0x60` | structureOutputSize |
| `args+0x68` | structureOutputDescriptor |
| `args+0x78` | variable-output descriptor slot (see §5) |

The dispatcher bounds `args+0x38` against the entry's declared `+0x0c`
(unless `0xffffffff`) and each scalar count against its field; a
`structureInputDescriptor` path also validates a descriptor length. `[O]`

Tooling: `root16e/findings/data/wave1_iosurface.py` (table decode + handler
dump); a provenance/taint scanner (`lab/kc/uc23_surface_taint.py`) that tags
each `ldr`/`str` whose base or value traces to `args+0x20/0x30/0x38`. Across all
60 selectors and every resolved helper the scanner reported **0** wins of the
`WRITE-IN` shape (a store whose base is an input-derived pointer) and **0**
`MEMCPY` with an input-derived length. `[O]`

## 1. Per-selector table `[O]`

`sIn`/`sOut` = scalar-input / scalar-output count. `structIn`/`structOut` =
declared structure sizes (`VAR` = `kIOUCVariableStructureSize`, i.e. `0xffffffff`,
caller-declared). "input-derived memory op" = the only memory operations whose
length, index, or destination touches caller input, with the destination named.
`SAFE` = no caller-selected write destination and no unbounded copy.

| sel | sIn | structIn | sOut | structOut | input-derived memory op | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 1 | VAR | 0 | 0xc68 | `scalarIn[0]` u64 (high dword must be 0) → kernel log `0xad5e850`; no store | SAFE |
| 1 | 1 | 0 | 0 | 0 | `scalarIn[0]` id → `0x9f00808`: client-list walk, decrement `this+0x128/0x12c` | SAFE |
| 2 | 0 | 0xc | 0 | 0xc68 | `structIn[0]`,`[8]` keys; `0x9f00a9c` checks `w3==0xc`,`*outSize==0xc68`; sets `client+0x68` | SAFE |
| 3 | 0 | 0xc | 0 | 4 | `structIn[0]`,`[8]` keys; `0x9f00c4c` checks `0xc`/`4`; undoes op via `0x9ee8ea4` | SAFE |
| 4 | 1 | 0 | 0 | 0xc68 | `scalarIn[0]` id → `0x9f00ce4`: unlock/release by id | SAFE |
| 5 | 2 | 0 | 0 | 0 | `scalarIn[0]`,`[8]` → `0x9f01020` → `0x9eec234` | SAFE |
| 6 | 0 | 0x20 | 0 | 0xc68 | `structIn[0]` root + 6 `u32` at `structIn+8..+0x1c`; `0x9f01088` allocs 1+6 objs, vtable ctor; logs if `this+0x128>=0x4000` | SAFE |
| 7 | 2 | 0 | 0 | 0xc68 | `scalarIn[0]`,`[8]` → `0x9f01474`: alloc+lookup+vtable; None inputs → log | SAFE |
| 8 | 1 | 0 | 1 | 0 | `scalarIn[0]` → `0x9f01850` | SAFE |
| 9 | 0 | VAR | 0 | 4 | vtable lookups; tail `0x9efe720` → `0x9f018b0`, `structIn[0]` key, `structIn` length ≥ `0xd` | SAFE |
| 10 | 0 | VAR | 0 | VAR | **enforced `in==0xd` and `out==0xd`**; `0x9f01a2c` `memmove(structOut+0xc, kobj_ptr, ret)` gated by `ret+0xc<=outSize`; src+len kernel-derived | SAFE |
| 11 | 0 | VAR | 0 | 4 | vtable lookups; tail → `0x9f01e7c`, `structIn` length / last-byte check | SAFE |
| 12 | 3 | 0 | 0 | 0 | `scalarIn[0..0x10]` → `0x9f01f60` | SAFE |
| 13 | 0 | 0 | 0 | 0x28 | `scalarIn[0]`,`[8]` → `0x9f02028`: fills `0x28`-byte out from `this+0xe8` list | SAFE |
| 14 | 2 | 0 | 0 | 0 | `scalarIn[0]`,`[8]` → `0x9f02028` | SAFE |
| 15 | 2 | 0 | 0 | 0 | `scalarIn[0]`,`[8]` → `0x9f02138` | SAFE |
| 16 | 1 | 0 | 1 | 0 | `scalarIn[0]` → `0x9f02658` → node ctor `0x9efb80c` | SAFE |
| 17 | 0 | 0x18 | 0 | 0 | **`structIn[0,8,0x10]` = node key only**; `0x9efb80c` ctor `0xae23e1c` writes `[node],[node+8],[node+0x10]`, link writes `node+0/8`; dests fixed | SAFE (see §4) |
| 18 | 0 | 0x18 | 0 | 0 | `structIn[8]` key; `0x9efb90c` PAC-guarded unlink + typed free; no input dest | SAFE |
| 19 | 0 | VAR | 0 | 0 | bounds `in<=0x1ff`&&`!=0`, `structIn!=0`, last byte `0`, `desc==0`; pointer → log `0xae9662c`; **no store** | SAFE |
| 20 | 2 | 0 | 1 | 0 | `scalarIn[0]`,`[8]` → `0x9f0270c` | SAFE |
| 21 | 4 | 0 | 0 | 0 | `scalarIn[0..0x18]` → tail `0x9efecc4` | SAFE |
| 22 | 2 | 0 | 0 | 0 | `scalarIn[0]` u32 + `scalarIn[8]` ptr → `0x9f02804` | SAFE |
| 23 | 1 | 0 | 1 | 0 | `scalarIn[0]` → `0x9f0286c` | SAFE |
| 24 | 0 | VAR | 0 | 0 | requires `structIn!=0 && inSize>=0x11`; `0x9f028d0` validates `structIn+0x10,len=inSize-0x10`, dict lookup, alloc `0x40`, write to kernel obj | SAFE |
| 25 | 1 | 0 | 1 | 0 | `scalarIn[0]` → `0x9f02acc` | SAFE |
| 26 | 0 | VAR | 0 | VAR | **enforced `in==0xd`**; `0x9f04414` `memmove(structOut, kobj_ptr, w25)` gated by `w25<=outSize`; src+len kernel-derived | SAFE |
| 27 | 0 | 0xa0 | 0 | 0 | `structIn[0x90]`,`[0x98]` → `0x9f02b30` | SAFE |
| 28 | 1 | 0 | 0 | 0xa0 | `scalarIn[0]` → `0x9f02b9c` (fills `0xa0`-byte out) | SAFE |
| 29 | 2 | 0 | 0 | 0 | `scalarIn[0]` → `0x9f02c3c` | SAFE |
| 30 | 1 | 0 | 0 | VAR | `scalarIn[0]` → alloc `0x100000` (`0xad584f8`), fill via `0x9f04ff0`, store buffer ptr through `*(args+0x78)` (see §5) | SAFE [H] §5 |
| 31 | 3 | 0 | 0 | 0 | `scalarIn[0..0x10]` → `0x9f02ca8` | SAFE |
| 32 | 0 | 0 | 1 | 0 | `this[0x138]` → vtable `+0x78` → result written to `scalarOut` (see §6) | SAFE / disclosure candidate |
| 33 | 3 | 0 | 0 | 0 | `scalarIn[8]`,`[0x10]` → `0x9f02d84` → `0x9ef01e4` (as values) | SAFE |
| 34 | 1 | 0 | 0 | 0xc68 | `scalarIn[0]` → `0x9f00e0c` | SAFE |
| 35 | 2 | 0 | 1 | 0 | `scalarIn[0]`,`[8]` → `0x9f00f98` | SAFE |
| 36 | 1 | 0 | 2 | 0 | `scalarIn[0]` → `0x9f02dfc` + `0x9f02558` | SAFE |
| 37 | 2 | 0 | 0 | 0 | `scalarIn[8]` key → `0x9f02558` | SAFE |
| 38 | 1 | 0 | 4 | 0 | `scalarIn[0]` → `0x9f02ee0`, writes 4 scalars to `scalarOut+0..0x18` | SAFE |
| 39 | 5 | 0 | 0 | 0 | `scalarIn[8..0x20]` → `0x9f02fec` (dict lookup + vtable) | SAFE |
| 40 | 0 | 0 | 0 | 0 | async; `0x9f031b8` builds PAC-signed stack frame, lookup by dict id, vtable; dest kernel obj | SAFE |
| 41 | 1 | 0 | 0 | 0 | `scalarIn[0]` → `0x9f03338` | SAFE |
| 42 | 4 | 0 | 0 | 0 | `scalarIn[8]` key, `[0x18]` value → `0x9f0342c` → `0x9ee90ec` | SAFE |
| 43 | 4 | 0 | 0 | 0 | `scalarIn[8]`,`[0x10]`,`[0x18]` → `0x9f050c4` → `0x9ef1e04` | SAFE |
| 44 | 4 | 0 | 0 | 0 | `scalarIn` → `0x9f02784`, copy helpers `0xa7528c4`/`0xa725668` (kernel obj) | SAFE |
| 45 | 3 | 0 | 0 | 0 | `scalarIn[8]`,`[0x10]` → `0x9f02484` | SAFE |
| 46 | 0 | VAR | 2 | 0 | requires `structIn!=0 && inSize!=0`; `0x9f03524` validates buffer, writes result pair to `scalarOut` (`stp x8,x10,[args+0x48]`) | SAFE |
| 47 | 1 | VAR | 0 | 0 | `structIn!=0,inSize!=0`; `0x9f036ac(SC[0],structIn,inSize)`: buffer-validate `0xad58450`, dict lookup, vtable | SAFE |
| 48 | 1 | VAR | 0 | 0 | as 47 via `0x9f03820` → `0x9f0ae24` | SAFE |
| 49 | 1 | 0 | 0 | VAR | alloc `0x100000`, `0x9f03994`, store buffer ptr through `*(args+0x78)` (see §5) | SAFE [H] §5 |
| 50 | 2 | VAR | 0 | 0 | `scalarIn[0]`,`[8]` → `0x9f05140` → `0x9ef1fcc` | SAFE |
| 51 | 2 | 0 | 2 | VAR | `0x9f051c0` passes caller output slots to `0x9ef2110`, writes results back to those outputs | SAFE |
| 52 | 1 | 0 | 0 | 0 | `scalarIn[0]` → `0x9f052ac` → `0x9ef2200` | SAFE |
| 53 | 1 | 0 | 0 | 0 | `scalarIn[0]` **index** → `0x9f0095c`: `str xzr,[array+idx*8]`; see §3 | SAFE (bounded zero-store) |
| 54 | 0 | VAR | 0 | 0 | vtable lookup; tail → `0x9f01cec`, validates `structIn+0xc,len=inSize-0xc`, writes `this+0x130` | SAFE |
| 55 | 1 | 0 | 1 | 0 | `scalarIn[0]` → `0x9f01dc0` | SAFE |
| 56 | 2 | 0 | 0 | 0 | `scalarIn[8]` key → `0x9f025f4` | SAFE |
| 57 | 4 | 0 | 0 | 0 | `scalarIn[8]` key → dict lookup; `[0x10]`,`[0x18]` stored into found kernel obj via `0x9f0c47c` | SAFE |
| 58 | 5 | 0 | 3 | 0 | `scalarIn` → `0x9f05524` → `0x9ef2368` | SAFE |
| 59 | 1 | 0 | 0 | 0 | `scalarIn[0]` → `0x9f054c8` → `0x9ef26ec` | SAFE |
| 60..63 | — | — | — | — | alias of sel 0..3 (same fn pointers, `[O]`) | SAFE |

## 2. What "input-derived memory op" resolves to

Only two of the 60 selectors perform a byte copy at all, and in both the copy is
into a **fixed output buffer** with a **kernel-derived length**:

- **sel 10** (`0x9efe784` → `0x9f01a2c`): dispatcher/`kIOUCVariableStructureSize`
  nominally allows arbitrary sizes, but the handler enforces `structureInputSize
  == 0xd` and `structureOutputSize == 0xd` before the helper (`cmp w25,#0xd` /
  `cmp w27,#0xd`, `[O]` at `0x9efe8a8`). The helper's copy
  `0x9f01c1c bl 0xa658af0` moves `kobj_len` bytes from a vtable-returned kernel
  pointer to `structureOutput+0xc`, guarded by `kobj_len+0xc <= outSize`. Neither
  address nor length is caller-selected.
- **sel 26** (`0x9efee8c` → `0x9f04414`): `structureInputSize == 0xd` enforced at
  `0x9efefcc`. The copy `0x9f04548 bl 0xa658af0` moves `w25` bytes from a
  vtable-returned kernel pointer to `structureOutput`, guarded by
  `w25 <= outSize` (`0x9f0450c b.ls`).

Both copies read **fixed-source kernel object bytes** into the caller's output
buffer; the caller contributes only the buffer's declared size, which is an
upper bound. `[O]`

The remaining variable-structure selectors never copy:

- sel 0, 9, 11, 19, 24, 46, 47, 48, 50, 54 consume `structureInput` only as
  lookup key bytes or as a dict key, with explicit `inSize` checks
  `>=0x11` (24), `>=0xd` (9, 11), `<=0x1ff`+NUL-terminated (19), or `!=0`
  (46, 47, 48); the destination is always a kernel-resolved object field.

## 3. The one input-indexed store — sel 53 (and sel 59) `0x9f0095c`

`sel 53` (`0x9eff890`) tail-calls `0x9f0095c (this, scalarIn[0])`. It takes the
logical lock `this+0xd8` (`0xa6dd258`), resolves the surface, then at
`0x9f009e8`:

```
ldr  x8,  [x19,#0x108]      ; array base  (this+0x108)
ldr  w9,  [x19,#0x110]      ; element count (this+0x110)
lsl  x9,  x9, #3            ; count*8
add  x10, x8, x9            ; end
eor  x16, x8, x10  ; tst #-0x40000000000000  ; pointer-tag consistency
...
ubfiz x10, x20, #3, #0x20   ; idx*8 (32-bit, high-dword must be 0)
cmp  x10, w10, sxtw  b.ne fail
lsl  w10, w10, #3
add  w11, w10, #8
cmp  w11, w9   b.hi fail    ; idx*8 + 8 <= count*8
str  xzr, [x8, x10]         ; *store value = 0 (xzr)
```

The stored value is the constant `xzr` (zero), the index is fully bounds- and
overflow-checked against the array's own element count, and the base is
`this+0x108` (kernel-owned). This is an input-**indexed** store but not an
input-**value** or input-**pointer** store: it cannot write an attacker-chosen
value or a chosen address. `[O]`

## 4. sel-17 / sel-18 — the UAF-class answer

sel 17 (`0x9efeb48`) and sel 18 (`0x9efeb70`) carry the only `0x18`-byte fixed
struct; sel 17 is `async=1`. They tail-call the list insert/remove pair
`0x9efb80c` / `0x9efb90c` operating on the list head `this[0xe8]`:

- `0x9efb80c`: allocate a node with the typed allocator (`adrp #0x8184000;
  add #0xa10; bl 0xad80510`), initialise it via `0xae23e1c` which writes
  `[node]`, `[node+8]`, `[node+0x10]` from `structIn[0]`, `structIn[8]`,
  `structIn[0x10]`; store `structIn[0x10]`/`this` at `node+0x50`; link with
  writes to `node+0`/`node+8` only. `brk #0xbffd` guards the link.
- `0x9efb90c`: unlink using `node+0`/`node+8` and free (`0xae257f8` +
  `0xad8070c`).

The caller's `structIn` bytes are written **into the freshly allocated node**
at its fixed first-three-word fields — they are node *key data*, never a
destination address. The insert/remove link blocks are locked (`this+0x148`)
and PAC-guarded. `[O]` This corroborates the earlier provenance result
(`results/iosurface_selector17_field_provenance_2026-11-10.md`) on 23E254: a
stale client/node dereference can corrupt the list and panic (the
CVE-2026-112477 class, panic-only per
`results/iosurface_112477_allocator_resolution_2026-11-10.md`), but **no
selector lets a caller place a kernel pointer that is subsequently used as a
write destination.** The row-12 null-lock panic is not re-derived here.

## 5. Variable-output selectors (30, 49, 51) — `*(args+0x78)`

sel 30 (`0x9eff0a0`) and sel 49 (`0x9eff754`) allocate a `0x100000` buffer
(`0xad584f8`) and, on success, execute `ldr x8,[x20,#0x78]; str x21,[x8]` —
i.e. store the allocated buffer pointer through `*(args+0x78)`. `args+0x78` is a
slot **inside the dispatcher-built `IOExternalMethodArguments` block** (the
argument-pointer block the dispatcher owns and passes as `x2`), not a raw
address from the caller's `IOExternalMethodArgumentsIn`; the caller's
`structureOutputDescriptor` arrives as a Mach port and is resolved to a kernel
`IOMemoryDescriptor` before dispatch. `[O]` that the slot is a
dispatcher-fed pointer-to-slot; `[H]` on its exact field name. sel 51
(`0x9f051c0`) writes only to the caller's scalar/structure output buffers with
kernel-produced values. No selector stores to a caller-supplied raw address.

## 6. sel 32 — a value, not a destination

sel 32 (`0x9eff170`) reads `this[0x138]`, calls vtable slot `+0x78` on it, and
writes the returned `u64` to `args+0x48` (scalarOutput). This is a
kernel-produced value returned to the caller (a handle or pointer-shaped id);
it is a potential **disclosure** surface only, never a write destination, and
its exact semantics were not resolved here. Flagged as the single residual
follow-up. `[H]`

## 7. Coverage limits / not established

- The taint scanner cannot follow `blraa` vtable callees; the indirect C++
  methods behind `this` slot `+0x78`/`+0x100`/etc. were not entered. Their
  input is only ever the value arguments seen at the call site, so they cannot
  change the provenance of the call itself, but a deeper read is the natural
  next step for sel 32 (§6).
- `args+0x78` provenance is `[H]` at the field-name level (§5); the observed
  fact is that only dispatcher-owned slots are dereferenced, never a raw
  caller address.
- No device interaction; standing verdict for this build is `kread backend:
  NONE`, `kwrite backend: NONE`. This audit adds a scoping record, not a
  primitive (RUNG 1).

## Reproduction

```
cd /path/to/sptm-lab
venv/bin/python root16e/findings/data/wave1_iosurface.py          # table
venv/bin/python root16e/findings/data/wave1_iosurface.py --dis    # handlers
venv/bin/python lab/kc/uc23_surface_taint.py                      # provenance scan
```
