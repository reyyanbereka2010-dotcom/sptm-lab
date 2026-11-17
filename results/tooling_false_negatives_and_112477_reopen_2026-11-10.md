# Analysis-tooling false negatives (found, fixed, measured) + IOSurface 112477 re-open

Read-only static work on `lab/kc/kernel-24A446.decompressed` (and the A/B kernel
`kernel-24B119.decompressed`), capstone 5.0.7 via `venv`. No device run, no
malformed input. Two tasks: (1) re-open the 112477 exploitability blocker, and
(2) hunt the analysis tooling for false negatives.

Every scanner underpinning a "closed" verdict was treated as suspect: a false
negative there silently weakens the corpus. Three distinct bug classes were
found. Each was fixed at a single source of truth and the impact measured on the
real corpus rather than asserted.

---

## Part 1 — Tooling false negatives

### 1A. Hand-enumerated store sets (the systemic class)

Seven scanners decided "is this a store?" from a hand-copied mnemonic list. Each
list omitted whole instruction families:

| file | set | omits |
|---|---|---|
| `openable_idxstore.py` | `STORE_MNEMONICS` | atomic RMW (`ldadd*`,`cas*`,`swp*`) |
| `dcp_vtable_audit.py` | `STORE_MNEMONICS` | SVE/SME, vector, ordered, atomic |
| `handler_scan.py` | `STORE` | same |
| `ioctl_audit.py` | `STORE_OPS` | same (`st1` only) |
| `uc_flow_audit.py` | `STORE` | same |
| `uc_size_audit.py` | `STORE` | same |
| `scan_discarded_csel.py` | inline tuple | pair/vector/atomic |

The subtle residual: `openable_idxstore.py` had *already* been "fixed" with
`mnemonic.startswith("st")`, which still misses the atomic read-modify-write
**writes** whose mnemonics begin `ld`/`cas`/`swp` (`ldadd/ldset/ldclr/ldeor/
lds{max,min}/ldu{max,min}`, `cas*`, `swp*`). Same bug, one layer down.

**Fix.** One source of truth, `lab/kc/isa_mnem.py`:

```
is_store(m) = m.startswith("st") or m.startswith(ATOMIC_RMW_PREFIXES)
is_load(m)  = m.startswith("ld") or m.startswith(ATOMIC_RMW_PREFIXES)
```

Every `st*` mnemonic is a store; nothing else in A64 writes data memory except
the atomic RMW families. Wired into all seven files plus `kext_callers.py`.

**Whole-kernelcache exposure** (`lab/kc/store_census.py`, all 257 `__text`
sections, 10,704,760 instructions, using `disasm_all`):

```
store sites (isa_mnem.is_store): 1,038,585
per historical hand list:              catches          misses
  openable_idxstore.STORE_MNEMONICS   1,015,808          22,777
  dcp_vtable_audit.STORE_MNEMONICS    1,014,992          23,593
  handler_scan.STORE                  1,014,977          23,608
  ioctl_audit.STORE_OPS               1,015,299          23,286
  uc_flow_audit.STORE                 1,014,992          23,593
  uc_size_audit.STORE                 1,014,992          23,593
  kext_callers.NO_WRITE (historical)  1,015,287          23,298
```

The dominant hidden family is atomic: `casl` 6981, `ldadd` 6444, `casa` 5839,
`ldaddl` 821, `ldset` 419, `ldclr` 381, plus `stlr` 310, `st1` 307, `stnp`,
`stxr`. Raw counts (`results/store_census_24A446.txt`).

**Reachable-set impact** (a false negative only matters if the missed site is in
a function the scanner actually reaches):

| scanner | old → fixed rows | new rows |
|---|---|---|
| `openable_idxstore` (`idxstore_sve_delta.py`) | 497 → 497 | 0 |
| `dcp_vtable_audit` (`dcp_store_delta.py`) | 41 → 41 | 0 |
| `handler_scan` (`handler_store_delta.py`) | 683 handlers | +130 plain-store counts, **0** new indexed-store rows, **0** new arg reads |

So: the class is **real and large in absolute terms but inert on the audited
reachable sets** — with one live effect, the `stores` count column in
`handler_scan`. Reported as observed, not as a changed verdict.

### 1B. `kext_callers.NO_WRITE` misclassification

`code_refs_adrp_add` resolves `<adrp xD,page> ; <add xD,xD,#off>` as a
function address in code, aborting the candidate if an instruction between them
*writes* xD. "Writes xD" was decided from the first register operand being xD,
minus `NO_WRITE = {str,strb,strh,stp,stur,sturb,sturh,stlr,cmp,cmn,tst,ccmp,ccmn}`
(whose first register is a source). The list omitted `stnp`, `stxr/stlxr`,
`stxp/stlxp`, and every atomic RMW — all of which name a source first. A
`stnp xD,xM,[sp]` between the adrp and the add was misread as overwriting xD,
so a real function-address reference was dropped.

