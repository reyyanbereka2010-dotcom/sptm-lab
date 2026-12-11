# Sub-report — COW reachability check: does selector 9's `kr = 0xe00002c2` prove the kernel MAPPED and PARSED an app OOL input?

**Date:** 2026-11-27 · **Scope:** host-side static re-derivation only (kernel `kernel-24A446.decompressed`, xnu-12377.121.6 sources, the instrument's own sources). No device was used.
**References checked:** `results/cowtest_device_run_2026-11-27.md`, `results/cow_consumer_VERIFICATION_2026-11-27.md`, `results/sub_cowtest_audit_2026-11-27.md` (independent, reached the same F1 conclusion), `NECPProbe.swift` (scratch tree), `IOKitLib.c`.

> ## VERDICT: **REACHABILITY-UNPROVEN**
> The quoted device run's interpretation is **refuted**: its `0xe00002c2` is returned by the
> **dispatch layer's `checkStructureOutputSize` gate** (`IOUserClient2022::dispatchExternalMethod`,
> `0xfffffff00a9d0774` @ `0xa9d08d8-e0`) because the instrument passed a **0-byte output struct**
> while selector 9's table entry requires **exactly 4** — the handler is never called and the OOL
> descriptor is never mapped. `0xe00002c2` is also producible by three other pre-map checks, so the
> code alone can never carry the claimed meaning. A corrected run (shape fix below) is required
> before "the kernel mapped and parsed app bytes" can be claimed.

---

## 0. The claim under test (quoted)

`cowtest_device_run_2026-11-27.md:16,29-33`: *"sel 9, 8192 B struct input … -> kr=-536870206 … That
is a parse failure: the handler took our descriptor, mapped it, and parsed our bytes in kernel
context. A refusal at the OOL/IPC gate would have returned `0x10000004` (kIOReturnIPCError)
instead."*

Two independent problems with that sentence, both proven below:
1. **`0x10000004` is not `kIOReturnIPCError`** (that is `0xe00002bf`) and is not returned by any path
   of these stubs. `0x10000004` is `MACH_SEND_TIMED_OUT` (mach msg domain) and also a *selector
   value* in unrelated sparM logs the repo has — the instrument's own switch printed it as a guess.
2. **`0xe00002c2` *is* returned before the map** — and for the exact call the instrument makes, that
   is the path that fires (dispatch scope gate, see §2).

---

## 1. What the instrument actually sent (primary source)

`NECPProbe.swift:1158-1162`: `mStruct(conn, 9, p.baseAddress /*8192 B of 0x41*/, 8192, nil, &outCnt)`
with `outCnt = 0` → `IOConnectCallStructMethod(conn, 9, buf, 8192, NULL, &0)`.

`IOKitLib.c:1841-1891` (upstream):
- input: `8192 > sizeof(io_struct_inband_t)` → `ool_input = ptr, ool_input_size = 8192` ✔
- output: `size = *outputStructCntP = 0` → **not** `kIOConnectMethodVarOutputSize`, `0 <= 4096` →
  `inb_output = NULL, inb_output_size = 0`; no OOL output. Routine used: **`io_connect_method`**
  (the var_output branch is only for the magic size).

Kernel-side args built by `is_io_connect_method` (`0xfffffff00a9ce87c`):
`structureInput = NULL-inband/0`, `structureInputDescriptor = <descriptor>, len 8192`,
**`structureOutput = NULL`, `structureOutputSize = 0`, `structureOutputDescriptor = NULL`.**

---

## 2. The exact call chain and where the quoted call exited (all VAs on 24A446)

```
wrapper IOConnectCallStructMethod
 └─ MIG io_connect_method
     └─ is_io_connect_method                        0xfffffff00a9ce87c
         (CHECK cast-fail → 0xc2 @0xa9ce928;  OOL gates → 0xbf @0xa9ce92c)
         └─ callExternalMethod / filter lock        (bl 0xa9ce774)
             └─ IOSurfaceRootUserClient::externalMethod   0xfffffff009c6576c
                 (entitlement bit [client+0x127] → csel regular table 0x8077620)
                 └─ veneer import stub             0xfffffff009c7024c   (b @0xc65794)
                     └─ IOUserClient2022::dispatchExternalMethod   0xfffffff00a9d0774
                          ← **THE QUOTED CALL EXITED HERE** (0xa9d083c, w0 = 0xe00002c2)
                          └─ (never reached) handler  0xfffffff009c5f484
                              └─ (never reached) set_value parser  0xfffffff009c62d10
```

