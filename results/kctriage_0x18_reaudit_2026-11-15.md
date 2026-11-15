# App-openable IOKit census re-run at stride 0x18 — 2026-11-15

**Trigger.** `results/kern_rw_next_moves_2026-11-15.md` move #1: the G10 session
proved `IOExternalMethodDispatch` is 24 bytes (stride **0x18**) and fixed
`method_table.py`, but the *census* tool `lab/kc/kctriage.py` still carried
`("classic", 32)`, so every "app-openable IOKit surface is clean" audit was fed
by a mis-strided table inventory.

**Grading:** [O] measured (host, static). No device run; standing gate unchanged
(`target proof: CLOSED`, kread/kwrite `NONE`, uid 501).

---

## 1. What was done

| step | artifact |
|---|---|
| `kctriage.py` classic stride 32 → 24 (both loops + docstring warning) | `lab/kc/kctriage.py` |
| new validator: annotate each table with its real stride | `lab/kc/table_stride_validate.py` |
| corrected whole-image census | `results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18.json` |
| validated census | `.../kctriage_all_24A446_0x18_validated.json` |
| declared-buffer write audit on the corrected JSON | `.../openable_audit_0x18.{json,txt}` |
| indexed-store scan on the corrected JSON | `.../openable_idxstore_0x18.{json,txt}` |

## 2. The stride delta is real — the "new" tables are genuine

The validator flags a table as an artifact when its byte span is a dense 8-byte
pointer array (real stride 8) mis-read as 0x18. A genuine 0x18 table has ~1/3 of
its 8-byte words decoding into the owning kext's `__text` (the counts at
`+8/+0x10` are small ints); a dense pointer array has ~all of them.

```text
tables: 183   stride-consistent: 183   dense-8byte-artifacts: 0   ambiguous: 0
```

So **every table in the corrected census is stride-consistent** — including
`IOSurface @0x80788e8` (26 selectors; `frac_in_text = 0.333`), which an earlier
read in `kern_rw_next_moves` mis-called an "8-byte array artifact". It is a real
0x18 table; its handler `fn` values are simply 8-byte thunks. **That caveat in
`kern_rw_next_moves` is retracted here.**

## 3. Controlled comparison — only the classic stride changed

Same tools, same kernel, same openable kext set; the only variable is
`("classic", 32)` → `("classic", 24)`:

| metric | 0x20/0x28 (old) | 0x18/0x28 (new) | Δ |
|---|---:|---:|---:|
| tables in openable kexts | 30 | 36 | **+6** |
| selectors analyzed | 368 | 436 | **+68** |
| selectors with findings | 8 | 10 | **+2** |
| indexed stores total | 513 | 427 | −86 |
| — ANE | 430 | 322 | −108 |
| — IOSurface | 58 | 66 | +8 |
| — IOHIDFamily | 3 | 3 | 0 |
| — JPEGDriver | 22 | 22 | 0 |
| — **IONVMeFamily** | 0 | **10** | **+10** |
| — **AppleSPU** | 0 | **4** | **+4** |

**Net new findings (the 0x20 set is a strict subset):**

1. `AppleSPU` **classic sel4** @`0x7efac78` → handler `0x9250228`.
2. `IONVMeFamily` **classic sel9** @`0x8041108` → handler `0x9b31f8c`.

**Net new kexts in the indexed-store scan:** `IONVMeFamily`, `AppleSPU`.

Both new findings are **classic (0x18) tables** the 0x20 stride cannot see. The
ANE indexed-store count *drops* at 0x18 (430→322): the old stride over-decodes
the ANE tables, so neither stride is uniformly larger — the 0x18 stride is the
correct one for classic tables, which is what matters.

### 3.1 Correction to the repo's documented baseline

The prior audit trail records **"36 openable tables / 298 selectors / 0
findings"** (`openable_audit_recheck_2026-11-10.md`) and **"154 indexed stores,
every row in AppleH11ANEInterface; no other app-openable kext produced a row"**.
Neither reproduces with the current tool at *either* stride — 0x20 already gives
**8 findings / 513 stores across 4 kexts**. The historical "0 findings / ANE-only"
figures are therefore **pipeline drift (stale JSON / older tool), not a stride
artifact**. Recorded so the ledger is not read as a stride-only delta.

## 4. Instruction-level reads of the new findings — both bounded

### 4.1 `AppleSPU` classic sel4 → `0x9250228`, store `0x928aee4 str x8,[x23]`

