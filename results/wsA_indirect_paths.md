# Workstream A — Reconciliation of the 24A446 static call graph and ranked inventory of unfollowed indirect paths

Image: `lab/kc/kernel-24A446.decompressed` (67,403,776 B), vm base `0xfffffff007004000`.
Tooling (new): `lab/kc/wsA_indirect.py` (graph + resolution + sinks), `lab/kc/wsA_triage.py`
(per-site explainer). Full machine-readable inventory: `results/wsA_indirect.json`.
Nothing else in the tree was modified; `STATUS.md` was read only. (One read-only
`git status --porcelain` was run to confirm which paths this workstream touched; it
changes no state and no git-writing command was issued. The sibling agents' unrelated
working-tree changes visible there are not mine.)

This report reconciles the static call graph that §152/§158/§159 built and left open at
every indirect (`blr/br/braa/blraa/…`) edge, and it enumerates and ranks the indirect
edges that are still genuinely unfollowed. The single deliverable is the ranked list in
§4; §1–§3 give the provenance and method needed to read it honestly.

---

## 1. Recon finding: `callmap_24A446.json` is an orphan and unusable — rebuilt from the image

The scoping note asked, before anything else, whether `lab/kc/callmap_24A446.json`
reconciles with `bl_callers_24A446.json`. It does not, and I did not use it.

Diff (`/usr/bin/python3`, both JSONs loaded in full):

| property | callmap | bl_callers |
|---|---|---|
| keys | 249,069 | 232,503 |
| keys only in callmap | **16,566** | 0 |
| keys only in bl_callers | 0 | — |
| common keys | 232,503 | 232,503 |
| common keys with identical value lists | 232,440 | 232,440 |
| common keys with differing values | 63 | 63 |
| keys **outside the image VA range** `0xfffffff00700d760`–`0xfffffff00afdcd28` | **12,098** | 33 (all bogus) |
| keys in image but absent from bl_callers | 4,501 | — |

Spot-verification (the requested ≥20): I disassembled the 4-byte word at each callmap
"caller" VA with capstone and decoded the B/BL immediate. **20/20 sampled extra entries
had a target that was a branch-*shaped* 32-bit word sitting in a data section, not a real
branch.** Example, verbatim:

```
callmap key   0xffffffefff027284           (outside the image)
  caller      0xfffffff007b39838           com.apple.security.sandbox __const
  word        0x1471ca42                   (B, imm=+0x1CA42)
  decoded     0xfffffff0097ac140           ← the key, an address inside __const
  bl_callers  not present
```

i.e. the key is the value the pseudo-branch would jump to; it is a data word that merely
looks like a `b`. The 16,566 extra keys are exactly the population of branch-shaped words
in data sections (`com.apple.security.sandbox __const` etc.), and 12,098 of them decode
outside the image entirely. Provenance is unknown (no in-repo consumer, not referenced in
`STATUS.md`); I treat it as an orphan and **discard it**.

`bl_callers_24A446.json` is internally consistent (a correct `{target: [callers]}` index
built by scanning `__text` only), and my image rebuild agrees with it wherever both
define an edge. **Decision: the edge set below is rebuilt directly from the image; the
63 value-level differences and the missing 4,501 in-range callmap keys are callmap
defects, not `bl_callers` defects.** This is stated here explicitly because it is the
reason the report does not cite `callmap_24A446.json` anywhere.

---

## 2. Method

### 2.1 Direct graph
- **Function boundaries:** union of every kext's `LC_FUNCTION_STARTS` — **177,282
  function starts across 256 kexts** (exact, not `bti c`-scanning). Decoder:
  `lab/kc/funcstarts.py`. Cross-check: 0 kexts failed to decode.
- **Edges:** a numpy word-scan of every `__text` section for `b`/`bl` (opcode mask
  `0xFC000000`), immediate decoded, target kept only if it lands in `__text`. Result:
  **412,521 `b`+`bl` edges over 17,404 functions with outgoing edges.**

