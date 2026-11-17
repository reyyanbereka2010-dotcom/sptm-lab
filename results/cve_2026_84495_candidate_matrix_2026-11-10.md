# CVE-2026-84495 — candidate matrix and elimination report

Target: iPhone14,6 (iPhone SE 3rd gen, D49AP, A15 / t8110), iOS 27.0.1, build **24A446**.
Fixed reference: iOS 27.2, build **24B119**, plus the macOS 26.7.2 kernel/KDK as the symbol and
fixed-code control.
Date: 2026-11-10.
Scope: **static analysis and existing-artifact review only.** No device run, no new crash, no
crash trigger. Nothing in this report is a claim of kernel read/write, uid 0, or jailbreak.

---

## Bottom line

| Question | Result |
|---|---|
| Are all 426 iOS 24A446→24B119 changed rows covered? | **Yes** — 426 rows, one verdict each |
| Are all 426 rows genuine same-function pairs? | **No** — 73 are `A==fix` and 16 are demonstrably mispaired (§9); the real count of changed same-function pairs is ≤ 346 |
| Eliminated as codegen or already-fixed (baseline, superseded by §10/§12) | 148 (75 pure codegen + 73 A-side already matches the fixed macOS 26.7.2 function) |
| Deprioritized (bounds/guard, lock-counter atomic, other-CVE attribution, NAT64 feature work) | 124 |
| Unresolved, baseline (§2) | 152 |
| Plausible UAF-shaped candidates | **2** — `IOSKMapper::free`, `_ipc_port_dnnotify` |
| Eliminations independently re-tested (§10) | **29 confirmed, 87 revoked, 32 unresolved** |
| Consolidated final verdict (§12) | escalated **87**, unresolved **182**, deprioritized 124, eliminated **31**, plausible 2 |
| Exact 84495 patch site localized | **No** |
| Controlled kernel write demonstrated | **No** |
| Kernel read demonstrated | **No** |
| uid 0 / jailbreak demonstrated | **No** |

The matrix removes most of the delta from 84495 consideration and leaves two ownership-shaped
functions plus a set of explicitly-labelled unresolved clusters. Neither plausible function
contains a store of attacker-controlled data to an attacker-chosen address; both are
reference/NULL hardening on an object the kernel already owns.

A later, independent pass (§10–§12) re-tested the 148 eliminations with different
representations and repaired the ambiguous pairings with a global one-to-one assignment. It
**revoked 87 of the 148 eliminations** (59 because `A == macOS-fixed body` does not make the
iOS-side delta unreal, and 28 because object-relative memory traffic changed in a way the
mnemonic-delta test had missed), left 32 unresolved, and confirmed 29. The two plausible
candidates are unchanged, and no revoked elimination is promoted to a write/read candidate.

---

## 1. Inputs, tools, and what is new in this pass

Inputs:

- `lab/kc/kernel-24A446.decompressed` — vulnerable iOS core kernel (`com.apple.kernel`).
- `lab/kc/kernel-24B119.decompressed` — fixed iOS core kernel.
- `lab/tmp_work/mac_2671_2672_diff.json` — 129-row macOS 26.7.1→26.7.2 control delta.
- `lab/tmp_work/kdk_2672/.../kernel.release.t8142` + `.dSYM` — macOS 26.7.2 KDK symbols.
- `lab/tmp_work/cross_branch_84495_candidates.json` — 17 iOS/macOS shared changes (12 identical).
- Existing crash corpus under `results/crash_pulls_2026-11-01/` and `results/panic_pulls_2026-11-07/`.

New tools in this pass (existing tools and reports were not modified):

| Path | Purpose |
|---|---|
| `lab/kc/candidate_matrix.py` | Classifies every changed pair: codegen / bounds / lifetime / behavioral / unknown, with canonicalised callee identity |
| `lab/kc/candidate_triage.py` | Applies the five elimination methods, the fixed-reference check, and emits the 426-row matrix |
| `lab/kc/alignment_recheck.py` | Re-pairs the low-similarity rows and quantifies how many of the 426 are real same-function pairs (§9) |
| `lab/kc/elimination_verify.py` | Independently re-tests the 148 eliminations with representations that did not produce them (§10) |
| `lab/kc/pair_repair.py` | Global (Hungarian) one-to-one re-pairing of the ambiguous rows, with a whole-audit sanity check (§11) |
| `lab/kc/final_triage.py` | Consolidates the baseline verdict, the elimination re-test and the pairing repair into one final row verdict (§12) |
| `lab/kc/dbg_row.py` | Per-row diagnostic dump (class histogram, opcode delta, sequence similarity, best B matches, both bodies) |
| `lab/tmp_work/candidate_matrix.{json,csv,txt}` | Raw classification of all 426 pairs |
| `lab/tmp_work/candidate_triage.{json,csv,md,txt}` | Verdicts, evidence, and the appendix table |
| `lab/tmp_work/alignment_recheck.{json,md}` | Per-row pairing audit |
| `lab/tmp_work/elimination_verify.{json,md,txt}` | Per-row result of the independent elimination re-test (§10) |
| `lab/tmp_work/pair_repair.{json,md,txt}` | Per-row result of the global one-to-one pairing repair (§11) |
| `lab/tmp_work/final_triage.{json,md,txt}` | Consolidated final verdict for all 426 rows (§12) |

Reproduce:

```
/usr/bin/python3 lab/kc/candidate_matrix.py --min-insns 0 \
    --json lab/tmp_work/candidate_matrix.json --csv lab/tmp_work/candidate_matrix.csv
/usr/bin/python3 lab/kc/candidate_triage.py
/usr/bin/python3 lab/kc/alignment_recheck.py
/usr/bin/python3 lab/kc/elimination_verify.py
/usr/bin/python3 lab/kc/pair_repair.py --sanity
/usr/bin/python3 lab/kc/final_triage.py
```

### 1.1 The five methods actually applied

1. **Patch classification.** For each pair, the mnemonic multiset delta is computed on both
   sides. A change is classified `codegen` only when it adds/removes instruction-selection
   mnemonics with no call, branch, bound-check, or atomic delta. `bounds` requires compare/branch
   style additions with no callee change. `lifetime` requires a read-modify-write atomic or a
   lifetime-verb callee. `behavioral` requires a canonicalised call-graph change. Everything
   else is `unknown`.
2. **Object lifetime.** Added RMW atomics are classified by their actual context, not by
   mnemonic alone:
   - `casa`/`casl` next to `ldr wN,[tpidr_el1,#0x4e8]` is the inlined ticket mutex;
   - `ldrh wN,[tpidr_el1,#0x1b0]` with an `lsl #14` scaled base is a per-CPU counter;
   - `mov wN,#-1; ldadd …; cbz/cmp #1` is a refcount decrement;
   - `ldadd wN,wN` followed by `cbz` is a refcount retain.
   This distinction is why the 38 IGMP/MLD6/ip6/ptmx rows that the raw classifier called
   "lifetime" are deprioritized rather than promoted.
3. **CVE attribution.** Only two attributions are treated as independently supported:
   CVE-2026-112476 (mbuf checksum read bounds) and the CVE-2026-112576 COW **cluster**.
   112507/112474 are explicitly **not** assigned to the Mach-port request-table wave because
   that wave also changed on macOS 26.7.2, where neither CVE is credited.
4. **Cross-version comparison.** A transferred name is looked up in the macOS 26.7.2 KDK; if the
   A-side mnemonic key equals the fixed macOS function, the vulnerable build already carries the
   fixed instruction mix and the function cannot be the shared 84495 fix site. If the B-side key
   equals it, the pair is confirmed as the fixed implementation.
5. **Crash analysis.** The existing crash corpus is read only, and checked for source-file or
   function overlap with the matrix. No new device test was performed.

### 1.2 An important correction: the 426 "pairs" are not all same-function pairs

`cross_branch_patch_match.ios_align()` uses `difflib.SequenceMatcher` on whole-kernel mnemonic
keys. Inside a `replace` block it pairs the k-th A function with the k-th B function by ordinal.
For a multi-function replace block that is **not** a function-identity guarantee.

Two checks quantify the damage:

- **Alignment-suspect:** mnemonic sequence similarity between the two bodies `< 0.35` in 12
  rows (e.g. 141→35 insns at similarity 0.10). These are not analysable as a pair and are marked
  `unresolved / alignment-suspect`.
- **Fixed-reference match:** in 73 rows the A-side key equals the macOS 26.7.2 fixed function of
  the same transferred name. The vulnerable build therefore already has the fixed implementation;
  the B-side address is a different function. These are marked `eliminated / fixed-reference`.

This means the earlier "426 changed pairs" figure is an upper bound on the number of real
same-function patches. The matrix reports what is actually supportable per row.

---

## 2. The matrix: class and verdict counts

Classification of all 426 rows (the raw classifier of `candidate_matrix.py`):

| Class | Count |
|---|---|
| codegen | 116 |
| bounds | 85 |
| lifetime | 54 |
| behavioral | 82 |
| unknown | 89 |
| **total** | **426** |

Final verdict by class:

| Verdict | lifetime | behavioral | bounds | codegen | unknown | total |
|---|---|---|---|---|---|---|
| plausible | 1 | 0 | 0 | 0 | 1 | **2** |
| unresolved | 9 | 67 | 2 | 0 | 74 | **152** |
| deprioritized | 38 | 4 | 75 | 6 | 1 | **124** |
| eliminated | 6 | 11 | 8 | 110 | 13 | **148** |
| **total** | **54** | **82** | **85** | **116** | **89** | **426** |

Every row's address, name, class, subsystem, similarity, fixed-reference flag, atoms, and
one-line evidence is in Appendix A and in `lab/tmp_work/candidate_triage.csv`.

---

## 3. What the elimination found

### 3.1 Eliminated — 148

**75 pure codegen.** These add/remove only register, width, immediate, spill, or addressing
mnemonics; no call, branch, bound-check, or RMW atomic delta. Examples: the `_ptsstart`/`_ptsstop`/
`_ptcselect` `ldr→ldrh` width changes, `_flow_divert_init` `stp→str`, the IOService RPC dispatch
thunks that differ by a single `mov`/`nop`. There is no semantic change to review.

**73 fixed-reference match.** The A-side mnemonic key equals the macOS 26.7.2 KDK function with
the same transferred name. Representative rows:

| A (24A446) | function | class | why this is not 84495 |
|---|---|---|---|
| `0xfffffff00a6fa200` | `_fill_procworkqueue` | lifetime | A key `4287449d` == KDK fixed key; the B-side 85→200 "pair" is a different function |
| `0xfffffff00a2fbea4` | `_os_ref_release_live_locked_raw` | behavioral | A key `a92c73be` == KDK fixed 12-insn function; B is a 63-insn mispair |
| `0xfffffff00a7a3ac8` | `_ptmx_kqops_touch` | lifetime | A key == KDK fixed; the added `casa`/`casl` are the inlined mutex in the B-side mispair |
| `0xfffffff00a4a0b64` | `_dlil_clat46` | lifetime | A key == KDK fixed; the `_nat464_*` call growth belongs to the B-side feature work |

Caveat: this is mnemonic-key equality, not byte equality, and it is only available for the 86
named rows. It establishes "not the shared macOS/iOS fix site", not "not changed on iOS".

### 3.2 Deprioritized — 124

| Reason | Count | Evidence |
|---|---|---|
| bounds / guard hardening | 75 | Adds compare/branch (`cmp`, `b.hi`, `cbz`, `tbnz`, `brk`) to an existing path; no callee change, no refcount operation. A bounds guard is not a UAF ownership fix. |
| lock/counter atomic, not refcount | 38 | Added `casa`/`casl` sits on `tpidr_el1+0x4e8` (ticket mutex) or the atomic is a per-CPU statistics counter. The IGMP/MLD6/ip6/ptmx rows in this bucket are the clearest examples. |
| CVE-2026-112476 (mbuf read bounds) | 2 | `_m_sum16` (`0xfffffff00a7b9394→0xfffffff00a7fce5c`) and `_m_adj_sum16` (`0xfffffff00a7b9148→0xfffffff00a7fcc04`) add 64-bit endpoint checks (`add x`, `cmp x`, `b.hi`) before the checksum walk. Read-bounds, not lifetime. |
| 112507/112474 request-table (contradicted) | 1 | `0xfffffff00a215050→0xfffffff00a255120`: the check/store pair gains `cbz`/`b.hi`/`cbnz`/`brk`. iOS-only CVEs, but the same wave changed on macOS 26.7.2 where they are not credited. |
| NAT64/network feature work | 4 | Call-graph additions are `_nat464_*`/`_pbuf_*`/`_dlil_*`; feature port, not an ownership fix. |
| small codegen with a single guard | 5 | e.g. `_abort_with_payload` `+cmp/+2 insns`; one local check, no lifetime mechanism. |
| other | 1 | single unknown-class row with no lifetime signal. |

### 3.3 Unresolved — 152

| Reason | Count | Meaning |
|---|---|---|
| identity-poor | 68 | No symbol, no source literal, no call/atomic signal. The row cannot be promoted or eliminated on the available evidence. |
| call-graph change, no lifetime callee | 57 | A real callee-set change (often `memcpy`/`panic`/`snprintf`) but no ownership operation. |
| VM/COW cluster | 10 | Source files `vm_object_internal.h` / `vm_fault.c`; overlaps CVE-2026-112576 and other VM CVEs. The iOS image is stripped, so the named macOS COW functions cannot be separated from this cluster per-function. |
| alignment-suspect | 9 | Similarity `< 0.35`; the two addresses are not a reliable function pair. (12 rows are below 0.35; 3 were already eliminated as `A==fix`.) See §9 for the full pairing audit. |
| refcount-shaped, no identity | 8 | A refcount decrement/retain is present, but the function has no name and no source literal. Network/packet reference drops are plausible; they are not attributable to 84495. |

The 10 VM-cluster rows are the most important unresolved block. On the macOS control the COW
fix is named: `_vm_object_get_locked_copy` (12→55 insns), new `_vm_fault_need_copy_on_read` (57),
new `_vm_page_push_to_copy` (256), plus `_vm_fault_page` (2218→2034). The iOS rows in this
cluster (`0xfffffff00a2f1118`, `0xfffffff00a2f2c2c`, `0xfffffff00a2f8c00`, `0xfffffff00a2ff1dc`,
`0xfffffff00a365794`, `0xfffffff00a2f72b8`, `0xfffffff00a2fe098`, `0xfffffff00a33ca04`,
`0xfffffff00a33f0c8`, `0xfffffff00a3660c0`) carry the same source files but cannot be resolved
further without symbols. They are **not** assigned to 84495.

### 3.4 Plausible — 2

Only two rows survive both the pair-similarity and ownership tests.

#### (a) `IOSKMapper::free` — `0xfffffff00aa064c4 → 0xfffffff00aa4ab1c`

- 78→95 insns, sequence similarity **0.89**, both-branch **Y/Y**, B-side key **==** macOS 26.7.2.
- A: `stp xzr, xzr, [x19, #0x10]` — clears the two mapper-owned references.
- B:
  ```
  ldr x0,[x19,#0x18] ; cbz … ; bl <release> ; str xzr,[x19,#0x18]
  ldr x0,[x19,#0x10] ; cbz …
  add x8,x0,#0x10 ; mov w9,#-1 ; ldaddl w9,w9,[x8]   ; refcount decrement
  cbz w9, … ; subs w1,w9,#1 ; b.eq … ; bl <os_ref/free> ; str xzr,[x19,#0x10]
  ```
- The matching `IOSKMapper::initWithTask` also changed (macOS 278→276), and the init+free pair
  with an added atomic release is the signature of a **hold-while-mapped / drop-on-free** fix.
- This is a lifetime fix in the skywalk mapper. It is not a write primitive: the added operation
  decrements a reference on an object the mapper already owns.

#### (b) `_ipc_port_dnnotify` — `0xfffffff00a215e24 → 0xfffffff00a255f04`

- 61→57 insns, similarity **0.71**, both-branch **Y/Y**, B-side key **==** macOS 26.7.2.
- Delta: `+mov×2 +ldr +cbz +b +bl` / `−cmp×3 −add×2 −b.ne×2 −ccmp −ldur −sub −b.hi`.
- The B walk over the port's dead-name request table adds NULL/liveness guards and reloads the
  entry pointer before each callout:
  ```
  x20 = base + count ; cmp x8,x20 ; b.ls     ; guarded bound
  cbnz x19, …                                ; guarded base
  cbz  x19 -> exit                           ; NULL-safe
  ldr  w1,[x19,#8]                           ; entry type reloaded
  ldr  x16,[x19] ; cbz x16 -> back-edge      ; reload + NULL check
  bl   <notify callout>
  ```
- Shape: lifetime/NULL hardening in `ipc_port.c`. The stores are the table's own bookkeeping,
  not an attacker-directed write.
- Pair similarity 0.71 is below the 0.8 "byte-matched" comfort line; identity is provisional
  even though the B-side key equals the fixed KDK function.

Both are "plausible" in the only sense this report uses: they cannot be excluded as the 84495
fix, and they are ownership-shaped. Neither is evidence of a controlled kernel write.

---

## 4. Cross-reference to independently supported CVE attributions

The delta is not one bug. It contains at least the fixes for the iOS 27.2 kernel CVEs
`112576, 112606, 65350, 112679, 112517, 112516, 112514, 112507, 84495, 112474, 112698, 112501,
112476, 112665, 112624`. The matrix keeps only two attributions that the artifacts actually
support:

1. **CVE-2026-112476 — mbuf checksum read bounds.** `_m_sum16` and `_m_adj_sum16` carry the
   `invalid mbuf chain` / `off+len` diagnostics and add 64-bit endpoint checks. These are
   deprioritized for 84495. (The iOS addresses are confirmed in
   `results/m_adj_sum16_offset_bounds_recheck_2026-11-10.md`; the matrix reproduces them.)
2. **CVE-2026-112576 — COW cluster.** Named on the macOS control (`_vm_object_get_locked_copy`,
   `_vm_fault_need_copy_on_read`, `_vm_page_push_to_copy`). On iOS only the source files survive,
   so the 10 VM rows stay `unresolved` with the cluster annotation, not `plausible`.

Explicitly rejected attributions:

- **112507/112474 → Mach-port request-table.** Those two CVEs are iOS-only, but the request-table
  wave also changed on macOS 26.7.2, where neither is credited. The guard at
  `0xfffffff00a215050` is therefore kept separate and deprioritized.
- **Shared change → 84495.** The two advisories share several UAFs (`65350`, `112517`, `112516`,
  `112514`, `84495`), so a change present on both branches is necessary but not sufficient for
  84495. `IOSKMapper::free` and `_ipc_port_dnnotify` are the only shared-identical, ownership-shaped
  rows left; that is why they are "plausible", not "identified".
- **84495 vs macOS-only 86916.** 86916 is absent from the iOS advisory and cannot be separated
  from 84495 in the macOS 26.7.1→26.7.2 delta. No function is assigned to 86916 either.

---

## 5. Crash-record review (existing corpus only)

No new crash was produced. The two recorded kernel incidents do not intersect the matrix:

| Record | Signature | Relation to this matrix |
|---|---|---|
| `results/crash_pulls_2026-11-01/videocodecd-2026-11-01-165315.ips` | AppleAVE2 data abort, fixed-address store `far=0x59` in the codec path | AppleAVE2 is a kext, not `com.apple.kernel`; no source-file hit in the matrix |
| `results/panic_pulls_2026-11-07/panic-full-2026-11-07-185735.ips` | IOSurface notify `lck_mtx_lock(NULL)`, deterministic stale-client DoS | IOSurface is a kext path; already attributed to CVE-2026-112477, not 84495 |

The prior live IPC runs (`ipc1race 30 6`, `ipc1race 60 8`, `ipclong 2 4000 4`) survived with
uid 501 and no credential or mapping change. They exercise the request-table path that is now
deprioritized, so they do not support 84495 either.

---

## 6. What remains, and why

**Remaining plausible (2).**

1. `IOSKMapper::free` — the only row with both a strong refcount delta and a confirmed
   fixed-reference B-side in a lifetime-relevant object. Remains because the fix is an ownership
   hold/drop in exactly the shape a UAF fix takes, and no artifact excludes it.
2. `_ipc_port_dnnotify` — the only shared-identical Mach-port row with a named identity and a
   liveness/NULL rewrite. Remains because the dead-name walk is a lifetime-sensitive path, and
   both branches carry the same change.

**Remaining unresolved (152), in priority order.**

