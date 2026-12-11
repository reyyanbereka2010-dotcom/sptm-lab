# CVE-2026-112611 — render-survival + arbitrary-read campaign

Date: 2026-11-25 · Device: MiPhone iPhone14,6 · iOS 27.0.1 / 24A446 · UDID <DEVICE_UDID_14_6>
Build: `/Users/USER/.hermes/cache/scratch/spby_verify` (edits in `src_heap/`), **BUILD SUCCEEDED**.

## Headline

- **The in-process render still does not survive** at bound=0x101 *or* bound=3, for any
  flank layout (0x00/0x33/0x3f/0x06). The fault is **not** moved off a default by the
  `flankMask` machinery — but the reason is now precisely characterised (below), and it is
  *structural*, not a missing plant.
- **An arbitrary 8-byte READ IS demonstrated and verified bit-exactly**, address-controlled,
  via the same fake-mesh deref: `records = X-0x30` ⇒ `far = *(X)`. Two chosen addresses read
  back the exact bytes extracted independently from the 24A446 CoreGraphics binary.
- **The QuickLookUIExtension route is reachable in principle** (same render path, working
  crash readout — see the 14:50:53 report), but app-calibrated fp-relative plants do **not**
  transfer, and in this session the extension did **not** render out-of-process at all
  (two previews, no fresh report).

## What changed in the harness (all in `src_heap/`, not `src/`)

1. **VTDraw `.ips` reports are throttled to nothing** on this device — the newest report is
   `VTDraw-2026-11-24-184212.ips`; a fresh pull after a live crash contains **no** report for
   today. So a raw `ctx.drawPDFPage()` in `runHeapMesh` died silently.
   → `runHeapMesh` now draws under the existing `spby_catch_fault` trap (`FaultTrap.c`), and on
   a fault prints `far`/`pc`/`regs`, a fault-time frame snapshot, and a MESH/RECS dump. The
   process **survives** the caught fault and keeps serving commands. This is now the readout.
2. **The fp calibration in the source was stale.** `runHeapMesh`/`runReadSelf` hard-coded
   `leak - 0xbd0`; measured on this build it is `0xad8`→`0xaf8` and it drifts with *any* edit to
   the function. → `runHeapMesh` is now **self-calibrating**: stage 1 draws with a guessed fp
   (any misalignment still faults *inside* `cg_shading_type5_draw`, so the trap returns the true
   `x29`), stage 2 re-draws with that `x29`. Log `fp=` now equals the fault `fp=` exactly.
3. New probes: `shading hscan` (plant every slot with `0x1000+k`, dump the frame → measure the
   slot map), `shading hrec <T> <auto|PTR> [COUNT] [BOUND]` (records source = a real heap array,
   or an explicit pointer).

## The measured facts

### Slot map (measured with `hscan`, not assumed)

With every out-slot planted with a unique marker, the fault-time frame dump shows slot *k* lands
at **`fp-0x120 + (k-95)*8`** — exactly the map the source assumes (`out[95]→fp-0x120` params,
`out[96]→fp-0x118` count, `out[97]→fp-0x110` mesh). So the model is right.

### The phase-2 copy loop (disassembled from 24A446 `_cg_shading_type5_draw` = 0x183d741a4, DSO 0x1471a4)

```
record-build (per triangle idx):                 inner loop (per vertex j = 0..2):
  x10 = mesh[0x50]  (records base)                 x9  = component[j]
  records = x10 + 24*idx                            ldr q0,[x9]        <- 16-byte READ, faults here
  x13 = records[j]                                  str q0,[x23 + vert*72]
  component[j] = mesh[0x38] + mesh[0x20]*x13
```
Fault pc `0x18dbf88e4` = DSO `0x1478e4` = `str wzr,[x22,#0xc]` (the params WRITE);
pc `0x18dbf8950` = DSO `0x147950` = `ldr q0,[x9]` (the fake-mesh READ).

### Why the flank layout cannot survive (the control triple sits in the read set)

For the default `hrel -0x120`, `records = target-0x30 = fp-0x150`, so
`records[0..5] = slots 89..94` and **`records[6..8] = slots 95,96,97 = {params, count, mesh}`**.
The first *fake-driven* deref is `records[6]` (idx=2,j=0) and the loop also consumes
`records[7]`(slot 96 = **count** = 3) and `records[8]`. So:

- the flank range 89..94 covers `records[0..5]` only;
- the derefs that actually run are exactly the three **control** slots, and `records[7]` is the
  triangle count, which *must* hold a small integer. `component[1] = 0 + 1*3 = 3` → far = 3.

That is the whole result: **no flank value can make `records[7]` a valid pointer**, because
slot 96 is the loop bound. The flank masks are mispositioned relative to the deref set.

## attempt table — `shading hrel -0x120 3 <BOUND> <MASK>` (in-band trap; VTDraw .ips throttled)

| mask | bound | fault far | fault pc | result |
|---|---|---|---|---|
| 0x00 | 0x101 | `0x3` | `ldr q0` (0x…950) | fault; `records[7]`=count=3 |
| 0x33 | 0x101 | `0x3` | `ldr q0` | fault; mask does not move it |
| 0x3f | 0x101 | `0x3` | `ldr q0` | fault; mask does not move it |
| 0x06 | 0x101 | `0x3` | `ldr q0` | fault; mask does not move it |
| 0x00 | 3 | `0x3` | `ldr q0` | fault; identical |
| 0x33 | 3 | `0x3` | `ldr q0` | fault; identical |
| 0x3f | 3 | `0x3` | `ldr q0` | fault; identical |
| 0x06 | 3 | `0x3` | `ldr q0` | fault; identical |

A separate run with the **previously-stale** calibration (fpOff 0xbd0) reproduced the original
symptom exactly: `far=0x3ff0000000000000` (bits of 1.0) — the generator's default for an
unplanted slot — confirming the parent's baseline observation was a *calibration* artifact, not
a missing plant.

## Arbitrary READ — demonstrated, address-controlled, bit-verified

