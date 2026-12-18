# Lifetime / refcount delta A446→B156 — triage of the `kext_lifetime_scan` output

<!--
[INPUT]: the completed kext_lifetime_scan run A=24A446 (27.0.1) -> B=24B156
         (27.2.1) for iPhone17,5, written to
         `$TMPDIR/opencode/lifetime_a446_b156.json` (2207 candidate rows, 220
         carrying an added atomic/ordering op). The two on-disk T8140 images
         `lab/kc/27.0.1/24A446__iPhone17,5/...` and
         `lab/kc/27.2.1/24B156__iPhone17,5/...`, and `lab/kc/va_disasm.py`.
[OUTPUT]: a rule-based triage that separates detector false positives
          (register/operand churn) from genuine new-atomic deltas, and an
          instruction-level verdict for the three high-ratio core-kernel
          survivors. Net: no app-reachable added-refcount UAF/OOB on the target.
[POS]: closes the A446→B156 lifetime axis that the 2026-12-14 session left as the
       pending next step. Complements the guard/bound axis
       (`wave2_guard_delta_24A446_2026-12-04.md`) and the B156→C50* axis
       (`sbx_mcm_27.3beta_kext_identity_2026-12-14.md`). It claims no primitive.
-->

Date: 2026-12-14
Target: iPhone17,5 (t8140), A = 27.0.1 / `24A446` (the device), B = 27.2.1 / `24B156`.
Direction: B > A, so any lifetime fix present only in B is a live lifetime defect on A.

## 1. What the detector reports, and why most of it is noise

`kext_lifetime_scan.py` flags a paired function when B adds an atomic/refcount
op (`ldadd*`, `cas*`, `swp*`, `ld[ax]r`, `st[lx]r`), a byte/half state store, or
an `stlr`. It reports 2207 rows; **220** carry an `added_atom`. The flag is
operand-string based, so a register rename of the *same* atomic counts as "added".

Re-running each row through `va_disasm` and asking a sharper question — *is the
atom's mnemonic genuinely absent from A's body?* — splits the 220:

```
rows: 220   NEW-atomic-mnemonic: 92   mnemonic-identical (operand churn): 128
```

**58% of the "added atom" rows are register/operand churn**, not a new atomic op.
Example (the highest-ratio row the raw detector surfaced):

```
A 0xfffffff00acbe454  casa w9, w11, [x10]
A 0xfffffff00acbe87c  casa w8, w10,  [x9]
A 0xfffffff00acbe990  casa w8, w22,  [x9]     <-- detector "A"
B 0xfffffff00ad043e0  casa w8, w25,  [x9]     <-- detector "added ldadd/casa"
```
`w22`→`w25` is a register allocation; the function is otherwise 97.7% identical
and there is no lifetime change. This row was the detector's #1 core-kernel hit.

## 2. Of the 92 "new-mnemonic" rows, most are low-ratio (false) pairs

The scan aligns functions by similarity, so a low `ratio` means the pair may be
two different functions. Filtering to `ratio >= 0.80` (a genuine same-function
delta) leaves **three** core-kernel rows and **zero** app-openable-kext rows:

```
com.apple.kernel  A 0xfffffff00ad5242c -> B 0xfffffff00ad994f4  nA195 nB208 r0.898  +ldadd x8,x8,[x0]
com.apple.kernel  A 0xfffffff00b0a5cd0 -> B 0xfffffff00b0ef4d8  nA99  nB122 r0.887  +casa x8,x9,[x21] / +casl w2,wzr,[x21]
com.apple.kernel  A 0xfffffff00b3b4f38 -> B 0xfffffff00b3ff9e0  nA78  nB95  r0.844  +ldaddl w9,w9,[x8]
```

Every app-openable kext row is either a large refactor (ratio < 0.7, huge
`n_adds`, e.g. AGXG17P `0x8483364` r0.696, ANE `0x8c2f1c0` r0.051) or a thin
false pair where B is *shorter* (`nA3→nB4`, `nA47→nB4` IOGPUFamily) — i.e. the
pair is two different functions. **No app-openable kext adds a clean refcount.**

## 3. The three core-kernel survivors — instruction-level verdicts

All three are `com.apple.kernel` (stripped: `nsyms=0`; KDK name transfer covers
only `<= 0xaa84f90`, so `0xac0..0xb4` is unnamed). Each was disassembled on both
sides and compared.

