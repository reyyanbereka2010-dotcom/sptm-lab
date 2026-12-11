# AppleFSCompressionTypeZlib / decmpfs LZVN — is the 27.0.1→27.2 delta a controllable kernel OOB write?

**Date:** 2026-11-25
**Builds:** A = iOS 27.0.1 / 24A446 (`lab/kc/kernel-24A446.decompressed`), B = iOS 27.2 / 24B119 (`lab/kc/kernel-24B119.decompressed`)
**Kext:** `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib` (`__TEXT_EXEC.__text`, A @ `0xfffffff0088c6e40`, B @ `0xfffffff0088f4200`)
**Tooling:** `~/pwnenv/bin/python lab/kc/dis_va.py` run from the repo root.

## TL;DR / verdict

The site is the **match-copy of a decmpfs LZVN decompressor** (not zlib/inflate — see the opcode
layout below). The value in `x15` (`= x13 >> 2`) is the LZ77 **match distance** read straight from
the compressed stream, a **14-bit non-negative field** — it can never be negative, so the "signed
`b.lt` is bypassable by a negative length" premise does not hold. What 27.2 (build B) actually adds is
the invariant **`match_distance >= match_length`** (i.e. *no overlapping matches*), in **both** the fast
and the slow copy path. Violating it does **not** write out of bounds: the destination store is bounded
in **both** builds by `remaining_output >= match_length + literal_length`. The only consequence of the
missing check in A is that the match copy reads bytes of the destination that have not yet been
written (in-bounds **uninitialised** destination bytes), i.e. a **stale-memory READ / info-disclosure**,
not an OOB write. **This is not a controlled kernel OOB write primitive.**

---

## 1. The two sites, disassembled on both builds (raw output)

```
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff0088ce1a0 40
# VA 0xfffffff0088ce1a0 -> fileoff 0x18ca1a0 in com.apple.AppleFSCompression.AppleFSCompressionTypeZlib/__TEXT_EXEC
0xfffffff0088ce1a0:  ubfx     x9, x10, #5, #5        ; x9 = w9 = opcode bits 5..9  (MATCH LENGTH)
0xfffffff0088ce1a4:  sub      x13, x8, x11          ; x13 = remaining output in block
0xfffffff0088ce1a8:  add      w14, w9, w12          ; w14 = matchlen + litlen
0xfffffff0088ce1ac:  cmp      x13, x14
0xfffffff0088ce1b0:  b.lt     #0xfffffff0088ce058   ; GUARD (both builds): remaining >= M+L
0xfffffff0088ce1b4:  add      x14, x2, #3           ; literals start at src+3 (3-byte opcode)
0xfffffff0088ce1b8:  sub      x13, x23, x14
0xfffffff0088ce1bc:  cmp      x13, x12
0xfffffff0088ce1c0:  b.lt     #0xfffffff0088ce058
0xfffffff0088ce1c4:  ldurh    w13, [x2, #1]         ; <-- x13 = 16-bit LE at src+1  (STREAM-DERIVED)
0xfffffff0088ce1c8:  mov      x16, x14
0xfffffff0088ce1cc:  mov      x15, x11
0xfffffff0088ce1d0:  cmp      w12, #0x10
0xfffffff0088ce1d4:  b.hs     #0xfffffff0088ce234
0xfffffff0088ce1d8:  tbnz     w10, #3, #0xfffffff0088ce248
0xfffffff0088ce1dc:  tbnz     w10, #2, #0xfffffff0088ce254
0xfffffff0088ce1e0:  tbnz     w10, #1, #0xfffffff0088ce260
0xfffffff0088ce1e4:  tbz      w10, #0, #0xfffffff0088ce1f0
0xfffffff0088ce1e8:  ldrb     w16, [x16]            ; literal copy tail (src -> dst)
0xfffffff0088ce1ec:  strb     w16, [x15]
0xfffffff0088ce1f0:  lsr      x15, x13, #2          ; <-- x15 = DISTANCE = (src[1]|src[2]<<8) >> 2
0xfffffff0088ce1f4:  add      x13, x11, x12         ; x13 = dst cursor + literal length
0xfffffff0088ce1f8:  add      x2,  x14, x12         ; advance stream past opcode+literals
0xfffffff0088ce1fc:  sub      x11, x13, x19         ; x11 = bytes produced so far (dst - dst_begin)
0xfffffff0088ce200:  cmp      x11, x15              ; A's ONLY distance guard
0xfffffff0088ce204:  b.lt     #0xfffffff0088ce058   ; produced >= distance  (SIGNED, but value is >=0)
```

