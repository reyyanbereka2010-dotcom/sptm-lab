# Phantom-instruction CFG pass: premature-termination fix and reachability validation (2026-11-10)

`lab/kc/mnem_census.py` (commit `6205d69`) classified every mnemonic in the two
kernel images by *what it is*: 0 false positives and 0 false negatives against an
explicit ARM-ARM oracle, 100.0000% mnemonic coverage. It could not answer the
complementary question this report is about:

> a linear sweep resynchronises after every undecodable word, so it will decode
> a jump table, a literal pool, or zero-fill padding as *instructions*. Which of
> the 10.7M decoded words are actually executable code, and which are data that
> only looks like code?

`lab/kc/phantom_cfg.py` answers that conservatively, and this pass fixes the
bugs that made its first answer wrong.

- Tool: `lab/kc/phantom_cfg.py` (fixes below; `--validate` added)
- Corpus: `lab/kc/kernel-24A446.decompressed`, `lab/kc/kernel-24B119.decompressed`
- Raw runs: `results/cfg_phantom_2026-11-10/phantom_cfg_24{A446,B119}.txt`
  (+ matching `.json`)
- This pass does **not** change `mnem_census.py` or any of its findings; the
  census totals (10,704,760 decoded instructions on 24A446, 464 mnemonics) are
  reused as a checksum here — see §5.

## 0. Method and the three buckets

Seeds are the linker's own `LC_FUNCTION_STARTS` list (not a backwards scan for
`bti c`). The walk is an intra-procedural recursive descent over raw words:
`b`/`b.cond`/`cbz`/`tbz` targets are successors, `bl` continues at `addr+4` and
enqueues its target as a new seed, `ret`/`eret`/`brk` end a path, and
`br`/`blr`/`braa`/`blraa`/… are recorded as *indirect* because their target is
not known statically. Cross-region targets are propagated to a fixpoint.

Direction of proof, unchanged: **reachability proves code; unreachability does
not prove data.** So the default bucket is UNRESOLVED and LIKELY_DATA requires
positive evidence. The three buckets are never merged.

## 1. Premature-termination bug #1 — `bl` treated as `b`

**Symptom.** The walk stopped far too early. Function spans that are obviously
straight-line code stayed mostly unreached; overall CONFIRMED_CODE was only
40.28%.

**Root cause.** `step()`'s unconditional-branch test used mask `0x7C000000`
(bits 30..26). That mask excludes bit 31, which is exactly the bit that
distinguishes `B` (`0x14000000`) from `BL` (`0x94000000`):

```
B : 0x14000000 & 0x7C000000 = 0x14000000   -> matches the B case
BL: 0x94000000 & 0x7C000000 = 0x14000000   -> also matches the B case (!)
```

So every `bl` was taken for an unconditional branch: no fallthrough to `addr+4`,
and no call seed. Inside the core `com.apple.kernel` `__text` region this
misclassified **101,984 of 101,990 `bl` instructions** — of those 101,990, only 6
kept their fallthrough and none their seed (`b`: 82,063).

**Minimal reproduction.** Span of 107 words from `0xfffffff00a1f7998`:
20/107 reached before the fix, **107/107** after.

**Fix.** Mask bit 31 as well: `0xFC000000` (`b` = `0x14000000`,
`bl` = `0x94000000`).

After this fix CONFIRMED_CODE rose from 40.28% to 95.11%.

## 2. Premature-termination bug #2 — PAC indirect transfers treated as plain

`step()` listed only the "Z" forms of the pointer-authenticated branches
(`braaz`/`brabz`/`blraaz`/`blrabz`, base `0xD61F081F` / `0xD63F081F`) and the
plain `br`/`blr`. It missed the **two-register** forms, which are the dominant
indirect transfer in this kernel. Each family is matched by its base and a mask
over the register fields (constant-bit analysis of every instance in the image):

| mnemonic | base | mask | count (24A446) |
|---|---|---|---|
| `braa  Xn, Xm` | `0xD71F0800` | `0xFFFFFC00` | 23,657 |
| `brab  Xn, Xm` | `0xD71F0C00` | `0xFFFFFC00` | 0 |
| `braaz  Xn` | `0xD61F081F` | `0xFFFFFC1F` | 2 |
| `brabz  Xn` | `0xD61F0C1F` | `0xFFFFFC1F` | 0 |
| `blraa Xn, Xm` | `0xD73F0800` | `0xFFFFFC00` | 193,602 |
| `blrab Xn, Xm` | `0xD73F0C00` | `0xFFFFFC00` | 0 |
| `blraaz Xn` | `0xD63F081F` | `0xFFFFFC1F` | 14 |
| `blrabz Xn` | `0xD63F0C1F` | `0xFFFFFC1F` | 0 |

