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
   `IOGPUDeviceUserClient`. Nine of the 77 live selectors declare an
   **unbounded** structure input and/or output (§5) and were never audited.
   **That is the new work queue [D].**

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

| sel | handler | size | scalarIn | sIn | sOut | first-read status |
|---|---|---|---|---|---|---|
| 6, 62 | `0xfffffff00996d6d4` | 0x304 | 0 | −1 | 16 | unread |
| **8, 64** | `0xfffffff00996da6c` | 0x2d4 | 0 | **−1** | **−1** | hardened on first read (§5.1) |
| 22 | `0xfffffff00996dd20` | 0x20 | 0 | 0 | −1 | returns `kIOReturnUnsupported`; irrelevant |
| 25 | `0xfffffff00996ddfc` | 0x290 | 4 | −1 | 0 | unread |
| 45 | `0xfffffff00996eb0c` | 0x26c | 1 | −1 | 0 | unread |
| 52 | `0xfffffff00996f1b8` | 0x190 | 2 | −1 | 0 | audited, §4 |
| 53 | `0xfffffff00996f348` | 0x190 | 2 | −1 | 0 | unread |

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
read so far. Remaining status: OPEN, but the shape is hardened, not promising.

---

## 6. What this changes in the fork's bookkeeping

* The standing statement "the kern-rw fork is closed at every **in-window**
  app-reachable surface" remains true. It never covered the **selector
  inventory** of `IOGPUDeviceUserClient`, because that inventory was
  undecodable with the 0x20/0x28 assumption. 77 seletors is a large surface to
  have been outside the ledger.
* The post-window audit is now: `0x8cb9948` CLOSED (prior), `0x8cb9948`'s
  neighbour `0x8d5bc2c` unread, **`0x998ee20` CLOSED (this document)**, AGXG14P
  `0x82014fc` CLOSED latent (prior, Do not reopen).
* Any future "no dispatch table found ⇒ selector surface is closed" claim in
  this repo is invalid until it is re-run at stride 0x18 with `--require-ref` off.

## 7. Named decisive tests

1. **Validator for the 0x18 table** [D]: `IOServiceOpen(AGXAcceleratorG14P, 1)`
   then `IOConnectCallMethod` selector `8` with
   `scalarInput = {0}`, `structIn = 0x58 zero bytes`, `structOut = 0x58+0x1000`.
   Expect a specific `kIOReturn` (not `kIOReturnUnsupported` 0xe00002e2), which
   proves selector 8 is real on the device and not a table coincidence.
2. **sel 8/64 length audit** [O next]: finish reading `0x998c910`'s 596
   instructions for any read of `structIn[+0x38]`-derived length without the
   `structInSize` comparison.
3. **sel 6/62, 25, 45, 53** [O next]: read each handler for its size handling;
   these are the remaining unbounded-struct entries.
4. **`0x8d5bc2c`** (M2Scaler, ratio 0.915, 4662 insns, added `b.hi`+`b.lo`,
   32 stores) remains the only unread high-confidence post-window candidate in an
   app-reachable kext.
