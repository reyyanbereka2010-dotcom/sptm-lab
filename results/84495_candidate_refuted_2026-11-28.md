# 84495 candidate pair read — the saturation is already present in BOTH builds

<!--
[INPUT]: the sharpest pairing candidate from the RMW-adjacent insertion search:
         A fn 0xfffffff00a2ecac0 ↔ B fn 0xfffffff00a32cec8 (ratio 0.976, inserted
         `cmp|csel|cmp|b.ne` near a 32-bit CAS).
[OUTPUT]: this receipt — the pair is not the 84495 fix; the RMW saturation is identical in
          both builds.
[POS]: round-38 — closes the pairing-based hunt with an instruction-level negative.
-->

Date: 2026-11-28
No device operation.

## 1. Why this pair was the best candidate [O]

Among the 61 non-equal blocks lying within eight instructions of a 32-bit RMW in the 55
minimal-change pairs, this pair showed an inserted **`cmp | csel | cmp | b.ne`** block just
before a `casa` — the shape a clamp/validation takes.

## 2. What the instruction-level read shows [O]

The saturated increments are **identical in both builds**:

```asm
; 24A446 0xfffffff00a2ed9f0                    ; 24B119 0xfffffff00a32ddf4
ldadd w9, w10, [x10]                            ldadd w9, w10, [x10]
cmn   w10, w9                                   cmn   w10, w9
b.hs  0xfffffff00a2edcac                        b.hs  0xfffffff00a32e0ac
```

and the same is true of the surrounding overflow checks
(`ldadd w10, w8, [x8] ; sxtw ; sub ; lsl #0x1f ; cmp ; b.ne`) and of every `casl` lock
sequence in the function. So **the saturation this pair contains is not new in 27.2** — it
predates the fix, and the pair cannot be CVE-2026-84495/112474.

The one genuine delta is a guard restructure:

```asm
; A 0xfffffff00a2ed778                            ; B 0xfffffff00a32db70
tbnz w9, #0, +0x8                                 cmp  w8, #0
cbz  w8, target                                   csel w8, wzr, w9, ne
                                                  tbnz w8, #0, target
```

That is a condition merge (`w8 = (w8 == 0) ? 0 : w9`), not a counter saturation. It is
recorded as an unexplained 27.2 change in this function, not attributed to any CVE.

## 3. Consequence

- The pairing-based hunt produced **no** candidate that adds a saturation to a 32-bit RMW:
  every saturation-shaped sequence found is present in both builds.
- CVE-2026-84495/112474 therefore remains **not localized**, now for a sharper reason than
  before: the fix is not a local insertion next to an RMW in this build's 459-function delta.
  It may be a wholesale function rewrite among the 459, which mnemonic-sequence pairing
  cannot align — the same wall the report itself hit ("unpairable reworked functions").
- The `mach_vm_*` driveability question stays unanswered.

## 4. State

`address_select_implemented` stays `[]`; no store driven. This closes the pairing route as
an instrument for this CVE; only the missing source/KDK/bytes (or a wholesale-rewrite
alignment) would advance it.