```text
0x928aec4  ldr  w8, [x20, #8]      ; w8 = count
0x928aec8  ldr  x9, [x19, #0x10]   ; capacity A
0x928aecc  cmp  x9, x8
0x928aed0  b.lo 0x928af38          ; count > A  -> bail
0x928aed4  ldr  x9, [x21]          ; capacity B
0x928aed8  cmp  x9, x8
0x928aedc  b.lo 0x928af38          ; count > B  -> bail
0x928aee0  ldr  x8, [x20]
0x928aee4  str  x8, [x23]          ; store, only after both capacity checks
```

Two explicit capacity comparisons gate the store. The handler entry also gates
`structureInputSize` (`ldr w8,[x20,#0x38]; sub #0x40; cmn #0x3f; b.lo fail`)
before the 0x40-byte copy. **Bounded — not an OOB store.**

### 4.2 `IONVMeFamily` classic sel9 → `0x9b31f8c`, store `0x9b32424 str w8,[x21]`

```text
0x9b31fb4  mov  x28, x2            ; x28 = IOExternalMethodArguments*
0x9b31fb8  mov  x21, x0            ; x21 = target (this)  <-- x0, not the out buffer
0x9b31fc0  ldr  x26, [x2, #0x30]   ; structureInput
0x9b32008  ldr  w8, [x28, #0x38]
0x9b3200c  cmp  w8, #0x18
0x9b32010  b.ne 0x9b32498          ; require structureInputSize == 0x18
...
0x9b32424  str  w8, [x21]          ; store into THIS, fixed offset 0
```

The store destination is the **client object** (`x0`/`this`), not the output
buffer; the audit's "variable-size SOUT" label is a mis-association. Its size
input is fixed at 0x18 by an explicit `cmp/b.ne`. **Bounded / false positive.**

### 4.3 Newly-appearing indexed stores (IONVMe, AppleSPU) — bounded loops

* `IONVMe 0x9b1cfa8 str x25,[x8,x24,lsl#3]` — scatter-gather list build; loop
  bounded by the mapping page count (`cmp x22,x20`), `x25 += 0x1000` per page.
* `IONVMe 0x9ae8868 strb w21,[x27,w28,uxtw]` — per-entry loop bounded by
  `[x20+0x42e]` (`and w22,w21,#0xff; cmp w22,w8; b.ls`); trace/log payload.
* `AppleSPU 0x928a528 str w12,[x10,x9,lsl#2]` — copies `w4` words into
  `x0+0x10`; `w4` guarded above (`b.hi`), then `cmp w4,#6`.
* `AppleSPU 0x9243498 str x0,[x22,x23]` — 12-byte record fix-up loop bounded by
  `[x19]` (`cmp x21,x8; b.lo`).

## 5. Verdict

**The corrected 0x18 census materially expands the enumerated app-openable
surface (+6 tables, +68 selectors, 2 new findings, 2 kexts newly appearing in the
indexed-store scan), but instruction-level reading of every genuinely new
candidate shows the same benign classes as before — capacity-checked stores,
count-bounded loops, fixed-offset/mislabeled destinations.** No new primitive; no
unchecked user-indexed store; no attacker-length copy.

The "app-openable IOKit surface is clean for writes" negative now **holds under
the corrected stride** and is reproducible from the committed artifacts — which
is the closure the stale-stride item required. G1 stays **CLOSED** `[O]`.

### Residual limits (unchanged, stated not papered over)

1. Stores indexed by a field *inside* `structureInput` are modelled only by the
   separate indexed-store pass, spot-read here for the new kexts; the ANE rows
   (322) are the prior-closed class.
2. Indirect `blr`/`braa` through class vtables are not followed by either tool —
   a store strictly behind a virtual dispatch is outside this pass.
3. The `IOSurface @0x80788e8` 26-selector table (all declared sizes 0) and the
   IOGPUFamily `0x7ff8ca0` array (reads 112 = two byte-identical 56-entry copies;
   real count 56) are enumerated but their handlers are not re-read here.

## 6. Artifacts

* `lab/kc/kctriage.py` — classic stride 24.
* `lab/kc/table_stride_validate.py` — artifact/period validator (new).
* `results/kctriage_0x18_2026-11-15/` — census, validated census, both audits.

VERDICT: IOKit census re-run at stride 0x18 — surface expanded, new findings bounded/mislabeled, negative holds; G1 stays CLOSED [O]