### 2.1 `dispatchExternalMethod` @ `0xfffffff00a9d0774` — the four scope gates

Compiled from `IOUserClient.cpp:6606-6664` (`IOUserClient2022::dispatchExternalMethod`); the
IOSurface kext tail-calls it with `(selector, args, table, count=60, this, NULL)` and matches that
signature exactly. Verified instruction-by-instruction:

| check (source order) | binary | code |
|---|---|---|
| `w0 = 0xe00002c2` preloaded | `0xa9d078c-d0` | — |
| `!dispatchArray` → `sub w0,w0,#6` | `0xa9d0794 → 0xa9d0838` | `0xe00002bc` kIOReturnError |
| `selector >= count` | `0xa9d079c-a0 → 0xa9d083c` | `0xc2` |
| `checkScalarInputCount` (`entry+8`) vs `args+0x28` | `0xa9d07bc-d0` | `0xc2` |
| `checkStructureInputSize` (`entry+0xc`) vs `args+0x40`(descr `getLength`, slot 0xb0) **or** `args+0x38` | `0xa9d07d4-34, 0xa9d0850-58` | `0xc2` |
| `checkScalarOutputCount` (`entry+0x10`) vs `args+0x50` | `0xa9d085c-70` | `0xc2` |
| **`checkStructureOutputSize` (`entry+0x14`) vs `args+0x68`(descr `getLength`) or `args+0x60`** | `0xa9d0874-8e0` | **`0xc2`** |
| `asyncWakePort && !allowAsync(entry+0x18)` | `0xa9d08e4-f0 → 0xa9d083c` | `0xc2` |
| `checkEntitlement` (`entry+0x20`) | `0xa9d08f4+` | `0xc1` |
| all pass ⇒ `(*entry->function)(target, ref, args)` | further on | — |

The quoted call failed **`checkStructureOutputSize`**:

```
0xfffffff00a9d08d8:  ldr  w8, [x2, #0x60]     ; args->structureOutputSize = 0   (instrument sent none)
0xfffffff00a9d08dc:  cmp  x8, x19             ; x19 = [entry+0x14] = 4
0xfffffff00a9d08e0:  b.ne 0xfffffff00a9d083c  ; -> return w0 = 0xe00002c2
```

**Entry 9 bytes (read from the binary)** — regular table `0xfffffff008077620`, entry 9 @
`0xfffffff008077788`: fixup `0x8050bcad02c5b484` (→ handler `0x9c5f484`),
**`si=0, st=0xffffffff (variable), so=0, sto=4`**, reserved/entitlement = 0. `sto=4` is also in the
repo's own generated artifacts (`IOSurfaceRootTableA.swift` row 9, `SvcSweepTable.swift`).

Other OOL-consumer rows (same table, binary-read) — the output size each requires:
`sel 0: si=1 st=var so=0 sto=3176` · **`sel 9: si=0 st=var so=0 sto=4`** · `sel 10: si=0 st=var so=0 sto=var`
· `sel 11: sto=4` · `sel 24: sto=0` · `sel 26: sto=var` · `sel 46: so=2 sto=0` · `sel 47/48: si=1 sto=0` · `sel 54: sto=0`.

### 2.2 `is_io_connect_method` @ `0xfffffff00a9ce87c` — OOL gates (Q2)

| gate (source line) | binary | returns |
|---|---|---|
| `ool_input != 0 && ool_input_size <= 0x1000` (5174-5176) | `0xa9ce9ac: cbz x25` / `0xa9ce9b0: cmp x21,#1,lsl#12` / `0xa9ce9b4: b.ls → 0xa9ce92c` | **`0xe00002bf` kIOReturnIPCError** (w23 preloaded `0x2bf` at `0xa9ce8a0-a4`) |
| `ool_output && (*ool_output_size <= 0x1000 \|\| > 0xffffffff)` (5177-5184) | `0xa9ce9bc-d8` (fused window check; constants `0xFFFFFFFF00001001`, bit-verified incl. the `movn #0xeffe` + `movk #0,lsl#16` pair — see §7 note) | **`0xe00002bf`** |
| CHECK cast fail (macro `IOUserClient.cpp:2391`) | `0xa9ce928: add w23,w23,#3` → `0xa9ce92c` | **`0xe00002c2`** |