### 2.2 Entrypoint roots (§152/§158/§159 + IOKit), 1,298 total
| tag | source | roots |
|---|---|---|
| SYS | `bsd_syscall_table @ 0xfffffff007c252d0`, 558 × stride 24, handler @ +0 | 558 |
| MACH | `mach_trap_table @ 0xfffffff007bf4018`, 128 × stride 24, fn @ +8 | 128 |
| SYSCTL | `lab/kc/sysctl_audit.json` `oid_handler` roots | 73 |
| IOCTL | `lab/kc/ioctl_seeds.txt` concrete fileops/cdevsw/pru_control handlers | 67 |
| EXT | every `fn` in `results/kctriage_all_24A446.json` (IOExternalMethodDispatch) | 736 |

BFS is run **per tag**, so every function and every site carries the set of entrypoint
classes that can reach it.

### 2.3 Indirect-target resolution (the actual new work)
For each indirect site the branch register is sliced backwards through a linear term
rewriter, then classified. arm64e idioms modelled explicitly (all four were load-bearing
for correctness):

- `autda/autdb/autia/autib` are **pass-through of the destination register** — operand 2
  is a PAC *modifier*, not the pointer. Treating it as the source (as a naive slice does)
  is what produced the first run's 16k `unknown`.
- `movk` is a **read-modify-write**: only the tagged high half changes, so the value
  stays the previous definition's low 48 bits (`mov x16,x19; movk x16,#0xfffc,lsl#48`
  is still `x19` with a tag).
- `ldr …, [xN, #imm]!` writeback resolves to `derived(resolve(xN), imm)`.
- `movz/movn/movk` chains are folded into immediates.

Then the resolution is classified on the **target-resolution axis**:
`static_fnptr`, `ptr_chain`, `ptr_chain_unresolved`, `table`*, `indexed_table`,
`dynamic_index`, `instance_vtable`, `instance_ptr`, `mutable_global`, `percpu_slot`,
`arg_fnptr`, `page_only`, `imm_addr`, `unknown`. (*`table` folded into
`static_fnptr`/`indexed_table` in the final taxonomy.)

`instance_vtable` is the C++ virtual dispatch `[arg + a] → vptr → [vptr + off]`. Because
the image has `vtable for X` symbols (5,940 of them, no RTTI), the **candidate class
space** for a given vptr displacement is every vtable in the caller's kext that holds a
text pointer at that displacement. `vtable for X` points at virtual slot 0 in this image
(verified: `vtable for IOUserClient` at `+0x00` is a real virtual function), so the
call-site displacement *is* the symbol-relative slot offset.

### 2.4 Indirect expansion
The direct closure is 6,919 functions. Two rounds of "resolve site → add resolved target
→ BFS from it" grow the scanned set to **12,270 functions** (total closure incl. tagged:
12,710). Every site knows the entrypoint tags it inherits through both the direct and the
indirect chain.

### 2.5 Sink scan (targets only)
The security-sensitive sinks are sought **only inside the 4,996 target functions that lie
outside the direct closure** — i.e. precisely the functions §152/§158/§159 could not see:
- `idx_store` — store whose address has a non-constant register index (index provenance
  recorded);
- `ptr_store` — store through a pointer that was itself fetched from memory;
- `copyin` — direct call to `copyin` (`0xfffffff00a3acec0`) with a non-stack destination;
- `copy_loop` — callee whose body contains a load/store/subs/branch copy shape and is
  called with a register-derived length.

### 2.6 Five-axis classification (per site)
- **(a) caller app-reachable** — site is in the closure; the tag set names which of
  SYS/MACH/SYSCTL/IOCTL/EXT reach it (all sites pass (a) by construction; (a) is used to
  *rank*, not to filter).
- **(b) target resolvable, and to what** — the class above. "Resolved" = a concrete
  function VA; "unresolved" = a runtime value.
- **(c) user-controlled data reaches the target** — *operationally*: at least one of
  x0..x3 at the site is a value loaded from memory reachable from an argument (`ld(arg…`,
  `ld(ld(arg…`, or `tpidr_el1`). This is a **necessary, not sufficient** condition; it is
  not a taint proof and is reported as such.
