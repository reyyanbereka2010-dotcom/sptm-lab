# G9 promotion — the two `AppleT8110DART` auth-got callees and the `IODARTFamily` guarded callee are named/classified [O]

Objective part 2 (static surface prep). Resolves the two open items that held
`docs/GREY_AREAS.md` §G9 (and §G8(2)) at **[I]**. Host-only; no device.

Image: `kernel.decompressed` = Darwin 27.2.0 / xnu-13432.40.177.0.3~16 (flat,
base `0xfffffff007004000`). Cross-build identification uses the 24A446 symbol
map (`kernel-24A446.decompressed.symbols.plus.json`); the 27.2 image ships no
symbol map.

## 0. What was open (G9 §3)

| Open item | Bar |
|---|---|
| (1) Name/role of `AppleT8110DART` auth-got slots `0x7f40580`/`0x7f40588` | prove the stub callees ≠ retype/TLBI/refcnt drain |
| (2) Classify `IODARTFamily` guarded callee `0x993f830` | prove it is not a GMMU drain / mapping-validity gate |

## 1. Base and stub chain re-verified on 27.2 [O]

Base `0xfffffff007004000` is confirmed: the documented stub at
`0x93dacbc` disassembles exactly as G9 §1 records —

```
0x93dacbc: bti  c
0x93dacc0: ldrb w8, [x0, #0xc6d]
0x93dacc4: tbz  w8, #0, 0x93dacd4        ; if flag clear → ret
0x93dacc8: adrp x8, 0xfffffff00af97000
0x93daccc: ldr  x0, [x8, #0x7f8]         ; x0 = global object *0xaf97f8
0x93dacd0: b    0x93dc628                ; → __auth_stubs trampoline
0x93dacd4: ret
```

The trampolines resolve to the two auth-got slots:

```
0x93dc628: adrp x17,0x7f40000; add x17,x17,#0x580; ldr x16,[x17]; braa x16,x17
0x93dc638: adrp x17,0x7f40000; add x17,x17,#0x588; ldr x16,[x17]; braa x16,x17
```

## 2. Item (1) — both callees are a lock acquire/release pair [O role; name [I]]

Chained-fixup decode (`target = base + (qword & 0xffffffff)`):

| slot | qword | target VA |
|---|---|---|
| `0x7f40580` | `0x80110000032971dc` | `0xa29b1dc` |
| `0x7f40588` | `0x8011000003297d14` | `0xa29bd14` |

Body of `0xa29b1dc` (acquire):

```
bti c
mov  x8, #0
mrs  x1, tpidr_el1
ldr  w9, [x1, #0x4e8]        ; current thread word
add  x10, x0, #8             ; &lock_word[obj+8]
casa x8, x9, [x10]           ; if *word==0 → *word = thread; return
cmp  x8, #0
b.ne slow_path               ; contended → pacibsp … blocking acquire
```

Body of `0xa29bd14` (release):

```
bti c
mrs  x1, tpidr_el1
add  x8, x0, #8
ldr  w9, [x1, #0x4e8]
mov  x2, x9
casl w2, wzr, [x8]           ; if *word==my thread → *word = 0; else slow path
cmp  w2, w9
b.ne slow_path
```

This is an atomic owner-word lock pair: acquire CASes the current-thread token
into `obj+8`; release CASes it back to 0. `bl_callers_24A446` shows 8 direct
callers (acquire) / 26 (release) — shared helpers, consistent with a lock, not a
single-purpose retype routine.

**Byte-identical to pre-existing 24A446 functions.** The first 0x30 bytes of
each match exactly in `kernel-24A446.decompressed`:

| 27.2 | 24A446 | map symbol |
|---|---|---|
| `0xa29b1dc` | `0xa24a000` | *symbol gap* — `thread_get_special_reply_port_trap+0xa8bc` (nearest preceding; the map has no local names in this region) |
| `0xa29bd14` | `0xa24ab38` | *symbol gap* — same region |

They are **pre-existing kernel code**, not new 27.2 machinery. The exact symbol
is not in the (sparse) map — no `lck_*` name resolves in that range — so the
**name** stays [I]; the **role** is [O] from the body.

**Drain negative [O].** A 0x180-byte scan of each: `tlbi = 0`, `dsb/dmb = 0`,
`sys/at = 0`. Neither touches the GMMU/TLB or SPTM. G9 check (1) is satisfied at
the role level: the two T8110DART auth-stub callees are **locks**, unrelated to
retype/TLBI/refcnt drain.

## 3. Item (2) — `0x993f830` is `IODARTMapper::_setActiveWithRetry` [O]

`kernel-24A446` contains a byte-identical function body at `0x98fdd6c`, which the
symbol map names exactly:

```
__ZN12IODARTMapper19_setActiveWithRetryEb21StateTransitionReasonb
  = IODARTMapper::_setActiveWithRetry(bool, StateTransitionReason, bool)
```

(with nearby map symbols `IODARTMapper::_iomdCacheFlushInactive`,
`::_iomdCacheReclaim`, `::_iomdCacheGetOldestInactive`,
`::_iomdCacheReclaimIsRunning` — same class, same kext region.)

Prefix body on 27.2:

```
bti c ; pacibsp
ldrb w8, [x0, #0x1e0]
and  w8, w8, #1
cmp  w1, w8                 ; requested-active vs current active bit
b.eq done                   ; already in state → no-op
mov  w24, #5                ; retry budget
… loop …
```

So the callee the 27.2 `IODARTFamily` predicate now *conditionally skips* is the
mapper's **active-state transition with retry** — a power/state transition, not
a mapping-validity gate. **Drain negative [O]:** a 0x260-byte scan gives
`tlbi = 0`, `dsb/dmb = 0`, `sys/at = 0`. G9 check (2) is satisfied.

## 4. Grade and consequence

| Layer | Before | After |
|---|---|---|
| DART KC deltas observed | [O] | [O] (unchanged) |
| (1) auth-got callees ≠ retype/drain | open | **[O] role** (locks; name [I]) |
| (2) `0x993f830` ≠ GMMU drain | open | **[O]** (`IODARTMapper::_setActiveWithRetry`) |
| "No new DART-side retype invariant" (load-bearing) | [I] | **[O]** |

Both named promotion paths in G9 §3 are satisfied, so the load-bearing G9 claim
— *the 27.2 DART deltas are config/predicate plumbing, not a new retype-time
invariant* — is promoted **[I] → [O]**. §G8(2) (app-reachable DMA-capable
client) loses the "unknown DART-side hardening" residual; the SPTM-side
hardening (§A–C) is unchanged and remains the standing barrier to a DART-based
primitive, not these deltas.

**Residual (why not stronger than [O] on (1)):** the two lock helpers' exact
symbol names are absent from the sparse 24A446 map; identity rests on
byte-identical bodies + mechanism. `_setActiveWithRetry`'s body past the read
window was not fully audited (role is named, not exhaustively traced).

Standing verdict unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501.
