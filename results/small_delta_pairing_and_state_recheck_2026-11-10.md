# Small kernel-delta pairing and state-store recheck — 24A446 → 24B119

Target: iPhone14,6 / A15 / iOS 27.0.1 (24A446).  This pass checked two
compact candidates emitted by the full kernel delta scan.  It used exact
function boundaries from `LC_FUNCTION_STARTS`, AArch64 disassembly, direct
`bl` scans, and a bounded chained-pointer low-32-bit reference scan.  No
device trigger, crash pressure, memory corruption, or credential operation
was performed.

## 1. `0xfffffff00a7480c8 → 0xfffffff00a78b5d0`

### Verdict: matcher artifact, not a patch

The candidate scanner paired A446 `0xfffffff00a7480c8` with B119
`0xfffffff00a78b5d0` because B119 inserted a new helper immediately before
the old helper.  The actual corresponding B119 function is
`0xfffffff00a78b6c8`.

Evidence:

| comparison | A446 instructions | B119 instructions | mnemonic delta |
|---|---:|---:|---|
| scanner's pairing (`a7480c8 → a78b5d0`) | 60 | 62 | `add+2, adrp+2, cbz+2, bl+1, ldrb+1, b.ls+1, strb+1` |
| exact function pairing (`a7480c8 → a78b6c8`) | 60 | 60 | none |

The inserted B119 function at `0xfffffff00a78b5d0` is a length-aware
`proc_getcdhash_with_length`-style helper: it checks a non-null length
parameter, bounds the returned length, writes one byte to that caller-provided
length pointer, and then calls the existing internal hash-producing path.
That is an API/helper addition, not an A446 memory-safety regression.  The
old helper is preserved at `0xfffffff00a78b6c8` with the same instruction
mnemonic sequence as A446.

No KRW implication.

## 2. `0xfffffff00a91bb1c`, `0xfffffff00a91bbc8`, `0xfffffff00a91bc74`

### Verdict: internal state normalization; no arbitrary write

Each A446 function is 43 instructions.  Each B119 counterpart is 44 and
adds the same sequence after loading the nested object:

```text
ldr   x12, [x8, #8]
and   x12, x12, #0xfffffffffffffeff
str   x12, [x8, #8]
```

Here `x8` in B119 is loaded from `[x0 + 0x18]`; the store therefore clears
bit 8 of the nested object field at `[x0 + 0x18] + 8`.  The remaining stores
write fixed fields at offsets `+4`, `+0x1c`, `+0x2c`, and `+0x34` relative to
the object-derived `x19`.  The callback target is authenticated and invoked
through `blraa x2, #0xe4fe`; the target is not formed from a user address in
the inspected slice.

The three functions have no direct A446 `bl` callers in the repository's
call-index, and the bounded non-text low-32-bit chained-pointer scan found no
decoded direct table reference to their A446 addresses.  That leaves an
indirect dispatch/vtable route unresolved, but it does not establish that a
sandboxed app controls `x0`, `[x0+0x18]`, or the callback target.  The new
store is a fixed-field read-modify-write, not an arbitrary kernel destination
or value-controlled write.

## Device decision and frontier

MiPhone testing was not justified: neither candidate exposes a concrete
app-openable service, selector, or benign input that would distinguish the
static conclusions.  A new selector sweep would add no evidence and would
repeat already-closed coverage.

```text
new attacker-controlled kernel destination: none
new attacker-controlled kernel value: none
kread backend: NONE
kwrite backend: NONE
uid-0: not observed
```

These closures do not change the active frontier.  The confirmed decmpfs
disclosure remains read-only, the IOSurface selector-17 item remains a
reachable but unweaponized lifecycle/UAF candidate, and no candidate has yet
demonstrated both arbitrary kernel address and arbitrary value control.
