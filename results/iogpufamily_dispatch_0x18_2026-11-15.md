# IOGPUFamily dispatch surface — the 0x18-stride correction, and the close of the post-window `addMemoryFromResources` lead

**Date:** 2026-11-15 · **Target:** MiPhone, iPhone14,6 (A15/T8110), iOS 27.0.1 (`24A446`)
· **KC:** `lab/kc/kernel-24A446.decompressed` (`IMAGE_BASE 0xfffffff007004000`).
**Method:** host-only static decode (`lab/kc/method_table.py`,
`lab/kc/dispatch_any_stride.py`, `lab/kc/func_divergence.py`, `lab/kc/dis_va.py`) plus the
existing device-measured `svcscan` result (`results/svcscan_openable_24A446.txt`).
Grades: [O] measured in the binary/device, [I] inferred, [D] needs device.

---

## 1. Bottom line

1. **`IOExternalMethodDispatch` is 24 bytes (stride 0x18), not 32.** The repo's
   `method_table.py` decoded only 0x20/0x28, and `dispatch_any_stride.py` (written
   this session) inherited a 0x18 candidate stride but gated on a reference set that
   is unsound on this kernel. Consequence [O]: **IOGPUFamily's
   `IOGPUDeviceUserClient` dispatch table — 112 entries, 77 of them live — was
   invisible to every previous selector-surface decode in this repo.**
2. The post-window candidate `IOGPUFamily 0xfffffff00998ee20` is
   `IOGPUGroupMemory::addMemoryFromResources(IOGPUResource **const, const unsigned int)`.
   The 27.3 delta adds a **capacity pre-reserve of a second hash set**, not an
   index bound. The attacker-supplied index is bounds-checked at
   `0xfffffff00996b22c`, and the second set has an on-demand doubling rebuild at
   `0x998ee20+0x8b4`. **CLOSED as a bound defect [O].** No primitive.
3. The newly visible surface is real and app-reachable: `AGXAcceleratorG14P`
   type 1 opens for uid 501 [O, device], and its type-1 client is
   `IOGPUDeviceUserClient`. The nine unbounded-struct selectors (§5) were all
   read this session: **every one is hardened** — each pins the struct length to
   a device constant, a scalar-derived product, or an exact entry-count, and
   fails closed with `panic()` on mismatch (§5.1–§5.5). No primitive.
4. The **post-window candidate set** (24A446 → 27.3-beta, app-openable GPU/display
   kexts, added unsigned bound) is **fully read and CLOSED** (§7.1, §8). No new
   bound defect; the only real unchecked access remains the prior AGXG14P
   `0x82014fc` off-by-one, CLOSED latent.

Target proof remains `CLOSED`; `kread backend: NONE`; `kwrite backend: NONE`; uid 501.

---

## 2. The layout error, with before/after evidence

`IOExternalMethodDispatch` is `{ fn*(8), u32 ×4 }` = **24 bytes**, alignment 8, no
tail padding, so an array of them has stride 0x18
(`checkScalarInputCount`, `checkStructureInputSize`, `checkScalarOutputCount`,
`checkStructureOutputSize`).

`method_table.py` carried `("classic", 32)`. Decoding IOGPUFamily at 0x20 desyncs
on the second entry and yields nothing:

```
$ method_table.py kernel-24A446.decompressed IOGPUFamily --style both   # before
tables found: 0  (shape-only: 0)
```

Corrected to 24:

```
$ method_table.py kernel-24A446.decompressed IOGPUFamily --style classic  # after
table (classic) @ 0xfffffff007ff8ca0  in __const ...
  sel 0  fn 0xfffffff00996d348  scalarIn=0 structIn=0 scalarOut=0 structOut=64
  ...
  [SHAPE-ONLY: no in-image pointer/adrp+add to this VA]
```

Three independent confirmations that 0x18 is correct here [O]:

* **112 consecutive entries** at `0xfffffff007ff8ca0`; every `fn` word decodes to a
  distinct IOGPUFamily `__text` address; no gaps, no non-text words in the run.
* Field values are all small/plausible integers (`0, 1, 2, 3, 4, 8, 16, 24, 48,
  64, 536, 0xffffffff`), and `0xffffffff` lands exactly where an *unbounded*
  struct size belongs. At 0x20 the same bytes give a 4.3e7 "count", which is
  impossible for an `IOExternalMethodDispatch`.
