# VM compressor (WKDM) sink adjudication — can the producer emit a dictionary byte-offset ≥ 0x4000?

Date: 2026-11-27
Target: iPhone14,6 (A15) iOS 27.0.1 build 24A446 (`lab/kc/kernel-24A446.decompressed`)
Cross-checked against 24B119 (`lab/kc/kernel-24B119.decompressed`)
Sink: `0xfffffff00a1f106c` `str w13, [x1, x6]` (16-bit unmasked offset), decoder fn `0xfffffff00a1f1000`,
mode-3 (`[0xfffffff00ad36000+0x3d4] == 3`) path of the kernel VM compressor.

**Verdict: invariant holds — not reachable from the producer.**
The offset field in a `0x4321` sparse stream is the producer's page-walk loop counter;
it cannot exceed `0x3FFC` (16 KB flavor) / `0xFFC` (4 KB flavor). Enforcement is a
page-size bound compare inside the record-emitting loop itself
(`0xfffffff00a1f1610: cmp x15, #4, lsl #12`). There is no mask and no assert; the
amount of data the consumer reads is also pinned to the producer's exact byte count.

## 0. Mechanism correction (important for how to think about this sink)

The finding `results/vmcomp_wkdm_offset_2026-11-27.md` described the field as a
"WKDM dictionary index (12 bits)". Disassembly shows the `0x4321` stream is not a
dictionary at all: it is a **sparse-page record list** —
`[0x4321][ (u32 value, u16 page-byte-offset) … ]`. The decompressor zeroes the
16 KB output page, then for each record stores `value` at `page + offset`. The
offset is a **page-relative byte offset**; the format simply uses 16-bit fields
(a 14-bit field would have sufficed). The 12-bit/16-slot dictionary idea belongs to
the *sibling* compact format in the same codec (stack dictionary of 16 entries,
hash table at `0xfffffff00700d760` whose 256 bytes are all `4·slot ∈ [0,0x3C]`;
slot bytes emitted as `slot ∈ [0,15]`). So the relevant invariant is not a mask on
an index but the **page-size bound on the offset counter**, proved below.

## 1. Encoder identification

Two codec pairs exist in `com.apple.kernel`, selected by the mode global
`[0xfffffff00ad36000+0x3d4]` (it is the `vm_compressor_codec` selector, set in
fn `0xfffffff00a2eed4c` from boot args; `-vm_compressor_wk` ⇒ 3,
`-vm_compressor_hybrid` ⇒ 2, default 2 — string VAs `0xfffffff00704e402` /
`0xfffffff00704e414`, store at `0xa2eee7c`):

