# ipc free-path caller trace — single caller, kernel-owned index, no race-free OOB

<!--
[INPUT]: lab/kc/kernel-24A446.decompressed; free path fn 0xfffffff00a214eac and its
         callers (bl/b scan); instruction-level windows at the call site.
[OUTPUT]: this receipt; ipc lead status updated to "race-only".
[POS]: round-27 — answers the round's question: can the index exceed the live table
       without a race? Single caller, index loaded from a kernel structure field.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed` (device build). No device operation.

## 1. Caller census [O]

```text
callers of the free-path function 0xa214eac: 1
  bl 0xa214eac at 0xa20c29c, inside fn 0xa20b788 (1044 insns)
```

The call site:

```asm
0xa20c1b8  ldrh  w8, [x24, #0x38]
0xa20c1bc  ldrh  w9, [x24, #0x3a]
0xa20c1c0  cmp   w8, w9
0xa20c1c4  b.hs  #0xfffffff00a20c28c     ; taken -> the OOB-capable path
...
0xa20c28c  mov   x0, x24                 ; table/space argument
0xa20c290  mov   x2, x26                 ; <<< the request-table index
0xa20c294  ldr   x3, [sp, #0x20]
0xa20c298  ldr   w4, [sp, #0x3c]
0xa20c29c  bl    0xfffffff00a214eac      ; free path: csel-discarded bound + OOB r/w
```

## 2. Where the index comes from [O]

`x26` on this path is defined at `0xa20c080`:

```asm
0xa20c080  ldr   w26, [x27, #0xc]        ; 32-bit field of a kernel object
0xa20c084  str   w26, [sp, #0xd0]
0xa20c17c  cbz   w26, #0xfffffff00a20c2b8 ; only a NULL check before use
```

No other definition of `x26` reaches the call site (the other defs —
`0xa20c1f4 mov w26,#-0x10000000`, the memcpy-path defs — are on different branches).
So the index is **kernel-recorded state**: a u32 field at `+0xc` of the object in `x27`,
which is the per-space/per-port request-table bookkeeping. It is not derived from user
arguments anywhere on this path.

## 3. Verdict [O/I]

- **No race-free path to `idx ≥ table_entries` was found.** The index the free path
  consumes is a stored kernel field, not a user value; the only checks on it before use
  are `cbz` (NULL) and the `ldrh/ldrh` comparison at `0xa20c1c0`, which compares two
  other fields of the same object.
- Therefore an out-of-range index requires the stored index to disagree with the table's
  current capacity — i.e. the stale-index/realloc race the lead hypothesised. That matches
  the advisory wording ("improved bounds checking" / UAF-adjacent) and the absence of any
  new *input-validation* string in the 27.2 fix (the fix is a trap).
- Residual, named: the object type at `x27` and every writer of its `+0xc` field were not
  audited this round; a writer reachable from user data would change the verdict. That is
  the next static step if this lead is pursued further.

## 4. Consequence

The ipc request-table write is **race-only** on this build: reachable from an app
(Mach IPC), but not deterministically triggerable from a static path. A device attempt
would be a race whose out-of-range success writes 16 bytes at an uncontrolled
table-relative address and can panic → reboot, which the no-reboot rule forbids.
`address_select_implemented` stays `[]`; no store has been driven.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a20c1b0 40
```