`var_output` (`0xfffffff00a9ce2f4`, preloads `w20=0xe00002e7` Underrun / `w22=0xc2`) and async
(`0xfffffff00a9cec0c`, gate at `0xa9ced70-7c`, `sub w22,w22,#3` then `0xa9cef04`) compile the same
source lines — identical gate semantics. (The task's VAs `0xa9ce9f4` / `0xa9ce430` / `0xa9cedb4`
are *mid-function* addresses; true entries: `method=0xa9ce87c`, `var_output=0xa9ce2f4`,
`async=0xa9cec0c`. The "size gate near 0xa9ced78" is async's input gate, same construct as
method's `0xa9ce9b0`.)

**Answers to Q2 (a)(b)(c), for the `io_connect_method` family:**
- **(a) OOL input 8192:** input gate passes (8192 > 0x1000); output gates moot when `ool_output=0`;
  descriptor built with `kIODirectionOut|kIOMemoryMapCopyOnWrite` (`mov w2,#0x20002` @ `0xa9ce9f4`,
  `bl withAddressRange 0xa99ad70`) → reaches the dispatcher.
- **(b) OOL input ≤ 4096:** **`0xe00002bf`** — *not* `0x10000004`. (Requires a hand-built message;
  the stock wrapper sends ≤4096 inband, so the gate is unreachable from the stock API.)
- **(c) no descriptor at all:** gates skipped; `structureInputDescriptor = NULL` reaches the
  dispatcher; handler's inline path applies (see Q1).
- Also pre-handler: two `0xc2`s (cast fail; the four dispatch scope gates + selector bound + async
  flag), one `0xbc` (null dispatch array), `0xc1` (entitlement).

---

## 3. Q1 — full return-code graph of the selector-9 handler (`0xfffffff009c5f484`)

All exits funnel to `0xf584: mov x0,x19; … retab`. `w19` is preloaded `0xe00002c2` at `0xf4a8`.

| # | condition | path (VAs) | returned `w0` | map called? |
|---|---|---|---|---|
| A | `args->structureInputDescriptor == NULL` (`cbz x0` `0xf4b8`) | `0xf52c`: `x21=0`, `x23=args+0x30` (inband), `w2=args+0x38` | | **no** |
| A1 | … and (`x23==0` or `w2 < 13`) (`0xf538-540 → 0xf558 → 0xf584`) | skip parser | **`0xe00002c2`** (preload untouched) | no |
| A2 | … and inband present, `w2 ≥ 13` | `bl set_value 0xc62d10` (`0xf550`) → `w19 = ret` → `0xf584` | parser value (§3.1) | no |
| B | descriptor ≠ NULL → `map` slot `0xe8`, `w1=0x1000` kIOMapReadOnly (`0xf4d8`); NULL result (`0xf4dc → 0xf580`) | `add w19,w19,#6` → `0xf584` | **`0xe00002c8`** kIOReturnVMError | yes, **failed** |
| C | map OK: VA = slot `0x78` of map result (`0xf4fc`); len = slot `0xb0` of descriptor (`0xf520`) | `0xf538: cmp x23,#0; ccmp w2,#0xd … b.lo → 0xf558` | | yes |
| C1 | … and (`VA==0` or `len < 13`) | skip parser → `0xf558` (map release) → `0xf584` | **`0xe00002c2`** (preload untouched) | **yes — post-map, pre-parse** |
| C2 | … and `VA≠0, len ≥ 13` | `bl set_value 0xc62d10` → `w19 = ret` → map release (`0xf55c`, slot 0x28) → `0xf584` | parser value (§3.1) | yes, parsed |

### 3.1 the parser (`0xfffffff009c62d10`, "set_value")

Preloads `w19=0xe00002c2` (`0xc62d38`). First act: `ldr w1,[x1]` — **reads the first 4 bytes of the
parsed buffer (the first touch of the mapped page on the OOL path)** → key lookup `bl 0xc65b28`.
Return set: `0` (worker `0xc4eb90` returns 0, `0xc62e2c-34`), **`0xe00002c2`** (three early rejects:
`0xc62d48`, `0xc62d64`, `0xc62d7c`, e.g. key-lookup NULL), **`0xe00002c9`** kIOReturnInternalError
(worker returns non-zero: `add w8,w19,#7; csel w19,wzr,w8,ne` `0xc62e2c-34`).

**Answer to Q1's key question:** `0xe00002c2` **is** returned on paths that never call `map` — the
null-descriptor path **A1** (reachable only when the caller delivers an inline/no input; not
reachable for an 8192-byte OOL call). On the descriptor path the pre-map producers are gone; the
handler's own non-parser `0xc2` (`C1`) is post-map. `0xf52c` leads to the inline parse (A2) or the
preload (`A1`); `0xf580` leads to `0xc8`, not `0xc2`.

---

## 4. Q3 — which single code distinguishes "reached the handler with a mapped descriptor" from "rejected earlier"?

**There is no unconditional distinguishing code.** `0xe00002c2` is emitted by: (i) the MIG stub's
CHECK cast fail; (ii) the dispatcher's selector-bound and four scope gates; (iii) the handler's
pre-map inline path (`A1`); (iv) the handler's post-map `C1`; (v) the parser's rejections.
`0xe00002bf`'s gates, the cast fail, and all dispatch gates run before any map.

What *is* true, and is the usable result: **for a call whose shape satisfies every non-variable
entry field, the code algebra collapses.** With sel 9 + a 4-byte output + 8192-byte OOL input +
healthy user buffer: (i)-(iv) are all excluded (cast ok; all four scope checks pass; descriptor
non-null; len=8192 ≥ 13 and map-success ⇒ VA≠0), so `0xc2` **can only be the parser** — i.e.
"map succeeded and the kernel read/parsed our bytes". Symmetrically, **`0xe00002c8` is the only
code in the audited chain reachable exclusively after the handler's `map()` call** (single producer:
`0xf580`); `0xe00002c9` and `0` are parser-only. So: no universal code, but a *conditional*
discriminator exists per call-shape, and content-sensitivity (§5) converts it into proof rather
than argument.

