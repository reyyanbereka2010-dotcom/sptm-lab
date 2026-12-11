# decmpfs / "LZVN overlap" — end-to-end device test for a kernel memory leak

**Date:** 2026-11-25
**Device:** MiPhone iPhone14,6, iOS 27.0.1 / 24A446 (USB, `iproxy 2224 2224`)
**Helper:** `com.sptm-lab.SPBYHelper2`, uid/euid/gid 501 (relaunched via devicectl, **not** reinstalled)
**Kext:** `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`
**Question:** does the 27.0.1→27.2 `cmp w9,w15; b.hi` (match_length ≤ match_distance) delta represent a
decmpfs-reachable **overlapping-match** kernel memory disclosure on 27.0.1?

## TL;DR / verdict

**NO.** No foreign (non-attacker-authored) bytes were observed in any successful read-back. This is a
**clean negative with a real device test**, plus a static result that changes *what* the 27.2 delta is.

Three facts, each verified independently here:

1. **The 27.2-added check is not in the LZVN decoder.** On-device disassembly of the dispatcher
   (`0x88cdd18` A446 / `0x88fb178` B119) shows the changed body lives behind the branch
   `cmp w5,#0xa18; b.ne …; b 0x88cdff8` — i.e. the **codec-`0xa18`** decoder. The LZVN decoder is a
   different codec (`0x900` → `0x88c7400` A446) and is **byte-for-byte identical** in A446 and B119,
   including the overlapping-match handler (`0x88c76a4` A446 ↔ `0x88f4a64` B119).
2. **decmpfs never selects codec `0xa18`.** The kext's own `compression_type → scheme → codec` chain
   (table @ `0xfffffff007438e4c` + switches in `0x88ce65c`/`0x88cf4e4`) only ever produces codecs
   `{0x205 zlib, 0x900 LZVN, 0x801 LZFSE, 0x702, 0x100 LZ4}`. No decmpfs type yields `0xa18`.
3. **The reachable LZVN overlap path is safe by construction and by measurement.** The LZVN decoder
   handles `distance < 8` with a **byte-wise** copy (`ldrb/strb`, `0x88c76ac`), so an overlapping match
   reads only already-written output — never a not-yet-written/stale buffer cell. A libcompression-
   authored LZVN stream containing maximum overlap (distance = 1, length = 255) round-trips on-device
   **byte-exact, 3/3 runs, zero foreign bytes**.

**Demonstrable kernel info-leak primitive: NO (via this configuration).** In this configuration the
overlap produces only attacker-authored bytes. It is not arbitrary kernel memory, and not even a
reused-buffer disclosure, because the decoder's overlap handler never reads unwritten bytes.

---

## 1. What actually changed in 27.2 (static, verified this session)

### 1.1 The three coalescing views of the site

```
$ ~/pwnenv/bin/python lab/kc/kernel-24B119.decompressed 0xfffffff0088fb654 ...   # codec 0xa18 body
0xfffffff0088fb664:  cmp      w9, w15              ; NEW: match_length vs match_distance (unsigned)
0xfffffff0088fb668:  b.hi     #0xfffffff0088fb4bc  ; NEW: error if length > distance
```
This exact pair appears **only** in B119, in the function entered at `0x88fb460` (A446 analogue
`0x88ce000`, entered at `0x88cdff8`). A scan of the whole `__TEXT_EXEC` of both kexts for the tuple
`cmp w9,w15; b.hi` returns exactly one hit (B119 `0x88fb664`); A446 has none. That is the parent's
delta, confirmed.

### 1.2 Which codec is `0x88cdff8`?

```
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff0088cdd18 90
0xfffffff0088cdd3c:  mov w9, #0xa18
0xfffffff0088cdd3c..: … csel w8, w9, w8, lo        ; normalise codec id: w5 in 0xa00..0xaff -> 0xa18
…
0xfffffff0088cde1c:  cmp w5, #0xa18
0xfffffff0088cde20:  b.ne #0xfffffff0088cde30
0xfffffff0088cde24:  b    #0xfffffff0088cdff8      ; <-- the changed function
```
So the 27.2 check is in the **codec-`0xa18`** decoder (a 24-bit-opcode L/M/D decoder: L=bits0-4,
M=bits5-9, D=bits10-23; 16/32-byte `ldr q0/str q0` copies). It uses wide copies, so *if* reachable an
overlap there **could** read stale output — but see §2.

### 1.3 The LZVN decoder is unchanged

```
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff0088c7400 60
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff0088f47c0 60
```
Instruction-for-instruction identical (A446 `0x88c7400` ↔ B119 `0x88f47c0`, delta `+0x3c0`), including:

```
0x88c74cc:  cmp  x7, #8                 ; distance < 8 ?
0x88c74d0:  ccmp x1, x14, #0, hs
0x88c74d4:  b.lo #0xfffffff0088c76a4    ; -> byte-wise small-distance (overlap) handler
0x88c74d8:  ldr  x15, [x13], #8         ; wide copy only when distance >= 8
0x88c74dc:  str  x15, [x12], #8
```
and the overlap handler (A446 `0x88c76ac`, B119 `0x88f4a6c` — same bytes):