- **(d) security-sensitive sink present** — a sink in §2.5 lands in a resolved target.
- **(e) already covered by §152/§158/§159** — *defined conservatively* as: every resolved
  target is inside the 6,919-function direct closure that the earlier audits walked.
  (`covered = false` therefore means "at least one target is new".)

Ranking is by **(a ∧ c ∧ d ∧ ¬e)**, tie-broken by sink count, target count, shallower
entry depth.

---

## 3. Inventory

| class | sites | meaning |
|---|---:|---|
| `dynamic_index` | 8,929 | table/obj-pointer + **register** index (index computed at run time) |
| `instance_ptr` | 8,211 | pointer fetched from an object field, then called |
| `instance_vtable` | 6,172 | `[arg+a]→vptr→[vptr+off]`, class space resolved |
| `ptr_chain_unresolved` | 2,704 | static multi-load chain that does not fully resolve |
| `unknown` | 2,351 | slice ambiguous (conditional redefinition / unmodelled op) |
| `static_fnptr` | 730 | static slot holds one authenticated function pointer |
| `ptr_chain` | 563 | static slot → object/ops pointer → slot → fn pointer (resolves) |
| `mutable_global` | 163 | static slot reads **zero in the image** (runtime-installed) |
| `arg_fnptr` | 132 | branch register is a function argument (callback) |
| `indexed_table` | 66 | contiguous fn-pointer table indexed by a non-constant register |
| `percpu_slot` | 15 | base is `tpidr_el1` |
| `imm_addr` / `page_only` | 3 | residual |
| **total** | **30,039** | over 12,270 scanned functions |

**Distinct indirect targets: 5,215; 4,996 outside the direct closure.** Sink rows found in
those 4,996 functions (425 functions carry ≥1):

| sink | rows | note |
|---|---:|---|
| `ptr_store` | 2,004 | store through a pointer fetched from memory |
| `idx_store` | 255 | **all 255 have a computed (non-constant) index** |
| `copy_loop` | 100 | copy-shaped callee, register-derived length |
| `copyin` | **0** | no `copyin` call anywhere in the indirect-target set |

§152 audit context: §159 reported 1,356 unfollowed indirect sites in the *sysctl* full
closure; §158 reported ~198 at depth 2. The union here (30,039 across all roots) is the
superset the note anticipated and supersedes those partial counts.

---

## 4. Ranked list of genuinely unresolved indirect paths

### 4.1 Resolved-target groups that carry new sinks (the actionable set)

**467 groups / 2,467 sites** have a resolved target outside the direct closure and ≥1 sink
in it. Deduplicated by `(kext, class, resolution key)`; `sinks` is the distinct
`(kind,address)` count across the group's targets.