```
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff0088fb600 60
# VA 0xfffffff0088fb600 -> fileoff 0x18f7600 in com.apple.AppleFSCompression.AppleFSCompressionTypeZlib/__TEXT_EXEC
0xfffffff0088fb600:  and      x12, x10, #0x1f
0xfffffff0088fb604:  ubfx     x9, x10, #5, #5       ; x9 = w9 = MATCH LENGTH (same field as A)
0xfffffff0088fb608:  sub      x13, x8, x11
0xfffffff0088fb60c:  add      w14, w9, w12
0xfffffff0088fb610:  cmp      x13, x14
0xfffffff0088fb614:  b.lt     #0xfffffff0088fb4b8   ; same M+L guard, present in B too
0xfffffff0088fb618:  add      x14, x2, #3
0xfffffff0088fb61c:  sub      x13, x23, x14
0xfffffff0088fb620:  cmp      x13, x12
0xfffffff0088fb624:  b.lt     #0xfffffff0088fb4b8
0xfffffff0088fb628:  ldurh    w13, [x2, #1]         ; x13 = 16-bit LE at src+1
0xfffffff0088fb62c:  mov      x16, x14
0xfffffff0088fb630:  mov      x15, x11
0xfffffff0088fb634:  cmp      w12, #0x10
0xfffffff0088fb638:  b.hs     #0xfffffff0088fb6a4
0xfffffff0088fb63c:  tbnz     w10, #3, #0xfffffff0088fb6b8
0xfffffff0088fb640:  tbnz     w10, #2, #0xfffffff0088fb6c4
0xfffffff0088fb644:  tbnz     w10, #1, #0xfffffff0088fb6d0
0xfffffff0088fb648:  tbz      w10, #0, #0xfffffff0088fb654
0xfffffff0088fb64c:  ldrb     w16, [x16]
0xfffffff0088fb650:  strb     w16, [x15]
0xfffffff0088fb654:  mov      x0, #0                ; NEW (hoisted error return value)
0xfffffff0088fb658:  lsr      x15, x13, #2          ; x15 = DISTANCE  (same value as A)
0xfffffff0088fb65c:  add      x13, x11, x12
0xfffffff0088fb660:  add      x2,  x14, x12
0xfffffff0088fb664:  cmp      w9, w15               ; <-- NEW: match_length <= distance (unsigned)
0xfffffff0088fb668:  b.hi     #0xfffffff0088fb4bc   ; <-- NEW: else error
0xfffffff0088fb66c:  sub      x11, x13, x19
0xfffffff0088fb670:  cmp      x11, x15
0xfffffff0088fb674:  b.lt     #0xfffffff0088fb4bc   ; existing distance guard, kept
```

The error target is the same `return 0` path in both builds:

```
$ ~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff0088fb4b8 8
0xfffffff0088fb4b8:  mov x0, #0
0xfffffff0088fb4bc:  ldp x29, x30, [sp, #0x50]      ; <- both new/existing branches land here
0xfffffff0088fb4c0:  ldp x20, x19, [sp, #0x40]
...
0xfffffff0088fb4d4:  retab
```

A full function-level diff (A `0x88ce000` ↔ B `0x88fb460`, 190 insns each) shows the **only
semantic additions in the whole function are those two instructions, mirrored once more in the fast
path** (`cmp w15, w10 / ccmp x11, x15, #8, hs`), everything else being register renames and
relocated branch targets.

## 2. Dataflow — where the value really comes from (Q1, Q2)

The routine signature is `(x0=dst, x1=dstlen, x2=src, x3=srclen)`; the prologue does
`ldr w25,[x2],#4` (declared output length), `cmp x1,x25; b.hs`. Then per-op:

* **literal length** `L = x12 = w10 & 0x1f` — opcode bits 0..4
* **match length**  `M = x9/w9 = (w10>>5) & 0x1f` — opcode bits 5..9
* **match distance** `D = x15 = (load2(&src[1])) >> 2` — opcode bits 10..23

Two independent confirmations that `x15` is the **distance**, not a length:

1. `ldurh w13,[x2,#1]; lsr x15,x13,#2` = `(src[1] | src[2]<<8) >> 2` — exactly the LZVN "medium
   distance" field `D = opc23 >> 2` of Apple's own `lzvn_decode_base.c` (`D = extract(opc23, 2, 14)`).
2. The fast path reads the **same** field with the same shift and then **subtracts it from the
   destination pointer** (`ubfx x13,x10,#0xa,#0xe` → `neg`/`add` → match source = `dst - D`). A
   distance is what is subtracted from `dst` to form the back-reference; a length is what advances
   the cursor. `x15` is subtracted, `w9` is added to the cursor.

So the value the task hoped was an attacker-negativisable "match-copy length" is actually the
**match distance**, a **14-bit (0..0x3FFF) zero-extended load** (`ldrh`/`ldurh`/`ubfx #10,#14` all
produce non-negative values). The signed `cmp x11,x15; b.lt` can therefore never be bypassed by a
sign trick — the compared value is provably in `[0, 0x3FFF]`. `w9` (B's new comparison operand) is the
**match length** set at `0x88ce1a0`/`0x88fb604` (`ubfx x9,x10,#5,#5`); it is **not** an output-space
bound. The output-space bound (`remaining_output >= M+L`) already exists in **both** builds.

**Q2 answer:** 27.2 added the invariant **`match_length <= match_distance`** (a no-overlap /
distance-vs-length invariant), *not* a new output-space bound. `w9` is the stream-derived match length.

## 3. Direction — read or write? (Q3)

The match copy is strictly `src -> dst` forward from the back-reference:

```
0xfffffff0088ce208:  neg      x12, x15
0xfffffff0088ce20c:  add      x11, x13, x12          ; x11 = dst - D  (source)
...
0xfffffff0088ce284:  ldr      q0, [x11], #0x10       ; load from source
0xfffffff0088ce288:  mov      x12, x13
0xfffffff0088ce28c:  str      q0, [x12], #0x10       ; store to dst
```

The single-byte tail `ldrb w16,[x16] / strb w16,[x15]` at the top of the loop is the **literal**
copy (x16 = `src+3`, x15 = dst cursor), not the match copy — the "byte-copy loop" the task quoted is
the literal tail, and `x15` is repurposed to the distance only *after* it.

Both are bounded:

* literal: `remaining_source >= L` and `remaining_output >= M+L` (present in A and B);
* match: store region is `[dst, dst+M)`, and `dst + M <= block_end <= dst_end` because of the same
  `remaining_output >= M+L` check; source region is `[dst-D, dst-D+M)`, and `dst-D >= dst_begin`
  because of `produced >= D` (present in A and B).

When the new `M <= D` invariant is violated (A only), the match copy's source window
`[dst-D, dst-D+M)` overlaps the destination and its tail `[dst, dst+M-D)` has **not yet been written
by this op** — so the wide `ldrb/ldr/ldp … strb/str/ldp` reads copy *uninitialised destination bytes*
into the output. That is an **in-bounds stale-memory READ (information disclosure)** — the same bug
class as CVE-2026-113910 — **not** an out-of-bounds write. No store in the function can leave
`[dst, dst_end)`: the `remaining_output >= M+L` guard is byte-identical in A and B, so a write
primitive is not created by the missing check.

**Destination buffer:** the decmpfs decompression output for one chunk — for the single-chunk path
the page-cache/output buffer handed in by the chunk scatterer, for the multi-chunk path the staging
buffer that is later scattered to the page cache.

## 4. Reachability and attacker-supplied bytes (Q4)

Reachability from a sandboxed uid-501 app is **device-confirmed** (quoted prior artefacts):

* STATUS.md item 98: *"Ran the lab's 8-config decmpfs chunk sweep in the app's own container … BUILD
  SUCCEEDED; selftest 14/14 … Every claim below is from the raw read-backs saved to
  `results/decmpfs_reads/` (pulled via readfile, base64)"* and *"This is a genuine, reportable kernel
  info-disclosure bug. It is read-only … no write, no control-flow hijack, and no uid change."*
* `results/g14_decmpfs_read_positive_2026-11-21.md`: *"This is a clean positive for a bounded
  kernel-memory disclosure through the chunked `com.apple.decmpfs` zlib path. It is not arbitrary
  kernel read, kernel write, kernel R/W, KASLR disclosure, or privilege escalation."* — helper
  confirmed at *"uid/euid/gid 501/501/501"*, commands `decmpfs repeat 3 chunked-produce0-one` and
  `decmpfs groom-ports 6`.

I re-ran the device today (helper relaunched via devicectl, no reinstall):

```
$ xcrun devicectl device process launch --device <DEVICE_UDID_14_6> com.sptm-lab.SPBYHelper2 -- -startHelper
Launched application with com.sptm-lab.SPBYHelper2 bundle identifier.

$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "id"
[spby] /bin/sh unavailable (posix_spawn EPERM) — built-in interpreter active
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)

$ ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "decmpfs"
=== decmpfs sweep start (2026-11-25 21:12:39 +0000) ===
loaded 8 vector(s) [O]
=== STEP-0 GATE ===
gate: setxattr ok, getxattr round-trip ok [O]
gate: PASSED — proceeding to sweep [O]
--- chunked-produce0-one:  [hostile]
  setxattr rfork(910B) -> ok [O]
  setxattr decmpfs(16B) -> ok [O]
  truncate(0) -> ok, chflags(UF_COMPRESSED) -> ok [O]
  stat size=131072 readback=131072B expected=131072B [O]
  ...
```

(`setxattr`/`getxattr`/`chflags(UF_COMPRESSED)` all succeed from the sandbox, and the kernel engaged
decompression of the app-crafted decmpfs xattr — `stat size=131072 readback=131072B`.)

**Can a uid-501 process supply the compressed bytes?** **Yes.** The decmpfs activation recipe is
`truncate(0)` + `setxattr("com.apple.decmpfs", <attacker bytes>)` + `chflags(UF_COMPRESSED)`; the
attacker writes the entire decmpfs resource stream (magic `"fpmc"` + attacker-chosen type/codec id +
attacker-authored compressed payload). The device test above set an app-authored `com.apple.decmpfs`
(and `com.apple.ResourceFork`) xattr and the kernel decompressed it. STATUS 109 further records that
*"the codec id is attacker-selectable from the decmpfs header"*, so the codec byte that selects the
LZVN decoder is app-controlled too. The kernel does **not** only decompress streams it produced; it
decompresses attacker-authored streams. (Note: the harness vectors are codec 3/4 = zlib/inline; the
LZVN codec of `0x88ce000` was not driven end-to-end on-device here, so the LZVN *codec id* wiring is
backed by disassembly + STATUS 109 rather than by my own crash test — stated as a coverage limit.)

## 5. Verdict on the six gates (Q5)

* **Gate 4 — bounds at use:** the destination bound (`remaining_output >= match_length+literal_length`)
  is recomputed at the copy and is present in **both** builds; it closes any OOB write. The new 27.2
  check is an *additional* `distance >= length` invariant, not a write bound.
* **Gate 6 — what the write stores:** there is no attacker-address / attacker-length store here. The
  stores write decompressed output into the caller's destination buffer, bounded as above.
* The "value that is negative-as-int and huge-as-unsigned" never exists: the compared field is a
  14-bit zero-extended stream load (`ldurh`/`ubfx`), i.e. in `[0, 0x3FFF]`.

**Verdict: the missing unsigned bound in 27.0.1 is NOT a controllable kernel OOB write primitive.**
It permits *overlapping* LZVN matches, whose only memory-safety effect is an **in-bounds read of
not-yet-written (uninitialised) destination bytes → an information-disclosure READ**, the same class
as CVE-2026-113910. It is reachable and the compressed bytes are attacker-supplied, but the primitive
is a **read**, not a write — so it is closed as an OOB-write/kernel-write primitive. (Verdict is a
firm negative on the write; the LZVN codec was not driven on-device, which is the one open coverage
gap, but it does not change the direction of the access.)

## Files / artefacts

* Report: this file.
* Helper probes: `.analysis/findcaller.py`, `.analysis/findptr.py` (caller/pointer scans).
* Prior evidence cited: `STATUS.md` items 98/99/105/109; `results/g14_decmpfs_read_positive_2026-11-21.md`;
  `results/kc_diff_applefscompressiontypezlib_24A446_24B119.txt`; `results/decmpfs_vectors/*/decmpfs.hex`.
* Note: prior STATUS 99/105 catalogued only the *chunk-scatter* "produced vs expected" check; they
  **missed** this second decoder-level delta (`distance >= length`) in `0x88ce000`/`0x88fb460`.