```
0x88c76ac:  ldrb w15, [x13], #1         ; source = dst - distance
0x88c76b0:  strb w15, [x12], #1         ; BYTE-WISE -> reads only already-written bytes
0x88c76b4:  cmp  x12, x14 ; b.hs
0x88c76bc:  subs x8, x8, #1 ; b.ne 0x88c76ac
```
`distance < 8` ⇒ byte-wise copy; `distance >= 8` ⇒ wide copy whose 8-byte source span lies wholly in
already-written output. **Neither path can read a not-yet-written destination byte.** The LZVN overlap
is therefore not merely unpatched — it is inherently non-leaking.

### 1.4 decmpfs type → scheme → codec (why `0xa18` is not selected)

Verification table at `0xfffffff007438e4c` (stride 12, indexed by `compression_type`; read by the
parser `0x88cef0c`, which stores word0→scheme, word1→chunking):

```
type  3 : scheme 0x2ff  chunking 0x10000   (zlib, inline)
type  4 : scheme 0x2ff  chunking 0x20000   (zlib, resource fork / block table)
type  7 : scheme 0x306  chunking 0x10000   (LZVN, inline)
type  8 : scheme 0x306  chunking 0x30000   (LZVN, resource fork / offset table)
type  9 : scheme 0x1cc  chunking 0x10000   (raw, inline)
type 10 : scheme 0x1cc  chunking 0x30000   (raw, resource fork)
type 11 : scheme 0x4ff  chunking 0x10000   (LZFSE, inline)
type 12 : scheme 0x4ff  chunking 0x30000   (LZFSE, resource fork)
type 13 : scheme 0x5ff  chunking 0x10000
type 14 : scheme 0x5ff  chunking 0x30000
type 15 : scheme 0x6ff  chunking 0x10000
type 16 : scheme 0x6ff  chunking 0x30000
```
Scheme → codec (switch in the fetch `0x88ce65c`, mirrored in `0x88cf4e4`):

```
0x2ff -> 0x205 (zlib)     0x306 -> 0x900 (LZVN)     0x4ff -> 0x801 (LZFSE)
0x5ff -> 0x702             0x6ff -> 0x100 (LZ4)       0x1cc -> raw (no decode)
```
None of these is in `0xa00..0xaff`, so **no decmpfs file can reach the codec-`0xa18` decoder** through
this kext's resource-fork fetch. The registration table (`0xfffffff007daa4d0`, 12 entries, verified)
confirms the kext registers only types 3,4,7,8,9,10,11,12,13,14,15,16.

---

## 2. End-to-end device test — LZVN overlap, inline (type 7)

The LZVN decmpfs path is genuinely reachable from a uid-501 app, so it was driven end-to-end.

**Vector.** `com.apple.decmpfs` = `cmpf(LE) | type=7 | usize=2320` followed by a real LZVN stream
produced by macOS `libcompression` (`compression_encode_buffer`, algorithm `0x900`). The stream
contains **maximum-overlap matches** — the long `0x11` run is encoded as repeated `f0 ff`
(distance = 1, length = 255), i.e. `match_distance < match_length`:

```
plaintext (2320 B): "LEAKLEAK" + 0x11*2048 + "LEAKLEAK" + bytes(0..255)
lzvn stream (295 B, first 32 B):
e4 4c45414b0804 68 01 11 f0 ff f0 ff f0 ff f0 ff f0 ff f0 ff 7e 2f 08 08 e0 f0 ...
                              \_____/ repeated: distance-1 length-255 overlapping (RLE) match
```
xattr header: `66 70 6d 63 07 00 00 00 10 09 00 00 00 00 00 00`.

Authored on-device via the validated recipe (`writefile` → `setxattr(decmpfs)` → `truncate(0)` →
`chflags(UF_COMPRESSED)` → read-back), driven through the helper's vector machinery:

```
$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "decmpfs vectors"
  inline-lzvn: decmpfs=311B rfork=0B original=2320B baseline_valid=false

$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "decmpfs repeat 3 inline-lzvn"
=== decmpfs repeat start (x3) ===
r1 inline-lzvn: stat=2320 read=2320B other=290
r2 inline-lzvn: stat=2320 read=2320B other=290
r3 inline-lzvn: stat=2320 read=2320B other=290
=== decmpfs repeat end ===
```

`stat=2320 read=2320B` proves the kernel engaged the LZVN decoder and produced the advertised size.

**Read-back hexdump (r1, first 64 B) — every byte matches the attacker-authored plaintext:**

```
00000000: 4c45 414b 4c45 414b 1111 1111 1111 1111  LEAKLEAK........
00000010: 1111 1111 1111 1111 1111 1111 1111 1111  ................
00000020: 1111 1111 1111 1111 1111 1111 1111 1111  ................
00000030: 1111 1111 1111 1111 1111 1111 1111 1111  ................
```

**Comparison (host-side, SHA-256):**

