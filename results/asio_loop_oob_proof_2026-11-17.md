# ASIOKit zeroing loop — does it write outside its stack buffer?

**Verdict: NO.** The claim in commit `15d96bf5` (STATUS 401) — "post-frame-release
above-sp write survives" / "NO upper bound on loop count in B-side" — is a
misreading of the disassembly. Both builds keep the write inside the function's
own allocated frame, and the loop count is bounded to ≤3 on every path in both
builds. Evidence: direct capstone disassembly of both kernelcaches + CFG
dominator analysis. Host-only, read-only.

Kernelcaches: `/path/to/sptm-resources/lab/kc/kernel-{24A446,24C5037i}.decompressed`
Kext: `com.apple.driver.ASIOKit`. Function starts from LC_FUNCTION_STARTS.

## 1. Frame lifetime (refutes "post-frame-release")

| | A = 24A446 `0xfffffff0082305cc` | B = 27.3 `0xfffffff0082609a8` |
|---|---|---|
| callee-save push | `stp x28,x27,[sp,#-0x60]!` @ `0x82305d4` | `stp x28,x27,[sp,#-0x60]!` @ `0x82609b0` |
| `x29` set | `add x29,sp,#0x50` @ `0x82305ec` → `x29 = S-0x10` | `add x29,sp,#0x50` @ `0x82609c8` → `x29 = S-0x10` |
| frame alloc | `sub sp,sp,#0x270` @ `0x82305f0` → `sp = S-0x2d0` | `sub sp,sp,#0x260` @ `0x82609cc` → `sp = S-0x2c0` |
| epilogue | `add sp,sp,#0x270` @ `0x8230704` | `add sp,sp,#0x260` @ `0x8260ae0` |
| count slot | `[sp,#0xf0]` (`= S-0x1e0`) | `[sp,#0xe0]` (`= S-0x1e0`) |
| loop base | `add x11,sp,#0x170` @ `0x82307f4` (`= S-0x160`) | `add x11,sp,#0x160` @ `0x8260bbc` (`= S-0x160`) |

`S` = entry sp. Two decisive facts:

- The epilogue `add sp,sp,#imm` **matches** the prologue `sub` in each build
  (STATUS 401's "add 0x260 vs sub 0x270" is wrong; the recorded "typo fixed"
  is itself the fix — the bytes say 0x270). The epilogue block ends in `retab`
  (`0x8230720` / `0x8260afc`).
- CFG: the epilogue block **cannot reach either loop head** (all 765/688 insns
  reachable from entry; epilogue → loop = False). The loop path is entered by
  `cbz w26, 0x8230724` @ `0x823068c` (B: `0x8260a68`), i.e. *before* the
  error/cleanup block, with the full frame allocated.

So at the loop, `sp = S-0x2d0` (A) / `S-0x2c0` (B) and
`x11 = S-0x160` in both. The local frame spans `[S-0x2d0, S-0x60)` (A) /
`[S-0x2c0, S-0x60)` (B). `x11` is **0x170 bytes inside** the frame, not above
sp. The B-side `-0x10` frame shrink is compensated by the `-0x10` smaller
sp-relative offset — the buffer sits at the *same absolute address* in both.

## 2. Loop bound (refutes "no upper bound")

| | A | B |
|---|---|---|
| check for loop-1 count | `ldr w9,[sp,#0xf0]; cmp w9,#3; b.hi err` @ `0x8230724/2c/30` | `ldr w9,[sp,#0xe0]; cmp w9,#3; b.hi err` @ `0x8260b00/08/0c` |
| check for loop-2 count | `ldr w8,[sp,#0xf4]; cmp w8,#3; b.hi err` @ `0x8230734/38/3c` | `ldr w8,[sp,#0xe4]; cmp w8,#3; b.hi err` @ `0x8260b10/14/18` |

- Both checks **dominate both loop heads** in both builds (computed dominator
  sets: True); a BFS from entry to each loop head with either check removed
  finds **no path**.
- Neither count slot is ever written: 10 read sites each, **0 write sites**
  in either function. The value loaded into `w9` at the loop head
  (`0x82307d4` / `0x8260bb0`) is the same value that was checked ≤3. `mov w9,w9`
  zero-extends before `subs x9,x9,#1`, so the loop executes at most 3 times.
- A also has `cbz w9,skip` at the loop head (`0x82307ec`) — B did not "add"
  it. B's two new `b.hs` (`0x8261120`, `0x826128c`) are unsigned-overflow
  guards on an accumulator sum, not loop-count changes.

## 3. Write extent

Loop 1 (`str xzr,[x11,x17,lsl #3]`, `x17 = 3*i`): writes 8 bytes at offsets
`0, 0x18, 0x30` from `x11 = S-0x160` → highest byte `S-0x128`.
Sibling copies use `x12 = x29-0x100 = S-0x110` and `x13 = x29-0xb0 = S-0xc0`,
each touching ≤`0x14` bytes at stride `0x18` → highest byte `S-0x7c`.
All are below `S-0x60` (the saved-register boundary) and well inside the
allocated frame. No caller-frame write, no overwrite of saved `x29/x30`.

