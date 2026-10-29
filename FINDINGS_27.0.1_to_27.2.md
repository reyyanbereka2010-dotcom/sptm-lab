# SPTM diff — 27.0.1 → 27.2 (what changed)

Fresh diff of the two decrypted SPTM Mach-O images. No disassembler was
installed, so this report is built from **string** and **Mach-O structural**
evidence only. Those are *locator* facts: they show which code was added and
what it talks about, but they do **not** prove instruction-level control flow
or a happens-before ordering. Claims below are labeled accordingly.

## Inputs (verified)

| Label | File | SHA-256 | Build tag (embedded) |
|---|---|---|---|
| OLD | `sptm_27.0.1.bin` (1,196,064 B) | `92f1f932…196e8` | `SPTM-820.0.22` built `2026-08-08` |
| NEW | `sptm_27.2.bin` (1,212,448 B) | `6286607c…40359` | `SPTM-820.40.23` built `2026-09-27` |

The version jumps **820.0.22 → 820.40.23** — a `.40` train bump, i.e. a real
feature/security update, not a dot-release rebuild.

## Structural delta (observed)

Only one segment changed size. Everything else is byte-identical in size and
merely shifted down by the same amount.

| Segment | OLD vmsize | NEW vmsize | Δ |
|---|---|---|---|
| `__TEXT_EXEC` (code) | `0x60000` | `0x64000` | **+0x4000 (+16 KB)** |
| all others | — | — | unchanged |

So **100% of the growth is new executable code** (~16 KB). No data-only change.

## The headline: DART/GMMU page-retype race hardening (inferred)

The new strings cluster tightly around one theme — serializing and verifying
IOMMU/DART page-table transitions. This lines up with the TOCTOU-in-page-retype
hypothesis already in the lab, and the binary now *names* the mechanisms.

**1. A race is now explicitly detected/blocked**
- `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` — new named violation (old=0, new=1).
  A T8110 DART "ungang / GAPF" race is now a first-class abort condition.

**2. Outstanding IOMMU read-reference counting (new invariant)**
- Panic format string gained a field:
  - OLD: `… page_flags(%u), read_refcnt(%d)`
  - NEW: `… page_flags(%u), read_refcnt(%d) iommu_read_refcnt(%u)`
- New assertion: `iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p`
  (`iommu_read_refcnt` old=0 → new=2). The code now tracks DMA/IOMMU read
  references against a frame-table entry and refuses to proceed if the IOMMU
  ref count exceeds the page's read refcount — i.e. a page can't be retyped
  while outstanding DMA read references exist.

**3. GMMU TLBI (invalidation) verification at sync — "did the drain complete?"**
- New config/DT properties: `verify-gmmu-tlbis-at-sync`,
  `gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`.
- New error paths: `Failed to verify TLBI`,
  `The GMMU TLBI verification register should be 8B-aligned`,
  `gmmu-tlbi-verification-bit (%llu) is unset or out of range [0, 63]`,
  `verify-gmmu-tlbis-at-sync is enabled but gmmu-tlbi-verification-reg is not set`.
- New routine name: `uat_sync_outer_tlb_sapt_flush`.
  (`tlbi-verification` old=0 → new=4.) The monitor can now *verify* that a TLB
  invalidation actually landed before treating the flush/drain as complete.

**4. New mutual-exclusion lock around UAT (page-table) transitions**
- `uat_dekker_gate_lock`, `uat_dekkerlock_lock` (Dekker's algorithm = mutual
  exclusion), with timeout diagnostics:
  `UAT Dekker gate acquisition timed out after %llu ns (spun for %llu cycles)`
  and `… Dekker lock acquisition timed out …`. (`dekker` old=0 → new=2.)
  A serialization primitive now guards the transition the race targeted.

**5. Dangerous config combo now rejected**
- `dart %p (%s:%u): relaxed_rw_protections and allow_pte_remap are not
  supported together` (both tokens old=0 → new=1). A PTE-remap + relaxed-RW
  configuration — exactly the kind that widens a retype window — is now refused.

Together (1)–(5) are the serialize-transition + count-outstanding-refs +
verify-drain-completed shape of a race fix. **Caveat:** this is inferred from
strings; proving the ordering needs disassembly of the new `__TEXT_EXEC` code.

## Secondary changes (observed strings, separate from the above)

- **Hibernation hardening:** `VIOLATION_NVME_ILLEGAL_HIBERNATION_QUEUE_LATCH`,
  `enforce_no_hib_latch`, and a new bound
  `hib_header_copy->handoffPageCount < HIB_HANDOFF_PAGECOUNT_LIMIT`.
- **Internal-guest / device gating:** `sptm_allow_vm_isa_internal_guests`,
  `sptm_is_iuou_or_iuos_device`, `internal-use-only-unit`.
- **Versioned magic tag bumped:** `0x4B1D000000000002ULL` → `0x4B1D000000000003ULL`
  (`0x4B1D` = "KID").

