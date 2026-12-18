<!--
[INPUT]: the two iPhone17,5 CoreTrust kext images extracted from the 27.0.1
         (24A446, target) and 27.2.1 (24B156, fix oracle) kernelcaches
         (`.analysis/27.2.1_24B156/kexts_a446|kexts/com.apple.kext.CoreTrust`),
         the two kernelcaches under `lab/kc/`, the pre-existing CoreTrust diff
         artifact `.analysis/27.2.1_24B156/diff/a446_to_b156/.../CoreTrust.md`,
         and `root16e/findings/data/guarddiff_CoreTrust_24A446_24B156.json`.
[OUTPUT]: the complete, instruction-level CoreTrust delta 24A446 -> 24B156:
           THREE changed functions (a size-neutral one-instruction immediate
           change that a symbol/size differ cannot see, plus the two that move
           __text size), the data-flow that ties the two size-changing changes
           to one "<= 16 records" invariant, and the verdict that the pre-fix
           state is a loose bound / uncapped walk / looser threshold, not a
           memory corruption primitive. Section 1a carries the INDEPENDENT
           enumeration that falsified the earlier "exactly two functions"
           claim (see `results/coretrust_full_enum_24A446_24B156_2026-12-11.md`).
[POS]: re-confirmation of the 2026-11-09 CoreTrust conclusion
       (`results/coretrust_amfi_misagent_hunt_2026-11-09.md`) against the
       device's own build axis (24A446), closing the patch-diff axis for
       `root16e/leads.md`. Host-only static; claims no primitive.
-->

# CoreTrust patch-diff, target 24A446 -> 24B156 (re-confirmation, 2026-12-11)

Target bay: iPhone 16e `iPhone17,5`, t8140, arm64e. Device build **24A446**
(iOS 27.0.1); fix oracle **24B156** (27.2.1). All facts below are static
properties of the named images; no device command was run.

## 1. The whole delta is three functions [O]

`diff/a446_to_b156/.../com.apple.kext.CoreTrust.md` reports CoreTrust version
`207.0.5.0.0 -> 207.40.4.0.0` and exactly two *size-changing* procedures:

| # | 24A446 (kext VA) | 24B156 (kext VA) | bytes A->B |
|---|---|---|---|
| fn1 | `0xfffffff0094ee77c` | `0xfffffff009528a9c` | 204 -> 208 |
| fn2 | `0xfffffff0094f0ae8` | `0xfffffff00952ae0c` | 492 -> 504 |

A symbol/size differ reports only those two because they are the only bodies
whose size moves. There is a **third** changed function that is size-neutral,
recovered by independent function-boundary enumeration (section 1a).

`__TEXT.__const` grows `0x8f08 -> 0x8f18` = `+0x10`, as **two** insertions (not
one 16-byte entry): a 9-byte OID `2a864886f763640807`
(`1.2.840.113635.100.8.7`) at `__const+0x7e85` and 7 bytes of `00` at
`__const+0x7f2c`. `__text` grows `0xaec4 -> 0xaed4` (the `+0x10` accounted for
by fn1/fn2); `__auth_stubs` code is unchanged.

### 1a. The third (size-neutral) function [O]

Independent enumeration over all 137 same-size function pairs (canonicalised
instruction census + local adrp constant model) flags exactly one instruction in
the whole image that is not a relocation artefact:

| # | 24A446 (kext VA) | 24B156 (kext VA) | bytes |
|---|---|---|---|
| fn3 | `0xfffffff0094ebb84` | `0xfffffff009525ea4` | 656 -> 656 |

Exactly one dword differs, at file offset `0x1097c` (`0xf110033f` -> `0xf11ff73f`):

```
24A446 0xfffffff0094ebc88  lsl  x25, x24, #6
24A446 0xfffffff0094ebc8c  cmp  x25, #0x400      ; 3f 03 10 f1
24A446 0xfffffff0094ebc90  b.lo 0xfffffff0094ebce8   ; -> "return 0" epilogue

24B156 0xfffffff009525fa8  lsl  x25, x24, #6
24B156 0xfffffff009525fac  cmp  x25, #0x7fd      ; 3f f7 1f f1
24B156 0xfffffff009525fb0  b.lo 0xfffffff009526008   ; -> "return 0" epilogue
```

`x24` is the result of the preceding `bl` (A `0xfffffff0094f2244`, B
`0xfffffff00952c574`, an auth-stub jump), range-checked by `lsr x8,x0,#0x3a;
cbnz` and then scaled `<<6` into `x25`. The `b.lo` target is the boolean
`mov w8,#0` / `retab` epilogue, so the function returns false when
`x24*64 < imm`. `[O]` the cutoff moves `0x400 -> 0x7fd`, i.e. the rejected
low-value range widens from `x24 < 16` to `x24 <= 31` (16..31 are now rejected
where 24A446 accepted them). `[I]` the operands are a count/size threshold, not
an array index — the same block allocates a variable-length stack region sized
`x24*24+63` (`0x94ebd30 madd x12,x24,#0x18,#0x3f`) and no indexed load/store is
bounded by the changed compare. Intent (why the low bound moved) is not
recoverable without a symbol; the labels here are `[O]` for the bytes and the
cutoff arithmetic, `[I]` for the "threshold not index" reading.