* Selector 52's handler reads `IOExternalMethodArguments` fields directly
  (`+0x20` scalarInput, `+0x30` structureInput, `+0x38` structureInputSize,
  `+0x40` structureInputDescriptor, `+0x58` structureOutput,
  `+0x60` structureOutputSize). That is the handler ABI, not a coincidence.

### 2.1 The reference filter was also wrong

`method_table.build_refset` already documents the trap in its own comment: a live
table can have **no** on-disk reference, because cross-kext pointers are
chained-import bind entries that are zero in the file. `dispatch_any_stride.py`
nevertheless reported a candidate only when `tva in refset`. Verified [O]:
`0xfffffff007ff8ca0` has **zero** `adrp+add` and **zero** pointer references in
the whole image, and is still the live table. The flag is now opt-in
(`--require-ref`) and candidates are annotated `referenced` / `no in-image ref`.

---

## 3. IOGPUDeviceUserClient's selector surface [O]

`0x18`-stride `IOExternalMethodDispatch` arrays in IOGPUFamily `__const`:

| Base | Entries | Note |
|---|---|---|
| `0xfffffff007ff8ca0` | 112 | 77 live, rest `kIOReturnUnsupported` stub |
| `0xfffffff007ff9728` | 28 | second client class |
| `0xfffffff007ff78d8` | 13 | third client class |
| `0xfffffff007ff7ab8` | 8 | fourth client class |
| `0x7ff8048` / `0x7ff8260` / `0x7ff8448` / `0x7ff99e8` / `0x7ff9ca0` / `0x7ff9dd0` / `0x7ffac70` | 4–7 each | smaller arrays |

Selector count for the 112-entry table: entries `0..76` are distinct handlers;
entry `77` and all of `83..111` are the same stub
`0xfffffff00996f538` = `mov w0,#0x2e2; movk w0,#0xe000,lsl#16; ret`
(`kIOReturnUnsupported`). So **77 live selectors**.

**Reachability [O, device].** `results/svcscan_openable_24A446.txt` lists
`AGXAcceleratorG14P  types=[1]` as OPENABLE for uid 501. `AGXAccelerator` is an
`IOGPUDevice` subclass and returns `IOGPUDeviceUserClient` for the standard
type-1 user client, so this table *is* the app's `IOConnectCallMethod` surface on
that service. `svcscan` enumerates classes, not selectors — this table is the
missing selector inventory.

---

## 4. The post-window lead: `0x998ee20` — CLOSED as a bound defect [O]

**Candidate** (post-window-only, i.e. present in 27.3 / `24C5037i` and absent
from 27.2 / `24B119`): `ratio 0.897`, `nA 1354`, `nB 1402`, added `b.hs`.

**Symbol** (from the assert string at `0xfffffff007835d86`):
`IOReturn IOGPUGroupMemory::addMemoryFromResources(IOGPUResource **const, const unsigned int)`.

### 4.1 What 27.3 actually adds

```
A446                                       27.3
ldr  w8,[x19,#0xa8]   ; setA capacity       ldr  w8,[x19,#0xa8]
cmp  w8,w1                                  cmp  w8,w22
b.hs ok                                     b.hs ok
add  x0,x19,#0x80                           add  x0,x19,#0x80
                                            mov  x1,x22
bl   rebuild(setA, n)                       bl   rebuild(setA, n)
                                            ldr  w8,[x19,#0x100]  ; setB capacity   <-- new
                                            cmp  w8,w22
                                            b.hs ok2
                                            add  x0,x19,#0xd8
                                            mov  x1,x22
                                            bl   rebuild(setB, n)
                                            tbnz w0,#0, ok2
                                            panic(...)             <-- new
ok: ldr w8,[x19,#0x24]  ; used              ok2: ldr w8,[x19,#0x24]
```

Both the A-side `b.hs` and the B-side `b.hs` compare a **capacity field against
a count**, i.e. they are reserve-skip tests. Neither is an index-vs-length test.
The delta scanner classified the added `b.hs` as an "unsigned bound guard"
because it matches the instruction shape, not because it bounds an index.

### 4.2 Why the missing reserve is not memory-unsafe

`rebuild` is `0xfffffff009990348`:

```
w8  = [set+0x28]          ; current capacity
w9  = w8 << 1
w9  = (n == 0) ? w8<<1 : n
if (w8 < w9) { allocate new arrays; rehash `count` entries; swap }
```

