# Scanner false-positive / false-negative recheck (2026-11-10)

Second pass over the store/load predicate that eight scanners in `lab/kc` now
share. The previous pass (`377e30e`) proved `hand_list ⊆ isa_mnem` — a
**set-inclusion** claim about the false-negative fix. It never tested the
predicate against ground truth, so a predicate that admitted a non-store, or
missed a store family absent from every hand list, was invisible by
construction. This pass tests both directions against the real mnemonic domain
of the image.

- Tool: `lab/kc/mnem_census.py` (new)
- Predicate: `lab/kc/isa_mnem.py` (changed — see §4)
- Corpus: `lab/kc/kernel-24A446.decompressed` and `kernel-24B119.decompressed`
- Audit-harness output: `results/scanner_fp_fn_recheck_audit_20261110_204210.txt`
  (supersedes `…203601.txt`; identical per-set counts, corrected label)

## 1. Device confirmation (which image is "the" kernel)

`ideviceinfo -k BuildVersion` → **24A446**, `ProductVersion` → **27.0.1**.
The phone boots the A image, so 24A446 is the correct measurement target and
nothing here depends on the B image — which is also why the result is stable
below: both images give identical verdicts.

No device-side test was needed for the rest of this work. It is a question about
whether the *static* classifier is correct, answerable from the image alone.

## 2. Method

**Domain.** Rather than inventing test cases, the census walks every
`__text`/`__TEXT_EXEC` region of the image with `disasm_all` and records every
distinct mnemonic that actually occurs — the predicate's true input domain.
Duplicates on `(fileoff, size)` are removed, and the decoded total is a checksum
against the audit harness (§5).

**Oracle.** An explicit ARM ARM family table (`TRUE_STORE` / `TRUE_LOAD` /
`NONMEMORY`), enumerated by family name and *not* by prefix — a prefix-based
oracle would share the predicate's bug class. Instructions the table does not
cover are not assumed harmless: any mnemonic that either carries a memory-family
prefix or whose VEX lift contains a memory Store is **escalated** for
adjudication. Zero escalations is therefore a positive result, not silence.

