# Sub-agent audit — `cowtest` instrument (false-positive / false-negative failures)

**Date:** 2026-11-27 · **Auditor:** sub-agent (independent; not the author of the instrument)
**Verdict: BUGS-FOUND (9 findings).** The instrument's central device claim — *"the selector-9
handler RAN and parsed our OOL payload in kernel context; that is the reachability proof"* — is
**refuted by static analysis of the 24A446 kernel plus a live host control**: the observed
`kIOReturnBadArgument (0xe00002c2)` is returned by the *dispatch size gate before the handler runs*,
because the instrument's call passes **no structure output** while selector 9's table entry requires
**exactly 4 bytes** of structure output. Two verdict-logic bugs render failures as measured negatives,
one more renders after-side read failures as "all counts flat", and the `mach_make_memory_entry_64
kr=4` failure is an argument bug (`entry_size = 0`), not a kernel refusal. The device-run report is
internally inconsistent: its headline "Results" block is the *pre-correction* output and contradicts
its own corrected section.

Everything below is grounded in: the instrument sources, the two report files, `lab/cowtest_run.sh`,
`kernel-24A446.decompressed` (disassembly + dispatch tables), the lab's own copies of the Apple
sources (`~/sptm-resources/lab/tmp_work/iok/IOUserClient.cpp`, upstream `IOKitLib.c`, `vm_memory_entry.c`),
the team's own generated tables (`IOSurfaceRootTableA.swift`, `SvcSweepTable.swift`), the existing
device selsweep data (`results/iokit_selsweep_nondisplay_2026-11-06.txt`), and three host-side
controlled probes run for this audit (`~/.hermes/cache/scratch/cowtest_audit/probe1..4`).
No file was modified except this report.

---

## Top 3 findings (details below)

1. **F1 — the reachability proof is invalid.** The instrument's IOSurface call shape (input struct,
  **zero-size output**) is rejected by `IOUserClient2022::dispatchExternalMethod`'s
  `checkStructureOutputSize == 4` check on selector 9 → `0xe00002c2`, **handler never invoked, OOL
  input never mapped/parsed**. The instrument prints "the handler RAN … reachability proof"; both
  docs repeat it. Fix: pass a 4-byte output buffer.
2. **F2/F3 — verdict logic:** candidate-operation failures (`ownImageEntry` failed `kr=4` — which is
  what actually happens; probe dlopen/dlsym/open failures; rejected probe call) and after-snapshot
  read failures are **not** consulted by the verdict, so "all counters flat — this candidate set
  does not reach copy-on-read" can be printed for situations where nothing was measured / the
  strongest candidate never executed.
3. **F4 — `ownImageEntry` calls `mach_make_memory_entry_64` with the size argument = 0**, which is
  an in/out parameter that must hold the requested size; the kernel returns
  `KERN_INVALID_ARGUMENT (4)` before any permission check. Host probe: same call with a proper
  size succeeds over the identical read-only MAP_PRIVATE signed-binary mapping. The device-run
  report's "refused" reading is a misdiagnosis. Fix: `entrySize = mach_vm_size_t(size)`.

---

## Q1 — masking / lying bugs in the `CowTest` block (whole block checked)

### F1 (critical) — the IOSurface probe's call can never reach the handler; the "handler RAN" text is false

* **Code:** `NECPProbe.swift:1158-1162` builds the call as
  `mStruct(conn, sel, in, nbytes, nil, &outCnt)` with `outCnt = 0` (1159). The switch text at
  `1167-1170` asserts for `0xe00002c2`: *"the handler RAN and rejected our (all-0x41) payload …
  That is the reachability proof: a malformed 8 KB OOL payload was parsed in kernel context"*.
