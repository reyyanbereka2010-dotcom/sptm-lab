# kern-rw static evidence chain — audit (2026-11-16)

<!--
[INPUT]: depends on the pinned 24A446 and 24B119 kernelcaches, the kern-rw
        analysis tools, and the committed receipt artifacts.
[OUTPUT]: provides a reproducibility audit of the static kern-rw evidence
          chain and records any documentation-only discrepancies.
[POS]: host-only audit within the kern rw evidence module; it verifies prior
       findings without claiming a device primitive.
-->

Scope: the load-bearing static-analysis evidence chain behind the kern-rw track —
G1/G2 (`ipc_port_request` family), G5/G13/G14/G15/G15x/G16 (copy family), G9/G10
(DART/selector surfaces), the selmap + kctriage censuses, the
IOSurfaceAccelerator vcall/table audits, the openable-surface audits, the IOHID
caps-table sibling re-pin, the SPTM TLBI DT-knob inventory, and the M2S clamp'd
indexed stores. Every committed verdict artifact was re-derived this session by
re-running the tool against the actual kernelcaches and comparing the output to
the committed receipt; instruction-level claims were re-pinned from the images
via `lab/kc/dis_va.py`. Host-only; no device, no device claim.

Standing environment: `lab/kc/kernel-24A446.decompressed`
(sha256 `786677a1a0b889231…`) and `lab/kc/kernel-24B119.decompressed`
(sha256 `61b0a7e7511993be4…`), both symlinked to
`/path/to/sptm-resources/lab/kc/`; the flat 27.2 reference
`kernel.decompressed` for G9's cross-build claims. All re-run artifacts from
this audit were written under `$TMPDIR/krw_audit/` — nothing in `results/` was
modified.

## Reproduction matrix (observed, not assumed)

