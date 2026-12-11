# decmpfs / AppleFSCompressionTypeZlib — deep codec review of differing decoders (27.0.1 vs 27.2)

**Date:** 2026-11-25
**Builds:** A = iOS 27.0.1 / 24A446 (`lab/kc/kernel-24A446.decompressed`), B = iOS 27.2 / 24B119 (`lab/kc/kernel-24B119.decompressed`)
**Kext:** `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`
**Tooling:** `~/pwnenv/bin/python lab/kc/dis_va.py`, plus ad-hoc disassembly/diff scripts in `.analysis/` (run from repo root).

## 0. Summary / verdicts

| decoder | A VA | B VA | wide copy? | differs? | reachable from decmpfs? | verdict |
|---|---|---|---|---|---|---|
| codec **0x702** (scheme 0x5ff, **decmpfs type 13/14**) | `0xfffffff0088c81c8` | `0xfffffff0088f5588` | **yes** (st2/str d/str q/stp q, 64 B unrolled repeat) | **yes** (64 % of bytes) | **yes** — type 13 (0x0d) / 14 (0x0e) → scheme 0x5ff → codec 0x702 (table confirmed) | **closed** — the wide copy is bounded in BOTH builds by the unsigned chunk-end compare `cmp w11,w5; b.hi` (cursor+0x40 ≤ chunk_end) and the source bound `cmp x11,x26; b.hi`; the A↔B change is a SIMD/register rewrite + an `offset==0` edge case, not a missing output bound |
| codec **0xa18** (scheme family 0xa00) | `0xfffffff0088cdff8` | `0xfffffff0088fb458` | yes | yes (88 % of bytes) | **no** — no decmpfs type in the table maps to it | **closed** — the added `cmp w9,w15; b.hi` is `match_length ≤ match_distance` (no-overlap); the effect is an in-bounds stale READ, and the codec is unreachable via decmpfs anyway |
| codec **0x900 LZVN** (scheme 0x306, **decmpfs type 7/8**) | `0xfffffff0088c7400` | `0xfffffff0088f47c0` | yes | **no** — byte-identical (0/700 byte window) | yes (type 7/8) | not a change (known-good reference) |

**Bottom line:** of the two decoders that actually differ between the builds, neither adds an out-of-bounds store/load that an attacker-authored decmpfs stream can reach. The codec-0x702 decoder does bulk/wide copies, but its copy length is bounded by an **unsigned** compare against the chunk end in **both** builds — so the "wide copy with an unbounded length in 27.0.1" hypothesis is **false** for 0x702. The codec-0xa18 difference is a read-side no-overlap check on a codec the decmpfs type table never selects.

---

## 1. Reachability: the decmpfs type → scheme → codec chain (confirmed by disassembly + table)

The xattr header parser (`bti c` entry `0xfffffff0088cef0c`, A) reads `compression_type` and indexes a
12-byte-entry table at `0xfffffff007438e4c`:

```
0xfffffff0088cef2c:  ldr   x8, [x1, #0x10]
0xfffffff0088cef30:  ldr   w8, [x8, #8]           ; w8 = decmpfs compression_type
0xfffffff0088cef34:  sub   w9, w8, #0x11
0xfffffff0088cef38:  cmn   w9, #0x11              ; bounds-check type
0xfffffff0088cef3c:  b.hi  #0xfffffff0088cef60   ; reject
...
0xfffffff0088cef60:  add   x9, x8, x8, lsl #1     ; 3*type
0xfffffff0088cef64:  adrp  x10, #0xfffffff007438000
0xfffffff0088cef68:  add   x10, x10, #0xe4c       ; table = 0xfffffff007438e4c
0xfffffff0088cef6c:  lsl   x11, x9, #2            ; 12*type
0xfffffff0088cef74:  add   x9, x10, w11, sxtw
0xfffffff0088cef84:  ldr   w10, [x9]              ; entry.scheme
0xfffffff0088cefb8:  ...
0xfffffff0088cefc0:  ldr   d0, [x9]
0xfffffff0088cefc4:  str   d0, [x19, #8]          ; struct+8 = scheme (read by the switch as w23)
```

The dispatch switch (`0xfffffff0088ce65c`, A) then maps scheme→codec:

```
0xfffffff0088ce76c:  cmp   w23, #0x5ff
0xfffffff0088ce770:  b.eq  #0xfffffff0088ce7d4
0xfffffff0088ce7d4:  mov   w0, #0x702            ; scheme 0x5ff -> codec 0x702
0xfffffff0088ce72c:  mov   w0, #0x900            ; scheme 0x306 -> codec 0x900 (LZVN)
```