* **What's actually true (24A446):** the regular dispatch table at `0xfffffff008077620` entry 9
  (`0xfffffff008077788`) is `[checkScalarInputCount=0, checkStructureInputSize=0xffffffff,
  checkScalarOutputCount=0, checkStructureOutputSize=4]`, function fixup →
  `0xfffffff009c5f484` (the handler the task names). `IOSurfaceRootUserClient::externalMethod`
  (`0xfffffff009c65768`) tail-calls the shared dispatcher (`0xfffffff00a9d0774`, via the veneer
  `0x9c7024c`). That dispatcher enforces **exact equality** on every non-`0xffffffff` field and
  returns `kIOReturnBadArgument (0xe00002c2)` on mismatch *before* calling the method function:
  ```
  0xfffffff00a9d08d8:  ldr  w8, [x2, #0x60]   ; args->structureOutputSize  (0 for our call)
  0xfffffff00a9d08dc:  cmp  x8, x19           ; x19 = checkStructureOutputSize = 4
  0xfffffff00a9d08e0:  b.ne 0xfffffff00a9d083c ; -> return w0 = 0xe00002c2
  ```
  The instrument's call has `structureOutputSize = 0` (lib source: `IOKitLib.c` — with
  `outputStruct == NULL`, `inb_output_size = 0`), so the very first check it fails **is** the
  output-size gate. Consequences: the OOL input descriptor is created and released but **never
  mapped into kernel_task** and **no page of the payload is ever faulted** — the "consumed in
  kernel context" claim is not just unproven, it is contradicted by the call shape.
* **Independent agreement inside the repo:** the team's own generated tables say the same thing —
  `IOSurfaceRootTableA.swift:14` (`Row(si:0, st:-1, so:0, sto:4, …)`) and `SvcSweepTable.swift:92`
  (`Shape(sel:9, si:0, st:-1, so:0, sos:4)`) both encode `sto=4`. The instrument simply didn't use
  its own table.
* **Live control (macOS 27.2.1, same dispatcher semantics):** probe sweep — selector 19
  (`s_log`, table `[0,-1,0,0]`) returns `0xe00002bd` (handler code) **only** with a 0-byte output,
  and returns the bare dispatch code `0xe00002c2` for 4/8/12/16/32/40/64/256-byte outputs. Device
  selsweep data shows matched sizes reaching handlers on the actual target OS
  (`iokit_selsweep_nondisplay_2026-11-06.txt:44-49`: sel 6 sos=3176 → `0xe00002bd`; sel 13
  sos=40 → `0x00000000`). Wrong output size ⇒ pre-handler `0xc2`; right size ⇒ handler runs.
* **Would have shown a bug if wrong:** if the dispatcher compared with `>=`/`!=`-with-zero-skip,
  or if the entry's `checkStructureOutputSize` were `0`/`0xffffffff`, the call would have passed
  the gate; checked the actual instructions (`cmp/b.ne`, `cmn #1` sentinel skip) and the fields
  read from the file bytes, plus the source. All three say exact equality.
* **Fix (report only):** supply the required output struct, e.g.
  ```swift
  var outBuf = [UInt8](repeating: 0, count: 4)   // sel 9's table requires sto == 4
  var outCnt = outBuf.count
  let rc = input.withUnsafeBytes { p in
      outBuf.withUnsafeMutableBytes { o in
          mStruct(conn, sel, p.baseAddress, nbytes, o.baseAddress, &outCnt)
      }
  }
  ```
  and update the text: with the correct shape, `0xc2` then *does* mean "reached the parse"
  (`0xc8` = descriptor `map()` failure; `0xbf` = OOL gate; `0xc1` = entitlement; success = accepted).
* **Also note the cross-tool inconsistency this exposes:** `selsweep` (SSHServer.swift:4594)
  throws away **every** `0xc2` result as "not reached", while the same code is presented as
  "handler ran" in the cowtest docs. Both are assumptions; neither code alone proves either.

### F2 (high) — verdict ignores whether the candidate operations actually ran

* **Code:** `run()` executes `ownImageEntry()` and `iosurfaceOOLProbe()` at `1199-1204` but the
  verdict at `1217-1225` looks only at the counters. `ownImageEntry().ok` is never read; the
  probe's lines (dlopen/dlsym/open failures, rejection codes) are never read.
* **What it would falsely report:** with readable counters, today's device run (own-image entry
  `kr=4` — the intended operation never happened; probe rejected pre-handler) plus unchanging
  counters prints *"cowtest: all counters flat — this candidate set does not reach copy-on-read"* —
  a measured negative for a candidate set that **never executed its intended work**. Same masking
  class as the `?? 0` bug that was fixed: a failure rendered as a normal/negative value.
* **Fix:** record execution outcomes (`ownImageEntry.ok`; probe error-return vs call-made) and make
  the verdict a three-way: NO VERDICT (read failures) / NOT EXECUTED (candidates failed) /
  measured (moved | flat). The probe's "reached the handler" state (F1 fix) is the one that may be
  claimed as executed.

### F3 (high) — `readable` is computed from the baseline snapshot only; after-side failures print as "flat"