| # | kext | class:key | sites | min depth | entrypoints | new targets | sinks |
|---:|---|---|---:|---:|---|---:|---:|
| 1 | AGXG14P | instance_vtable:0xb0 | 5 | – | EXT | 120 | 431 |
| 2 | AGXG14P | instance_vtable:0x88 | 16 | 1 | EXT | 592 | 256 |
| 3 | AGXG14P | instance_vtable:0xa8 | 7 | 0 | EXT | 189 | 214 |
| 4 | **IOAccessoryManager** | **indexed_table:0xfffffff007fccdc0** | 1 | 5 | EXT | 233 | 195 |
| 5 | IOMobileGraphicsFamily-DCP | instance_vtable:0xa8 | 2 | 11 | EXT | 6 | 98 |
| 6 | AGXG14P | instance_vtable:0x78 | 3 | – | EXT | 99 | 63 |
| 7 | AGXG14P | instance_vtable:0x188 | 1 | – | EXT | 6 | 60 |
| 8 | AGXG14P | instance_vtable:0x90 | 3 | 2 | EXT | 96 | 58 |
| 9 | AGXG14P | instance_vtable:0x480 | 1 | – | EXT | 3 | 46 |
| 10 | AppleSPU | instance_vtable:0x480 | 1 | – | EXT | 1 | 45 |
| 11 | AGXG14P | instance_vtable:0x98 | 28 | 2 | EXT | 952 | 43 |
| 12 | **kernel** | **instance_vtable:0x70** | 4 | 1 | EXT/IOCTL/MACH/SYS/SYSCTL | 368 | 43 |
| 13 | AGXG14P | instance_vtable:0xf0 | 11 | 1 | EXT | 231 | 37 |
| 14 | kernel | instance_vtable:0xe8 | 6 | 4 | EXT/IOCTL/MACH/SYS/SYSCTL | 96 | 35 |
| 15 | **kernel** | **instance_vtable:0xa0** | 44 | 1 | EXT/IOCTL/MACH/SYS/SYSCTL | 1,276 | 34 |
| 16 | **kernel** | **instance_vtable:0x80** | 22 | 1 | EXT/IOCTL/MACH/SYS/SYSCTL | 1,100 | 33 |
| 17 | IOGPUFamily | instance_vtable:0x70 | 1 | – | EXT | 48 | 31 |
| 18 | AGXG14P | instance_vtable:0x178 | 1 | – | EXT | 7 | 30 |
| 19 | **kernel** | **instance_vtable:0xb8** | 55 | 2 | EXT/IOCTL/MACH/SYS/SYSCTL | 1,595 | 29 |
| 20 | IONVMeFamily | instance_vtable:0xa0 | 8 | 6 | EXT | 40 | 29 |
| 21 | AGXG14P | instance_vtable:0x118 | 1 | – | EXT | 13 | 29 |
| 22 | AppleSPU | static_fnptr:0xfffffff007efeaf0 | 1 | 1 | EXT | 1 | 24 |
| 23 | kernel | instance_vtable:0xf0 | 32 | 1 | EXT/IOCTL/MACH/SYS/SYSCTL | 544 | 23 |
| 24 | kernel | instance_vtable:0x78 | 13 | 1 | EXT/IOCTL/MACH/SYS/SYSCTL | 520 | 23 |
| 25 | IOGPUFamily | instance_vtable:0xd0 | 3 | – | EXT | 24 | 22 |

`–` = the group's exemplar site is itself reachable only through an indirect edge (depth
undefined in the direct BFS); the entrypoint tag is inherited from the caller that
performs the indirect call.

Singleton-target members of this class (target known exactly) — a small, high-confidence
subset worth reading first:

| site | class | target | kext | entrypoints |
|---|---|---|---|---|
| `0xfffffff00822e938` | static_fnptr | `0xfffffff009a31388` | AOPTouchKext | EXT |
| `0xfffffff00927b190` | static_fnptr | `0xfffffff0092574b8` | AppleSPU | EXT |
| `0xfffffff00a60f7a0` | static_fnptr | `0xfffffff00a625c04` | kernel | ALL |
| `0xfffffff00982596c` | static_fnptr | `0xfffffff00985360c` | IOAccessoryManager | EXT |
| `0xfffffff0088fe0c0` | static_fnptr | `0xfffffff00a93e714` | AppleFirmwareKit | EXT |
| `0xfffffff009a47018` | static_fnptr | `0xfffffff009a2c290` | IOHIDFamily | EXT |

### 4.2 Deep-dives on the top items

**A. IOAccessoryManager `0xfffffff0098bd7f8` (`blraa x8, x16`) — runtime-indexed method table.**
Caller `0xfffffff0098bd6c0`, EXT-reachable at depth 5 (path root `0xfffffff009851ff8`, an
IOAccessoryManager IOExternalMethodDispatch handler). Table `0xfffffff007fccd30`, **282
entries / 256 distinct targets**, all in IOAccessoryManager `__text`. The index is
`lsl(ld(ld(ld(this+0x28)+0)+0xe0)), #3)` — three loads deep from the object, i.e. a
value from a sub-structure reached through the object. Call arguments:
`x0 = *(x0+0x28)`, `x1 = 0xfffffff007fccb58` (const), `x2 = 0xfffffff0077f4533`,
`x3 = arg`. **This is a genuine run-time-indexed dispatch**, not a §152/§158/§159 fixed
table: the selector is not the call argument but an object field chain. The 195 sink rows
are spread across the 256 targets; 233 of the 256 distinct targets are new (only 9 % were
already in the direct closure), and the dispatch itself is unfollowed. Highest-value
follow-up: resolve the writer of the `…+0xe0` field and whether it is populated from the
accessory/user-client message.