---

## 5. Q4 — cheapest device-side discriminator

**Rung 0 (no harness edits beyond choosing a selector): use selector 10.** Row 10 is
`si=0, st=var, so=0, sto=var` — the existing instrument shape (output=0) passes every gate. Any
`0xc2` from sel 10 with an 8192-byte OOL input is then post-map (all pre-handler producers excluded
for that shape), unlike sel 9's.

**Rung 1 (one-line change): sel 9 with `outBuf=[UInt8](4)`, `outCnt=4`.** Every check then passes.

**Rung 2 (the proof — content sensitivity):** run the same shape twice with payloads that differ
only in content, e.g. bytes 0..3 = `0x41414141` vs a **real IOSurface ID** obtained from
`IOSurfaceCreate()` in the same app (the parser's first act is a key lookup on exactly those 4
bytes, `0xc65b28`). Every pre-handler gate is shape/length-only and cannot read our bytes, so **if
the two runs return different `kr`, the kernel read and interpreted app-controlled bytes in kernel
context** — the claim, this time proven. (Only this *first-touch* read is proven by the pair; the
COW-verdict question — stable copy vs skipped copy — remains the next step.)

Expected-code cheat sheet for fixed sel 9 / sel 10 (8192 OOL, shape-valid): `0` = parse+apply
accepted · `0xc2` = parser rejected our bytes (post-map) · `0xc9` = parser's applier failed
(post-map) · `0xc8` = descriptor `map()` failed (handler ran) · `0xbf` = OOL gate (should not
appear) · `0xc1` = entitlement (unexpected) · anything else = record.

**Mandatory controls (each names what would falsify the conclusion):**
- `outCnt=0` same payload → expect `0xc2` (proves the sto gate and that 0-shape/4-shape are
  distinguished — this is the pre-handler control).
- hand-built OOL ≤ 0x1000 → expect `0xe00002bf` (proves the OOL gate, and that its code is not
  `0x10000004`).
- The falsifier for §2 (the run died at sto): if entry 9's `sto` field were 0/variable, or the
  comparison non-exact, the 0-shape call would have reached the handler — checked the instruction
  (`cmp/b.ne`, exact equality) and the raw field bytes (`04 00 00 00` @ `0x80777 9c`).
- The falsifier for "no device run has mapped this": a sel-10/4-byte-sel-9 run returning `0xc8`
  (or a content-dependent code) would *establish* reachability; that run does not exist in the
  repo's logs.

---

## 6. Corrections to standing artifacts

1. `cowtest_device_run_2026-11-27.md:16,29-33`: refuted as above (also the `0x10000004` label is
   wrong; and the "Results" block contradicts the corrected section — see the other audit).
2. `cow_consumer_VERIFICATION_2026-11-27.md`: its five *static* claims reproduce (I re-verified 1,
   2, 4, 5 and the entry bytes; note claim 5's slide correction `0x7004000` — and the entry-9
   fixup `0x8050bcad02c5b484 → 0x9c5f484` confirms the decode). Its device-facing sentence
   ("app-reachable kernel-context OOL consumer is real hardware behaviour") is **not** supported by
   the cited run — for the same reason.