* **Code:** `readable` at `1190-1191` is set from `before` only. `after = snapshot()` at `1206`.
  In the delta loop (`1208-1212`) an after-side `nil` prints `delta … = n/a (unreadable)` and
  `continue`s — `moved` stays false while `readable` stays true, so at `1221-1224` the verdict is
  **"all counters flat — this candidate set does not reach copy-on-read"**. That is the exact
  failure mode the code comment at `1047-1049` says must never happen.
* **What it would falsely report:** a measured "flat" negative when the second read failed.
* **Fix:** `readable` must consider both snapshots, e.g. set a flag inside the delta loop on any
  `nil` and route to the NO VERDICT branch.
* **Checked for positive-control:** the asymmetric cases — (before✗, after✓) → NO VERDICT (correct);
  (before✓, after✗) → false "flat" (this bug); (only one of three readable at baseline) →
  `readable=false` because the loop at 1191 covers all three names → NO VERDICT (correct, if
  over-broad in wording: it says "the counters could not be read" although two were). So the
  "what if only one fails" question: **baseline side is correctly conservative (all three are
  checked); the after side is not checked at all.**

### F4 (high) — `ownImageEntry`: `mach_make_memory_entry_64` size-in argument is left at 0 → guaranteed `kr=4`

* **Code:** `NECPProbe.swift:1087-1093`: `var entrySize: mach_vm_size_t = 0` is passed as `&entrySize`
  and **never set to the requested size**. `size` is an **input/output** parameter (requested size
  in, actual size out). Argument order/types/protection are otherwise correct
  (`target_map, &size, offset(=address), VM_PROT_READ, &entry, 0`).
* **Kernel behaviour:** with `*size == 0` the memory-entry path returns `KERN_INVALID_ARGUMENT`
  before any permission or mapping checks — upstream `osfmk/vm/vm_memory_entry.c`
  (`mach_make_memory_entry_share`: `if (VM_SANITIZE_UNSAFE_IS_ZERO(*size_u)) … KERN_INVALID_ARGUMENT`;
  the share path is the one taken when `parent_entry == NULL`), consistent with the observed `kr=4`.
* **Host control** (probe1, exact same call shape, read-only `MAP_PRIVATE` mapping of an
  ad-hoc-signed executable, i.e. the same situation as the device):
  ```
  (a) size-in=0      -> kr=4 ((os/kern) invalid argument) entry=0 entrySize-out=0
  (b) size-in=33880  -> kr=0 ((os/kern) successful) entry=0xa03 entrySize-out=49152
  ```
  Same on `/bin/ls`. So it is **not** the kernel refusing a read-only/code-signed mapping — the
  call was simply malformed. (Device-side retry with the fix is the remaining check; nothing in
  the evidence suggests a sandbox/policy refusal for the fixed call.)
* **Fix:** `var entrySize: mach_vm_size_t = mach_vm_size_t(size)` before the call (and, for honesty,
  print `entrySize` — the argument that was wrong — in the error string at `1095`, which currently
  prints the *file* size instead).
* **Doc impact:** `cowtest_device_run_2026-11-27.md:60-65` says the call "over a read-only
  MAP_PRIVATE mapping … is refused" and calls it "my bug, side path". It is their bug, but the
  mechanism is the zero size argument, not a refusal of the mapping; fix the instrument and the
  wording.

### F5 (medium) — wrong `kern_return` → name mappings in the probe switch (and the docs repeat one)

* `NECPProbe.swift:1173-1174`: `case 0xe00002bc` labelled *"kIOReturnUnsupported/not-ready at
  dispatch"* — `0xe00002bc` is **kIOReturnError**; kIOReturnUnsupported is `0xe00002c7`.
  What it would falsely report: a real general error rendered as a dispatch/not-ready condition.
