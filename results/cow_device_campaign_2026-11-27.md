# COW lead — device status after the first real experiment campaign (2026-11-27 late)

Device: iPhone14,6, iOS 27.0.1 build 24A446, app `com.sptm-lab.SPBYHelper2` (sandboxed, uid 501).
Everything below is measured on the device unless marked otherwise.

## What is now solid

1. **The flaw is real** (binary, both builds): the copy-on-read predicate in 24A446 returns 0 for any
   *code-signed* object before the kernel-pmap test can be reached; 24B119 and 24B156 hoist that test
   (`cmp x1, &kernel_pmap_store`) so code-signed objects on the kernel pmap DO get the copy. Verified
   instruction-by-instruction by me in all three kernels.

2. **The driver is reachable** — `IOSurfaceCreate()` succeeds from this sandboxed app
   (`id 0x10, 64x64, BGRA`), i.e. the app *can* drive `IOSurfaceRootUserClient`. Some selectors also
   answer to direct calls (selsweep: sel 13, sel 19 → `0x00000000`).

3. **The ordinary API cannot reach the out-of-line path.** With any structure input >4096 bytes,
   `IOConnectCallMethod` / `IOConnectCallStructMethod` return `kIOReturnBadArgument` client-side for
   *every* selector, and selsweep's extended size ladder confirms the >4096 rungs do not reach the
   driver (`12 calls, 10 reached` — the two new rungs are the two that did not). So the OOL form is
   **not** reachable through the public API at all; it needs a hand-built `io_connect_method` message.

4. **My hand-built messages kill the app**, reproducibly. A crash-proof journal shows the death is
   *inside `mach_msg`*, not before it:

   ```
   v0: start
   v0: conn=21347
   v0: send size=28 buffer=1024
   v0: about to call mach_msg        <- died here, no further line
   ```

   Control: a plain self-send (`v3`, to a receive port the app created, no IOKit involved) returns
   `kr=0` and the app survives. **So `mach_msg` usage is correct; the message content is malformed.**
   Both a descriptor-less message and a complex one with one port descriptor die, so the layout —
   not the presence of a descriptor — is what is wrong.

5. **`io_connect_method` message id = 1032** by derivation from `osfmk/device/device.defs` routine
   order (index 64 → 1000 + (64-32)); `io_connect_method_var_output` = 1039. The id is a candidate:
   the kernel's `#if` conditionals can shift the index, and this needs confirmation on-device.

## What is NOT established

- **Whether the kernel maps/parses app out-of-line memory at all on this device.** The earlier
   "handler ran" reading of `kr=0xe00002c2` was **wrong**: every selector returns that same code,
   including one with no inputs, so it is a rejection, not a parse outcome. That claim is withdrawn.
- The copy-on-read measurement is therefore **inconclusive**, not negative: the oracle
  (`cow_faults` via `host_statistics64`, which IS readable and quiet at ~1 per 5 s) has no positive
  control yet because no call has been shown to map anything.

## UPDATE — out-of-line delivery WORKS for an app, and IOSurface was the wrong door

A full `selsweep` across 25 services with the size ladder extended past 4096 settled several things
that the earlier static analysis got wrong:

```
AppleKeyStore   si=0 st=VAR[4097] so=0 sos=0 -> 0x00000000     <- SUCCESS at 4097 bytes
AppleKeyStore   si=0 st=VAR[8192] so=0 sos=0 -> 0x00000000     <- SUCCESS at 8192 bytes
IOSurfaceRoot   si=0 st=VAR[8192] so=0 sos=0 -> 0xe00002bd     <- rejected
```

1. **An app CAN deliver an out-of-line structure input larger than 4096 bytes, and the kernel
   accepts and processes it** — demonstrated, returning `kIOReturnSuccess`, on
   `AppleKeyStore` **selector 0**. This is the "the kernel takes memory the app owns" half, on real
   hardware. My earlier claim that the stock API cannot carry >4096 B was **wrong**; the corrected
   picture is that it can, and `IOKitLib` passes the caller's *pointer* as `ool_input`
   (`if (inputStructCnt > sizeof(io_struct_inband_t)) ool_input = inputStruct;`), after which
   `io_connect_method` builds
   `IOMemoryDescriptor::withAddressRange(ool_input, ool_input_size, kIODirectionOut|kIOMemoryMapCopyOnWrite, current_task())`
   (`IOUserClient.cpp:5072`).

2. **IOSurfaceRoot rejects the out-of-line form** (`0xe00002bd`), even though it accepts the same
   selectors with sizes up to 0x400. So the static "consumer found" pick — which rested on the
   IOSurface map sites — is **not reachable through this mechanism**. The consumer hunt needs redoing
   against services measured to accept >4096, not against map sites in a service that rejects them.

3. **`cow_faults` is readable, quiet (~+1 per minute idle) and shows NOTHING for this path:**
   12 successful 8192-byte out-of-line calls to the accepting selector produced **delta = 0**.

   Why that need not be a contradiction: the copy-on-read predicate is consulted for a fault that
   resolves down a *shadow chain*; a plain delivery of an app's own buffer maps to that same top
   object, so the predicate returns early (`top_object == cur_object`) and no protective copy is
   required. **A simple OOL delivery is therefore the wrong shape to make the predicate fire** — the
   region has to be *shared* (a shadow/forked or otherwise chained object) for the code-signed branch
   to be reached at all. That is a design constraint the previous reasoning missed.

