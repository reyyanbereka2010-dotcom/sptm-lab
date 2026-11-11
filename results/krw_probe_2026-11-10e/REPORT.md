# PZ-style audit — request-table scanner family + 112507 A/B, and tooling fixes

Date: 2026-11-11 · Scope: read-only static analysis of `lab/kc` scanners against the
localized CVEs in this repo, plus an independent A/B of the vulnerable/patched kernels.
No device pressure, dereference, kernel write, or crash trigger was added this pass.

Reference methodology: Project Zero root-cause + patch-diff analysis, Apple Security
Research advisory/regression discipline, MITRE CWE (bounds/uninitialized classification),
OSS-Fuzz / OSS-Fuzz-Gen fuzz-target-and-oracle discipline. Per-function results only —
the corpus is tiny, so no detection "rates" are claimed.

---

## 1. What changed (confirmed evidence)

Two shipped-scanner defects were fixed in place; both are reproduced and pinned by tests.

### 1a. `ANYGUARD` dropped `tbz`/`tbnz` — **confirmed FN class** [CWE-0: tooling, not target]

`lab/kc/kext_delta_scan.py:38` matched only `b.*`/`brk`/`cbz`/`cbnz`. An added
single-bit test-and-branch guard (`tbz`/`tbnz`) — a real ANE-fix/flag-gate shape — was
therefore invisible in every candidate list, and in `blinded_scan`, `guard_store_scan`,
`crisp_fixes`, `guard_classify`, `kext_delta_3way`, which read this JSON.
Same omission in `lab/kc/ane_fix_diff.py` `GUARD`.

Quantified (one kext, `com.apple.driver.AppleH11ANEInterface`):

```text
added guards total=2698  tbz/tbnz=368      # 13.6% previously dropped
```

Fix: add `tbz|tbnz` to both regexes. Regression: `test_scanner_tooling.py`
(`ANYGUARD`/`GUARD` accept/reject).

### 1b. IPC scanner: `ubfiz`-only stride + bare-`movk` fingerprint — **confirmed FN + FP** [CWE-129 / CWE-125 shape]

`lab/kc/ipc_port_request_table_scan.py` recognized an index scale only via
`ubfiz Xd, Xn, #4, #0x20`. Equal-semantics scalings were missed:

| encoding | example site |
|---|---|
| `add Xd, Xn, Wm, uxtw #4` | Site-3 `..._sparm` `0xa214eac` |
| `add Xd, Xn, Xm, lsl #4`  | Site-1 read/type `0xa214fe4`, free/cancel, grow |

Separately, the "table" marker was a bare `movk #0xb9dc`, which is **not unique** to
request-table code: `0xa215638` (a kalloc-zone helper) carries it.

Fix: (a) widen the predicate to all three encodings; (b) gate candidates on the
unambiguous table-pointer writeback load `ldr xN,[xM,#0x68]!` + `movk #0xb9dc` + `autda`
(ported from `ipc_idx_consumers.py`). Result on 24A446: exactly the **10** request-table
functions; the three previously-missed sites present; the `0xa215638` FP gone.

### 1c. The corrected scanner itself had a liveness FN — **confirmed, found via the A/B**

My own corrected tool (`ipc_idx_consumers.py`) classified `0xa21482c` "walk/teardown"
because it tested *direct in-window dereference* of the scaled register. The A/B showed
B's relink classifies the same function (`0xa254844`) as a consumer: the scaled address is
consumed by a tag/bound use (`eor`/`cmp`/`csel`), not a load. The **5-vs-6 consumer count
difference was a register-liveness artifact, not a code delta.** Fix: treat the scaled
register as consumed when it appears as a *source* operand of any later in-window
instruction. After the fix, A and B both report **6** consumers.

---

## 2. A/B comparison of the documented vulnerable vs patched functions

Independent reproduction of `STATUS.md` §143 via `lab/kc/dump_action_diff.py` (instruction
listings in `ab_*.txt`). The request-table family is identical in shape across builds; the
fix localizes to the index-consumer sites.

| site (function) | A 24A446 | B 24B119 | A shape | B shape |
|---|---|---|---|---|
| Site-3 send/arm `..._sparm` | `0xa214eac` | `0xa254ed4` | `add x8,x8,w2,uxtw #4; ldr x9,[x8]; … str x9,[x8]` | `… add x8,x8,#0x10; cmp x8,x11; b.hi <bail>` |
| Site-1 read/type | `0xa214fe4` | `0xa255060` | unguarded `ubfiz x9,x2,#4,#0x20; ldr x8,[x8,x9]` | gated (`cmp`/`b.hi`) |
| Site-2 free/cancel (**112507**) | `0xa215050` | `0xa255120` | indexed read/store via `csel`, no branch-out | `b.hi` bail + `cbz` null-check |
| Site-4 alloc | `0xa21475c` | `0xa25475c` | `str x9,[x12]` writes raw base ptr | fully gated |
| free-list walk | `0xa21482c` | `0xa254844` | bound-checked in **both** (`add x13,x8,#0x10; cmp x13,x12; b.hi`) | same |
| grow | `0xa21493c` | `0xa254964` | 348 insns | 348 insns, byte-identical shape |