### C3.1  `0xb3b4f38` → `0xb3ff9e0` — **refcount leak fix**, not UAF/OOB
Same destructor of object `x19`. A tears down `+0x28`,`+0x20`,`+0x38`, then:

```
A35  0xfffffff00b3b4fc4  stp xzr, xzr, [x19, #0x10]     ; zero +0x10 and +0x18, NO release
```

B replaces that single `stp` with a real, balanced release of both fields:

```
B35-38 ldr x0,[x19,#0x18]; cbz; bl 0xacf53a4; str xzr,[x19,#0x18]      ; release +0x18
B39-48 ldr x0,[x19,#0x10]; cbz; add x8,x0,#0x10; mov w9,#-1;
        ldaddl w9,w9,[x8]                                               ; atomic decrement
        cbz w9,<0xb4800ec underflow>; subs w1,w9,#1; b.eq <last-ref>; bl 0xac6f25c
        str xzr,[x19,#0x10]
```

A drops the two owned references without decrementing → **reference leak**
(objects never freed). B fixes the leak. A leak is a resource-exhaustion/DoS
class, **not** a use-after-free or OOB; it does not meet the objective.

### C3.2  `0xb0a5cd0` → `0xb0ef4d8` — **already-recorded `_workq_exit` UAF**, not new
B adds `casa x8,x9,[x21]` acquire / `casl w2,wzr,[x21]` release where `x21 = x0+0x58`,
wrapping the `swp xzr,x19,[x0+0x638]` that A performs with no lock at all:

```
A7  swp xzr, x19, [x8]        ; x8 = x0+0x638, lock-free clear of p_wqptr
B9  add x21, x0, #0x58
B10 casa x8, x9, [x21]        ; owner-slot acquire (thread id at tpidr_el1+0x4f0)
B13 swp xzr, x19, [x8]        ; now under the owner slot
B17 casl w2, wzr, [x21]       ; ownership-checked release
```

This is the **already-held** `_workq_exit` workqueue UAF (CVE-2026-112474
family), recorded as `BUG_INVENTORY_2026-11-27.md` §B row 2
(`_fill_procworkqueue`) and re-localized on T8140 in
`results/kernel_ownerslot_race_fix_16e_2026-12-13.md` (same A/B VAs
`0xb0a5cd0` → `0xb0ef4d8`). The lifetime scan re-finds it; it is not a new bug
and not a primitive.

### C3.3  `0xad5242c` → `0xad994f4` — **new one-time-init tail block**
B appends a ~27-insn tail A lacks entirely: `ldr x0,[global+0x838]; mov w8,#0x10000;
ldadd x8,x8,[x0]; cbnz x8,<ret>; ldrh w8,[x0,#0x12]; cbz; tailcall 0xad379b4`.
A ends earlier with `str x8,[x9,#0x178]; str w8,[x9,#0x7a0]; retab`. B added
functionality (a lazily-gated tail call); A does not do the increment
non-atomically — it does not do it at all. Not a race fix.

## 4. Verdict

- **No app-reachable kext adds a clean refcount in B.** The app-openable subset
  is large refactors or false pairs.
- **The three high-ratio core-kernel deltas are:** a leak fix (C3.1), the
  already-held `_workq_exit` UAF (C3.2, row 2), and a new lazily-gated
  tail block (C3.3). None is a **new** UAF/OOB and none is app-reachable, and
  all three are unnamed (stripped core kernel, beyond the KDK name range).
- Lifetime axis A446→B156: **negative** for a new kernel UAF/OOB primitive.

This is consistent with the standing lab verdict (`kread/kwrite = NONE`,
`target proof: CLOSED`) and with the earlier wave-2 finding that the A446→B156
`com.apple.kernel` delta is un-advisored hardening.

## 5. Reproduce

```sh
# the scan (wired via _run_lifetime.py; kext_lifetime_scan reads kext_delta_scan globals)
~/pwnenv/bin/python lab/kc/_run_lifetime.py "$TMPDIR/opencode/lifetime_a446_b156.json" \
  lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5

# the triage (mnemonic-absent split)
~/pwnenv/bin/python /tmp/triage3.py        # 220 rows -> 92 new-mnemonic / 128 churn

# instruction-level verdicts
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 0xfffffff00b3b4f38 78 --expect t8140
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5 0xfffffff00b3ff9e0 95 --expect t8140
```
