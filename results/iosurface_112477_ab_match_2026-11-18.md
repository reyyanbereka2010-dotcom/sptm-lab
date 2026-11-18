# IOSurface 112477 — A/B/C match of the `insert`/`purge` pair and the `client+0xf1` invariant

**Date:** 2026-11-18 · **Builds:** iOS 27.0.1 `24A446`, 27.2 `24B119`,
27.3 beta `24C5037i` · **Kext:** `com.apple.iokit.IOSurface`
**Method:** static only (`lab/kc/dis_va.py` + capstone linear decode); no device
run, no malformed input.
**Tags:** `[S]` static, `[I]` interpretation, `[O]` measured, `[D]` device.

All addresses are VAs in the respective kernelcache. These functions use the
`bti c; pacibsp` entry convention; the tables give the `bti` address first and
the `pacibsp` body start second (the body address is what the instruction
counts and spans refer to).

## 0. Function identity

| role | 24A446 (A) | 24B119 (B) | 24C5037i (C) | body span A / B / C |
|---|---|---|---|---|
| notify `insert` (selector 0x11 tail-call) | `0x9c5c1c0` / `0x9c5c1c4` | `0x9c98390` / `0x9c98394` | `0x9d61b10` / `0x9d61b14` | `0xf8` / `0x108` / `0x108` |
| notify `purge` (client detach) | `0x9c5c434` / `0x9c5c438` | `0x9c98614` / `0x9c98618` | `0x9d61d94` / `0x9d61d98` | `0xd0` / `0xd8` / `0xd8` |
| free path that calls `purge` | `0x9c613ac` / `0x9c613b0` | `0x9c9d594` / `0x9c9d598` | `0x9d66d14` / `0x9d66d18` | `0x134` / `0x134` / `0x134` |

`insert` is reached by a tail `b` from the selector-0x11 trampoline
(A `0x9c5f9dc`, B `0x9c9bbc4`, C `0x9d65344`) and by a second internal tail
branch at A `0x9c63c9c`. `purge` has exactly one static caller in each build:
the free path at A `0x9c6145c`, B `0x9c9d5c8`, C `0x9d66d48` `[S]`.

## 1. `insert`: the only delta is a 4-instruction gate

Instruction counts: **62 → 66 → 66**. Body spans: `0xf8 → 0x108 → 0x108`
(+0x10 exactly once) `[S]`.

Normalized diff (`lab/kc/fn_norm_diff.py`), A vs B:

```text
fn1 0x9c5c1c4 insns=62 span=0xf8
fn2 0x9c98394 insns=66 span=0x108
=  14  fn1+0x000..0x038  fn2+0x000          ; prologue + w20=kIOReturnNoMemory
REPLACE
  - fn1+0x038  bl  <lock(root+0x150)>
  + fn2+0x038  bl  <lock(root+0x150)>
  + fn2+0x03c  ldrb w8, [x21, #0xf1]
  + fn2+0x040  tbz  w8, #0, +0x4c
  + fn2+0x044  add  w20, w20, #0x1b
  + fn2+0x048  b    +0xe4
=   1  fn1+0x03c..0x040  fn2+0x04c          ; ldr x8,[x19,#0x188]
=   3  fn1+0x044..0x050  fn2+0x054
...
=  47  (rest of body, uniform +0x10)
```

Every other `REPLACE` in the raw diff is the same instruction with a
PC-relative target that moved by +0x10 (the insertion size), or a callee
address in a different build. With **all immediates masked**, the sequences are
instruction-for-instruction identical `[S]`:

| comparison | result |
|---|---|
| A[0:15] vs B[0:15] (pre-gate) | 15/15 |
| A[15:62] vs B[19:66] (post-gate) | 47/47 |
| B vs C (whole function) | 66/66 |

The gate words are byte-identical in B and C `[S]`:

| offset | B `0x9c983d0` | C `0x9d61b50` | word | instruction |
|---|---|---|---|---|
| +0x3c | `0x9c983d0` | `0x9d61b50` | `3943c6a8` | `ldrb w8,[x21,#0xf1]` |
| +0x40 | `0x9c983d4` | `0x9d61b54` | `36000068` | `tbz w8,#0,+0x10` |
| +0x44 | `0x9c983d8` | `0x9d61b58` | `11006e94` | `add w20,w20,#0x1b` |
| +0x48 | `0x9c983dc` | `0x9d61b5c` | `14000027` | `b <unlock>` |

`w20` is initialised to `0xe00002bd` (`kIOReturnNoMemory`). The gate adds
`0x1b` → **`0xe00002d8` (`kIOReturnNotReady`)** and branches to the single
unlock at body+0xe4 (B) / +0xd4 (A, where the gate is absent). The duplicate-key
path adds `0xc` → `0xe00002c9` (`kIOReturnInternalError`); success sets
`w20=0` `[S]`.