> **CORRECTED 2026-11-16 — tool artifact; see §11.** The cited site is a **fixed
> `+0x28`** authenticated virtual call, the `+0xe0` chain is the sibling fixed slot at
> `0x98bd738` (also constant), `0x7fccd30` is `vtable for IOAccessoryDock9Pin` (not an
> indexed table), and the kext `__text` contains **no** register-indexed indirect
> dispatch. The "runtime-index" classification is wrong. Detail:
> `results/wsA_lead3_iopm_artifact_2026-11-16.md`.

**B. kernel `0xfffffff00a79db24` (`blraa x8, x17`) — struct-table dispatch keyed by `this+0xb8`.**
Caller `0xfffffff00a79d3d8`, reached at **depth 1** from SYS root `0xfffffff00a7ce558`;
the site's tag set is all five classes. The selector is `ldrsw x8, [x19, #0xb8]` and the
address is `table + (x8 << 6)` with the function pointer at `entry + 0x28`:

```
0xfffffff00a79daf4  ldrsw  x8, [x19, #0xb8]
0xfffffff00a79daf8  adrp   x9, #0xfffffff00ad43000
0xfffffff00a79dafc  add    x9, x9, #0xf48
0xfffffff00a79db00  add    x10, x9, x8, lsl #6
0xfffffff00a79db14  ldr    x8, [x10, #0x28]
0xfffffff00a79db24  blraa  x8, x17
```

Table `0xfffffff00ad43f48`, 64-byte entries keyed by a **signed 32-bit** selector at
`this+0xb8`. The jump to `caller` at depth 1 (one direct call from a syscall handler)
makes this the shallowest core-kernel unfollowed dispatch I found. Follow-up: the writer
of `this+0xb8` and whether the value is bounds-checked before the table walk (a signed
`ldrsw` used as an entry index is the classic shape to check).

**C. AGXG14P vtable slots (rows 1–3, 6–9, 11, 13, 18, 21).** Candidate classes include
`AGXAcceleratorG14P`, `AGXCommandQueue`, `AGX3DCommandDescriptor`, `AGXCommandBuffer`,
`AGXDeviceUserClient`. EXT-reachable via the AGXG14P `IOExternalMethodDispatch` tables in
`kctriage_all_24A446.json`. Caveat from §160: the on-device sweep reached **0 of 23**
`AGXAcceleratorG14P` selectors (all `kIOReturnBadArgument`), so the live reachability of
this EXT path is unproven; the vtable dispatch is present statically but its app trigger
is not established. These are *not* the §121 `clientMemoryForType`/`setProperties` slots.

**D. kernel core vtables 0x70 / 0x80 / 0xa0 / 0xb8 / 0xe8 / 0xf0 / 0x78 (rows 12, 14–16,
19, 23, 24).** Reachable from **all five entrypoint classes**, hundreds to 1,595 candidate
overrides per slot. The candidate space (e.g. slot 0xa8: 2,220 targets) spans the IOKit
base classes (`IOBufferMemoryDescriptor`, `IOCPU`, `IOCommandGate`, …). These slots are
**not** the two §121-covered ones, so they are in scope; they are ranked below the
AGX/IOAccessory groups only because the per-slot candidate set is too wide to name a
single override without RTTI (absent in this image).

**E. `mutable_global` — the 49 static slots that are zero in the image.** 163 sites, 146
in `com.apple.kernel`. The two dominant slots are `0xfffffff007bd0980` (43 sites) and
`0xfffffff007bd0988` (66 sites) — a function-pointer table that is **read** by
`ldr x8,[x23],#8` in a retry loop (seen in caller `0xfffffff00a3dcbc0`) but is all-zero in
the file. A numpy `adrp`-xref scan of all `__text` found **reader** references to only 2
of the 49 slots and **no `str` writer** via the `adrp+add+store` pattern. These are
runtime-installed dispatch pointers; they are the only class where the target is *absent
from the image*, so they cannot be resolved statically at all. Treat as the single
highest-priority follow-up for dynamic capture (kprobe/LLDB on the slot).

### 4.3 Unresolved-target classes (target not statically determinable)

