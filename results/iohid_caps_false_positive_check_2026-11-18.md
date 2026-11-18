# IOHIDFamily caps-table OOB — false-positive check

**Lead #1 close-out.** Independent re-enumeration and provenance analysis of the
`×0x14` caps-table readers in `com.apple.iokit.IOHIDFamily`, to decide whether
the "unbounded descriptor index → OOB read" claim survives or is an artefact.

Host-only static work on three kernelcaches. No device run.

| tag | build | version |
|---|---|---|
| A | `kernel-24A446.decompressed` | 27.0.1 (device build) |
| B | `kernel-24B119.decompressed` | 27.2 |
| C | `kernel-24C5037i.decompressed` | 27.3 |

## Verdict

1. **The claim as stated is a false positive.** The index is not an
   attacker-chosen 32-bit descriptor value. It is a **monotonic caps-range
   watermark** written by exactly one instruction, in exactly one function, and
   it is always `≤` the caps count. The family-wide "arbitrary index" model is
   refuted [S].
2. **The site count was wrong: 8 readers, not 6.** Two sites were missed
   because the `mov w?, #0x14` constant is hoisted up to 16 instructions above
   the `smull`.
3. **Two of the eight are nevertheless defective in A** — the two fixed-offset
   `record[1]` readers. The defect is real, but its mechanism is *not* the one
   claimed: the hazard is an unchecked read of a record that may not exist, not
   a descriptor-chosen index. Both are closed in B and C [S].
4. **Two more are false positives at the mechanism level.** The loop readers
   consume `(start, len)` ranges that tile the caps array exactly; their B/C
   patch is hardening, not a fix for a reachable OOB.
5. **The remaining four were never vulnerable.** They bound `w2` against the
   record count before use — that bound predates the 27.2 patch wave. These are
   the four that are still "unguarded" by the caps-count test in B and C, which
   is why the 4/6 reading was backwards: the unpatched four are the safe four.
6. **Reachability is unchanged and still refuted for uid 501.** Descriptor
   input remains hardware/entitlement-gated (B1 verdict,
   `b1_hid_descriptor_container_verdict_2026-11-16.md`). No primitive gained.

## Corrected inventory — 8 sites, 1:1 across builds

| # | A (27.0.1) | B (27.2) | C (27.3) | shape | index source | A | B/C |
|---|---|---|---|---|---|---|---|
| 1 | `0x9a07178` | `0x9a43fe8` | `0x9b0be28` | `w2` index | caller arg | WRAP-ONLY | WRAP-ONLY |
| 2 | `0x9a07504` | `0x9a44374` | `0x9b0c1b4` | `w2` index | caller arg | WRAP-ONLY | WRAP-ONLY |
| 3 | `0x9a078ec` | `0x9a4475c` | `0x9b0c59c` | fixed `record[1]` | `records+0x30` | WRAP-ONLY | **BOUND** |
| 4 | `0x9a07b50` | `0x9a449d8` | `0x9b0c818` | fixed `record[1]` | `records+0x30` | WRAP-ONLY | **BOUND** |
| 5 | `0x9a0cc28` | `0x9a49ac8` | `0x9b118f4` | loop over records | `record+8` | WRAP-ONLY | **BOUND** |
| 6 | `0x9a0cd14` | `0x9a49bcc` | `0x9b119f8` | loop over records | `record+8` | WRAP-ONLY | **BOUND** |
| 7 | `0x9a14aa0` | `0x9a51970` | `0x9b1979c` | `w2` index | caller arg | WRAP-ONLY | WRAP-ONLY |
| 8 | `0x9a14e98` | `0x9a51d68` | `0x9b19b94` | `w2` index | caller arg | WRAP-ONLY | WRAP-ONLY |

`smull` sites: `A 0x9a07320/0x9a076b8/0x9a07940/0x9a07ba4/0x9a0ccc4/0x9a0cdb4/0x9a14c68/0x9a1506c`,
`B 0x9a44190/0x9a44528/0x9a447c4/0x9a44a40/0x9a49b70/0x9a49c78/0x9a51b38/0x9a51f3c`,
`C 0x9b0bfd0/0x9b0c368/0x9b0c604/0x9b0c880/0x9b1199c/0x9b11aa4/0x9b19964/0x9b19d68`.

