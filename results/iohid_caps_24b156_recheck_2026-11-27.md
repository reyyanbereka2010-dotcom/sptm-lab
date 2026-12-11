<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches plus the register-aware
        IOHID caps-reader enumerator and the prior descriptor-provenance audit.
[OUTPUT]: an independent A/B156 classification of every 0x14 caps-table
          multiply, with separate reader, allocator, and reachability verdicts.
[POS]: host-only follow-up to the IOHID CVE-2026-112515-family read lead. It
       does not promote an internal OOB-read shape to arbitrary kernel R/W.
-->

# IOHID caps readers — 24A446 versus 24B156 recheck

Date: 2026-11-27  
Scope: host-only static analysis. No MiPhone I/O, installation, recovery,
firmware operation, or trigger construction was performed.

## Build pins

| Build | Role | SHA-256 |
|---|---|---|
| 24A446 / iOS 27.0.1 | baseline | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 / iOS 27.2.1 | comparison | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

## Method

The existing register-aware enumerator was run with:

```text
python3 ../lab/kc/iohid_caps_enum_v2.py \
  ../lab/kc/kernel-24A446.decompressed \
  ../.analysis/27.2.1_24B156/kernel-24B156.decompressed
```

The enumerator identifies the `smull`/`umull` sites using the `0x14` element
stride, tracks the index register, and requires the count comparison and
conditional branch to dominate the multiply. The wrap-only label means that
the enumerator saw the integer-overflow poison path but not a caps-count check
at that exact site. It is not, by itself, a vulnerability label.

## Measured result

| Build | `0x14` multiplies | Caps readers | Allocator-size multiply | Exact guard result |
|---|---:|---:|---:|---|
| 24A446 | 9 | 8 | 1 | 8 `WRAP-ONLY` reader shapes; two are the fixed-record defects, while the other six are bounded or invariant-preserving readers |
| 24B156 | 9 | 8 | 1 | 4 `BOUND`, 4 `WRAP-ONLY`; the four wrap-only readers retain their pre-existing record-count guard |

The B156 `BOUND` sites are the two fixed-record readers and the two loop
readers:

| Logical class | 24A446 | 24B156 | Result |
|---|---|---|---|
| Fixed `record[1]` readers | `0xfffffff009a078ec`, `0xfffffff009a07b50` | `0xfffffff009a4475c`, `0xfffffff009a449d8` | The missing caps-count check is added before the indexed load. |
| Record-loop readers | `0xfffffff009a0cc28`, `0xfffffff009a0cd14` | `0xfffffff009a49ac8`, `0xfffffff009a49bcc` | The B156 count check is present; the earlier range-tiling analysis already bounded the A-side loop ranges. |
| Caller-index readers | `0xfffffff009a07178`, `0xfffffff009a07504`, `0xfffffff009a14aa0`, `0xfffffff009a14e98` | `0xfffffff009a43fe8`, `0xfffffff009a44374`, `0xfffffff009a51970`, `0xfffffff009a51d68` | The caps-count check is not repeated because these readers already check the record index against the record count before loading the record. |
| Allocator-size multiply | `0xfffffff009a3c1b8` | `0xfffffff009a790a4` | Size arithmetic for constructing the container. It is not a caps-table read. |

## Verdict

- 24A446 contains a real static read-side defect in the two fixed
  `record[1]` readers. The read value is copied into an internal HID record.
- 24B156 adds the missing count check to those two readers. The remaining
  four `WRAP-ONLY` labels are the already record-count-bounded caller-index
  readers, not four new unchecked caps-table reads.
- The descriptor provenance remains hardware- or entitlement-gated in the
  existing producer audit. No uid-501 caller-controlled `"hid "` descriptor
  was established.
- No `copyout`, stable kernel pointer disclosure, attacker-selected kernel
  address, or attacker-selected value was demonstrated.

Conservative classification: **24A446 static IOHID OOB-read defect; B156
clean static recheck for the reviewed caps-reader family; no arbitrary
`kread`, `kwrite`, or kernel R/W primitive.** This remains separate from
CVE-2026-112665 and the AppleSEPKeyStore parser lead.
