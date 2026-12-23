# corecrypto: short-input length underflow in six block routines (27.0.1 → 27.2)

**Scope.** Static comparison of `com.apple.kec.corecrypto` between the 27.0.1
device build (24A446) and 27.2 (24B119). Instruction-level, from the shipped
kernelcaches. **No device run, no exploit, no kernel R/W claimed.**

**Grades.** **[O]** observed in the binaries named here. **[I]** inferred.
**[?]** open.

---

## 1. The delta

iOS 27.2 adds the same two-instruction precondition to **six** sibling
functions in `com.apple.kec.corecrypto`:

```
cmp  x19, <block_size>      ; x19 = caller-supplied byte length
b.ls <early_return>         ; len <= block_size  ->  return 0, do nothing
```

The early-return target is `mov x19, #0 ; b <epilogue>` (B `0xfffffff00a1f2310`),
so the fixed behaviour is: **reject inputs whose length does not exceed one
block.**

| # | A (24A446) offset | A VA | B (24B119) offset | guarded in 27.2 |
|---|---|---|---|---|
| 1 | `+0x19cb0` | `0xfffffff00a16a7f0` | `+0x64658` | yes |
| 2 | `+0x19ff0` | `0xfffffff00a16ab30` | `+0x6485c` | yes |
| 3 | `+0x1a338` | `0xfffffff00a16ae78` | `+0x64ad4` | yes |
| 4 | `+0x1a610` | `0xfffffff00a16b150` | `+0x64cc0` | yes |
| 5 | `+0x2e180` | `0xfffffff00a17ecc0` | `+0x67780` | yes |
| 6 | `+0x5d41c` | `0xfffffff00a1adf5c` | `+0x6de14` | yes |

Coverage is **6/6**. Unlike the IOHID caps-table cluster
(`iohid_caps_siblings_272_repinned_2026-11-16.md`, 2/6 fixed, 4/6 left
wrap-only), Apple closed every sibling of this pattern.

## 2. What 27.0.1 does instead

All six share one shape. Walked on site 1 (`+0x19cb0`, 125 insns):

```
0xfffffff00a16a848   ldr  x23, [x21, #8]      ; x23 = block size (bs)
0xfffffff00a16a84c   sub  x8, x19, #1
0xfffffff00a16a850   udiv x8, x8, x23         ; x8 = (len-1)/bs
0xfffffff00a16a854   cmp  x8, #2
0xfffffff00a16a858   b.hs block_path         ; (len-1)/bs >= 2
0xfffffff00a16a85c   mov  x26, x19            ; small path: x26 = len
0xfffffff00a16a860   b    small
```

`(len-1)/bs >= 2` is the *only* gate. For `len` in `[1, 2*bs]` it falls to the
small path, which is reached with `x26 = len`. The small path then:

```
0xfffffff00a16a8c4   movi v0.2d, #0
0xfffffff00a16a8c8   stp  q0, q0, [sp, #0x10]   ; zero a 32-byte stack buffer
0xfffffff00a16a8cc   cmp  x26, x23, lsl #1
0xfffffff00a16a8d0   b.ne partial
...
0xfffffff00a16a900   add  x0, sp, #0x10
0xfffffff00a16a904   mov  x1, x25
0xfffffff00a16a908   mov  x2, x26
0xfffffff00a16a90c   mov  w3, #0x20
0xfffffff00a16a910   bl   __memcpy_chk            ; buf <- src, len, dstsz=32
0xfffffff00a16a928   sub  x27, x26, x23             ; x27 = len - bs   <-- wrap
0xfffffff00a16a92c   sub  x0, x23, x27              ; pad = 2*bs - len
0xfffffff00a16a944   bl   memset                  ; buf+len <- 0, pad
0xfffffff00a16a968   blraa <2-block op>             ; operate on the 32-byte buf
0xfffffff00a16a96c   add  x1, sp, #0x10
0xfffffff00a16a970   mov  x0, x20
0xfffffff00a16a974   mov  x2, x27                   ; <-- length is the wrapped value
0xfffffff00a16a978   bl   memmove                 ; dst <- buf, (len - bs)
0xfffffff00a16a990   mov  x1, x25
0xfffffff00a16a994   mov  x2, x23
0xfffffff00a16a998   bl   memmove                 ; dst+.. <- buf+bs, bs
```

The three calls are `__auth_stubs` entries; resolving their `__auth_got`
slots gives the real callees:

| stub | GOT slot | resolves to | identified by |
|---|---|---|---|
| `0xfffffff00a1bf820` | `0xfffffff0081092e8` | `0xfffffff00a377f24` | `cmp x3,x2 ; b.lo` then tail-call — `__memcpy_chk` (4th arg = dst size) |
| `0xfffffff00a1bf920` | `0xfffffff008109368` | `0xfffffff00aa84d30` (`__hib_text`) | `sub x3,x0,x1 ; cmp x3,x2` overlap test — `memmove` |

So the 32-byte stack buffer is *not* the thing being overflowed on the read
side — `__memcpy_chk` with `dstsz=0x20` bounds that copy. The unbounded value is
the length of the **`memmove` out of that buffer**, which is `x27`.

`x27 = len - bs` is unsigned 64-bit. When `len < bs` it wraps:

| len | `x27 = len - bs` | final `memmove` length |
|---:|---|---|
| 1 | `0xfffffffffffffff1` | 18,446,744,073,709,551,601 |
| 8 | `0xfffffffffffffff8` | 18,446,744,073,709,551,608 |
| 15 | `0xffffffffffffffff` | 18,446,744,073,709,551,615 |
| 16 | `0x0` | 0 (correct) |
| 31 | `0xf` | 15 (correct) |

So for any `len` in `[1, bs-1]` the routine issues a `memmove` whose length is
`2^64 - (bs - len)` — a near-2^64 copy out of a 32-byte stack buffer into the
caller's destination pointer (`x20`). The copy faults almost immediately (it
walks off the stack frame and then past `dst`), so the shape is a deterministic
kernel panic, not a controlled write.

**[O]** the arithmetic and the wrapped length are read directly off the
instruction stream; the table above is that arithmetic evaluated.

## 3. Why this is the bug the fix closes

The 27.2 precondition is exactly `len > bs`. Every input it rejects
(`len <= bs`) is an input for which 27.0.1 either:

* computes `x27 = 0` (`len == bs`) — harmless, but also pointless work, or
* wraps `x27` (`len < bs`) — the near-2^64 `memmove`.

The guard cannot be explained as a rewrite, a relocation, or a bit-index shift:
it is a new comparison against the block size, inserted before the length
arithmetic, in six functions, with an early-return that did not previously
exist. Contrast `com.apple.security.sandbox` `+0x19fd0`, where the sweep's
"added guards" are `tbz w8,#0x10` → `tbz w8,#0x11` — a flags-struct bit
renumbering, not a check.

**[I]** bug class: unsigned underflow in a length computation feeding a
`memmove`, i.e. short-input handling in a block-cipher helper. The 32-byte stack
buffer is sized for `bs == 16`; the code assumes a 16-byte block throughout
(`2*bs == 32 == buffer size`).

## 3a. Relationship to the already-localized 27.2 fixes

This is **not** one of the change sites already written up in this repo. The
two kernel-side changes the sweep also ranks highly are the mbuf checksum
walkers `m_adj_sum16` / `m_sum16` (`bsd/kern/uipc_mbuf2.c`), which
`results/m_adj_sum16_offset_bounds_recheck_2026-11-10.md` and
`results/cve_2026_84495_2026-11-10.md` §1.4 already attribute to
**CVE-2026-112476** (kernel OOB read). That cluster is a different bug class
(32-bit endpoint arithmetic in `off + len`) in a different component, and is
not re-claimed here.

`com.apple.kec.corecrypto` does not appear in the localized-CVE table of
`results/cve_hypothesis_status_2026-11-11.md`, and no file under `results/`
contains these six offsets or the `len <= blocksize` guard shape. Two readings
remain, and the static evidence does not choose between them:

* the fix corresponds to one of the still-unlocalized 27.2 kernel rows
  (112606, 65350, 112679, 112517, 112516, 112698, 112501, 112624), or
* it is an unlisted hardening change with no CVE.

**[?]** Attribution is open.

## 4. Reachability — not established

**[?]** No reference of any kind was found. Six independent scans over the
whole 24A446 fileset (every kext, every section) each return **zero** hits for
all six VAs:

| method | what it would catch | hits |
|---|---|---|
| `bl`/`b` immediate operand == VA | direct and tail calls | 0 |
| `bl`/`b` targeting any byte *inside* the six bodies | mid-function entry, shared tail | 0 (11 hits, all internal) |
| `adrp` + `add` | address-taken, local vtable build | 0 |
| `adrp` + `ldr`/`str` (page + disp, register-tracked) | loads/stores of a nearby pointer | 0 |
| chained-fixup qword rebases to VA | data pointer tables, `__auth_ptr` | 0 |
| 32-bit relative-offset table entries (`slot_va + i32 == VA`) | relative method/dispatch tables | 0 |
| 32-bit vmoffset entries (`VA - kernel_base`) | compact pointer tables | 0 |

The interior-branch scan is worth calling out because a mid-function entry would
have hidden from an entry-only check: decoding every `b`/`bl` in the image finds
11 branches whose target lies inside one of the six ranges, and all 11 are the
functions' own `b small` / `b partial` internal jumps.

The other scans are not silently broken either:

* the fixup scan finds 778 fixup references across **366 of corecrypto's 1816**
  functions;
* 5,894 `bl`s land inside corecrypto's text range;
* the ADRP scan, corrected for capstone's signed `adrp` immediate, resolves 17
  references to the first 400 corecrypto functions.

These six are simply not among the referenced ones. (An earlier run of the ADRP
scan compared capstone's negative immediate against positive VAs and reported a
false zero; the numbers above are from the masked rerun.)

That leaves multi-level indirection — a runtime base plus a constant offset, or
a dispatcher table whose base pointer is itself loaded from another structure —
which the scans above cannot see. The routines' own bodies call through
`ldr x9,[x8,#0x18]! ; blraa`, so indirect dispatch is certainly in use in this
module; recovering that chain needs a runtime trace or a vtable-root walk that
this pass did not do.

What that means for severity:

* The primitive is real and the fixed side proves Apple considered it
  reachable enough to patch six functions.
* Whether a *userspace* path can supply `len < block_size` is open. If it could
  be driven routinely, normal use would panic, so the trigger is presumably a
  specific caller contract that 27.2 now enforces at the callee.
* No kernel read/write, no control-flow primitive, and no exploit is claimed or
  implied. A wrapped `memmove` of this size is a panic-shaped primitive, not a
  controlled write.

## 5. Reproduction

```
cd lab/kc
../../venv/bin/python kext_guard_sweep.py --kext com.apple.kec.corecrypto
../../venv/bin/python kext_fn_diff.py com.apple.kec.corecrypto 0x19cb0 --raw
```

`kext_guard_sweep.py` ranks every kext by added guards; `kext_fn_diff.py` prints
one function from both images. Both expect `kernel-24A446.decompressed` and
`kernel-24B119.decompressed` in `lab/kc/`.

The original full 256-kext ranking is in `kext_guard_sweep_2026-11-27.{json,log}`
(`com.apple.kernel` 83 guard-fns / 474 guards, `AppleH11ANEInterface` 41/72,
`security.sandbox` 17/38, `apfs` 17/36, `RTBuddy` 16/29, `IOHIDFamily` 15/17,
`IOSkywalkFamily` 12/12, `IOUSBHostFamily` 11/26, `kec.corecrypto` 9/9).
The original run used a fixed ±12 length window.

The completed rerun is in
`kext_guard_sweep_2026-11-27_v2.{json,log}`. It processed all 256 entries with
the capped scaled window in `kext_guard_sweep.py` and produced no skip or error
line. Its larger pairing window records more candidate matches: `com.apple.kernel`
151/1440, `AppleH11ANEInterface` 59/196, `apfs` 27/124, and `RTBuddy` 21/43.
The `corecrypto` total remains 9/9. Of those nine rows, the six rows at the
offsets listed in section 1 retain the same added `cmp`/`b.ls` precondition.
The other three rows have lower similarity and do not change this finding. The
v2 output is a ranking artifact, not a vulnerability verdict.

Two caveats on reading that ranking:

* **`security.sandbox` is noise.** Its "added guards" at `+0x19fd0` are
  `tbz w8,#0x10` → `tbz w8,#0x11`, `#8` → `#9`, `#9` → `#0xa`, `#0xa` → `#0xb`:
  a flags-struct bit renumbering, not checks.
* **Low-similarity rows are mispairings.** Any row with `ratio < ~0.85` in
  `AppleH11ANEInterface` or `AppleAVE2` is a difflib mismatch between unrelated
  large functions, not a fix. Only the high-ratio rows are worth reading.
