<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the AppleSEPKeyStore
        descriptor review, the normalized parser family, and the complete
        matching 0x8000 constructor/callsite census.
[OUTPUT]: records immediate provenance for the parser-facing record fields and
          separates internal constructor inputs from the unresolved upstream
          template, descriptor-capacity, and parser-span questions.
[POS]: host-only provenance receipt for the AppleSEPKeyStore parser lead. It
       does not claim a kernel read/write primitive or perform device I/O.
-->

# AppleSEPKeyStore parser record provenance — 2026-11-27

Date: 2026-11-27  
Baseline: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## 1. Scope

The parser family is:

| Build | Parser |
|---|---|
| 24A446 | `0xfffffff00a7a5fcc` |
| 24B156 | `0xfffffff00a7e9a98` |

Both parsers load a count from `[base + 8]`, load a table entry from
`base + 0xc + index * 8`, and only then validate the encoded record range.
The missing pre-load table-span proof remains an OPEN parser-bound lead.

This receipt answers only whether the matching record constructors and their
immediate parser callsites receive values directly from the AppleSEPKeyStore
out-of-line descriptor.

## 2. Matching constructor census

The whole `com.apple.kernel.__text` scan found 72 `mov w1, #0x8000`
occurrences per build. Only two functions per build matched the complete
record-copy shape:

- input loads from offsets `0`, `0x20`, and `0x40`;
- `stp q4, q2, [x0, #0x30]`;
- `str q1, [x0, #0x50]`;
- a later write to `[x0, #0x40]`.

| Build | Constructor | Allocation call | Constructor branch | Template register |
|---|---|---|---|---|
| 24A446 | `0xfffffff00a73d198` | `0xfffffff00a24541c` | `0xfffffff00a73e31c` | `x22` |
| 24A446 | `0xfffffff00a73e48c` | `0xfffffff00a24541c` | `0xfffffff00a73e83c` | `x19` |
| 24B156 | `0xfffffff00a780750` | `0xfffffff00a2856c4` | `0xfffffff00a7818d4` | `x22` |
| 24B156 | `0xfffffff00a781a44` | `0xfffffff00a2856c4` | `0xfffffff00a781df4` | `x19` |

Representative 24A446 field flow:

```asm
0xfffffff00a73e33c  ldp   q2, q1, [x22, #0x40]
0xfffffff00a73e340  ldp   q3, q4, [x22, #0x20]
0xfffffff00a73e344  stp   q4, q2, [x0, #0x30]
0xfffffff00a73e348  str   q1, [x0, #0x50]
0xfffffff00a73e354  mov   x8, x0
0xfffffff00a73e358  str   xzr, [x8, #0x38]!
0xfffffff00a73e35c  str   x8, [x0, #0x40]
```

The immediate provenance is:

| Field | Immediate source | Result |
|---|---|---|
| New record `+0x50` | Template `+0x50` loaded through `x22` or `x19` | Internal at constructor boundary; upstream influence unresolved |
| New record `+0x40..+0x4f` | Template `+0x40..+0x4f` copied through `q2` | Internal at constructor boundary; upstream influence unresolved |
| Final new record `+0x40` scalar | Synthesized `x0 + 0x38` | Internal and not directly caller-supplied |
| Allocation size | Immediate `0x8000` | Internal and not caller-controlled |

No matching constructor branch directly loads its `+0x40` or `+0x50` values
from an external-method argument register or from the AppleSEPKeyStore
descriptor helper.

## 3. Constructor callers

The direct callers use internal object/vtable branches, existing internal
records, linked-list transitions, or stack-built templates. The reviewed
stack-template path has the form:

```asm
stp x8, x21, [sp, #0x30]
stp x20, xzr, [sp, #0x40]
mov x0, sp
add x0, x0, #0x30
bl  <matching-0x8000-constructor>
```

The constructor input is therefore internal at the immediate call boundary.
This does not prove that every upstream template byte is independent of all
external input across its full lifetime.

## 4. Parser callsites

The whole-image direct-call scan found 14 direct parser callsites per build:

- seven load source and range/length-related values from internal record
  fields `+0x50` and `+0x40`;
- seven use stack-held or computed source/range values from internal table-walk
  state.

At the immediate parser boundary, the source and range/length-related inputs
are internal values in all 14 callsite families per build. This does not prove
that an earlier constructor template or object lifetime can never reflect
external data.

## 5. AppleSEPKeyStore descriptor path

The AppleSEPKeyStore helper does directly read the external-method descriptor
from `args + 0x40`. The fixed map length is an immediate `0x1000`. The mapped
source address and mapped length return through indirect object getters at
`+0x78` and `+0x88`.

The helper does not directly call either core-kernel parser or any of the four
matching `0x8000` constructors. No direct dataflow from the descriptor helper
into the constructor template fields or parser-facing record fields was
identified.

Descriptor ownership, lifetime, backing capacity, post-map source/length
provenance, and downstream parser table-span validation remain unresolved.

## 6. Verdict

| Question | Verdict |
|---|---|
| Is the `0x8000` allocation size caller-controlled? | Clean negative; it is an immediate |
| Are parser-facing fields directly sourced from the AppleSEPKeyStore descriptor? | No direct path observed |
| Are parser inputs internally sourced at the immediate call boundary? | Yes, for the reviewed 14-callsite families per build |
| Can the upstream constructor template still reflect external data? | OPEN; full lifetime and upstream influence are not proven |
| Is the parser table-span issue closed? | No; it remains OPEN because the pre-load table bound is missing |
| Is arbitrary kernel read/write demonstrated? | No |

This receipt narrows the AppleSEPKeyStore theory to an unresolved upstream
template/capacity/lifetime question plus the parser’s missing table-span proof.
It is not a confirmed app-reachable OOB read, disclosure, kread, or kwrite.

No exploit code, trigger, device test, install, flash, reboot, or firmware
operation was performed.

