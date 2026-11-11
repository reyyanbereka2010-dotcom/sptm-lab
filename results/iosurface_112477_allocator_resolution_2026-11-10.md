# CVE-2026-112477 — allocator/zone resolution and correction (2026-11-10)

Follow-up to `results/iosurface_notify_lifetime_verdict_2026-11-10.md` and to
`STATUS.md` §278. That pass left one explicit gap and one misidentification:

* gap (i): "the `0x148` client allocator is an external stub (`0x9c700fc`) whose
  zone is not statically resolvable";
* (from the same note) the node alloc/free were identified only as stubs
  `0x9c6ff6c`/`0x9c6fecc` with no zone characterization.

Both are settled here. Read-only static work on
`lab/kc/kernel-24A446.decompressed` (kext `com.apple.iokit.IOSurface`), capstone
5.0.7 via `venv`. **No device run, no malformed input, uid untouched.**

All addresses are VA in the 24A446 kernelcache with
`base = 0xFFFFFFF007004000`. `__auth_got` chained-fixup words decode as
`target = base + (word & 0xFFFFFFFF)`.

## 1. Correction: `0x9c700fc` constructs the *metaclass*, it is not the allocator

`stub 0x9c700fc` → `__auth_got[0x807b0c8]` → `0xa8b4f9c`.
`0xa8b4f9c` is `OSMetaClass::OSMetaClass(superClass, className, instanceSize)`:
it writes the `OSMetaClass` vtable into `[this]`, stores `className` at
`[this+0x18]`, `instanceSize` at `[this+0x20]`, `superClass` at `[this+0x10]`,
and allocates the `OSMetaClassPrivate` into `[this+8]`.

It is called from `0x9c674a0`, the static initializer of the class singleton,
with `x0 = IOSurfaceRootUserClient::gMetaClass (0xaf701e8)`,
`x1 = "IOSurfaceRootUserClient"`, `x2 = `superClass word, `w3 = 0x148`. `0x148`
here is the **registered instance size**, i.e. a declaration, not an allocation
request. The next function `0x9c674f4` is the paired metaclass destructor
(`mov x0, gMetaClass; b <~OSMetaClass>`, target `0xa8b5b24`, which frees
`[this+8]` and poisons `[this] = -1`).

Therefore §278's "(i) the `0x148` client allocator is an external stub
(`0x9c700fc`)" is **wrong**: that stub is metaclass construction. There is no
instance allocation on that path.

Three sibling singletons use the identical pattern (name / instance size):

| class singleton ctor | instance size |
|---|---|
| `0x9c5ec20` (ParavirtMapperInterface) | `0x10` |
| `0x9c5ec20`+ (IOSurfaceRoot) | `0x4a0` |
| `0x9c674a0` (IOSurfaceRootUserClient) | `0x148` |

## 2. Gap (i) resolved — the client instance is a typed `kalloc_type` object

The `IOSurfaceRootUserClient::MetaClass` vtable is at `0x80775a8`. Slot
`+0x68` of that vtable is the class `alloc()`:

```
0x9c5f11c  ... compute vtable, then:
           x0 = 0x807a100        ; type descriptor
           w1 = 0x148
           bl 0x9c7003c          ; __kalloc_type(descriptor, size)
           ...
           b  0x9c5f170          ; initializer
0x9c5f170  vtable[0] = pacda(0x8076fb0)  ; IOSurfaceRootUserClient vtable
           [inst+0x100] = 0 ; [inst+0x110] = 0 ; [inst+0x118] = 0
           [inst+0x130] = 0 ; [inst+0x140] = 0
```

`0x9c7003c` → `__auth_got[0x807b068]` → `0xa8b85e0`, i.e. `__kalloc_type(desc, size)`:

```
0xa8b85e0(desc, size):
    max = [desc + 0x2c] & 0xffffff
    if size > max:  kalloc_type_impl(0x7c2bf68, size, 0x10040004, 0)  -> 0xa244988
    else:           kalloc_type(desc, 4)                              -> 0xa244f44
    atomic_add(counter, size)
```

The paired `operator delete` path is stub `0x9c7002c` → `0xa8b8644` =
`__kfree_type(desc, ptr, size)`:

```
0x9c5f060 / 0x9c5f0ac  : free wrapper, x0 = 0x807a100, passes (ptr, size)
0xa8b8644(desc,ptr,size): if ptr==0 return; if size>[desc+0x2c]: kfree big path
                          else kfree_type(desc, ptr)
```

Descriptor `0x807a100` (0x40 bytes, in IOSurface kext `__DATA`):

```
+0x28 = 0x0000014800000061
+0x2c = 0x00000148          ; allocation size = 0x148  (matches w1/w2 = 0x148)
```