A ninth `×0x14` multiply, `0x9a3c474` (`umull`, in the container allocator
`0x9a3c1b8`), is size arithmetic for the caps array itself — not a read of it.
Excluded from the reader inventory (it is the subject of §4).

Pairing is independent of address order: normalized-body similarity
(`lab/kc/iohid_pair_match_v2.py`) gives a unique 1:1 A↔B assignment, and the
B↔C assignment is 1.000 for all eight. Four pairs are byte-identical across
27.0.1→27.2 (rows 1, 2, 7, 8); the other four differ only at the guard.

## Why the earlier sweep reported 6

Three distinct defects in the prior detector, all quantified:

1. **Six-instruction constant window.** `0x9a0cc28`/`0x9a0cd14` load
   `mov w14, #0x14` sixteen instructions before the `smull`, in the loop
   preheader. A window keyed to the multiply misses them. This is the entire
   6→8 discrepancy; both sites exist in A, B and C.
2. **Function-level gate heuristic.** `lab/kc/iohid_caps_table_scan.py` accepted
   any `cmp` + `b.ge` anywhere in the function as a bound. In A this produced
   spurious BOUNDs for functions whose only `cmp` was the 32-bit wrap check or
   an unrelated loop test. Boundedness must be decided by the index's
   provenance, not by the presence of a compare.
3. **Operand parsing.** Splitting `op_str` on commas breaks
   `w9, [x20, #0x40]` into three pieces, so the count load is never seen; this
   made the *patched* B twins look unguarded on the first pass. Memory operands
   need bracket-aware splitting.

A fourth, smaller issue: the guard scan stopped at the first `b`/`ret`, which
cuts the hoisted compare in `0x9a449d8` (guard 0x30 bytes above the multiply).

## The writer — `record+8` is a watermark, not a descriptor index

Container layout, from the allocator `0x9a3c1b8` (A):

| off | contents | stride | count at |
|---|---|---|---|
| `+0x08` | Feature records | `0x28` | `+0x10` |
| `+0x18` | Input/Output/Collection records | `0x68` | `+0x20` |
| `+0x28` | element array | `0x10` | `+0x30` |
| `+0x38` | **usage caps** | `0x14` | `+0x40` |
| `+0x48` | array | `0x10` | `+0x50` |
| `+0x58` | array | `0x10` | `+0x60` |

Sub-arrays are packed in that order inside one `kalloc`-style block; the block
size is the sum of the terms at `0x9a3c45c-0x9a3c4a4`. Caps therefore sit
immediately before the `+0x48` array, and the Feature records sit two arrays
before the caps.

**Sole writer of the index field.** `0x9a17154` (A) / `0x9a54060` (B) /
`0x9b1bed0` (C), reached only from the main-item dispatcher `0x9a1b8f0` for
descriptor tag `0xa` (Feature):

```
ldr  w9,  [x1, #0x10]      ; records count
...  compute records_base + 0x28*count, poison-guarded
ldp  w11, w13, [x8, #0x4c] ; w13 = item+0x50  (previous watermark)
ldr  w14, [x1, #0x40]      ; caps count
sub  w15, w14, w13
stp  w13, w15, [x12, #8]   ; record+8 = watermark, record+0xc = span
str  w14, [x8, #0x50]      ; item+0x50 = new watermark
```

`item+0x50` has exactly one writer in the whole kext: that `str w14`. It is
zeroed at parser init (`_HIDOpenReportDescriptor 0x9a16f10`). It is *not*
written from descriptor data — the global-item handler fills `item+0x68`
(Usage Page) and `item+0x4c` (item payload), never `+0x50`.

**The caps count is append-only.** Writes in the parse region: init zero
`0x9a17070`, then three increments at `0x9a1b544`, `0x9a1b630`, `0x9a1b68c`, all
in the local-item handler `0x9a1b474` (Usage Min/Max, usage list, range). No
decrement or reset exists. (The `str wzr, [x9, #0x40]` in `0x9a1b948` is a field
of a `0x68`-stride record, not the container.)

