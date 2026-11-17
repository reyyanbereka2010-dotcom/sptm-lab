# CLCD2 sel-27 `map_memory_dart` panic — selector pin, full call chain, corruption assessment, bounty/Target-Flags verdict

**Closes** the CLCD2 panic analysis opened on the three Nov-16/17 `.ips` logs
and the PoC in `apclcd2-dma-panic-dos/`: the exact selector, the complete
kernel call chain (every frame named), the in-depth memory-corruption
assessment, and the Apple Security Bounty / Target Flags classification.
Host-only static analysis of `lab/kc/kernel-24A446.decompressed` (A, 27.0.1),
`lab/kc/kernel-24B119.decompressed` (B, 27.2) and
`/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed`
(C, 27.3 beta) against the three panic logs; **no device run** (device
unresponsive since the Nov-17 panic — does not block static work). All three
KCs chained-fixup-decode at base `0xfffffff007004000`.

## Method

`lab/tmp_work/clcd2_panic_b5.py`–`b15.py` (scratch, gitignored; outputs
`b5.out`–`b15.out` alongside), plus `panic_resolve.py`/`panic_resolve.out`
for the `.ips` backtraces (KernelCache-slide unsliding, per-kext
`LC_FUNCTION_STARTS` attribution). Techniques: chained-fixup cell scan over
`__DATA_CONST`/`__DATA` (`__const`/`__data`/`__got`/`__auth_got`), vtable
cell resolution against the 24A446 symbol map, stub-island resolution
(`adrp/add/ldr/braa` → `__auth_got` cell → target), panic-string
`adrp+add` xref scans (targets = string STARTS), and base verification by
twin-head sweep for C. IOReturn mnemonics from the local xnu tree
(`sptm-resources/lab/tmp_work/xnu-12377.121.6/iokit/IOKit/IOReturn.h`).

## F1 — selector pinned: **27**

The IOMFB external-method dispatch table is **runtime-assembled** (stride-24
`IOExternalMethodDispatch` runs do not exist statically — the stride-24 scan
found no run containing the handler cell), so the index cannot be read off a
static table. It is pinned empirically: PoC-confirmed ×3 (three panics, three
slides, all at the same unslid caller), and the Nov-15 instrumented journal
swept sels 0–26 (84 shapes, all `0xe00002c2` `kIOReturnBadArgument`) without
panicking — the first correct-shape sel-27 call is the panic.

The handler cell is statically identified and identical in structure across
all three builds (two cells share the count signature
`scIn=0, stIn=0xFFFFFFFF(VAR), scOut=1, stOut=0`):

| build | twin cell (0x48-struct) | handler (0x10-struct, **ours**) | twin head | handler head |
|---|---|---|---|---|
| A 24A446 | `0x80332d0` → `0x9ac9b04` | `0x80334d8` → `0x9ac9bf4` | `cmp w8, #0x48` | `cmp w8, #0x10` |
| B 24B119 | `0x8040940` → `0x9b06c9c` | `0x8040b48` → `0x9b06d8c` | `cmp w8, #0x48` | `cmp w8, #0x10` |
| C 24C5037i | `0x8063470` → `0x9bd00ec` | `0x8063678` → `0x9bd01dc` | `cmp w8, #0x48` | `cmp w8, #0x10` |

Handler behavior: `ldr w8, [x2, #0x38]` (`args->structureInputSize`), reject
≠0x10 (`kIOReturnBadArgument` 0xe00002c2), then
`[[client+0xd8] vtable slot +0x770](obj, args->task, client, structInput,
&outU32)`; copies out one u32. Device cross-check: row02 sel-27-only run with
a wrong shape (`st=0 so=0 sos=3084`) returned `0xe00002c7`
(`kIOReturnUnsupported`) without panicking — the dispatch entry exists and is
shape-sensitive, exactly as the handler head predicts.