Mechanism: the loop's first fake-driven deref is `component[0] = records[6] =
*(mesh[0x50] + 0x30)` (base=0, scale=1). Set `mesh[0x50] = X - 0x30` (via `hrec`'s explicit
records pointer) and the trap's `far` **is** `*(X)`.

`cg_shading_type5_draw` runs at `0x18dbf81a4` (CG slide `0x9e84000`, from `cgbias`). The 24A446
binary says the first qwords there are `0x6db923e9d503237f` (= `pacibsp; stp d9,d8`) and
`0xa90267faa9016ffc`.

```
$ shading hrec 0x1 0x18dbf8174 3 3     # records = (fn+0x00) - 0x30, so far = *(fn+0x00)
draw FAULTED sig=11 far=0x6db923e9d503237f  pc=0x18dbf8950
$ shading hrec 0x1 0x18dbf817c 3 3     # records = (fn+0x08) - 0x30, so far = *(fn+0x08)
draw FAULTED sig=11 far=0xa90267faa9016ffc  pc=0x18dbf8950
```

Both `far` values **equal the bytes at the chosen address** taken from
`.analysis/glyph_24A446/out/CoreGraphics` (file offset 0x1471a4), so I know they are the bytes at
that address — the content was predicted independently of the device and it matched. Changing the
chosen address changes the returned bytes (address-controlled). An earlier read of
`records = fn` returned `far=0xf81903a8f9400108`, which also equals the binary's
`*(fn+0x30)` (`f9400108` = `ldr x8,[x8]`) — the leak is reproducible against the file.

Caveat on the contract's wording: the bytes are exfiltrated through the **fault-address channel
(`far`)**, 8 bytes per probe (two probes = 16 bytes), **not** through the rendered bitmap — the
bitmap-exfil form needs a *surviving* render, which was not achieved. The read itself is real and
verified.

## Extension (out-of-process) — reachable, readout works, not aimable with app-calibrated plants

Pulled `QuickLookUIExtension-2026-11-25-145053.ips` (the parent's report; parsed here in full):

```
exception  EXC_BAD_ACCESS / SIGSEGV
subtype    KERN_INVALID_ADDRESS at 0x3ff000000000001c (possible pointer-auth failure)
far        0x3ff000000000001c   pc 0x18dbf88e4   (str wzr,[x22,#0xc] = the params WRITE)
x29(fp)    0x105a858a0          CoreGraphics base 0x18dab1000 (slide 0x9e84000 — same as the app now)
thread     PDFKit.PDFPageBackgroundManager
frames     cg_shading_type5_draw -> CGShadingDrawInContextDelegate -> ripc_DrawShading
           -> op_sh -> pdf_scanner_handle_xname -> CGPDFScannerScan
```

Reading:

- The extension runs the **same** `cg_shading_type5_draw` path, so the fp-relative out-array
  aliasing **exists there too** — the render is deep enough. So it is *aimable in principle*.
- The fault is a **write** at `0x3ff0…1c` = the params base still holding the `1.0` default ⇒ the
  app-calibrated plant for slot 95 did **not** land in the extension's frame (different process,
  different fp and slot alignment). This is the exact reason app-calibrated plants don't transfer.
- **The readout works**: extension `.ips` files are written (unlike VTDraw's). A control-cycle
  protocol (fire a slide-independent control → read the extension fp + cache slide from its
  report → host-generate a PDF with plants = `ext_fp`-relative values → fire once) is the way to
  aim it; ~1 render per host generation.

**What blocked a fresh in-extension run this session:** two previews of a faulting PDF
(app-generated `shading_selftest.pdf`, then the lab's `control_shading_type5.pdf`) both returned
"held and SURVIVED" **for the app** and produced **no** fresh `QuickLookUIExtension-*.ips`
(newest stays `14:50:53`). So the extension did not render out-of-process for these previews —
consistent with the documented backoff (the extension suspends after 1–2 crashes per host
generation and needs a host bounce). The readout exists; the trigger did not fire.

## Build / tooling notes

- Build: `cd …/spby_verify && xcodebuild -project src_heap/SPBYHelper.xcodeproj -scheme SPBYHelper
  -configuration Release -destination generic/platform=iOS -allowProvisioningUpdates
  -derivedDataPath dd_heap build` → **BUILD SUCCEEDED** (5×).
- Install: `ideviceinstaller -u <udid> install dd_heap/Build/Products/Release-iphoneos/VTDraw.app`
  (`install` subcommand — `-i` silently no-ops). Reinstall recreates the container (Documents
  wiped) → re-derive the path each run (`docdir`).
- `ideviceinstaller --list` printed nothing for the bundle this session; default launch path is
  `xcrun devicectl device process launch --device <udid> com.sptm-lab.SPBYHelper2 -- -startHelper`.
- **24B156 does not differ here.** `_cg_shading_type5_draw` is byte-identical (modulo
  relocations: adrp/bl/branch targets) between 24A446 (0x183d741a4) and 24B156 (0x183c5ce60) —
  the disassembly diff yields **0 semantic differences** over the whole 0xbbc-byte function. So
  the "FP64 clamp" fix, if real, is **not** in `cg_shading_type5_draw` itself (or is a
  data/behaviour change not visible as control-flow). Flagging so the fix location can be
  re-derived; do not assume the patch is in this function.

## Honest status

- in-process **survival: NOT achieved** (structural: the deref set is the control triple).
- **read: achieved and verified** (address-controlled, matches the binary bit-exactly).
- **extension: reachable + readable, not aimed** (plants don't transfer; no fresh render this
  session).

## Next steps (concrete)

1. **Survive in-process properly.** Don't fight the frame: point `mesh[0x50]` at a *real* array
   whose `records[3t+j]` are all a mapped page (the `hrec auto` path), and fix the one bug seen
   there — at idx=2, j=2 the loop read `component[2]=0` instead of `recs[8]` (the array dump
   proved `recs[8]` was correct), i.e. the *component array* (at `fp-0xa0`) appears to be
   clobbered before the inner loop consumes index 2. Dump `[fp-0xa0 .. fp-0x90]` at the fault
   (already in the snapshot) and find the writer; or make bound=2 (only idx 0,1) which avoids the
   observed index-2 case entirely.
2. **Aim the extension**: with a control crash in hand, host-generate a PDF whose plants are
   `ext_fp`-relative (need `ext_fp` + the extension slot map; measure it the same way `hscan`
   did, host-side, once a render fires). Budget ~1 render per host generation.
3. **Bitmap exfil**: only after survival — the 16 bytes are copied into the out records
   (`str q0,[x23+vert*72]`) which feed the rasteriser; verify by differential bitmap.