* With `n != 0` it ensures capacity ≥ n (the pre-reserve).
* With `n == 0` it doubles — and the insert path calls exactly that on **set B**:
  `0x998ee20+0x8b4` `cmp w13,#0x7f; b.ls ok; add x0,x19,#0xd8; mov w1,#0; bl rebuild`.
  So set B grows on demand while inserting.

All set-B accesses are masked by set B's own capacity (`[x19+0x100]`), e.g.
`+0x2d8 ldr w11,[x19,#0x100]; sub w11,w11,#1; and w17,w16,w11`, and the arrays
(`+0xd8` keys stride 8, `+0xe0` refcounts stride 4, `+0xe8` bitmap, `+0x98`
bitmap-high) are allocated together by `rebuild`. Capacity and arrays therefore
cannot disagree, and there is no path where an index derived from the caller's
count indexes the arrays directly.

**Verdict:** the 27.3 change is an eager reservation that turns a mid-operation
allocation failure into a panic. It is a robustness change, not a fix for an
unchecked access. `0x998ee20` is **CLOSED** as a bound defect.

### 4.3 The full reachability chain (for the record) [O]

```
IOServiceOpen(AGXAcceleratorG14P, type 1)  ->  IOGPUDeviceUserClient
  sel 52  0xfffffff00996f1b8
      w23 = scalarInput[0]; w21 = scalarInput[1]        (count)
      structInSize >= count*4  else fail
      0xfffffff00998dd54 (self->[+0x120], scalar0, structIn, count)
          count <= 0x80000; alloc(count*8) scratch
          0xfffffff00998daf0 (groupMemory, dev, scratch, structIn, count)
              for i < count: idx = structIn[i]
                  0xfffffff00996b22c(device, idx)
                      ldr w8,[device+0x28]; cmp w1,w8; b.hs -> return 0   <-- BOUNDED
              retain each resource
              -> 0xfffffff00997c1b4 / 0xfffffff00997cc4c
                  -> 0xfffffff00998ee20  addMemoryFromResources
```

The index is attacker-controlled but fully bounds-checked. The count is
attacker-controlled and only guarded by `count*4 <= structInSize` and
`count <= 0x80000`.

---

## 5. The new work queue: unbounded-struct selectors [O]

Selectors in `0..76` declaring `structureInputSize == -1` or
`structureOutputSize == -1` — the only places where the caller chooses how many
bytes cross the kernel boundary:

| sel | handler | size | scalarIn | sIn | sOut | verdict (full read, this session) |
|---|---|---|---|---|---|---|
| 6, 62 | `0xfffffff00996d6d4` | 0x304 | 0 | −1 | 16 | **hardened** — requires `structInSize == device[0xf8]+0x270` **and** `structInSize >= 0x408` (§5.2) |
| **8, 64** | `0xfffffff00996da6c` | 0x2d4 | 0 | **−1** | **−1** | **hardened** — base `structInSize >= 0x58`; every `structIn` read ≤ 0x50; fails closed with `panic()` (§5.1) |
| 22 | `0xfffffff00996dd20` | 0x20 | 0 | 0 | −1 | returns `kIOReturnUnsupported` (`0xe00002e7`); irrelevant |
| 25 | `0xfffffff00996ddfc` | 0x290 | 4 | −1 | 0 | **hardened** — requires `structInSize == scalarInput[2]*scalarInput[3]` with no 32×32 overflow (§5.3) |
| 45 | `0xfffffff00996eb0c` | 0x26c | 1 | −1 | 0 | **hardened** — requires `structInSize = 8 + 24k` and header count `== k` (§5.4) |
| 52 | `0xfffffff00996f1b8` | 0x190 | 2 | −1 | 0 | audited benign, §4 |
| 53 | `0xfffffff00996f348` | 0x190 | 2 | −1 | 0 | **hardened** — requires `structInSize >= count*8` (8-byte sibling of 52) (§5.5) |

### 5.1 sel 8/64 first read — `0x996da6c → 0x9970324 → 0x998c910`

`0x996da6c` requires `structureInputSize >= 0x58` and a non-null
`structureOutput`, then calls
`0x998c910(device, structIn, structOut, structInSize, &structOutSize)`
(the wrapper `0x9970324` only takes the device lock, `[device+0x48]+0x2d8`).

`0x998c910` (596 insns) opens with three real checks before touching the payload:

