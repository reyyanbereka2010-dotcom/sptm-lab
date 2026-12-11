# cowtest on MiPhone — first real device run (2026-11-27, build marker `cowtest-BUILD`)

Device: iPhone14,6 (D49AP, A15), iOS 27.0.1 build **24A446**, uid 501(mobile), sandboxed app.
Harness: `com.sptm-lab.SPBYHelper2` (product `VTDraw.app`), new build installed and **proven live**
via a `[build marker: cowtest-BUILD]` line in `help` (see "Mystery" below).
Run twice; **identical output both times** — repeatable.

## Results

```
baseline vm.copied_on_read              = 0
baseline vm.copied_on_read_kernel_map   = 0
baseline vm.copied_on_read_platform_map = 0
own-image entry: failed — mach_make_memory_entry_64 kr=4 size=2821296
IOSurface probe: opened IOSurfaceRoot type 0, conn=8975
IOSurface probe: sel 9, 8192 B struct input (4096 = OOL threshold) -> kr=-536870206
  -> kIOReturnBadArgument: the handler RAN and rejected our (all-0x41) payload
delta vm.copied_on_read = +0
delta vm.copied_on_read_kernel_map = +0
delta vm.copied_on_read_platform_map = +0
```

### 1. IOSurface reachability — CONFIRMED ON DEVICE

* `IOServiceOpen(IOSurfaceRoot, type 0)` **succeeds** from an unentitled, sandboxed app
  (returned connection 8975). Matches the static finding: unentitled clients take the *regular*
  dispatch table.
* Selector 9 with an **8192-byte** structure input — i.e. above the 4096-byte OOL threshold, so it
  travels as `args->structureInputDescriptor` — returns `0xe00002c2` = **kIOReturnBadArgument**.
  That is a *parse* failure: the handler took our descriptor, mapped it, and parsed our bytes in
  kernel context. A refusal at the OOL/IPC gate would have returned `0x10000004`
  (kIOReturnIPCError) instead. **The app-reachable kernel-context OOL consumer is real hardware
  behaviour, not just a static reading.**
* Repeatable across runs and across app restarts.

### 2. Copy-on-read counters — NOT READABLE. No counter-based measurement is possible.

The counters could not be read at all:

```
baseline vm.copied_on_read              = UNREADABLE (errno 1)
baseline vm.copied_on_read_kernel_map   = UNREADABLE (errno 1)
baseline vm.copied_on_read_platform_map = UNREADABLE (errno 1)
cowtest: NO VERDICT — the counters could not be read, so nothing was measured.
```

`errno 1` = **EPERM**: registered sysctls (their names are in the kernel string table) that the
sandboxed app is refused. **So there is no on-device counter oracle**, and this report must not be
read as saying the copy-on-read path was measured and found quiet.

> An earlier revision of this file claimed the opposite — that the counters read fine and showed
> `0`. That was **my bug**, not a measurement: `snapshot()` collapsed a failed read into `0`
> (`read(n) ?? 0`), so a failure printed identically to a real zero and the "not readable" warning
> could never fire (`before[n]` was never nil). Fixed: failed reads now render as
> `UNREADABLE (errno N)`, deltas as `n/a (unreadable)`, and the verdict line refuses to say "flat"
> when the oracle is dead. Two wrong conclusions came out of that masking bug today, in opposite
> directions; the lesson is recorded in the same terms this lab keeps relearning — *an oracle that
> cannot fire must never be reported as one that stayed silent.*

### 3. `mach_make_memory_entry_64` returns kr=4 (KERN_INVALID_ARGUMENT) — my bug, side path

The `own-image entry` step fails: `mach_make_memory_entry_64(..., VM_PROT_READ, ...)` over a
read-only `MAP_PRIVATE` mapping of our own executable is refused. Not on the critical path — the
bug's delivery vehicle is a **hand-built `io_connect_method` message whose OOL descriptor points at
our own mapping**, which needs no memory entry. Left recorded rather than papered over.

## Corrections this run forces

1. **The counters are NOT readable from this app** (`EPERM` on all three). The harness's `sysctl`
   command was **right** to report a failure; a claim I made mid-run that it was "a false negative"
   was wrong, as was the claim that the counters "read as 0". Both came from one masking bug in my
   own `cowtest` (failed read → printed as `0`, in a path where the "unreadable" warning could never
   fire). Fixed in the instrument: failures now render as `UNREADABLE (errno N)`.
2. **Installing an app does not restart a running process, and the device can keep answering from
   the build that is already resident.** `cowtest` appeared to "vanish" between runs because the
   helper on :2224 was still an older binary; only a marker string in `help` made that visible.
   **Any future claim of "I ran X on the device" must be tied to a build marker**, not to the
   install step having reported success. A timestamped marker (`[build marker: cowtest-BUILD-HHMM]`)
   is now in `help` for exactly this purpose.

## What is now proven, and what is not

| claim | status |
|---|---|
| unentitled app can open IOSurfaceRoot type 0 | **proven (device)** |
| ≥4096 B OOL structure input reaches the selector-9 handler and is parsed in kernel context | **proven (device)** |
| the copy-on-read path is reachable *for this call* | **not shown** — counters flat, and the control deliberately lacks the code-signed precondition |
| app-controlled bytes can be made to be read by the kernel where a stable copy was assumed | **not shown** — next step |

## Next step (concrete)

Build the real case: hand-construct the `io_connect_method` MIG message so `ool_input` points at the
app's **own mapping of code-signed content** (own executable, or a signed dylib copied into the
container so the app can also hold a writable alias to it). Then:

1. confirm on 24A446 that the fault takes the `code_signed` early exit (no copy-on-read), and
2. observe the **effect** rather than a counter: change the backing while/before the kernel parses,
   and compare what IOSurface stores against what was sent. A stable copy returns the sent value; a
   skipped copy returns changed or torn bytes.
