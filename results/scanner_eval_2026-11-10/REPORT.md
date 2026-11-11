# A/B delta scanner evaluation against a labeled ARM64 function corpus (2026-11-10)

**Scope.** Read-only static work. A = `lab/kc/kernel-24A446.decompressed` (24A446, iOS 27.0.1,
boots on the iPhone14,6), B = `lab/kc/kernel-24B119.decompressed` (24B119, iOS 27.2). No device
run, no crash, no malformed input. Standing verdict unchanged: no kernel read, no kernel write,
no `uid=0`.

**Artifacts**

| file | what |
|---|---|
| `results/scanner_eval_2026-11-10/corpus.json` | the labeled corpus (5 positives, 7 negatives) |
| `lab/kc/scanner_eval.py` | the scoring harness |
| `results/scanner_eval_2026-11-10/scorecard.md`, `scorecard.json` | per-function + per-scanner results |
| `results/scanner_eval_2026-11-10/{candidate_matrix,candidate_triage,kext_delta_scan,kext_delta_scan_kernel,patch_hunt}.json` | fresh scanner runs |
| `results/scanner_eval_2026-11-10/{blinded,guard,crisp,kext_delta_scan}*.txt` | captured stdout |

## 1. Corpus

Ground truth is built from the in-repo localized CVEs, not from any scanner output (so the labels
are independent of the tools being tested).

**Positives — exactly-localized fixes**

| id | image | A VA | B VA | insns | documented mechanism |
|---|---|---|---|---|---|
| `ios-insert-112477` | IOSurface | `0xfffffff009c5c1c0` | `0xfffffff009c98390` | 65→69 | lifetime: adds dead-flag gate `ldrb w8,[client+0xf1]; tbz;` → `0xe00002d8` |
| `ios-purge-112477` | IOSurface | `0xfffffff009c5c434` | `0xfffffff009c98614` | 57→59 | lifetime: sets dead flag `mov w8,#1; strb w8,[client+0xf1]` |
| `ios-purge_virtual-112477` | IOSurface | `0xfffffff009c613ac` | `0xfffffff009c9d594` | 61→61 | lifetime: reorders internal purge (flag-setter) first; `strb wzr,[x20,#0xf0]` |
| `kern-msum16-112476` | kernel | `0xfffffff00a7b9394` | `0xfffffff00a7fce5c` | 36→37 | bounds: `cmp w9,w10;b.lo` → `add x10,x10,w8,uxtw; cmp x10,w9,uxtw; b.hi` |
| `kern-madjsum16-112476` | kernel | `0xfffffff00a7b9148` | `0xfffffff00a7fcc04` | 147→150 | bounds: three sites, same 64-bit endpoint rewrite |

All five were independently re-disassembled for this pass and match the documented deltas
(`results/audit_consolidated_112477_behavior_and_scanners_2026-11-10.md`,
`results/cve_2026_84495_2026-11-10.md`, `_m_adj_sum16` recheck). IOSurface VAs in the reports are
low-32-bit; the full VA adds base `0xfffffff000000000`.

**Negatives**

- 4 *identical* controls (IOSurface `remove`, `flagset`, `dtor`, `porttable_helper`). A and B are
  byte-identical once every immediate is folded (`0x…` → `0xA`) — the only raw difference is
  relinked literal-pool/call targets.
- 3 *changed-but-not-a-fix* controls: `ipc_port_request_table` guard (`bounds` shape, but the triage
  policy independently contradicts attributing it to a CVE) and two pure register/spill substitutions
  in the kernel (`stur↔str`, `mov↔ldrb`; no call/branch/bound/atomic delta).

With 5 positives and 7 negatives the numbers below are per-function observations, not a
detection rate.

## 2. Fix localization

| scanner | scope | localized | missed |
|---|---|---|---|
| `kext_delta_scan` | kexts + kernel | **2/5** (`_m_sum16`, `_m_adj_sum16`) | all 3 IOSurface |
| `blinded_scan` | kexts + kernel | **0/5** | all 5 |
| `guard_store_scan` | kexts + kernel | **0/5** | all 5 |
| `crisp_fixes` | kexts + kernel | **0/5** | all 5 |
| `candidate_matrix` | core kernel only | **2/2** (in scope) | IOSurface out of scope |
| `candidate_triage` | core kernel only | **2/2** (in scope) | IOSurface out of scope |
| `patch_hunt` | kext level | n/a | fixes not surgical (rank 221/251, 250/251) |

