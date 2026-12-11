# G14 non-constant-length `copyout` follow-up (2026-11-21)

Static review of the exact A446 kernel with an eligible-path MiPhone
confirmation. This report does not claim an arbitrary kernel read or write.

## Scope

The earlier G14 pass identified 41 stack-source `copyout` sites whose length
was not constant-propagated. The exact kernel is the 24A446 A15 kernel from
`/Users/USER/Downloads/yourfile.ipsw`. The `copyout` target is
`0xfffffff00a3ada3c`.

The review below reads the complete function and the call-site window for each
site. A site is a clean negative only when the copied range is bounded and the
whole range is visibly initialized by direct stores, or when the exact helper
semantics and the copied-range bound are both established. A helper-call
coverage result alone is not promoted to a clean negative.

## Result

Forty of the 41 sites are clean negatives. Thirty-five are direct negatives.
Five are precise helper-backed negatives.

The first direct-negative set is:

| Sites | Bound | Direct evidence |
|---|---:|---|
| `0xfffffff00a2ce86c` | `0x10` | `stp xzr, xzr, [sp, #0x18]` covers the complete source range. |
| `0xfffffff00a3de94c` | `0x10` | `stur q0, [x29, #-0x50]` writes the complete source range. |
| `0xfffffff00a5bdc34`, `0xfffffff00a5bdc90` | `0x10` | `sturh`/`stur` stores cover the full 16-byte source object, including the zeroed 8-byte tail. |
| `0xfffffff00a5ec2b4`, `0xfffffff00a5ef9c8`, `0xfffffff00a630f88` | `4` | Each site stores the complete 4-byte source field before the copy. |
| `0xfffffff00a654624` | `4` | `str w8, [sp, #0x40]` covers the bounded source. |
| `0xfffffff00a695f94` | `4` | `str w8, [sp, #0x3c]` covers the bounded source. |
| `0xfffffff00a698078` | `4` | `str w9, [sp, #0xc]` covers the bounded source. |
| `0xfffffff00a6a0868` | `4` | `str w8, [sp, #0x1c]` covers the bounded source. |
| `0xfffffff00a6fce34` | `0x14` | Stores at `[sp+0x3c, sp+0x50)` cover the `min(input, 0x14)` range. |
| `0xfffffff00a772a94` | `0` effective | `x21` is reset to zero and remains zero on every path reaching this call. |
| `0xfffffff00a772e98` | `0x18` | Entry validation permits only `0x10` or `0x18`; zeroing and field stores cover `[sp+8, sp+0x20)`. |
| `0xfffffff00a7c67d4` | `4` | `str w8, [sp, #0xc]` covers the `min(input, 4)` range. |
| `0xfffffff00a7c7420` | `8` or `0x10` | Both source-layout branches initialize the complete range selected by the matching bound. |
| `0xfffffff00a7d1638` | `0x1c` | Zeroing and field stores cover `[sp+0x58, sp+0x74)`. |
| `0xfffffff00a7f2900` | `0x28` | `str q0`, `stp`, and `str` cover `[sp+0x30, sp+0x58)`. |
| `0xfffffff00a817b3c` | `8` | `str xzr, [sp, #8]` covers the bounded source. |
| `0xfffffff00a817bfc` | `8` | `str x9, [sp, #8]` covers the bounded source. |

The additional direct negatives are:

| Sites | Bound | Direct evidence |
|---|---:|---|
| `0xfffffff00a223eb4` | `0x44` | `stp q0, q0, [sp, #0x40]` and `str wzr, [sp, #0x80]` cover the maximum `[sp+0x40, sp+0x84)` range. |
| `0xfffffff00a46935c`, `0xfffffff00a469768` | `0x50` | The three zero-vector stores cover the complete `[sp+0x40, sp+0x90)` source range. |
| `0xfffffff00a52f210` | `0x74` | The vector and scalar zero stores cover `[sp+0x40, sp+0xb4)`. |
| `0xfffffff00a52f6c0` | `0x80` | Four `stp q0, q0` stores cover `[sp+0x20, sp+0xa0)`. |
| `0xfffffff00a687be0`, `0xfffffff00a687c6c` | `0x1c` | Before either call, halfword stores cover offsets `0..3` and three `stur xzr` stores cover `4..0x1c` of the source object. |
| `0xfffffff00a695970` | `0x10` | `stp xzr, xzr, [sp, #0x40]` and the zero byte at `sp+0x50` cover the bounded source. |
| `0xfffffff00a700aa8` | `4` or `8` | `stur xzr, [x29, #-0x18]` covers the maximum selected range. |
| `0xfffffff00a75a338` | `0x20` | The 32-byte vector zero and terminating byte initialize the `strlen`-bounded source. |
| `0xfffffff00a7d7794` | `4` | The 32-byte vector zero covers the `min(input, 4)` range. |
| `0xfffffff00a7ec898` | `0x30` | The 16-byte and 32-byte vector stores cover the type-3 source range. |
| `0xfffffff00a7ec8d4` | `4` | `stp xzr, xzr, [sp, #0x40]` covers the bounded 4-byte range. |
| `0xfffffff00a7f2d54` | `0x58` | The zero-vector and scalar stores cover `[sp+0x30, sp+0x88)`. |
| `0xfffffff00a8349d4` | `0x10` | `stp xzr, xzr, [sp, #0x10]` initializes the complete source before the copy. |

The precise helper-backed negatives are:

| Sites | Bound | Helper evidence |
|---|---:|---|
| `0xfffffff00a38b534` | `0x400` | `aa84ee0` is called with destination `sp+0x90` and length `0x400`; the copied length is checked as `<=0x400`. |
| `0xfffffff00a50471c` | `0x7d0` | `aa84ee0` initializes the source tail with `0x7cc` bytes; the preceding 4-byte store completes the maximum `0x7d0` source. |
| `0xfffffff00a652f74` | `0x1a8` | `a61b304` initializes the complete `sp+0x30` buffer through `0x1a8`, matching the bounded copy length. |
| `0xfffffff00a75246c` | `0xff` | `aa84ee0` zeroes `sp+0x40` for the checked `x20 < 0x100` length immediately before the copy. |
| `0xfffffff00a756750` | `0x1d0` | `a756360` zeroes the source from `sp+8` through `sp+0x1d8`, matching the fixed table-selected maximum. |

The one remaining site was resolved by a second static pass and an eligible
device call:

```text
0xfffffff00aa46ba4
```

This site is in function `0xfffffff00aa46834`. The function passes
`sp+0x40` and `sp+0x48` as stack-backed output pointers to an indirect
`blraa` callback. Those two slots are zeroed before the callback.

The later `copyout` at `0xfffffff00aa46ba4` is guarded by
`tbnz w9, #0, 0xfffffff00a46ba0`, where `w9` comes from the fresh staging
object's halfword at offset `0x34`. The allocation path at
`0xfffffff00a7f1e8c` writes `strh wzr, [x19, #0x34]` and zeroes the adjacent
object fields. The following `0xfffffff00a2ce64c` call cannot set that bit on
this path: its optional callback pointer at object offset `0xd8` is inside the
zeroed range, and the helper has no store to offset `0x34`. The guard therefore
takes the `aa84d30` bounded `memcpy` path, not the `copyout` path. The
indirect callback can return status and output pointers, but it cannot make
this `copyout` site reachable through this caller shape.

The exact eligible caller was then exercised with
`F_ADDFILESIGS_FOR_DYLD_SIM` (command 83) against the Apple-signed
`/usr/lib/dyld` on MiPhone. Five fresh launches returned `rc=0`, `errno=0`,
the documented end offset, and an unchanged canary tail. The ad-hoc probe
executable and `/dev/null` were rejected with `EBADEXEC` and preserved their
canaries; a directory control returned `EISDIR` and also preserved its
canary. The process exited 0 on every launch.

This is a clean negative for `0xfffffff00aa46ba4`. It is not a positive and
does not establish a controlled kernel read or write.

## Grade

**All 41 non-constant-length sites are clean negatives.** The follow-up audit
reclassified 40 sites by direct stores or exact helper semantics, then
resolved `0xfffffff00aa46ba4` by the guarded-path proof above and five fresh
MiPhone launches. It did not find a clean positive in this 41-site class. A
separate SP-aware follow-up reached all 75 previously skipped sites and found
two bounded `csops` stack-copyout positives. The broader G14 dynamic
complement remains open, and no controlled kernel read or write was
demonstrated.

Next work is the broader dynamic complement outside these resolved static
subsets.

