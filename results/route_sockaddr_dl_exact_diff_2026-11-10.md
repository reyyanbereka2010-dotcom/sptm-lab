# Route-socket `sockaddr_dl` exact diff — A15 / 24A446 → 24B119

## Scope

This pass follows the small core-kernel delta at
`0xfffffff00a4baeac` (A446) and its B119 counterpart
`0xfffffff00a4fbe90`. It is static and
non-destructive. No crafted route message, crash pressure, kernel-memory
corruption, or credential change was used.

## Exact changed logic

The A446 body parses a variable-length link-layer address. It already checks
the base/end arithmetic around the input and rejects when the helper-produced
length at `[sp+8]` does not equal the `sdl_alen` byte at `sockaddr+6`:

```text
ldr x2, [sp, #8]
ldrb w9, [sockaddr, #6]
cmp x2, x9
b.ne reject
```

The corresponding B119 body changes that relation to an upper-bound check and
adds a residual-length path:

```text
ldr x20, [sp, #8]
ldrb w9, [sockaddr, #6]
cmp x20, x9
b.hi reject
...
subs x1, x8, x20
b.ls reject
...
```

The B-side path then repeats the destination/source range and wrapped-add
checks before the remaining copy/parse operation. Both builds retain the
outer `0xff`-window checks and the internal failure/assertion path.

## Caller and boundary

The A446 function has three direct callers at:

```text
0xfffffff00a4c6df8
0xfffffff00a4c6e24
0xfffffff00a4c9d80
```

Those callers are in the route-socket cluster and pass an internal temporary
buffer/length context. The call graph confirms the function is not itself an
IOKit userclient method or an arbitrary kernel-address writer. The repository
does show that a sandboxed helper can open `PF_ROUTE`/`sock:route:raw`, but the
specific malformed-message parser reachability was not tested here.

## Assessment

The A/B delta is consistent with parser hardening for a shorter or
inconsistent link-layer length and a possible subtraction/range error in the
old residual path. However, the old equality check means the current static
evidence does **not** prove that A446 performs an out-of-bounds read or write:
the exact malformed input and the helper's returned length are still
unresolved.

The stores visible in the audited body target parser/output state and internal
buffers. No attacker-controlled kernel destination, function pointer, or
credential field is present. This is therefore a useful small kernel-memory-
safety lead, not a kread/kwrite candidate.

## Verdict

**Likely security hardening; old bug class unresolved; no KRW sink shown.** A
single well-formed route-message reachability probe could establish whether the
call path is app-reachable, but it would not by itself validate memory
corruption. No MiPhone run was justified for the KRW objective.