```
cmp  x3, #0x58                  ; structInSize >= 0x58
b.lo fail
ldr  w8, [x4]                   ; *structOutSize
ldr  w9, [device+0x22c]         ; device-derived minimum
add  x9, x9, #0x58
cmp  x9, x8
b.hi fail                       ; structOutSize >= device[0x22c] + 0x58
ldr  w8, [structIn]             ; command word
tst  w8, #0xf
...
cmp  w8, #0x82                  ; command dispatch
```

and later re-checks an inner length against a device-derived bound
(`ldr w8,[structIn+0x3c]; cmp w8,w0; b.lo`) with `panic()` calls
(`0xfffffff0099aa9b0`) on violation. So this selector is size-checked and
**fails closed with a panic** rather than reading past the buffer on the paths
read so far. **§5.1 complete:** all 596 instructions read. Every `structIn`
field read is at an offset ≤ 0x50, inside the `structInSize >= 0x58` base check;
the only length-like fields are `+0x38`/`+0x3c`, and `+0x3c` is compared against
a computed size (`b.lo` → panic) while `+0x38` is an argument to a callee whose
result is the compared value. `structInSize` itself (`x25`) is forwarded to each
sub-call (`mov x2,x25` / `mov x3,x25`). **No unchecked length; hardened.**

### 5.2 sel 6/62 — `0x996d6d4` — hardened [O]

Full read (0x304 bytes / 193 insns). The structure input is `x20 = args+0x30`,
the structure output `x22 = args+0x58`. Before any use of `structIn`:

```
ldr  w8, [x21, #0x38]      ; x21 = args; structInSize
ldr  w9, [x0,  #0x270]     ; x0 = self->[0xf8]; device-derived expected size
cmp  w8, #0x408
ccmp w8, w9, #0, hs        ; if w8 >= 0x408: compare w8,w9; else Z=0
b.eq #success              ; take only when structInSize >= 0x408 AND == w9
...                        ; else: panic() @0x99aa9b0, return 0xe00002c2..2c7
```

Two earlier gates also fail closed: `[self+0x120]+0x88+0x30 <= [self+0xf8]+0x240`
(panic otherwise) and a mode bit `[self+0xf8]+0x1f4` bit 3. The handler then
calls a vtable method with `x3 = structIn` and writes 16 bytes (`sOut=16`) to
`structOut` from `[resource+0x550]`. There is **no** length taken from
`structIn`, and the size is pinned to a device-computed constant. Sandboxed
callers cannot choose it. **No primitive.**

### 5.3 sel 25 — `0x996ddfc` — hardened [O]

`scalarInputCount` must be exactly `4` (`ldr w8,[x21,#0x28]; cmp w8,#4; b.ne`).
It then loads the two dimension scalars and the structure input:

```
ldp x25, x24, [x8, #0x10]  ; scalarInput[2], scalarInput[3]  (with x8 = args+0x20)
umulh x9, x24, x25
cbz  x9, ok                ; else panic: 32x32 multiply must not overflow
...
ldr w0, [x21, #0x38]       ; structInSize
mul x9, x24, x25
cmp x0, x9
b.ne fail                  ; structInSize must equal scalar[2]*scalar[3] exactly
```

A second check pins one dimension against `[resource+0x530]+0x260`
(`cmp x24, x8; b.ne`). The copy then runs
`0x999cab4(self, structIn, scalar[2], scalar[3], &out)` with lengths taken from
the checked dimensions. **Fully bounded.**

### 5.4 sel 45 — `0x996eb0c` — hardened [O]

Requires a structure of `8 + 24k` bytes and a header count that must equal the
entry count derived from `structInSize`:

```
ldr  w0, [x21, #0x38]      ; structInSize
subs x9, x0, #8
b.lo fail                  ; structInSize >= 8
umulh/lsr  ... (divide by 24)
msub x9, x8, #0x18, x9     ; x9 = (structInSize-8) mod 24
cbz  x9, ok                ; else panic: must be an exact multiple
ldr  w9, [x22]             ; structIn header word (= declared count)
cmp  x8, x9
b.ne fail                  ; header count must == k
```

The entry walk is then driven by `k`, which `structInSize` pins. **No OOB.**

### 5.5 sel 53 — `0x996f348` — hardened [O]

The 8-byte sibling of sel 52. `w23 = scalarInput[0]`, `w21 = scalarInput[1]`
(count), `x24 = structIn`, and:

```
ldr  w0, [x25, #0x38]      ; structInSize
cbz  x24, fail             ; structIn non-null
cmp  x0, x21, lsl #3
b.lo fail                  ; structInSize >= count*8
bl   0x998de5c(self->[0x120], scalar0, structIn, count)
```