- 16 KB pair (used when mode == 3): **encoder `0xfffffff00a1f12c0`**, decoder
  `0xfffffff00a1f1000` (the sink's function). Mode gate read at `0xa2e6ecc`
  (encode caller) and `0xa2e65e4` (decode caller).
- 4 KB pair: encoder `0xfffffff00a1f1940`, decoder `0xfffffff00a1f1680`.
  **Both have zero references in this build** (no B/BL caller, no
  `adrp+add` materialization, no fixup dword) — belts of evidence: they are dead
  in 24A446 as far as static analysis can see.

How found (all scripts are new, under `lab/kc/`; existing lab files untouched):

1. `wkdm_scan4321.py` — kernel-wide scan for `imm16 == 0x4321` (movz/movk) and
   aligned `0x00004321` literals. 19 hits in A446; after classification
   (`wkdm_classify4321.py`) only 4 are the vm-compressor stream header:
   `0xa1f101c` (decoder v1 magic check), `0xa1f169c` (decoder v2 magic check),
   `0xa1f15f8` (producer 1), `0xa1f1c78` (producer 2). All other hits are
   unrelated: `0x8765_4321` list-poison sentinels (BSD list macros in areas
   `0xa3e8xxx`), a ProResHW fill value, USB-CDC header builders, a FairPlay hash
   constant. Both producers found this way also match the finding's
   `0xa1f15fc`-region bytes in B119 (+0x40000).
2. `wkdm_find_records.py` — kernel-wide scan for the record shape
   `str wT,[xR],#4` immediately followed by `strh wS,[xR],#2` (encodings
   verified against the actual words: `0xb800442d`, `0x7800242f`). Exactly
   6 hits in A446 / B119: `0xa1f1624+0xa1f1638` (producer 1),
   `0xa1f1ca4+0xa1f1cb8` (producer 2), and two zero-fill pad loops
   (`0xa1f1410`, `0xa1f1a90`, `w15=0` padding). No other producer of this
   record shape exists in the kernel.
3. `wkdm_callers_all.py` (B/BL + adrp+add) and `wkdm_ptrscan.py`
   (dword low32 / qword refs): encoder `0xa1f12c0` ← BL from `0xa2e6ef4`
   (fn `0xa2e6ddc`, compress path) and `0xa2eebb4` (fn `0xa2ee90c`, codec
   dispatch); decoder `0xa1f1000` ← BL from `0xa2e6604` (fn `0xa2e61dc`) and
   `0xa2eecd4` (fn `0xa2eec18`). Nothing else references either.

## 2. The exact index (offset) generation path

16 KB flavor, fn `0xa1f12c0` (encoder). Main tag loop (pass 1 budget
`x6=0x1a0` words, retry pass `x6=0xe60` ⇒ exactly `0x1000` words = 16 KB page)
builds a 16-entry stack dictionary via hash table `0x700d760` and, at the
finalize block (`0xa1f1544`), picks the output format:

- compact form if `x13 < x24` (`0xa1f15e8-ec` → jump `0xa1f1394`);
- otherwise, if `x24 ≤ x26` (`0xa1f15f0-4`, `b.gt` bails when bigger) → sparse `0x4321`;
- else return −1 (`0xa1f14f0`).

`x24 = 4 + 6·(#nonzero words)` (`0xa1f15c4: madd x24, x13, x15, x14` with
`x13 = #nonzero`), i.e. the exact byte length of the sparse payload.

The sparse emitter is the tail block of the same function (finalize begins at
`0xa1f1544`; the record loop proper is at `0xa1f15f8`), reached when the size
comparison selects the `0x4321` format. `x22 = x0` = input page, set at
`0xa1f1328`. Verbatim disassembly (A446; byte-identical in B119 at +0x40000):

```
0xa1f15f8:  mov  w15, #0x4321
0xa1f15fc:  str  w15, [x1], #4          ; stream header
0xa1f1600:  mov  x15, #0
0xa1f1604:  ldr  x13, [x22, x15]        ; 8 bytes = 2 page words at offset x15
0xa1f1608:  cbnz x13, #0xa1f1620
0xa1f160c:  add  x15, x15, #8
0xa1f1610:  cmp  x15, #4, lsl #12       ; <-- LOOP BOUND: x15 != 0x4000  (16 KB)
0xa1f1614:  b.ne #0xa1f1604
0xa1f1618:  mov  x0, x24                ; return len = 4 + 6*N
0xa1f161c:  b    #0xa1f14d0
0xa1f1620:  cbz  w13, #0xa1f162c
0xa1f1624:  str  w13, [x1], #4          ; record value (low word)
0xa1f1628:  strh w15, [x1], #2          ; RECORD OFFSET == x15
0xa1f162c:  lsr  x13, x13, #0x20
0xa1f1630:  cbz  w13, #0xa1f160c
0xa1f1634:  add  x15, x15, #4
0xa1f1638:  str  w13, [x1], #4          ; record value (high word)
0xa1f163c:  strh w15, [x1], #2          ; RECORD OFFSET == x15
0xa1f1640:  add  x15, x15, #4
0xa1f1644:  b    #0xa1f1610
```

4 KB flavor, producer 2 at `0xa1f1c78` (fn `0xa1f1940`), structurally identical:

```
0xa1f1c78:  mov  w15, #0x4321
0xa1f1c7c:  str  w15, [x1], #4
0xa1f1c80:  mov  x15, #0
0xa1f1c84:  ldr  x13, [x22, x15]
0xa1f1c88:  cbnz x13, #0xa1f1ca0
0xa1f1c8c:  add  x15, x15, #8
0xa1f1c90:  cmp  x15, #1, lsl #12       ; <-- LOOP BOUND: x15 != 0x1000  (4 KB)
0xa1f1c94:  b.ne #0xa1f1c84
0xa1f1c98:  mov  x0, x24
0xa1f1c9c:  b    #0xa1f1b50
0xa1f1ca0:  cbz  w13, #0xa1f1cac
0xa1f1ca4:  str  w13, [x1], #4
0xa1f1ca8:  strh w15, [x1], #2          ; offset == x15
0xa1f1cac:  lsr  x13, x13, #0x20
0xa1f1cb0:  cbz  w13, #0xa1f1c8c
0xa1f1cb4:  add  x15, x15, #4
0xa1f1cb8:  str  w13, [x1], #4
0xa1f1cbc:  strh w15, [x1], #2          ; offset == x15
0xa1f1cc0:  add  x15, x15, #4
0xa1f1cc4:  b    #0xa1f1c90
```

The stored halfword is x15 — a pure loop counter over the input page. Nothing
derived from page *contents* (values are; offsets never are).

## 3. The invariant and the enforcing instruction

**Invariant:** every 16-bit offset written into a sparse stream is a multiple of 4
in `[0, 0x3FFC]` (16 KB flavor; `[0, 0xFFC]` for the 4 KB flavor). Hence it is
always `< 0x4000`; a consumer write at `[page + offset]` with a 16 KB page can
never leave the page.

Enforcement (16 KB flavor), and it is the *only* thing that needs to hold:

```
0xa1f1610:  cmp  x15, #4, lsl #12       ; compare loop counter against 0x4000
0xa1f1614:  b.ne 0xa1f1604
```

Proof, by induction on the loop structure: `x15` starts at 0 and is only ever
incremented by 8 (`0xa1f160c`) before re-testing at `0xa1f1610`, or by 4+4
(`0xa1f1634`,`0xa1f1640`) when both words of an 8-byte group are nonzero.
Therefore at every entry of `0xa1f1604` (the load site) `x15 ≡ 0 (mod 8)`, and
the loop only re-enters when `x15 != 0x4000`, so entries take values
`0, 8, …, 0x3FF8`. The two store sites write `x15` (≤ 0x3FF8) and `x15+4`
(≤ 0x3FFC); `x15 = 0x4000` exits via `0xa1f1618` before any further store.
Separately, the 8-byte loads at `0xa1f1604` stay inside the page for the same
reason (max load start 0x3FF8). The 4 KB flavor is identical with bound 0x1000
(multiples of 8 up to 0xFF8; stores ≤ 0xFFC).

There is no `and #0xfff`, no assert, and no panic on this path. The only panic
strings near this subsystem ("WKDMC(%p, %p) error…" at str `0xfffffff00704e42a`,
"Recursive WKDM workaround?" at str `0xfffffff00704e46c`) are referenced from
codec dispatch wrappers `0xfffffff00a2ee90c` / `0xfffffff00a2eec18`, not from the
sparse encode/decode loops — the sparse path has no detection, only the bound.

Corroborating pieces that close the loop end-to-end:

- **Length fits**: when sparse is selected, `x13 ≥ x24` (`0xa1f15e8`) expands to
  `1028 ≥ 2M + 4.17·N1 + 5.5·N3` (M = miss words, N1 = partial hits, N3 = full
  hits; x13 terms at `0xa1f15c8-0xa1f15e4`), so the record count
  N = M+N1+N3 ≤ ~514 and `4 + 6N ≤ 3088 < 0x4000`. So the caller's stored
  length (`and w8, w25, #0x3fff` at `0xa2e70b0`) is never truncated, and the
  decoder loop `add x12,x12,#6; cmp x12,x3; b.ne` (`0xa1f1070-78`) consumes
  exactly the emitted record bytes (x12 hits x3 = 4+6N exactly).
- **Buffer is the page**: decoder v1's sparse path zeroes exactly 0x4000 at x1
  (`mov x5,#0x4000` + dc-zva loop, `0xa1f1030-0xa1f1058`), and the caller builds
  x1 as a 16 KB page buffer (fill `0xa1f52ac` with `w1=0x4000` at `0xa2e65bc`;
  memcpy `0xaa84d30` with `w2=0x4000` at `0xa2e6584`; per-CPU scratch stride
  `<<14` at `0xa2e65d8`). So "offset < 0x4000" is exactly in-bounds.
- **Only these producers write records**: whole-kernel evidence above (2 magic
  writers, 4 record emitters, 6 shape-hits total). Only two loops in the entire
  kernel use the record halfword as an index (`wkdm_sinkscan.py`:
  `0xa1f1068` = the sink, and `0xa1f16e8` = the unreferenced 4 KB decoder).
- **Cross-build**: producer blocks + encoder finalize + sink loop are
  byte-identical in 24B119 (fileoffset delta +0x40000 for the `0xa1fxxxx`
  family; verified span `0xa1f15f8+0x50`, `0xa1f1c78+0x50`, `0xa1f1544+0xB0`).
  The only byte deltas anywhere in decoder v1/v2 bodies are four ADRP
  imm-fields from code relocation (same absolute table targets).
- **Mode is boot-arg gated**: mode 3 (this codec) requires `-vm_compressor_wk`
  (or `vm_compressor_codec=3` interplay); the stock default is mode 2 (hybrid),
  a different wrapper whose sparse emitter is not this one. Either way the
  bound above holds for mode 3.

## 4. Verdict

**Invariant holds — the sink is not reachable via any producer in 24A446 or
24B119.** The unchecked `ldrh`/`str [x1,x6]` is a latent robustness bug
(consumer trusts the producer's format), but the producer cannot emit
`offset ≥ 0x4000`; the enforcing instruction is
`0xfffffff00a1f1610: cmp x15, #4, lsl #12` (+ `b.ne` at `0xa1f1614`) — the
record loop's page-size bound — covering both store sites
(`0xa1f1628`, `0xa1f163c`). The 4 KB flavor is likewise bounded at
`0xa1f1c90: cmp x15, #1, lsl #12`, and its decoder is unreferenced.

This matches the original finding's operational conclusion ("not reachable from
an app") but for a stronger reason than "12-bit dictionary index": the offset
is a page-walk counter capped by an explicit 0x4000 compare, and the emitted
count is exactly what the consumer will re-read.

## 5. What would change this verdict

1. **A new/other producer of the record shape** whose offset is data-derived
   rather than the page-walk counter. Re-run `lab/kc/wkdm_find_records.py` +
   `wkdm_scan4321.py` on any new build; today the only real emitters are the two
   loops above (plus the two zero-fill pads, `w15=0`).
2. **A feeder of decoder v1 with attacker-controlled fragment bytes** — e.g.
   compressed pages re-read from storage an attacker can modify, or any new
   privileged path that hands hand-built buffers to `0xa1f1000`. The consumer
   performs no validation: offset `0x4000..0xFFFF` would be a 4-byte,
   attacker-valued write up to ~48 KB past the page; a length field not equal to
   `4+6N` makes the record loop mis-terminate (over-read / non-termination).
   Under the current design the only feeder is the in-memory compressor itself.
3. **Page-size pairing changes**: decoder v2 (`0xa1f1680`) zeroes only 0x1000 and
   its sink (`0xa1f16e8`) is identical in shape — if a future build wires the
   4 KB decoder to 16 KB-flavor streams (or feeds decoder v1 a sub-16 KB
   buffer), offset bounds would exceed the smaller buffer despite each side
   being individually consistent. Watch any new callers of `0xa1f1680`.
4. **Apple edits the loop bound** at `0xa1f1610` / `0xa1f1c90` (or the emitter
   block at `0xa1f15f8`/`0xa1f1c78`). Byte-diff those exact spans on new kernels;
   identical bytes across 24A446/24B119 today.

## Reproduction (all on `lab/kc/kernel-24A446.decompressed`, capstone 5.x, `~/pwnenv/bin/python`)

```
python lab/kc/wkdm_scan4321.py lab/kc/kernel-24A446.decompressed       # 19 sites, classify
python lab/kc/wkdm_classify4321.py a446                                 # consumer vs producer vs poison
python lab/kc/wkdm_find_records.py lab/kc/kernel-24A446.decompressed    # 6 record-shape hits
python lab/kc/wkdm_callers_all.py lab/kc/kernel-24A446.decompressed \
    0xfffffff00a1f1000 0xfffffff00a1f12c0 0xfffffff00a1f1680 0xfffffff00a1f1940
python lab/kc/wkdm_dump.py dis 0xfffffff00a1f15f8 60                    # the bounded producer loop
python lab/kc/wkdm_ptrscan.py cmp lab/kc/kernel-24A446.decompressed \
    lab/kc/kernel-24B119.decompressed 0x40000 \
    prod1_records 0xfffffff00a1f15f8 0x50 prod2_records 0xfffffff00a1f1c78 0x50
python lab/kc/wkdm_sinkscan.py lab/kc/kernel-24A446.decompressed       # record-apply loops + mode refs
```

Key VAs on one line: **producer-1** `0xa1f15f8` (`cmp x15,#4,lsl #12` @
`0xa1f1610`), **producer-2** `0xa1f1c78` (`cmp x15,#1,lsl #12` @ `0xa1f1c90`),
**sink** `0xa1f1068`/`0xa1f106c` (decoder `0xa1f1000`), callers
`0xa2e6604`/`0xa2eecd4` (decode) and `0xa2e6ef4`/`0xa2eebb4` (encode),
mode-global writer `0xa2eed4c`.