The `[client+0xd8]` object's vtable slot +0x770 is pinned: cell
`vtable for IOMobileFramebufferAP @ 0x802ded0 +0x770` →
`IOMobileFramebufferAP::create_lpr_metadata(task, IOUserClient*, const
_IOMFBKernLPRMetadata*, u32*)` (`0x9a9ad6c`) — and the same cell value is
present in `vtable for IOMobileFramebufferShim @ 0x7e7b868 +0x770`, so the
proxy is the AP or its Shim wrapper; either way the call lands on the same
code. The sibling slot +0x9c8 → `create_lpr_metadata_dcp(..., u64, u32, bool)`
(`0x9aacf4c`) — the DCP-RPC variant reached on the success path.

Struct layout (from the arg-setup at `0x9a9adbc`): `ldr x1,[x22]` /
`ldr w2,[x22,#8]` → `_IOMFBKernLPRMetadata { u64 address; u32 length; u32 pad }`
— both attacker-controlled fields.

## F2 — the complete call chain (all frames named)

```
VTDraw (= SPBYHelper2 helper, uid 501, queue spby.ssh.builtin)
  → _Xio_connect_method → IOUserClient dispatch (kernel 0x9ce774/0x9ce87c)
  → handler 0x9ac9bf4        (IMG kext; sel 27; guard sis==0x10)
  → [client+0xd8]->slot+0x770 = IOMobileFramebufferAP::create_lpr_metadata
        0x9a9ad6c            (-DCP)
      • DCPPowerManager::set_kernel_power_assert(on)   0x9ab8d08
      • DCPLink::allocateDescWithAddressRange(          0x9ab7da4
            link=[self+0x440], addr=meta[0], len=meta[8], dir=3, task)
        - wait_for_service fails → NULL → caller returns
          0xe00002bd kIOReturnNoMemory (graceful, no panic)
        - tail-veneer 0x9ab1154 (ldr x0,[x0,#0x1d8]; b 0x9a94df8)
      → DCPMemoryDescriptor::withAddressRange          0x9a94df8
      → MemDescRelay::withAddressRange                 0x9aab028
        (allocates a RecordTracker record, fills dir=3/addr/len)
      → MemDescRelay::withAddressRangeAligned          0x9aaad04
        (page-alignment handling; error paths log + return, no panic)
      → IOMFB::MemoryDescriptor::withAddressRange      0x9ac33c4
        (stub 0x9abfd00 → cell 0x8030978; wraps
         IOMemoryDescriptor::inTaskWithOptions over the CALLER'S task)
      → map: bl 0x9ab1130 (veneer ldr x0,[x0,#0x190] = [DCPLink+0x190]
             = the DART IOMapper; b 0x9abf6e0 → cell 0x8030668)
      → map_memory_dart                                0x9acdac8  ← panic site
      (success path returns here to 0x9aab18c, then hands the descriptor to
       create_lpr_metadata_dcp via slot +0x9c8 and releases it)
```

Backtrace attribution is exact: the panic header's `caller` is the LR
captured by kernel `panic()` at the stage-5 error block (`bl 0x9ae3560` stub
at `0x9acdd20` → LR `0x9acdd24`, inside `map_memory_dart`), and every
intermediate frame resolved to a named function via per-kext
`LC_FUNCTION_STARTS`.

## F3 — `map_memory_dart`: four failure stages, one unconditional panic

Full body decoded (A `0x9acdac8`, C `0x9bd40cc` — identical skeleton):

| stage | call | DCPUtils.cpp | on failure |
|---|---|---|---|
| 1 | `desc->prepare(direction)` (slot +0xd8) | :26 | **panic** (never returns) |
| 2 | `IODMACommand::create(mapper, …)` | — | — |
| 3 | `cmd->setMemoryDescriptor(desc)` (slot +0x88) | :42 | **panic** (never returns) |
| 4 | `cmd->prepare(0, roundPage(getLength()), 1, 1)` | :49 | **panic** (never returns) |
| 5 | `cmd->genIOVMSegments(&dva, &segs, &count=1)` (slot +0xb8) | :57 | **panic** (never returns) |