`0x998de5c` is the same callee shape as sel 52: device lookup `0x996b058`, type
check `== 3`, then `0x997c9ec`, i.e. the same bounds-checked index path (per the
`0x996b22c` `idx < device[+0x28]` check). **No OOB.**


---

## 6. What this changes in the fork's bookkeeping

* The standing statement "the kern-rw fork is closed at every **in-window**
  app-reachable surface" remains true. It never covered the **selector
  inventory** of `IOGPUDeviceUserClient`, because that inventory was
  undecodable with the 0x20/0x28 assumption. 77 seletors is a large surface to
  have been outside the ledger.
* The post-window audit is now **complete** for the app-reachable GPU/display
  kexts: `0x998ee20` CLOSED (this document), AGXG14P `0x82014fc` CLOSED latent
  (prior), M2Scaler `0x8cb9948` CLOSED (prior), and — this session — M2Scaler
  `0x8d5bc2c`, `0x8d304d0`, `0x8d35a68`, IOGPUFamily `0x9987c58`,
  IOMobileGraphics-DCP `0x9a97e44` all CLOSED (see §8). Every remaining
  "C5037i-only, ratio ≥ 0.75, added unsigned bound" candidate in an
  app-openable kext has now been read at the instruction level.
* Any future "no dispatch table found ⇒ selector surface is closed" claim in
  this repo is invalid until it is re-run at stride 0x18 with `--require-ref` off.

## 7. Named decisive tests

1. **Validator for the 0x18 table** [D]: `IOServiceOpen(AGXAcceleratorG14P, 1)`
   then `IOConnectCallMethod` selector `8` with
   `scalarInput = {0}`, `structIn = 0x58 zero bytes`, `structOut = 0x58+0x1000`.
   Expect a specific `kIOReturn` (not `kIOReturnUnsupported` 0xe00002e2), which
   proves selector 8 is real on the device and not a table coincidence.
2. ~~sel 8/64 length audit~~ **RUN — hardened [O]** (§5.1). All 596 insns of
   `0x998c910` read; no `structIn`-derived length is used without a size compare.
3. ~~sel 6/62, 25, 45, 53~~ **RUN — all hardened [O]** (§5.2–§5.5). Each pins a
   length/count against `structInSize` (6/62 against a device constant, 25
   against `scalar[2]*scalar[3]`, 45 against a `8+24k` count, 53 against
   `count*8`).
4. ~~`0x8d5bc2c`~~ **RUN — CLOSED [O]** (§8.1). M2Scaler virtual method
   referenced by 25 `__DATA_CONST` slots; scanner "function" was a merged blob,
   the B-only guards gate device enums, and the accesses use the compiler
   `-fbounds-safety` poison-pointer pattern.

### 7.1 Post-window candidate set — CLOSED (this session) [O]

The `24A446 → 24C5037i` (27.3-beta) set-difference, restricted to
app-openable GPU/display kexts with `ratio ≥ 0.75` and an added unsigned-bound
branch, is 8 entries. All are now read:

| kext | a_va | Δ | ratio | verdict |
|---|---|---|---|---|
| AGXG14P | `0x82014fc` | 166→166 | 0.994 | CLOSED latent (prior; `b.lo`→`b.ls` off-by-one on a statically orphaned class) |
| M2Scaler | `0x8cb9948` | 226→230 | 0.978 | CLOSED (prior; caller sets `x2 ≡ 0`) |
| IOGPUFamily | `0x998ee20` | 1354→1402 | 0.897 | CLOSED — capacity pre-reserve (§4) |
| M2Scaler | `0x8d5bc2c` | 4662→4774 | 0.915 | CLOSED — merged blob / enum guards (§8.1) |
| M2Scaler | `0x8d304d0` | 182→234 | 0.846 | CLOSED — new cleanup path, device-derived guards (§8.2) |
| M2Scaler | `0x8d35a68` | 371→414 | 0.836 | CLOSED — register-allocation diff only (§8.3) |
| IOGPUFamily | `0x9987c58` | 126→148 | 0.818 | CLOSED — new retry/state path, counter guards (§8.4) |
| IOMobileGraphics-DCP | `0x9a97e44` | 728→799 | 0.842 | CLOSED — new bounded alloc, property clamped to 1000 (§8.5) |

None is a bound defect. The only candidate with a real **unchecked** access
remains the prior AGXG14P off-by-one `0x82014fc` (write-through-OOB-pointer,
statically orphaned), which is CLOSED latent and must not be reopened without a
reachability result.