Key ordering fact: the gate sits **after** the `bl <lock(root+0x150)>` at +0x38
and **before** the list-head load at +0x4c. The flag is therefore read inside
the registry critical section, not before it `[S]`.

## 2. `purge`: the only delta is a 2-instruction store

Instruction counts: **52 → 54 → 54**. Spans: `0xd0 → 0xd8 → 0xd8` (+0x8) `[S]`.

```text
fn1 0x9c5c438 insns=52 span=0xd0
fn2 0x9c98618 insns=54 span=0xd8
=   9  fn1+0x000..0x024  fn2+0x000          ; prologue, x20=x1, x19=x0
REPLACE
  - fn1+0x024  bl <lock(root+0x150)>
  + fn2+0x024  bl <lock(root+0x150)>
  + fn2+0x028  mov  w8, #1
  + fn2+0x02c  strb w8, [x20, #0xf1]
=   1  fn1+0x028..0x02c  fn2+0x030          ; ldr x21,[x19,#0x188]
=  43  (rest of body, uniform +0x8)
```

Skeleton checks: A[0:9] == B[0:9] (9/9), A[9:52] == B[11:54] (43/43),
B == C (54/54) `[S]`.

The store words are byte-identical in B and C `[S]`:

| offset | B `0x9c98640` | C `0x9d61dc0` | word | instruction |
|---|---|---|---|---|
| +0x28 | `0x9c98640` | `0x9d61dc0` | `52800028` | `mov w8,#1` |
| +0x2c | `0x9c98644` | `0x9d61dc4` | `3903c688` | `strb w8,[x20,#0xf1]` |

The store sits **after** the `bl <lock(root+0x150)>` at +0x24 and **before** the
list-head load at +0x30 — inside the same critical section whose list is then
walked `[S]`.

## 3. Which object carries `+0xf1` — the client, not the surface

This is the point most easily misread from the repo text:

* `insert` takes the registrant in `x3` (`x21` in the body). That pointer is
  stored verbatim at `node+0x58` (`stp x8,x21,[x24,#0x50]`, x8 = input+0x10)
  `[S]`.
* `purge` takes the same pointer in `x1` (`x20`) and compares it against
  `node+0x58` before unlinking (`ldr x8,[x21,#0x58]; cmp x8,x20`) `[S]`.
* Both take `root` in `x0` and lock `root+0x150`; the list head/tail are
  `root+0x188` / `root+0x190` `[S]`.
* The pointer is the `IOSurfaceRootUserClient` (instance size `0x148`,
  `kalloc_type` descriptor `0x807a100`); the node is a separate `0x60`-byte
  `kalloc_type` object (descriptor `0x8079d80`)
  (`results/iosurface_112477_allocator_resolution_2026-11-10.md`) `[S]`.

So `+0xf1` is **`client+0xf1`**, a byte inside a `0x148` object. It is not on
the `IOSurface` object and not on the registry node `[S]`.

## 4. Uniqueness of the access — the flag is write-once

Exhaustive linear decode of the kext's `__TEXT_EXEC`, checking every memory
operand whose immediate window covers byte `0xf1` `[S]`:

| build | byte accesses at `+0xf1` | byte accesses at `+0xf0` | window-covering instructions |
|---|---|---|---|
| A `24A446` | **0** | 2 (`ldrb`/`strb`, latch) | 29 |
| B `24B119` | **2** (gate `ldrb`, purge `strb`) | 3 (init `strb`, free `ldrb`/`strb`) | 31 |
| C `24C5037i` | **2** (same sites) | 3 (same sites) | 31 |

The two `+0xf1` accesses are exactly the pair in §1/§2. There is no other
`ldrb`/`strb`/`ldurb`/`sturb` at that displacement, and no `ldrsb` `[S]`.

The 29/31 window hits are stack-frame accesses (`[sp,#0xf0]`, pre-index
`[x16,#0xf0]!`) or word/pair accesses at `+0xf0`. The non-stack `+0xf0` sites
are `0x9c93880` / `0x9c93e4c` (`str wzr,[x0,#0xf0]` in the two constructors
that zero fields through `+0x488`), `0x9c94de0` / `0x9c94e08` / `0x9c94fd8`
(pointer/count growth for the `+0xd0/+0xd8` and `+0xe8/+0xf0` arrays), and
`0x9c95a04` / `0x9c95a30` (the paired array teardown). Those field sets
(`+0x488`, `+0xd0/+0xe8` arrays) identify the 0x4a0-byte `IOSurfaceRoot`, not
the 0x148-byte client; the client's `+0xe8` is its root back-pointer, which is
why the purge callers load it as the first argument `[I, from field use and
object size]`.