## 4. Disposition

STATUS 401's finding should be retracted/downgraded: the loop is **not** an
OOB write on either build, and the 27.3 delta does not weaken any bound. The
genuine 27.3 delta is a `-0x10` frame shrink plus two added overflow guards.

Tooling: `asio_disasm.py` (full function disasm), `asio_cfg.py` (reachability),
`asio_dom.py` (dominators), `asio_path.py` (check-bypass search) — in the
opencode temp dir, reproducible against the two KC paths above.

## 5. Who can reach the loop — dispatch chain (static, 24A446) [S — 2026-11-17]

Resolved after fixing the xref tooling: the kernelcache stores data pointers as
**dyld chained fixups** (auth format bit63=1, `target = 0xfffffff007004000 +
bits[31:0]`, `next` = bits[62:51]×4B). A plain 8-byte search for absolute VAs
finds nothing — the earlier "zero data xrefs" were a scanner bug, not a fact
(sanity check: sel0's fn `0x822ed48` is stored as raw `0x8030bcad0122ad48` at
`0xfffffff007cb3ec8`, and decodes exactly). Decoded xrefs (`asio_chainxref.py`):

```
IOServiceOpen(type) → sel0 @0x822ed48 (connect path; small-offset virtual calls,
                                     sets [this+0xd8] = per-stream member)
sel3 @0x822f12c  (kctriage: scalarIn=11, structIn=var)
  → per-connection obj vtable slot +0x5d8  →  WRAPPER @0x822f8c4
      gate 1: [this+0xd8] != 0, else 0xe00002d9 (kIOReturnNotPermitted)
      gate 2: bl auth-stub 0x8263400 → __auth_got 0x7cb6538 → kernel 0xa94d848
              → this->vtable[+0x298] → kernel 0xa92b13c
              → kernel 0xa8f44f8(sel_arg1)   ; sel scalar arg1 used as a user
                                               pointer, len-capped 0x3fffe
              → this->vtable[+0x228](this, result, sel_arg2) → w0&1 must be set
      tail:   THUNK @0x8230578
              member = [this+0xd8]; obj2 = [member+0x88]
              obj2->vtable[+0xe8]( x0=obj2,
                                   x1 = pacia(0x82305cc)  ← THE LOOP FN,
                                   x2..x5 = selector scalar args )
```

The loop function is **never** `bl`-called and never stored in any vtable
(verified globally across all 256 images, code + decoded data). It is passed as
a PAC-signed **callback ("action")** from the thunk, with the selector's scalar
arguments riding along as `x2..x5`. Slot map (all verified by per-selector
`mov x17,#imm` + chained-decoded vtable entries):

| selector | vtable slot | target fn |
|---|---|---|
| sel1 | +0x5e0 | 0x822f958 |
| sel2 | +0x5e8 | 0x822f860 |
| **sel3** | **+0x5d8** | **0x822f8c4 (wrapper → thunk → loop fn)** |
| sel4 | +0x5f0 | 0x822f9ec |
| sel5 | +0x5f8 | 0x822fa50 |
| sel6 | +0x600 | 0x822fac8 |

Correction to the interim note in this session: sel3 does **not** `bl` the
obfuscated helper `0x823302c` (695 insns, opaque-key arithmetic over a pointer
table at `0x7cb6140`); its only `bl`s are auth stubs (`0x8263310` per-connection
lookup → kernel 0xa8b5144 key-search; `0x8263440`). The earlier "sel3 passes
x2=sp+0xe0 to the helper" attribution was wrong.

Consequence for w9 control: driving the count slot depends on what the
`+0xe8` action-invoker does with `x2..x5` — an open static question, but only
for a client that can pass gate 1+2.

## 6. uid-501 reachability — REFUTED [O + I — 2026-11-17]

- The session-2 claim "ASIOKit is app-openable, receipts
  `results/svcscan_openable_24A446.txt:41`" was a **misread**: line 41 sits
  under `all classes (392)` — the full census — not under `OPENABLE (21)`
  (which ends at IOSurfaceRoot, line 24). Same for
  `campaign_20261116/row01_svcscan_all.txt:37`.
- On-device `selsweep svc=ASIOKit secs=8` this session: **"ASIOKit: cannot open
  (t0..t7)"** — IOServiceOpen fails for every type 0–7 from uid 501.
- Without a user client there is no `this`, `[this+0xd8]` is never populated,
  and no external method (including sel3) can be dispatched. The loop function
  is therefore **unreachable from the app sandbox** on 24A446 by every path
  found: no direct callers (code xref = none), no vtable entry except as a
  thunk-passed callback, and the only chain to that thunk runs through an
  external method of a service the app cannot open.
- Remaining open (needs the device reconnected): the exact per-type IOReturn
  error code from `probe ASIOKit` (0xe00002d9 = privilege gate at
  user-client start vs 0xe00002c7 = no user client for type), and the
  gate-2 arg semantics (what string/entitlement arg1 must name). Neither can
  change the verdict for uid 501 unless the app is granted a privilege it does
  not have.