(The two-register mask `0xFFFFFC00` covers both `Xn` bits 9..5 and `Xm` bits
4..0; the "Z" forms take one register and use `0xFFFFFC1F`, not a per-sample
constant.) Consequences of the omission:

- `braa Xn, Xm` fell through as an ordinary instruction. `braa` is a *terminal*
  indirect branch, so this kept `addr+4` and everything after it reachable when
  it is not — the walk over-approximated code and the `X16`-onward sequence was
  never marked as a jump-table landing pad.
- `blraa ...` kept its (correct) fallthrough but was **not** marked indirect, so
  its owning function was not counted as having an unresolved indirect transfer.

The family tables `_BR_MASKS` / `_BLR_MASKS` now carry all four families above
(and `ERETAA`/`ERETAB` were added as terminals alongside `ERET`).

**Why CONFIRMED_CODE fell from 95.11% to 93.33%.** That drop is the fix working:
before it, `braa` (23,657 instances) let the walk continue into bytes that are
not reachable code; after it, `braa` ends the path, the un-reachable tail moves
to UNRESOLVED, and the function is flagged as containing a reached indirect
transfer. Reachability went *down* because the earlier number was inflated.

**Independent check.** Comparing `step()`'s successor relation against Capstone's
control-flow *groups* (`JUMP`/`CALL`/`RET` — not a hand-written mnemonic table)
over the whole corpus gives **0 mismatches on 10,704,760 instructions**, with the
class counts below (§6).

## 3. Classification bug — `resolved_func` returned a numpy bool

This one did not stop the walk; it silently emptied a *bucket*.

One of the LIKELY_DATA rules is "the word is unreached, but the function
containing it has no reached indirect transfer, so control flow is fully
resolved and no path can enter it". That rule reported **0** for every image,
which was obviously wrong: the Libm literal pool is exactly such a case, and
`resolved_func` returned `True` for it in isolation.

**Root cause.** `resolved_func` computed `(p_ind[b] - p_ind[a]) == 0` where
`p_ind` is a numpy array, so the result is `np.True_`/`np.False_`, not a Python
`bool`. The caller tested identity:

```python
rf = resolved_func(j)
if rf is True:      # np.True_ is True  ->  False
```

`np.True_ is True` is `False` (and `np.False_ is None` is `False`), so **every**
unreached word fell through to the `else` branch and was labelled
`"reachable indirect transfer in function"`. That is why all 713,778 unreached
non-zero words on 24A446 carried the same, wrong reason.

**Fix.** Return a real Python bool (`int(...) == 0`).

**But fixing only that would have been wrong.** With the rule firing, the words
it captured were (counts are raw 4-byte words at the head of each unreached run,
pre-`bti`-guard):

| head of unreached run | words | what it is |
|---|---|---|
| `bti` | 29,779 | branch-target landing pad — **code** |
| `nop` | 1,250 | padding |
| `udf` | 866 | padding / zero fill |
| (undecodable) | 486 | data or code |
| `mov` | 486 | literal pool |
| … | | |

89% of them are `bti` landing pads. In a Branch-Target-Identification kernel
(this one), every legal indirect-branch target starts with `bti`; a `bti` after a
`ret` is code entered indirectly from elsewhere (e.g. 23 KB in FairPlayIOKit
reachable only through indirect jumps), not data. Labelling those LIKELY_DATA
would have traded a false negative for a false "data" verdict.

## 4. Revised LIKELY_DATA evidence

LIKELY_DATA now requires one of three kinds of positive evidence, and the
`bti`-run case is explicitly withheld from it:

- **(a) zero-fill run** — part of a run of ≥2 zero words (`udf`-as-padding).
- **(b) PC-relative literal-load target** — reachable code reads the word
  through `LDR`/`LDRSW`/`PRFM` (literal): an embedded literal pool. Detected
  from the encoding (mask `0x3B000000`/`0x18000000`), which was checked against
  Capstone over the whole corpus with **0 false positives and 0 false
  negatives**, so no detail-enabled decode pass is needed.
