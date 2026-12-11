# CVE-2026-112477 — attempt to build a kread/kwrite from the notify UAF (24A446)

Date: 2026-11-24 · Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446
Source of truth: `lab/kc/kernel-24A446.decompressed`, kext
`com.apple.iokit.IOSurface`. Host-only static work; no device run.
Addresses below are `0xfffffff0` + the low-32 form used in the prior reports.

This note is the follow-up the 2026-11-10 verdict left open: it does not accept
"PAC-hardened" as a blanket answer, and instead tries six concrete routes to a
kernel read or write, recording for each the exact instruction that stops it.

## Objects (recap)

| Object | Size / type | Note |
|---|---|---|
| `IOSurfaceRootUserClient` | 0x148, `kalloc_type` desc `0x807a100` | freed at teardown; `node+0x58` still points at it |
| notify node | 0x60, desc `0x8079d80` | never freed by teardown |
| registration array | `[client+0x108]`, count `[client+0x110]` | freed + zeroed by dtor |

## The three code paths that matter

**Delivery walk `0xfffffff009c5c3c0`**

```
ldr  x0,[x20,#0x150] ; IOLockLock(root lock)
x22 = [root+0x188]
loop:  x0 = [x22+0x58]      ; the stale client
       bl 0x9c66018         ; callback(client, node, args, w3)
       x22 = [x22]
ldp ... ; tail-call IOLockUnlock
```

**Callback `0xfffffff009c66018`**

```
ldr x0,[x22,#0xd8] ; bl IOLockLock      <- sink 1
bl  0x9c6599c(client, args, &out)        <- sink 2 (only attacker-indexed read)
ldr x0,[x22,#0xd8] ; bl IOLockUnlock
if (found) enqueue(node+0x10, 0, {w2,w3}, 2)
```

**Lookup `0xfffffff009c6599c`**

```
cbz w1 -> 0
ldr w9,[x0,#0x110]        ; count
cmp w9,w1 ; b.ls -> 0     ; require idx < count
ldr x8,[x0,#0x108]        ; array
add x10,x8,x9,lsl#3       ; array + count*8
... subs x9,x10,x8        ; w9 <- count*8   (recomputed, not reused blindly)
mov w10,w1 ; lsl w10,w10,#3 ; add w11,w10,#8
cmp w11,w9 ; b.hi -> brk  ; idx*8+8 <= count*8
ldr x16,[slot] ; cbz -> 0
movk x17,#0xf69b,lsl#48 ; autda x16,x17 ; mov x17,x16 ; xpacd ; cmp ; b.eq else brk #0xc472
ldr x8,[x16,#0x10] ; ldr x9,[x0,#0x118] ; cmp ; b.ne -> brk
```

## Six routes, and what blocks each

| # | Attempt | Blocked by | Evidence |
|---|---|---|---|
| 1 | Reclaim the freed 0x148 client with a different object type carrying chosen bytes | `kalloc_type` with per-call-site descriptor `0x807a100` — a type-keyed zone, not a size class | alloc site `0x9c5f11c` → `__kalloc_type(0x807a100, 0x148)` |
| 2 | Reclaim with a *new live* `IOSurfaceRootUserClient` and steer a field | every field the callback reads (`+0xd8`, `+0x108`, `+0x110`, `+0x118`) then belongs to that client coherently; nothing is attacker-written | callback reads only those four |
| 3 | Drive the index out of bounds for an OOB array read | bound is recomputed as `count*8` at `0x9c659d4` (`subs x9,x10,x8`) and compared at `0x9c65a04`; `b.hi` traps | `0x9c65a04`–`0x9c65a08` |
| 4 | Plant a forged array entry so the lookup returns an attacker pointer | entry is `autda` with diversifier = slot address \| `0xf69b`, then `xpacd`/`cmp`/`brk #0xc472` — a moved or forged entry cannot authenticate | `0x9c65a2c`–`0x9c65a44` |
| 5 | Race purge against the delivery walk to free `node+0x10` mid-callback | the walk holds `root+0x150` across the callback (`0x9c5c3e4` lock … `0x9c5c410` unlock); purge takes the same lock first | walk `0x9c5c3e4`; purge `0x9c5c458` |
| 6 | Aim the lock write at a chosen address | `[client+0xd8]` is either 0 (panic at `far=0x8`) or a real kernel lock belonging to the reclaiming client; the stored value is the per-CPU token, not attacker data | `ldr x0,[x22,#0xd8]` |

Route 5 was the most promising and is the one worth having checked: the enqueue
happens *after* the client lock is dropped, so on a naive reading `node+0x10`
looks freeable underneath it. It is not — the root lock is held for the entire
walk, and purge serialises on it.

## Conclusion

No kernel read and no kernel write. The binding constraints are structural, not
incidental: a typed allocator on the reclaim side, a recomputed bound on the
index, an address-diverse PAC on the pointer, and a single lock covering the
lifecycle. Each is independently sufficient.

What would change the answer — both required, neither present in this workspace:

1. a **kernel address leak** (KASLR slide + the array/slot address), and
2. a **PAC bypass** able to produce a validly signed entry for a chosen slot
   address, or a type-confusion primitive that makes `[client+0x108]` point at
   memory whose entries are already signed for *that* address.

Until then the bug is a deterministic DoS, and route 2 (same-type reclaim)
degrades it from a panic into cross-client event delivery — a correctness bug,
not a primitive.
