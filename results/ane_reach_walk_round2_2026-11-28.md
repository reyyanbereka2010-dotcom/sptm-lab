# Reachability walk round 2 — the symbolIndex table-index consumer is unreferenced on 24A446

<!--
[INPUT]: lab/kc/ane_reach.py with table-run modelling (adrp+add bases, direct and
         indexed `ldr [xTable, xIdx, lsl #k]` dispatch loads), UC closure, per-function
         closures from the load path, and the reverse entry-point analysis.
[OUTPUT]: this receipt; updated pin/ledger status for the ANE lead.
[POS]: round-24 — closes the reachability question for the ANE symbolIndex lead with a
       negative answer on the device build: the consumer that indexes kernel tables with
       the file-controlled symbolIndex is not referenced by any code path in the image.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed` (device build). No device operation.

## 1. What round 2 added

`lab/kc/ane_reach.py` now models the dispatch idiom: `adrp+add` table bases, pointer
words grouped into contiguous table runs, and both direct (`ldr xN,[base,#off]`) and
indexed (`ldr xN,[base,idx,lsl #k]`) loads from those runs as call edges. Edge census:
2,899 functions with out-edges, 6,845 function-level edges.

## 2. Result [O]

```text
UC seeds after fn-mapping: 18        UC closure: 207 functions
makeKernelCopyOfProgramInfo         in closure: True
0x89410d4 (mapping lookup consumer) in closure: True
0x8973ad8 / programLoadFromMachuFile / live pair 0x8972c58  in closure: False
```

Per-function closures, all checked against the live pair:

| seed | closure size | reaches 0x8973ad8 / 0x896be68 / 0x8972c58 |
|---|---|---|
| `makeKernelCopyOfProgramInfo` | 2 | no / no / no |
| `0x89809f0` | 4 | no / no / no |
| `0x89410d4` | 24 | no / no / no |
| UC slot [172] function `0x8a022d8` | 176 | no / no / no |

## 3. The one candidate inbound reference is spurious [O]

Reverse reachability from the live pair yields exactly one pointer word,
`0xfffffff007dc83b0 → 0xfffffff008973c60`. That target is **inside** the function
`0x8973ad8` (no `pacibsp` at `0x8973c60`), so the word is not a valid vtable slot — it is
data that decodes as a text offset under the KC low-30-bit encoding. With it rejected,
the live pair and the standalone pair both have **zero** genuine static references in the
image: no `bl`/`b`, no valid vtable or GOT slot, no `adrp+add`, no `movz/movk`, no
dispatch-table entry.

## 4. Verdict

**On the device build, the code that indexes kernel tables with the file-controlled
`symbolIndex` is unreferenced.** What the app can reach is the program-info copy
(`makeKernelCopyOfProgramInfo`) and a mapping consumer that uses `symbolIndex` only as
lookup keys (`0x89410d4`, reads and compares, no stores). Whatever the CVE's reachable
surface is, it is not the sites I localised: those are dead in this build (which also
explains why Apple's fix landed in functions with no callers).

Consequences:

- The ANE symbolIndex lead is **not** a usable target for the model-mutation trigger
  campaign on 24A446 — a trigger would exercise dead code.
- If the same holds on 27.2, the fixed standalone functions are dead there too, which
  means the fix's protective value on this build family is unproven — but that is a
  separate question and NOT claimed as a vulnerability.
- Residual gap in the graph: kernel-text dispatch through
  `IOUserClient::externalMethod(selector, dispatchTable, …)` calls kext functions from
  kernel text. That idiom is visible only as pointer-word entry points, which the reverse
  analysis already enumerates — and none of them lands on the live pair.

## 5. Consequence for the campaign

The trigger campaign must target a *reachable* consumer. Next steps, in priority order:
(1) re-run the record-math pattern census without the `0xb40/0x204/lsl #9` keying — look
for `symbolIndex`-shaped indexing with other strides inside the 207-function UC closure;
(2) if nothing turns up, the ANE family is closed for this build and the campaign moves
to another lead.

## 6. Reproduce

```sh
~/pwnenv/bin/python lab/kc/ane_reach.py --uc
~/pwnenv/bin/python lab/kc/ane_reach.py 0xfffffff008972c58
```