## 8. Post-window candidate close-outs (this session)

Each candidate below was flagged because the 27.3-beta build has ≥1 more
unsigned-bound branch than 24A446 in the aligned function. None survives reading.

### 8.1 M2Scaler `0x8d5bc2c` — CLOSED [O]

* **Reachability of the address itself:** referenced by **25 `__DATA_CONST`
  slots** inside `AppleM2ScalerCSCDriver` (as chained-fixup rebases,
  `target = base + (word & 0xFFFFFFFF)`), so it is a live virtual method, not
  orphaned code. `AppleM2ScalerCSCDriver` is device-openable (`types=[0..7]`).
  It has **no** direct BL/B caller and **no** `IOExternalMethodDispatch` entry —
  M2Scaler's user-client table does not decode as classic 0x18
  (`tables found: 0`), and its selectors are `0x8d03xxx`, far from this VA. So it
  is a vtable/worker method, and static reachability from a selector is **not
  established** (no KDK to symbolicate the vtable).
* **What the "function" is:** `nA = 4662` instructions (~18.6 KB) is a merged
  **blob** — the very next `bti c; pacibsp` prologue sits at `0x8d5bc2c+0x48b4`.
  The delta scanner's function-start list did not split it, so its sequence diff
  is unreliable.
* **The two "added" `b.hi`/`b.lo` sites exist in both builds.** The A-side has a
  `b.hi` at `+0x4920` (`cmp w8,#0xc` on a device type byte) and a `b.lo` at
  `+0x4330`. The mid-blob accesses use the compiler `-fbounds-safety`
  poison-pointer idiom (`add x16,x9,x22; movk x16,#0x2bad,lsl#48; csel x11,x11,x16,eq`),
  i.e. a trap-on-OOB select, not an unchecked index.
* **The genuinely B-only guards** (`B+0x43c0` `cmp w0,#2; b.hi`, `B+0x46cc`
  `sub w9,w9,#3; cmp w9,#2; b.lo`) gate values returned by device/register reads
  (`0x8ee8f80`, a firmware state byte `[obj+0x27c]`), used only as version/enum
  switches. Not attacker-controlled indices. **No primitive.**

### 8.2 M2Scaler `0x8d304d0` — CLOSED [O]

The B build inserts a ~52-instruction block (`A[171:171] → B[172:223]`) — a new
error/cleanup path. Its added `b.lo`/`b.ls` compare device fields
(`[obj+0xc]` against 3, `[obj+0x20]` against a sum of two device reads) and a
computed `+` result. All are device/hardware-derived validations for the new
path, not indices into an attacker-sized array. **No primitive.**

### 8.3 M2Scaler `0x8d35a68` — CLOSED [O]

The entire diff is register-allocation: the B build spills `x24`–`x26` in the
prologue (0x50→0x70 frame) and renames the stack-canary auth register
(`autda x16, x21` → `autda x16, x25` — **same PAC key**, different register).
Every instruction pair is semantically identical. The `added_ub` count (2) is a
sequence-alignment artifact from the shifted prologue. **No semantic change.**

### 8.4 IOGPUFamily `0x9987c58` — CLOSED [O]

B adds a retry/state machine. The added `b.lo` (`B+0x140`) gates
`[obj+0x138] < 4` — an **internal attempt counter** that is then zeroed — and
the `b.hi` (`cmp x8,x21`) checks a summed size against `x21`, a barrier/limit
computed from a device read (`[dev+0xa8]` / a shifted counter) and present in
A as well. Not an attacker index. **No primitive.**

### 8.5 IOMobileGraphics-DCP `0x9a97e44` — CLOSED [O]

B adds a ~76-instruction initialisation block that reads a 4-byte property
(`... ,w2,#4`; string at `...0x603`), then **clamps** it:

```
ldr w8, [sp, #0x30]
cbz w8, skip
cmp w8, #0x3e9
b.lo ok                 ; the "added" guard
mov w21, #0x3e8         ; clamp to 1000
ok: lsl w21, w8, #2     ; count*4
    ubfiz x22, x21, #3, #0x20   ; (count*4)*8 allocation size
    bl  _alloc(x22) ...  ; two allocations, null-checked
```

The guard is a **clamp on a device-tree/registry property** before it sizes an
allocation — a hardening, not a missing bound. Not attacker-controlled. **No
primitive.**