**Independent decoder.** pyvex (angr's VEX lifter) corroborates each mnemonic by
lifting its sample word and reporting whether the IR contains a memory `Store`
or `Load`. This is a decoder that shares no code with Capstone's mnemonic
strings, so it cannot repeat a prefix bug.

## 3. Result

| | 24A446 | 24B119 |
|---|---|---|
| text regions (deduplicated) | 257 | 257 |
| instructions | 10,704,760 | 10,760,592 |
| distinct mnemonics (with `dc` split by operand) | 464 | 464 |
| **false positives** | **0** | **0** |
| **false negatives** | **1** (before fix) → **0** | same |
| escalated / unadjudicated | **0** | **0** |
| coverage | **100.0000%** | **100.0000%** |

**False positives: none.** No mnemonic that `isa_mnem` calls a memory access is
anything else. The prefix rules do not over-match: `prfm`/`prfum` (prefetch),
`mrs`/`msr`, `cmp`, PAC, branch, NEON/SVE arithmetic all land correctly on the
non-memory side — 172 distinct mnemonics, 774,902 instructions, resolved by the
guard.

**False negatives: exactly one, and it is real.** `dc zva, Xt` zeroes a 64-byte
block — a data write with no store mnemonic. The old predicate returned False,
so any scanner filtering on `is_store` would treat a `dc zva` as "not a write".
Measured extent: **73 instructions, all in `com.apple.kernel`**, in an image of
10.7M instructions. The other `dc` forms present (`civac` ×2, `cisw` ×1) are
cache maintenance and correctly excluded — which is why the fix is
operand-aware rather than "treat `dc` as a store".

## 4. Predicate change

`lab/kc/isa_mnem.py`:

```python
def is_store(mnemonic, op_str=None):
    if mnemonic == "dc":
        if op_str is None:
            return True          # over-approximate: safe direction for an audit
        return op_str.replace(" ", "").startswith("zva")
    return mnemonic.startswith("st") or is_atomic_rmw(mnemonic)
```

Backward compatible (existing one-argument call sites keep working, and they
over-approximate in the *safe* direction: a scanner may over-report a write,
never miss one). `is_load` / `is_memory_op` accept `op_str` for call-site
symmetry. Self-test extended with the four `dc` cases.

Known residual: the ~13 call sites that pass only the mnemonic will count the 3
non-`zva` `dc` forms as stores. That is ≤3 rows per image and in the safe
direction. Passing `ins.op_str` at those sites makes it exact; not done in this
pass to avoid re-validating a dozen scanners at once.

## 5. Defect found in the previous audit harness

`lab/kc/audit_mnem_sets.py` counted the core kernel **twice**:
`kext_regions()` already yields `com.apple.kernel`'s `__TEXT_EXEC` section, and
the harness appended it again from the fileset section list.

- reported total: **12,951,104** instructions, 258 regions
- measured double count: **+2,247,734 words** (audit-style sum 12,956,077 vs
  deduplicated 10,708,343)
- corrected total: **10,704,760** instructions, 257 regions — which now matches
  `mnem_census.py` exactly, an independent checksum between the two tools

The set-inclusion conclusions are **unaffected** (a duplicated instruction is
still the same instruction), but every count and any percentage derived from
12.95M was inflated by ~21%. Fixed by deduplicating on `(fileoff, size)`.

Corrected per-set surfaces (24A446, deduplicated):

| scanner set | legacy | isa_mnem | extra |
|---|---|---|---|
| `verify_ghidra_leads` stores | 967,175 | 1,038,661 | +71,486 |
| `necp_tlv_stores` store mark | 435,775 | 1,038,661 | +602,886 |
| `classify_tables` args-load | 1,347,737 | 1,711,583 | +363,846 |
| `copyin_dst` dst=MEM | 1,680,468 | 1,711,583 | +31,115 |
| `vamap` mem-op | 1,824,808 | 2,727,600 | +902,792 |
| `delta_string_fingerprint` scalar ld | 1,301,829 | 1,711,583 | +409,754 |
| `elimination_verify` RMW | 22,263 | 22,644 | +381 |
| `elimination_verify` PAIRMEM | 865,317 | 865,383 | +66 |

Direction check in the same run: **0** rows where a hand list matched and the
predicate did not (`lost` is negative for every set). The one-way expansion
holds after dedup.

## 6. Where pyvex is not an authority

VEX under-models the atomic read-modify-write family, so it cannot be used as
the sole oracle:

| instruction | VEX says | truth |
|---|---|---|
| `cas x0, x1, [x2]` | neither store nor load | store **and** load |
| `ldadd x0, x1, [x2]` | load only | store **and** load |
| `ldxr` | disagrees with pair/exclusive semantics | load |

Affected mnemonics measured in-image: `casl` 6,981; `ldadd` 6,444; `casa` 5,839;
`ldaddl` 821; `ldxr` 634; `ldset` 419; `ldclr` 381; `ldadda` 353; `casal` 283;
`cas` 241; `ldaddal` 187; `ldaddh` 84; `ldseth` 51; `casp` 44; `ldclrl` 38;
`ldseta` 37; `swp` 33. These were resolved against the family table, never
against `isa_mnem`. `dc zva` is the one case where VEX and the table agree and
the predicate was wrong, which is what surfaced the false negative.

## 7. Left open — and two closed after measurement

Stated plainly so the next pass does not inherit false confidence.

**Closed (measured, then fixed):**

3. **Truncating disassembly in two scanners — fixed.** `no_write_delta.py:77` and
   `resolve_stub.py:46` called `Md.disasm` directly on short forward windows,
   which stops at the first undecodable word (the reason `disasm_all` exists).
   Measured effect before the fix: `no_write_delta` counted **107,754** blocker
   windows where the corrected sweep counts **107,757** — 3 windows were being
   silently dropped past an undecodable word. `resolve_stub` output was
   **identical** on its 8 target stubs (they are clean code); its window was also
   the whole remainder of the section, materialised only to read four
   instructions, so the fix additionally bounds it to 32 bytes. Both now use
   `disasm_all`.
4. **Cosmetic — fixed.** `audit_mnem_sets.py` printed `lost=-N`; the label and
   sign read as if rows were lost when the predicate is a strict superset. Now
   `legacy-not-covered(expect 0)`, and a non-zero value still trips the existing
   `!! legacy matched but predicate did NOT` line.

**Still open:**

1. **Phantom instructions.** A linear sweep over `__text` decodes data as
   instructions: 17,493 `udf` (all-zero words) plus statistical artifacts.
   Example: `stxrb w5, w7, [x8]` decodes from the byte run `05 06 07 08` — a
   genuine store mnemonic in a data region. Any scanner that attributes a store
   to a function without a control-flow gate can pick these up. Quantifying and
   gating this needs CFG-based validation; not attempted.
2. **Operand/address-mode false positives.** The predicate answers "is this a
   memory access", not "what does it address". Scanners that extract
   `[base, #imm]` can still mis-attribute pre/post-indexed forms. Not audited.

## 8. Status impact

None on any conclusion. The predicate is now validated in both directions over
100% of both kernel images; the only defect was a 73-instruction read of `dc` in
`com.apple.kernel`, and the audit harness's corpus was corrected. Nothing here
touches the standing result: **no kernel read/write, no `uid=0`.**

## 9. Reproduce

```bash
# predicate self-test
./venv/bin/python lab/kc/isa_mnem.py

# both directions, with the independent VEX check (angr venv)
/Users/USER/angr-lab/.venv/bin/python lab/kc/mnem_census.py \
    lab/kc/kernel-24A446.decompressed

# legacy-set surface (deduplicated corpus)
./venv/bin/python lab/kc/audit_mnem_sets.py

# which build the phone runs
ideviceinfo -k BuildVersion
```