- **(c) fully-resolved function** — unreached, its function has no reached
  indirect transfer, **and** its enclosing unreached run does not start with
  `bti`.

Everything else is UNRESOLVED, including `bti` landing pads (code, but not
*reached*) and words in functions that contain a reached indirect transfer.

## 5. Result

| | 24A446 | 24B119 |
|---|---|---|
| text regions | 257 | 257 |
| decoded instructions (linear sweep) | 10,704,760 | 10,760,592 |
| **CONFIRMED_CODE** | **9,990,788** (93.3303%) | **10,015,146** (93.0724%) |
| **UNRESOLVED** | **712,269** (6.6538%) | **743,635** (6.9107%) |
| **LIKELY_DATA** | **1,703** (0.0159%) | **1,811** (0.0168%) |

UNRESOLVED, by reason:

| reason | 24A446 | 24B119 |
|---|---|---|
| unreached branch-target landing pad (`bti`) | 680,674 | 712,104 |
| reachable indirect transfer in function (`br`/`blr` unresolved) | 31,595 | 31,531 |
| region has no `LC_FUNCTION_STARTS` seeds | 0 | 0 |

LIKELY_DATA, by evidence:

| evidence | 24A446 | 24B119 |
|---|---|---|
| unreachable span, control flow fully resolved (c) | 1,474 | 1,573 |
| zero-fill run (a) | 194 | 203 |
| PC-relative literal-load target (b) | 35 | 35 |

The decoded-instruction totals match `mnem_census.py` exactly (10,704,760 vs
10,760,592) — the corpus is the same, so the census's 0-FP/0-FN mnemonic verdict
is unaffected; this pass only re-attributes the *same* words to code / unknown /
data.

## 6. Independent validation

Run with `--validate` on both images. The validators do not feed the buckets;
they check the walk they rest on.

| check | 24A446 | 24B119 |
|---|---|---|
| decode agreement, `step()` vs Capstone groups | **0 mismatches / 10,704,760** | **0 / 10,760,592** |
| walk closure (reached → successors reached) | **0 same-region + 0 cross-region** | **0 + 0** |
| … targets outside the corpus | 253,021 | 253,603 |
| function spans: fully reached | 176,555 | 176,775 |
| … partial-with-indirect (expected) | 515 | 515 |
| … partial without indirect ("suspicious") | 146 | 147 |

Useful classes over 24A446 (from the agreement pass): plain 8,782,028; terminal
188,819; conditional jump 717,655; indirect jump 24,204; unconditional jump
260,326; direct call 538,112; indirect call 193,616.

The **closure check is the termination proof**: for every reached word, every
in-corpus successor it produces is itself reached. 0 violations on both images
means the walk no longer stops early. (The 253k targets outside the corpus are
calls/branches into `__TEXT_EXEC` sub-regions that are not `__text`; they cannot
be followed without a mapping we do not have, and are counted, not hidden.)

## 7. The "suspicious" spans, decomposed

`--validate` flags spans that are partially reached yet contain no reached
indirect transfer: the walk can prove neither code nor data for the unreached
part. It now decomposes those words into the classifier's categories. On 24A446
there are **146** such spans holding **31,466** unreached decoded instructions;
on 24B119, **147** spans holding **9,757**.

| category | 24A446 | 24B119 | bucket |
|---|---|---|---|
| `bti` landing-pad run | 29,779 | 7,964 | code → UNRESOLVED |
| fully-resolved function, no `bti` pad | 1,474 | 1,573 | LIKELY_DATA (c) |
| zero-fill run | 178 | 185 | LIKELY_DATA (a) |
| PC-relative literal-load target | 35 | 35 | LIKELY_DATA (b) |
| reachable indirect transfer in function | 0 | 0 | — |

The span-level split is clean and bimodal — the same "suspicious" label covers
two unrelated things, and the decomposition separates them:

| kext | addr | span | unreached | bti | zero | lit | resolv |
|---|---|---|---|---|---|---|---|
| FairPlayIOKit | `0xfffffff0095b0cbc` | 23259 | 23217 | **23217** | 0 | 0 | 0 |
| FairPlayIOKit | `0xfffffff0096d1294` | 5000 | 4998 | **4998** | 0 | 0 | 0 |
| FairPlayIOKit | `0xfffffff0096cc95c` | 364 | 323 | **323** | 0 | 0 | 0 |
| Libm | `0xfffffff00815c340` | 608 | 208 | 0 | 5 | 2 | **201** |
| FairPlayIOKit | `0xfffffff0096cd608` | 208 | 203 | **203** | 0 | 0 | 0 |
| Libm | `0xfffffff00815cf7c` | 389 | 137 | 0 | 2 | 7 | **128** |
| com.apple.kernel | `0xfffffff00a39b6b4` | 493 | 125 | 0 | 0 | 0 | **125** |
| Libm | `0xfffffff00815d810` | 638 | 99 | 0 | 4 | 4 | **91** |
| FairPlayIOKit | `0xfffffff009725b68` | 6077 | 94 | **94** | 0 | 0 | 0 |

