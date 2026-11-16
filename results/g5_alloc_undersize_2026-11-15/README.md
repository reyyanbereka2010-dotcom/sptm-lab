# G5 close-out — structurally identified allocator, undersized-alloc `copyin` trace (2026-11-15)

Decisive test for `docs/GREY_AREAS.md` **G5** (*kalloc reach in the
undersized-allocation write hunt*), re-scoped after the KDK symbol-table route
was refuted (`results/kdk_kext_symbols_2026-11-15.md` §6: the arm64e iOS core
`com.apple.kernel` carries **0** function symbols, so `kalloc_type` /
`kheap_alloc` are not nameable that way).

Objective part 1: **kern rw statically** — this is the last host-side lead with
a real corruption shape. Outcome: **no undersized-alloc → `copyin` write
primitive found; G5 closes negative-with-caveat.**

Tool: `lab/kc/alloc_undersize.py`. Artifacts: `run.txt`, `run.json`.

## 1. The allocator is identified structurally [O]

The 24A446 core kernel is stripped (`LC_SYMTAB nsyms = 0`), so the allocator
was located by its **own anchor strings**. Every `kalloc.c` / `zalloc.c`
message is referenced as `adrp`+`add` to a `__TEXT` cstring. A correct AArch64
`ADRP` decode must (a) shift the 21-bit immediate left by 12 **and** (b)
sign-extend it (signed page offset, ±4 GiB). Either mistake — as an earlier
pass made — yields **0** references. With both fixed, the anchor set resolves
to real code (105 refs / 42 anchors), e.g.:

| anchor string (core `__TEXT` VA) | referencing code |
|---|---|
| `0x…7046400 "kalloc"` | `0x…aa6ca08`, `0x…aa6cab4` |
| `0x…7046407 "kalloc_type_view(%s)…"` | `0x…aa6e200`, `0x…aa6e460` |
| `0x…704645f "kalloc.c"` | `0x…a24490c`, `0x…a244d60`, `0x…a245d24`, … (21 refs) |
| `0x…7049aa7 "zalloc"` | `0x…a2b3e50` |

The function that owns the `kalloc.c` refs computes a **zone** from a size
argument (`sub w11,w10,#1; clz; lsr; …; umaddl x19,w9,#0xc0,zone_array`) and
calls the zone core `0x…a2b6a18` (which pops `freelist[count-1]`, element size
from `zone+0x34`; 312 callers). That function is the size-taking allocator:

* **`0x…a244988` = `kalloc_type_impl`** — `(x0 = kalloc_type_view*/zone,
  x1 = size, x2 = flags) -> x0`. **1059** callers.
* **`0x…a24541c`** — sibling entry, same shape (`x1` = size). **678** callers.

Item 104's earlier verdict that these two were "pointer-returning helpers"
(`add x0,x0,#0xe68`) mistook the *zone-selection* `csel` inside them for the
whole function body.

## 2. Undersized-allocation `copyin` trace [O]

`copyin = 0x…a3acec0`, **420** call sites (416 `bl` + 4 `b` tail calls).
`alloc_undersize.py` forward-taints x1 (the `copyin` destination) through each
enclosing function: a `bl` to a known allocator plants provenance on x0; a
later `mov x1,x0` (possibly via a callee-saved reg) carries it into the
destination. Sizes are tracked **symbolically** (`S[reg]` = `imm` / `aff(var,
mult,add)` / `expr`) so the allocator's size argument can be compared against
the copy length (x2) by structure, not only by constant.

Result:

```
copyin call sites                          : 420
recall (x1 -> structural allocator)        : 41/420   (item 104: 11/416)
classification:  356 x1=clobber/undef | 41 alloc-resolved | 12 x1=def | 11 x1=mem
size verdicts over the 41 resolved sites   : 26 unknown | 13 no-size | 2 converge
SUSPECT (copy_len not provably <= alloc)   : 0
```

**The 2 fully-decidable sites converge exactly**, and both are confirmed by
disassembly:

* `copyin 0x…a778c1c` (func `0x…a778ba0`): `x19 = x1`; `mov x1,x19` (alloc
  size) then `mov x2,x19` (copy len) — **alloc size == copy len == x19**.
* `copyin 0x…a7ce44c` (func `0x…a7ce39c`): `mov x1,x3` (alloc size); `mov
  x24,x3`; `mov x2,x24` (copy len) — **alloc size == copy len == x3**, and the
  site additionally carries a hard bounds guard (`subs x8,x21,x19; ccmp x2,x8,
  #2,hs; b.ls …; brk #0x5519`) that traps if `x2 > buffer_remaining`.

The 39 remaining resolved sites resolve the allocator but lose the size
expression to memory (`ldr`) or an opaque op; the 356 `clobber/undef` sites are
**not** a tracker failure — sampling them shows x1 set from `ldr [sp]` /
`ldr [x27]` / a computed pointer and x2 a computed length (`sub w2,w22,w26`),
i.e. the common shape `copyin(<user src>, <pre-existing buf>, len)`, not a
fresh allocation.

## 3. Honest limit

The decisive test ran to completion, but recall is **41/420 (9.8%)** and only
**2/420** are decidable purely symbolically. The negative is therefore a
*sampled* one: among everything this pass could decide, no `copy_len > alloc_size`
appeared. It is not a proof that the full 420 are safe. Per `docs/GREY_AREAS.md`
G5 this is the pre-written **CLOSED-with-caveat** outcome ("resolvable sites
confirm convergence; record the low-recall limit"). No uid-0, no kernel
read/write primitive. Standing verdict unchanged.
