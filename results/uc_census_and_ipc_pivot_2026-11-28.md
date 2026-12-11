# UC-closure index census — no reachable symbolIndex consumer; ANE family closed; pivot to the ipc assert wave

<!--
[INPUT]: lab/kc/uc_index_census.py (data-dependent store-index census with address
         lineage and a positive control), lab/kc/ane_reach.py (207-function UC closure),
         __DATA_CONST,__assert sections of both pinned kernelcaches.
[OUTPUT]: this receipt; the ANE lead closed; the ipc assert-wave pivot with its first
          measured artifact (241 → 257 assert records).
[POS]: round-25 — answers "is any symbolIndex-shaped consumer reachable?" (no) and names
       the next reachable write-surface lead with a both-build measurement.
-->

Date: 2026-11-28
Images: `lab/kc/kernel-24A446.decompressed` (device), `lab/kc/kernel-24B119.decompressed` (fixed).
No device operation.

## 1. Census: data-dependent store indices in the 207-function UC closure [O]

`lab/kc/uc_index_census.py` asks, without any stride keying: is a store addressed as
`base + idx*scale` where `idx` came from a **memory load** (data-dependent), not an
induction counter? It tracks value lineage (`ldr` → `load`) *and* address lineage
(`add xA, xBase, xIdx, sxtw` → `addr`), which is the shape the ANE storeback uses.

Result inside the UC closure:

```text
UC closure: 207 functions
data-dependent store indices: 2 in 2 functions
   fn 0x89c3da4  store 0x89c3fec  str xzr, [x17]   guarded
   fn 0x8a7e158  store 0x8a7e304  str xzr, [x0]    guarded
```

Both are the **same bounded hash-bucket idiom**, read at instruction level:

```asm
and  x16, x16, x12      ; bucket mask
cmp  x16, x8 ; b.eq     ; bucket match
ldr  x16, [x14, #8]     ; chain head
udiv/msub               ; modulo into range
cmp  x1, x8 ; b.eq
str  xzr, [x17]         ; zero-store into the bucket
```

The index is masked (`and`) and compared before use; the stored value is `xzr`. Not a
caller-addressed store, not a symbolIndex-shaped consumer.

## 2. Two zero-by-construction defects caught by the control (recorded)

The first run reported 0 hits. The positive control (the known ANE storeback
`0x89cf3d0`) also reported 0, exposing two defects before any result was quoted:

1. **address lineage missing** — stores through a computed address
   (`add xA, xBase, xIdx, sxtw` → `str [xA]`) were invisible;
2. **`csel` killed the lineage** — the PAC poison select (`csel xA, xA, x16, eq`) was
   treated as a write that clears the tracked register.

After both fixes the control flags `0x89cf3d0` plus its sibling `0x89cf3a4` (exit 0), and
the census's 2 hits become quotable.

## 3. Verdict: the ANE family is closed for this build

No reachable symbolIndex-shaped consumer exists in the UC closure; the only consumers are
unreferenced dead code (rounds 23–24). The ANE lead is closed with this evidence:

- the write sites exist and are both-build verified, but are unreachable on 24A446;
- the UC-reachable ANE surface copies file bytes into kernel memory and reads mapping
  records only as lookup keys.

## 4. Pivot: the XNU ipc assert wave (CVE-2026-112507 family)

Next lead, from the same advisory board: the `ipc_port` request-table wave — 27.2 adds
asserts in `ipc_port.c`/`ipc_right.c`/`ipc_importance.c`, and the advisory line is
"write kernel memory" (a free-path OOB write). It is app-reachable by nature (any task
creates ports and sends messages).

First measurement on my images [O]: the `__DATA_CONST,__assert` section grows from
**242 records (24A446, 0xf14 bytes) to 258 (24B119, 0x1018 bytes)** — 16 new asserts in
27.2. Five of the new assert strings are ipc-related:

```text
ipc_importance.c
ipc_notify.c
ipc_object_copyout_dest: strange rights
ipc_right_terminate: strange type
pol->pol_movability == IPC_MOVE_POLICY_NEVER
```

(The assert record includes the line number in its second word; a full string decode is
noisy because some records hold inline values, so only string-shaped records were
compared.)

Next steps: xref those new assert strings from 24B119 code to their functions, diff the
same functions against 24A446, and read the missing check — the standard fix-diff
localization, now on the ipc surface.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/uc_index_census.py --control 0xfffffff0089cf3d0 0xfffffff0089cf3d0
~/pwnenv/bin/python lab/kc/uc_index_census.py --top 24
```