**Input/Output records never reach these readers.** The dispatcher sends tag
`0xa` (Feature) to `0x9a17154`, and tags `8`/`9`/`0xb`/`0xc` to `0x9a1b948` /
`0x9a17230`, which append to the `+0x18` array (stride `0x68`). Their `+8` is
the descriptor **Usage Page**, copied via `stur q1, [x9, #8]` from `item+0x68`
— a different array entirely.

So for every record the caps readers see: `record+8 = count(caps)` at the
moment the *previous* Feature item was appended, i.e. the start of this item's
caps range, and `record+0xc = count − start` = the range length. Ranges tile
`[0, count)` with no gaps and no overlap.

## Class analysis

### Class 1 — `w2`-indexed (rows 1, 2, 7, 8): bounded before use

```
ldr  w8,  [x19, #0x10]     ; records count
cmp  w2,  w8
b.hs  bail                 ; unsigned index >= count
ldr  x8,  [x19, #8]
umull x9, w2, #0x28
```

The bound is on the *record* index and predates the patch wave; it is present in
A. Nothing to fix. These four are the ones still WRAP-ONLY in B and C, which is
correct: a second, redundant caps-count check would add nothing.

### Class 2 — loop readers (rows 5, 6): false positive

`0x9a0cc28`/`0x9a0cd14` iterate `i < count(records)` and read `record[i]+8` /
`+0xc`, then walk the caps range `[start, start+len)`. By §4, `start+len` equals
the caps count at append time, which is `≤` the current count. The range can be
empty (`len = 0`, when a Feature item has no preceding Usage items) but never
exceeds the array. No OOB in A [S].

B/C add `cmp w15, w11 ; b.ge` (`w11 = [container+0x40]`) inside the loop. Given
the tiling invariant this check can never fire; it is uniform hardening added in
the same commit as the real fix.

### Class 3 — fixed `record[1]` (rows 3, 4): the surviving defect

```
ldr  x8,  [x20, #8]        ; Feature records base
ldp  w9,  w8, [x8, #0x2c]  ; w9 = record[1]+4, w8 = record[1]+8  <- fixed offset
sxtw x8,  w8
smull x8, x8, #0x14
add  x8,  x8, #8
ldr  x10, [x20, #0x38]     ; caps base
...  poison-guarded add
ldr  w8,  [x11]            ; read caps[index]+8
stp  w8,  w9, [x19]        ; out[0] = that value, out[4] = record[1]+4
```

A has **no count check at all** between the record load and the read; the value
read is returned to the caller. Two ways the index escapes:

**(a) `index == count`.** A Feature item with no local Usage items yields
`start = count`, `len = 0`. The 4-byte read lands at
`caps_base + count*0x14 + 8`, i.e. 8 bytes into the `+0x48` array (stride
`0x10`, present whenever that array is populated), or 8 bytes past the block if
every later array is empty. Small, deterministic, intra-allocation in the
common case — this is exactly the boundary Apple's strict `index < count` guard
closes.

**(b) fewer than two Feature records.** `record[1]` is then not an initialised
record: with one Feature record the read at `records+0x2c/0x30` lands on the
first entry of the `+0x18` array (the array base is `records_base + 0x28*n`,
so for `n ≤ 1` it starts at exactly `records+0x28`). With zero Feature records
it lands there too. The 32-bit word at `+0x18` of an Input/Output/Collection
record is a descriptor-derived field, not a caps index, and is not compared
against the caps count in A. A 16-bit usage-class value gives
`0xffff × 0x14 + 8 = 1,310,708` bytes (`0x13fff4`, ≈1.31 MB) past the caps
base; a 4-byte item payload in that slot gives an index up to `2³²−1`. The
resulting word is copied into the caller's output struct, so this is a
disclosure shape, not only a fault shape [S].

B and C close both sub-cases with the same three instructions before the read:

```
ldr  w9,  [x20, #0x40]     ; caps count
cmp  w8,  w9
b.ge  bail                 ; index >= count -> 0xe00002bc-style error, zero out
```

## Patch status

| build | BOUND | WRAP-ONLY | reading |
|---|---:|---:|---|
| A 24A446 (27.0.1) | 0 | 8 | two real defects (§5 class 3), four pre-bounded, two false positives |
| B 24B119 (27.2) | 4 | 4 | both class-3 defects closed; the four WRAP-ONLY are the pre-bounded four |
| C 24C5037i (27.3) | 4 | 4 | identical to B for this family; no further change |