**Fix.** Membership now derives from `isa_mnem.is_store` plus the compares.
**Measured** (`lab/kc/no_write_delta.py`, whole kernelcache): 107,754 adrp windows
are rejected as "xD overwritten"; **0 of them** are store forms the old list
missed — every blocker was a genuine destination write. The fix is correct but
**inert on 24A446**.

### 1C. Raw `Cs.disasm` truncation at the first undecodable word

`Cs.disasm(code,addr)` stops at the first word it cannot decode. Section-level
scans were the documented victims (`arm64_sweep.disasm_all` exists for that), but
*function-scoped* scans that call `Cs.disasm(text[fn-vm:end-vm], fn)` are exposed
too: an inline literal pool or data island inside the function's extent stops
decoding and every instruction after it is silently skipped.

**Census** (`lab/kc/disasm_truncation_census.py`):

```
__text words: 10,708,343   undecodable words: 3,583
functions whose extent contains a gap (raw truncation): 287
  of those, real code (prologue + code after the gap):   219
```

Concrete cases (`lab/kc/truncation_example.py`):

| kext | fn | raw `Cs.disasm` | `disasm_all` |
|---|---|---|---|
| AppleAVE2 | `0x85896c0` | 269 insns | 280 insns (inline literal pool at `0x8589af0`, referenced by `ldr x4,=…`) |
| AppleJPEGDriver | `0xc68fa8` | 3 insns | 22 (data table) |
| AGXG14P | `0x81b413c` | 2 insns | 9 (data table) |
| IONVMeFamily | `0x9ae84f0` | 0 insns | 14 (data) |
| corecrypto | `0xa15a8d0` | 0 insns | 29 (SHA-256 K table) |

**Fix.** Routed eight verdict-pipeline scanners plus the `adrp` window in
`kext_callers.py` through `disasm_all`:
`func_detail`, `candidate_matrix`, `candidate_triage`, `elimination_verify`
(2 sites), `batch_detail`, `mac_literals`, `alignment_recheck`.

**Caveat, stated plainly:** where the gap is a data island (the 68 non-"real"
cases, and the data-table portion of the others), `disasm_all` decodes data as
`udf`/instructions — a *false-positive* risk. The trade is intentional (a missed
store is worse than a spurious `udf` row) but scanners that rank rows should
treat runs of `udf` with suspicion. This is recorded, not hidden.

### Validation of Part 1

- `venv/bin/python -m py_compile` on all 24 touched/created files: OK.
- Import smoke test on the 16 library modules (`isa_mnem` … `alignment_recheck`,
  plus `kext_callers`): OK. The 8 new tools are standalone scripts, exercised by
  running them.
- `isa_mnem` self-test: OK; `arm64_sweep` self-test unchanged.
- Censuses and deltas ran to completion against 24A446 (results committed as
  `results/*_census_24A446.txt`).

---

## Part 2 — IOSurface 112477 blocker re-opened

Target: a same-type or allocator-adjacent path that yields the **write-shaped
stale-list unlink**. The verdict being re-opened
(`results/iosurface_notify_lifetime_verdict_2026-11-10.md`) claimed teardown never
purges and the callback sinks are PAC-hardened → DoS only.

### 2A. Correction: a purge path *does* exist on 24A446 (but not in the dtor)

The report examined the destructor `0x9c60fd4` and correctly found no purge
(reproduced here: it walks `+0x108`/`+0x110`, releases each PAC'd entry via
vtable`+0x28`, frees the array and `+0xd8`/`+0xe0`/`+0xf8`, and never touches
`root+0x188`).

But there is a **separate** unlink function `0xfffffff009c5c434` that walks the
notify list and unlinks+frees every node with `node+0x58 == client`:

```
walk x21 = [root+0x188]
  if [x21+0x58] != client: x21 = [x21]; continue
  x23 = [x21]                       ; node->next
  x8  = [x21+8]                     ; node->prev
  cmp [x8], x21 ; b.ne brk          ; *prev == node?
  [x23+8] = x8                      ; write: next->prev = prev
  [x8]    = x23                     ; write: prev->next = next
  [root+0x190] = x8
  free(node+0x10); free(node)
```