Reading the table at `0xfffffff007438e4c` (A build dump below; the type→scheme map is a fixed decmpfs ABI
and B's parser indexes the equivalently-shifted copy — this pass dumped the A table directly) gives:

```
type 0x03: scheme=0x2ff     type 0x0b: scheme=0x4ff     type 0x0f: scheme=0x6ff
type 0x04: scheme=0x2ff     type 0x0c: scheme=0x4ff     type 0x10: scheme=0x6ff
type 0x07: scheme=0x306     type 0x0d: scheme=0x5ff   <-- decmpfs type 13 -> 0x5ff -> codec 0x702
type 0x08: scheme=0x306     type 0x0e: scheme=0x5ff   <-- decmpfs type 14 -> 0x5ff -> codec 0x702
type 0x09: scheme=0x1cc     type 0x0f: scheme=0x6ff
type 0x0a: scheme=0x1cc     type 0x10: scheme=0x6ff
```

**So decmpfs type 13 (0x0d) and type 14 (0x0e) select scheme 0x5ff → codec 0x702 — the decoder analysed
below.** The recipe that is proven reachable (a uid-501 app authors `com.apple.decmpfs` bytes with
`truncate(0)` + `setxattr` + `chflags(UF_COMPRESSED)`, device-confirmed in prior runs) therefore reaches
the codec-0x702 decoder, because the type value is carried in the app-authored xattr header.

---

## 2. Codec 0x702 decoder — full analysis (A 0xfffffff0088c81c8 / B 0xfffffff0088f5588)

Function extent: A ends at `0x…88c8ad0` (578 insns), B ends at `0x…88f5f24` (615 insns). Signature is
`(x0=dst, x1=arg1, x2=src, x3=srclen, x4=…)`; it validates a 2-bit mode field at `src[3]` then decodes a
mixed literal/match stream. It is a heavily SIMD-vectorized decoder using `tbl`-based byte-substitution
tables and `st2 {v1.16b,v2.16b}` nibble unpacking (i.e. a table/Huffman-style decoder, not byte-wise).

### 2.1 Copy operations present (Q1 — bulk/wide? YES)

Both builds contain genuine wide/bulk moves:

* `st2 {v1.16b, v2.16b}, [x11]` — 32-byte store (A `0x88c8534`, `0x88c85c8`; B `0x88f5904`, `0x88f59a8`).
* `str d7, [x15]` / `[x15,#8] … [x15,#0x38]` — eight 8-byte stores = a 64-byte block write (A `0x88c87e0`–; B `0x88f5c18`–).
* `stp q3,q2,[x12,#0x20]` / `stp q1,q0,[x12]` — 64-byte store pair (A `0x88c8930`; B `0x88f5d60`).
* `ldr d0,[x13,x12] / str d0,[x13]` × 8 — an unrolled 64-byte back-reference "repeat" copy (A `0x88c8950`–`0x88c89b0`; B `0x88f5d90`–`0x88f5de8`).

So a byte-wise-exclusivity argument does **not** apply: this decoder does wide copies and *could* read
not-yet-written output.

### 2.2 Bounds on the wide copies (Q2)

**Destination bound (present, UNSIGNED, in BOTH builds).** The 64-byte block write is gated by:

```
A 0xfffffff0088c8680:  add  w11, w27, #0x40        ; w11 = cursor + 0x40
A 0xfffffff0088c8684:  mov  w10, #8
A 0xfffffff0088c8688:  cmp  w11, w5
A 0xfffffff0088c868c:  b.hi #0xfffffff0088c89b4    ; if cursor+0x40 > chunk_end -> bail
A 0xfffffff0088c8690:  cmp  w15, #0x3f
A 0xfffffff0088c8694:  b.lo #0xfffffff0088c89b4
...
A 0xfffffff0088c88f8:  cmp  w12, w5                ; w12 = w27+0x80
A 0xfffffff0088c88fc:  b.hi #0xfffffff0088c89b8
A 0xfffffff0088c8900:  cmp  x11, x26               ; source bound (src_end)
A 0xfffffff0088c8904:  b.hi #0xfffffff0088c89b8
A 0xfffffff0088c8908:  add  x12, x25, #0x30
A 0xfffffff0088c890c:  cmp  x12, x26
A 0xfffffff0088c8910:  b.hi #0xfffffff0088c89b8
```

with `w5 = min(header_field + cursor, total_out)` computed as:

```
A 0xfffffff0088c8308:  add   w6, w11, w27
A 0xfffffff0088c830c:  ldr   w26, [sp, #0xac]
A 0xfffffff0088c8310:  cmp   w6, w26
A 0xfffffff0088c8314:  csel  w5, w6, w26, lo       ; w5 = min(w6, total)
```

The corresponding guard in B is **present and equivalent**:

```
B 0xfffffff0088f5a80:  add  w11, w27, #0x40
B 0xfffffff0088f5a88:  cmp  w11, w28
B 0xfffffff0088f5a8c:  b.hi #0xfffffff0088f5df8
B 0xfffffff0088f5d28:  cmp  w12, w28
B 0xfffffff0088f5d2c:  b.hi #0xfffffff0088f5e00
B 0xfffffff0088f5d30:  cmp  x11, x26
B 0xfffffff0088f5d34:  b.hi #0xfffffff0088f5e00
B 0xfffffff0088f5d38:  add  x12, x25, #0x30
B 0xfffffff0088f5d3c:  cmp  x12, x26
B 0xfffffff0088f5d40:  b.hi #0xfffffff0088f5e00
```

`w28` in B is the same `min(field+cursor, total)` value (B computes it at `0x88f56dc`–`0x88f56e8` via
`sub w7,w26,w27; cmp w6,w7; csel w28,w26,w11,hi`). **This is an unsigned (`b.hi`) compare against the
chunk end — not a signed compare and not "nothing".** The output bound therefore exists in A *and* B.

**Back-reference source bound (present in BOTH builds).** The 64-byte unrolled repeat copy is gated:

```
A 0xfffffff0088c8940:  cmp  w27, w10               ; cursor vs distance
A 0xfffffff0088c8944:  b.lo #0xfffffff0088c86ac     ; cursor < distance -> slow path (no dst read)
B 0xfffffff0088f5d70:  mov  w13, w27
B 0xfffffff0088f5d74:  sub  x15, x13, #8
B 0xfffffff0088f5d78:  sub  w16, w10, #8
B 0xfffffff0088f5d7c:  cmp  x15, x16
B 0xfffffff0088f5d80:  b.lt #0x88f5ab4              ; (cursor-8) < (distance-8) -> slow path
```

The conditions are the same predicate (`cursor ≥ distance`), so the back-reference never reads before
`dst`.

### 2.3 What actually changes A→B in the 0x702 decoder

A mnemonic-shape diff of the two functions (`.analysis/normdiff.py`, `SequenceMatcher` ratio 0.838) shows
the differences are: register renaming (caller-saved shuffling), extra vector constants hoisted in B
(`v27..v31`), stack-slot addressing changed from `[sp,#N]` to `[x29,#-N]` (`str`→`stur`, `ldr`→`ldur`),
and one genuine control-flow predicate change in the tail **byte-wise** literal/match selector loop:

```
A 0xfffffff0088c89f8:  subs w12, w27, w10
A 0xfffffff0088c89fc:  b.hs #0xfffffff0088c8a0c     ; proceed if cursor >= offset
B 0xfffffff0088f5e40:  sub  w12, w10, #1
B 0xfffffff0088f5e44:  cmp  w12, w27
B 0xfffffff0088f5e48:  b.lo #0xfffffff0088f5e58     ; proceed if offset-1 < cursor  (== cursor >= offset)
```

These are the same predicate for `offset ≥ 1`; they differ only at `offset == 0` (A takes the fast path,
B falls to the `0xff` flag check). At `offset == 0` the fast path is a *self-copy* (`x12 = -0 = 0`:
`ldr d0,[x13]; str d0,[x13]` — same address, in-bounds), so the edge case is benign.

**No new output-space bound is added by B in this decoder.** The only bounds that matter (chunk-end
destination bound, source bound, `cursor ≥ distance`) are all present in A.

### 2.4 Verdict — codec 0x702 (Q4)

Reachable (type 13/14), does wide copies, but the wide-copy length is **bounded in A** by an unsigned
compare against the chunk end. There is no OOB **write** and no OOB **read** created by the A↔B change:
the change is a refactor/6-% edge-case, not a missing bound. **Verdict: closed — no new primitive.**
(Destination buffer is the per-chunk decmpfs output buffer: the page-cache output for the single-chunk
path, or the staging buffer that is later scattered to the page cache.)

---

## 3. Codec 0xa18 decoder (A 0xfffffff0088cdff8 / B 0xfffffff0088fb458) — the previously-found site

This is the decoder the prior pass flagged. It is the codec-0xa18 family (canonicalised by the second
codec-id normaliser `0xfffffff0088cdd18` via `eor w9,w8,#0xa00; … csel … 0xa18`). The A↔B delta is the
added match-copy invariant:

```
B 0xfffffff0088fb664:  cmp  w9, w15
B 0xfffffff0088fb668:  b.hi #0xfffffff0088fb4bc     ; NEW: match_length <= match_distance (unsigned)
```

`w9` = match length (`ubfx x9,x10,#5,#5`), `w15` = match distance (14-bit zero-extended stream field).
The destination bound (`remaining_output ≥ length+literal`) is byte-identical in both builds. Violating
the new invariant in A only makes the match copy read not-yet-written, still in-bounds, destination
bytes → an **in-bounds stale-memory READ**, not an OOB write.

**Reachability: NO.** No entry in the decmpfs type→scheme table (§1) maps to scheme family 0xa00; the
0x5ff/0x306/0x2ff/0x1cc/0x4ff/0x6ff schemes are the only ones reachable from an app-authored decmpfs
header, so codec 0xa18 is not selected by the decmpfs chain. **Verdict: closed on two independent gates —
not the right direction (read) and not reachable (no decmpfs type selects it).**

---

## 4. LZVN codec 0x900 (A 0xfffffff0088c7400 / B 0xfffffff0088f47c0)

Byte-identical between the builds (window compare: **0/700 bytes differ**). Used as the known-good
reference. Selected by decmpfs type 7/8 (scheme 0x306) → reachable, but unchanged. **Not a diff.**

---

## 5. Every other differing function in the kext, ranked by OOB-store/load potential

Enumerated by `bti c` boundaries over the kext's own `__TEXT_EXEC` (A va `0x…088c6e40` sz 0x8e88, 59
funcs; B va `0x…088f4200` sz 0x8f38, 58 funcs) and byte-compared function-by-function
(`.analysis/enumkext.py`). Functions that differ **and** contain wide stores (`st2/stp q/str q/str d`),
ranked by the size of their vectorized copy surface:

