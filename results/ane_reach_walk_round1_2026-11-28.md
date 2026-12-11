# Reachability walk round 1 — UC-reachable program-load chain; store-shaped code behind a separate vtable

<!--
[INPUT]: lab/kc/ane_reach.py (closed call graph: bl/b edges + __DATA pointer words
         + adrp+ldr dispatch edges), H11ANEInUserClient vtable 0xfffffff007dcde18,
         the 74-function record-math pattern census.
[OUTPUT]: this receipt; lab/kc/ane_reach.py (--uc mode, path printing).
[POS]: round-23 — the app-side entry points into the program-load machinery are
       identified with concrete hop chains; the store-shaped functions are NOT yet
       in the UC closure; the closure's known under-approximation is stated.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed` (device build). No device operation.

## 1. Graph construction (and the two defects fixed on the way)

Edges: direct `bl`/`b` between functions; every `__DATA_CONST`/`__DATA` 8-byte word that
decodes (KC low-30-bit encoding) to a text VA as a function pointer; plus `adrp+ldr`
loads of such pointer words as indirect call edges. Entries: `pacibsp` only — counting
`bti c` words as entries shattered the graph into landing-pad fragments (closure
collapsed to the seed set; found by observing a 204-function "closure").

## 2. UC-reachable pattern functions [O]

Forward closure from the 203 `H11ANEInUserClient` vtable methods reaches 212 functions,
of which **4** carry the record-math pattern:

| function | pattern sites | path from the user client |
|---|---|---|
| `0x8980664` `makeKernelCopyOfProgramInfo` | 3 | **UC slot [172]** (`0x8a022d8`) → `0x89fb3bc` → `0x89fb524` → `0x89c3da4` → `0x89b3efc` → `0x89809f0` → `0x8980664` (6 hops) |
| `0x89410d4` | 7 | **UC slot [191]** (`0x8a029d0`) → `0x89fed30` → `0x89c09a0` → `0x89c07d4` → `0x89410d4` (4 hops) |
| `0x89809f0` | 3 | same chain as `makeKernelCopyOfProgramInfo` (5 hops) |
| `0x8954990` | 1 | UC slot [172] chain, 10 hops |

So the app-reachable surface includes the function that copies the file's program-info
records into kernel memory (`makeKernelCopyOfProgramInfo`) — the file-controlled
`symbolIndex` bytes do reach kernel memory through a user-client path.

## 3. What the UC-reachable pattern functions do with symbolIndex [O]

`0x89410d4` reads the `+0x204` mapping array and the `proc*0xb40` records, but only as
**lookups** (`ldr w10,[x12]; cmp w10, w21; b.eq` / `ldr w8,[x8,x24,lsl #2]; cmp w8, w21;
b.ne` — find-the-matching-entry), no stores in the region. The write-shaped code is
elsewhere.

## 4. The store-shaped functions are behind a separate dispatch [O]

Reverse reachability from the live copy:

```text
0x8972c58 (live mapping copy)      <- bl 0x896be68 (programLoadFromMachoFile)
0x896be68 (programLoadFromMachoFile) <- 0x8973ad8 (indirect, pointer-word) and 0x89746ac
0x8973ad8 <- no bl callers; entry point = vtable slot 0xfffffff007dc83b0 -> 0x8973c60
```

That vtable slot is NOT in the `H11ANEInUserClient` vtable. The standalone
`processInput/OutputBufferMappingInfo` functions remain unreferenced.

## 5. Known under-approximation (the walk is not finished)

The closure misses **indexed loads from dispatch tables** (`ldr xN, [xTable, xIdx, lsl #k]`
— the classic `IOExternalMethodDispatch` selector lookup). Until table-region loads are
modelled, the UC closure can only grow; the live pair's absence from it is NOT yet a
negative verdict. Round 2 of the walk: model adrp+add table bases and indexed loads,
then re-ask whether slot chains reach `0x8973ad8`/`0x8972c58`.

## 6. Reproduce

```sh
~/pwnenv/bin/python lab/kc/ane_reach.py --uc
~/pwnenv/bin/python lab/kc/ane_reach.py 0xfffffff008972c58
```