Each error block ends in `bl 0x9ae3560` (A) / `bl 0x9be9b78` (C) — a
per-kext authentication stub into the kernel's variadic `panic()`
(A: kernel `0xaa6c4f8`; verified: `mov x6, x30; xpaci x6` at entry — it
captures its own LR as the printed `caller`, then calls the panic core
`0xa233420`, which drives the header printer `0xa233eb8`, owner of the
`"panic(cpu %u caller 0x%lx): "` format string). `panic()` never returns:
there is **no error return anywhere in the function** and no cross-stage
cascade — a failure at stage K panics inside stage K's own block with stage
K's message. The trailing `bl 0x9ae3480` (A) / `bl 0x9be9a98` (C) after the
stage-5 call is compiler-emitted **dead code** (never reached); its *address*
(`0x9acdd24` A / `0x9bd4328` C) is what `panic()` prints as `caller`,
because that is the LR the stage-5 `bl` sets. Corroboration: backtrace
frame [5] = `0xaa6c534` — the return address inside kernel `panic()`
(`bl 0xa233420` at `0xaa6c530`) — and frame [0] = `0xa233eb8`, the header
printer. The earlier "log helper returns → stages cascade" reading
(correction noted in F6) is refuted by this frame evidence.

Observed failure: zeroed struct → descriptor over `(addr=0, len=0)`; stages
1–4 trivially "succeed" on a zero-length descriptor, and
`genIOVMSegments` fails with `0xe00002e8` = **`kIOReturnOverrun`** → panic at
DCPUtils.cpp:57, exactly matching all three logs.

Notably, the caller *already has* an error branch — `MemDescRelay::
withAddressRange` checks the map return at `0x9aab18c` (`cbnz w0 → 0x9aab258`,
which logs line 410 and returns) — but that branch is **unreachable**, because
`map_memory_dart` panics instead of ever returning a non-zero IOReturn. The
panic is the sole failure handler on this path; the one-line fix (return `kr`
instead of panicking) lands in existing error-handling code.

## F4 — memory corruption: **not found** (depth assessment)

Every angle checked statically; no corruption primitive exists on this path.

1. **Whose pages get mapped — caller's own only.** `task` reaches
   `create_lpr_metadata` from `IOExternalMethodArguments.task`
   (`ldr x1, [x2, #0xe8]` in the handler), which xnu sets to the *calling*
   task. The descriptor is built by
   `IOMFB::MemoryDescriptor::withAddressRange` over that task (the
   `inTaskWithOptions` form — confirmed by the stub-resolved constructor and
   the `task==0 → dir|0x10000` option select in `withAddressRangeAligned`).
   `prepare()`/`IODMACommand::prepare` wire the range in-kernel — the caller
   does not need (and cannot supply) a pre-wired descriptor via
   `IOConnectCallStructMethod`, contrary to the draft's interpretation. A
   wireable `(addr, len)` therefore maps **the caller's own VM pages** into
   the DCP DART (the legitimate LPR feature); any unwireable range panics.
   No path maps kernel or cross-task memory.
2. **No OOB in the mapping arithmetic.** `withAddressRangeAligned` handles
   page-offset/length rounding by constructing aligned descriptors
   (`floor(addr)/roundUp(addr+len)` shapes) with explicit cleanup and error
   returns on every allocation failure; nothing index- or length-unsafe.
3. **RecordTracker is bounds-checked and symmetric.** Record ids are capped
   at 0x780 (1920) — `get_available_record`/`get_record_by_id`/
   `toggle_record_id_status` all `brk #0x800` (deliberate abort) on out-of-range
   ids; the destructor clears the table entry (`str xzr`). The record-relay
   internals (`MemDescRelay_RemoteCalls` D450–D454 callbacks) are
   DCP-remote-call surfaces, not user-reachable — no record-id confusion
   primitive from userspace.
4. **No stale state survives the failure.** The panic aborts the entire
   kernel; nothing persists across it. On every non-panic path,
   `create_lpr_metadata` releases/destroys the descriptor (OSSharedPtr-style
   `slot+0x48` release + `slot+8` destructor, PAC-checked) and toggles the
   kernel power assert off. No refcount imbalance, no UAF window.
