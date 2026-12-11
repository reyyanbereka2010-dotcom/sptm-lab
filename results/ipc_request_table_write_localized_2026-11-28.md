# ipc request-table free-path OOB write — localized and both-build verified on MY images

<!--
[INPUT]: lead fingerprints from https://github.com/Ping-2o/duper-cves (09_kernel_uaf §1b site 2);
         lab/kc/kernel-24A446.decompressed / kernel-24B119.decompressed;
         PAC diversity constant 0xb9dc fingerprint + instruction-level comparison.
[OUTPUT]: this receipt; the ipc lead updated with localized A/B sites.
[POS]: round-26 — the second write-side lead of the session, localized on the device build
       with a clean 27.2 gate. Unlike the ANE lead, this surface is Mach-IPC reachable.
-->

Date: 2026-11-28
Images: `lab/kc/kernel-24A446.decompressed` (device, xnu-13432.2.10~2), `lab/kc/kernel-24B119.decompressed`.
No device operation.

## 1. Localization method

The per-space port-request table is identified by its PAC fingerprint
(`movk x17, #0xb9dc, lsl #48` + `autda x16, x17` + `ldr x16, [x17, #0x68]!`). A raw-word
scan for the `movk` encoding (`0xf2f73b91`) finds **10 sites in each build**, mapping 1:1
between the builds. The free-path body was then located by instruction pattern.

## 2. The vulnerable site on 24A446 [O]

Function `0xfffffff00a214eac`, free path at `0xfffffff00a2150b0`:

```asm
0xfffffff00a2150bc  ubfiz  x11, x2, #4, #0x20   ; idx*16
0xfffffff00a2150c0  add    x11, x11, #0x10      ; idx*16 + 16
0xfffffff00a2150c4  add    x12, x8, x10, lsl #4 ; table + idx*16      <- UNCHECKED
0xfffffff00a2150c8  eor/tst/movk x12,#0xc8a2    ; PAC arm of x12
0xfffffff00a2150d8  cmp    x11, x9              ; the bound IS computed …
0xfffffff00a2150dc  csel   x10, xzr, x12, hi     ; … and DISCARDED into x10
0xfffffff00a2150e0  ldr    x9, [x12]             ; OOB READ  through x12
0xfffffff00a2150e4  ldr    w11, [x8, #8]
0xfffffff00a2150e8  str    w11, [x12, #8]        ; OOB WRITE through x12
0xfffffff00a2150ec  str    xzr, [x12]            ; OOB WRITE (16-byte slot head zeroed)
```

That is byte-for-byte the shape the lead reports for A435 (`…ab86d3c` family), on my
build, in the function that is the free path of the port-request table.

## 3. The fixed site on 24B119 [O]

Function `0xfffffff00a254ed4`, same path at `0xfffffff00a255174`:

```asm
0xfffffff00a25513c  movk   x17, #0xb9dc, lsl #48
0xfffffff00a255140  autda  x16, x17
0xfffffff00a255144  cbz    x16, …               ; ipr != NULL trap (new)
0xfffffff00a255174  ubfiz  x9, x2, #4, #0x20
0xfffffff00a255178  add    x9, x9, #0x10
0xfffffff00a25517c  cmp    x9, x10              ; table size
0xfffffff00a255180  b.hi   #0xfffffff00a2551dc  ; -> trap block (new)
0xfffffff00a255184  mov    w10, w2
0xfffffff00a255188  add    x9, x8, x10, lsl #4   ; table access only AFTER the check
```

The trap block is the compiler-encoded `brk #0xbffc` with an assert record reference
(`adrp x8, 0xfffffff007c7b000; add x8, x8, #0xda0` → record `0xfffffff007c7bda0`), i.e.
`ipc_port.c` line 40/41 in the lead's numbering.

Corroborating census: `str xzr, [x12]` occurs **14 times in 24A446 and 13 in 24B119** —
the A-only occurrence is exactly this free-path store, confirming the body was rewritten
around the new gate.

## 4. What this gives the campaign

- A **caller-addressed kernel write** exists on the device build at
  `0xfffffff00a2150e8/0xa2150ec`: write of a table-global `w11` and a zero qword at
  `rq_table + idx*16 (+8)`, with `idx` a 32-bit value and **no bound check**.
- The index is not directly attacker-supplied: it is the index the caller holds for this
  request-table slot (the lead's hypothesis: a stale saved index vs. table realloc — a
  race, not a straight-line input).
- The surface is Mach-IPC reachable from an app (ports + notification registration); no
  entitlement is involved in the port-request table paths.
- **Not yet**: a way to make `idx ≥ table_entries` deterministically. That is the
  remaining question before any device attempt, and the reason no store has been driven.

## 5. Next steps

1. Read the two callers that pass an index into this free path and determine whether any
   path passes an index that can exceed the live table size without a race (e.g. index
   from a user-visible port name whose table was reallocated smaller).
2. If only the race remains, decide whether a device attempt is acceptable at all: a
   failed race writes nothing, but an out-of-range success writes 16 bytes at
   `table + idx*16` where `idx` is uncontrolled beyond the caller's stale value — a panic
   is possible, and the operator's no-reboot rule forbids it.

## 6. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a2150b0 18
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24B119.decompressed 0xfffffff00a255130 28
```