## Revised next steps

1. Re-run the consumer hunt against the services that *measured* as accepting >4096 inputs, and check
   which of them parse the OOL bytes in kernel context.
2. For the copy question, deliver a region that is genuinely **shadowed** (e.g. pages written after a
   file-backed mapping, or a forked child's pages) rather than the app's own clean buffer, so the
   predicate is actually consulted.
3. Keep `cow_faults` as the oracle — it is the only working measurement instrument on this device —
   but require a **positive control** (a delivery that provably pays a copy) before believing a flat
   reading.

## UNLOCK — a well-formed way to send an inband AND an out-of-line input in ONE call

The public API can never express this: `IOKitLib` picks one by size
(`if (inputStructCnt <= sizeof(io_struct_inband_t)) inb = buf; else ool = buf;`). But the kernel
routine has both as separate parameters, so the only question was how to reach the wire with both set.

What was tried and what each attempt proved:

1. **Hand-built `mach_msg`** — DERIVED the layout from IOKit's own `_io_connect_method` disassembly
   (`/System/.../dyld_shared_cache_arm64e` → extract IOKit → `llvm-objdump`):
   ```
   +0x00 mach_msg_header_t   bits = MACH_MSGH_BITS(COPY_SEND, MAKE_SEND_ONCE) = 0x1513
   +0x18 8 bytes             (not yet identified)
   +0x20 uint32 selector
   +0x24 uint32 scalar_inputCnt
   +0x28 uint64 scalar_input[16]        (8*cnt bytes)
   +0x28+8cnt        uint32 inband_inputCnt
   +0x2c+8cnt        char   inband_input[]      (round_up(size,4) bytes, <= 4096 enforced client-side)
   +0x2c+8cnt+alen   uint64 ool_input           (a plain ADDRESS in our task)
   +0x34+8cnt+alen   uint64 ool_input_size
   +0x3c+8cnt+alen   uint32 inband_output capacity
   +0x40+8cnt+alen   uint32 scalar_output capacity
   +0x44+8cnt+alen   uint64 ool_output
   +0x4c+8cnt+alen   uint64 ool_output_size
   total = 0x54 + 8*cnt + alen ; msgh_id = 0xb31 (2865) on macOS 27.2
   ```
   Sending it by hand is blocked on macOS 27 by a **mach port guard** (`EXC_GUARD`,
   `INVALID_OPTIONS on mach port 0`) — so this route is NOT pursued further.

2. **Calling IOKit's private `_io_connect_method` directly** — WORKS, and is now validated:
   - It is a *local* symbol, so `dlsym` cannot find it. It IS findable by byte signature:
     `68 a2 82 52 e8 5b 02 29 e9 0f 40 b9` (`mov w8,#0x1513; stp w8,w22,[sp,#0x10]; ldr w9,[sp,#0xc]`),
     then walk back <= 0x400 bytes for the prologue
     `7f 23 03 d5 fc 6f ba a9 fa 67 01 a9 f8 5f 02 a9`. The scan landed on the exact address `nm`
     reports (vmaddr `0x184e70e8c`), i.e. the technique is exact, not approximate.
   - **Clang cannot call the scanned address** — `EXC_ARM_PAC_FAIL`: arm64e authenticated calls.
   - **Swift CAN**: `unsafeBitCast` to `@convention(c)` and call. Verified on this Mac: the call
     reached `mach_msg` and returned `0x10000003` (invalid destination, because a null port was
     passed) — i.e. the argument layout is correct end-to-end.
   - **Equivalence proof (macOS, safe shapes only):** public `IOConnectCallMethod` vs private call,
     same service, same arguments — four shapes, four matches, **including an 8192-byte
     out-of-line input**:
     ```
     sel 0  inline 64B  public=0xe00002c2  private=0xe00002c2  MATCH
     sel 0  none        public=0xe00002c2  private=0xe00002c2  MATCH
     sel 9  inline 64B  public=0xe00002c2  private=0xe00002c2  MATCH
     sel 9  OOL 8192B   public=0xe00002c2  private=0xe00002c2  MATCH
     ```
     So a difference observed on-device with both inputs set is the *kernel's* behaviour, not a
     malformed call. The mismatch battery is therefore a valid experiment, not a guess.

Shipped in the app as `cowtest xfer both` (scan + call + journal), alongside `cowtest xfer content`
(the auditors' content-sensitivity test). Both are staged in `lab/xfer_run.sh`. **Not yet run on the
device: the phone dropped off USB and has not come back.**

Note on risk: `xfer both` deliberately hands the kernel a lie (an inband size field claiming 1 MB
next to a real 8192-byte out-of-line region). That is the point of the experiment, and a kernel
panic is a possible, recoverable outcome — the app journals every step to
`xfer_journal.txt` before making each call so a panic still leaves evidence.



**Auditor A — tooling: `BUGS-FOUND (9 findings)`** (`results/sub_cowtest_audit_2026-11-27.md`).
Fixed in code and rebuilt: **F1** (the probe called selector 9 with *no* structure output, but entry 9
requires exactly 4 bytes, so `IOUserClient2022::dispatchExternalMethod` returned `0xe00002c2`
**before the handler** — the "handler ran / reachability proof" text was therefore false and is
corrected), **F2** (the verdict read only counters, so candidates that never executed could still
print "flat"), **F3** (only the baseline side's readability was checked), **F4**
(`mach_make_memory_entry_64`'s size is in/out and was left at 0 → `KERN_INVALID_ARGUMENT(4)`, which I
had misread as the kernel refusing us — **verified fixed on device: `own-image entry: OK … memory
entry made (entry_size=2883584)`**), **F5** (wrong `kern_return` labels: `0xe00002bc` is
kIOReturnError, `0x10000004` is MACH_SEND_TIMED_OUT, and the real OOL gate is `0xe00002bf`).
Noted but not yet fixed: F6–F9 (doc inconsistencies, global-counter attribution, help text).

**Auditor B — reachability: `REACHABILITY-UNPROVEN`** (`results/sub_cow_reachability_check_2026-11-27.md`).
As run, the observed `0xe00002c2` came from the dispatch output-size gate, so it carried no
information about the map. With the shape corrected, `0xc2` can only be the post-map parser, and
**`0xe00002c8` (kIOReturnVMError) is the only strictly-post-map code** in the chain. Cheapest proof
offered: a content-sensitivity pair (same call, different first bytes ⇒ different code), with controls
`outCnt=0 → 0xc2` (pre-handler) and an OOL input ≤0x1000 → `0xe00002bf` (the real gate).

**Net effect on this document:** item 1 of "What is NOT established" is now confirmed by an
independent party, and the `0xe00002c2`-based reading is withdrawn everywhere. The AppleKeyStore
result above stands on its own: it is a `kIOReturnSuccess` from a >4096-byte out-of-line input, which
no dispatch gate can produce.

**Static trace of the hang (partial, honest):** the obvious suspect — the structure-output copy — is
**exonerated**. `0xfffffff00915c8b8` (the copyout) loads the caller's output size from `args+0x60`
(`+0x70` if a descriptor was supplied, i.e. there is a distinct OOL-output path) and then does the
check that matters:

```
0x915c8b8: ldr  x8, [x1, #0x68]      ; structureOutputDescriptor
0x915c8bc: csel x24, x9, x8, eq      ; 0x60 (inline size) or 0x70 (descriptor path)
0x915c8fc: ldr  w21, [x1, x24]       ; our size
0x915c920: <call vt+0xa0 = required length>
0x915c924: cmp  w21, w0
0x915c928: b.hs 0x915c9fc            ; ours >= required -> normal copyout
```
The "too small" fall-through builds a log line and returns **`0xe00002db`** — a clean error, no loop,
no write. So the hang is **not** the copyout, and the size check that would be the memory-safety
worry on this path **is present**. A sweep for tight backward branches across the whole AppleSEPKeyStore
code region (`0x915c000-0x9175000`, 25,600 instructions) found only ordinary epilogue/branch-island
loops — no lock spin. The hang therefore lives in an earlier stage of the create path (blob/TLV
handling or the provider round-trip), and it is a **wait, not a write**: nothing in the traced path
writes past a buffer on a small output.

## "LOOK FOR WRITE" — the write hypotheses, traced and REFUTED

Chasing a *write* (not just an over-read) through the same double-fetch family. Two candidate paths
were traced to the instruction level; **both are guarded**, so no write primitive was found on them:

**sel 10 worker (`0x9c62e90`) — has the check.** It measures the object's length *after* everything
else (`vt+0xb8`), adds the 0xc header, and compares against the buffer's size field *before* copying:

```
0x9c63000: mov  w8, w0            ; measured length (re-read)
0x9c63008: add  x26, x8, #0xc     ; measured + header
0x9c6300c: ldr  w8, [x23]         ; buffer size field
0x9c63010: cmp  x26, x8
0x9c63014: b.ls 0x9c6305c         ; copy ONLY if it fits; else error path, no copy
0x9c63084: bl   0x9c705dc         ; the copy
```
So "allocate from one read, copy from the other, unchecked" is **false here**.

**create worker (`0x9c614e4`) — receives the length, does not re-derive it.** The wrapper passes the
length in `x4` (from the out-of-line descriptor via `vt+0xb0`), and the worker consumes it directly:

```
0x9c61564: mov  w8, w4            ; the length argument
0x9c6156c: mov  x1, x8
0x9c61574: bl   0x9c700bc         ; construct from (ptr, len) -- length carried forward
```
And `OSSymbol::withCString` (`0xa8f44f8`) measures once with its own bounded scan, then allocates
`len+1` and copies `len+1` — internally consistent.

**Conclusion for the write question:** in every reachable path traced, the length is carried forward
and/or bound-checked before the copy. No kernel write primitive was found. The remaining
double-fetch residue is read-flavoured and self-referential (at worst the kernel re-measures a
string and reads our own heap slack, or errors) — not a primitive.

## LIBRARY-BUFFER RACE — v1 and v2 (both false starts, one instructive)

**Goal:** the kernel reads the input out-of-line from *our* address space (proved: 8,021 B value
round-trips, so the call carries >4096 B), so a second thread can mutate that buffer between the
kernel's validate and its use.

**v1 died in userspace in ~1 s — my bug.** The scan's marker hits include **our own Swift string's
storage** (it contains the same marker); memsetting 2 KB 'A' through it corrupted the strings the
call path itself needed:
```
EXC_BREAKPOINT — swift_unknownObjectRetain
  String._bridgeToObjectiveCImpl()   <- bridging my now-corrupted String for the syscall
  closure #5 in CowTest.racebuf
```
So v1 tested nothing. (Recorded because "app died during the race" looked alarming and was not.)

**v3 (valid form: create path, >4 KB IOSurfaceName, scan-diff targets) — died to the same class of
self-inflicted damage, and that closes the line.** The race was built correctly this time: an 8 KB
`IOSurfaceName` (a real string-valued property) makes the create call carry >4096 bytes, targets were
identified by scan-diff (A: Swift string storage, B: + bridged dict, C: + library buffers — only C∖A∪B
is scribbled), and the window was 256 B at +7950 inside the large allocation. It still died in
userspace:

```
EXC_BAD_ACCESS at 0x4141414141414141        <- the address IS my scribble byte, 'A' x 8
  ... icu::DateFormatSymbols ...            <- my own journal logger's formatter init
  -[NSISO8601DateFormatter init]
  VTDraw  jlog in racecre
```
malloc recycled the scribbled chunk for an unrelated structure; the scribblers kept writing, and my
own logger then dereferenced the pattern.

**Why this line is exhausted (structural, not for lack of trying):**
1. The reachable path with an **attacker-controlled** out-of-line buffer is AppleKeyStore — and its
   handlers were audited and traced clean (no size/copy asymmetry; the copyout bound-checks).
2. The reachable path with the **suspicious handler** is IOSurface (create/sel 0 = XML re-parse), but
   there the buffer belongs to *Apple's code in our process*; we can locate it (proved) and write to
   it (proved), but we cannot *supply* it, and continuous blind scribbling over recycled heap
   destroys our own process within seconds (three crashes, all classified: no kernel panic in any).
3. With the static reading — length carried forward on the create worker, `cmp/b.ls` bound check on
   sel 10, `withCString` internally consistent — even a successful timing hit was expected to produce
   a parse error, not a primitive.

## THE DOOR, EXPLAINED: app IOSurface calls are XPC-proxied to a privileged side

The blanket refusal is now explained by design, not by a missing trick:

- The library binary contains a complete parallel **Remote** method set —
  `IOSurfaceRemoteMethodClientCreate`, `...SetValue`, `...CopyValue`, `...Lock`, `...Unlock`,
  `...Release`, `...CreateMachPort`, and more — i.e. every operation an app performs exists in a
  *remote* form.
- It links XPC for real: `_xpc_connection_send_message`, `_xpc_connection_get_pid`,
  `_xpc_connection_activate/cancel`, `_xpc_type_mach_send`, `__xpc_error_connection_invalid`.
- The other side exists too: `IOSurfaceRemoteServer._clients`,
  `IOSurfaceRemoteRemoteClient.remoteConnection`, `IOSurfaceRemotePerSurfacePerClientState`.
- `IOSurfaceClientCreateChild`'s error strings even carry " (likely sandbox violation)".

**Conclusion:** for an app, IOSurface operations are proxied over XPC to a server that performs them
on a privileged connection. The app's *own* `IOSurfaceRootUserClient` is method-disabled by policy —
which is exactly what the sweeps measured:

- Every connection in this task that **replies** to an IOKit method message answered **0xc2 for every
  shape swept** (selectors 0–15 × scalar counts × inline/OOL structure inputs × structure-output
  sizes up to 3176 — thousands of combinations, all identical).
- Connections that do **not** reply simply block the caller (killed by the system ~3 s later; report
  type 298, `timeDelta 3`) — those were the "killer ports" in the sweep, not signal.
- The library's own connection was never found among this task's ports because **there isn't one**:
  the privileged work happens on the other side of the XPC boundary.

So the read-twice window found in `IOSurfaceRootUserClient` sel 0/9/10 is reachable from the
*privileged* side of that boundary, not from an app. That closes the last route with evidence rather
than with an absence.

**Sweep incidents, classified from crash reports (all userspace, no kernel panic):** one death was a
Swift trap in my own sweep code (an `Int32(...)` conversion on a value with the high bit set); the
"killer port" deaths were hang-terminations (type 298) from calling a non-replying service.




**Retracted: there is no AppleKeyStore hang.** The "sel 0 + 4-byte output hangs the kernel" finding
below was **wrong, and it was wrong in my probe, not in the kernel.** Crash reports pulled with
`idevicecrashreport` (they existed all along; the "no report ⇒ watchdog" reasoning earlier in this
file was itself an error) show every one of those deaths as:

```
EXC_BAD_ACCESS (SIGSEGV) at 0x0
  libsystem_platform.dylib  _platform_memmove
  IOKit                     io_connect_method
  VTDraw                    specialized static CowTest.sel1(_:_:)
```

`IOConnectCallMethod` requires `outputStructCnt` to point at a valid size whenever `outputStruct` is
non-NULL; the probe passed a real buffer with a **NULL size pointer**, so IOKitLib dereferenced NULL
while copying the result back — in userspace, *after* the kernel had already answered. Consequences,
all of which must be read as corrections:
- The **"service-wide stall"** claim is **retracted**: the journal stopped because SIGSEGV in one
  thread kills the whole process, not because a stuck call held a lock.
- The **"boundary map" (only size 4 wedges)** is **invalid**: the `sel1` command's argument parsing
  fell through to the *bare* shape for every size except 4, so those "sizes" were never sent.
- The kernel-side mechanism I *did* read from the disassembly survives and is sound: the copyout
  compares the caller's size against the required size and returns `0xe00002db` for a too-small
  buffer with no write — i.e. the memory-safety worry on that path is **absent**, and so is the
  hang. Nothing here is evidence of a kernel defect.

**App-identity trap (cost several runs).** After a crash, the installed app can come back as an
**older binary** under the same bundle id: `cowtest` vanished and the shell listed a different
program's commands (`krwprep`, "SPTM agent listener on :5350"). `ideviceinstaller -u … uninstall`
alone does **not** clear it — `xcrun devicectl device uninstall app` must also be run before
reinstalling, and every run should begin by proving identity (`cowtest vmstat`).

**The second audit (`sub_tooling_audit2_2026-11-29.md`, BUGS-FOUND(11)) is confirmed accurate** —
each finding I could check against the source is true. The ones that change conclusions:

| Finding | Effect |
|---|---|
| F1 racer counted *attempts*; ~2/3 of A/B/C cycles went to two services whose shape is always refused | teardown counts were inflated ~3× |
| F2 mode A/B never enforced overlap (detached thread, then immediate close) | "close under in-flight call" was hoped-for, not ensured |
| F3 mode E's probe never reads a return code | the premise needed external measurement (it got it: `sel1 1 bare -> 0x0`) |
| F4 aksProbe's c2/c1 filter conflates three states and has no positive control | the *negative* half ("only 112 runs") is unsound; the positive (112 runs) stands | 
| F6 no timestamps/run-ids in the journal; race10's totals not journaled | results could be lost/misattributed (now fixed: timestamped) |
| F7 the macOS layout "validation" was 4 refusals matching 4 refusals | weak evidence for the layout claim — overstated |
| F8 surfRace discards lock/unlock results | 39.2M is create/destroy cycles; "clean" = no panic |

**Racer rebuilt and re-run with the fixes** (accepted-call counter: `kr == 0` only; handshake that
lands the close *inside* the call; AppleKeyStore only; sel 7 dropped — device-measured refused with
this shape; timestamped journal):

| Shape (fixed) | Attempts | **Accepted (entered a handler)** | Outcome |
|---|---|---|---|
| A — teardown with *enforced* overlap | 79,727 | **0** | every overlapped call failed; no panic |
| D — selector-vs-selector, {0,1,112} | 443,903 | **295,857** | clean |
| E — aimed close-path race (sel 1 vs close) | 166,763 | **135,346** | clean |

Mode A's **0-accepted** is itself the informative result: with the close genuinely landing inside the
call window, **every single call is torn down before it can return success, and the kernel survives
79,727 of those** — a far stronger negative than the old inflated counter, and the shape the lifetime
map's retain+lock prediction says should hold.

## TOOLING CHECK — prior write-up (RETRACTED, kept for the record)

The user asked for a tooling check. It produced both tooling fixes and a **new, reachable defect**.

**The finding.** AppleKeyStore selector 0 called with a **4-byte structure output** never returns:

```
sel1 0 so=0    -> 0x0        sel1 0 so=4    -> HANG (app killed by watchdog, no crash report)
sel1 0 so=1    -> 0x0        sel1 0 so=8    -> 0x0 ... so=1024/3175/3176 -> 0x0
sel1 0 so=4096 -> 0xc2 (refused)
```
Reproduced **five** times. Only the exact size 4 hangs; every other size returns normally. No kernel
panic appeared on the device (crash reports pulled with `idevicecrashreport`; newest panic log
predates today), so the *phone* is fine while the *calling process* is killed by the watchdog —
i.e. the syscall never returns.

**It is not thread-local.** `cowtest wedge` fires the hanging call on one connection and then keeps
using the service from another connection, journaling every step *before* each probe. The journal
ends at:
```
wedge: start: conns 5127/4107
wedge: pre sel1 on B = 0x0         <- the service answers immediately before the wedge
wedge: wedge fired on A (sel 0, so=4)
(no further entries)
```
The first post-wedge probe **never completed**, on a different connection to the same service. So a
single stuck call stalls other callers of AppleKeyStore in the same task. **Not established
(and deliberately not tested on the user's phone):** whether the stall extends across tasks, i.e.
whether it would hold the service for other applications. That is the one experiment that would
raise this from "self-DoS" to "system DoS" and it was left alone on purpose.

**Tooling flaws this exposed (and fixed):**
1. The batch `sels` probe tested three shapes per selector in one run — the 4-byte shape killed the
   app and took the whole batch's results with it. Probing is now one call per invocation (`sel1`),
   so a wedge is attributable.
2. Nothing checked *return codes* before counting attempts. The `sels` probe now labels refusals
   explicitly, and this is what revealed the correction below.
3. Every probe now journals *before* the call, which is the only reason the wedge's service-wide
   effect is documented at all.

**Corrections to earlier statements, from the same check:**
- **`sa-…` "sel 7 succeeds" was shape-specific.** Bare, sel 7 answers `0xe00002c2` — refused. Sel 112
  bare is refused too; it needs its TLV input. So the racer's mode-D mix (which sent an 8 KB blob at
  0/1/7/112) included selectors that were being refused; its "4.5 M selector-vs-selector calls" are
  calls, not necessarily all *accepted* calls.
- **Mode E's premise is CONFIRMED, not assumed:** `sel1 1 bare -> 0x0` (SUCCESS). The aimed race did
  exercise a live path, and its long run finished at **1,189,492 cycles — clean**.

**Net from the tooling check:** one reachable kernel-side stall (DoS class, reproduced 5×, service-wide
within the task), four tooling fixes, two corrected claims, and the aimed race validated rather than
assumed.


**Built:** a racer with five shapes — connection torn down under an in-flight call (A), port right
dropped under a call (B), close/reopen churn under callers (C), selector-vs-selector on shared
connections (D), and the *aimed* shape the lifetime map produced (E, below). Plus a public-API
object-lifetime storm (create/lock/unlock/destroy surfaces through the library that works for us).

**Results — everything held:**

| Shape | Volume | Outcome |
|---|---|---|
| surface object lifetimes | **39,200,000+** create/lock/unlock/destroy cycles (37 distinct ids — aggressive recycling) | clean |
| selector-vs-selector on 4 shared connections | **4,467,992** + 603,426 calls | clean |
| sel-1 (close path) vs kernel close, vs provider calls | 280,254 in 60 s (600 s run staged) | clean |
| connection teardown under call (A/B/C) | 123,838 + 61,254 + 3,868, then 169 + 156 in the starved solo runs | clean (solo runs under-powered: the concurrent races starved each other) |

**Lifetime map verdict — `NO-LIFETIME-TARGET`** for close-during-externalMethod
(`sub_lifetime_map_2026-11-29.md`): the client is strongly reference-counted and serialized — kernel
retain `0xfffffff00a36f0b8` (release `0xa372378`), per-client rw-lock at `client+0xb0`
(`0xa9ce7d8` / `0xa9cd308`), in-flight counter at `+0x9c` (`0xa9ce7e8` / `0xa9cd314`), close-once CAS
at `+0x99` (`0xa9cd2fc`). As the map put it: **the instruction that would be missing if a UAF were
possible is the retain/lock pair — it is present.** It did surface one asymmetry worth racing:
**selector 1 (`0x916eae8`) tail-calls `userClientClose 0x916bc08` → provider `vt+0x2d0`/`vt+0x2c8`
(`0x916bc54`/`0x916bc88`), bypassing the client rw-lock the kernel's own close uses** — that is shape
E, and it held too. Residual aimed shapes noted but unrun: cross-connection provider calls
(dispatcher `0x916c81c`), and the notify-port blocks (`0x9163eb8`/`0x9163f58`) which run outside both
gates.

**Tooling warts worth recording:** the async epilogue's DONE marker did not always land (the app
process was evidently restarted under the long runs at least once — the journal survives, the
in-thread counters do not); and concurrent races starve each other, so "cycles" numbers from
overlapping runs are not comparable.

**Standing conclusion of this whole document:** no kernel read or write was obtained. Every class
this project knows how to test has been tested on the device and held — parsers (size-accurate,
validated), the OOL door (real, bounded, used successfully), lifetimes (retain+lock present),
state races (4.5 M calls clean), the one aimed lock-asymmetry shape (280 k cycles clean). The single
genuine vulnerability found anywhere is the validate-then-re-read window in
`IOSurfaceRootUserClient` selector 10/0/9, and that service refuses every method for this app.


The last unaudited pocket in AppleKeyStore is now audited too: every builder behind selectors
96/110/111/112/50/3/74-85 **re-validates each input-derived (ptr,len) before use** — element length
checks at `0x918f174` / `0x918f4ac` / `0x918f7f0` / `0x918fa24` / `0x17596c` / `0x175734` / `0x175c24` /
`0x1754c0`; every pair is an object-owned `getLength`/`getBytesNoCopy` or a 16-byte keyed lookup; the
74-85 DER walk is bounded and fail-closed at `0x919b298`. Residual, explicitly *not* bugs: the SEP
submit path `0x9165478`, executors `0x1982e4`/`0x198730`/`0x198d94`/`0x179520`, some sel 75/78 tails,
and `0x918fd54`'s internals. The audit also corrected two of my own table entries (sel 3 dispatches to
`0x9195194`; the `0x918fd54` TLV path belongs to sel 65, not 3) and pinned the 96/110/111 gate as
`f0 & 0x11`.

With this, **every static lead opened in this session is closed**, and seven independent audits have
all come back clean. The only unsound construct found anywhere is the read-twice window on an
unreachable service. The record now stands as: reachable surface sound by construction; one real
window behind a welded door.



The read-twice pattern was searched for across the **measured-reachable** set. Result:

- **Closest hit:** IOSurfaceRoot sel 10 — the window is real, and the service is dead for this app.
- **AppleKeyStore sel 112** (`0x9170280`) — the one reachable selector whose handler consumes
  out-of-line bytes — **snapshot-copies them at `0x915c5a8` → `0x915c638` before any parse**, so a
  live-page race cannot reach the parser. The copy is the defence, and it is present.
- The other reached services (IOMobileFramebuffer, AppleJPEGDriver, H1xANELoadBalancer) are
  **inband-only**: no out-of-line lane exists to race at all.

So the pattern that would turn "the kernel reads our pages live" into a kernel over-read exists in
exactly one place, and that place is welded shut for this app. This closes the parser-audit strategy:
every reachable parser that has been examined is sound by construction (size-accurate copies,
descriptor-derived lengths, validate-everything), and the one unsound window is unreachable.

**What has never been touched:** concurrency and object lifetime — races on IOKit object graphs
(open/close while in use, port death during a call, reference-count windows). Every audit so far was
static and parser-shaped; that class is invisible to it and is where modern kernel bugs still live.
It needs a racer, not more reading.



The read-twice audit (`sub_read_twice_2026-11-29.md`) found a real window: IOSurfaceRoot **sel 10**
(worker `0x9c62e90`) validates ONE byte of our blob — `byte@(len-1)` must be NUL, check at
`0x9c62ef4` — and then re-reads the same memory with `OSString::withCString` →
`strnlen(ptr+0xc, 0x3FFFE)` (`0x8f1490`) + `kalloc`/`memcpy` (`0x8f14e4`). The scan's bound is
content-derived, not the validated length, so a second thread clearing the terminator makes the scan
run **up to 256 KiB past the validated buffer**. Sibling windows exist in sel 0 and sel 9.

Then the device answered three things in sequence:

1. **Every IOSurfaceRoot selector is refused for this app.** A full sweep with the exact shapes from
   the dispatch table (including trivial ones) returns `0xe00002c2` uniformly — scalar variants too.
   That is not a shape problem; it is a blanket refusal.
2. **Open type:** type 0 opens (`IOServiceOpen` OK) and refuses everything; types 1–4 are refused at
   open with `0xe00002c7`. There is no type that gives us the other table.
3. **The public API works in the same app** (it created a surface, id 147) — so the connection that
   reaches the working table is one we cannot obtain. `IOSurfaceRoot` is therefore a **dead service
   for this harness**, and the window in it — however real — is unreachable from here.

**Trigger attempts, for the record:** 4,101,421 calls and then 4,215,915 calls against sel 10 via the
scanned private `io_connect_method` (found on-device at `0x1a00f58e4` — the scan technique works on
iOS), with a real surface id, an out-of-line output descriptor, and two threads flipping the
terminator. **Result: 100 % `0xe00002c2`, zero handler entries, zero output bytes, no panic.** The
runs never reached the code the window lives in.

**One correction caught in passing:** the default probe was still *printing* the old claim that a
`0xc2` reply proves the handler parsed our payload — the claim the audit refuted (F1) and the sweep
refuted again. The wording is now replaced in the source with the corrected statement, so the record
cannot cite it.

**Where the live thread goes next:** the same window must exist somewhere this app is actually
allowed — a reachable client whose handler parses app bytes with a content-derived bound. That search
is dispatched (`sub_reachable_window_2026-11-29.md`), seeded with the measured-reachable set
(AppleKeyStore, where sel 0/1/7/112 have all been observed to run).



**1. Content sensitivity — NEGATIVE.** Same call, three different contents, both consumers:
```
IOSurfaceRoot sel 9  [0x41 filler] [zeros] [valid plist] -> 0xe00002c2   (all three)
AppleKeyStore sel 0  [0x41 filler] [zeros] [valid plist] -> 0x00000000   (all three)
```
Identical answers for different bytes = **no claim that the kernel read our data**. Either these two
consumers do not parse the blob in this path, or they are lenient enough that our payloads all look
the same to them. No signal either way.

**2. Shadowed-buffer arms — INCONCLUSIVE, by the rule declared before the run.** All six arms flat:
```
IOSurfaceRoot sel 9 : heap +0, clean +0, dirty +0   (200 calls each, kr=0xe00002c2)
AppleKeyStore sel 0 : heap +0, clean +0, dirty +0   (200 calls each, kr=0)
```
The pre-registered rule said: dirty ticks => patched; dirty flat with a ticking control => the bug;
**all flat => the fault path was never reached => inconclusive**. It is all flat — including the
anonymous control, which on any kernel should have taken the same path. The reason is now clear:
**the copy counter only moves on a page fault, and pages we have just written are already resident,
so nothing faults.** The counter cannot observe this bug. The instrument was wrong, not the target.
The correct oracle for "did the kernel use our bytes" is *content sensitivity*, and we do not yet
have a content-sensitive consumer. That is the actual next step: learn what blob format the IOSurface
sel 9 parser expects (it is the one consumer we know maps and parses in kernel context), then craft
content that provably changes the answer. The subagent auditing that exact parser is already running.

**3. AppleKeyStore reachability matrix — ONE NEW POSITIVE.** 19 selectors x 3 payloads x 3 sizes;
only **selector 112** was not plain-gated, and it returned a *subsystem-specific* keystore error:
```
sel 112  si=0  [tlv count=1 len=0x10]  inb=24  sos=16     -> 0xe007c018  outLen=16 (all zeros)
sel 112  si=0  [tlv count=1 len=0x10]  inb=24  sos=0x4000 -> 0xe007c018  outLen=16384 (all zeros)
sel 112  si=0  [tlv count=1 len=0x10]  OOL 8192 sos=16     -> 0xe007c018  outLen=16 (all zeros)
```
A subsystem-specific code (not `0xe00002c2`/`0xc1`) means the handler *ran*: sel 112 accepts an
app-supplied TLV blob out-of-line. It writes nothing back. This is the sharpest new fact from the
device today and it lands exactly on the live lead (the SEP command builders, in flight).

**Not run, on purpose:** `xfer both`. Its exploit rationale (size mismatch) is settled statically —
the trap allows coexistence but every handler uses the descriptor's own length — and the capability
itself was already validated on the Mac against the public API. Spending a possible kernel panic on a
question the disassembly has already answered is a bad trade. It stays staged for when it would
answer something new.


**A. inband + out-of-line in one call — `MISMATCH-BLOCKED`** (`sub_ool_mismatch_2026-11-28.md`).
The important half is *positive*: the trap layer **allows both at once** — it writes
`args.structureInput`/`structureInputSize` and `args.structureInputDescriptor` unconditionally, with
**no mutual exclusion, no rejection, no "one wins" zeroing** (`0xfffffff00a9ce9a4` / `a9ce9a8` /
`a9cea10`). Hard rules found: OOL input must be > 0x1000 (`0xe00002bf`); OOL output capacity must be
in [0x1001, 0xffffffff]. Consequence: coexistence is only reachable for dispatch entries whose
`checkStructureInputSize` is VAR (`-1`) — `{0,9,10,11,19,24,26,30,46,47,48,50,51,54}`; fixed-size
entries can never receive a descriptor at all. But on every descriptor-consuming handler the length
used for the byte access is the **descriptor's own** `getLength()`/map length, never
`structureInputSize`. So a mismatched pair cannot steer anything on this client. Two entries *reject*
a descriptor outright, and that matched my earlier device measurement exactly: sel 19 →
`0xe00002bd`, which is the same code my sweep recorded for `IOSurfaceRoot 8192-byte OOL`. An
independent confirmation of a device result is worth as much as the negative finding.

**B. `proc_info` callnum 9 — `HARMLESS`** (`sub_proc_info9_2026-11-28.md`). Thread closed: not an
app-observable leak, not primitive-adjacent. The 17 over-writes were a count artifact.

**C. AppleKeyStore structure input — `NO-ISSUE-FOUND`, 0 candidates** (`sub_aks_deep_2026-11-28.md`).
All 55 blob-consuming selectors wrap the attacker blob in a **size-accurate** `OSData` copy
(alloc == len, `0x915c5a8`); both TLV parsers (`0x915c6b8` count, `0x915c7a4` element→OSData) validate
every input-derived count/len/end against that copy's own length; the copyout uses the kernel-side
source length. Residual, explicitly *not* a bug: the **SEP command builders** behind selectors
96 / 110 / 111 / 112 / 50 / 3 / 74–85 are unaudited — that is now the live lead, dispatched as its own
hunt (`sub_aks_sep_builders_2026-11-29.md`).

**Consequence for the plan:** the "mismatch" idea is dead as an exploit against the audited clients,
but the ability to send both inputs at once is real, so `cowtest xfer both` remains worth one run —
it either confirms the static picture on hardware or contradicts it. The better lead is the SEP
builders, and the reachability matrix for them (`cowtest aksprobe`: 19 selectors × 3 TLV payloads ×
3 sizes, including a hostile `[count=2][len=0x1000]` blob) is built and staged.

- `cowtest` sub-commands: *(none)* = counters + own-image + IOSurface probe; `counters`; `vmstat`;
  `ool [n] [sel]` (3-arm cow_faults experiment); `disc` (shape sweep, 48 selectors); `surf` (public
  API control); `inline` (small-payload control); `msg [id] [sel]`; `msgv 0|1|2|3` (message bisect,
  journaled to the app's `tmp/msgjournal.txt`); `selftest`.
- A **build marker** lives in `help` (`[build marker: cowtest-BUILD-HHMM]`) because installing an app
  does not restart a running process — the device silently answered from an older binary once and
  cost an hour.
- `cowtest` prints `UNREADABLE (errno N)` rather than `0` for a failed read, and refuses to say
  "flat" when the oracle is dead. Earlier revisions of it did neither, and produced two opposite
  wrong conclusions in one session.