The single guard-diff candidate `guarddiff_CoreTrust_24A446_24B156.json`
`0xfffffff009b71ba8 -> 0xfffffff009bb160c` with `added_guards: ["b.ne #0xA"]`
**is fn2**, re-based into the kernelcache (kernelcache = kext VA + `0x6810c0` on
24A446). Proof [O]: the 24A446 body at `0xfffffff009b71ba8` and the 24B156 body
at `0xfffffff009bb160c` share fn2's prologue byte-for-byte and the 24B156 side
carries `mov w28,#1` (`0xfffffff009bb166c`) which 24A446 lacks. fn1 and fn3 add
no *branch* guard, so the guard-diff could not surface either.

## 2. fn1: a parsed length is clamped to 0xF before the `+1` [O]

fn1 parses one length-prefixed field and writes the result to the caller's
output pointer `x19`:

24A446 (`0xfffffff0094ee7f8`):
```
094ee7f8  ldr  x8, [sp, #0x8]
094ee7fc  adds x8, x8, #0x1        ; 08 05 00 b1
094ee800  b.hs 0x94ee844           ; 22 02 00 54   (only a 64-bit carry check)
094ee804  str  x8, [x19]           ; 68 02 00 f9
```
24B156 (`0xfffffff009528b18`):
```
09528b18  ldr  x8, [sp, #0x8]
09528b1c  cmp  x8, #0xf            ; 1f 3d 00 f1
09528b20  mov  x9, #0xf            ; e9 01 80 d2
09528b24  csel x8, x8, x9, lo      ; 08 31 89 9a   <-- new clamp min(len,0xf)
09528b28  add  x8, x8, #0x1        ; 08 05 00 91
09528b2c  str  x8, [x19]           ; 68 02 00 f9
```
The stored value is `len+1` on target, `min(len,0xf)+1` (<= `0x10`) on the fix
oracle. The write target is a **caller-supplied parse node**, not an attacker
address: fn1's sole caller is `0xfffffff0094ee3a0`, which passes
`x1 = ctx+0xc8` and marks the node field parsed (`x26 |= 2`).

## 3. fn2: a traversal gains a 16-iteration cap [O]

fn2 walks a doubly-linked record list (`[node+0x110]` back, `[node+0x120]`
forward) comparing nodes via `0xfffffff0094ed9bc`. 24B156 adds a counter:

```
0952ae6c  mov  w28, #1                 ; <-- new: iteration counter
0952af74  add  x28, x28, #0x1          ; <-- new
0952af78  cmp  x28, #0x10              ; <-- new
0952af7c  b.ne 0x952ae74               ; <-- new: cap 16 iterations
0952af80  mov  w8, #0x80008
0952af84  add  w0, w8, #0x3            ; return 0x8000b ("too many records")
```
On 24A446 the loop back-edge is the plain list-walk `b.ls 0x94f0b64` with no
counter. Both builds keep the per-node span guards
`cmp <node>, <node>+0x130; b.hi brk` on every dereference.

## 4. Why the two changes are one invariant, and why it is not a primitive [O/I]

The two changed functions are the **producer and the walker of the same record
structure**:

- fn1 stores a per-node count at `node+0xc8` (`0x94ee3a0` -> fn1).
- The walker `0xfffffff0094f0e4c` reads it once, at `0x94f0f28`:
  `086740f9 ldr x8,[x24,#0xc8]` then `0x94f0f30 cmp x8, x19; b.lo 0x12ac`.
- `x19` is the walk's **iteration counter**: `0x94f0edc mov x19,#0`, and
  `0x94f1040 add x19, x19, #0x1` once per iteration (overflow-checked at
  `0x94f1030 adds x8, x19, #0x1`).

So `node+0xc8` is used as a **maximum-index bound** on the walk, not as an
array index. The target keeps a bound, only a loose one: with `len` unclamped
the `cmp count, index` guard all but never fires, and fn2's walk is uncapped.
The residual effect is an overlength or cyclic traversal — a bounded-validation
/ resource-exhaustion bug. It is **not** memory corruption: every node
dereference is span-checked (`cmp r, r+0x130; b.hi #brk`) on both builds, and
the only writes are to the caller-supplied parse tree.

Reachability: `com.apple.kext.CoreTrust` is an in-kernel library invoked from
the code-signing / trust-evaluation path; it has no user client, and no
uid-501-reachable entry into fn1/fn2 was identified in the prior pass
(`results/coretrust_amfi_misagent_hunt_2026-11-09.md` §"CoreTrust-specific
conclusion") or here. Both preconditions — an app-reachable entry and a
supplied DER blob with >16 records — are unproven.

## 5. Verdict

This is a **re-confirmation, corrected to three functions**, on the device's own
build axis. The delta is: (i) an internal parsed length clamped to `0xf` before
increment [fn1], (ii) linked-record traversal capped at `0x10` [fn2], and (iii) a
count/size branch cutoff moved `0x400 -> 0x7fd` [fn3], which is size-neutral and
was missed by the original size/symbol differ. All three are **validation
hardening**: a loose bound, an uncapped walk, and a looser low-value threshold on
24A446. No signing/acceptance bypass, no OOB store, no kernel read/write. The
CoreTrust patch-diff axis is closed with the corrected count;
`root16e/leads.md` row for CoreTrust stays RUNG NONE / no primitive.