5. **Success path is the normal LPR feature.** With a wireable range the call
   proceeds to `create_lpr_metadata_dcp` (the DCP RPC) and returns — no
   panic, no corruption surface introduced by attacker-chosen values beyond
   mapping the caller's own pages (by design).

Conclusion: this is an **assertion-style abort**, not a memory-safety bug.
The draft reports' "Memory Corruption: Not found" stands, now with mechanism.

## F5 — build coverage

- **iOS 27.0.1 (24A446)**: panic ×3 on device (slides 0x45cb0000, 0x32770000,
  0x4aa6c000; identical unslid caller `0x9acdac8`/panic-site `0x9acdd24`).
- **iOS 27.2 (24B119)**: statically unpatched — panic strings at
  `0x7872ab7`/`0x78729c6`/`0x7872b19`; twin handler cells
  `0x8040940`→`0x9b06c9c` (`cmp #0x48`), `0x8040b48`→`0x9b06d8c`
  (`cmp #0x10`).
- **iOS 27.3 beta (24C5037i)**: statically unpatched — panic strings at
  `0x788f768`/`0x788f859`/`0x788f8bb`; twin cells `0x8063470`→`0x9bd00ec`
  (`cmp #0x48`), `0x8063678`→`0x9bd01dc` (`cmp #0x10`); fixup base
  `0x7004000` verified by exhaustive sweep (unique candidate in
  0x7000000–0x8300000 whose twin cells land in IMG text with the expected
  heads). C's `map_memory_dart` pinned at **`0x9bd40cc`**
  (LC_FUNCTION_STARTS; all four DCPUtils fmt strings adrp+add-referenced
  from its error blocks at `0x9bd4288`–`0x9bd4324`; panic stub `0x9be9b78`
  ×4 → kernel `0xab93868`, dead trailing call at `0x9bd4328` → stub
  `0x9be9a98` → kernel `0xab92ce4`). The draft deliverables' function
  starts (`0x9acdacc` A, `0x9bd40d0` C) were both +4 off the true
  `LC_FUNCTION_STARTS` entries (bti c skipped) — corrected.

Affected range stands: **27.0.1 – 27.3, unpatched** (static for 27.2/27.3).

## F6 — attribution corrections (applied to the draft reports)

- **VTDraw is not a display task**: the panicked task (pids 347/362/744,
  parentPid 1, csTrustLevel 4) is the **SPBYHelper2 helper process**; its
  procname displays as `VTDraw`. The panicking thread's dispatch queue is
  `spby.ssh.builtin`. All three panics were fired through the helper's
  strsweep runs (uid 501); the compiled Swift PoC is compile-verified
  separately (third log named `…poc…strsweep127` because it fired during the
  sel-0–127 sweep).
- **Warm-up claim softened**: sels 0–26 all return `kIOReturnBadArgument`;
  every confirmed panic followed a full 0–26 sweep, but static analysis shows
  no dependency in the sel-27 path on prior calls (the `[client+0xd8]`
  framebuffer proxy is established by `IOServiceOpen`, not by earlier
  selectors). Necessity is untested (device down).
- **Asm-label fix (corrected twice — final reading)**: the error blocks'
  `bl 0x9ae3560` (A) is an auth-stub directly into kernel `panic()`, which
  never returns and prints its entry LR (`0x9acdd24` at the stage-5 block)
  as the panic-header `caller`; the trailing `bl 0x9ae3480` is unreachable
  dead code. (This supersedes both the draft's original labels
  ("panic_with_format"/"panic(); unreachable") and this document's earlier
  "log helper returns → cascade" reading — the backtrace frame
  `[5] 0xaa6c534` inside `panic()` disproves the cascade.)
- **PoC header comment**: "selector 96" → selector 27 (code already used 27).
- **"Wired IOMemoryDescriptor required" interpretation dropped**: the kernel
  wires the caller's range itself (`prepare()` inside `map_memory_dart`).