| class | sites | kexts | top kexts (sites) | nature |
|---|---:|---:|---|---|
| `instance_ptr` | 8,211 | 53 | kernel 1,989; AppleH13CameraInterface 913; IOAccessoryManager 814; AppleH11ANEInterface 774; AGXG14P 627 | `*(obj+off)` then call |
| `dynamic_index` | 8,929 | 62 | IOAccessoryManager 2,247; kernel 1,518; IOHIDFamily 722; IOPCIFamily 372; AGXG14P 344 | table/obj + register index |
| `ptr_chain_unresolved` | 2,704 | 36 | kernel 1,777; AGXG14P 242; IOAccessoryManager 154 | static chain that does not fully resolve |
| `unknown` | 2,351 | 37 | kernel 993; AppleH13CameraInterface 400; AGXG14P 186; IOAccessoryManager 139 | ambiguous slice |
| `mutable_global` | 163 | 10 | kernel 146 | static slot is zero in the image |

None of these classes produces a resolved target, so no sink can be attributed to them
statically. They are enumerated in `results/wsA_indirect.json` per site; the ranked
shortlist for dynamic follow-up is the `mutable_global` slots of §4.2E followed by the
`instance_ptr` sites in the EXT-tagged kexts named above.

---

## 5. Coverage status

| section | what it followed | status of the indirect edges found here |
|---|---|---|
| §152 | BSD syscall + mach-trap **direct** graph; register-indexed stores | not followed → superseded by this report |
| §158 | ioctl fileops/cdevsw/pru_control **direct** graph, depth ≤3 | ~198 unfollowed at depth 2; not followed |
| §159 | sysctl `oid_handler` **direct** graph, full closure (262 funcs) | 1,356 unfollowed; **not followed** |
| §160 | dynamic IOKit selector sweep (exact declared shapes), 24,480 calls | dynamic; **does not follow the internal indirect dispatch**; 0/23 AGX selectors live |
| §161 | display user-client selector map, 55 live | same limit — dynamic only |

**`covered=0` for all 2,467 top-ranked sites** means their targets are outside the
6,919-function direct closure that §152/§158/§159 walked. §160/§161 exercised the IOKit
*selector* space dynamically and closed negative, but they did **not** follow the internal
vtable/struct-table dispatches these handlers perform — which is exactly this report's
population. No site in §4.1 is claimed to be covered by any earlier section.

---

## 6. Followed vs unfollowed (explicit)

**Followed (target function was resolved and scanned):**
- 366 sites whose entire target set was already inside the direct closure (no new edge);
- the 4,996 distinct target functions outside the direct closure, walked one and two
  rounds deep from the resolved sites — including the 425 that carry sinks;
- all `instance_vtable` candidate overrides (class space) for the 6,172 vtable sites.

**Left unfollowed (target not statically resolved):**
- all 22,506 sites in `dynamic_index`, `instance_ptr`, `ptr_chain_unresolved`, `unknown`,
  `mutable_global`, and the residual classes — the 5,215-target count understates this
  because these sites have *no* resolved target;
- `instance_vtable` remains a **class space**, not a single dynamic type: the true override
  at run time is one of the listed candidate classes and is not statically selectable
  without RTTI.
- `percpu_slot` (15) and `arg_fnptr` (132) are deliberately not chased (per-CPU and
  caller-supplied callback respectively).

---

## 7. How to resolve further

1. **`mutable_global` slots (`0xfffffff007bd0980/0x988`, the 49-slot set).** Set a
   watchpoint on the slot at boot, capture the written function pointer. These are the
   only targets absent from the image.
2. **Writer of `this+0xb8` for kernel site `0xfffffff00a79db24`.** Find every store to
   offset 0xb8 of the object type used by caller `0xfffffff00a79d3d8`, and check for a
   bounds check before the `table + (sel<<6)` walk. This is depth-1 from a syscall and is
   the cheapest core-kernel result to chase.
3. **Index provenance for the IOAccessoryManager table (`0xfffffff007fccdc0`).** Trace the
   writers of the `…+0xe0` field and whether an accessory/user-client message populates it;
   that decides whether the 282-entry dispatch is an attacker reachable selector space.
