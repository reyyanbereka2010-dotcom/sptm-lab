# ipc index field — object type and writer audit: blocked on symbols

<!--
[INPUT]: lab/kc/kernel-24A446.decompressed; fn 0xa20b788 (single caller of the free path),
         windows at 0xa20bfa0-0xa20c090 and 0xa20c080.
[OUTPUT]: this receipt; the ipc lead's residual marked BLOCKED (needs symbols or a device
          oracle), not "open".
[POS]: round-28 — records what the type/writer audit could and could not establish, so the
       lead is not re-walked and the blocker is explicit.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed` (device build, `nsyms=0`). No device operation.

## 1. What the data flow shows [O]

```asm
0xa20bfb0  mov   x5, x26          ; x26 = an object passed to bl 0xa21d968 (kind arg w4=1)
0xa20bfe0  mov   x27, x26         ; x27 <- that object
0xa20c074  ldr   x24, [sp, #0x70] ; x0 argument of the free call (the space: its +0x68 is the table)
0xa20c07c  bl    0xa21436c
0xa20c080  ldr   w26, [x27, #0xc] ; <<< the index: u32 at +0xc of the object in x27
0xa20c084  str   w26, [sp, #0xd0]
...
0xa20c28c  mov   x0, x24          ; space
0xa20c290  mov   x2, x26          ; index = that u32
0xa20c29c  bl    0xa214eac        ; free path -> unchecked ×16 indexing
```

The object reaches the function as the 5th argument of an ipc helper
(`bl 0xa21d968` with `w4` in {1,2,3}, an ipc-right-style conversion), and its `+0xc`
field is a 32-bit value used directly as the request-table index.

## 2. What could not be established [—]

- **The object type at `x27`.** The kernel is stripped (`nsyms=0`), no RTTI, no strings on
  this path, and the field offset `+0xc` is compatible with several ipc structures
  (`ipc_port`'s small counters, `ipc_kmsg`, or space bookkeeping). Naming it from
  instruction shape alone would be a guess, and a guess here would contaminate every later
  step of the campaign.
- **The writer audit.** "Every writer of `+0xc` of an untyped object" is not a well-defined
  query on a 15,728-function image: it degrades to "every `str w?, [x?, #0xc]` anywhere",
  which is thousands of sites with no type discrimination. Doing it would produce noise,
  not a verdict.

## 3. Consequence

The ipc lead stays **race-only / unproven**, and its residual is now **BLOCKED** rather
than open: advancing it needs one of

1. **symbols** for this build (the iOS 27.0.1 `24A446` KDK or a `kernel.release.t8110`
   dSYM, UUID `DC15DBFE-CEAA-3968-BF5F-C5B5C3587577`) — which would name `0xa20b788`,
   the object type, and its field, making the writer audit mechanical;
2. a **device oracle** that tolerates a possible panic (forbidden by the operator's
   no-reboot rule);
3. a different, deterministically reachable surface.

No store has been driven; `address_select_implemented` stays `[]`.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a20bfa0 60
```