## F7 — Apple Security Bounty / Target Flags verdict

Source: security.apple.com/bounty/target-flags/ and /bounty/categories/
(fetched 2026-11-17).

- **Category**: local app → kernel **DoS**. The category tables reward
  *exploitation outcomes* (sandbox escape → kernel $500k etc.), and "to
  qualify for the maximum reward in any category … that exploit must use
  Target Flags where they apply".
- **Target Flags are not capturable on this path.** The flags live in the
  commpage (`_COMM_PAGE_ASB_TARGET_VALUE/ADDRESS` at commpage+0x320/0x328,
  kernel variants +0x330/0x338) and are demonstrated by register control,
  arbitrary read/write, or code execution at crash time. This bug is an
  explicit, deliberate `panic()` — the kernel dies on Apple's own assertion
  path. There is no PC control, no ARW, no attacker-held registers pointing
  at commpage values, and no TCC relevance.
- **Apple's exclusion applies verbatim**: *"we generally do not reward
  NULL-pointer degferences or assertion failures, even if they include
  user-controlled values in other registers."* A user-controlled
  `(addr, len)` pair feeding a `genIOVMSegments` failure into an unconditional
  `panic()` is precisely the assertion-failure class.
- **Verdict: not reward-eligible as-is.** Reportable as an unprivileged,
  deterministic, entitlement-free device-reboot DoS with an unusually clean
  three-build unpatched range (27.0.1–27.3) — worth submitting as a stability/
  hardening report (the fix is a one-line error-propagation change in
  `map_memory_dart`, and the caller's error branch already exists at
  `0x9aab258`), with no bounty expectation.
- **What would change eligibility** (candidates for a follow-up hunt, none
  demonstrated):
  1. A caller context where a mapping failure is *returned* rather than
     panicked (non-DCP mapper paths) leaving a half-constructed
     descriptor/record — the record table is cleared symmetrically on the
     paths we decoded, so this needs a state the panic path never reaches.
  2. Task substitution: `args->task` is the caller's own task; mapping
     another task's pages would require a separate primitive.
  3. Another user-reachable selector that accepts record ids
     (`get_record_by_id`/`toggle_record_id_status` are DCP-remote-only here)
     → record confusion.
  4. Register-control/ARW via a different IOMFB surface for the commpage
     Target Flags (separate hunt entirely).

## Validation

- Every load-bearing VA re-disassembled after `va2fo` segment containment;
  attribution via per-kext `LC_FUNCTION_STARTS` only (no bti heuristics).
- A/B twin cells cross-checked against independent scans (b7 B-side counts
  scan, b9 A-side counts scan) — identical structure.
- C verified by string presence + twin-cell heads + unique base sweep, not
  by symbol map (no symbols available for C).
- Outputs: `lab/tmp_work/panic_resolve.out`, `clcd2_panic_b5.out`–`b15.out`.
- Erratum for future passes: chained-fixup decoding must use base
  `0xfffffff007004000`; "min section address" heuristics (0x815c000,
  0x700d760) are wrong and silently shift every target.

Residual (narrow): B-side `map_memory_dart` VA not pinned (twin-handler +
string evidence sufficient); warm-up necessity and the success-path end-to-end
behavior untested live (device down since the Nov-17 panic).

Deliverables patched this pass (F6 corrections applied 2026-11-17):
`apclcd2-dma-panic-dos/apple_report_clcd2.html` (panic-call-site labels +
caller mechanism, no-cascade wording, warm-up claim softened, 27.2 badge +
evidence row, VTDraw=SPBYHelper2 attribution, verified A/C function VAs in
the version diff, "wired descriptor required" interpretation dropped, fix
note re caller's existing error branch),
`apclcd2-dma-panic-dos/poc_clcd2.html` (same warm-up/label corrections,
raw-LR backtrace with named attribution, verified call chain),
`apclcd2-dma-panic-dos/poc_clcd2_panic.swift` (header comment selector
96 → 27, affected range + warm-up comment).

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE` · uid 501