**Confirmed:** at Site-1/2/3/4 the patched build adds an explicit
`cmp <end>, <bound>` + `b.hi → brk` bound check (and, at Site-2, a `cbz` null-check) that
the vulnerable build reaches the indexed access without. This is the advisory's "improved
bounds checking". The walk at `0xa21482c` is bound-checked in *both* builds, so it is not
part of the delta.

---

## 3. Confirmed vs hypothesis

**Confirmed (static, reproducible):**
- The two tooling defects and their fixes (Section 1), pinned by `test_scanner_tooling.py`.
- The patched build adds a resident bounds check at each indexed request-table consumer
  (Section 2), i.e. the vulnerable build's indexed access is unchecked in A.

**Hypothesis — supported at the shape level only:**
- *H1: out-of-bounds index into `ipc_port.ip_requests` (CWE-129/CWE-125/CWE-787).* Supported
  by the patch shape (the fix is exactly a bounds check on `base + index*16`). The
  dereference and the store are unconditional in A per the decode.

**Hypothesis — NOT supported:**
- *H2: reachable to a kernel read/write primitive.* No reachable path supplies an
  out-of-range `ie_request`: every assignment is either a valid `ipc_port_request_alloc`
  index, `IE_REQ_NONE`, or a rescan snapshot; the table only grows, so an index valid at
  alloc time stays valid (§143.4). No independent evidence of reachability was produced.
  **Do not claim exploitability.**

---

## 4. False positives / false negatives (per-function accounting)

| scanner | before fix | after fix |
|---|---|---|
| `kext_delta_scan` | FN: every `tbz`/`tbnz`-only added guard (368/2698 in AppleH11ANEInterface) | recovered |
| `ipc_port_request_table_scan` | FN: `0xa21493c` (grow), `0xa214eac` (Site-3), `0xa214fe4` (Site-1 read) · FP: 8 no-fingerprint candidates incl. `0xa215638` | FN 0 (10/10 functions), FP 0 |
| `ipc_idx_consumers` | FN: `0xa21482c` (liveness) | FN 0 (6/6 consumers, A=B) |

---

## 5. Independent validation / regression

- `test_scanner_tooling.py` — 12 tests: guard regex accepts `tbz`/`tbnz` (all guard
  detectors); all three stride-16 encodings detected; bare-`movk` helper is not a fingerprint;
  removing the writeback load drops the fingerprint; a different PAC diversifier
  (`#0xd8`/`0xd6ef`) is not a fingerprint; a loaded-field bit-test and a call-return bit-test are
  classified `bit-gate`, not bounds.
- `test_ipc_idx_consumers.py` — 11 tests: 10 request-table functions; 6 consumers
  (`0xa21475c`, `0xa21482c`, `0xa21493c`, `0xa214eac`, `0xa214fe4`, `0xa215050`);
  `0xa215638` not a consumer; walk/teardown functions fingerprint-only.
- Full host suite (`test_*.py`, 11 files) + `py_compile` pass. Device unchanged and not
  re-run: uid 501, no kread/kwrite/uid0, no panic `.ips`.

---

## 6. tbz/tbnz candidate triage (added after the ANYGUARD fix)

The widened `ANYGUARD` recovered 1080 added `tbz`/`tbnz` guards across 516 core-kernel
candidates; 223 candidates carry at least one, and 108 have no added unsigned bound at all
(invisible before the fix). New tool `lab/kc/triage_bitguards.py` classifies each added bit-test
by the instruction that produces the tested register.

| class | count (of 223) | meaning |
|---|---|---|
| `bounds(+ub)` | 115 | also has an added `cmp`+`b.hi` unsigned bound — the KRW-relevant shape |
| `bit-gate` | 81 | single-bit test on a loaded struct field / call return — flag/state gate |
| `mixed/unknown` | 27 | producer not resolvable in a short backward window |

Of the 19 `tbz`/`tbnz`-only candidates (no unsigned bound), 5 are low-ratio alignment
artifacts and the 14 high-ratio ones are all `bit-gate`: e.g. `0xa392a7c` adds
`ldrb w8,[x24,#0x30]; tbz w8,#0`, `0xa5214cc` adds `bl; tbz w0,#0`, `0xa514c20` tests bit
`0x22` of a global flag word. **A bit-test alone is not a bounds fix**; the widening is a
correct recall fix, but it does not surface a new reachable bounds check.

