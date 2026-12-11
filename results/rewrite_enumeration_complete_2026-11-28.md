# Rewrite-aware enumeration complete — one vm-context pair, already read

<!--
[INPUT]: lab/kc/rewrite_pair.py, KDK name map (3,183 A-side names).
[OUTPUT]: this receipt — the pending step is finished; the yield is one pair, already classified.
[POS]: round-40 — closes the rewrite-aware enumeration and states its coverage limit.
-->

Date: 2026-11-28
No device operation.

## 1. Result [O]

```text
rewrite-aware candidate pairs (identical caller context)   373
with a vm_map_* / vm_page_* / vm_object_* caller             1
   A 0xfffffff00a31dbcc (54) ↔ B 0xfffffff00a35e4f4 (57)   Δ +3   caller: _vm_map_create_with_page_shift
```

That single pair is the one read last round: **bodies identical**, and the three-instruction
delta belongs to the adjacent helper, which gained a state/type bound
(`ldrb w8,[x0,#0x2c]; cmp w8,#0xe; b.hs`) — not a shared-lock saturation.

So the enumeration is **complete and yields no new vm-context candidate**.

## 2. Why the channel is thin here [O]

The caller-context channel can only see a vm caller **if that caller is named**. The KDK names
3,183 of 15,728 A-side functions (20%); the rest are unnamed, so a rewritten vm function whose
callers are themselves unnamed is invisible to the filter. That is the binding limit, not the
pairing logic.

Ways past it, none available now:

- more names (the same KDK limitation as everywhere else in this session),
- caller-context expressed structurally instead of by name (e.g. "callers include a function
  that touches `kernel_map`"), which needs the `vm_map` globals identified first,
- or the source/KDK/bytes for `13432.2.10` — the standing block.

## 3. CVE-2026-84495/112474 — final status for this session

**Not localized.** Recorded route by route:

| route | outcome |
|---|---|
| mnemonic-sequence pairing | 459 changed functions; best candidate refuted (identical saturation in both builds) |
| RMW-adjacent insertions | 61 blocks, all noise or pre-existing checks |
| rewrite-aware caller-context pairing | 373 pairs; one vm-context pair, bodies identical |
| source / KDK / reporter bytes | unavailable on this machine (user-gated) |

The `mach_vm_*` driveability question therefore remains unanswered, and no oracle was built for
this lead.

## 4. State

`address_select_implemented` stays `[]`; no store has been driven on the device.