| # | Check | Committed artifact | Observed this session | Verdict |
|---|-------|--------------------|-----------------------|---------|
| R1 | Unit suites (10): `test_leak_classify`, `test_kc_offsets`, `test_kc_rebase`, `test_input_base_deref` (6/6), `test_tooling_fp_fn`, `test_parser_robustness`, `test_gen_svc_sweep`, `test_device_campaign` (22/22), `test_device_readiness`, `test_spby_pull` | repo | all pass | **MATCH** |
| R2 | G2 IPC scans — `ipc_port_request_table_scan.py`, `ipc_idx_consumers.py` on both KCs | `results/krw_probe_2026-11-10e/` | outputs byte-identical to committed | **MATCH** |
| R3 | G5 alloc-undersize, copyin — 420 sites, recall 49/420 (23 converge / 23 unknown / 3 no-size) | `results/g5_alloc_undersize_2026-11-15/run.txt` | rerun stdout byte-identical | **MATCH** |
| R4 | G13 alloc-undersize, copyout — 550 sites, recall 37/550 (32 unknown / 5 converge) | `results/copyout_undersize_2026-11-15/run.txt` | rerun stdout byte-identical | **MATCH** |
| R5 | G14 stack-leak (copyout-driven), 550 sites — 159 fully written by direct stores, 17 clean only via call-coverage, 147 call-receiving sites | `results/g14_stack_leak_2026-11-15/run.txt` | rerun stdout byte-identical, 0 candidate leaks | **MATCH** |
| R6 | G15 stack-copyin sweep — 420 per-site rows | `results/g15_stack_copyin_2026-11-16/run.json` | rerun JSON byte-identical (420 rows, 0 differing); digest counts all re-derive: dst-const 225 → concrete 199 + computed 26; dst-symbolic 187; undecidable 8 (sum 420) | **MATCH** |
| R7 | G15x local-extent (copyin const-dst) — 225 sites, 199 concrete, 189 resolvable, 108 narrower-than-frame; single false-positive VIOL at `0xa7983f0` (known) | `results/g15_local_extent_2026-11-16/run.txt` | rerun stdout byte-identical, same FP row | **MATCH** |
| R8 | G16 mem-write sweep — memcpy 1507 sites (dst-symbolic 1401 / const 92 / undecidable 14; const-len 9, 0 violations); memset(bzero) 777 sites (672/100/5; const-len 99, 0 violations) | `results/mem_write_sweep_2026-11-16/run.txt` | rerun stdout reproduces every emitted figure; counts reconcile (92=9+83; 100=99+1) | **MATCH** (text digest caveat → D5) |
| R9 | selmap census `--dispatchers` | `results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json` | rerun JSON identical (14 maps, per_kext identical) | **MATCH** |
| R10 | selmap vcall audit — all 12 metrics: maps 14, root_handlers 114, closure_functions 571, all_stores 2803, indirect_sites 512, indirect_resolved 72, indirect_unresolved 440, … | `results/selmap_vcall_24A446_2026-11-15/vcall_audit.json` | rerun JSON identical | **MATCH** |
| R11 | IOSurfaceAccelerator table audit — all_stores 2183, closure_n 464, 27 indexed stores, 12 roots | `results/kctriage_0x18_2026-11-15/accel_table_audit.json` | rerun JSON identical | **MATCH** |
| R12 | kctriage census — 183 tables / 1954 entries / 1589 unique handler fns / 68 kexts; strides {0x18, 0x28} | `results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18{,_validated}.json` | rerun JSON byte-identical to both committed files; figures reconcile with STATUS §342.3's "(183 tables, 1,589 handler functions, 68 kexts)" and the "183/183 stride-consistent" validation | **MATCH** |
| R13 | openable audit / idxstore | `results/kctriage_0x18_2026-11-15/openable_audit_0x18.json`, `openable_idxstore_0x18.json` | reproduce only at `--depth 8 --ctx 8` (see L2 below); JSON identical once those flags are used | **MATCH w/ flag** |
| R14 | IOHID caps-table sibling sweep (`lab/tmp_work/iohid_sibling_sweep2.py`, re-run verbatim) | scratch receipt `iohid_sibling_sweep2.out` + `results/iohid_caps_siblings_272_repinned_2026-11-16.md` | rerun byte-identical to the receipt: A 24A446 = 6 sites, all WRAP-ONLY (0 BOUND); B 24B119 = 6 sites — BOUND at exactly the fixed 112515 twins (`0x9a4475c`→`0x9a447c4`, `0x9a449d8`→`0x9a44a40`) and WRAP-ONLY at exactly the four documented siblings (`0x9a44190`, `0x9a44528`, `0x9a51b38`, `0x9a51f3c`). Classification and verdict unchanged | **MATCH** (doc address erratum → L1) |
| R15 | SPTM TLBI DT knob inventory (d49ap DeviceTree) | `results/sptm_tlbi_knob_dt_inventory_2026-11-16.md`, scratch `lab/tmp_work/dt_272/` | blob sizes match exactly (48,253 im4p payload / 243,828 decoded tree); all three knob strings (`verify-gmmu-tlbis-at-sync`, `gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`) → 0 matches; controls present (`chosen` ×2, `txm-secure-channel` ×3, `iommu-present` ×1, `iommu-parent` ×14, `dart-options` ×10 at 0x25); additionally `gmmu` appears nowhere in the full parsed tree JSON (stronger than the doc's own check) | **MATCH** |
| R16 | G9 instruction-level re-pin (flat 27.2 `kernel.decompressed`) — `0x993f830` disassembles as documented (`bti`/`pacibsp`; `ldrb w8,[x0,#0x1e0]`; `and #1`; `cmp w1,w8`); first 0x40 bytes byte-identical to 24A446 `_setActiveWithRetry` (`0x98fdd6c`, symbol-map-pinned); 0x260-byte TLBI/DSB/DMB/SYS/AT scan = 0 on **both** builds | `results/g9_dart_got_promotion_2026-11-16.md` | reproduced | **MATCH** (wording erratum → L3) |
| R17 | G2 instruction re-pins from 24A446: OOB sites `0xa214fe4` (ubfiz+ldr), `0xa214eac` (add x8,x8,w2 uxtw#4; ldr/orr; str), `0xa21475c` (csel-checked x10 dead; `str x9,[x12]` unchecked; `str w1,[x10,#8]`), `0xa215050` (`ldr x9,[x12]`, `str w11,[x12,#8]`, `str xzr,[x12]`, `csel x10,xzr,x12,hi` dead); grow-window `0xa204074` (`stp w26,wzr,[x0,#0x70]`), `0xa20408c` (unlock bl), `0xa204358` (convergence ldr/cmp/b.hs); B119 fixed side `b.hi` bounds at `0xa2550b0` / `0xa25517c` / `0xa254f40` | `results/verdict_ipc_port_request_24A446_2026-11-05.md`, `results/g2_ipc_grow_table_lock_verdict_2026-11-15.md` | all byte-exact via `dis_va.py` | **MATCH** |

## Claim→artifact chain

- All 30 anchor docs cited by the kern-rw verdicts exist.
- Both gate branches (`kern-read-open`, `kern-read-closed`) exist.
- All 28 STATUS § references in the chain resolve (headers use the `§` prefix).
- The census figures quoted in prose (183 tables / 68 kexts / 1,589 handler
  functions; 183/183 stride-consistent) reconcile exactly with the committed
  and re-run census artifacts.

## Findings and dispositions

No re-run contradicted any committed verdict — there are no P-class findings.
The L-class items below are documentation/reproducibility hygiene; none
changes a verdict.

| ID | Location | Severity | Finding | Disposition |
|----|----------|----------|---------|-------------|
| L1 | `results/iohid_caps_siblings_272_repinned_2026-11-16.md` §Result, A-side table | low | The A-side fn/site pairs are mis-transcribed: doc says `0x9a07504`→`0x9a076b4`, `0x9a14b00`→`0x9a14cf0`, `0x9a14ef8`→`0x9a1512c`; the receipt (and the verbatim rerun) say `0x9a07504`→`0x9a076b8`, `0x9a14aa0`→`0x9a14c68`, `0x9a14e98`→`0x9a1506c`. The twin fns `0x9a078ec`/`0x9a07b50` are cited at fn level and are correct. B-side table is byte-exact. Counts (6/6, 0 BOUND A; 2 BOUND + 4 WRAP-ONLY B) and the [E]→[O] verdict are unaffected — the receipt they were written from is correct; the addresses are stale (likely 24A435 recollections from the original duper-cves audit). | Documented here; correct the doc on next edit. Sites 0x9a07940/0x9a07ba4 (the twin sites) are additional A-side entries the doc never lists as sites. |
| L2 | `results/kctriage_0x18_2026-11-15/openable_*` + READMEs | medium (reproducibility) | `openable_audit_0x18.json` and `openable_idxstore_0x18.json` reproduce only with `--depth 8 --ctx 8`; the tools' defaults are depth 3 / ctx 6, and no committed doc states the flags used. A future default-flag rerun would look like a mismatch. | Documented here; add the flags to the artifacts' provenance notes on next edit of those docs. |
| L3 | `results/g9_dart_got_promotion_2026-11-16.md` | low (wording) | "byte-identical function body" overstates: only the first 0x40 bytes are identical between the flat 27.2 image and 24A446 (110 words differ past that). Also the flat-vs-fileset distinction matters: B119's **fileset** image does not contain the function at that VA (it sits at `0x993a7c0` there and differs). The load-bearing claims (the exact disassembly shape at `0x993f830`, the drain-negative scan = 0 on both builds) reproduce as written. | Documented here; tighten the wording on next edit. |
| L4 | `results/mem_write_sweep_2026-11-16/run.json` + tool | low (artifact) | Committed `run.json` is truncated (2 rows) while `run.txt` carries 1507+777 sites; `mem_write_sweep.py` writes its JSON to hardcoded `/tmp/sweep_{memcpy,bzero}.json` with no CLI flag, so artifact paths are not reproducible from the command line. | Documented here; the verdict-bearing counts live in `run.txt` and re-verify (R8). Consider adding `--json` on next edit. |
| L5 | `results/g15_stack_copyin_2026-11-16/run.txt`, `results/mem_write_sweep_2026-11-16/run.txt` | low (provenance) | These `run.txt` files are formatted digests, not the tools' verbatim stdout (the current tools emit Counter/summary lines; the digests carry aligned breakdown hierarchies). Every headline number re-derives from the rerun (R6/R8), and g15's digest is fully reconciled by the byte-identical JSON — but G16's "no comparison on the length chain" lines are not emitted by the current tool and `run.json` is truncated (L4), so those specific lines are not re-derivable from committed receipts. | Documented here; no verdict impact. |
| L6 | `lab/kc/*.decompressed` | info (provenance) | Both kernelcaches are symlinks into `/path/to/sptm-resources/lab/kc/` — an external store outside the repo. The in-repo evidence chain depends on that store; the sha256 prefixes pinned above (786677a1… / 61b0a7e7…) are the identity anchor. | Documented here. |

## IOHID sibling disposition (re-confirmed)

The 4/6 caps-table lookup sites remain count-unchecked (WRAP-ONLY) in 24B119;
the two 112515 twins are the only BOUND sites. Producer-side gating evidence
(`IOHIDDevice` open = `0xe00002e2` NotPermitted, `com.apple.developer.hid.virtual.device`
for `IOHIDUserDevice`) is unchanged: no uid-501-reachable producer is evidenced,
so this remains a latent read bug, not a reachable one. No KRW label — none
evidenced (read-only shape; no store).

## Verdict

Statically audited end-to-end: every kern-rw verdict artifact re-derived this
session matches its receipt — byte-identical where the tool output is committed
verbatim (G5, G13, G14, G15x, kctriage, IOHID receipt), value-equal elsewhere
(G15 JSON identity, G16 counts reconcile, census/vcall/accel/selmap JSON
identity), and byte-exact at every instruction-level re-pin. The claim→artifact
chain resolves. Six L-class documentation/reproducibility items are recorded
above; **none changes a verdict**. The kern-rw static evidence chain stands as
published.

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE` · uid 501 — unchanged. No device claim.

Receipts (audit scratch, untracked): `$TMPDIR/krw_audit/` — `g5/g13/g14/g15{,.json}/g15x/g16.txt`,
`selmap_d.json`, `vcall.json`, `accel.json`, `openable_d8.json`,
`idxstore_d8c8.json`, `kctriage_rerun{.json,.out}`, `iohid_sweep2_rerun.out`;
plus the DT knob checks against `lab/tmp_work/dt_272/`. This file is the
committed record; `kern rw/` is untracked by design (dirty count moves
681 → 682 until the operator chooses to commit it).
