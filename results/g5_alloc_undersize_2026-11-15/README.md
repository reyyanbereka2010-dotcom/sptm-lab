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
classification:  357 x1=clobber/undef | 41 alloc-resolved | 11 x1=def | 11 x1=mem
size verdicts over the 41 resolved sites   : 19 converge | 20 unknown | 2 no-size
SUSPECT (copy_len not provably <= alloc)   : 0
```

**19 of the 41 resolved sites are decidable and every one converges** — in each,
the allocator's size argument and the `copyin` length are the *same* register
(alloc size == copy len), so the copy can never exceed the allocation. Six were
re-checked in disassembly and all hold:

| `copyin` site | alloc size | copy len | identical register |
|---|---|---|---|
| `0x…a421130` | `mov x1,x19` | `mov x2,x19` | `x19` |
| `0x…a778c1c` | `mov x1,x19` | `mov x2,x19` | `x19` |
| `0x…a791c58` | `mov x1,x27` | `mov x2,x27` | `x27` |
| `0x…a4606d4` | `lsl w24,w22,#3; mov x1,x24` | `mov x2,x24` | `x24` |
| `0x…a4495a0` | `lsl w20,w22,#2; mov x1,x20` | `mov x2,x20` | `x20` |
| `0x…a7730bc` | `mov x1,x2` | `mov x20,x2; mov x2,x20` | `x2` |

Two sites are notable: `0x…a778c1c` and `0x…a7ce44c` (the earlier session's
pair) both carry a hard bounds guard as well (`subs x8,x21,x19; ccmp x2,x8,#2,hs;
b.ls …; brk #0x5519`) that traps if `x2 > buffer_remaining`.

The remaining 22 resolved sites lose the size either to memory (`ldr`) on one
side only, or to an op the model treats as opaque (`unknown`), or give the
allocator no symbolic size at all (`no-size`); the 357 `clobber/undef` sites are
**not** a tracker failure — sampling them shows x1 set from `ldr [sp]` /
`ldr [x27]` / a computed pointer and x2 a computed length (`sub w2,w22,w26`),
i.e. the common shape `copyin(<user src>, <pre-existing buf>, len)`, not a
fresh allocation.

### 2.1 Why the equality test is sound [O]

The verdict hinges on `alloc_size_sym == copy_len_sym`. That is only trusted
after two fixes (2026-11-15) that first made the earlier pass *under*-decide and
would otherwise make this pass *over*-decide:

* **w/x aliasing.** `w21` and `x21` are the same register; the tracker treated
  them as distinct, hiding `csel w24,…; mov w21,w24; mov x1,x21; mov x2,x21`.
  Registers are now canonicalised (`canon()`), and `csel`/`neg`/`mvn` are
  modelled. This is what lifts decidable sites from 2 to 19.
* **site-unique opaque values.** Any value the model cannot track is now tagged
  with the *instruction address that produced it* (`('mem',addr)`,
  `('undef',addr)`, and `@addr` in composite `expr` strings). Two symbols are
  equal only when they are the same tracked value, never merely two loads from
  the same address — so a reload or a rewrite breaks the identity instead of
  faking a converge. (Before this fix the equality check scored 34 converge, 12
  of them spurious: two unrelated `('expr','mem')` loads looked identical.)

## 3. Honest limit

The decisive test ran to completion. Recall is **41/420 (9.8%)** — a property of
the kernel, not the tracker (most `copyin` callers write into a pre-existing
buffer, so x1 has no allocator provenance at all). Of those 41, **19 are now
decidable and every one converges** (alloc size == copy length, same register);
**0** show `copy_len > alloc_size`. The negative is still a *sampled* one — it is
not a proof over all 420 sites — but the sample that this pass can decide is
larger and the deciding rule is now sound. Per `docs/GREY_AREAS.md` G5 this is
the pre-written **CLOSED-with-caveat** outcome ("resolvable sites confirm
convergence; record the low-recall limit"). No uid-0, no kernel read/write
primitive. Standing verdict unchanged.