Its only caller is `0xfffffff009c613ac`, which is a **virtual method of
`IOSurfaceRootUserClient`** — vtable slot `0x2b8` (slot 87; the const reference
is `0xfffffff008077268` = `vtable for IOSurfaceRootUserClient + 0x2b8`). That
method runs the purge only when `[client+0xf0] & 1` is set:

```
ldrb w8,[x0,#0xf0]; tbz w8,#0 -> skip purge
```

The flag is assigned from `0xfffffff009c5e898(root, client, [client+0xf8])` →
`strb w0,[client+0xf0]`.

So the precise statement is: **the destructor does not purge; a flag-gated,
non-destructor virtual method does.** The observed 2026-11-07 panic (node walked
14 min after the owning process died) means that path did not run, or the gate
was false, on the abnormal-death route.

### 2B. Attempting to break the two boundary facts

**(i) Same-type reclaim of the `0x148` client.** The client is allocated by the
ctor path (`0x9c674c8 mov w3,#0x148` → `bl 0x9c700fc`). `0x9c700fc` is an
external stub (`ldr x16,[__got]; braa`) — the allocator and its zone are resolved
at runtime and are **not statically resolvable** in the kernelcache. No evidence
of cross-type reclaim was produced; the zone identity remains an **unverified
gap**, not a settled fact in either direction.

**(ii) A stale node on the list.** Every list mutation runs under the same lock
`root+0x150` (insert `0x9c5c1f8`, remove `0x9c5c2f4`, purge `0x9c5c458`,
delivery walk `0x9c5c3e4` all `ldr x0,[x+0x150]; bl <lock>`), and a node is freed
only by the unlink that removes it. Inspecting insert / remove / walk / consumer
turns up no path that frees a node while it stays linked. **No stale node.**

**(iii) Attacker control of the node's link fields.** The write-shaped unlink
stores through `node+0` (`next`) and `node+8` (`prev`). The node is allocated by
the external typed-allocator stub `0x9c6ff6c` (descriptor `0x8079d80`) and is
never attacker-controlled, and only freed by the unlink itself — so its link
fields cannot be attacker bytes while linked.

**Store re-check with the fixed predicate.** The 112477 paths
(`insert 0x9c5c1c0`, `remove 0x9c5c2c4`, `walk 0x9c5c3c0`, `consumer 0x9c66018`)
contain only `str` / `stp` / `strb` / `sturb` — every one is in all of the
historical lists, so the 1A fix adds nothing here (consistent with
`dcp_store_delta.py` = 0 new rows). No hidden store shadows the verdict.

### 2C. Verdict

```
CVE-2026-112477 on 24A446 — re-opened, re-closed
  new structural finding : a purge-by-client path exists (0x9c5c434), reachable
                           only via virtual slot 0x2b8 (0x9c613ac), gated on
                           [client+0xf0] & 1 -- not in the destructor
  boundary (i)  client reclaim : unverified (allocator zone is a runtime stub)
  boundary (ii) stale node     : none (all list ops under root+0x150; node freed
                                 only by its own unlink)
  boundary (iii) node control  : none (typed allocation, never freed-but-linked)
  primitive : still kernel-DoS. No controlled write, read, leak, or uid change.
```

This is a **null result** on a new primitive, plus one factual correction to the
prior verdict. No device run was proposed: per the corpus, blind runs are
uninformative, and nothing here changes the sink or the trigger.

---

## New / changed files (all uncommitted)

- `lab/kc/isa_mnem.py` — new single source of truth (`is_store`/`is_load`/`is_memory_op`).
- `lab/kc/store_census.py`, `lab/kc/disasm_truncation_census.py`,
  `lab/kc/truncation_example.py`, `lab/kc/dcp_store_delta.py`,
  `lab/kc/handler_store_delta.py`, `lab/kc/no_write_delta.py`,
  `lab/kc/iosurface_purge_gate.py` — new measurement/trace tools.
- `results/store_census_24A446.txt`, `results/disasm_truncation_census_24A446.txt` — raw output.
- Edits: `lab/kext_callers.py`, `lab/kc/openable_idxstore.py`,
  `lab/kc/dcp_vtable_audit.py`, `lab/kc/handler_scan.py`, `lab/kc/ioctl_audit.py`,
  `lab/kc/uc_flow_audit.py`, `lab/kc/uc_size_audit.py`,
  `lab/kc/scan_discarded_csel.py`, `lab/kc/idxstore_sve_delta.py`,
  `lab/kc/candidate_matrix.py`, `lab/kc/candidate_triage.py`,
  `lab/kc/elimination_verify.py`, `lab/kc/func_detail.py`,
  `lab/kc/batch_detail.py`, `lab/kc/mac_literals.py`, `lab/kc/alignment_recheck.py`.