Three distinct failures produce zero localization of the IOSurface 112477 fixes in the entire kext
chain:

1. **`kext_delta_scan`'s guard regex omits `tbz`/`tbnz`.** `ANYGUARD`
   (`lab/kc/kext_delta_scan.py:38`) matches `b.cond|brk|cbz|cbnz` but not `tbz`/`tbnz`. `insert`'s
   new gate is a `tbz`, so it is never emitted. `purge`'s change is a bare `mov/strb` with no branch
   at all; `purge_virtual` is a reorder. Net: **IOSurface `cand = 0`**, reproduced fresh.
2. **Single point of failure.** `blinded_scan`, `guard_store_scan`, and `crisp_fixes` all consume
   `kext_delta_scan.json`'s guard-gated `cand` list. When that list is empty for a kext, the whole
   downstream chain is empty for that kext — the three IOSurface misses propagate identically.
3. **The downstream predicates are wrong for these fixes anyway.** `blinded_scan` needs an added
   `ldr R,[R,#imm]` + `cmp` + branch triple; `guard_store_scan` needs an added guard with a
   register-indexed *store* in the window. Neither the IOSurface flag-gate nor the mbuf 64-bit
   endpoint check produces those shapes, so even if `kext_delta_scan` saw the functions the
   descendants would still drop them.

For the mbuf pair, `kext_delta_scan` *does* localize both (in kernel scope, `--exclude ""`) and
labels them `+ub` — i.e. its `UBOUND` signal correctly fires on the added `b.hi`. The kernel and
kext scopes are disjoint by construction: `kext_delta_scan` excludes `com.apple.kernel` by default,
while `candidate_matrix`/`candidate_triage` load *only* `com.apple.kernel`. **No single tool in the
family sees both images' fixes.**

## 3. Mechanism classification

| positive | expected | kext_delta_scan | candidate_matrix | candidate_triage |
|---|---|---|---|---|
| `_m_sum16` | bounds | **ok** (`+ub`: `b.hi`) | **miss** (`codegen`) | `klass=codegen`, `verdict=deprioritized`, `attr=CVE-2026-112476` |
| `_m_adj_sum16` | bounds | **ok** (`+ub`: 3× `b.hi`) | **miss** (`unknown`) | `klass=unknown`, `verdict=deprioritized`, `attr=CVE-2026-112476` |
| IOSurface ×3 | lifetime | not localized | out of scope | out of scope |

**`kext_delta_scan` is the only tool that names the mbuf mechanism correctly** — its added-unsigned-
bound signal is the exact right shape.

**`candidate_matrix` misses both bounds fixes, and the reason is structural.** Its `bounds` class
requires an *added* bound mnemonic plus an added branch
(`bnd_add and cfg_add`, `candidate_matrix.py:196`). But the 112476 fix *replaces* `cmp wN,wM` with
`cmp xN,xM,uxtw` — the `cmp` count is unchanged, so `cmp` never enters the `added` set. The only
mnemonics that increase are `b.hi` (`CFG`) and `mov`/`add` (`CODEGEN`). So `_m_sum16`
(added `{mov:1, b.hi:1}`, net +1) falls into `codegen`, and `_m_adj_sum16` (added `{add:3, b.hi:3}`,
net +3 > 2) falls through to `unknown`. **A pure mnemonic-count classifier cannot see a bounds fix
that swaps an equal-count comparison/branch for a 64-bit-endpoint form.**