`24C5037i` is byte-identical to `24B119` for all eight functions (similarity
1.000, 256-instruction bodies), so 27.3 did not regress or extend the fix.

## Reachability — unchanged

The readers are reached through vtable dispatch from the HID event/query paths
(`0x9a59bcc → 0x9a59d88 → 0x9a07b50`, and `0x9a59d88 → 0x9a5a4c0 → 0x9a0cd14`);
`0x9a078ec` and `0x9a0cc28` have no direct `bl` caller and are dispatched
indirectly. Every path takes a `"hid "` container built by
`_HIDOpenReportDescriptor 0x9a16f10` from a **report descriptor**. Per the B1
closure, descriptor delivery is hardware- (accessory/Mikey) or
entitlement-gated; uid 501 cannot supply one. The corrected mechanism therefore
does not move the reachability verdict.

## Claim ledger

| claim | status |
|---|---|
| "descriptor-controlled 32-bit index → unbounded read" | **refuted** [S] — index is a watermark `≤` caps count |
| "6 caps-table sites" | **refuted** [O] — 8 in A, B and C |
| "4/6 still unguarded in 27.2, i.e. 4 open" | **refuted** [S] — the 4 unguarded are the 4 with a pre-existing `w2 < record_count` bound |
| "the 2 patched twins are the only fixed sites" | **refuted** [O] — 4 are patched; the loop readers were patched too |
| fixed `record[1]` readers read out of bounds in 27.0.1 | **confirmed** [S] — `index ≥ count` and `record_count < 2` both reach the unchecked read |
| the read is returned to the caller | **confirmed** [S] — `ldr w8,[x11]` → `stp w8,w9,[x19]` |
| reachable from uid 501 | **refuted** (unchanged, B1) |

## Validation

```
python3 lab/kc/iohid_caps_enum_v2.py lab/kc/kernel-24A446.decompressed
python3 lab/kc/iohid_caps_enum_v2.py lab/kc/kernel-24B119.decompressed
python3 lab/kc/iohid_caps_enum_v2.py /path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed
python3 lab/kc/iohid_pair_match_v2.py
```

- Enumerator: 9 `×0x14` multiply sites in 9 functions in each build; 8
  classified as readers, 1 (`0x9a3c474` / `0x9a790a4` / `0x9b40f44`) as the
  allocator's size arithmetic.
- Ground-truth positive: B `0x9a4475c` and `0x9a449d8` classify BOUND with the
  guard `cmp w8,w9 → b.ge` at `0x9a447b4` / `0x9a44a30`, matching the known
  27.2 fix.
- Ground-truth negative: A `0x9a078ec` classifies WRAP-ONLY (no count check),
  matching the pre-patch code.
- Pairing: unique 1:1 for all 8 A↔B pairs (best ratio ≥ 0.793, runner-up
  ≤ 0.691 on the ambiguous row); 1.000 for all 8 B↔C pairs.
- Layout and writer claims are read directly from
  `0x9a3c1b8` (allocation order), `0x9a17154` (record writer), `0x9a1b474`
  (count increments) and `0x9a17038` (dispatcher call order).

Not validated: whether a real descriptor with `<2` Feature items is accepted by
`_HIDOpenReportDescriptor` end to end, and whether the `+0x18` field read as the
index is 16- or 32-bit for a given descriptor shape. Both require descriptor
delivery, which is gated; neither changes the verdict.

## Errata issued

- `results/iohid_caps_siblings_272_repinned_2026-11-16.md` — denominator 6 → 8;
  A-side sites `0x9a14b00`/`0x9a14ef8` re-pinned to functions `0x9a14aa0` /
  `0x9a14e98` (site offsets `0x9a14c68` / `0x9a1506c`); the "4/6 still
  unguarded" framing corrected to "4/8 unguarded, all four already
  index-bounded".
- `results/iohid_caps_oob_exact_pair_2026-11-10.md` — fix described as
  count+null+zero corrected to `index < caps_count` bail; "arbitrary descriptor
  index" corrected to watermark provenance; boundary case identified as
  `index == count`.