* `NECPProbe.swift:1175-1176`: `case 0x10000004` labelled *"IPC/OOL gate error"* — `0x10000004` is
  the Mach transport error `MACH_SEND_TIMED_OUT`; the actual OOL gate in `is_io_connect_method`
  returns **kIOReturnIPCError = 0xe00002bf** (verified in the 24A446 binary at
  `0xfffffff00a9ce9b0-b4`: `cmp x21,#0x1000; b.ls → 0xa9ce92c (return w23 = 0xe00002bf)`, and in
  `IOUserClient.cpp:5067-5068`: `if (ool_input && (ool_input_size <= sizeof(io_struct_inband_t)))
  return kIOReturnIPCError;`). `0xe00002bf` has **no case**, so a real gate rejection would print
  the generic default line and refer the reader to the wrong codes above.
  `results/cowtest_device_run_2026-11-27.md:31` repeats the wrong pair verbatim ("0x10000004
  (kIOReturnIPCError)").
* Fix: replace the case with `0xe00002bf`; relabel `0xe00002bc` = kIOReturnError; add `0xe00002c8`
  (the handler's `map()` failure: `add w19, w19, #6` at `0x9c5f580`), and `0xe00002c1` label is
  already right.

### F6 (medium, docs) — `cowtest_device_run_2026-11-27.md` is internally inconsistent; a pre-correction claim is still standing

* The **headline "## Results" block (lines 10-21)** still shows the *pre-fix* output:
  `baseline … = 0` ×3, `delta … = +0` ×3, `conn=8975`, `size=2821296`. This **directly contradicts**
  §2 (lines 36-49: `UNREADABLE (errno 1)`, `NO VERDICT`) and the correction note (lines 51-58:
  *"An earlier revision of this file claimed the opposite — that the counters read fine and showed
  `0`. That was my bug"*). It also doesn't match the actual run in the task (conn=24347,
  size=2820960, unreadable ×3). This is the third standing wrong claim: corrected in prose,
  left standing in the block a reader sees first. Fix: replace the block with the corrected
  transcript and add a "superseded" marker to the old one if it must be kept.
* Additionally still standing (not addressed by the corrections): §1 lines 29-33 and the table
  (line 86) assert *"the handler took our descriptor, mapped it, and parsed our bytes in kernel
  context"* / *"≥4096 B OOL structure input reaches the selector-9 handler and is parsed in kernel
  context — proven (device)"* — **refuted by F1** (the call dies at the dispatch output-size check;
  no mapping occurs). The table's "counters flat" phrasing (line 87) is also unproducible now
  (unreadable counters yield NO VERDICT, never "flat").
* Fix: downgrade those rows to "not shown — the probe's call shape must first pass the dispatch
  size check (see audit F1)".

### F7 (medium, docs) — `cowtest_instrument_2026-11-27.md` claims more than the code supports

* Lines 56-59: *"the instrument's second observable survives … reachability, via the kr returned
  by the IOSurface call … A malformed 8 KB OOL payload answered with kIOReturnBadArgument proves
  the handler ran and parsed client OOL memory"*. As of the current code this is **not** true
  (F1): the kr it can return for this call is the dispatch gate's `0xc2`, and no call shape the
  instrument can issue distinguishes that from a parse failure. Also "kIOReturnUnprivileged" is not
  a constant (kIOReturnNotPrivileged, `0xe00002c1`).
* Lines 33-40: *"CTLFLAG_RD, so an unprivileged app can read them"* — explicitly withdrawn in the
  UPDATE below it (lines 50-54), which is acceptable practice, but the withdrawal depends on the
  reader reaching line 50. Consider striking the clause in place.
* Lines 76-83 ("Interpretation"): still frames counter deltas as the readout ("any counter moves…",
  "all flat → a real negative…") without pointing out that on-device these can never fire (and,
  per F2/F3, that "flat" would additionally be reachable by measurement accidents). Line 81-83's
  "must show flat on 27.0.1 and non-flat on 27.2+" claim is also affected by F2: with the current
  code, a pre-handler rejection on 27.0.1 would *also* show flat (non-execution), so even a fixed
  oracle could not attribute flatness to the predicate without F1/F2 fixes.
* **Answer to "does the instrument measure what the docs claim":** the *counters cannot be used*
  half is supported (code + device agree; the fixed `read()` is correct — see §"checked, no bug"
  below). The *reachability half* is **not** supported by the code as written; wording included,
  the doc overclaims the surviving observable. The accurate statement is: "reachability is not yet
  demonstrated by any device evidence; the probe must first pass the dispatch size check."

### F8 (low) — wiring surface nits (outside the enum, same instrument)

* `SSHServer.swift:9046-9085` (`cmdSysctl`, used by `lab/cowtest_run.sh` steps 4/6): still prints
  **"unknown oid (errno 1)"** for an EPERM-denied sysctl (line 9065) — the doc itself explains
  errno 1 = EPERM ≠ ENOENT; the command's wording teaches the wrong diagnosis. The comment at
  `9048-9051` additionally states *"a direct read succeeds (e.g. vm.copied_on_read_kernel_map)"* —
  contradicted by the device evidence (cowtest's own direct `sysctlbyname` gets errno 1) — a
  stale claim inside the tooling.
* `lab/cowtest_run.sh:101` repeats the "unknown oid" wording in HOW TO READ.
* Help text (`SSHServer.swift:474-478`) describes only snapshot + own-image-entry; it omits the
  IOSurface probe (the part that produced the observed output) and does not say that a failed
  read yields NO VERDICT.

### F9 (low) — measurement-design nits

* The three counters are **global** (any process's copy-on-read moves them); a delta pair around
  one call cannot attribute movement to these candidates. The verdict text "at least one candidate
  reached a copy-on-read path" overstates what a delta proves. (Moot while unreadable; matters if
  ever made readable.)
* `cowtest <anything-not-"counters">` silently runs the operations (`run()` at 1199); no arg
  validation.
* `ownImageEntry` `fstat` branch (`1077`) prints no errno.
* `moved` is set by any nonzero delta including negative ones (`1214`), which would also print
  "reached a copy-on-read path".

### Checked and found NOT buggy (positive-control notes)

* `read()` (`1050-1056`) now returns `(nil, errno)` on failure and `render()` (`1064-1067`) prints
  `UNREADABLE (errno N)`; `run()`'s baseline warning (`1192-1196`) and the NO-VERDICT branch
  (`1217-1220`) correctly fire when the baseline is unreadable — matches the observed device output.
  Check that would have shown a bug: any `?? 0` or `(rc==0 ? v : 0)` remnant in the block — none.
* The previously known three bugs (Int32 case overflow, duplicate case, `?? 0`) are indeed fixed;
  the switch now casts `UInt32(bitPattern: rc)`.
* The 4096 OOL-threshold statement in the code comment (`1110-1111`) is correct: `IOKitLib.c`
  sends structure input **inband for ≤4096, as OOL address+size for >4096**; and the kernel-side
  gate `ool_input_size <= 4096 → kIOReturnIPCError` is real (binary + source, cited in F5).
  Check that would have shown a bug: threshold off-by-one (`<` vs `<=`) — source shows `<=` for
  inband, and gate `<=` rejects; both match the comment.
* The probe uses the stock `IOConnectCallStructMethod` (`1134`, dlsym) — confirmed; its OOL region
  is the caller's own anonymous heap buffer — not file-backed, not code-signed (the lib passes the
  original pointer as `ool_input`, `IOKitLib.c:1841-1849`). So the instrument's "control case is
  non-code-signed" description is accurate *about the buffer*; it just never gets tested (F1).
* The static consumer claim the instrument is built on **reproduces independently**: selector 9's
  handler `0xfffffff009c5f484` does `desc = args+0x40; m = desc->map(0x1000 /* kIOMapReadOnly */);
  va = m->getVirtualAddress(); if (va && len>=13) set_value(this, va, len, args+0x58)` — i.e. the
  OOL descriptor is mapped into kernel context when the method actually runs. (This validates the
  *static* part of `cow_consumer_VERIFICATION_2026-11-27.md` claim 2; what fails is only the
  device "proof" built on the bad call shape.)

---

## Q2 — "counters cannot be used; reachability is what survives": supported?

Half. Counters: supported (device EPERM for all three, code now honest). Reachability: **not
supported as implemented** (F1/F7). The surviving-observable sentence in
`cowtest_instrument_2026-11-27.md:56-59` should be corrected to say the call shape must include a
4-byte structure output for selector 9 before any `kr` can be interpreted as "reached".

## Q3 — does the IOSurface probe exercise the OOL path? Can it fail before the handler?

* Input size vs threshold: yes, 8192 > 4096 ⇒ the message is sent as an **OOL structure input**
  (`IOKitLib.c` inband/OOL split); the code comment's threshold is right.
* Stock `IOConnectCallStructMethod`: yes (dlsym'd, `1134`); buffer is the app's anonymous array.
* **Can it fail before the handler? Yes — and for the call as written, it does.** Failure stages on
  24A446 and their returns (all verified in binaries/source):
  1. `is_io_connect_method` `0xfffffff00a9ce87c`: client lookup fails → `0xe00002c2`
     (`0xa9ce8a8 → 0xa9ce928`; matches the `CHECK(...) → kIOReturnBadArgument` macro in
     IOUserClient.cpp:2391); scalar-OOL range validation fails → `0xe00002bf`
     (`0xa9ce9c0-d8`); **OOL input gate `ool_input_size ≤ 0x1000` → `0xe00002bf`**
     (`0xa9ce9b0-b4 → 0xa9ce92c`).
  2. Dispatcher `IOUserClient2022::dispatchExternalMethod` `0xfffffff00a9d0774` (reached through
     the veneer `0x9c7024c` ← `IOSurfaceRootUserClient::externalMethod` `0x9c65768`): selector ≥
     count → `0xc2`; **any of the four field checks exact-mismatch → `0xc2` (this is where the
     instrument's call exits: structureOutputSize 0 ≠ 4 at `0xa9d08d8-e0`)**; async flag misuse →
     `0xc2`; entitlement fail → `0xc1`; null function → `0xe00002ea`-class.
  3. Handler `0x9c5f484` (only if 2 passed): `desc->map()` fails → `0xe00002c8`
     (`0x9c5f580`); `va == 0 || len < 13` → `0xc2` **without calling set_value**
     (`0x9c5f538-558`); otherwise returns whatever `set_value` (`0x9c62d10`) returns for the
     parsed bytes.
  ⇒ `0xe00002c2` is produced both **before** and **inside** the handler; the single code can never
  prove "handler ran". With the F1 fix (4-byte output), a `0xc2` excludes the dispatch gate for
  this entry and the message about parse-vs-gate becomes meaningful. The `0xe00002c2` in the
  actual device output is the stage-2 output-size rejection, with the handler **not** reached and
  the payload **not** mapped.

## Q4 — `mach_make_memory_entry_64 kr=4`: call wrong, or kernel refusing?

The call is wrong: `entry_size` is an **in/out** parameter and the code leaves it 0; the kernel
returns `KERN_INVALID_ARGUMENT` for a zero size before any permission/protection/MAP_PRIVATE check
(F4). Argument order, types and `VM_PROT_READ` are fine. Fix: set the requested size into
`entrySize` before the call; host probe shows the same mapping then yields `kr=0` and a valid
entry (entry size out rounded). Nothing in the evidence supports a policy refusal; a device retry
with the fix is the remaining confirmation step.

---

## Method / positive-control summary (what backs the "no bug" calls)

* Table fields and handler address: decoded from the on-disk table bytes with the chained-fixup
  base `0xfffffff007004000`; fixup target for entry 9 reproduces the task's stated handler VA
  `0xfffffff009c5f484`; cross-checked with the team's own generated tables (three independent
  sources agree).
* Dispatch semantics: read from 24A446 instructions, the lab's local Apple source
  (`IOUserClient.cpp:6600-6700`) and a live kernel control (host probe4: handler code vs `0xc2`
  inversion on output size). Would have falsified the finding: any non-equality comparison or
  zero-skip in either.
* Message contents for the instrument's call: read from upstream `IOKitLib.c` (lines 1841-1975)
  and mirrored by reproducing the identical call on the host (probe2).
* Verdict-logic bugs: full read of `run()` and a hand-traced truth table of read-state ×
  operation-state; nothing outside the counters is consulted by the verdict (checked all returns).
* `entrySize` finding: upstream `vm_memory_entry.c` zero-size guard + host probe1 (both call
  variants). Would have falsified: a `size-in=0` success, or a failure of the corrected call.
* Device-side statements are static/host-reproduced only — the phone was not run by this audit.

## Files created by this audit (scratch only)

`~/.hermes/cache/scratch/cowtest_audit/{k.py, table2.py, b170.py, refs.py, probe1.c, probe2.c,
probe3.c, probe4.c, src/{vm_user.c, vm_map.c, vm_memory_entry.c, IOKitLib.c}}` — analysis helpers
and host probes; nothing in `sptm-lab`, the instrument tree, or the docs was modified.

---

**VERDICT: BUGS-FOUND** — F1 (device reachability proof invalid; call shape must pass the dispatch
size gate), F2/F3 (verdict prints measured negatives for failed/unread situations), F4
(`entrySize=0` → `kr=4`, with fix), F5 (wrong kern_return labels + missing `0xe00002bf` case), F6
(device-run report's stale Results block contradicts its corrections; standing "handler ran"
overclaims), F7 (instrument doc overclaims the surviving observable), F8/F9 (wiring/measurement
nits).