**`candidate_triage` attributes the right CVE but deprioritizes it.** Its `MBUF_CKSUM` anchor matches
both A VAs, so it emits `attribution=CVE-2026-112476` with prose evidence ("64-bit endpoint checks
`(add x/cmp x/b.hi)` are a read-bounds fix, not a lifetime fix"). But its `verdict` stays
`deprioritized` and its `klass` stays `codegen`/`unknown`. For a UAF hunt that verdict is defensible;
for a bounds-fix hunt the class field is wrong, and the correct mechanism lives only in free-text
`evidence`.

## 4. False positives

| scanner | identical controls flagged as fix | changed-non-fix controls flagged as fix |
|---|---|---|
| `kext_delta_scan` | 0/4 | 1 (`ipc-reqtable`, `+ub`) |
| `blinded_scan` | 0/4 | 0 |
| `guard_store_scan` | 0/4 | 0 |
| `crisp_fixes` | 0/4 | 0 |
| `candidate_matrix` | 0/4 | 1 (`ipc-reqtable` → `bounds`) |
| `candidate_triage` | 0/4 | 0 (`ipc-reqtable` → `deprioritized`) |

No scanner flagged an *unchanged* function — the delta front-end (`a.norm == b.norm` skip; hash-aligned
pairs) filters identical functions by construction, which is the correct behaviour.

The one recurring false positive is the `ipc_port_request_table` guard: it is genuinely changed and
guard-shaped, so `kext_delta_scan` (`+ub`) and `candidate_matrix` (`bounds`) both surface it as a
fix-shaped change. `candidate_triage` is the only layer that marks it non-attributable
(`deprioritized`, "contradicted"). Note this control is a *weak* label — it is changed, and "not a
fix" rests on the triage policy, not on direct evidence — so this is a soft FP, not a hard error.

Several scanners *correctly* localize the changed non-fix controls as changed (`kext_delta_scan`
2/3, `candidate_matrix` 3/3): reporting a changed function as changed is a true positive, not a false
positive. Only the fix-shape claim is scored as an FP.

## 5. `patch_hunt` (kext-level)

`patch_hunt` cannot localize a function; it ranks whole kexts by how few functions changed. On this
A/B pair it fails at that granularity too: the relink churns essentially every function, so
`canon_insns`'s address-folding (absolute VA → section offset) does not make identical code hash
equal after the section shifts. Fresh run: **IOSurface rank 221/251** (`changed_total=2370`,
similarity 0.106), **`com.apple.kernel` rank 250/251** (`changed_total=11276`, similarity 0.185).
Both fix kexts land at the bottom of the surgical worklist. (`semdiff.py` exists to fix exactly this
address-fragility but `patch_hunt` does not use it.)

## 6. Interpretation and caveats

- The family is **fragmented by scope and by detection predicate**, and that — not a single "accuracy"
  number — is the headline. The kext chain sees kexts and misses the kernel; the matrix sees the
  kernel and cannot see kexts. A user asking "did 27.2 fix anything in this function?" has to know
  which tool owns which image before trusting a negative.
- The kext chain has a **single point of failure**: one guard regex (`ANYGUARD`) gates the entire
  downstream stack. Widening it to include `tbz`/`tbnz` would localize `insert`/`purge_virtual`, but
  `purge` (no branch) and the mbuf fixes would still be invisible to the descendants' extra
  predicates.
- `candidate_matrix`'s `bounds` heuristic is **blind to equal-count comparison rewrites**, which is
  precisely the shape of the 112476 fix.
- **Small-N caveat.** Five positives and seven negatives, all from two builds and two subsystems.
  These are individual localization/classification observations, not a vulnerability-detection rate.
  The negatives labeled "changed-but-not-a-fix" are weaker than the identical controls.
- Every scanner output is a *hypothesis*; none of this is evidence of a memory primitive, and none of
  it was validated on-device.

## 7. Concrete defects found (actionable)

1. `lab/kc/kext_delta_scan.py:38` — `ANYGUARD` omits `tbz`/`tbnz`; add them (and consider treating a
   bare flag store as a candidate when a sibling function gained the matching flag test).
2. `lab/kc/candidate_matrix.py:196` — `bounds` requires an added bound mnemonic; a `cmp`-for-`cmp`
   64-bit-endpoint rewrite is invisible. Detecting it needs an operand-width/`uxtw`/`extend` signal,
   not a mnemonic-count signal.
3. `lab/kc/candidate_triage.py:53-54` — `sys.path` is missing the `lab/` directory, so
   `from arm64_sweep import disasm_all` fails on a clean invocation; it currently only runs with
   `PYTHONPATH=lab` set. (Reproduced this pass: first run exited 1 with `ModuleNotFoundError`.)
4. `lab/kc/patch_hunt.py` — uses address-fragile `canon_insns`; `semdiff.py` already has the correct
   normalization and should be folded in.