| rank | A VA | B VA | A sz | wide moves (A/B) | note |
|---|---|---|---|---|---|
| 1 | `0xfffffff0088c81c8` | `0xfffffff0088f5588` | 578 | 80 / 83 | **codec 0x702 decoder** — analysed above → closed (bounded) |
| 2 | `0xfffffff0088caf74` | `0xfffffff0088f8420` | 861 | 17 / 17 | large differing vectorized fn in the codec-dispatch cluster; contains wide stores. **cannot-determine** (bounds not analysed this pass) |
| 3 | `0xfffffff0088cdff8` | `0xfffffff0088fb458` | 191 | 11 / 11 | **codec 0xa18 decoder** — analysed above → closed |
| 4 | `0xfffffff0088cd658` | `0xfffffff0088fab50` | 383 | 30 / 31 | differing, wide stores; in codec cluster. **cannot-determine** |
| 5 | `0xfffffff0088cc118` | `0xfffffff0088f9604` | 1360 | 9 / 9 | differing; **cannot-determine** |
| 6 | `0xfffffff0088ca0cc` | `0xfffffff0088f7520` | 300 | 7 / 7 | differing (big rewrite); **cannot-determine** |
| 7 | `0xfffffff0088c6e88` | `0xfffffff0088f4248` | 561 | 3 / 3 | contains the byte-identical LZVN sub-region; differs elsewhere; **cannot-determine** |
| 8 | `0xfffffff0088ce65c` | `0xfffffff0088fbacc` | 296 | 2 / 13 | the **scheme→codec dispatch switch** itself (grew a lot in B); not a data-copy decoder |