3. The instrument's switch (`NECPProbe.swift:1167-1176`) maps `0xe00002c2 → "the handler RAN…"`,
   `0xe00002bc → "kIOReturnUnsupported/not-ready"` (0x2bc is **kIOReturnError**; Unsupported is
   `0xc7`), and `0x10000004 → "IPC/OOL gate"` (the gate is `0xe00002bf`). The `0xbf` case is absent.
4. The old device log `results/full_blitz_20261104_203040.log:875` shows
   `sel 9 si=0 st=24 so=0 sto=4 sync → 0xe00002c2` — a correctly-shaped **inline** call; that
   `0xc2` is consistent with the parser-on-inband path (no OOL, no map). It is evidence the handler
   runs when the gates pass; it is not evidence for the OOL/map path (its input was ≤ 4096).
5. `lab/kc/dis_va.py`-reported "kernel sites" in the task (`0xa9ce9f4`, `0xa9ce430`, `0xa9cedb4`)
   are mid-function; see §2.2 for the true entries. The `movk x10,#0,lsl#16` in the output gate is
   **not** a no-op (movk *replaces* 16 bits; `movn #0xeffe` sets them to 1s, movk clears them) —
   applying the replacement makes the arm64 constant exactly `0xFFFFFFFF00001001`, identical to
   the macOS x86 twin's `movabs $0xffffffff00000000; orq $0x1001`.

---

## 7. Positive-control / falsifier summary (per the task's requirement)

- "`0xc2` cannot be pre-map for the *quoted* run" (i.e. my refutation): falsified if the dispatcher's
  comparison were not exact, if `sto` weren't 4, or if the wrapper had sent output size 4 despite
  `outCnt=0` — all three checked at instruction/byte/source level (§2.1, §1).
- "`0xc8` only post-map": falsifier = a second 0xc8 producer anywhere in the stub/dispatcher/handler
  chain — none found in the audited ranges (stub returns `0xc2/0xbf`; dispatcher `0xc2/0xbc/0xc1/0xea`;
  handler `0xc2/0xc8` + parser set).
- "no unconditional distinguishing code": falsifier = an exhaustive table of the chain's returns
  showing a code unique to the post-map branch — done above (`0xc8/0xc9/0`, all conditional on
  engineering the right state).
- Residual (not fully excluded): the io_filter_applier callback (only registered by filter components;
  `filterPolicy` for a normal app observed as 0 in the source path) — it could in principle return
  other codes; nothing in the evidence implicates it. Left stated rather than hidden.

## 8. Evidence index

- Handler: `0xfffffff009c5f484` (entry 9 target; fixup `0x8050bcad02c5b484` + slide `0x7004000`).
  Map at `0xf4cc-f4d8` (slot `0xe8`, `w1=0x1000`); VA/len via slots `0x78`/`0xb0`; parser call
  `0xf550`; `A1` `0xf52c-540`; `B` `0xf580` (`+6`); epilogue `0xf584`.
- Parser: `0xfffffff009c62d10`; key read `0xc62d40`; rejects `0xc62d48/64/7c`; `0xc9` `0xc62e2c`.
- Dispatcher: `0xfffffff00a9d0774` (via veneer `0x9c7024c` ← import slot `0x807b170` =
  `0x80110000_039cc774`); sto gate `0xa9d08d8-e0`; exit `0xa9d083c`.
- Table: `0xfffffff008077620`, stride 40; entry 9 `0x8077788` = `si=0 st=0xffffffff so=0 sto=4`.
- Stub: `0xa9ce87c`; preload `0x2bf` `0xa9ce8a0`; input gate `0xa9ce9ac-b4`; `+3` `0xa9ce928`;
  var_output `0xa9ce2f4`; async `0xa9cec0c` (gate `0xa9ced70-7c`).
- Sources: `IOUserClient.cpp` — CHECK macro 2391; `is_io_connect_method` 5133 (gate 5174);
  `dispatchExternalMethod` 6606-6664; `IOKitLib.c` — `IOConnectCallMethod` 1814-1901.
- Artifacts: `results/sub_cowtest_audit_2026-11-27.md` (independent, same F1), `IOSurfaceRootTableA.swift`
  row 9, `SvcSweepTable.swift` sel 9.

**One-line verdict: REACHABILITY-UNPROVEN** — as-run the `0xc2` is a pre-handler dispatch-gate
return (output size 0 vs required 4); no device evidence yet shows the OOL descriptor mapped; fix =
4-byte output on sel 9 (or sel 10 as-is) + content-sensitivity pair for proof.