**Conclusion (i):** the `0x148` `IOSurfaceRootUserClient` is allocated through
`kalloc_type` with a private, per-call-site type descriptor (`0x807a100`) —
i.e. a *type-keyed* zone, not `kalloc`'s general size-class pool (in the
production type-based mode). Cross-type reclaim of a freed client is therefore
blocked; a same-type reclaim means opening the IOSurface service again and
getting another `IOSurfaceRootUserClient`.

## 3. The notify node is likewise a typed `kalloc_type` object

Single allocation site, two free sites, all via explicit descriptors:

| site | function | stub | impl | descriptor |
|---|---|---|---|---|
| alloc | `0x9c5c234` (`insert 0x9c5c1c0`) | `0x9c6ff6c` | `0xa921f80 → kalloc_type` | `0x8079d80` |
| free | `0x9c5c384` (`remove 0x9c5c2c4`) | `0x9c6fecc` | `0xa92217c → kfree_type` | `0x8079dc0` |
| free | `0x9c5c4d4` (`purge 0x9c5c434`) | `0x9c6fecc` | `0xa92217c → kfree_type` | `0x8079e00` |

`0xa921f80(desc)` = `ldr w8,[desc+0x28]; tst w8,#0x10; csel w1,...; b 0xa244f44`
(fixed-size typed alloc). The three descriptors `0x8079d80` / `0x8079dc0` /
`0x8079e00` are **byte-identical** 0x40-byte type views with `[+0x2c] = 0x60`
(node object size 0x60).

Reference census over the whole IOSurface `__text` (exact `adrp`/`add` chains):

```
0x8079d80 (node alloc)  referenced only at 0x9c5c230
0x8079dc0 (node free)   referenced only at 0x9c5c380
0x8079e00 (node purge)  referenced only at 0x9c5c46c
0x807a100 (client)      referenced only at 0x9c5f080/0x9c5f0b8/0x9c5f130/0x9c5f160
```

So the node type has exactly one allocator and two free paths in the entire
kext; there is no third allocation of this type and no other free.

## 4. Why this does not open a primitive (the load-bearing invariant)

The reclaim question turns out **not** to be load-bearing, because there is no
freed-but-linked node to reclaim:

* Every node is freed *inside the critical section that unlinks it*. `remove`
  (`0x9c5c2c4`) and `purge` (`0x9c5c434`) each (a) take `root+0x150`, (b) find
  the node by walking `root+0x188`, (c) unlink it, (d) destroy `node+0x10`,
  (e) free the node, (f) release. There is no "free without unlink" and no
  "unlink without free".
* The unlink writes only through `node+0` (`next`) and `node+8` (`prev`). Those
  fields are written *only* by `insert`/`remove`/`purge`; they are never derived
  from the 24-byte input struct or any other attacker-controlled value.
* Both unlink sites guard the TAILQ invariants with `brk #0xbffd`
  (`next->prev == node` and `*(node->prev) == node`); a corrupted link traps
  instead of performing the store. `insert` and `remove` also `brk` on a
  mismatched head back-pointer.
* Insert / remove / purge / delivery-walk all take the single `root+0x150`
  lock, so no concurrent double-unlink or double-free.

Hence the allocator characterization settles the *kind* of heap object (typed)
but does not change the verdict: neither type-based nor size-based zoning yields
a write-shaped stale-list unlink, because the node is never left linked after
free. The only stale reference produced by the 24A446 bug is `node->client`
(`node+0x58`) pointing at the destroyed client; the *unlink* never reads
`node->client`, only the *delivery* consumer (`0x9c66018`) does, and its sinks
were already shown PAC-hardened in the prior report.

## 5. Verdict

```
CVE-2026-112477 on 24A446
  root cause : missing notify-node purge at IOSurfaceRootUserClient teardown
               (no +0xf1 dead flag; purge fn 0x9c5c434 exists but is reached
                only via the client vtable slot 0x2b8, not from the dtor)
  primitive  : kernel panic (DoS). NOT an R/W primitive.
  this pass  : client + node are kalloc_type objects (per-type descriptors
               0x807a100 / 0x8079d80); node has exactly 1 alloc and 2 free sites;
               §278 "(i) client allocator = 0x9c700fc" corrected (that is the
               OSMetaClass ctor). Null result on a new read/write primitive.
```

## 6. What is still unverified / open

* `kalloc_type` **mode** (type-based vs size-based fallback) is not statically
  provable from the kernelcache; the per-descriptor views and the `0xd0001000`
  tag in `0xa244f44` are consistent with type-based (Apple production default).
  In size-based fallback the client (0x148) and node (0x60) would share the
  general size classes instead — this changes *which objects* can reclaim a
  freed slot, but not the §4 invariant.
* No kernel-address or PAC bypass exists in this workspace; the prior report's
  "if this is ever revisited" conditions are unchanged.
