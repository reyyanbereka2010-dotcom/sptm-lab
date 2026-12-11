# Rewrite-aware pairing built and calibrated; first vm-context pair read

<!--
[INPUT]: lab/kc/rewrite_pair.py (new) — identity via caller context, not code similarity.
[OUTPUT]: this receipt — the instrument works (373 candidate pairs), and its first
          vm-context pair is read and classified.
[POS]: round-39 — supplies the rewrite-aware channel the instruction asked for; the 84495
       fix is still not localized, now with a better instrument pointed at it.
-->

Date: 2026-11-28
No device operation.

## 1. The identity channel [O]

A wholly rewritten function keeps its **callers**, and unchanged callers are exactly pairable
A↔B (mnemonic tuple) and exactly nameable by the KDK. So each changed B function is mapped to
the set of its callers expressed as A-side entries, and matched against A functions with the
same caller set:

```text
A functions 15,728    B functions 15,749
identical pairs       12,834   (B→A by mnemonic tuple)
changed B functions      459
rewrite-aware candidate pairs (identical caller context)   373
of those, with a vm-named caller                             2
```

This is the channel mnemonic pairing cannot provide: it identifies a function by *who calls
it*, so a total body rewrite does not break it.

## 2. First vm-context pair, read [O]

```text
A 0xfffffff00a31dbcc (54) ↔ B 0xfffffff00a35e4f4 (57)
callers: 0xa296638, 0xa30343c, _vm_map_create_with_page_shift
```

Bodies are **identical**: same prologue, same loop over `[x19+0x48]`, same `sbfiz x20, x25,
#8`, same `ldrh w23,[x21,#0x34]`, same two callees (retargeted), same trailing
`stur q0,[x19,#0x48]`. The three-instruction size delta comes from the **adjacent** helper
that follows it in the same `pacibsp` unit, which gained:

```asm
; B 0xa35e5c4
ldr  x8, [x0, #0xd8] ; cbnz x8, ret
ldrb w8, [x0, #0x2c]
cmp  w8, #0xe        ; <<< new bound on a state/type byte
b.hs <out>
```

That is a **state/type bound**, not a shared-lock count saturation. Classified as an unrelated
27.2 hardening in a vm-adjacent helper, attributed to no CVE.

## 3. Where 84495 stands

Still **not localized**, but the instrument that can find it now exists and is calibrated:
373 rewrite-aware pairs, each with a named caller context. The next pass is to enumerate all
373, keep those whose callers are `vm_map_*`/`vm_page_*`, and read their size deltas — the
shared-lock saturation, if it is a rewrite carrier, must appear as a rewritten pair whose
caller context is the map lock/unlock family.

## 4. State

`address_select_implemented` stays `[]`; no store driven.
