# G13 — kernel→user copy (`copyout`) undersized-source trace (2026-11-15)

Host-only. No device claim. Companion to `run.txt`, `run.json` in this directory.

This is the **read half** of the same undersized-buffer hunt that G5 ran on the
write half (`copyin`). G5 asked: *is a kernel buffer allocated smaller than the
length later copied into it?* Here we ask: *is a kernel buffer allocated smaller
than the length later copied **out of** it to user space?* An undersized kernel
source read out to a user buffer is an over-read — the classic info-leak shape.

## 1. Identifying `copyout` structurally

The 24A446 core kernel is stripped, so `copyout` is located by behaviour, in the
same `copyio` cluster as `copyin` (`0x…a3acec0`). The sibling wrapper at
**`0x…a3ada3c`** is `copyout`:

```
0x…a3ada58: mov x19, x2          ; len
0x…a3ada5c: mov x21, x1          ; x1 = user destination
0x…a3ada60: mov x20, x0          ; x0 = kernel source
...
0x…a3adad0: ldr x10,[x8,#0x10]   ; user range: base
0x…a3adad4: cmp x21, x10
0x…a3adad8: b.lo  <err 0xe>      ; x1 below user base -> EFAULT
0x…a3adadc: adds x10, x21, x19
0x…a3adae0: b.hs  <err 0xe>      ; x1+len wraps
0x…a3adae4: ldr x8,[x8,#0x18]
0x…a3adae8: cmp x10, x8
0x…a3adaec: b.hi  <err 0xe>      ; x1+len above user top -> EFAULT
0x…a3adaf0: tst x21,#-0x100000000000000   ; top-byte tag of the user pointer
...
0x…a3adb00: mov x0, x20
0x…a3adb04: mov x1, x19
0x…a3adb08: bl  0x…a3ad080       ; kernel-address validation (x0, len)
...
0x…a3adbe0: mov x0, x20          ; kernel source
0x…a3adbe4: mov x2, x19          ; len
0x…a3adbe8: bl  0x…a1f4bb4       ; bulk engine: ldp [x0] / stp [x1]
0x…a3adbfc: msr pan, #1
```

Direction is fixed by three independent facts: **x1 is validated as a user
range** (base/top/wrap → `0xe`), **x0 is passed to the kernel-address validator**
`0x…a3ad080`, and the engine **loads from x0 and stores to x1**. Therefore
`x0` = kernel source, `x1` = user destination, `x2` = len — a kernel→user copy.
(Contrast `copyin` at `0x…a3acec0`, which validates its `x1` as the kernel
*destination*.)

The other cluster members are the `fuword`/`suword` fixups (`0x…a3ad14c`,
`0x…a3ad298`, `0x…a3ad3cc`, `0x…a3ad518`, `0x…a3ad6e4`) and `copyinstr`
(`0x…a3ad8b0`, 4-arg with `lencopied`).

## 2. Method

`lab/kc/alloc_undersize.py --prim copyout` runs the *unchanged* symbolic taint
engine of G5 over every site that calls `0x…a3ada3c`. The only difference is the
register traced: for `copyin` the kernel buffer is the **destination** (`x1`),
for `copyout` it is the **source** (`x0`). The length is `x2` in both. The
allocator set (`kalloc_type_impl` `0x…a244988` and sibling `0x…a24541c`), the
size-symbolics, the site-unique opaque tokens, and the **per-site attribution**
fix are all shared with G5 — see `../g5_alloc_undersize_2026-11-15/README.md`.

## 3. Result

```
copyout call sites                          : 550
recall (x0 -> structural allocator)         : 37/550
classification:  380 x0=clobber/undef | 89 x0=mem | 37 alloc-resolved |
                 23 x0=def | 18 x0=callret | 3 x0=imm
size verdicts over the 37 resolved sites    : 5 converge | 32 unknown | 0 no-size
SUSPECT / OVERFLOW (copy_len > alloc size)  : 0
```

**5 of the 37 resolved sites are decidable and every one converges** — the
allocator's size argument and the `copyout` length are the same tracked value,
so the read can never exceed the allocation. All 5 were re-checked in
disassembly:

| `copyout` site | alloc size | copy len | same value | kernel source |
|---|---|---|---|---|
| `0x…a501d80` | `mov x1,x20` | `mov x2,x20` | `x20` | `x0=x21` (also `brk #0x5519` guard) |
| `0x…a725958` | `a2*8` (count arg) | `csel…lsl w2,w8,#3` | `a2*8` | `x0=x21` |
| `0x…a741e54` | `csel x25,…` | `mov x2,x27` (=`x25`) | `csel(x8,x19,lo)@0x…a741d64` | `x0=x22` |
| `0x…a7ef2a8` | `a2*1` (count arg) | `sxtw x2,w20` | `a2*1` | `x0=x21` |
| `0x…a7ef430` | `lsl x21,x24,#3` | `csel x2,x21,x9,hi` | `a2*8` | `x0=x22` |

The other 32 resolved sites lose the size to memory (`ldr`) on one side, or to an
op the model treats as opaque (`unknown`). The 469 unresolved sites are the
common shape `copyout(<pre-existing / computed kernel ptr>, <user buf>, len)` —
x0 loaded from memory or computed, not a fresh allocation.

## 4. Honest limit

Recall is **37/550 (6.7%)** — lower than the write half's 49/420, because a
`copyout` source is more often a long-lived kernel object pointer than a fresh
allocation. The negative is therefore **sampled**, not a proof over all 550
sites. What it does establish: **every decidable kernel→user copy is exactly
sized** (0 over-reads in the decidable set), so the copy primitives themselves
are not the read primitive.

This does **not** close the read half in general. The genuinely interesting
read class — `copyout(stack_buf, user, len)` where `len` exceeds what was
actually written into `stack_buf` (an uninitialised-stack info-leak) — is a
*different* analysis (tracking writes to the buffer, not the allocation size)
and is not covered here. Recorded as G13 in `docs/GREY_AREAS.md`.

No uid-0, no kernel read/write primitive; standing gate unchanged (`target proof:
CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