- The 10 VM/COW rows: cannot be separated from CVE-2026-112576 and other VM CVEs without symbols.
- The 8 refcount-shaped network rows: genuine reference drops, but no identity and no 84495 link.
- The 57 call-graph-only rows: real semantic changes, no ownership operation identified.
- The 9 alignment-suspect rows: the address pair is wrong; the real A-side change is unanalysed.
  §9 now supplies the correct B-side partner for most of them (audit: 16 mispairings, 9
  near-identical repairs, 2 ambiguous, 4 with no counterpart).
- The 68 identity-poor rows: no evidence either way.

**Eliminated (148) and deprioritized (124)** are excluded from further 84495 work unless new
symbols, a public PoC, or an Apple attribution appears.

---

## 7. Limits and residual risk

1. **Pairing is ordinal inside replace blocks.** The 426-row set is not 426 confirmed
   same-function patches. 73 rows are fixed-reference mismatches and 16 are demonstrably
   mispaired (audit in §9); 9 of those repairs are near-identical, so the supportable count of
   genuinely changed same-function pairs is ≤ 346.
2. **Names are transferred, not authoritative.** 86 of 426 rows have a KDK name; the transfer is
   by mnemonic key, so identical-code collisions are possible.
3. **Mnemonic-key equality is not byte equality.** The fixed-reference check is high-confidence
   for large functions, weaker for tiny thunks.
4. **Atomic context is local.** The lock/counter discriminator inspects the eight instructions
   before and three after each atomic; it is not a full dataflow proof.
5. **Only `com.apple.kernel` is covered.** The matrix does not cover kexts (AppleAVE2, IOSurface),
   which is why the crash corpus has no intersection.
6. **No 84495-specific trigger was run.** No corruption, read, write, uid 0, or jailbreak is
   claimed on the strength of the advisory wording alone.

---

## 8. Verdict

- **Confirmed:** CVE-2026-84495 is a genuine core-kernel use-after-free fixed in the 27.2 train;
  this build is in scope. (Vendor advisory, prior report.)
- **Not localized:** the exact 84495 function. The matrix narrows the residual to 2 plausible
  ownership-shaped functions plus specific unresolved clusters.
- **No kernel memory corruption observed**, no controlled kernel write, no kernel read, no uid 0,
  no jailbreak. The two plausible candidates are reference/NULL hardening, not value-write
  primitives.

---

## 9. Pairing audit — how many of the "426 pairs" are real

Section 1.2 flagged the risk; this section quantifies it. `lab/kc/alignment_recheck.py`
audits every row whose ordinal mnemonic-sequence similarity is below 0.60 and, for each such
A-side function, searches the B-side neighbourhood (±0x30000 around the ordinal partner)
for the best mnemonic-sequence match.

### 9.1 Result

| Measure | Count |
|---|---|
| Rows total | 426 |
| Rows audited (ordinal similarity < 0.60) | **20** |
| — strict alignment-suspect (similarity < 0.35) | 12 |
| Demonstrated mispairings (a better B-side match ≥ 0.60 exists) | **16** |
| — repaired pair is near-identical (≥ 0.90), i.e. the A function did not really change | 9 (7 beyond the 73 `A==fix`) |
| — ambiguous repair (two A rows claim the same B) | 2 |
| — already eliminated as `A==fix` | 4 |
| No better pairing found (genuine split/merge or absent counterpart) | 4 |

### 9.2 The audited rows

| A (24A446) | ordinal B | sim | better B | sim | audit | note |
|---|---|---|---|---|---|---|
| `0xfffffff00a4ded50` | `0xfffffff00a5200d0` | 0.09 | `0xfffffff00a520168` | 0.91 | mispaired-repairable | near-identical repair → no real change |
| `0xfffffff00aa79a90` | `0xfffffff00aabe6e0` | 0.10 | `0xfffffff00aabe76c` | 0.96 | mispaired-repairable | near-identical repair → no real change |
| `0xfffffff00a55bc88` | `0xfffffff00a59d840` | 0.11 | `0xfffffff00a59d8b0` | 0.92 | mispaired-repairable | near-identical repair → no real change |
| `0xfffffff00a4df120` | `0xfffffff00a520168` | 0.26 | `0xfffffff00a520558` | 1.00 | mispaired-repairable | repaired pair identical → no real change |
| `0xfffffff00a33c53c` | `0xfffffff00a37d224` | 0.38 | `0xfffffff00a383de4` | 1.00 | mispaired-repairable | repaired pair identical → no real change |
| `0xfffffff00a58824c` | `0xfffffff00a5ca368` | 0.57 | `0xfffffff00a5ca0e0` | 0.91 | mispaired-ambiguous | same B claimed by more than one A row |
| `0xfffffff00a58953c` | `0xfffffff00a5cb7f4` | 0.57 | `0xfffffff00a5ca0e0` | 0.91 | mispaired-ambiguous | same B claimed by more than one A row |
| `0xfffffff00a343268` | `0xfffffff00a383de4` | 0.19 | `0xfffffff00a383e0c` | 0.79 | mispaired-repairable | delta must be re-derived from the correct pair |
| `0xfffffff00a4df7bc` | `0xfffffff00a520558` | 0.33 | `0xfffffff00a520bfc` | 0.90 | mispaired-repairable | delta must be re-derived from the correct pair |
| `0xfffffff00a7fa970` | `0xfffffff00a83e548` | 0.52 | `0xfffffff00a83e4fc` | 0.64 | mispaired-repairable | delta must be re-derived from the correct pair |
| `0xfffffff00aa75b08` | `0xfffffff00aaba724` | 0.30 | `0xfffffff00aaba7b0` | 0.68 | mispaired-repairable | delta must be re-derived from the correct pair |
| `0xfffffff00aa31398` | `0xfffffff00aa7599c` | 0.23 | `0xfffffff00aa6a730` | 0.68 | mispaired-repairable | best counterpart transfers as `sysctl_aotmodebits` |
| `0xfffffff00a4a09fc` | `0xfffffff00a4e1b14` | 0.20 | `0xfffffff00a4e42fc` | 0.37 | unresolved | no better pairing; best name `_ether_inet_resolve_multi` |
| `0xfffffff00a5852dc` | `0xfffffff00a5c71d4` | 0.54 | `0xfffffff00a5c71d4` | 0.54 | unresolved | ordinal pair is already the best |
| `0xfffffff00a2fbea4` | `0xfffffff00a33c1ac` | 0.19 | `0xfffffff00a31d508` | 0.60 | eliminated | `A==fix` (`_os_ref_release_live_locked_raw`) |
| `0xfffffff00a910e90` | `0xfffffff00a954a08` | 0.55 | `0xfffffff00a954c94` | 0.93 | eliminated | `A==fix` (IOService `CoreAnalyticsSendEvent`) |
| `0xfffffff00a4a0b64` | `0xfffffff00a4e1ecc` | 0.51 | `0xfffffff00a4e1b14` | 0.88 | eliminated | `A==fix` (`_dlil_clat46`) |
| `0xfffffff00a7a3b98` | `0xfffffff00a7e73f8` | 0.33 | `0xfffffff00a7dfd74` | 0.92 | eliminated | `A==fix`; the 0.92 match is a key collision (`_filt_ttyevent`) |
| `0xfffffff00a6fa200` | `0xfffffff00a73d66c` | 0.56 | `0xfffffff00a73d66c` | 0.56 | eliminated | `A==fix` (`_fill_procworkqueue`); ordinal is best |
| `0xfffffff00a22ece0` | `0xfffffff00a26ee88` | 0.08 | `0xfffffff00a24a710` | 0.57 | eliminated | `A==fix` |

(Full machine-readable form: `lab/tmp_work/alignment_recheck.{json,md}`.)

### 9.3 What the audit changes

1. **The 426 figure is an upper bound on genuinely changed same-function pairs.** 73 rows are
   `A==fix` and a further 7 rows are demonstrated mispairings whose repaired counterpart is
   near-identical, so nothing in that function changed. A supportable working figure is
   **≤ 346 changed same-function pairs**, with 2 repairs ambiguous and 4 rows having no
   B-side counterpart at all.
2. **The deltas of the 7 partial repairs are unreliable as listed.** For
   `0xfffffff00a343268`, `0xfffffff00a4df7bc`, `0xfffffff00a7fa970`, `0xfffffff00aa75b08`,
   `0xfffffff00aa31398`, `0xfffffff00a2fbea4`, `0xfffffff00a4a0b64` the correct B-side partner
   is a different address than the matrix lists, so those rows should be re-derived before
   their class is trusted. Their corrected similarity (0.60–0.90) is high enough that the
   change is real but the listed delta belongs to a different function.
3. **No repaired counterpart is an ownership function.** The only names that transfer to the
   repaired counterparts are `sysctl_aotmodebits` (a sysctl helper) and `_filt_ttyevent`
   (a key collision, demonstrably a different tty function). No repaired pair reveals a
   release/retain refcount fix. **The plausible shortlist (`IOSKMapper::free`,
   `_ipc_port_dnnotify`) is unchanged by the audit**, and no row moves from unresolved/
   deprioritized into plausible.
4. **The 2 ambiguous repairs** (`0x58824c`, `0x58953c` both matching `0x5ca0e0`) show that
   mnemonic-based re-pairing can itself be one-to-many; they stay unresolved.
5. **The 4 rows with no better counterpart** (`0x4a09fc`, `0x5852dc`, `0x6fa200`, `0xa22ece0`)
   are consistent with a function split/merge in the 27.2 rebuild rather than a mispairing.

### 9.4 Ordering of the remaining work

The pairing audit does not add a 84495 candidate, but it does reprioritize the unresolved
block: re-deriving the 16 mispaired rows is cheap and deterministic (the correct partner is
now known by address), whereas the 10 VM/COW-cluster rows and the 68 identity-poor rows need
symbols or a public reproducer. Neither path is expected to produce a write primitive on the
evidence available.

---

## 10. Independent verification of the 148 eliminations

Section 3 eliminated 148 rows for two stated reasons: **pure codegen** (75 rows) and
**`A`-side already matches the fixed macOS 26.7.2 body** (73 rows). Both reasons are
single-argument, and a single-argument elimination is exactly where a systematic error hides. This
section re-tests every one of the 148 rows with representations that did **not** produce the
verdict.

### 10.1 Method

`lab/kc/elimination_verify.py` re-tests each eliminated row using:

1. **Semantic class, not mnemonic multiset.** Each capstone opcode id is mapped to a behaviour
   class (`call`, `branch`, `bcond`, `compare`, `atomic`, `load`/`load_acq`, `store`/`store_rel`,
   `fence`, `assert`, `arith`, `marker`). The ordered projection onto the behaviour classes
   (the *skeleton*) is insensitive to register allocation, spill placement and width selection,
   but a real added guard, lock, call or memory access moves it.
2. **Object-vs-stack memory accounting.** Memory accesses are weighted by the number of registers
   moved (`ldp`/`stp` move two values) and split by base register. Only **object-relative** traffic
   can carry semantics; `sp`/`wsp`/`x29`-relative traffic is spill/`stp` fusion and stays codegen.
   This is the split that the original mnemonic-delta test could not see.
3. **Name identity from the KDK.** The mnemonic key of the A body, of the ordinal B body and of
   the best-matching B body are each transferred through the macOS 26.7.2 symbol table to a unique
   name (or none).
4. **A re-pairing decision.** If an alternate B in the ±0x40000 window beats the ordinal B by a
   decisive margin (≥ 0.10, or an almost-exact match the ordinal is not, or the ordinal is below
   0.60), the row is re-paired to it; if the two are a near tie, the row is `pairing-ambiguous`
   and cannot be adjudicated.

A codegen elimination is **confirmed** only if it is the same function *and* the call multiset,
skeleton, behaviour counts, object reads, object writes and size (±2) are all unchanged. A
fixed-reference elimination is only valid if the A body really is the KDK function *and* the true
counterpart is unchanged.

### 10.2 Result

| Category | Count | Verdict |
|---|---|---|
| `codegen-confirmed` | 26 | confirmed |
| `fixed-ref-mispaired-unchanged` | 2 | confirmed |
| `fixed-ref-codegen-only` | 1 | confirmed |
| `codegen-escalated` | 28 | **escalated** |
| `fixed-ref-but-real-change` | 59 | **escalated** |
| `fixed-ref-mispaired-changed` | 9 | unresolved |
| `pairing-ambiguous` | 23 | unresolved |

**29 confirmed, 87 revoked, 32 left unresolved.** The two reasons failed in different ways and are
treated separately below.

### 10.3 The `A == fix` premise does not hold — 59 rows revoked

73 rows were eliminated because the A-side body equals the macOS 26.7.2 fixed function of the same
name. That test asks *"does the vulnerable build already contain the fixed code?"* It does not ask
*"is this A→B change real?"* — and those are different questions. A function can match the fixed
body on macOS and still be genuinely changed in the iOS 24A446→24B119 delta; the macOS match only
shows that one tree's A already has the new code, not that the iOS-side B-side delta is a
mispairing.

Re-testing found **59 of the 73** in exactly that state: A's body still matches the KDK function
(sequence similarity 0.94–1.00), yet the true counterpart in B differs semantically. For all 59,
the ordinal-B key transfers to **no unique KDK name** and the best-matching B *is* the ordinal B —
i.e. there is no better partner to re-pair to, and the delta is real. Examples:

| A (24A446) | name | seq A↔B | semantic delta |
|---|---|---|---|
| `fffffff00a6fa200` | `_fill_procworkqueue` | 0.57 | large added block incl. `casa`/`casl`/`ldadd`, calls, guards |
| `fffffff00a6d35f8` | `_route6_input` | 0.87 | added `ldadd` (refcount acquire) + reworked control flow |
| `fffffff00a576664` | `_pf_normalize_tcpopt` | 0.99 | added compare + branch (a new bound check) |
| `fffffff00a77fe18` | `_mbuf_inet_cksum` | 0.78 | added `ldrh` + bounds test + early `ret` |
| `fffffff00a7a38a0` | `_ptmx_kqops_process` | 0.64 | added ticket-mutex `casa`/`casl` path |
| `fffffff00a90e4c4` | `OSObject::SetDispatchQueue_Invoke` | 0.94 | added object RMW + `ldp` fusion (see below) |

**The 33-row IORPC macro cluster.** 33 of the 59 carry one identical delta shape: an added
**non-atomic** read-modify-write flag-clear

```
ldr  xN, [obj, #8]
and  xN, xN, #~0x100
str  xN, [obj, #8]
```

plus `ldp` fusion of adjacent `ldr` pairs (removed 3× `ldr` per `ldp`; the ratios are exactly
`and:ldp:str : ldr` = `1:2:1 : 3`, scaling as `1,2,4,5,7,8,10,14`). The affected names are the
`_Invoke`/`_Dispatch` thunks of `OSObject`, `OSAction`, `IOService`, `IOMemoryDescriptor`,
`IOBufferMemoryDescriptor`, `IODispatchSource`, `IODispatchQueue`, `IOInterruptDispatchSource`,
`IODataQueueDispatchSource`, `IOServiceNotificationDispatchSource` and `IOUserServer`
(`SetDispatchQueue`, `CopyDispatchQueue`, `Create`, `CreateMapping`, `CheckForWork`,
`InterruptOccurred`, `CopyNextNotification`, `Dispatch`, …). One source-level change to the IORPC
dispatch macro appears in every generated thunk; it is **not 33 separate fixes**, and it is **not**
a retain/release/free — the RMW is a plain load/and/store of a flag word, so it carries **no UAF
shape**. Representative row: `IODispatchQueue::Dispatch(IORPC)` `0xfffffff00a918f50` →
`0xfffffff00a95ce9c` (sequence similarity 0.95).

The remaining 26 of the 59 are scattered per-function changes (`_nat464_translate_46`,
`_ubc_msync`, `_null_getnewvnode`, `_dev_free_name`, `_i_coal_jetsam_*`, `_abort_with_payload`,
`_pktap_detach`, `_rt6_deleteroute`, `_unp_dispose`, …), each with its own delta. **None is a
release/retain/free ownership fix.**

### 10.4 Object-relative vs stack-relative memory traffic — 28 rows revoked

The original codegen test compared mnemonic multisets. That cannot distinguish a spill change from
a real memory-access change: `ldr x9,[x8]` (an object read) and `ldr x9,[sp,#0x18]` (a spill) are
the same mnemonic. Re-testing with the object/stack split revoked **28** rows whose
**object-relative** read or write count changed:

| Failure | Rows |
|---|---|
| object reads changed (only) | 21 |
| object writes changed (only) | 3 |
| skeleton / behaviour counts changed too | 7 |

Example: `0xfffffff00a21b840` lost one object read (`object reads 44→43`) and was eliminated as
"pure codegen" — a lost memory access is not codegen. `0xfffffff00a35110c`,
`0xfffffff00a34c868` and `0xfffffff00a3fcfbc` additionally changed their behaviour skeleton and
counts, i.e. a guard or call appeared. **3** of the former codegen eliminations were stack-only
and stayed confirmed on the strength of that split alone.

### 10.5 The 29 confirmations

26 rows are genuine pure-codegen changes whose skeleton, calls, compares and *object* memory
accounting are all unchanged (2 of them changed only stack spill traffic). 1 row
(`fixed-ref-codegen-only`) has a real A→B delta but a pure-codegen one. 2 rows
(`_os_ref_release_live_locked_raw`, `_droptap_detach`) were *fixed-reference mispairings*: the
listed ordinal B was a different function, and the true counterpart (found at `0xa372c5c` and
`0xa5c8e98` respectively, sequence similarity 1.00) is unchanged — so the function genuinely did
not change and the elimination stands on corrected grounds.

### 10.6 What this revocation does and does not change

- It **removes the "86 more rows are already fixed" comfort from §3.1.** A supportable count of
  rows that are demonstrably not a 84495 site is **31**, not 148.
- It **does not promote any row to a candidate.** The 87 revoked rows are escalated to "changed,
  not codegen, not fixed — class from §2", i.e. the same unresolved/escalated pool. The one
  ownership-shaped pattern in the revoked set (the `_route6_input` `ldadd`, the
  `_ptmx_kqops_process` ticket-mutex path) is a refcount/lock acquire, not a free, and both are
  already flagged elsewhere; the IORPC cluster is a non-atomic flag clear with no lifetime
  meaning.
- The 2 plausible candidates (`IOSKMapper::free`, `_ipc_port_dnnotify`) are **not** among the 148
  and were not touched by this pass.

---

## 11. Global one-to-one pairing repair

Section 9 re-paired the 20 lowest-similarity rows with a *local* best-match search. A local search
can assign several A functions to one B function and leave others unmatched. This section solves
the assignment as a **global, one-to-one** problem.

### 11.1 Method

`lab/kc/pair_repair.py` builds a weight matrix over the audited A rows and the union of their
candidate B functions (every B within ±0x40000 of the ordinal partner, order-sensitive sequence
similarity ≥ 0.50), then maximises total similarity using the exact Hungarian algorithm
(`scipy.optimize.linear_sum_assignment`) with dummy slots so a row may legitimately stay
unmatched. Repaired verdicts:

| Verdict | Meaning |
|---|---|
| `repaired-identical` | the new counterpart is the same function and essentially unchanged (≥ 0.99): the ordinal delta was a mispairing |
| `repaired-changed` | a genuine counterpart exists and differs: real change |
| `no-counterpart` | no acceptable counterpart (split/merge/absent): the row cannot be adjudicated |
| `repaired-name-mismatch` | the best-scoring B carries a *different* KDK name: proximity, not identity |
| `confirms-ordinal` | the global optimum keeps the ordinal B |

### 11.2 Sanity check