The large FairPlayIOKit spans are **100% `bti`**: indirect-only code — a landing
pad and the cold body reachable only through it — kept in UNRESOLVED, never
called data. The Libm (and one core-kernel) spans are **0 `bti`** and almost
entirely "fully resolved", with a handful of literal-load and zero-fill hits:
literal pools embedded in `__text`, correctly LIKELY_DATA. This is the split
that Next-Move #2 asked for, and it is deterministic: (a) code reached only via
indirect branches, (b) data in the text section.

## 8. Known limitations (quantified, not hidden)

- **Indirect branches are not resolved to targets.** Every `br`/`blr`/`braa`/
  `blraa` target is unknown, so 31,595 words stay UNRESOLVED even though their
  owning function is fully decoded, and 515 function spans are
  "partial-with-indirect". A jump-table landing pad therefore lands in
  UNRESOLVED, never CONFIRMED.
- **Entry points are exactly `LC_FUNCTION_STARTS`.** A function reached only
  through a pointer/table and absent from that list is never seeded. There are
  0 seeded-less regions on both images (`kexts with LC_FUNCTION_STARTS: 256,
  without: 0`), but a *function* can still be missing from an otherwise-seeded
  list.
- **(c) is not a proof.** "No reached indirect transfer + not a `bti` pad" is
  consistent with data (it is dominated by literal-pool-looking runs after
  `ret`) but does not prove it. Without Branch Target Identification the
  `bti`-pad guard would not apply and an indirect code entry after a terminal
  could still be mislabelled data. BTI is enabled in both images.
- **`CONFIRMED_CODE` means "is code", not "is reachable from userspace".** A
  declared-but-never-called function is CONFIRMED_CODE.
- **The walk is intra-procedural.** A tail `b` into another region is followed
  across the fixpoint, but the call graph is not otherwise traversed and an
  indirect-crossing into a non-`__text` sub-section is not followed at all.

## 9. Candidate phantoms (store words that are really data)

This is the payoff of the whole exercise. Of the LIKELY_DATA words, those whose
bytes the sweep decodes as a **store** are the "phantom instructions": a scanner
that asks `is_store(mnemonic)` would count them, but they are data.

| | 24A446 | 24B119 |
|---|---|---|
| LIKELY_DATA store words (candidate phantoms) | **202** | **208** |
| distinct store mnemonics involved | 20 | 20 |

Top of the 24A446 list (`str` dominates, almost all in `com.apple.kec.Libm`):

| mnemonic | count | example |
|---|---|---|
| `str` | 137 | `str b2, [x9, #0x979] @ 0xfffffff00815c4b4` (Libm) |
| `stp` | 17 | `stp x22, x11, [x26, #-0x20] @ 0xfffffff00815c6b0` |
| `strb` | 10 | `strb w19, [x5, #0x703] @ 0xfffffff00a15a9a0` (corecrypto) |
| `stxrb` | 9 | `stxrb w7, w5, [x16] @ 0xfffffff0088c7ff0` (Zlib) |
| `stnp` | 8 | `stnp x0, x0, [x0] @ 0xfffffff00815d3c8` |
| `stur` | 2 | `stur x0, [x0] @ 0xfffffff00815d9a8` (literal pool word) |

Note `0xfffffff00815d9a8` is exactly the Libm literal-pool address read by a
reachable `ldr d2` — a store mnemonic decoded out of a floating-point constant's
bytes. This is the mechanism the report set out to expose.

**These are not `isa_mnem` false positives.** `isa_mnem` is 0-FP on *mnemonics*
(`6205d69`): `str`/`stp`/… really are stores when executed. The phantom problem
is one level down — a correctly-decoded instruction whose *bytes are not code*.
`mnem_census.py` cannot see that; this pass can, and it quantifies it at
202 / 208 words out of 10.7M.