All other differing functions in the kext contain **no** wide (8/16-byte) moves (byte-wise or scalar
only) and therefore cannot read unwritten output; they are not OOB-store/load candidates.

**Ranking caveat:** ranks 2/4–7 are differing functions in the codec cluster with wide stores, but their
copy-length bounds were not disassembled to the same depth in this pass. They are listed for the next
pass, not asserted as primitives.

---

## 6. Honest negative / coverage limits

* The decmpfs type→scheme→codec mapping and the codec-0x702 reachability are **confirmed by disassembly +
  table dump**, not inherited.
* The codec-0x702 **missing-bound hypothesis is refuted**: the destination bound exists, is unsigned, and
  is the same predicate in both builds.
* Not done this pass: full bound-level analysis of the other differing wide-copy functions (§5 ranks
  2/4–7); a device end-to-end run of the codec-0x702 path (the harness vectors exercise zlib codecs 3/4,
  not 0x5ff/0x702); decoding the chained-fixup table that holds the codec decode-function pointers (no
  direct `b/bl` and no plain absolute pointer to `0x88c81c8` was found).

## Files / artefacts

* This report.
* `.analysis/A_702.txt`, `.analysis/B_702.txt` — full disassembly of the codec-0x702 decoder, both builds.
* `.analysis/normdiff.py` — normalized A↔B function diff.
* `.analysis/enumkext.py` — per-function kext enumeration + wide-move census + byte compare.
* `.analysis/wincompare.py` — byte-window comparison of the named decoders.
* `.analysis/kextsegs.py` — kext segment/VA table.