## Instruction-level confirmation (Ghidra 12.1.4 decompiler)

Both images were imported into Ghidra headless (arm64e, image base
`0xfffffff027004000`) and the functions referencing the key strings were
decompiled. Function names are auto-generated (`FUN_<addr>`); roles are inferred
from the assertion/panic strings each function embeds. Addresses are
`sptm_27.2.bin` unless noted.

### A. Retype refcount invariant — `FUN_0270dd084` (NEW) vs `FUN_0270dc7b0` (OLD)

This is the FTE (frame-table-entry) retype/type-change eligibility check. The
new version adds, *before* the final state write `*(fte+4) &= 0xfc`:

```c
uVar4 = *(uint *)(fte + 8);                       // read_refcnt
if ((int)uVar4 < (int)(uint)*(byte *)(fte + 5))   // vs NEW field at +5
    panic("iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p");
uVar1 = *(byte *)(fte + 4) & 0xfe;
if (uVar4 != *(byte *)(fte + 5))                  // outstanding IOMMU refs?
    uVar1 = *(byte *)(fte + 4);                   // -> stricter flag handling
... page_flags / write_exec_refcnt checks ...
*(byte *)(fte + 4) &= 0xfc;                        // publish new state (last)
```

The **old** function (`FUN_0270dc7b0`) never reads `fte+5` and has no
`iommu_read_refcnt` comparison — it only tested `*(int*)(fte+8) == 0`. So 27.2:
1. adds a distinct **`iommu_read_refcnt` field (byte at FTE +5)**;
2. enforces `iommu_read_refcnt ≤ read_refcnt` (non-returning panic if violated);
3. makes the page-flag/type decision conditional on
   `iommu_read_refcnt == read_refcnt` (i.e. on whether DMA/IOMMU read refs are
   still outstanding) — **all before the FTE state is mutated.** This is the
   "don't change a page's type while outstanding IOMMU references exist" gate.

### B. Serialize + verify-drain — `FUN_0270abc74` (UAT flush/sync, NEW)

Observed control-flow order inside the flush path:

1. mask interrupts (`daif |= 0x1c0`);
2. **acquire UAT Dekker gate** — spin w/ timeout → panic
   `UAT Dekker gate acquisition timed out …`;
3. **acquire UAT Dekker lock** — spin w/ timeout → panic
   `UAT Dekker lock acquisition timed out …` (classic two-stage Dekker mutual
   exclusion);
4. **verify TLBI** — tests a bit in the TLBI-verification register; if the
   invalidation did not take effect → panic `Failed to verify TLBI`;
5. clear gate / restore interrupts.

So the transition is now serialized by a lock **and** the TLB invalidation is
explicitly verified before proceeding. The verification register/bit come from
new config parsed in `FUN_0270afb68` (`verify-gmmu-tlbis-at-sync`,
`gmmu-tlbi-verification-reg`, `gmmu-tlbi-verification-bit`). None of the Dekker
or TLBI-verify strings exist in the old image.

### C. Config guard — `FUN_0270cc310` (`t8110dart_bootstrap_gapf_instance_properties`, NEW)

```c
if ((relaxed_rw_protections & 1) && (allow_pte_remap & 1))
    panic("… relaxed_rw_protections and allow_pte_remap are not supported together");
```

The guard string is present 1× in 27.2 and **0× in 27.0.1** — a net-new refusal
of a PTE-remap + relaxed-RW combination (the kind that widens a retype window).

### D. Kernelcache-side DART components (§10 step 3) — function-level 24A446 → 24B5099f diff [O]

Tool: `lab/kc_dart_diff.py` (BTI-boundary function split; fully-blinded
instruction `sig` for function alignment; page-aligned `norm` for
instruction-level alignment; RAW lines always shown for every reported
change). Inputs: 24A446 KC from `vuln-27.0.1.ipsw`, 24B5099f KC =
`lab/kc/kernel.decompressed`; `AppleT8110DART` kext `__text`
(24A `[0x…938d260, 0x…939d220)` vs 27.2 `[0x…93cc5f0, 0x…93dc5e8)`, slide
`0x3F390`), `IODARTFamily` `__text` (24A `[0x…98f50a0, 0x…9909048)` vs 27.2
`[0x…9936a90, 0x…994aa44)`, slide `0x419F0`).

- **`AppleT8110DART` kext: 170 → 172 functions, 170 identical.** The +0x38-byte
  `__text` growth is exactly two new 7-instr accessor stubs
  (27.2 `0x…93dacbc` / `0x…93dacd8`), both of the shape
  `bti c; ldrb w8,[x0,#0xc6d]; tbz w8,#0,ret; adrp x8,0x…af97000;
  ldr x0,[x8,#0x7f8]; b <__auth_stubs+0x…>` — a config byte at `this+0xc6d`
  gating a tail-call through adjacent `__auth_stubs` entries. No `bl` or
  `adrp+add` reference from within `__text` (vtable-referenced, outside
  `__text`). **No DART-side code change beyond these two stubs.**