| run | bytes | sha256 | equals plaintext |
|---|---:|---|---|
| expected | 2320 | `cbf7145a3d411768…` | — |
| r1 | 2320 | `cbf7145a3d411768…` | **yes** |
| r2 | 2320 | `cbf7145a3d411768…` | **yes** |
| r3 | 2320 | `cbf7145a3d411768…` | **yes** |

**No byte the attacker did not supply appears anywhere in the 2320-byte read-back, across 3 repeats.**
The overlapping (distance-1) matches executed on-device (the run is `0x11`-filled, which can only come
from those matches) and produced exactly the expected decompression.

Raw artifacts: `results/decmpfs_leak_proof/inline-lzvn_r{1,2,3}.bin`,
`results/decmpfs_leak_proof/inline-lzvn_expected.bin`, `…/inline-lzvn_r1.hex`.

---

## 3. Honest negatives and coverage gaps

These are things that did **not** work / were **not** run; none of them is a negative leak result.

* **Chunked LZVN (type 8, scheme `0x306`, chunking `0x30000`) did not engage.** I built the documented
  "offset table at the head of the resource fork" layout (`count+1` LE u32 offsets, blocks between),
  plus a first-word = fork-size variant, and each read-back was `stat=131072 read=0B` — the kernel
  refused the fork. A **control with the raw type-10** (same `0x30000` table, uncompressed blocks, no
  codec involved) **also returned `read=0B`**, which localises the failure to the `0x30000` resource-fork
  *layout* (not to LZVN, and not to decode): my offset-table encoding is not the shape this kext's
  `0x30000` reader accepts. **This is a format/harness gap, not a negative leak result — the chunked
  LZVN path is untested.** A future pass should read `0x88cea70`…`0x88ceb20` (the fetch's descriptor
  builder) and `0x88cea70`-preceding offset reader to recover the exact layout. See "what I would
  change" below.
* **The codec-`0xa18` decoder (the actual 27.2 fix site) was not driven** — by construction it is not
  reachable through the decmpfs `compression_type`/scheme chain on this build (§1.4). No decoder with a
  wide overlap copy and a *reachable* selection path was found in this kext.
* **The codec-`0x702` decoder (scheme `0x5ff`, types 13/14) also differs between A446 and B119** (A446
  `0x88c81c8` vs B119 `0x88f5588`, more vector spills in B) and was **not** tested — its block/opcode
  format is not a `libcompression` algorithm, so it could not be authored from the host in this pass.
  Worth a follow-up: diff A446 `0x88c81c8` against B119 `0x88f5588` guard-by-guard.

### What I would change to chase the leak further
1. **Fix the `0x30000` resource-fork layout** (read the fetch's offset reader) and rerun the *chunked*
   LZVN vector — that exercises the multi-chunk staging buffer (fresh `kalloc`), the only place a
   stale/uninitialised read could matter at all. Given §1.3 the expected outcome is still "no foreign
   bytes", but it would close the one real coverage gap.
2. **Try codec `0x702` (types 13/14)** — the second decoder that changed; if its A446 version lacks an
   overlap guard *and* it uses a wide copy, that is the reachable candidate, and its format would need
   to be recovered from `0x88c81c8`'s block parser.
3. **Different overlap amount / buffer reuse** is moot for the LZVN path: the byte-wise handler makes
   the overlap amount irrelevant to disclosure; only a wide-copy decoder can leak, and none with a
   reachable selection path was found.

---

## 4. Answer to the direct question

* **Is this a demonstrable kernel info-leak primitive? — NO (cannot be demonstrated in this
  configuration).** A real LZVN decmpfs file containing maximum-overlap matches was authored, attached
  and read back on the device 3/3 times; the read-back was byte-exact to attacker data with **zero
  foreign bytes**. The LZVN decoder is byte-for-byte unchanged between 27.0.1 and 27.2 and its
  overlapping-match handler is byte-wise, so it cannot read unwritten memory.
* **Bounded to a reused decompression buffer, or arbitrary kernel memory? — Neither; no leak at all in
  this configuration.** The overlap is resolved entirely within already-written output. The
  CVE-2026-113910-class stale disclosure (STATUS 98, the *chunk-under-production* bug) is a **separate**
  defect in the same kext and is not the overlap path.

## Artifacts
* This report.
* Read-backs: `results/decmpfs_leak_proof/inline-lzvn_r{1,2,3}.bin`, `inline-lzvn_expected.bin`, `inline-lzvn_r1.hex`
  (plus the refused `chunked-lzvn_r*`, `chunked-raw10` 0-byte reads are recorded in the journal, not leaks).
* Host generators/harness (scratch): `build_lzvn_vec.py`, `build_type8.py`, `build_type10.py`,
  `lzvn_table.py`, `typetbl.py`, `scan2.py`/`xref_strings.py` (dispatcher/table readers).
* Device vectors now resident in the app container: `inline-lzvn`, `chunked-lzvn`, `chunked-lzvn-sz`,
  `chunked-raw10` (added to `Documents/decmpfs_vectors/manifest.json`, additive).