Independent check that the request-table fingerprint is not under-matching: `0xa42b350`
carries `ldr x16,[x17,#0xd8]!` + `movk #0xd6ef` + `autda` — a *different* PAC-diversified
pointer — and is correctly rejected by the `#0x68` + `#0xb9dc` fingerprint.

---

## 7. Register-rename artifacts and write-shape triage

The ordered-normalized delta scanners fold immediates but **not** register renames, so a relink that
only reallocates registers (`mov x25,x4` → `mov x24,x2`) can surface as an "added guard". New tool
`lab/kc/regrename_audit.py` canonicalises registers (renumbered by first appearance, width-preserving,
vector views kept, `sp`/`wzr`/`xzr` untouched) in every operand position and re-diffs A/B:

| scope | candidates | pure-rename | real | unresolved |
|---|---|---|---|---|
| core kernel (`kds_kernel_fixed.json`) | 516 | 7 (1.4%) | 509 | 0 |
| all kexts (`kds_allkexts_fixed.json`) | 1128 | 25 (2.2%) | 1103 | 0 |

So the candidate lists are **not** rename-dominated; the added-guard signal is real. The first
`canon()` only renamed registers inside memory brackets and a synthetic self-test caught it; the
rewrite renames everywhere and the behaviour is pinned by regression tests (`test_scanner_tooling.py`,
now 17 tests).

Write-shape triage of the two `guard_store_scan` kernel candidates:

- `0xa7a4984 → 0xa7e8424` (ratio 0.793, `str x0,[x19,x8]`) — a **real** validate-then-store
  hardening: B adds `cbz x20` (null check) and `cmn w8,#1; b.eq` (negative check on a sign-extended
  loaded byte) before the store, and the store becomes `str x17,[x9]` with `x17=0`. But the flagged
  indexed store is byte-identical A/B with an *immediate* index (`mov w8,#I`) — a linked-list/array
  insert, **not** an added bound, not a KRW primitive.
- `0xa33f0c8 → 0xa37fd68` (ratio 0.646, ndiff 2237 ≫ nB) — a mis-paired large function; its "added
  guard" is `cbnz x21`, not a bound.

No app-reachable unguarded indexed store was found.

**Sampled "added bound + indexed store" class.** Of the 28 app-reachable-ish all-kext candidates that
carry both an added unsigned bound and a register-indexed store on the patched side, the three
highest-ratio ones are not the KRW shape:

- apfs `0x9ff25bc→0xa02e7e0` `str x9,[x10,x26,lsl #3]` — the added `cmn w9,#0xc; b.lo` tests `w9`
  (a stack-frame value), **not** the store index `x26`; it does not dominate the store.
- AGXG14P `0x817b604→0x8187838` `str x9,[x24,x8]` — index `lsr x8,x23,#3; and x8,x8,#0x18`,
  masked to four aligned slots; no out-of-range.
- AppleH11ANEInterface `0x89c6404→0x8a038a4` `str xzr,[x9,x10,lsl #3]` — an array-zeroing loop
  indexed by `x10` running `0..count`, bounded by a count/base pair in the same struct.

Pattern: the added bound constrains a *different* variable, or the index is mask/loop-bounded. This
is a sample of 28, not exhaustive; reachability to an unprivileged user client is unproven for all of
them (ANE/AGX/apfs clients are privileged/entitled in the shipping configuration).

---

## 8. Unresolved questions (recorded, not assumed)

1. **Index producer.** No app-reachable path yielding `type != NONE` with a request-slot
   link (`ie_next` aliasing `ie_request` at `+0xc`) was found (§143.4). The rescan path is
   the plausible corruptor but its write ordering excludes a live entry.
2. **Reachability of A's access.** Whether any *reachable* caller can present an index
   beyond the live table is unproven; the fix being a resident check is consistent with a
   hardening-only change as much as with a live primitive.
3. **`0xa21482c` walk.** It indexes by a loaded `ipr_next` (`*(base+8)`) rather than by
   `entry->ie_request`; whether a corrupt `ipr_next` is reachable is not established.
4. **B-only consumer** resolved: it is a liveness artifact (Section 1c), not a new path.

## References
- `STATUS.md` §143 (request-table characterization), §286–§291.
- `results/scanner_eval_2026-11-10/` (prior corpus-based scoring).
- `lab/kc/ipc_idx_consumers.py`, `lab/kc/ipc_port_request_table_scan.py`,
  `lab/kc/kext_delta_scan.py`, `lab/kc/ane_fix_diff.py`, `lab/kc/dump_action_diff.py`.
- Kernels: `lab/kc/kernel-24A446.decompressed` (A), `lab/kc/kernel-24B119.decompressed` (B).
