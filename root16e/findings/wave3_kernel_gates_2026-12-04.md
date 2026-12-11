<!--
[INPUT]: the four wave-2 `com.apple.kernel` shortlist candidates in
         `findings/wave2_kernel_delta_24A446_2026-12-04.md`, dumped on 24A446 and
         24B156 with `lab/kc/ane_dump_adhoc.py`.
[OUTPUT]: the disposition of every wave-2 kernel shortlist candidate, and the
          method defect that produced them.
[POS]: wave-3 triage receipt for root16e. Closes the `com.apple.kernel` axis;
       leaves the ANE axis as the only live one.
-->

# Wave-3 kernel-gate triage — all four wave-2 shortlist rows are false positives

Target: `24A446`, iPhone 16e (`iPhone17,5`). Fix oracle: `24B156`.
Host-only; no device command run. The wave-2 subagent that produced the
shortlist died on platform credits, so these were finished in-session.

## 1. `_task_set_jit_flags` — DEAD

`24A446` `0xfffffff00ac333a4` (53 insns) vs `24B156` `0xfffffff00ac78834`
(68 insns). Both write the same field:

```text
24A446  0xac33450  mov  w8, #1
        0xac33454  str  x8, [x19, #0x360]
```

`24B156` keeps that store and appends a *new feature*:

```text
24B156  0xac788e4  mov  w8, #1
        0xac788e8  str  x8, [x19, #0x360]
        0xac788f4  add  x1, x1, #0x850      ; read another task setting
        0xac78900  bl   0xfffffff00b3f7d84
        0xac7890c  cmp  x8, #1              ; <- the "new gate"
        0xac78910  b.ne 0xac78920
        0xac78918  orr  x8, x8, #0x100
        0xac7891c  str  x8, [x19, #0x360]   ; set an EXTRA bit
```

The `cmp x8,#1` guards *setting an additional bit*, not a memory operation. The
target build is the more restrictive one. No primitive.

## 2. `_csops_internal` — DEAD (register rename)

`24A446` `0xfffffff00b0fa1b8` (876 lines) vs `24B156` `0xfffffff00b143bb0`.
The `#0x42` selector test exists on **both** builds:

```text
24A446  0xfffffff00b0fa9c8  cmp x21, #0x42
24B156  0xfffffff00b1444a4  cmp x22, #0x42
```

`x21`→`x22` is a register rename from the wider 24B156 frame. The wave-2
detector matched `(mnemonic, immediate, condition)` and saw the constant as
"new". No selector is newly gated on the target.

## 3. `_ipc_entry_lookup` — DEAD (semantically identical re-expression)

`24A446` `0xfffffff00ab75640` (39 insns) vs `24B156` `0xfffffff00abb9644`
(42 insns).

```text
24A446                                       24B156
0xab756b0 and  w9, w8, #0xfc000000           0xabb96c0 and  w8, w8, #0xfc000000
0xab756b4 orr  w9, w9, #0x3000000            0xabb96c4 orr  w8, w8, #0x3000000
0xab756b8 lsl  w10, w1, #0x18                0xabb96c8 lsl  w9, w1, #0x18
0xab756bc and  w8, w8, #0x1f0000             0xabb96b8 tst  w8, #0x1f0000
0xab756c0 cmp  w8, #0                   0xabb96bc b.eq <null>
0xab756c4 ccmp w9, w10, #0, ne
0xab756c8 b.ne <null>                         0xabb96cc cmp  w8, w9
0xab756cc ret                                 0xabb96d0 b.ne <null>
                                              0xabb96d4 ret
```

`ccmp Wn,Wm,#0,ne` means: if `NE` (the type field is non-zero) then compare the
generation, **else set NZCV = 0000**. `Z = 0` makes `b.ne` *taken*, so a free
entry (`type == 0`) already returns `IE_NULL` on `24A446`. The two build forms
are equivalent; the `tst`/`b.eq` shape is a compiler re-expression.

An earlier in-session reading claimed `24A446` returns a free entry as valid.
That was wrong — it treated the `ccmp` immediate as an NZCV value with `Z = 1`.
It is `Z = 0`. Corrected here.

## 4. `_pf_reassemble6` / `_pf_fragcache` / `_pf_frag6cache` / `_pf_reassemble` — UNSUBSTANTIATED

The wave-2 shortlist claimed new `tst <frag offset>,#7` alignment gates on
`24B156`. Full dumps of all four functions on both builds:

| function | 24A446 entry | insns | 24B156 entry | insns |
| --- | --- | --- | --- | --- |
| `_pf_reassemble6` | `0xfffffff00af22b08` | 766 | `0xfffffff00af6ac98` | 798 |
| `_pf_fragcache` | `0xfffffff00af2128c` | 608 | `0xfffffff00af69430` | 609 |
| `_pf_frag6cache` | `0xfffffff00af23700` | 643 | `0xfffffff00af6b910` | 624 |
| `_pf_reassemble` | `0xfffffff00af207d4` | 686 | `0xfffffff00af68804` | 652 |

**A `#0x7` operand does not occur in any of the eight dumps.** The immediates
present are `#0x7fff8`, `#0x700`, and bit tests `tbz/tbnz wN,#k` with `k` in
0..6. The quoted gates do not exist at the quoted addresses on either build.

These VAs came from mnemonic-histogram name transfer, not from a symbol table, so
the function identity itself is unverified. The row is withdrawn, not refuted —
there may be such a fix elsewhere in the network stack, but nothing measured
supports it.

## 5. Method defect behind all four

The wave-2 kernel pass classified a hunk as a "new guard" when the `24B156` side
contained `cmp/tst <reg>,#imm` + conditional branch **that the paired `24A446`
hunk did not contain in the same position**. It did not require that the `24A446`
side lack an *equivalent* check, so:

- a register rename (`csops`),
- a feature-bit addition (`jit_flags`),
- a `cmp/ccmp` → `tst` re-expression (`ipc_entry_lookup`),

all register as "new guards". Of 121 reported sites, 62 "app-reachable", **none of
the four shortlisted rows survives inspection**. The count is not evidence of 62
fixes.

Consequence for the campaign: `findings/wave2_kernel_delta_24A446_2026-12-04.md`
is retained as a *changed-function census* (489 paired changes, 63 added, 13
removed — those numbers are directly measured), but its guard shortlist and its
"62 app-reachable new guards" claim must not be used as a lead source.

## 6. Rung

RUNG: NONE. No kernel read or write on this axis.

## 7. Next step

The `com.apple.kernel` delta axis is closed. The only live primitive-bearing lead
on `24A446` is the ANE mapping-info write, receipted in
`findings/wave3_ane_write_geometry_2026-12-04.md`.