The same solver is run over the **full 426-row change set** (§1.2's target) with a ±0x20000
window. If the method were unsound it would move rows that are already confidently paired. Result:

| Measure | Result |
|---|---|
| Rows whose ordinal B is reproduced | **381 / 426** |
| — of the already-confident rows (ordinal sim ≥ 0.90) | **256 / 261 (98.1%)** |
| Rows reassigned by the global optimum | 45 |

The 45 reassignments are the rows where the ordinal rule is weakest, so the method agrees with the
ordinal pairing wherever there is real evidence and disagrees only where there is not — the
behaviour a repair method should show.

### 11.3 The repairs

| A (24A446) | name | ordinal B | sim | repaired B | sim | verdict |
|---|---|---|---|---|---|---|
| `fffffff00a2fbea4` | `_os_ref_release_live_locked_raw` | `fffffff00a33c1ac` | 0.19 | `fffffff00a372c5c` | 1.00 | **repaired-identical** |
| `fffffff00a33c53c` | — | `fffffff00a37d224` | 0.38 | `fffffff00a383de4` | 1.00 | **repaired-identical** |
| `fffffff00a4df120` | — | `fffffff00a520168` | 0.26 | `fffffff00a520558` | 1.00 | **repaired-identical** |
| `fffffff00a4a0b64` | `_dlil_clat46` | `fffffff00a4e1ecc` | 0.51 | `fffffff00a4e1b14` | 0.89 | repaired-changed |
| `fffffff00a4ded50` | — | `fffffff00a5200d0` | 0.09 | `fffffff00a520168` | 0.91 | repaired-changed |
| `fffffff00a910e90` | `IOService::CoreAnalyticsSendEvent_Invoke` | `fffffff00a954a08` | 0.55 | `fffffff00a954c94` | 0.95 | repaired-changed |
| `fffffff00a343268` | — | `fffffff00a383de4` | 0.19 | `fffffff00a383e0c` | 0.79 | repaired-changed |
| `fffffff00a58824c` | — | `fffffff00a5ca368` | 0.57 | `fffffff00a5ca0e0` | 0.91 | repaired-changed |
| `fffffff00a58953c` | — | `fffffff00a5cb7f4` | 0.57 | `fffffff00a5cb56c` | 0.91 | repaired-changed |
| `fffffff00a5852dc`, `fffffff00a6fa200` | `_fill_procworkqueue` | (ordinal) | | (ordinal) | 0.53 / 0.58 | confirms-ordinal |
| `fffffff00a7a3b98` | `_ptmx_kqops_event` | `fffffff00a7e73f8` | 0.33 | `fffffff00a7dfd74` | 0.92 | repaired-name-mismatch |
| `fffffff00a22ece0` | `_i_coal_jetsam_get_taskrole` | `fffffff00a26ee88` | 0.08 | — | — | no-counterpart |
| `fffffff00a4a09fc` | — | `fffffff00a4e1b14` | 0.20 | — | — | no-counterpart |

(Five further `repaired-changed` rows — `0x55bc88`, `0x7fa970`, `0xa31398`, `0xa75b08`,
`0xa79a90` — move to a corrected counterpart at similarity 0.53–0.94.) The collision the local
search left behind (§9.3 item 4) is resolved: `0x58824c` → `0x5ca0e0` and `0x58953c` → `0x5cb56c`
are now distinct pairs, not one shared B.

### 11.4 Structural finding — the two images are locally reordered

While investigating the 59 `A==fix` revocations it became clear why ordinal pairing fails exactly
there. The two kernels have almost identical totals — **20,816 A functions vs 20,841 B functions** —
yet **48 non-overlapping 0x10000 windows differ by more than 1.6×** in function count (e.g.
`0xfffffff00a910000` A = 246, B = 108; `0xfffffff00a700000` A = 253, B = 48;
`0xfffffff00a480000` A = 126, B = 282). The 24B119 rebuild is **locally re-sectioned/reordered**:
functions move between regions while the global count is preserved. Ordinal pairing therefore
assigns the k-th A function to a *different* function whenever a dense block is reordered, which is
why the IORPC cluster shows one uniform delta across many rows — those rows are neighbours in A
whose counterparts shifted as a block.

This is the root cause of the section 9 mispairings and of the 59 "real-change" revocations; it is
reported as a caveat on **every** pair, not just the low-similarity ones.

### 11.5 What the repair changes

- Three audited rows are **identical** in their repaired counterpart (the function did not change).
- The ambiguous 2-row collision is resolved into distinct pairs.
- The remaining audited rows have a **real** counterpart and stay unresolved — no repaired pair
  reveals a release/retain/free refcount fix. The repaired names that transfer are a sysctl helper
  and a key-collision tty function (`_filt_ttyevent`), not ownership code.
- **The plausible shortlist is unchanged**, and no row moves into it.

---

## 12. Consolidated final verdict

`lab/kc/final_triage.py` applies the baseline verdict, then the §10 re-test, then the §11 repair
(the strongest evidence last) and emits one final verdict per row.

### 12.1 Final counts

| Verdict | Baseline (§2) | Final | Δ |
|---|---|---|---|
| plausible | 2 | **2** | 0 |
| unresolved | 152 | **182** | +30 |
| deprioritized | 124 | **124** | 0 |
| escalated | — | **87** | +87 |
| eliminated | 148 | **31** | −117 |

**121 of 426 rows changed verdict.** Composition of the final verdicts:

| Final verdict | Classes |
|---|---|
| escalated (87) | codegen 61, unknown 12, bounds 7, behavioral 4, lifetime 3 |
| unresolved (182) | unknown 74, behavioral 72, codegen 22, lifetime 11, bounds 3 |
| deprioritized (124) | bounds 75, lifetime 38, codegen 6, behavioral 4, unknown 1 |
| eliminated (31) | codegen 27, behavioral 2, lifetime 1, unknown 1 |
| plausible (2) | lifetime 1, unknown 1 |

### 12.2 What moved

- **148 → 31 eliminations.** 87 revoked by the elimination re-test (59 `A==fix`-but-real,
  28 object-memory), 32 downgraded to unresolved (23 `pairing-ambiguous`, 9 `fixed-ref-mispaired-changed`).
  The 31 that survive are 26 `codegen-confirmed`, 1 `fixed-ref-codegen-only`, 2
  `fixed-ref-mispaired-unchanged` and 2 pairing-repair `repaired-identical`.
- **152 → 182 unresolved.** The 32 un-adjudicable revoked rows join, minus 2 resolved by the repair.
- **New `escalated` bucket (87).** Rows that are *changed, not codegen, not fixed, not
  attributed to another CVE*. This is where the real 84495 work is, and it is dominated by
  codegen-class bodies (61) that nonetheless carry a semantic delta.

### 12.3 The shortlist is unchanged

Across the baseline, the pairing audit (§9), the elimination re-test (§10) and the repair (§11),
the plausible set is still exactly two rows:

1. `IOSKMapper::free` — `0xfffffff00aa064c4 → 0xfffffff00aa4ab1c`. B adds a release of
   `[x19+0x18]` and an `ldaddl -1` refcount decrement; lifetime-fix shape, **not** a write
   primitive.
2. `_ipc_port_dnnotify` — `0xfffffff00a215e24 → 0xfffffff00a255f04`. Restructured dead-name walk
   with added guards; table bookkeeping stores only, no attacker-chosen write.

No revoked elimination is promoted; both plausible rows remain ownership/null hardening on an
object the kernel already owns.

### 12.4 Residual uncertainty

The 87 escalated rows and 182 unresolved rows cannot be resolved further from the stripped iOS
image alone: the exact-symbol IKOT and the 84495 ↔ 86916 split both require the macOS 26.7.1→26.7.2
delta to be separable at function granularity, which the local reordering (§11.4) prevents. The
report therefore claims **no controlled kernel write, no kernel read, no uid 0, and no jailbreak**,
consistent with §7–§8. What is established is the shape of the delta: it is mostly one IORPC macro
change, reordering noise, refcount/guard hardening and NAT64 feature work, with at most two
ownership-shaped functions that do not contain a store primitive.

---

## Appendix A — full 426-row candidate matrix

Columns: A/B addresses, KDK-transferred name, matrix class, subsystem, verdict, cross-branch
flags (`both` = shared-A / identical-B), mnemonic sequence similarity, fixed-reference flag,
instruction counts, atomics, and the per-row evidence. Rows are ordered plausible → unresolved →
deprioritized → eliminated.

The `verdict` column is the **baseline §2 verdict**. The consolidated final verdict (after the
§10 elimination re-test and the §11 pairing repair) is in §12 and in
`lab/tmp_work/final_triage.{json,md}`; 121 of these 426 rows differ between the two.

| # | A (24A446) | B (24B119) | name (KDK) | class | subsystem | verdict | both | sim | fixref | insns | atomics | evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `fffffff00aa064c4` | `fffffff00aa4ab1c` | __ZN10IOSKMapper4freeEv | lifetime | iokit | **plausible** | Y/Y | 0.89 | B==fix | 78→95 | refcount-dec | refcount-shaped (+cbz+3,bl+3,mov+2,ldr+2 / -stp; atomics: refcount-dec), function name is a lifetime verb; object ownership delta, attribution unresolved |
| 2 | `fffffff00a215e24` | `fffffff00a255f04` | _ipc_port_dnnotify | unknown | mach-ipc | **plausible** | Y/Y | 0.71 | B==fix | 61→57 | — | named Mach-port function rewritten (+mov+2,ldr,cbz,b / -cmp+3,add+2,b.ne+2,ccmp); liveness/NULL guards in a dead-name walk, cross-branch Y/Y; low pair similarity 0.71, identity provisional |
| 3 | `fffffff00a203c5c` | `fffffff00a243cb0` | — | behavioral | unknown | **unresolved** | n/n | 0.69 | — | 150→101 | — | call-graph change (+cbnz,umull,b.hi,adrp / -ldr+5,str+5,and+5,add+4) with no lifetime callee; semantic delta, no 84495 link |
| 4 | `fffffff00a2358d8` | `fffffff00a275aa8` | — | behavioral | task/proc | **unresolved** | n/n | 0.91 | — | 596→654 | — | call-graph change (+ldr+40,str+7,stp+6,add+5 / -mov+16,stur+2,sxtw) with no lifetime callee; semantic delta, no 84495 link |
| 5 | `fffffff00a239100` | `fffffff00a2793dc` | — | behavioral | unknown | **unresolved** | n/n | 0.86 | — | 75→93 | — | call-graph change (+add+4,adrp+4,mov+3,cmp+2 / -b.lo,stur,ldur) with no lifetime callee; semantic delta, no 84495 link |
| 6 | `fffffff00a2392c8` | `fffffff00a2795ec` | — | behavioral | unknown | **unresolved** | n/n | 0.63 | — | 105→54 | — | call-graph change (+ldp+2,autibsp / -mov+18,add+5,b+5,bl+4) with no lifetime callee; semantic delta, no 84495 link |
| 7 | `fffffff00a2421f4` | `fffffff00a282488` | — | behavioral | unknown | **unresolved** | n/n | 0.70 | — | 169→174 | — | call-graph change (+mov+4,adrp+2,add,retab / -ret+2,bti,stp,b) with no lifetime callee; semantic delta, no 84495 link |
| 8 | `fffffff00a28f71c` | `fffffff00a2cfa84` | — | behavioral | unknown | **unresolved** | n/n | 0.87 | — | 52→67 | — | call-graph change (+add+3,ldr+2,str+2,sub / --) with no lifetime callee; semantic delta, no 84495 link |
| 9 | `fffffff00a29b430` | `fffffff00a2db7d4` | — | behavioral | mach-ipc | **unresolved** | n/n | 0.90 | — | 309→334 | — | call-graph change (+mov+13,bl+4,cbnz+3,ret+2 / -stp+2,retab) with no lifetime callee; semantic delta, no 84495 link |
| 10 | `fffffff00a2f1118` | `fffffff00a33151c` | — | behavioral | vm | **unresolved** | n/n | 0.89 | — | 1029→1157 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 11 | `fffffff00a2f2c2c` | `fffffff00a333230` | — | behavioral | vm | **unresolved** | n/n | 0.74 | — | 3843→3871 | — | source file vm_fault.c; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 12 | `fffffff00a2f8c00` | `fffffff00a339330` | — | behavioral | vm | **unresolved** | n/n | 0.84 | — | 2440→2203 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 13 | `fffffff00a30c7fc` | `fffffff00a34d02c` | — | behavioral | unknown | **unresolved** | n/n | 0.66 | — | 395→449 | — | call-graph change (+ldr+17,stur+6,add+5,str+5 / -mov+14) with no lifetime callee; semantic delta, no 84495 link |
| 14 | `fffffff00a333a34` | `fffffff00a374388` | — | behavioral | unknown | **unresolved** | n/n | 0.63 | — | 43→94 | — | call-graph change (+movk+7,ldr+6,mov+5,adrp+5 / --) with no lifetime callee; semantic delta, no 84495 link |
| 15 | `fffffff00a333b94` | `fffffff00a3745b4` | — | behavioral | unknown | **unresolved** | n/n | 0.62 | — | 41→92 | — | call-graph change (+movk+7,ldr+6,mov+5,adrp+5 / --) with no lifetime callee; semantic delta, no 84495 link |
| 16 | `fffffff00a343268` | `fffffff00a383de4` | — | behavioral | unknown | **unresolved** | n/n | 0.19 | — | 53→10 | — | mnemonic sequence similarity 0.19 with size 53→10; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 17 | `fffffff00a369abc` | `fffffff00a3aa600` | — | behavioral | unknown | **unresolved** | n/n | 0.91 | — | 32→38 | — | call-graph change (+mov+2,mvn,tst,b.eq / --) with no lifetime callee; semantic delta, no 84495 link |
| 18 | `fffffff00a369b3c` | `fffffff00a3aa698` | — | behavioral | unknown | **unresolved** | n/n | 0.94 | — | 34→38 | — | call-graph change (+mvn,tst,b.eq,bl / --) with no lifetime callee; semantic delta, no 84495 link |
| 19 | `fffffff00a3aa454` | `fffffff00a3eb054` | — | behavioral | vm | **unresolved** | n/n | 0.95 | — | 1541→1549 | — | call-graph change (+adrp+6,cbnz+6,add+4,ldr+4 / -b+8,cbz+7,mov+3,cmp+3) with no lifetime callee; semantic delta, no 84495 link |
| 20 | `fffffff00a3c26f4` | `fffffff00a4034e8` | — | behavioral | unknown | **unresolved** | n/n | 1.00 | — | 457→461 | — | call-graph change (+add,bl,mov,ldr / --) with no lifetime callee; semantic delta, no 84495 link |
| 21 | `fffffff00a42f958` | `fffffff00a470880` | — | behavioral | unknown | **unresolved** | n/n | 0.92 | — | 662→709 | — | call-graph change (+mov+25,ldr+8,cmp+3,cbz+3 / -b.hs,cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 22 | `fffffff00a45f100` | `fffffff00a4a0194` | — | behavioral | network | **unresolved** | n/n | 1.00 | — | 1241→1239 | — | call-graph change (+- / -mov,strh) with no lifetime callee; semantic delta, no 84495 link |
| 23 | `fffffff00a493928` | `fffffff00a4d4ac0` | — | behavioral | unknown | **unresolved** | n/n | 0.79 | — | 134→114 | — | call-graph change (+- / -add+5,adrp+4,bl+3,stp) with no lifetime callee; semantic delta, no 84495 link |
| 24 | `fffffff00a493f20` | `fffffff00a4d5068` | — | behavioral | unknown | **unresolved** | n/n | 0.79 | — | 134→114 | — | call-graph change (+- / -add+5,adrp+4,bl+3,stp) with no lifetime callee; semantic delta, no 84495 link |
| 25 | `fffffff00a4a09fc` | `fffffff00a4e1b14` | — | behavioral | skywalk | **unresolved** | Y/n | 0.20 | — | 90→238 | — | mnemonic sequence similarity 0.20 with size 90→238; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 26 | `fffffff00a4bf3f0` | `fffffff00a5004e0` | — | behavioral | network | **unresolved** | n/n | 0.88 | — | 639→741 | — | call-graph change (+cmp+17,add+14,mov+11,ldrb+7 / -cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 27 | `fffffff00a4ddc24` | `fffffff00a51ef94` | — | behavioral | unknown | **unresolved** | n/n | 1.00 | — | 813→817 | — | call-graph change (+add,bl,strh,ldrh / --) with no lifetime callee; semantic delta, no 84495 link |
| 28 | `fffffff00a4ded50` | `fffffff00a5200d0` | — | behavioral | unknown | **unresolved** | n/n | 0.09 | — | 244→38 | — | mnemonic sequence similarity 0.09 with size 244→38; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 29 | `fffffff00a4df7bc` | `fffffff00a520558` | — | behavioral | unknown | **unresolved** | n/n | 0.33 | — | 575→425 | — | mnemonic sequence similarity 0.33 with size 575→425; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 30 | `fffffff00a4ffc70` | `fffffff00a5411b8` | — | behavioral | unknown | **unresolved** | n/n | 0.79 | — | 419→290 | — | call-graph change (+stp+2,strb+2,ldp+2 / -ldrb+64,cbz+62,mov+3,add+2) with no lifetime callee; semantic delta, no 84495 link |
| 31 | `fffffff00a507dec` | `fffffff00a549130` | — | behavioral | unknown | **unresolved** | n/n | 1.00 | — | 3709→3709 | — | call-graph change (+mov+2,cbz+2,add / -ldr+4,adrp) with no lifetime callee; semantic delta, no 84495 link |
| 32 | `fffffff00a50fd04` | `fffffff00a5511c0` | — | behavioral | unknown | **unresolved** | n/n | 0.83 | — | 2862→2827 | — | call-graph change (+ldur+12,b+2,cbz+2,tbnz / -mov+29,cmp+5,adrp+3,ldp+3) with no lifetime callee; semantic delta, no 84495 link |
| 33 | `fffffff00a512db8` | `fffffff00a55417c` | — | behavioral | unknown | **unresolved** | n/n | 0.92 | — | 1846→1872 | — | call-graph change (+cbz+5,mov+5,bl+5,ldr+3 / -cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 34 | `fffffff00a514c20` | `fffffff00a55604c` | — | behavioral | unknown | **unresolved** | n/n | 0.98 | — | 804→788 | — | call-graph change (+ldr+2,tbnz / -add+4,adrp+3,mov+2,ldrb+2) with no lifetime callee; semantic delta, no 84495 link |
| 35 | `fffffff00a52a0dc` | `fffffff00a56b814` | — | behavioral | unknown | **unresolved** | n/n | 0.84 | — | 1055→1077 | — | call-graph change (+add+7,ldrb+2,cbz+2,mov+2 / -tst,b.eq,ldrh) with no lifetime callee; semantic delta, no 84495 link |
| 36 | `fffffff00a53c8e4` | `fffffff00a57e178` | — | behavioral | unknown | **unresolved** | n/n | 0.89 | — | 228→231 | — | call-graph change (+mov+3,bl / -ldr) with no lifetime callee; semantic delta, no 84495 link |
| 37 | `fffffff00a55a934` | `fffffff00a59c418` | — | behavioral | unknown | **unresolved** | n/n | 0.91 | — | 506→559 | — | call-graph change (+add+10,ldr+8,cmp+8,stp+4 / -b) with no lifetime callee; semantic delta, no 84495 link |
| 38 | `fffffff00a55bc88` | `fffffff00a59d840` | — | behavioral | unknown | **unresolved** | n/n | 0.11 | — | 379→28 | — | mnemonic sequence similarity 0.11 with size 379→28; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 39 | `fffffff00a573d5c` | `fffffff00a5b5b0c` | — | behavioral | unknown | **unresolved** | n/n | 0.96 | — | 779→773 | — | call-graph change (+adrp,b,movk / -sub,add,mov,ldr) with no lifetime callee; semantic delta, no 84495 link |
| 40 | `fffffff00a5b2d28` | `fffffff00a5f5220` | — | behavioral | network | **unresolved** | n/n | 0.97 | — | 425→415 | — | call-graph change (+mov+2,ldr+2,cbz,bl / -add+4,adrp+4,ldadd+4,tbnz+2) with no lifetime callee; semantic delta, no 84495 link |
| 41 | `fffffff00a5be4a8` | `fffffff00a601098` | — | behavioral | network | **unresolved** | n/n | 0.88 | — | 714→716 | — | call-graph change (+ldr+5,mov+3,adrp,str / -cmp+3,add+2,b.hi+2,ldrb) with no lifetime callee; semantic delta, no 84495 link |
| 42 | `fffffff00a63a1ac` | `fffffff00a67ce64` | — | behavioral | unknown | **unresolved** | n/n | 0.96 | — | 252→269 | — | call-graph change (+add+4,mov+3,cmp+3,b.hs+3 / -cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 43 | `fffffff00a63b4f0` | `fffffff00a67e1f0` | — | behavioral | unknown | **unresolved** | n/n | 0.93 | — | 212→229 | — | call-graph change (+add+4,cmp+3,b.hs+3,mov+2 / -cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 44 | `fffffff00a63df8c` | `fffffff00a680cd0` | — | behavioral | skywalk | **unresolved** | n/n | 0.96 | — | 298→314 | — | call-graph change (+add+3,mov+3,adrp+2,ldr+2 / --) with no lifetime callee; semantic delta, no 84495 link |
| 45 | `fffffff00a65c7ac` | `fffffff00a69f554` | — | behavioral | network | **unresolved** | n/n | 0.92 | — | 1076→1030 | — | call-graph change (+mov+8,movk+3,ldp / -ldr+29,cbnz+6,str+5,bl+3) with no lifetime callee; semantic delta, no 84495 link |
| 46 | `fffffff00a677e50` | `fffffff00a6baa60` | — | behavioral | unknown | **unresolved** | n/n | 0.84 | — | 214→181 | — | call-graph change (+mov+2,b.hi+2,movk+2 / -ldr+6,bl+6,cbnz+6,str+4) with no lifetime callee; semantic delta, no 84495 link |
| 47 | `fffffff00a678a9c` | `fffffff00a6bb628` | — | behavioral | network | **unresolved** | n/n | 0.97 | — | 1582→1565 | — | call-graph change (+mov+12,add+2,movk+2,ldp / -ldr+24,bl+3,cbnz+3,str) with no lifetime callee; semantic delta, no 84495 link |
| 48 | `fffffff00a67e3a0` | `fffffff00a6c0ed4` | — | behavioral | unknown | **unresolved** | n/n | 0.82 | — | 601→479 | — | call-graph change (+mov+3,movk+2,tbz,b.lo / -ldr+21,b+17,add+15,cbnz+15) with no lifetime callee; semantic delta, no 84495 link |
| 49 | `fffffff00a6848c8` | `fffffff00a6c7284` | — | behavioral | network | **unresolved** | n/n | 1.00 | — | 586→590 | — | call-graph change (+mov+3,bl / --) with no lifetime callee; semantic delta, no 84495 link |
| 50 | `fffffff00a6b9328` | `fffffff00a6fc1ac` | — | behavioral | unknown | **unresolved** | n/n | 0.77 | — | 256→262 | — | call-graph change (+adrp+4,stp+3,add+3,bl+2 / -mov+3,cmp+3,b.hi,b.ls) with no lifetime callee; semantic delta, no 84495 link |
| 51 | `fffffff00a6bdb98` | `fffffff00a700aa4` | — | behavioral | unknown | **unresolved** | n/n | 0.91 | — | 272→300 | — | call-graph change (+mov+20,movk+3,b+2,add / -cbnz) with no lifetime callee; semantic delta, no 84495 link |
| 52 | `fffffff00a6cb240` | `fffffff00a70e510` | — | behavioral | network | **unresolved** | n/n | 0.97 | — | 568→558 | — | call-graph change (+stp+2,str+2,ldrh+2,bl+2 / -ldp+6,mov+4,add+2,adrp+2) with no lifetime callee; semantic delta, no 84495 link |
| 53 | `fffffff00a6ceb04` | `fffffff00a711dc0` | — | behavioral | unknown | **unresolved** | n/n | 0.81 | — | 66→68 | — | call-graph change (+bti,stp,str,ldrh / -ldp+2,mov,retab) with no lifetime callee; semantic delta, no 84495 link |
| 54 | `fffffff00a74b788` | `fffffff00a78ed88` | — | behavioral | unknown | **unresolved** | n/n | 0.74 | — | 875→895 | — | call-graph change (+ldr+14,mov+10,cbz+8,tbz+8 / -bl+21,add+18,b.ne+6,casl+6) with no lifetime callee; semantic delta, no 84495 link |
| 55 | `fffffff00a758078` | `fffffff00a79b6c8` | — | behavioral | unknown | **unresolved** | n/n | 0.95 | — | 135→148 | — | call-graph change (+mov+6,ldr+2,ldp+2,stp / --) with no lifetime callee; semantic delta, no 84495 link |
| 56 | `fffffff00a77654c` | `fffffff00a7b9c1c` | — | behavioral | unknown | **unresolved** | n/n | 0.88 | — | 51→51 | — | call-graph change (+ldrb,cbz,ldr,sxtb / -mov+3,bl) with no lifetime callee; semantic delta, no 84495 link |
| 57 | `fffffff00a7a58d0` | `fffffff00a7e9380` | — | behavioral | unknown | **unresolved** | n/n | 0.93 | — | 110→117 | — | call-graph change (+mov+5,bl,cbnz / --) with no lifetime callee; semantic delta, no 84495 link |
| 58 | `fffffff00a7fa970` | `fffffff00a83e548` | — | behavioral | unknown | **unresolved** | n/n | 0.52 | — | 34→31 | — | call-graph change (+stp+2,adrp+2,ldr,subs / -mov+3,csel+3,cmp+2,sub) with no lifetime callee; semantic delta, no 84495 link |
| 59 | `fffffff00a890fb4` | `fffffff00a8d4d9c` | — | behavioral | skywalk | **unresolved** | n/n | 0.71 | — | 294→294 | — | call-graph change (+str+5,b.ne+2,mov,ldr / -add+4,b.hs+3,ldrh+2,stp) with no lifetime callee; semantic delta, no 84495 link |
| 60 | `fffffff00a89640c` | `fffffff00a8da0d8` | — | behavioral | skywalk | **unresolved** | n/n | 0.66 | — | 56→111 | — | call-graph change (+ldr+10,mov+8,adrp+8,str+7 / --) with no lifetime callee; semantic delta, no 84495 link |
| 61 | `fffffff00a896910` | `fffffff00a8da6b8` | — | behavioral | skywalk | **unresolved** | n/n | 0.65 | — | 56→113 | — | call-graph change (+ldr+11,mov+8,adrp+8,str+7 / --) with no lifetime callee; semantic delta, no 84495 link |
| 62 | `fffffff00a90f35c` | `fffffff00a953164` | — | behavioral | unknown | **unresolved** | n/n | 0.78 | — | 1741→1577 | — | call-graph change (+ldp+60,and+30,str+29,pacia+4 / -ldr+138,mov+25,cmp+24,movk+16) with no lifetime callee; semantic delta, no 84495 link |
| 63 | `fffffff00a920824` | `fffffff00a964868` | — | behavioral | unknown | **unresolved** | n/n | 0.67 | — | 253→210 | — | call-graph change (+ldp+4,and+3,stp,pacia / -ldr+20,cmp+6,mov+5,add+3) with no lifetime callee; semantic delta, no 84495 link |
| 64 | `fffffff00a996a50` | `fffffff00a9dab4c` | — | behavioral | iokit | **unresolved** | n/n | 0.99 | — | 593→599 | — | call-graph change (+mov+3,stp,bl,ldp / -ubfiz) with no lifetime callee; semantic delta, no 84495 link |
| 65 | `fffffff00aa091d8` | `fffffff00aa4d874` | — | behavioral | unknown | **unresolved** | n/n | 0.93 | — | 268→266 | — | call-graph change (+bl+2,mov / -cbz,str,movk,autda) with no lifetime callee; semantic delta, no 84495 link |
| 66 | `fffffff00aa75b08` | `fffffff00aaba724` | — | behavioral | unknown | **unresolved** | n/n | 0.30 | — | 158→35 | — | mnemonic sequence similarity 0.30 with size 158→35; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 67 | `fffffff00aa7632c` | `fffffff00aabafb0` | — | behavioral | unknown | **unresolved** | n/n | 0.96 | — | 135→125 | — | call-graph change (+- / -add+3,adrp+3,mov+2,ldr) with no lifetime callee; semantic delta, no 84495 link |
| 68 | `fffffff00aa79a90` | `fffffff00aabe6e0` | ___vm_entry_lock_valid_panic | behavioral | vm | **unresolved** | n/n | 0.10 | B==fix | 141→35 | — | mnemonic sequence similarity 0.10 with size 141→35; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 69 | `fffffff00aa7a7ec` | `fffffff00aabf4e4` | — | behavioral | unknown | **unresolved** | n/n | 0.95 | — | 515→568 | — | call-graph change (+add+9,ldr+9,adrp+8,stp+6 / --) with no lifetime callee; semantic delta, no 84495 link |
| 70 | `fffffff00a2ff1dc` | `fffffff00a33f968` | — | bounds | vm | **unresolved** | n/n | 0.92 | — | 219→250 | — | source file vm_fault.c; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 71 | `fffffff00a365794` | `fffffff00a3a6370` | — | bounds | vm | **unresolved** | n/n | 0.98 | — | 587→585 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 72 | `fffffff00a4617c8` | `fffffff00a4a286c` | — | lifetime | network | **unresolved** | n/n | 0.87 | — | 689→702 | refcount-dec,ticket-lock | refcount-shaped (+add+10,mov+8,adrp+6,bl+5 / -eor+8,movk+8,mul+4,ldr+3; atomics: refcount-dec,ticket-lock) but no symbol or source identity; not eliminated, not attributable |
| 73 | `fffffff00a4df120` | `fffffff00a520168` | — | lifetime | unknown | **unresolved** | n/n | 0.26 | — | 423→252 | atomic-other | mnemonic sequence similarity 0.25 with size 423→252; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 74 | `fffffff00a4f5650` | `fffffff00a536b44` | — | lifetime | network | **unresolved** | n/n | 0.98 | — | 541→562 | bitflag/ambiguous,counter-add,refcount-dec | refcount-shaped (+mov+5,add+4,adrp+4,ldadd+3 / --; atomics: bitflag/ambiguous,counter-add,refcount-dec) but no symbol or source identity; not eliminated, not attributable |
| 75 | `fffffff00a582484` | `fffffff00a5c4280` | — | lifetime | unknown | **unresolved** | n/n | 0.84 | — | 79→104 | bitflag/ambiguous,refcount-dec,refcount-retain | refcount-shaped (+add+5,mov+5,adrp+4,ldadd+3 / --; atomics: bitflag/ambiguous,refcount-dec,refcount-retain) but no symbol or source identity; not eliminated, not attributable |
| 76 | `fffffff00a5836a4` | `fffffff00a5c554c` | — | lifetime | unknown | **unresolved** | n/n | 0.73 | — | 62→75 | bitflag/ambiguous,refcount-dec | refcount-shaped (+add+4,adrp+4,ldadd+3,mov+2 / --; atomics: bitflag/ambiguous,refcount-dec) but no symbol or source identity; not eliminated, not attributable |
| 77 | `fffffff00a6912dc` | `fffffff00a6d3d30` | — | lifetime | network | **unresolved** | n/n | 0.95 | — | 3133→3177 | bitflag/ambiguous,counter-add,refcount-dec | refcount-shaped (+ldr+22,mov+9,str+9,cbnz+2 / -b+3,b.eq+2,stp,add; atomics: bitflag/ambiguous,counter-add,refcount-dec) but no symbol or source identity; not eliminated, not attributable |
| 78 | `fffffff00a6b9ec8` | `fffffff00a6fcd64` | — | lifetime | network | **unresolved** | n/n | 0.89 | — | 862→875 | bitflag/ambiguous,refcount-dec | refcount-shaped (+sub+8,ldp+6,movk+4,adrp+2 / -mov+6,bl+3,b+2,cbnz+2; atomics: bitflag/ambiguous,refcount-dec) but no symbol or source identity; not eliminated, not attributable |
| 79 | `fffffff00a6c43e8` | `fffffff00a707380` | — | lifetime | network | **unresolved** | n/n | 0.99 | — | 1510→1512 | bitflag/ambiguous,refcount-dec | refcount-shaped (+mov+6,movk+2,add,ldadd / -cbnz+3,bl+2,tbnz,b; atomics: bitflag/ambiguous,refcount-dec) but no symbol or source identity; not eliminated, not attributable |
| 80 | `fffffff00a6ca574` | `fffffff00a70d518` | — | lifetime | network | **unresolved** | n/n | 0.84 | — | 583→711 | refcount-dec,ticket-lock | refcount-shaped (+mov+22,ldr+20,add+15,bl+11 / --; atomics: refcount-dec,ticket-lock) but no symbol or source identity; not eliminated, not attributable |
| 81 | `fffffff00a21b360` | `fffffff00a25b4fc` | — | unknown | unknown | **unresolved** | n/n | 0.94 | — | 154→157 | — | delta (+mov,cbz,cbnz / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 82 | `fffffff00a236f14` | `fffffff00a2771cc` | — | unknown | unknown | **unresolved** | n/n | 0.96 | — | 83→89 | — | delta (+mov+2,add,adrp,bl / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 83 | `fffffff00a284098` | `fffffff00a2c43d0` | — | unknown | task/proc | **unresolved** | n/n | 0.99 | — | 964→976 | — | delta (+ldr+3,and+3,mov+2,strb / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 84 | `fffffff00a2dbbd8` | `fffffff00a31bfe0` | — | unknown | task/proc | **unresolved** | n/n | 0.99 | — | 241→238 | — | delta (+- / -add,ldr,adrp) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 85 | `fffffff00a2dbf9c` | `fffffff00a31c398` | — | unknown | task/proc | **unresolved** | n/n | 0.98 | — | 986→989 | — | delta (+mov+2,ldr+2,xtn+2,add / -strb+4,cmp+3,cset+3,ldp) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 86 | `fffffff00a2f72b8` | `fffffff00a3379fc` | — | unknown | vm | **unresolved** | n/n | 0.97 | — | 164→159 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 87 | `fffffff00a2fe098` | `fffffff00a33e81c` | — | unknown | vm | **unresolved** | n/n | 0.98 | — | 904→906 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 88 | `fffffff00a3010f8` | `fffffff00a341900` | — | unknown | unknown | **unresolved** | n/n | 0.94 | — | 266→274 | — | delta (+add+2,mov,ldr,cmp / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 89 | `fffffff00a318cec` | `fffffff00a3595f4` | — | unknown | vm | **unresolved** | n/n | 0.99 | — | 836→844 | — | delta (+add+2,sub,stur,b / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 90 | `fffffff00a32ca84` | `fffffff00a36d3e4` | — | unknown | unknown | **unresolved** | n/n | 0.65 | — | 169→166 | — | delta (+b,b.ne / -mov+3,cbz,b.eq) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 91 | `fffffff00a33409c` | `fffffff00a374b88` | — | unknown | unknown | **unresolved** | n/n | 0.80 | — | 98→101 | — | delta (+mov+6 / -ldp+2,stp) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 92 | `fffffff00a334eb4` | `fffffff00a3759b0` | — | unknown | unknown | **unresolved** | n/n | 0.92 | — | 36→42 | — | delta (+mov,ldr,cmp,csel / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 93 | `fffffff00a33bd80` | `fffffff00a37ca94` | — | unknown | unknown | **unresolved** | n/n | 0.98 | — | 420→422 | — | delta (+cbnz+2,ldr,adrp / -b,cbz) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 94 | `fffffff00a33c410` | `fffffff00a37d12c` | — | unknown | unknown | **unresolved** | n/n | 0.85 | — | 75→62 | — | delta (+lsl,lsr,bfi / -movk+3,add+2,mov+2,and+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 95 | `fffffff00a33c53c` | `fffffff00a37d224` | — | unknown | unknown | **unresolved** | n/n | 0.38 | — | 10→6 | — | delta (+sbfiz,cmp,cset / -mov+2,add,ldr,cbz) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 96 | `fffffff00a33ca04` | `fffffff00a37d6dc` | — | unknown | vm | **unresolved** | n/n | 0.99 | — | 1366→1352 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 97 | `fffffff00a33f0c8` | `fffffff00a37fd68` | — | unknown | vm | **unresolved** | n/n | 0.87 | — | 2089→2024 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 98 | `fffffff00a35163c` | `fffffff00a392208` | — | unknown | vm | **unresolved** | n/n | 0.99 | — | 250→255 | — | delta (+add+2,adrp,b,mrs / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 99 | `fffffff00a352798` | `fffffff00a393378` | — | unknown | vm | **unresolved** | n/n | 0.99 | — | 324→319 | — | delta (+- / -mov,cmp,ldrb,and) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 100 | `fffffff00a3660c0` | `fffffff00a3a6c94` | — | unknown | vm | **unresolved** | n/n | 0.95 | — | 1378→1342 | — | source file vm_object_internal.h; overlaps CVE-2026-112576 COW cluster (named on macOS control) and other VM CVEs; stripped iOS name cannot separate them |
| 101 | `fffffff00a36dea4` | `fffffff00a3aea10` | — | unknown | unknown | **unresolved** | n/n | 0.95 | — | 69→76 | — | delta (+add+2,str,ldr,cmp / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 102 | `fffffff00a3dbda4` | `fffffff00a41cbac` | — | unknown | unknown | **unresolved** | n/n | 0.95 | — | 74→77 | — | delta (+orr+2,tst,csel,and / -mov,movk) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 103 | `fffffff00a45a1ec` | `fffffff00a49b2a0` | — | unknown | unknown | **unresolved** | n/n | 0.93 | — | 39→36 | — | delta (+- / -lsl,and,orr) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 104 | `fffffff00a464088` | `fffffff00a4a5160` | — | unknown | unknown | **unresolved** | n/n | 0.88 | — | 169→172 | — | delta (+mov+10,stp,ldrh,strh / -ldr+5,str+4,sub,add) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 105 | `fffffff00a498c38` | `fffffff00a4d9d30` | — | unknown | unknown | **unresolved** | n/n | 0.80 | — | 57→63 | — | delta (+mov+5,cbnz+3,cbz,bl / -csel+2,cset,tst) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 106 | `fffffff00a4b3fbc` | `fffffff00a4f4fbc` | — | unknown | network | **unresolved** | n/n | 0.99 | — | 522→515 | — | delta (+- / -add+3,cmp+2,b.hs,b.lo) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 107 | `fffffff00a4c7cb8` | `fffffff00a508f40` | — | unknown | network | **unresolved** | n/n | 1.00 | — | 1230→1227 | — | delta (+b.ls / -cbz,cmp,b.hi,b.hs) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 108 | `fffffff00a4e9c44` | `fffffff00a52b11c` | — | unknown | skywalk | **unresolved** | n/n | 1.00 | — | 1226→1233 | — | delta (+bl+2,mov,ldr,str / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 109 | `fffffff00a554548` | `fffffff00a595fb0` | — | unknown | network | **unresolved** | n/n | 0.99 | — | 3776→3807 | — | delta (+ldr+14,strh+11,mov+8,ldrb / -sturh+3,sub) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 110 | `fffffff00a582c10` | `fffffff00a5c4a8c` | — | unknown | unknown | **unresolved** | n/n | 0.81 | — | 370→379 | — | delta (+mov+6,cbnz+3,stp+2,adrp / -add+4,stur,b.eq,b) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 111 | `fffffff00a586fb8` | `fffffff00a5c8f74` | — | unknown | unknown | **unresolved** | n/n | 0.64 | — | 968→1045 | — | delta (+bti+26,mov+26,b+26,b.eq / -movk,b.ne) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 112 | `fffffff00a587ed8` | `fffffff00a5c9fc8` | — | unknown | unknown | **unresolved** | n/n | 0.92 | — | 22→26 | — | delta (+udf+4 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 113 | `fffffff00a588194` | `fffffff00a5ca294` | — | unknown | unknown | **unresolved** | n/n | 0.93 | — | 46→53 | — | delta (+udf+7 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 114 | `fffffff00a58824c` | `fffffff00a5ca368` | — | unknown | unknown | **unresolved** | n/n | 0.57 | — | 10→25 | — | delta (+udf+15 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 115 | `fffffff00a5882a8` | `fffffff00a5ca400` | — | unknown | unknown | **unresolved** | n/n | 0.64 | — | 968→1045 | — | delta (+bti+26,mov+26,b+26,b.eq / -movk,b.ne) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 116 | `fffffff00a5891c8` | `fffffff00a5cb454` | — | unknown | unknown | **unresolved** | n/n | 0.92 | — | 22→26 | — | delta (+udf+4 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 117 | `fffffff00a589484` | `fffffff00a5cb720` | — | unknown | unknown | **unresolved** | n/n | 0.93 | — | 46→53 | — | delta (+udf+7 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 118 | `fffffff00a58953c` | `fffffff00a5cb7f4` | — | unknown | unknown | **unresolved** | n/n | 0.57 | — | 10→25 | — | delta (+udf+15 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 119 | `fffffff00a5ffc6c` | `fffffff00a642938` | — | unknown | network | **unresolved** | n/n | 1.00 | — | 4068→4062 | — | delta (+b.lt,cbz,ubfx / -cmp+2,adrp,ldr,tbnz) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 120 | `fffffff00a68ded0` | `fffffff00a6d09b4` | — | unknown | network | **unresolved** | n/n | 0.95 | — | 1879→1847 | — | delta (+mov+8,movk+4,b.hi / -cbnz+8,ldr+7,bl+7,str+5) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 121 | `fffffff00a6945f4` | `fffffff00a6d70f8` | — | unknown | network | **unresolved** | n/n | 0.98 | — | 287→281 | — | delta (+subs,ccmp / -cmp+2,sub,mov,and) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 122 | `fffffff00a698a6c` | `fffffff00a6db558` | — | unknown | network | **unresolved** | n/n | 0.86 | — | 1554→1566 | — | delta (+cbz+3,ldp+3,cbnz+2,b.eq+2 / -b.ne+4,tbnz+2,mov,str) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 123 | `fffffff00a74c534` | `fffffff00a78fb84` | — | unknown | unknown | **unresolved** | n/n | 0.81 | — | 13→19 | — | delta (+udf+6 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 124 | `fffffff00a773cec` | `fffffff00a7b741c` | — | unknown | unknown | **unresolved** | n/n | 0.92 | — | 33→28 | — | delta (+- / -adrp,ldr,cbz,mov) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 125 | `fffffff00a77523c` | `fffffff00a7b8958` | — | unknown | unknown | **unresolved** | n/n | 0.85 | — | 71→52 | — | delta (+- / -adrp+5,ldr+3,mov+3,add+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 126 | `fffffff00a79d3d8` | `fffffff00a7e0ac0` | — | unknown | unknown | **unresolved** | n/n | 1.00 | — | 1414→1419 | — | delta (+mov+3,bl+2 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 127 | `fffffff00a7afbc0` | `fffffff00a7f3694` | — | unknown | task/proc | **unresolved** | n/n | 0.95 | — | 133→127 | — | delta (+b.ne+2,ldr,str / -mov+4,and+2,cbnz+2,b.eq+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 128 | `fffffff00a7d36b4` | `fffffff00a817180` | — | unknown | unix-socket | **unresolved** | n/n | 0.96 | — | 832→854 | — | delta (+mov+7,adrp+5,ldr+5,add+2 / -ldp+2,str,b.hi) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 129 | `fffffff00a7d6de0` | `fffffff00a81a92c` | — | unknown | unix-socket | **unresolved** | n/n | 0.99 | — | 442→447 | — | delta (+add+2,mov,movk,autda / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 130 | `fffffff00a81ecec` | `fffffff00a862930` | — | unknown | unknown | **unresolved** | n/n | 0.99 | — | 633→640 | — | delta (+ldr+2,mov,str,orr / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 131 | `fffffff00a846220` | `fffffff00a88a054` | — | unknown | unknown | **unresolved** | n/n | 0.99 | — | 399→406 | — | delta (+ldr+2,mov,str,movk / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 132 | `fffffff00a85a924` | `fffffff00a89e774` | — | unknown | skywalk | **unresolved** | n/n | 0.99 | — | 2697→2692 | — | delta (+ldur+3,sub+2,ldr+2,bl+2 / -add+6,mov+2,adrp+2,movk+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 133 | `fffffff00a877348` | `fffffff00a8bb3b8` | — | unknown | skywalk | **unresolved** | n/n | 0.95 | — | 1595→1573 | — | delta (+str+8,ldr+6,csel / -mov+10,add+6,ldp+6,cmp+5) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 134 | `fffffff00a878c34` | `fffffff00a8bcc4c` | — | unknown | skywalk | **unresolved** | n/n | 0.97 | — | 1114→1099 | — | delta (+mov+3,stp,csel,cbnz / -ldr+10,str+3,cmp+3,b.hs+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 135 | `fffffff00a8835ec` | `fffffff00a8c75c0` | — | unknown | skywalk | **unresolved** | n/n | 0.95 | — | 142→128 | — | delta (+- / -add+4,cmp+4,b.hs+2,b.lo+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 136 | `fffffff00a8844b4` | `fffffff00a8c8458` | — | unknown | unknown | **unresolved** | n/n | 0.97 | — | 105→99 | — | delta (+- / -add+3,cmp,ccmp,b.lo) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 137 | `fffffff00a8856b0` | `fffffff00a8c963c` | — | unknown | skywalk | **unresolved** | n/n | 0.96 | — | 762→756 | — | delta (+str+12,ldr+7,add+3 / -stur+10,ldur+6,sub+5,stp+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 138 | `fffffff00a88890c` | `fffffff00a8cc880` | — | unknown | unknown | **unresolved** | n/n | 0.91 | — | 235→210 | — | delta (+ldr / -add+6,cmp+6,b.lo+5,ccmp+4) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 139 | `fffffff00a88ea48` | `fffffff00a8d28b4` | — | unknown | skywalk | **unresolved** | n/n | 0.97 | — | 195→182 | — | delta (+- / -add+4,cmp+4,b.hs+2,b.lo+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 140 | `fffffff00a88f8a0` | `fffffff00a8d36d8` | — | unknown | skywalk | **unresolved** | n/n | 0.95 | — | 212→192 | — | delta (+- / -cmp+6,add+5,b.hs+3,b.lo+3) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 141 | `fffffff00a891d40` | `fffffff00a8d5ab8` | — | unknown | unknown | **unresolved** | n/n | 0.95 | — | 458→450 | — | delta (+mov+6,sxtw+3,stp,cbnz / -ldr+6,add+5,str+3,cmp+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 142 | `fffffff00a898704` | `fffffff00a8dc590` | _netif_gso_tcp_segment_mbuf | unknown | skywalk | **unresolved** | Y/Y | 0.97 | B==fix | 616→594 | — | delta (+str+2,csel / -add+7,cmp+6,b.hs+3,b.lo+3) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 143 | `fffffff00a89b0e4` | `fffffff00a8def18` | — | unknown | skywalk | **unresolved** | n/n | 0.93 | — | 177→159 | — | delta (+mov+3 / -add+6,cmp+4,ccmp+4,b.lo+4) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 144 | `fffffff00a911bf4` | `fffffff00a955ce4` | — | unknown | unknown | **unresolved** | n/n | 0.64 | — | 68→41 | — | delta (+ldp,and,str / -mov+8,ldr+7,movk+3,add+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 145 | `fffffff00a911e44` | `fffffff00a955ed0` | — | unknown | unknown | **unresolved** | n/n | 0.78 | — | 40→47 | — | delta (+mov+3,ldp+2,str+2,add / -ldr,ldrb) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 146 | `fffffff00a914ccc` | `fffffff00a958b68` | — | unknown | unknown | **unresolved** | n/n | 0.90 | — | 306→317 | — | delta (+ldp+7,and+6,str+6 / -ldr+8) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 147 | `fffffff00a9161e0` | `fffffff00a95a0ac` | — | unknown | unknown | **unresolved** | n/n | 0.94 | — | 170→175 | — | delta (+ldp+4,and+3,str+3 / -ldr+5) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 148 | `fffffff00a916488` | `fffffff00a95a368` | — | unknown | unknown | **unresolved** | n/n | 0.99 | — | 152→155 | — | delta (+ldr,and,str / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 149 | `fffffff00a91eb78` | `fffffff00a962b74` | — | unknown | unknown | **unresolved** | n/n | 0.94 | — | 90→94 | — | delta (+ldp+2,and+2,str+2 / -ldr+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 150 | `fffffff00a91f5b8` | `fffffff00a9635c8` | — | unknown | unknown | **unresolved** | n/n | 0.94 | — | 90→94 | — | delta (+ldp+2,and+2,str+2 / -ldr+2) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 151 | `fffffff00aa31398` | `fffffff00aa7599c` | — | unknown | unknown | **unresolved** | n/n | 0.23 | — | 77→18 | — | mnemonic sequence similarity 0.23 with size 77→18; the replace block did not pair these two functions, so this delta cannot be attributed to the A-side function |
| 152 | `fffffff00aa5bfb0` | `fffffff00aaa0b40` | — | unknown | unknown | **unresolved** | n/n | 0.83 | — | 152→187 | — | delta (+mov+14,ldr+4,stp+3,add+3 / -adrp+2,ldur) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 153 | `fffffff00aa761ec` | `fffffff00aabae94` | _vm_fault_init | unknown | vm | **unresolved** | Y/Y | 0.78 | B==fix | 29→20 | — | delta (+ret / -adrp+3,add+3,mov+2,ldr) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 154 | `fffffff00aa840b4` | `fffffff00aac8e80` | — | unknown | unknown | **unresolved** | n/n | 0.81 | — | 11→16 | — | delta (+udf+5 / --) has insufficient identity: no symbol, no source literal, no call/atomic signal |
| 155 | `fffffff00a49b574` | `fffffff00a4dc684` | — | behavioral | network | **deprioritized** | n/n | 0.88 | — | 959→981 | — | NAT64/pbuf/dlil feature call-graph change (+mov+3,ldr+2,ldur+2,b.eq+2 / -cbnz), not an object lifetime fix |
| 156 | `fffffff00a49e7d8` | `fffffff00a4df940` | — | behavioral | network | **deprioritized** | n/n | 0.90 | — | 956→936 | — | NAT64/pbuf/dlil feature call-graph change (+cbnz+4,str+3,ldur+3,sub+2 / -ldr+10,add+8,cmp+4,b+4), not an object lifetime fix |
| 157 | `fffffff00a550638` | `fffffff00a592050` | — | behavioral | network | **deprioritized** | n/n | 0.96 | — | 1194→1214 | — | NAT64/pbuf/dlil feature call-graph change (+sub+5,stp+4,mov+3,add+2 / -str+5,b,b.eq), not an object lifetime fix |
| 158 | `fffffff00a563604` | `fffffff00a5a52e0` | — | behavioral | skywalk | **deprioritized** | n/n | 0.61 | — | 1277→1297 | — | NAT64/pbuf/dlil feature call-graph change (+mov+20,ldr+10,stp+4,add+2 / -ldp+10,b.eq+8,cmp+6,str+5), not an object lifetime fix |
| 159 | `fffffff00a2039c0` | `fffffff00a2439c4` | — | bounds | unknown | **deprioritized** | n/n | 0.91 | — | 38→41 | — | adds bound/compare ops (+cbz,mov,tst,b.eq / -and,ccmp); guard hardening on an existing path, no refcount or lifetime operation |
| 160 | `fffffff00a203a58` | `fffffff00a243a68` | — | bounds | unknown | **deprioritized** | n/n | 0.89 | — | 50→62 | — | adds bound/compare ops (+mov+2,add+2,cbz,cmp / --); guard hardening on an existing path, no refcount or lifetime operation |
| 161 | `fffffff00a203b20` | `fffffff00a243b60` | — | bounds | unknown | **deprioritized** | n/n | 0.90 | — | 79→84 | — | adds bound/compare ops (+mov+2,cbz+2,add,ldr / -csel+3,cmp,lsl); guard hardening on an existing path, no refcount or lifetime operation |
| 162 | `fffffff00a204664` | `fffffff00a2445f4` | — | bounds | unknown | **deprioritized** | n/n | 0.88 | — | 153→168 | — | adds bound/compare ops (+mov+4,add+3,cbnz+2,stp / -b.ls); guard hardening on an existing path, no refcount or lifetime operation |
| 163 | `fffffff00a20b788` | `fffffff00a24b754` | — | bounds | unknown | **deprioritized** | n/n | 0.90 | — | 937→950 | — | adds bound/compare ops (+mov+14,ldrb,b,tst / -ldr+4,str,b.lo); guard hardening on an existing path, no refcount or lifetime operation |
| 164 | `fffffff00a21475c` | `fffffff00a25475c` | — | bounds | unknown | **deprioritized** | n/n | 0.91 | — | 52→58 | — | adds bound/compare ops (+mov,cbz,add,b.hi / -csel); guard hardening on an existing path, no refcount or lifetime operation |
| 165 | `fffffff00a21482c` | `fffffff00a254844` | — | bounds | unknown | **deprioritized** | n/n | 0.91 | — | 68→72 | — | adds bound/compare ops (+cbz,add,cbnz,adrp / -csel); guard hardening on an existing path, no refcount or lifetime operation |
| 166 | `fffffff00a214eac` | `fffffff00a254ed4` | — | bounds | unknown | **deprioritized** | n/n | 0.85 | — | 78→99 | — | adds bound/compare ops (+add+3,cbz+2,ubfiz+2,and+2 / -b); guard hardening on an existing path, no refcount or lifetime operation |
| 167 | `fffffff00a214fe4` | `fffffff00a255060` | — | bounds | unknown | **deprioritized** | n/n | 0.61 | — | 27→48 | — | adds bound/compare ops (+add+4,cbz+2,and+2,adrp+2 / -b); guard hardening on an existing path, no refcount or lifetime operation |
| 168 | `fffffff00a215050` | `fffffff00a255120` | — | bounds | unknown | **deprioritized** | n/n | 0.81 | — | 55→59 | — | request-table check/store pair gains cbz/b.hi/cbnz/brk; guard only. The same wave changed on macOS 26.7.2, where 112507/112474 are not credited |
| 169 | `fffffff00a22323c` | `fffffff00a2633e4` | _mach_port_dnrequest_info | bounds | mach-ipc | **deprioritized** | Y/Y | 0.85 | B==fix | 69→69 | — | adds bound/compare ops (+cbz,mov,b.ls,b / -add+2,cmp,ccmp,b.eq); guard hardening on an existing path, no refcount or lifetime operation |
| 170 | `fffffff00a2300e8` | `fffffff00a27020c` | — | bounds | task/proc | **deprioritized** | n/n | 0.81 | — | 62→68 | — | adds bound/compare ops (+b.ne+2,b+2,cmp,ldrb / -b.eq); guard hardening on an existing path, no refcount or lifetime operation |
| 171 | `fffffff00a2338a8` | `fffffff00a2739e4` | — | bounds | unknown | **deprioritized** | n/n | 0.92 | — | 242→279 | — | adds bound/compare ops (+add+14,mov+5,orr+4,adrp+2 / --); guard hardening on an existing path, no refcount or lifetime operation |
| 172 | `fffffff00a23d018` | `fffffff00a27d270` | — | bounds | unknown | **deprioritized** | n/n | 0.89 | — | 203→218 | — | adds bound/compare ops (+add+3,mov+3,ldr+2,cbz+2 / -b.ne,csel,adds,b.hi); guard hardening on an existing path, no refcount or lifetime operation |
| 173 | `fffffff00a281eb8` | `fffffff00a2c21f8` | — | bounds | unknown | **deprioritized** | n/n | 0.89 | — | 140→138 | — | adds bound/compare ops (+mov,str,b,tbnz / -cmp+2,csel+2,tst,cset); guard hardening on an existing path, no refcount or lifetime operation |
| 174 | `fffffff00a2e7a20` | `fffffff00a327e28` | — | bounds | vm | **deprioritized** | n/n | 0.99 | — | 303→303 | — | adds bound/compare ops (+ldrb,tbz / -ldr,cbz); guard hardening on an existing path, no refcount or lifetime operation |
| 175 | `fffffff00a2ecac0` | `fffffff00a32cec8` | — | bounds | vm | **deprioritized** | n/n | 0.98 | — | 867→866 | — | adds bound/compare ops (+ldr+2,cmp+2,csel+2,cbnz+2 / -cbz+4,adrp+2,ldrb+2,and+2); guard hardening on an existing path, no refcount or lifetime operation |
| 176 | `fffffff00a304578` | `fffffff00a344da0` | — | bounds | vm | **deprioritized** | n/n | 0.97 | — | 172→173 | — | adds bound/compare ops (+ldr+2,tbnz,tbz / -cmp,b.eq,movk); guard hardening on an existing path, no refcount or lifetime operation |
| 177 | `fffffff00a306c88` | `fffffff00a3474bc` | — | bounds | unknown | **deprioritized** | n/n | 0.83 | — | 198→197 | — | adds bound/compare ops (+b.ne+2,cmp,cbnz / -mov,b.eq,ubfx,cbz); guard hardening on an existing path, no refcount or lifetime operation |
| 178 | `fffffff00a31dc98` | `fffffff00a35e5c0` | — | bounds | unknown | **deprioritized** | n/n | 0.90 | — | 47→53 | — | adds bound/compare ops (+ldr,cbnz,ldrb,cmp / -cbz,mov); guard hardening on an existing path, no refcount or lifetime operation |
| 179 | `fffffff00a3299e4` | `fffffff00a36a324` | — | bounds | unknown | **deprioritized** | n/n | 0.86 | — | 567→575 | — | adds bound/compare ops (+ldr+8,cmp+4,adrp+4,b.ne+2 / -mov+16); guard hardening on an existing path, no refcount or lifetime operation |
| 180 | `fffffff00a33587c` | `fffffff00a376390` | — | bounds | unknown | **deprioritized** | n/n | 0.96 | — | 2036→2152 | — | adds bound/compare ops (+ldr+26,add+16,str+10,adrp+7 / --); guard hardening on an existing path, no refcount or lifetime operation |
| 181 | `fffffff00a34fcc0` | `fffffff00a390884` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 113→113 | — | adds bound/compare ops (+ldrb,tbnz / -ldr,cbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 182 | `fffffff00a350324` | `fffffff00a390ee8` | — | bounds | unknown | **deprioritized** | n/n | 0.96 | — | 91→95 | — | adds bound/compare ops (+ldrb,adrp,cmp,tbz / --); guard hardening on an existing path, no refcount or lifetime operation |
| 183 | `fffffff00a362288` | `fffffff00a3a2e54` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 64→66 | — | adds bound/compare ops (+ldrb,tbz / --); guard hardening on an existing path, no refcount or lifetime operation |
| 184 | `fffffff00a3649e4` | `fffffff00a3a55b8` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 64→66 | — | adds bound/compare ops (+ldrb,tbz / --); guard hardening on an existing path, no refcount or lifetime operation |
| 185 | `fffffff00a392144` | `fffffff00a3d2d08` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 323→336 | — | adds bound/compare ops (+add+3,mov+3,movk+2,str / --); guard hardening on an existing path, no refcount or lifetime operation |
| 186 | `fffffff00a392a7c` | `fffffff00a3d3674` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 64→66 | — | adds bound/compare ops (+ldrb,tbz / --); guard hardening on an existing path, no refcount or lifetime operation |
| 187 | `fffffff00a3d66b0` | `fffffff00a4174b4` | — | bounds | unknown | **deprioritized** | n/n | 0.99 | — | 2851→2928 | — | adds bound/compare ops (+ldr+26,msr+26,tbz+4,cmp+3 / -cbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 188 | `fffffff00a3f50fc` | `fffffff00a435f10` | — | bounds | vm | **deprioritized** | n/n | 0.94 | — | 1367→1377 | — | adds bound/compare ops (+ldr+15,tbnz+2,str,cmp / -stp+2,stur+2,cbz+2,and); guard hardening on an existing path, no refcount or lifetime operation |
| 189 | `fffffff00a42b350` | `fffffff00a46c224` | — | bounds | vfs | **deprioritized** | n/n | 0.96 | — | 1163→1184 | — | adds bound/compare ops (+mov+9,add+2,sub+2,str+2 / -ldp); guard hardening on an existing path, no refcount or lifetime operation |
| 190 | `fffffff00a437528` | `fffffff00a47850c` | — | bounds | unknown | **deprioritized** | n/n | 0.89 | — | 240→246 | — | adds bound/compare ops (+mov,cbz,b,ldrb / -cbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 191 | `fffffff00a439068` | `fffffff00a47a064` | — | bounds | vfs | **deprioritized** | n/n | 0.99 | — | 746→758 | — | adds bound/compare ops (+mov+5,b+2,ldr,ldrb / -cbz,stur); guard hardening on an existing path, no refcount or lifetime operation |
| 192 | `fffffff00a44e78c` | `fffffff00a48f810` | — | bounds | vfs | **deprioritized** | n/n | 0.96 | — | 237→248 | — | adds bound/compare ops (+mov+3,cbz+2,ldr,movk / --); guard hardening on an existing path, no refcount or lifetime operation |
| 193 | `fffffff00a45c268` | `fffffff00a49d310` | — | bounds | network | **deprioritized** | n/n | 0.93 | — | 106→102 | — | adds bound/compare ops (+cmp,b.lo / -ldr+2,and,tbz,str); guard hardening on an existing path, no refcount or lifetime operation |
| 194 | `fffffff00a45d640` | `fffffff00a49e6d0` | — | bounds | network | **deprioritized** | n/n | 0.99 | — | 667→668 | — | adds bound/compare ops (+tbnz / --); guard hardening on an existing path, no refcount or lifetime operation |
| 195 | `fffffff00a45e1e4` | `fffffff00a49f278` | — | bounds | network | **deprioritized** | n/n | 0.98 | — | 401→401 | — | adds bound/compare ops (+tst+2,ldrh+2,b.ne,b.eq / -ldrb+3,tbz+2,tbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 196 | `fffffff00a460ad8` | `fffffff00a4a1b64` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 276→277 | — | adds bound/compare ops (+ldrh,tst,b.eq / -ldrb,tbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 197 | `fffffff00a460f28` | `fffffff00a4a1fb8` | — | bounds | unknown | **deprioritized** | n/n | 0.80 | — | 25→30 | — | adds bound/compare ops (+mov+3,b,ldrh,tst / -ldrb,sbfx,and); guard hardening on an existing path, no refcount or lifetime operation |
| 198 | `fffffff00a4baeac` | `fffffff00a4fbe90` | — | bounds | network | **deprioritized** | n/n | 0.95 | — | 171→188 | — | adds bound/compare ops (+add+3,cmp+3,b.hi+3,mov+2 / -b.ne); guard hardening on an existing path, no refcount or lifetime operation |
| 199 | `fffffff00a4d1154` | `fffffff00a5123d0` | — | bounds | unknown | **deprioritized** | n/n | 0.93 | — | 956→966 | — | adds bound/compare ops (+ldr+8,str+6,stp+3,cmp+3 / -mov+6,adrp+3,movk+3,bl+2); guard hardening on an existing path, no refcount or lifetime operation |
| 200 | `fffffff00a4daea4` | `fffffff00a51c148` | — | bounds | unknown | **deprioritized** | n/n | 0.76 | — | 128→131 | — | adds bound/compare ops (+and+2,cmp+2,b.ne / -tbnz,tst); guard hardening on an existing path, no refcount or lifetime operation |
| 201 | `fffffff00a4dcad4` | `fffffff00a51dd84` | — | bounds | unknown | **deprioritized** | n/n | 0.93 | — | 263→287 | — | adds bound/compare ops (+cmp+6,b.eq+4,and+4,b+2 / -b.gt+2); guard hardening on an existing path, no refcount or lifetime operation |
| 202 | `fffffff00a4dd620` | `fffffff00a51e930` | — | bounds | unknown | **deprioritized** | n/n | 0.88 | — | 262→286 | — | adds bound/compare ops (+cmp+6,and+4,b.eq+4,b+2 / -b.gt+2); guard hardening on an existing path, no refcount or lifetime operation |
| 203 | `fffffff00a50ba38` | `fffffff00a54cd7c` | — | bounds | unknown | **deprioritized** | n/n | 0.90 | — | 2265→2332 | — | adds bound/compare ops (+stp+23,ldr+14,ldp+13,add+10 / -cmeq+8,umaxv+8,fmov+8,tbnz+4); guard hardening on an existing path, no refcount or lifetime operation |
| 204 | `fffffff00a5214cc` | `fffffff00a562bd8` | — | bounds | unknown | **deprioritized** | n/n | 0.98 | — | 2763→2774 | — | adds bound/compare ops (+mov+10,ldr,b,str / -adrp+3,tbnz); guard hardening on an existing path, no refcount or lifetime operation |
| 205 | `fffffff00a549034` | `fffffff00a58a988` | — | bounds | unknown | **deprioritized** | Y/n | 0.89 | — | 152→166 | — | adds bound/compare ops (+mov+6,cmp+2,add,adrp / --); guard hardening on an existing path, no refcount or lifetime operation |
| 206 | `fffffff00a549408` | `fffffff00a58adac` | — | bounds | network | **deprioritized** | Y/n | 0.88 | — | 513→542 | — | adds bound/compare ops (+cmp+6,mov+4,and+3,stp+2 / -ldr+3,sub,lsr,cbz); guard hardening on an existing path, no refcount or lifetime operation |
| 207 | `fffffff00a560008` | `fffffff00a5a1cac` | — | bounds | unknown | **deprioritized** | n/n | 0.90 | — | 90→104 | — | adds bound/compare ops (+mov+4,stp+3,str+2,ldr / -bl); guard hardening on an existing path, no refcount or lifetime operation |
| 208 | `fffffff00a564b08` | `fffffff00a5a6834` | — | bounds | network | **deprioritized** | n/n | 0.97 | — | 281→301 | — | adds bound/compare ops (+mov+5,cmp+3,ldr+2,cbz+2 / --); guard hardening on an existing path, no refcount or lifetime operation |
| 209 | `fffffff00a5726ac` | `fffffff00a5b4428` | — | bounds | network | **deprioritized** | n/n | 0.95 | — | 686→698 | — | adds bound/compare ops (+ldr+10,ldp+2,stp,add / -mov+6,str,b.ls); guard hardening on an existing path, no refcount or lifetime operation |
| 210 | `fffffff00a573164` | `fffffff00a5b4f10` | — | bounds | network | **deprioritized** | n/n | 0.72 | — | 608→609 | — | adds bound/compare ops (+str+2,b.ne,tst / -cbnz+3); guard hardening on an existing path, no refcount or lifetime operation |
| 211 | `fffffff00a5749e0` | `fffffff00a5b6778` | — | bounds | network | **deprioritized** | n/n | 0.92 | — | 766→798 | — | adds bound/compare ops (+mov+13,add+7,ldr+5,sub+3 / -str+2,b.le+2,ldp,b.gt); guard hardening on an existing path, no refcount or lifetime operation |
| 212 | `fffffff00a5755d8` | `fffffff00a5b73f0` | — | bounds | network | **deprioritized** | n/n | 0.69 | — | 643→624 | — | adds bound/compare ops (+ldr+7,b,tst,b.eq / -mov+21,cbnz+4,sub,lsr); guard hardening on an existing path, no refcount or lifetime operation |
| 213 | `fffffff00a596d9c` | `fffffff00a5d9090` | — | bounds | network | **deprioritized** | n/n | 0.94 | — | 595→621 | — | adds bound/compare ops (+ldr+3,ldrb+3,add+2,mov+2 / -csel+2,eor); guard hardening on an existing path, no refcount or lifetime operation |
| 214 | `fffffff00a5b2648` | `fffffff00a5f4a4c` | — | bounds | network | **deprioritized** | n/n | 0.90 | — | 205→220 | — | adds bound/compare ops (+add+2,mov+2,adrp+2,ldr / -cbz,b.eq); guard hardening on an existing path, no refcount or lifetime operation |
| 215 | `fffffff00a69a40c` | `fffffff00a6dcf28` | — | bounds | network | **deprioritized** | n/n | 0.92 | — | 302→312 | — | adds bound/compare ops (+cbz+3,mov+2,ldrb+2,b.eq+2 / -and,cset,eor); guard hardening on an existing path, no refcount or lifetime operation |
| 216 | `fffffff00a6abe40` | `fffffff00a6eebd8` | — | bounds | network | **deprioritized** | n/n | 0.90 | — | 209→224 | — | adds bound/compare ops (+add+2,mov+2,adrp+2,ldr / -cbz,b.eq); guard hardening on an existing path, no refcount or lifetime operation |
| 217 | `fffffff00a738134` | `fffffff00a77b69c` | — | bounds | unknown | **deprioritized** | n/n | 0.73 | — | 72→90 | — | adds bound/compare ops (+add+3,mov+3,csel+2,eor+2 / -b.ne); guard hardening on an existing path, no refcount or lifetime operation |
| 218 | `fffffff00a76ccd0` | `fffffff00a7b0400` | — | bounds | unknown | **deprioritized** | n/n | 1.00 | — | 698→698 | — | adds bound/compare ops (+ldrb,tbz / -ldr,cbz); guard hardening on an existing path, no refcount or lifetime operation |
| 219 | `fffffff00a7a4984` | `fffffff00a7e8424` | — | bounds | tty | **deprioritized** | n/n | 0.93 | — | 138→142 | — | adds bound/compare ops (+mov+2,b,and,cbz / -cmp,ldrb,sxtb); guard hardening on an existing path, no refcount or lifetime operation |
| 220 | `fffffff00a7d78d8` | `fffffff00a81b438` | — | bounds | unknown | **deprioritized** | n/n | 0.74 | — | 347→377 | — | adds bound/compare ops (+mov+10,b+5,autda+4,add+3 / -str,cmp,b.hi,b.ne); guard hardening on an existing path, no refcount or lifetime operation |
| 221 | `fffffff00a81fbf0` | `fffffff00a863850` | — | bounds | skywalk | **deprioritized** | n/n | 0.94 | — | 951→1067 | — | adds bound/compare ops (+mov+21,add+20,adrp+20,stp+8 / -tbnz,ccmp); guard hardening on an existing path, no refcount or lifetime operation |
| 222 | `fffffff00a835088` | `fffffff00a878eb8` | — | bounds | unknown | **deprioritized** | n/n | 0.93 | — | 274→275 | — | adds bound/compare ops (+subs,b.eq,b.hi / -sub,b.ls); guard hardening on an existing path, no refcount or lifetime operation |
| 223 | `fffffff00a85d5ec` | `fffffff00a8a1428` | _tx_lookup_flow | bounds | unknown | **deprioritized** | Y/Y | 0.88 | B==fix | 218→279 | — | adds bound/compare ops (+add+12,str+9,adrp+8,mov+7 / --); guard hardening on an existing path, no refcount or lifetime operation |
| 224 | `fffffff00a866d7c` | `fffffff00a8aacac` | — | bounds | skywalk | **deprioritized** | n/n | 0.98 | — | 1737→1817 | — | adds bound/compare ops (+add+12,ldr+11,adrp+10,mov+9 / --); guard hardening on an existing path, no refcount or lifetime operation |
| 225 | `fffffff00a887374` | `fffffff00a8cb2e8` | — | bounds | skywalk | **deprioritized** | n/n | 0.86 | — | 1310→1310 | — | adds bound/compare ops (+ldr+2,cbz+2,str,tbz / -mov+3,b+2,tbnz,b.lo); guard hardening on an existing path, no refcount or lifetime operation |
| 226 | `fffffff00a88924c` | `fffffff00a8cd15c` | — | bounds | skywalk | **deprioritized** | n/n | 0.90 | — | 742→701 | — | adds bound/compare ops (+str+2,tbz / -mov+11,ldr+11,add+4,cmp+4); guard hardening on an existing path, no refcount or lifetime operation |
| 227 | `fffffff00a891664` | `fffffff00a8d544c` | — | bounds | unknown | **deprioritized** | n/n | 0.88 | — | 187→159 | — | adds bound/compare ops (+mov,str,b,tbz / -cmp+11,add+7,b.lo+6,b.hs+5); guard hardening on an existing path, no refcount or lifetime operation |
| 228 | `fffffff00a894764` | `fffffff00a8d84bc` | — | bounds | skywalk | **deprioritized** | n/n | 0.96 | — | 427→425 | — | adds bound/compare ops (+tbz / -mov,tbnz,b); guard hardening on an existing path, no refcount or lifetime operation |
| 229 | `fffffff00a89517c` | `fffffff00a8d8ecc` | — | bounds | skywalk | **deprioritized** | n/n | 0.91 | — | 243→210 | — | adds bound/compare ops (+str,mov,tbz / -cmp+10,ldr+8,add+7,b.hs+5); guard hardening on an existing path, no refcount or lifetime operation |
| 230 | `fffffff00a9e6a74` | `fffffff00aa2ab88` | — | bounds | unknown | **deprioritized** | n/n | 0.86 | — | 25→24 | — | adds bound/compare ops (+tst,b.eq / -and,cmp,b.hs); guard hardening on an existing path, no refcount or lifetime operation |
| 231 | `fffffff00a9e6ae8` | `fffffff00aa2abf8` | — | bounds | unknown | **deprioritized** | n/n | 0.82 | — | 42→41 | — | adds bound/compare ops (+tst,b.eq / -and,cmp,b.hs); guard hardening on an existing path, no refcount or lifetime operation |
| 232 | `fffffff00a9fa96c` | `fffffff00aa3eca0` | — | bounds | unknown | **deprioritized** | n/n | 0.69 | — | 146→214 | — | adds bound/compare ops (+mov+17,movk+10,ldr+7,add+5 / -cmp,b.ne,casl); guard hardening on an existing path, no refcount or lifetime operation |
| 233 | `fffffff00aa78938` | `fffffff00aabd594` | — | bounds | vm | **deprioritized** | n/n | 0.98 | — | 547→544 | — | adds bound/compare ops (+stp+2,adrp+2,add,ldr / -mov+3,csel+3,sub+2,cmp+2); guard hardening on an existing path, no refcount or lifetime operation |
| 234 | `fffffff00a38b8ec` | `fffffff00a3cc4ac` | — | codegen | unknown | **deprioritized** | n/n | 0.90 | — | 24→25 | — | small local delta (+adrp,str,cbz / -cmp,csel) with at most a single guard/branch; no lifetime mechanism, no call-graph change |
| 235 | `fffffff00a5bb958` | `fffffff00a5fe4c4` | — | codegen | network | **deprioritized** | n/n | 0.93 | — | 656→654 | — | small local delta (+ldr,b.ne / -mov+2,b.eq,cbz) with at most a single guard/branch; no lifetime mechanism, no call-graph change |
| 236 | `fffffff00a765344` | `fffffff00a7a89c8` | _sysctl_static_if_modified_keys | codegen | unknown | **deprioritized** | Y/Y | 0.99 | B==fix | 39→40 | — | small local delta (+cbz / --) with at most a single guard/branch; no lifetime mechanism, no call-graph change |
| 237 | `fffffff00a7a3960` | `fffffff00a7e710c` | — | codegen | tty | **deprioritized** | n/n | 0.98 | — | 90→91 | — | small local delta (+cbz,ldrh / -ldr) with at most a single guard/branch; no lifetime mechanism, no call-graph change |
| 238 | `fffffff00a7b9394` | `fffffff00a7fce5c` | — | codegen | network | **deprioritized** | Y/n | 0.96 | — | 36→37 | — | _m_sum16 in uipc_mbuf2.c; macOS control names it; 64-bit endpoint checks (`add x/cmp x/b.hi`) are a read-bounds fix, not a lifetime fix |
| 239 | `fffffff00aa75e78` | `fffffff00aabab24` | — | codegen | unknown | **deprioritized** | n/n | 0.90 | — | 46→45 | — | small local delta (+ldr,cmp,csel / -cset,ldrb,orr,tst) with at most a single guard/branch; no lifetime mechanism, no call-graph change |
| 240 | `fffffff00a3379bc` | `fffffff00a3786a0` | — | lifetime | vm | **deprioritized** | n/n | 0.99 | — | 2335→2347 | percpu-counter | RMW atomic delta (+ldr+3,add+2,adrp+2,mov+2 / -movk) is atomics: percpu-counter, not an object refcount operation |
| 241 | `fffffff00a34e340` | `fffffff00a38eee8` | — | lifetime | unknown | **deprioritized** | n/n | 0.96 | — | 175→184 | bitflag/ambiguous,counter-add,percpu-counter | RMW atomic delta (+ldrb+2,add,mov,cmp / -ldr,tbnz) is atomics: bitflag/ambiguous,counter-add,percpu-counter, not an object refcount operation |
| 242 | `fffffff00a38b828` | `fffffff00a3cc3b0` | — | lifetime | unknown | **deprioritized** | n/n | 0.88 | — | 49→63 | ticket-lock | RMW atomic delta (+mov+5,add,bl,adrp / --) is atomics: ticket-lock, not an object refcount operation |
| 243 | `fffffff00a3ac520` | `fffffff00a3ed140` | — | lifetime | unknown | **deprioritized** | n/n | 0.97 | — | 195→208 | counter-add | RMW atomic delta (+ldp+4,mov,ldr,adrp / --) is atomics: counter-add, not an object refcount operation |
| 244 | `fffffff00a4217fc` | `fffffff00a462638` | — | lifetime | unknown | **deprioritized** | n/n | 0.85 | — | 166→204 | ticket-lock | RMW atomic delta (+mov+10,ldr+7,bl+5,b+5 / --) is atomics: ticket-lock, not an object refcount operation |
| 245 | `fffffff00a4647d8` | `fffffff00a4a58bc` | — | lifetime | network | **deprioritized** | n/n | 0.84 | — | 186→230 | ticket-lock | RMW atomic delta (+mov+11,add+8,ldr+6,b.ne+4 / -tbz+2,b.hs+2,ldrb) is atomics: ticket-lock, not an object refcount operation |
| 246 | `fffffff00a51f4f4` | `fffffff00a5608e0` | — | lifetime | unknown | **deprioritized** | n/n | 0.70 | — | 248→448 | ticket-lock | RMW atomic delta (+mov+69,add+22,ldr+20,cmp+18 / --) is atomics: ticket-lock, not an object refcount operation |
| 247 | `fffffff00a52d904` | `fffffff00a56f094` | — | lifetime | network | **deprioritized** | n/n | 0.82 | — | 492→557 | ticket-lock | RMW atomic delta (+ldr+14,add+10,mov+10,bl+6 / --) is atomics: ticket-lock, not an object refcount operation |
| 248 | `fffffff00a5852dc` | `fffffff00a5c71d4` | — | lifetime | unknown | **deprioritized** | n/n | 0.54 | — | 543→592 | bitflag/ambiguous | RMW atomic delta (+mov+25,stp+7,cmp+4,adds+4 / -ldr+6,subs+4,str,stur) is atomics: bitflag/ambiguous, not an object refcount operation |
| 249 | `fffffff00a5b2330` | `fffffff00a5f468c` | — | lifetime | network | **deprioritized** | n/n | 0.86 | — | 198→240 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 250 | `fffffff00a5b297c` | `fffffff00a5f4dbc` | — | lifetime | network | **deprioritized** | n/n | 0.87 | — | 235→281 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 251 | `fffffff00a5b5438` | `fffffff00a5f7efc` | — | lifetime | network | **deprioritized** | n/n | 0.98 | — | 1298→1340 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 252 | `fffffff00a5bd8c8` | `fffffff00a60042c` | — | lifetime | network | **deprioritized** | n/n | 0.90 | — | 156→191 | ticket-lock | RMW atomic delta (+mov+9,add+4,ldr+4,bl+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 253 | `fffffff00a5c425c` | `fffffff00a606e54` | — | lifetime | network | **deprioritized** | n/n | 0.96 | — | 625→681 | ticket-lock | RMW atomic delta (+mov+14,bl+9,add+7,adrp+5 / --) is atomics: ticket-lock, not an object refcount operation |
| 254 | `fffffff00a5f7e1c` | `fffffff00a63aae8` | — | lifetime | network | **deprioritized** | n/n | 0.97 | — | 6704→6704 | bitflag/ambiguous | RMW atomic delta (+mov+3,movk+2,add,ldrb / -b+2,bl+2,cbnz+2,str) is atomics: bitflag/ambiguous, not an object refcount operation |
| 255 | `fffffff00a663c98` | `fffffff00a6a6988` | — | lifetime | network | **deprioritized** | n/n | 0.91 | — | 1816→1760 | bitflag/ambiguous,counter-add | RMW atomic delta (+mov+35,movk+6,ldrb+2,add / -ldr+75,str+8,cbnz+5,b+4) is atomics: bitflag/ambiguous,counter-add, not an object refcount operation |
| 256 | `fffffff00a67a994` | `fffffff00a6bd4dc` | — | lifetime | unknown | **deprioritized** | n/n | 0.88 | — | 509→514 | bitflag/ambiguous | RMW atomic delta (+mov+11,movk+4,ldp+4,add+3 / -cbnz+6,bl+6,ldr+2,str+2) is atomics: bitflag/ambiguous, not an object refcount operation |
| 257 | `fffffff00a67c0b4` | `fffffff00a6bec10` | — | lifetime | unknown | **deprioritized** | n/n | 0.95 | — | 887→875 | bitflag/ambiguous | RMW atomic delta (+mov+8,movk+3,sub,ldadd / -cbnz+6,bl+5,ldr+3,b+3) is atomics: bitflag/ambiguous, not an object refcount operation |
| 258 | `fffffff00a67db88` | `fffffff00a6c06b4` | — | lifetime | unknown | **deprioritized** | n/n | 0.97 | — | 518→520 | bitflag/ambiguous | RMW atomic delta (+mov+7,movk+2,add,ldadd / -cbnz+3,bl+2,str,ldr) is atomics: bitflag/ambiguous, not an object refcount operation |
| 259 | `fffffff00a683c2c` | `fffffff00a6c6578` | — | lifetime | network | **deprioritized** | n/n | 0.92 | — | 495→523 | ticket-lock | RMW atomic delta (+ldr+7,mov+5,str+3,b+3 / -b.eq) is atomics: ticket-lock, not an object refcount operation |
| 260 | `fffffff00a69e48c` | `fffffff00a6e0fd0` | — | lifetime | network | **deprioritized** | n/n | 0.96 | — | 663→719 | ticket-lock | RMW atomic delta (+mov+14,bl+9,add+7,adrp+5 / --) is atomics: ticket-lock, not an object refcount operation |
| 261 | `fffffff00a6a9010` | `fffffff00a6ebc48` | — | lifetime | network | **deprioritized** | n/n | 0.97 | — | 1176→1218 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 262 | `fffffff00a6ab4f0` | `fffffff00a6ee1d0` | — | lifetime | network | **deprioritized** | n/n | 0.87 | — | 235→281 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 263 | `fffffff00a6ad1a0` | `fffffff00a6eff74` | — | lifetime | network | **deprioritized** | n/n | 0.86 | — | 202→244 | ticket-lock | RMW atomic delta (+mov+8,add+5,ldr+4,b+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 264 | `fffffff00a6ad4c8` | `fffffff00a6f0344` | — | lifetime | network | **deprioritized** | n/n | 0.99 | — | 896→897 | bitflag/ambiguous | RMW atomic delta (+mov+7,movk+2,add,ldadd / -cbnz+3,bl+2,ldr,tbnz) is atomics: bitflag/ambiguous, not an object refcount operation |
| 265 | `fffffff00a6bc4f8` | `fffffff00a6ff3c8` | — | lifetime | network | **deprioritized** | n/n | 0.97 | — | 1448→1463 | bitflag/ambiguous | RMW atomic delta (+add+8,ldp+6,adrp+4,cmp+2 / -mov+3,bl+3,cbnz+3,ldr+2) is atomics: bitflag/ambiguous, not an object refcount operation |
| 266 | `fffffff00a6c3e6c` | `fffffff00a706de8` | — | lifetime | network | **deprioritized** | n/n | 0.93 | — | 351→358 | bitflag/ambiguous | RMW atomic delta (+mov+9,add+4,movk+4,ldadd / -bl+3,cbnz+3,tbnz,b) is atomics: bitflag/ambiguous, not an object refcount operation |
| 267 | `fffffff00a6d6e34` | `fffffff00a71a23c` | — | lifetime | network | **deprioritized** | n/n | 0.99 | — | 1490→1492 | bitflag/ambiguous | RMW atomic delta (+mov+6,add+2,movk+2,ldadd / -cbnz+3,bl+2,ldr,b.ls) is atomics: bitflag/ambiguous, not an object refcount operation |
| 268 | `fffffff00a6f754c` | `fffffff00a73a95c` | — | lifetime | unknown | **deprioritized** | n/n | 0.89 | — | 99→122 | ticket-lock | RMW atomic delta (+mov+7,add+3,ldr+2,cmp+2 / --) is atomics: ticket-lock, not an object refcount operation |
| 269 | `fffffff00a72fd08` | `fffffff00a773218` | — | lifetime | task/proc | **deprioritized** | n/n | 1.00 | — | 2221→2231 | bitflag/ambiguous | RMW atomic delta (+add+2,mov,adrp,ldr / --) is atomics: bitflag/ambiguous, not an object refcount operation |
| 270 | `fffffff00a7346e8` | `fffffff00a777c20` | — | lifetime | task/proc | **deprioritized** | n/n | 0.99 | — | 564→574 | bitflag/ambiguous | RMW atomic delta (+add+2,mov,cbz,bl / --) is atomics: bitflag/ambiguous, not an object refcount operation |
| 271 | `fffffff00a73f248` | `fffffff00a782800` | — | lifetime | task/proc | **deprioritized** | n/n | 0.99 | — | 641→649 | bitflag/ambiguous | RMW atomic delta (+add,mov,ldr,ldset / --) is atomics: bitflag/ambiguous, not an object refcount operation |
| 272 | `fffffff00a7a3c00` | `fffffff00a7e7590` | — | lifetime | tty | **deprioritized** | n/n | 0.61 | — | 64→132 | ticket-lock | RMW atomic delta (+ldr+11,mov+9,adrp+6,cmp+6 / -ldur) is atomics: ticket-lock, not an object refcount operation |
| 273 | `fffffff00a818ec4` | `fffffff00a85cabc` | — | lifetime | unknown | **deprioritized** | n/n | 0.80 | — | 218→237 | ticket-lock | RMW atomic delta (+mov+8,add+2,cmp+2,cbz+2 / -mrs+2,casa,bl) is atomics: ticket-lock, not an object refcount operation |
| 274 | `fffffff00a9ebac8` | `fffffff00aa2fbd4` | — | lifetime | unknown | **deprioritized** | n/n | 0.92 | — | 370→421 | ticket-lock | RMW atomic delta (+ldr+14,mov+12,movk+4,add+3 / --) is atomics: ticket-lock, not an object refcount operation |
| 275 | `fffffff00a9ec2bc` | `fffffff00aa30494` | — | lifetime | unknown | **deprioritized** | n/n | 0.85 | — | 177→228 | ticket-lock | RMW atomic delta (+ldr+13,mov+11,b+4,movk+4 / --) is atomics: ticket-lock, not an object refcount operation |
| 276 | `fffffff00a9f3e5c` | `fffffff00aa38100` | — | lifetime | unknown | **deprioritized** | n/n | 0.75 | — | 205→220 | ticket-lock | RMW atomic delta (+mov+6,b+4,bl+4,add+3 / -movk+6,autda+3,blraa+3,adrp) is atomics: ticket-lock, not an object refcount operation |
| 277 | `fffffff00a9f4190` | `fffffff00aa38470` | — | lifetime | unknown | **deprioritized** | n/n | 0.86 | — | 160→178 | ticket-lock | RMW atomic delta (+mov+8,ldr+2,b+2,add / -tbnz) is atomics: ticket-lock, not an object refcount operation |
| 278 | `fffffff00a7b9148` | `fffffff00a7fcc04` | — | unknown | network | **deprioritized** | Y/n | 0.97 | — | 147→150 | — | _m_adj_sum16 in uipc_mbuf2.c; macOS control names it; 64-bit endpoint checks (`add x/cmp x/b.hi`) are a read-bounds fix, not a lifetime fix |
| 279 | `fffffff00a2fbea4` | `fffffff00a33c1ac` | _os_ref_release_live_locked_raw | behavioral | vm | **eliminated** | n/n | 0.19 | A==fix | 12→63 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_os_ref_release_live_locked_raw`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 280 | `fffffff00a578638` | `fffffff00a5ba40c` | _pbuf_resize_segment | behavioral | skywalk | **eliminated** | n/n | 0.97 | A==fix | 201→209 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_pbuf_resize_segment`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 281 | `fffffff00a5825c0` | `fffffff00a5c4420` | _droptap_detach | behavioral | network | **eliminated** | n/n | 0.93 | A==fix | 46→53 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_droptap_detach`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 282 | `fffffff00a58379c` | `fffffff00a5c5678` | _pktap_detach | behavioral | network | **eliminated** | n/n | 0.95 | A==fix | 66→73 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_pktap_detach`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 283 | `fffffff00a5f7c3c` | `fffffff00a63a914` | _tcp6_input | behavioral | network | **eliminated** | n/n | 0.83 | A==fix | 120→117 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_tcp6_input`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 284 | `fffffff00a6cdc58` | `fffffff00a710f00` | _rt6_deleteroute | behavioral | network | **eliminated** | n/n | 0.92 | A==fix | 56→61 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_rt6_deleteroute`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 285 | `fffffff00a910e90` | `fffffff00a954a08` | __ZN9IOService29CoreAnalyticsSendEvent_InvokeE5IORPCP15OSMetaClassBasePFiS2_yP8OSStringP12OSDictionaryE | behavioral | iokit | **eliminated** | n/n | 0.55 | A==fix | 92→76 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService29CoreAnalyticsSendEvent_InvokeE5IORPCP15OSMetaClassBasePFiS2_yP8OSStringP12OSDictionaryE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 286 | `fffffff00a911000` | `fffffff00a954b38` | __ZN9IOService19UpdateReport_InvokeE5IORPCP15OSMetaClassBasePFiS2_P6OSDatajPjyyP18IOMemoryDescriptorE | behavioral | iokit | **eliminated** | n/n | 0.66 | A==fix | 98→87 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService19UpdateReport_InvokeE5IORPCP15OSMetaClassBasePFiS2_P6OSDatajPjyyP18IOMemoryDescriptorE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 287 | `fffffff00a911188` | `fffffff00a954c94` | __ZN9IOService28_ClaimSystemWakeEvent_InvokeE5IORPCP15OSMetaClassBasePFiS2_PS_yPKcP8OSObjectE | behavioral | iokit | **eliminated** | n/n | 0.78 | A==fix | 97→93 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService28_ClaimSystemWakeEvent_InvokeE5IORPCP15OSMetaClassBasePFiS2_PS_yPKcP8OSObjectE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 288 | `fffffff00a911ac8` | `fffffff00a955bd0` | __ZN9IOService21SearchProperty_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcS4_yPP8OSObjectE | behavioral | iokit | **eliminated** | n/n | 0.62 | A==fix | 75→69 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService21SearchProperty_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcS4_yPP8OSObjectE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 289 | `fffffff00a920c18` | `fffffff00a964bb0` | __ZN12IODMACommand9MetaClass8DispatchE5IORPC | behavioral | iokit | **eliminated** | n/n | 0.74 | A==fix | 78→86 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN12IODMACommand9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 290 | `fffffff00a548bc8` | `fffffff00a58a500` | _nat464_translate_icmp_ip | bounds | skywalk | **eliminated** | n/n | 0.94 | A==fix | 218→225 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_nat464_translate_icmp_ip`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 291 | `fffffff00a549294` | `fffffff00a58ac20` | _nat464_translate_46 | bounds | network | **eliminated** | n/n | 0.93 | A==fix | 93→99 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_nat464_translate_46`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 292 | `fffffff00a55e420` | `fffffff00a5a00ac` | _pf_nat64_ipv6 | bounds | network | **eliminated** | n/n | 0.94 | A==fix | 80→86 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_pf_nat64_ipv6`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 293 | `fffffff00a576664` | `fffffff00a5b8430` | _pf_normalize_tcpopt | bounds | network | **eliminated** | n/n | 0.99 | A==fix | 161→163 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_pf_normalize_tcpopt`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 294 | `fffffff00a77fe18` | `fffffff00a7c34e8` | _mbuf_inet_cksum | bounds | network | **eliminated** | n/n | 0.81 | A==fix | 24→30 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_mbuf_inet_cksum`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 295 | `fffffff00a7a74d4` | `fffffff00a7eaf94` | _ubc_msync | bounds | vm | **eliminated** | n/n | 0.66 | A==fix | 65→72 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ubc_msync`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 296 | `fffffff00a8065a4` | `fffffff00a84a170` | _null_getnewvnode | bounds | vfs | **eliminated** | n/n | 0.88 | A==fix | 76→86 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_null_getnewvnode`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 297 | `fffffff00a911ee4` | `fffffff00a955f8c` | __ZN9IOService20NewUserClient_InvokeE5IORPCP15OSMetaClassBasePFiS2_jPP12IOUserClientE | bounds | iokit | **eliminated** | n/n | 0.66 | A==fix | 46→69 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService20NewUserClient_InvokeE5IORPCP15OSMetaClassBasePFiS2_jPP12IOUserClientE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 298 | `fffffff00a202640` | `fffffff00a242640` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 152→153 | — | instruction selection only (+add / --); no call, branch, bound, or atomic delta |
| 299 | `fffffff00a21b840` | `fffffff00a25b9e8` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 340→340 | — | instruction selection only (+mov / -ldrb); no call, branch, bound, or atomic delta |
| 300 | `fffffff00a22f38c` | `fffffff00a26f4a4` | _i_coal_jetsam_remove_task | codegen | unknown | **eliminated** | n/n | 0.96 | A==fix | 24→26 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_i_coal_jetsam_remove_task`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 301 | `fffffff00a22f3ec` | `fffffff00a26f50c` | _i_coal_jetsam_adopt_task | codegen | unknown | **eliminated** | n/n | 0.97 | A==fix | 14→15 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_i_coal_jetsam_adopt_task`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 302 | `fffffff00a304b04` | `fffffff00a345330` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 276→278 | — | instruction selection only (+stp,and,ldp / -str); no call, branch, bound, or atomic delta |
| 303 | `fffffff00a334d74` | `fffffff00a37586c` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 80→81 | — | instruction selection only (+add / --); no call, branch, bound, or atomic delta |
| 304 | `fffffff00a341f80` | `fffffff00a382b1c` | — | codegen | vm | **eliminated** | n/n | 0.99 | — | 305→303 | — | instruction selection only (+ldrb / -ldr+2,tbnz); no call, branch, bound, or atomic delta |
| 305 | `fffffff00a34c868` | `fffffff00a38d420` | — | codegen | vm | **eliminated** | n/n | 0.99 | — | 227→225 | — | instruction selection only (+ldrb / -ldr+2,tbnz); no call, branch, bound, or atomic delta |
| 306 | `fffffff00a34cbf4` | `fffffff00a38d7a4` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 429→427 | — | instruction selection only (+ldrb / -ldr+2,tbnz); no call, branch, bound, or atomic delta |
| 307 | `fffffff00a34e75c` | `fffffff00a38f328` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 383→381 | — | instruction selection only (+ldrb / -ldr+2,tbnz); no call, branch, bound, or atomic delta |
| 308 | `fffffff00a35110c` | `fffffff00a391ce0` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 229→227 | — | instruction selection only (+ldrb / -ldr+2,tbnz); no call, branch, bound, or atomic delta |
| 309 | `fffffff00a3fcfbc` | `fffffff00a43ddf8` | — | codegen | vfs | **eliminated** | n/n | 0.97 | — | 1182→1182 | — | instruction selection only (+ldr+13,stp+2 / -ldp+6,mov+5,str+3,cmp); no call, branch, bound, or atomic delta |
| 310 | `fffffff00a453dac` | `fffffff00a494e5c` | _dev_free_name | codegen | unknown | **eliminated** | n/n | 1.00 | A==fix | 204→205 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_dev_free_name`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 311 | `fffffff00a45ca8c` | `fffffff00a49db24` | — | codegen | unknown | **eliminated** | n/n | 0.98 | — | 64→62 | — | instruction selection only (+- / -ldrb,tbz); no call, branch, bound, or atomic delta |
| 312 | `fffffff00a48cf98` | `fffffff00a4ce12c` | — | codegen | network | **eliminated** | n/n | 1.00 | — | 1516→1517 | — | instruction selection only (+movk / --); no call, branch, bound, or atomic delta |
| 313 | `fffffff00a582130` | `fffffff00a5c3f24` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 213→215 | — | instruction selection only (+str,ldur / --); no call, branch, bound, or atomic delta |
| 314 | `fffffff00a583304` | `fffffff00a5c51a4` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 232→234 | — | instruction selection only (+str,ldur / --); no call, branch, bound, or atomic delta |
| 315 | `fffffff00a63971c` | `fffffff00a67c3d0` | _flow_divert_init | codegen | skywalk | **eliminated** | Y/Y | 1.00 | B==fix | 433→434 | — | instruction selection only (+str+2 / -stp); no call, branch, bound, or atomic delta |
| 316 | `fffffff00a63a59c` | `fffffff00a67d298` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 384→385 | — | instruction selection only (+str+2 / -stp); no call, branch, bound, or atomic delta |
| 317 | `fffffff00a63b840` | `fffffff00a67e584` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 502→502 | — | instruction selection only (+stur+2 / -str+2); no call, branch, bound, or atomic delta |
| 318 | `fffffff00a63cc50` | `fffffff00a67f994` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 192→192 | — | instruction selection only (+ldr / -ldur); no call, branch, bound, or atomic delta |
| 319 | `fffffff00a657578` | `fffffff00a69a31c` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 1071→1072 | — | instruction selection only (+ldur,rev / -mov); no call, branch, bound, or atomic delta |
| 320 | `fffffff00a6b3c30` | `fffffff00a6f6ab0` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 171→172 | — | instruction selection only (+mov / --); no call, branch, bound, or atomic delta |
| 321 | `fffffff00a6c6598` | `fffffff00a709538` | — | codegen | network | **eliminated** | n/n | 1.00 | — | 922→923 | — | instruction selection only (+mov / --); no call, branch, bound, or atomic delta |
| 322 | `fffffff00a7380d8` | `fffffff00a77b638` | _abort_with_payload | codegen | unknown | **eliminated** | n/n | 0.96 | A==fix | 23→25 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_abort_with_payload`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 323 | `fffffff00a73866c` | `fffffff00a77bc1c` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 704→706 | — | instruction selection only (+movk+2 / --); no call, branch, bound, or atomic delta |
| 324 | `fffffff00a7a132c` | `fffffff00a7e4a28` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 177→177 | — | instruction selection only (+ldrh / -ldrb); no call, branch, bound, or atomic delta |
| 325 | `fffffff00a7a17fc` | `fffffff00a7e4ef8` | — | codegen | unknown | **eliminated** | n/n | 0.98 | — | 117→117 | — | instruction selection only (+ldrh,strh / -ldr,str); no call, branch, bound, or atomic delta |
| 326 | `fffffff00a7a19d0` | `fffffff00a7e50cc` | _ptsstop | codegen | unknown | **eliminated** | Y/Y | 0.96 | B==fix | 53→53 | — | instruction selection only (+ldrh,strh / -ldr,str); no call, branch, bound, or atomic delta |
| 327 | `fffffff00a7a1ca0` | `fffffff00a7e539c` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 106→106 | — | instruction selection only (+strh / -str); no call, branch, bound, or atomic delta |
| 328 | `fffffff00a7a1e48` | `fffffff00a7e5544` | _ptsstart | codegen | unknown | **eliminated** | Y/Y | 0.95 | B==fix | 44→44 | — | instruction selection only (+ldrh,strh / -ldr,str); no call, branch, bound, or atomic delta |
| 329 | `fffffff00a7a2188` | `fffffff00a7e5884` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 186→186 | — | instruction selection only (+ldrh / -ldr); no call, branch, bound, or atomic delta |
| 330 | `fffffff00a7a25a8` | `fffffff00a7e5ca4` | _ptcselect | codegen | unknown | **eliminated** | Y/Y | 0.99 | B==fix | 86→86 | — | instruction selection only (+ldrh / -ldr); no call, branch, bound, or atomic delta |
| 331 | `fffffff00a7a2a88` | `fffffff00a7e6184` | — | codegen | unknown | **eliminated** | n/n | 0.97 | — | 420→420 | — | instruction selection only (+ldrh+8,strh+6 / -str+6,ldr+5,ldrb+3); no call, branch, bound, or atomic delta |
| 332 | `fffffff00a7a3fe0` | `fffffff00a7e7a80` | — | codegen | unknown | **eliminated** | n/n | 0.98 | — | 93→93 | — | instruction selection only (+ldrh,strh / -ldr,str); no call, branch, bound, or atomic delta |
| 333 | `fffffff00a7a4154` | `fffffff00a7e7bf4` | — | codegen | unknown | **eliminated** | n/n | 0.95 | — | 58→58 | — | instruction selection only (+ldrh+2,strh / -ldr+2,str); no call, branch, bound, or atomic delta |
| 334 | `fffffff00a7a423c` | `fffffff00a7e7cdc` | — | codegen | unknown | **eliminated** | n/n | 0.98 | — | 268→268 | — | instruction selection only (+ldrh+2,strh+2 / -ldr+2,str+2); no call, branch, bound, or atomic delta |
| 335 | `fffffff00a7a7e70` | `fffffff00a7eb94c` | _ubc_upl_commit_range | codegen | vfs | **eliminated** | n/n | 0.94 | A==fix | 35→33 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ubc_upl_commit_range`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 336 | `fffffff00a8066d4` | `fffffff00a84a2c8` | — | codegen | unknown | **eliminated** | n/n | 1.00 | — | 169→170 | — | instruction selection only (+str / --); no call, branch, bound, or atomic delta |
| 337 | `fffffff00a882de8` | `fffffff00a8c6dc4` | — | codegen | unknown | **eliminated** | n/n | 0.98 | — | 122→120 | — | instruction selection only (+- / -stp,ldp); no call, branch, bound, or atomic delta |
| 338 | `fffffff00a883824` | `fffffff00a8c77c0` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 79→81 | — | instruction selection only (+mov+2 / --); no call, branch, bound, or atomic delta |
| 339 | `fffffff00a90e4c4` | `fffffff00a9522b0` | __ZN8OSObject23SetDispatchQueue_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcP15IODispatchQueueE | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 82→83 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN8OSObject23SetDispatchQueue_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcP15IODispatchQueueE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 340 | `fffffff00a90e60c` | `fffffff00a9523fc` | __ZN8OSObject24CopyDispatchQueue_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcPP15IODispatchQueueE | codegen | iokit | **eliminated** | n/n | 0.90 | A==fix | 57→58 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN8OSObject24CopyDispatchQueue_InvokeE5IORPCP15OSMetaClassBasePFiS2_PKcPP15IODispatchQueueE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 341 | `fffffff00a90e6f0` | `fffffff00a9524e4` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 51→52 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 342 | `fffffff00a90e8e8` | `fffffff00a9526e0` | __ZN8OSAction9MetaClass8DispatchE5IORPC | codegen | unknown | **eliminated** | n/n | 0.96 | A==fix | 98→99 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN8OSAction9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 343 | `fffffff00a90ea70` | `fffffff00a95286c` | __ZN8OSAction25CreateWithTypeName_InvokeE5IORPCPFiP8OSObjectyymP8OSStringPPS_E | codegen | iokit | **eliminated** | n/n | 0.93 | A==fix | 93→94 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN8OSAction25CreateWithTypeName_InvokeE5IORPCPFiP8OSObjectyymP8OSStringPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 344 | `fffffff00a90f09c` | `fffffff00a952e9c` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 51→52 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 345 | `fffffff00a90f168` | `fffffff00a952f6c` | __ZN8OSAction13Create_InvokeE5IORPCPFiP8OSObjectyymPPS_E | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 72→73 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN8OSAction13Create_InvokeE5IORPCPFiP8OSObjectyymPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 346 | `fffffff00a9114ac` | `fffffff00a955598` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 347 | `fffffff00a9115c8` | `fffffff00a9556b8` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 348 | `fffffff00a9116e4` | `fffffff00a9557d8` | __ZN9IOService20ClientCrashed_InvokeE5IORPCP15OSMetaClassBasePFiS2_PS_yE | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 71→72 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService20ClientCrashed_InvokeE5IORPCP15OSMetaClassBasePFiS2_PS_yE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 349 | `fffffff00a911800` | `fffffff00a9558f8` | — | codegen | unknown | **eliminated** | n/n | 0.83 | — | 39→40 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 350 | `fffffff00a91189c` | `fffffff00a955998` | — | codegen | unknown | **eliminated** | n/n | 0.90 | — | 52→53 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 351 | `fffffff00a91196c` | `fffffff00a955a6c` | __ZN9IOService22RegisterService_InvokeE5IORPCP15OSMetaClassBasePFiS2_E | codegen | iokit | **eliminated** | n/n | 0.83 | A==fix | 38→39 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService22RegisterService_InvokeE5IORPCP15OSMetaClassBasePFiS2_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 352 | `fffffff00a911a04` | `fffffff00a955b08` | __ZN9IOService21CopyProperties_InvokeE5IORPCP15OSMetaClassBasePFiS2_PP12OSDictionaryE | codegen | iokit | **eliminated** | n/n | 0.87 | A==fix | 49→50 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN9IOService21CopyProperties_InvokeE5IORPCP15OSMetaClassBasePFiS2_PP12OSDictionaryE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 353 | `fffffff00a911d04` | `fffffff00a955d88` | — | codegen | unknown | **eliminated** | n/n | 0.84 | — | 40→41 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 354 | `fffffff00a911da4` | `fffffff00a955e2c` | — | codegen | unknown | **eliminated** | n/n | 0.79 | — | 40→41 | — | instruction selection only (+ldp+2,and+2,str,ldrb / -ldr+4,mov); no call, branch, bound, or atomic delta |
| 355 | `fffffff00a915208` | `fffffff00a9590d0` | __ZN20IOExtensiblePaniclog13Create_InvokeE5IORPCPFiP6OSDataP8OSStringjjPPS_E | codegen | iokit | **eliminated** | n/n | 0.93 | A==fix | 91→92 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN20IOExtensiblePaniclog13Create_InvokeE5IORPCPFiP6OSDataP8OSStringjjPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 356 | `fffffff00a9166e8` | `fffffff00a95a5d4` | — | codegen | unknown | **eliminated** | n/n | 0.95 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 357 | `fffffff00a917034` | `fffffff00a95af24` | — | codegen | unknown | **eliminated** | n/n | 0.95 | — | 69→70 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 358 | `fffffff00a917148` | `fffffff00a95b03c` | __ZN12IOUserClient30CopyClientMemoryForType_InvokeE5IORPCP15OSMetaClassBasePFiS2_yPyPP18IOMemoryDescriptorE | codegen | iokit | **eliminated** | n/n | 0.86 | A==fix | 47→48 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN12IOUserClient30CopyClientMemoryForType_InvokeE5IORPCP15OSMetaClassBasePFiS2_yPyPP18IOMemoryDescriptorE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 359 | `fffffff00a917230` | `fffffff00a95b128` | __ZN18IOMemoryDescriptor9_DispatchEPS_5IORPC | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 88→90 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN18IOMemoryDescriptor9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 360 | `fffffff00a917390` | `fffffff00a95b290` | — | codegen | unknown | **eliminated** | n/n | 0.83 | — | 39→40 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 361 | `fffffff00a91742c` | `fffffff00a95b330` | __ZN18IOMemoryDescriptor20CreateMapping_InvokeE5IORPCP15OSMetaClassBasePFiS2_yyyyyPP11IOMemoryMapE | codegen | iokit | **eliminated** | n/n | 0.87 | A==fix | 49→50 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN18IOMemoryDescriptor20CreateMapping_InvokeE5IORPCP15OSMetaClassBasePFiS2_yyyyyPP11IOMemoryMapE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 362 | `fffffff00a9174f0` | `fffffff00a95b3f8` | — | codegen | unknown | **eliminated** | n/n | 0.96 | — | 170→172 | — | instruction selection only (+ldp+4,and+2,str+2 / -ldr+6); no call, branch, bound, or atomic delta |
| 363 | `fffffff00a917b50` | `fffffff00a95ba6c` | — | codegen | unknown | **eliminated** | n/n | 0.84 | — | 40→41 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 364 | `fffffff00a917bf0` | `fffffff00a95bb10` | __ZN24IOBufferMemoryDescriptor9MetaClass8DispatchE5IORPC | codegen | iokit | **eliminated** | n/n | 0.93 | A==fix | 51→52 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN24IOBufferMemoryDescriptor9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 365 | `fffffff00a917cbc` | `fffffff00a95bbe0` | __ZN24IOBufferMemoryDescriptor13Create_InvokeE5IORPCPFiyyyPPS_E | codegen | iokit | **eliminated** | n/n | 0.86 | A==fix | 46→47 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN24IOBufferMemoryDescriptor13Create_InvokeE5IORPCPFiyyyPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 366 | `fffffff00a917e6c` | `fffffff00a95bd94` | — | codegen | unknown | **eliminated** | n/n | 0.95 | — | 75→76 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 367 | `fffffff00a917f98` | `fffffff00a95bec4` | — | codegen | unknown | **eliminated** | n/n | 0.83 | — | 39→40 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 368 | `fffffff00a918160` | `fffffff00a95c090` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 50→51 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 369 | `fffffff00a9187e0` | `fffffff00a95c714` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 50→51 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 370 | `fffffff00a9188a8` | `fffffff00a95c7e0` | — | codegen | unknown | **eliminated** | n/n | 0.84 | — | 40→41 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 371 | `fffffff00a918d48` | `fffffff00a95cc84` | — | codegen | unknown | **eliminated** | n/n | 0.84 | — | 40→41 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 372 | `fffffff00a918de8` | `fffffff00a95cd28` | __ZN16IODispatchSource30SetEnableWithCompletion_InvokeE5IORPCP15OSMetaClassBasePFiS2_bU13block_pointerFvvEE | codegen | iokit | **eliminated** | n/n | 0.85 | A==fix | 43→44 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN16IODispatchSource30SetEnableWithCompletion_InvokeE5IORPCP15OSMetaClassBasePFiS2_bU13block_pointerFvvEE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 373 | `fffffff00a918e94` | `fffffff00a95cdd8` | __ZN16IODispatchSource19CheckForWork_InvokeE5IORPCP15OSMetaClassBasePFiS2_S0_bE | codegen | iokit | **eliminated** | n/n | 0.90 | A==fix | 47→49 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN16IODispatchSource19CheckForWork_InvokeE5IORPCP15OSMetaClassBasePFiS2_S0_bE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 374 | `fffffff00a918f50` | `fffffff00a95ce9c` | __ZN15IODispatchQueue8DispatchE5IORPC | codegen | iokit | **eliminated** | n/n | 0.95 | A==fix | 64→65 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN15IODispatchQueue8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 375 | `fffffff00a91917c` | `fffffff00a95d0cc` | __ZN15IODispatchQueue9MetaClass8DispatchE5IORPC | codegen | iokit | **eliminated** | n/n | 0.94 | A==fix | 59→60 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN15IODispatchQueue9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 376 | `fffffff00a9196e4` | `fffffff00a95d638` | __ZN15IODispatchQueue14SetPort_InvokeE5IORPCP15OSMetaClassBasePFiS2_P8ipc_portE | codegen | mach-ipc | **eliminated** | n/n | 0.85 | A==fix | 43→44 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN15IODispatchQueue14SetPort_InvokeE5IORPCP15OSMetaClassBasePFiS2_P8ipc_portE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 377 | `fffffff00a919790` | `fffffff00a95d6e8` | __ZN15IODispatchQueue13Create_InvokeE5IORPCPFiPKcyyPPS_E | codegen | iokit | **eliminated** | n/n | 0.90 | A==fix | 56→57 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN15IODispatchQueue13Create_InvokeE5IORPCPFiPKcyyPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 378 | `fffffff00a919f1c` | `fffffff00a95de8c` | __ZN25IOInterruptDispatchSource9MetaClass8DispatchE5IORPC | codegen | iokit | **eliminated** | n/n | 0.96 | A==fix | 99→100 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IOInterruptDispatchSource9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 379 | `fffffff00a91a0a8` | `fffffff00a95e01c` | __ZN25IOInterruptDispatchSource13Create_InvokeE5IORPCPFiP9IOServicejP15IODispatchQueuePPS_E | codegen | iokit | **eliminated** | n/n | 0.94 | A==fix | 96→97 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IOInterruptDispatchSource13Create_InvokeE5IORPCPFiP9IOServicejP15IODispatchQueuePPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 380 | `fffffff00a91a6a4` | `fffffff00a95e61c` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 381 | `fffffff00a91a7c0` | `fffffff00a95e73c` | __ZN25IOInterruptDispatchSource24InterruptOccurred_InvokeE5IORPCP15OSMetaClassBasePFvS2_P8OSActionyyE | codegen | iokit | **eliminated** | n/n | 0.91 | A==fix | 61→62 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IOInterruptDispatchSource24InterruptOccurred_InvokeE5IORPCP15OSMetaClassBasePFvS2_P8OSActionyyE`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 382 | `fffffff00a91a8b4` | `fffffff00a95e834` | __ZN25IOInterruptDispatchSource24InterruptOccurred_InvokeE5IORPCP15OSMetaClassBasePFvS2_P8OSActionyyEPK11OSMetaClass | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 65→66 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IOInterruptDispatchSource24InterruptOccurred_InvokeE5IORPCP15OSMetaClassBasePFvS2_P8OSActionyyEPK11OSMetaClass`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 383 | `fffffff00a91b0dc` | `fffffff00a95f07c` | __ZN25IODataQueueDispatchSource9MetaClass8DispatchE5IORPC | codegen | iokit | **eliminated** | n/n | 0.95 | A==fix | 72→73 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IODataQueueDispatchSource9MetaClass8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 384 | `fffffff00a91b8e4` | `fffffff00a95f888` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 385 | `fffffff00a91ba00` | `fffffff00a95f9a8` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 71→72 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 386 | `fffffff00a91bb1c` | `fffffff00a95fac8` | — | codegen | unknown | **eliminated** | n/n | 0.85 | — | 43→44 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 387 | `fffffff00a91bbc8` | `fffffff00a95fb78` | — | codegen | unknown | **eliminated** | n/n | 0.85 | — | 43→44 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 388 | `fffffff00a91bc74` | `fffffff00a95fc28` | — | codegen | unknown | **eliminated** | n/n | 0.85 | — | 43→44 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 389 | `fffffff00a91bd20` | `fffffff00a95fcd8` | __ZN25IODataQueueDispatchSource13Create_InvokeE5IORPCPFiyP15IODispatchQueuePPS_E | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 71→72 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IODataQueueDispatchSource13Create_InvokeE5IORPCPFiyP15IODispatchQueuePPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 390 | `fffffff00a91c780` | `fffffff00a96073c` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 61→62 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 391 | `fffffff00a91c874` | `fffffff00a960834` | — | codegen | unknown | **eliminated** | n/n | 0.92 | — | 65→66 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 392 | `fffffff00a91c978` | `fffffff00a96093c` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 61→62 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 393 | `fffffff00a91ca6c` | `fffffff00a960a34` | — | codegen | unknown | **eliminated** | n/n | 0.92 | — | 65→66 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 394 | `fffffff00a91d080` | `fffffff00a96105c` | __ZN35IOServiceNotificationDispatchSource13Create_InvokeE5IORPCPFiP12OSDictionaryyP15IODispatchQueuePPS_E | codegen | iokit | **eliminated** | n/n | 0.93 | A==fix | 93→94 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN35IOServiceNotificationDispatchSource13Create_InvokeE5IORPCPFiP12OSDictionaryyP15IODispatchQueuePPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 395 | `fffffff00a91d8dc` | `fffffff00a9618bc` | __ZN35IOServiceNotificationDispatchSource27CopyNextNotification_InvokeE5IORPCP15OSMetaClassBasePFiS2_PyPP9IOServiceS3_E | codegen | iokit | **eliminated** | n/n | 0.86 | A==fix | 46→47 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN35IOServiceNotificationDispatchSource27CopyNextNotification_InvokeE5IORPCP15OSMetaClassBasePFiS2_PyPP9IOServiceS3_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 396 | `fffffff00a91de84` | `fffffff00a961e68` | — | codegen | unknown | **eliminated** | n/n | 0.91 | — | 61→62 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 397 | `fffffff00a91df78` | `fffffff00a961f60` | — | codegen | unknown | **eliminated** | n/n | 0.92 | — | 65→66 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 398 | `fffffff00a91e518` | `fffffff00a962514` | __ZN40IOServiceStateNotificationDispatchSource13Create_InvokeE5IORPCPFiP9IOServiceP7OSArrayP15IODispatchQueuePPS_E | codegen | iokit | **eliminated** | n/n | 0.95 | A==fix | 110→110 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN40IOServiceStateNotificationDispatchSource13Create_InvokeE5IORPCPFiP9IOServiceP7OSArrayP15IODispatchQueuePPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 399 | `fffffff00a91ee80` | `fffffff00a962e8c` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 92→93 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 400 | `fffffff00a91f8c0` | `fffffff00a9638e0` | — | codegen | unknown | **eliminated** | n/n | 0.93 | — | 92→93 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 401 | `fffffff00a920208` | `fffffff00a964240` | — | codegen | unknown | **eliminated** | n/n | 0.90 | — | 52→53 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 402 | `fffffff00a9202d8` | `fffffff00a964314` | — | codegen | unknown | **eliminated** | n/n | 0.90 | — | 52→53 | — | instruction selection only (+ldp+2,and,str / -ldr+3); no call, branch, bound, or atomic delta |
| 403 | `fffffff00a92041c` | `fffffff00a96445c` | __ZN12IOUserServer13Create_InvokeE5IORPCPFiPKcyyP8OSStringPPS_E | codegen | iokit | **eliminated** | n/n | 0.92 | A==fix | 79→80 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN12IOUserServer13Create_InvokeE5IORPCPFiPKcyyP8OSStringPPS_E`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 404 | `fffffff00a995b0c` | `fffffff00a9d9c00` | — | codegen | vm | **eliminated** | n/n | 1.00 | — | 639→641 | — | instruction selection only (+str+2,sbfiz / -stp); no call, branch, bound, or atomic delta |
| 405 | `fffffff00a9f94e8` | `fffffff00aa3d810` | __ZN40IOServiceStateNotificationDispatchSource11Create_ImplEP9IOServiceP7OSArrayP15IODispatchQueuePPS_ | codegen | iokit | **eliminated** | Y/Y | 0.99 | B==fix | 74→75 | — | instruction selection only (+mov / --); no call, branch, bound, or atomic delta |
| 406 | `fffffff00a9f97b4` | `fffffff00aa3dae0` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 170→171 | — | instruction selection only (+stp,mov / -str); no call, branch, bound, or atomic delta |
| 407 | `fffffff00a9fa2fc` | `fffffff00aa3e62c` | — | codegen | unknown | **eliminated** | n/n | 0.99 | — | 89→90 | — | instruction selection only (+mov / --); no call, branch, bound, or atomic delta |
| 408 | `fffffff00a4a0b64` | `fffffff00a4e1ecc` | _dlil_clat46 | lifetime | skywalk | **eliminated** | n/n | 0.51 | A==fix | 219→249 | refcount-dec | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_dlil_clat46`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 409 | `fffffff00a6d35f8` | `fffffff00a7169f8` | _route6_input | lifetime | network | **eliminated** | n/n | 0.87 | A==fix | 105→107 | bitflag/ambiguous | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_route6_input`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 410 | `fffffff00a6fa200` | `fffffff00a73d66c` | _fill_procworkqueue | lifetime | task/proc | **eliminated** | n/n | 0.56 | A==fix | 85→200 | bitflag/ambiguous,counter-add,refcount-dec,ticket-lock | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_fill_procworkqueue`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 411 | `fffffff00a7a38a0` | `fffffff00a7e6f9c` | _ptmx_kqops_process | lifetime | task/proc | **eliminated** | n/n | 0.66 | A==fix | 48→92 | ticket-lock | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ptmx_kqops_process`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 412 | `fffffff00a7a3ac8` | `fffffff00a7e7278` | _ptmx_kqops_touch | lifetime | tty | **eliminated** | n/n | 0.65 | A==fix | 52→96 | ticket-lock | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ptmx_kqops_touch`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 413 | `fffffff00a7a3b98` | `fffffff00a7e73f8` | _ptmx_kqops_event | lifetime | tty | **eliminated** | n/n | 0.33 | A==fix | 26→102 | ticket-lock | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ptmx_kqops_event`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 414 | `fffffff00a22ece0` | `fffffff00a26ee88` | _i_coal_jetsam_get_taskrole | unknown | unknown | **eliminated** | n/n | 0.08 | A==fix | 46→3 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_i_coal_jetsam_get_taskrole`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 415 | `fffffff00a22f19c` | `fffffff00a26f298` | _i_coal_jetsam_set_taskrole | unknown | task/proc | **eliminated** | n/n | 0.97 | A==fix | 124→131 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_i_coal_jetsam_set_taskrole`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 416 | `fffffff00a63e6e0` | `fffffff00a681464` | _flow_divert_ctloutput | unknown | skywalk | **eliminated** | n/n | 0.96 | A==fix | 102→110 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_flow_divert_ctloutput`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 417 | `fffffff00a68fc2c` | `fffffff00a6d2690` | _ip6_process_hopopts | unknown | task/proc | **eliminated** | n/n | 0.97 | A==fix | 181→177 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ip6_process_hopopts`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 418 | `fffffff00a6a6e50` | `fffffff00a6e9a74` | _sysctl_set_v6_compliance_profile | unknown | unknown | **eliminated** | n/n | 0.90 | A==fix | 41→46 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_sysctl_set_v6_compliance_profile`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 419 | `fffffff00a7a6fac` | `fffffff00a7eaa78` | _ubc_upl_abort_range | unknown | vfs | **eliminated** | n/n | 0.93 | A==fix | 23→20 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_ubc_upl_abort_range`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 420 | `fffffff00a7d5098` | `fffffff00a818bbc` | _unp_dispose | unknown | unix-socket | **eliminated** | n/n | 0.89 | A==fix | 67→77 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `_unp_dispose`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 421 | `fffffff00a917a5c` | `fffffff00a95b96c` | __ZN24IOBufferMemoryDescriptor8DispatchE5IORPC | unknown | iokit | **eliminated** | n/n | 0.96 | A==fix | 61→64 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN24IOBufferMemoryDescriptor8DispatchE5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 422 | `fffffff00a9199bc` | `fffffff00a95d918` | __ZN25IOInterruptDispatchSource9_DispatchEPS_5IORPC | unknown | iokit | **eliminated** | n/n | 0.94 | A==fix | 271→276 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IOInterruptDispatchSource9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 423 | `fffffff00a91a9e4` | `fffffff00a95e968` | __ZN25IODataQueueDispatchSource9_DispatchEPS_5IORPC | unknown | iokit | **eliminated** | n/n | 0.94 | A==fix | 373→380 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN25IODataQueueDispatchSource9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 424 | `fffffff00a91cb9c` | `fffffff00a960b68` | __ZN35IOServiceNotificationDispatchSource9_DispatchEPS_5IORPC | unknown | iokit | **eliminated** | n/n | 0.93 | A==fix | 211→215 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN35IOServiceNotificationDispatchSource9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 425 | `fffffff00a91e0a8` | `fffffff00a962094` | __ZN40IOServiceStateNotificationDispatchSource9_DispatchEPS_5IORPC | unknown | iokit | **eliminated** | n/n | 0.92 | A==fix | 182→186 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN40IOServiceStateNotificationDispatchSource9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
| 426 | `fffffff00a91fff8` | `fffffff00a96401c` | __ZN12IOUserServer9_DispatchEPS_5IORPC | unknown | iokit | **eliminated** | n/n | 0.93 | A==fix | 132→137 | — | the A-side mnemonic key equals the macOS 26.7.2 KDK function `__ZN12IOUserServer9_DispatchEPS_5IORPC`; the vulnerable build already carries the fixed implementation, so the listed change belongs to the B-side mispair, not to this function |