4. **`instance_vtable` disambiguation.** Without RTTI, the practical route is to key on the
   *allocation site*: for each candidate class, find `OSMetaClass`/`alloc` uses and match
   the object to the return of the constructor called before the site. `lab/kc/vslot_callers.py`
   and `lab/kc/dart_mapper_client_stubs.py` (PAC `braa` auth-stub idiom
   `adrp x17,page / ldr x16,[x17] / braa x16,x17`) are the existing resolvers to reuse.
5. **Dynamic capture.** No live device is attached in this workstream; the ranked list is
   the input to an on-device kprobe/LLDB pass that records the actual target of each
   unresolved site.

---

## 8. Artifacts and reproduction

| artifact | content |
|---|---|
| `lab/kc/wsA_indirect.py` | graph build, root load, per-tag BFS, indirect resolution, sink scan, aggregation; ~35 s end-to-end |
| `lab/kc/wsA_triage.py` | per-site disassembly + slot + table + target-sink dump |
| `results/wsA_indirect.json` | full inventory: 30,039 sites, 2,359 sinks, 4,996 new targets, 467 sink groups |
| `results/wsA_indirect_paths.md` | this report |

Reproduce: `/usr/bin/python3 lab/kc/wsA_indirect.py --json results/wsA_indirect.json`
(capstone 5.0.7 + numpy, `/usr/bin/python3` only). `lab/kc/results_tmp.json` is the same
scratch output and can be ignored.

## 9. Limits and non-claims

- The backward slice is **linear**, not CFG dataflow. A definition conditionally
  overwritten is reported `unknown`, never guessed — this is the origin of the 2,704
  `ptr_chain_unresolved` + 2,351 `unknown` rows and is a lower bound, not a bug.
- `instance_vtable` targets are a **candidate class set**, not a proven target.
- Axis (c) is a **necessary-condition** argument-provenance tag, not a taint proof.
- `covered` is the conservative definition of §2.6(e) (target ∈ direct closure); it is not
  a claim about §160/§161.
- No live device: every conclusion is static. The 2,004 `ptr_store` / 255 computed-index
  `idx_store` sinks are **not** claimed to be user-controlled; they mark where to look.