Consequence: within the client's lifetime the `+0xf1` bit has exactly one
writer (`purge`, constant 1) and one reader (`insert`). A byte store of `1`
cannot clear it; nothing else writes it `[S]`.

## 5. The invariant

Definitions: `R` = `IOSurfaceRoot`; `L` = `R+0x150`; `S` = nodes reachable from
`R+0x188`; `owner(n) = n+0x58`; `detached(c) = c->f1 & 1`.

Measured code facts `[S]`:

1. `insert(c)`: acquire `L`; read `detached(c)`; if set, release `L` and return
   `kIOReturnNotReady`; otherwise walk/allocate/link with `owner(new)=c`, then
   release `L`. The read and the link are in the same critical section.
2. `purge(c)`: acquire `L`; write `detached(c)=1`; walk `S` and unlink + destroy
   + free every node with `owner==c`; release `L`.
3. `purge` is the only writer of that byte and `insert` the only reader.
4. `purge` is called from the client free path before the final `free`.

**Invariant:** once `purge(c)` has stored the flag, `c` can never again be the
owner of a node in `S`, for the remaining lifetime of the object.

**Proof sketch `[I]`:** the store is under `L` and is never cleared. Any
`insert` that acquires `L` after `purge` releases it reads `1` and refuses. Any
`insert` that acquired `L` before `purge` either finished before `purge` got
`L` — in which case its node is in `S` when `purge` walks and is drained — or
still holds `L`, in which case `purge` waits and then drains the just-linked
node. There is no interleaving in which a node survives `purge`'s unlock, and
there is no later insert that can add one.

**What this closes:** the window the 112477 PoC exercises — `purge` runs (from
the client teardown/free path), then a selector-0x11 `insert` for the same
still-referenced client links a new node, then the client is freed. The node's
`owner` (`node+0x58`) is a bare, unretained pointer, so the later delivery walk
reads `[owner+0xd8]` from freed memory. With the flag, the post-purge `insert`
returns `kIOReturnNotReady`; the node that the walk would have found cannot be
created.

**What it does not do:** it does not purge anything (the drain is the separate
`purge` walk), and it does not guard the delivery walk (that walk is still
unguarded in B). Its safety contribution is exactly "the registry cannot be
repopulated for a detached client", which is what makes the drain final `[I]`.

## 6. The adjacent `+0xf0` change in the free path (separate from `+0xf1`)

The same fix also reorders the free-path function. All three builds are 77
instructions / `0x134` bytes; the change is a block move, net zero size `[S]`.

| | A `0x9c613b0` | B `0x9c9d598` / C `0x9d66d18` |
|---|---|---|
| latch read `+0xf0` | +0x1c | +0x1c |
| latch clear | +0x2c `sturb wzr,[x21,#-8]` (`x21=client+0xf8`) | +0x24 `strb wzr,[x20,#0xf0]` |
| `purge(client)` | +0xac, after `bl 0x9c5b180` | +0x30, before the `+0xf8` teardown |
| rest of teardown | +0x24..+0xb0 | +0x34..+0xc0 |

The diff is exactly: insert 5 instructions at B+0x24 (`strb wzr` + reload root +
`mov x1` + `bl purge` + reload root), delete 2 at A+0x2c (`sturb` + `ldur`), and
delete 3 at A+0xa4 (the old late purge call). Both builds check `+0xf0` bit 0 at
entry and skip the whole body when it is clear, so this is an ordering /
explicit-clear change, not a second membership gate `[S]`.

`+0xf0` and `+0xf1` are independent bytes: the free-path clear does not touch
`+0xf1`, which is why the detached state survives into the region where the
client is destroyed `[S]`.

## 7. Limits

* Static only. No device run was performed in this pass; `[D]` is still absent.
* C is a 27.3 beta cache; B and C are instruction-identical in both bodies, so
  the 27.2 fix text is unchanged in C.
* The reachability of selector 0x11 after teardown (the repo's PoC sequencing)
  is taken from the external report and the earlier local selector-17 work; it
  is not re-proven here. This pass proves what the guard is and what it
  enforces.
* The claim that the `+0xf0` word sites belong to `IOSurfaceRoot` rather than
  the client is an inference from object size and field use, not from RTTI.

## 8. Reproduction

```bash
python3 lab/kc/fn_norm_diff.py \
  lab/kc/kernel-24A446.decompressed 0xfffffff009c5c1c4 \
  lab/kc/kernel-24B119.decompressed 0xfffffff009c98394
```

The `fn_norm_diff.py` skeleton view masks all immediates; equal skeletons plus
the listed insert blocks are the evidence for "same function, one insertion".
