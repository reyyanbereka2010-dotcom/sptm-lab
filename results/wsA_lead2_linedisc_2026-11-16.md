# Workstream A lead (2) resolved — the `this+0xb8` dispatch is the tty line-discipline table, **bounded**

Host-only static resolution. No device, no primitive claim. Companion to
`results/wsA_indirect_paths.md` (§163 deep-dive) and `STATUS.md` §163/§357.

## 0. The lead

STATUS §163 ranked the shallowest core-kernel unfollowed dispatch:

> **kernel `0xfffffff00a79db24`** (`blraa x8,x17`): caller `0xfffffff00a79d3d8`,
> reached at **depth 1** from SYS root `0xfffffff00a7ce558`; … Selector
> `ldrsw x8,[x19,#0xb8]`; address `table(0xfffffff00ad43f48) + (x8<<6)`; fn pointer
> at `entry+0x28`. 64-byte entries, **signed 32-bit** key. Shallowest core-kernel
> unfollowed dispatch found. **Follow-up: writer of `this+0xb8` and whether a
> bounds check precedes the walk.**

That follow-up is answered here: **there is a bounds check, it is the writer, and
the index is confined to `[0,7]`.** The absence of a check at the dispatch site is
a *local-invariant* artifact — the invariant is established where `t_line` is
written, in the same function.

## 1. What the object and the table are

`0xfffffff00a79d3d8` is the **BSD `tty` ioctl handler** (`ttioctl`-class). Its
argument registers are `x0 = struct tty *tp` (`x19 = x0`), `x1 = u_long cmd`,
`x2 = caddr_t data` (`x20 = x2`), `x4 = struct proc *p`. The body switches on the
`'t'`-group ioctl space — unmistakable constants include `FIONBIO 0x8004667e`,
`TIOCGETA 0x40487413`, `TIOCSTI 0x80017472`, and the line-discipline pair
`TIOCGETD 0x4004741a` / `TIOCSETD 0x8004741b`.

`[x19+0xb8]` is **`tp->t_line`**, the line-discipline selector. The dispatch table
`0xfffffff00ad43f48` is **`linesw[]`**:

* stride **`0x40`** (64 B) = 8 function pointers per entry —
  `l_open, l_close, l_read, l_write, l_ioctl, l_rint, l_start, l_modem`;
* **8 entries** `[0..7]`, spanning `0xad43f48 .. 0xad44148`;
* every slot is a **PAC-signed pointer**, signed per slot: `+0x28` (`l_ioctl`)
  and `+0x00` (`l_open`) with modifier **`0x90e1`**, `+0x08` (`l_close`) with
  **`0x50c7`**, `+0x10`/`+0x18` with `0x6827`, `+0x20` with `0xb240`, `+0x30`
  with `0x2abe`, `+0x38` with `0x50c7`. `blraa x8, x17` authenticates with the
  slot's own modifier.

Dispatch sites (all index by `tp->t_line`):

| site | call | index |
|---|---|---|
| `0xa79daf4`→`0xa79db24` | `linesw[t_line].l_ioctl(tp, cmd, data, flag, p)` (default path) | `ldrsw x8,[x19,#0xb8]`, ptr `entry+0x28`, mod `0x90e1` |
| `0xa79e094` | TIOCSETD: `linesw[old].l_close` then `linesw[new].l_open` | `ldrsw x8,[x19,#0xb8]` (old) and **`x21`** (new) |
| `0xa79e0f0` | `linesw[t_line]` | `ldrsw x8,[x19,#0xb8]` |

## 2. The bound — at the writer

TIOCSETD (`0x8004741b`) is the only path that installs a *new* discipline:

```
0xfffffff00a79d708: b.eq   #0xfffffff00a79df18      ; cmd == 0x8004741b
...
0xfffffff00a79df18: ldr    w21, [x20]               ; w21 = *(int *)data   (attacker int)
0xfffffff00a79df1c: cmp    w21, #7
0xfffffff00a79df20: b.ls   #0xfffffff00a79e094      ; ONLY w21 <= 7 (unsigned) proceeds
0xfffffff00a79df24: mov    w0, #6                  ; else ENXIO
0xfffffff00a79df28: b      #0xfffffff00a79e4b0
```

`w21` is a 32-bit load → the comparison is unsigned `<= 7`, so the accepted set is
exactly `{0,1,…,7}`, matching the table's 8 entries. Negative-as-signed values
become huge unsigned and are rejected. The validating block `0xa79e094` then
indexes `linesw[old]` and `linesw[w21]` — both in range.

### Single-predecessor proof (no bypass)

* `0xa79e094` has exactly **one** predecessor in the function: `0xa79df20: b.ls`
  (the bound). Its numeric predecessor `0xa79e090` is an unconditional `b`.
* `0xa79df18` has exactly **one** predecessor: `0xa79d708: b.eq` (the TIOCSETD
  command match).

So there is no path into the `linesw[w21]` indexing that skips `cmp w21,#7`.

## 3. Writer uniqueness — `t_line` cannot be set out of band

A whole-image scan for every `+0xb8` store form (`str/stur w`, `str/stur x`,
`strh`, `strb`, `stp w`, `stp x`) finds, in the `tty` code cluster
(`0xa79xxxxx`), exactly **two** writers:

| site | instruction | meaning |
|---|---|---|
| `0xa79cee0` | `str wzr, [x19, #0xb8]` | reset to discipline 0 (`TTYDISC`) |
| `0xa79e594` | `str w21, [x19, #0xb8]` | install the validated `w21`; reachable only via `0xa79e0ec: cbz w0, 0xa79e594` inside the bounded block |

No other core-kernel site writes `tp->t_line`; a fresh `tty` is `zalloc`-zeroed
(`t_line = 0`). The 782 `+0xb8` stores outside `com.apple.kernel` text belong to
unrelated kext structures (different objects/sizes), not `struct tty`.

## 4. Secondary hardening

Even if the index were somehow out of range, the target is not attacker-usable:
the table slots are PAC-signed with a per-slot modifier and reached only through
`blraa x8, x17`. An out-of-range slot load yields a value that fails
authentication → a PAC fault, not a control transfer. The `eor/tst/movk x10,#0xc8a2`
address tag-fixup is compiler pointer signing, orthogonal to the bound.

## 5. Verdict

**Bounded negative.** The `this+0xb8` dispatch that §163 flagged as "no bounds
check observed" is the tty line-discipline table `linesw[]`, and the index
`tp->t_line` is confined to `[0,7]` by `cmp w21,#7; b.ls` at its single writer
(TIOCSETD), in the same function. There is no unchecked attacker-controlled
dispatch index and no OOB function-pointer load. Lead (2) is **resolved** —
the top-ranked *core-kernel* Workstream A path is closed.

No uid-0, no kernel read/write primitive; standing gate unchanged
(`target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501).