- Cross-kext dynamic types are not modelled (instance-vtable class space is limited to the
  caller's own kext vtables).
- `callmap_24A446.json` was not used (§1); `bl_callers_24A446.json` was used only as a
  cross-check on the image-rebuilt edges.

## 10. Lead (2) resolved — `kernel 0xa79db24` is the tty line-discipline dispatch, bounded (2026-11-16)

Follow-up on §163's highest-value core-kernel entry (the `this+0xb8` dispatch).
Detail: `results/wsA_lead2_linedisc_2026-11-16.md`.

* `0xfffffff00a79d3d8` is the BSD **tty ioctl handler**; `x19 = struct tty *tp`,
  `[tp+0xb8] = tp->t_line`. `0xfffffff00ad43f48` is **`linesw[]`** — stride
  `0x40` (8 method pointers/entry), **8 entries** `[0..7]`, PAC-signed per slot
  (`+0x28 l_ioctl` and `+0x00 l_open` mod `0x90e1`).
* The index is **bounded at its writer**: TIOCSETD (`0x8004741b`) →
  `0xa79df18: ldr w21,[x20]; cmp w21,#7; b.ls 0xa79e094`; else `ENXIO(6)`.
  The `linesw[w21]` block has exactly one predecessor (that `b.ls`), so no path
  skips the check.
* `tp->t_line` has exactly **two** core-kernel writers: `str wzr` (reset to
  TTYDISC) and that validated `str w21`. No out-of-band writer.
* Defense in depth: an OOB slot would still fail `blraa` PAC auth → fault, not
  control transfer.

**Verdict: bounded negative** — the missing local check was a local-invariant
artifact. The top-ranked core-kernel Workstream A path is closed; no primitive.

## 11. Lead (3) discounted — the IOAccessoryManager "runtime-indexed method table" is a tool artifact (2026-11-16)

Follow-up on §A (`IOAccessoryManager 0xfffffff0098bd7f8`). Detail:
`results/wsA_lead3_iopm_artifact_2026-11-16.md`.

* **Site is a fixed slot.** `0x98bd7f8: blraa x8,x16` is fed by
  `0x98bd7ec: ldr x8,[x16,#0x28]!` — a constant `+0x28` authenticated vtable
  slot, no register index.
* **The `+0xe0` chain is the sibling call.** `0x98bd738: blraa x8,x16` uses
  `0x98bd720: ldr x8,[x16,#0xe0]!` — also a fixed slot. §A conflated the two.
* **The "282-entry table" is a vtable.** `0xfffffff007fccd30` =
  `vtable for IOAccessoryDock9Pin` (symbol map); row key
  `indexed_table:0xfffffff007fccdc0` = `vtable + 0x90`.
* **The only runtime-indexed table is inert.** `0xfffffff007fcccf0` (4 signed
  relative pointers, bounded `cmp w8,#3`) loads `x2` (an argument), not a branch
  target.
* **Whole-`__text` sweep.** 237,336 instructions of
  `com.apple.iokit.IOAccessoryManager.__text`: register-indexed load → indirect
  branch **0 sites**; taint-propagated (`base+index` too) → indirect branch
  **0 sites**.
* **Classification corrected.** The `dynamic_index`/`indexed_table` classifiers
  confuse constant vtable slots with register-indexed tables; kext
  `instance_vtable`/`indexed_table` rows are suspect until re-verified, and
  `dynamic_index` (8,929 sites) is over-broad. Use `lab/kc/vslot_callers.py`
  and the `vtable for X` symbol map instead.

**Verdict: discounted (tool artifact).** Lead (3) is not a Workstream-A path;
no primitive.

## 12. `idx_store` sink class triaged — over-broad, no app-reachable unchecked index (2026-11-16)

Follow-up on §2.5/§3's OOB-write sink class (255 `idx_store` rows, "all … a
computed (non-constant) index"). Detail: `results/wsA_idxstore_triage_2026-11-16.md`.

* **Carrier distribution:** 84 bitfield mask, **73 `mov #imm` (constant →
  false positive)**, 24 `add`, 18 `lsl`, 16 `udiv`, 12 load, **9 multiply**,
  4 `clz`, rest misc.
* **The 9 multiply carriers:** 6 in `AppleARMCFIFlashController`
  (`_programSector`/`writePort`, internal NOR-flash driver, no app path), 2 AGX
  (caveated), **1 core-kernel** `0xa988dc4: umull x12,w26,w28` = loop counter ×
  constant stride — bounded.
* **The 7 terminal-argument candidates** are `cmp`-bounded before the store or
  internal drivers (`IONVMeController` accessor, `AppleNVMeRequestPoolTagReserve`)
  with no app trigger.
* **Same classifier defect as §1/A:** constant-in-register and
  masked/bitfield-derived indices are counted as "computed index".

**Verdict: over-broad; no app-reachable unchecked attacker-indexed OOB write
surfaced.** Host-static triage (≈75 % resolved), not a proof; the device
write-direction oracle remains decisive.

## 13. Remaining sink classes (`copy_loop`, `ptr_store`) triaged — inventory exhausted (2026-11-16)

Detail: `results/wsA_sink_classes_remaining_2026-11-16.md`.

* **`copy_loop` (100)** → `bl` to 20 generic callees: the mach-message memcpy
  cluster, `IOWorkGroup`, the **copy-engine cluster** (`0xa1f5550`/`0xa1f55d0`,
  the closed copy family), `OSMetaClass`, and `IOConditionLock`/
  `IOLittleMemoryCursor`/`IOSharedDataQueue` constructors. No attacker-facing
  length-copy.
* **`ptr_store` (2,004)** → generic member writes `t = obj->field; *t = v`; no
  index, provenance-dependent, a ranking sink not a shape.

**Verdict: all three sink classes characterised; the Workstream-A indirect-path
inventory is exhausted for the unchecked-write hunt** — survivors are only the
AGXG14P rows (app trigger unproven) and the kernel core-vtable rows (ordinary
virtual dispatch, `instance_vtable`).