- **`IODARTFamily`: 382 → 382 functions, 380 identical, exactly 1 changed.**
  In the changed function (24A `0x…98fdb3c` → 27.2 `0x…993f52c`, 117 → 120
  instrs), 27.2 inserts at `0x…993f69c` (__text+0x8c0c):

  ```asm
  bl   0x993f768          ; predicate (see below)
  tbnz w0, #0x0, 0x993f6c0  ; predicate==1 → skip the guarded call
  ```

  making the pre-existing call `(x19, 0, 4, 0)` → `bl 0x993f830` (24A
  `0x…98fdd6c`) conditional. The predicate at `0x…993f768` is
  instruction-identical to 24A's `0x…98fde18` (sig-equal; reported
  insert+delete is a difflib artifact): returns 0 iff `[x+0x640]==NULL`
  or `([x+0x651] & 1)==0`; otherwise returns 1 (slow path at
  `0x…993f7bc`, selected by `[x+0x1e0] & 1`, does a
  call-then-debug-log and also returns 1). 24A already had 7 call sites
  of this predicate; 27.2 has 8 — the new 8th site is this guard.
- **Reading [I]:** the DART-side 27.2 change is a *narrowing* of when the
  call at `0x…993f830` is issued, gated on the existing debug/log-gate
  predicate (`+0x640` log object != NULL, `+0x651` bit 0) — consistent
  with the SPTM-side findings (A-C): no new DART-side retype-path
  invariant, but a new predicate-gated skip in one `IODARTFamily`
  method. Field offsets and the guarded callee's role remain
  decompiler-grade inferences.

## What this still cannot show

- Field offsets, types, and the `FUN_` role labels are **decompiler inferences**
  (names resolved via embedded assert strings), not source symbols.
- Confirmed: the presence and *intra-function ordering* of the new checks.
  **Not** traced end-to-end: that these functions sit on a specific
  attacker-reachable DMA/retype entry path (that needs full caller-graph
  tracing from the SPTM dispatch entry).
- `VIOLATION_T8110_DART_UNGANG_GAPF_RACE` has no direct string xref (likely
  reached via an indirect violation-code table), so its handler wasn't pinned.
- No exploitability, hit-rate, or specific-CVE claim.

## Reachability from the SPTM dispatch surface

Traced with reverse call-graph + pointer-table analysis (`CallerTrace.java`,
`PtrTableTrace.java`, `FindRefsInRange.java`). SPTM is called by the kernel via
a selector that indexes a **read-only handler/descriptor table**, then an
arm64e **authenticated indexed indirect branch** (`braa`). None of the three
guards is dead code; each is a registered handler:

- **Retype check `0270dd084`** — has **no direct callers**; its address is
  stored in **4 slots of the `__late_const` per-type descriptor array**. The
  slots are exactly **field `+0x70`** of the structs at **type indices 11, 17,
  35, 37** in the array at **base `0xfffffff027092200`, stride `0x90`** — the
  *same* array this function itself indexes via `&DAT_…92201[type * 0x90]`. So
  it is the `+0x70` "method" for those 4 page types, reached when the SPTM
  type/retype path looks up an FTE's type byte and calls that type's handler.
- **UAT flush `0270abc74`** — no direct callers; its address is a pointer in a
  **`__DATA_CONST/__const` handler slot (`0xfffffff02701c1d8`)**, i.e. a
  UAT/GMMU operation vector entry invoked indirectly.
- **GAPF guard `0270cc310`** — directly `bl`-called by
  `0270cb45c` (`t8110dart_bootstrap_gapf_instance_properties`), which is itself
  a pointer in a `__const` table slot (`0xfffffff02701f1b8`) — a DART
  bootstrap/property handler.

**Boundary (honest):** because the dispatch is a PAC-authenticated
computed-offset indirect branch, Ghidra materializes no static
dispatcher→slot→handler edge, so the exact dispatcher function and numeric
selector were **not** pinned for `dd084`/`abc74`. Keying off absolute
table/global addresses is confounded by struct-field-offset aliasing (e.g.
`ldr x8,[x21,#0x1b8]` is a `->field_0x1b8` access, not a reference to
`0x…921b8`). What *is* established: these are table-registered handlers on the
retype/type, UAT/GMMU, and DART-bootstrap paths — not unreachable code. The
image's only external entry (`0xfffffff0270a0388`) is the boot/reset thread
entry; the call tables are entered from the kernel trap path at runtime.

## Reproduce

Ghidra 12.1.4 headless, projects `sptm272` / `sptm2701`; post-script
`DumpStringXrefFuncs.java` dumps string→function maps and decompilation for the
functions above. Key addresses: retype check `0xfffffff0270dd084` (new) /
`0xfffffff0270dc7b0` (old); UAT flush `0xfffffff0270abc74`; TLBI-verify config
`0xfffffff0270afb68`; GAPF bootstrap `0xfffffff0270cc310`.
