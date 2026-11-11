# NECP `+0x5a0/+0x5a8` TLV walker: 24B119-only consumer, A446 producer is bounded (negative, 2026-11-11)

Read-only static work on `lab/kc/kernel-24A446.decompressed` and
`lab/kc/kernel-24B119.decompressed`, apfs/necp kernel text, capstone via
`venv`. No device run.

This records the NECP lead as a **confirmed negative**: the `+0x5a0/+0x5a8`
length/buffer pair is a bounded message buffer in 24A446, and the code that
would consume it unboundedly exists only in 24B119.

## 1. A446 has no TLV walker

`necp_session_action` `0xfffffff00a51f4f4` (248 instructions, A446) contains
**zero** references to `+0x5a0` or `+0x5a8`:

```
$ grep -cE "#0x5a0\]|#0x5a8\]" .analysis/necp/A446_resolver.txt
0
```

The 24B119 counterpart `0xfffffff00a5608e0` (448 instructions) adds the walker:

```
0xa560bbc  ldr w23, [x27, #0x5a0]     ; length
0xa560bd4  ldr x20, [x27, #0x5a8]     ; buffer
```

So the consumer shape that motivated the lead is 24B119-only. In A446 there is
no reader of the pair on the session-action path.

## 2. The A446 producer is range-checked

`necp_client_action` `0xfffffff00a52a0dc`:

```
0xa52a158  sub  x8, x26, #0x801
0xa52a15c  cmn  x8, #0x800            ; skip unless 1 <= x26 <= 0x800
...
0xa52a1ac  str  x0,  [x19, #0x5a8]    ; buffer
0xa52a1b8  str  x26, [x19, #0x5a0]    ; length
```

The buffer comes from `0xfffffff00a244988` (descriptor `0xfffffff007c6ee68`,
length `x26`), freed at `0xfffffff00a245000`. Length is therefore constrained
to `[1, 0x800]` at the only store site.

## 3. All A446 consumers are bounded at least as large

Three call sites load the pair and hand it to helpers:

| site | callee | destination bound |
|---|---|---|
| `0xa52a520` | `0xa5214cc` | `0x830`-byte stack buffer, `memset(sp+0x278, 0, 0x830)` at `0xa52a514` |
| `0xa52ad0c` | `0xa53ae2c` | smaller consumer, same length |
| `0xa52af50` | `0xa53b09c` | same length |

`0x830 >= 0x800`, so even the maximum permitted length fits the widest
destination. `+0x5a0` is loaded as `w2`/`w1` (32-bit) at each site,
consistent with the `[1,0x800]` producer bound.

## 4. Result

* A446: single writer, length `[1,0x800]`, destinations `>= 0x800`. No OOB.
* The unbounded TLV walker is a 24B119 addition; it cannot be exercised on
  24A446 because the code does not exist there.
* **NECP lead closed negative.** Do not revisit without a new producer or a
  B119-targeted build.
