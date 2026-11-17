# CVE-2026-112611 converted to a register-verified arbitrary-address write primitive in a system process [O — 2026-11-01/02]

Device: iPhone14,6 · iOS 27.0.1 / 24A446 · target process: QuickLookUIExtension
(previewed programmatically from SPBYHelper, uid 501 mobile, outside our app sandbox).
Raw crash reports + register dumps: `results/crash_pulls_2026-11-01/` (pulled via
`pymobiledevice3 crash pull` over the paired lockdown channel — this reads everything
the CoreMedia fd primitive cannot, and is the readout channel for this whole session).

## 1. The frame slot map (proven on-device)

`_cg_shading_type5_draw` @ CoreGraphics+0x1471a4 (24A446, extracted from the IPSW's
dyld shared cache into /tmp/dsc24a446 — disassembly in cg_shading_type5_draw_24a446.asm).
With a 2-row mesh (T=2, 6 records, records VLA 448 B; params VLA 48 B; two vertex VLAs
304 B each), the last record's OOB write (R doubles from record+0x20) reaches:

| slot | frame slot | role | proof |
|---|---|---|---|
| 95 | [fp-0x120] | params-array base (x24) | 1.0/0.0/2.0/subnormal markers: fault = value + idx·16 + 0xc every time |
| 96 | [fp-0x118] | triangle count (loop bound) | slot=0 → clean exit 0/8 vs baseline 5/8; slot=3 → loop runs exactly to triangle 2 (x28=2 in dumps) |
| 97 | [fp-0x110] | mesh object (freed post-loop) | untouched at R=97; smashed at R≥98 → pre-RenderTriangleMesh deref |

The faulting instruction (draw+1856): `str wzr, [x24 + x28·16 + 0xc]` — a zero-dword
store at (chosen base + idx·16 + 0xc).

## 2. The encodability wall and the N-power bypass

The PDF number parser truncates long tokens (direct subnormal decimals, 1000+ chars,
parse as 0) and rejects exponent notation — so no pointer-shaped token (every userspace
address is a subnormal bit pattern) can be written directly.

Bypass (proven): the type-2 function out = C0 + t^N·(C1−C0) with vertex param byte 1
(t = 1/255) and N = 134 makes the device compute P = t^134 (a subnormal, bit-exact vs
CPython) and out = P·C1 — with C1 = target/P a short, exact, parseable token. Receipts
(all with x24 = the chosen bits and fault = x24 + 0x2c exactly):

- target 0x0000100000000000 → fault 0x000010000000002c (n134)
- target 0x1ea2d61f0 → fault 0x1ea2d621c, KERN_PROTECTION_FAILURE (dat_0)
- target 0x189f32540 (CG __TEXT, r-x) → fault 0x189f3256c ×3 (txt batch)
- target 0x1ed31ff60 → fault 0x1ed31ff8c, KERN_PROTECTION_FAILURE (dirty batch)

## 3. Region classes measured (write probe = crash/clean oracle)

- unmapped (0x4000000000000000, 1 TiB): KERN_INVALID_ADDRESS at base+0x2c
- CoreGraphics __TEXT (r-x): KERN_PROTECTION_FAILURE at base+0x2c — real CG page hit
- shared-cache clean __DATA (r-x per the crash report region map): protection failure
- shared-cache __DATA_DIRTY at the computed address: also protection failure — the
  writable-region search continues (the slide arithmetic for __TEXT/clean-__DATA was
  verified exact; __DATA_DIRTY needs re-derivation, or probe __AUTH)

Shared-cache slide is boot-stable: CoreGraphics base 0x189f31000 across all 25+
QuickLookUIExtension launches this boot. The extension's own image base randomizes
per launch.

## 4. The flakiness, explained and mitigated

Crash rates for identical files swung 0–100% across the day. Cause: background
thumbnail re-renders of the pushed PDFs (all-1.0 crash-class files) crash the
extension out-of-band (their signature: x24=0x3ff…, x28=3), putting it into relaunch
backoff so the next preview renders in-process (fake-clean). Mitigation: all 135 old
sweep PDFs on-device overwritten with the benign R=1 control content
(lab/tmp_work/neutralize_pdfs.py). After cleanup, attribution is clean.

## 5. The primitive, stated honestly

From an unentitled sandboxed app, with no user interaction beyond previewing a file:

1. Arbitrary-address zero-dword writes in QuickLookUIExtension — destination fully
   chosen (any 64-bit pattern), length controlled (count slot: 0 → none, 3 → writes at
   base+0xc/+0x1c/+0x2c), value = zero (str wzr), 16-byte stride.
2. Arbitrary-value delivery to the frame slots (any chosen double bit-pattern,
   including pointer-shaped subnormals, via the N-power construction).
3. Register-level verification: x24 = chosen value bit-for-bit, fault = x24 + idx·16 + 0xc.

NOT achieved: code execution, a write of chosen non-zero values to arbitrary
addresses, uid 0. The zero-write targets a writable page — the remaining search — and
the mesh-object slot 97 (fake object → chosen-value writes through CGFunctionEvaluate's
record+0x20 output) is the designed escalation route.

## 6. Tools written this session

- lab/tmp_work/gen_shading_sweep.py — parameterized shading-PDF generator (R, per-slot
  C0/C1, bit patterns, verbatim tokens, N, param byte, rows, pad)
- lab/tmp_work/sweep_driver.py — reliable sweep driver (pymobiledevice3 crash-ls
  counting; the on-device qltest counter is broken past 400 reports)
- lab/tmp_work/parse_ips.py — .ips digest (exception/frames/registers/regions)
- lab/tmp_work/neutralize_pdfs.py — device Documents cleanup
- /tmp/dsc24a446/ — extracted 24A446 dyld shared cache + CoreGraphics + disassembly

Commands: generate → spby push → pdfpreview → pymobiledevice3 crash pull → parse_ips.

---

# 2026-11-02 afternoon — arbitrary write VERIFIED in-process; per-process cache slides; dirty pages are COW

## The arbitrary write primitive is verified end-to-end (in-process)

Three in-process `pdfdraw` probes (the app renders the PDF itself via
`CGContext.drawPDFPage`) nailed the mechanism. The in-process frame map is
shifted two slots from the extension map (the decode out-array lands lower in
the app's call chain):

| frame slot | extension map | in-process map |
|---|---|---|
| `[fp-0x120]` params base (x24) | out[95] | **out[93]** |
| `[fp-0x118]` triangle count   | out[96] | **out[94]** |
| `[fp-0x110]` mesh object      | out[97] | out[95] (untouched at R=95) |

Crash evidence trail (`results/crash_pulls_2026-11-01/`):

- `SPBYHelper-2026-11-02-071340.ips`: fault `0x3ff000000000003c` — out[94]'s
  default 1.0-bits (`0x3ff0000000000000`) landed on the params-base slot →
  proved the shift.
- `SPBYHelper-2026-11-02-071522.ips`: fault `0x3` — my count (3) landed on the
  mesh slot → mesh=3, cleanup read `[3+0]`.
- `SPBYHelper-2026-11-02-071751.ips`: **SIGABRT** `POINTER_BEING_FREED_WAS_NOT_
  ALLOCATED` at `cg_shading_type5_draw+2556` — with base@93/count@94/R=95 the
  **three zero-dword writes executed without faulting** (the render reached the
  tail) ⇒ the target page (CG `__DATA_DIRTY` region R5, unslid `0x1e3fc11f0+`,
  runtime base+slide) **accepted the writes**.

The write instruction (cg_shading_type5_draw = unslid `0x183d741a4`):

    0x183d748e0:  add  x22, x24, x28, lsl #4    ; x22 = params + idx*16
    0x183d748e4:  str  wzr, [x22, #0xc]         ; ZERO DWORD at params+idx*16+0xc

Loop bound = `[fp-0x118]` (my count), inner bound = `[mesh+0x48]` (the earlier
R=98 NULL-mesh crash is this deref, now explained at instruction level). The
primitive is: **N zero-dwords at attacker-chosen 64-bit base + i*16 + 0xc,
i = 0..count-1.**

## Why the app cannot survive a landed write (in-process)

The out-array inevitably traverses the VLA region below `[fp-0x140]` on its way
up to `[fp-0x120]`. Slots 89-92 trash `[fp-0x140]`/`[fp-0x138]` (tail-free
guards), and the low slots trash the VLA canary bookkeeping (`csel x23, xzr,
x22, hi` at `0x183d74864`), which sends the tail down the malloc path and the
tail free aborts. The abort is an artifact of the OOB path, not the target.

## Crash-report throttling (readout hygiene)

`consecutiveCrashCount` jumped 18 → 70 → 85 across three reported crashes:
crash **reports are throttled** — "clean" from crash-ls is *not* evidence of no
crash. The app-level journal "SURVIVED" is likewise meaningless for extension
crashes (out-of-process). Reliable readouts: `peekmem` (direct memory read) and
register dumps from whatever reports do land.

## Per-process cache slides (kills blind cache-targeting)

App slide via the new `cgbias` command (dlsym `_CGColorSpaceCreateDeviceGray`,
unslid `0x183c43f34`): **0x5200000, stable across app relaunches** (06:41 →
07:15 → 07:19). Extension crashes: `0x12f2c000` (06:53, 06:55 — stable across
extension relaunches), then `0x12f24000` (07:03, after the app reinstall
restarted the extension host). So:

- the cache slide is **per process-group**, not per boot;
- the extension's slide is stable within a host generation — a control crash
  (slide-independent base, e.g. 2^62) yields the current slide, and an
  immediately-following probe uses it;
- the 07:03 probe failed because it used the pre-restart slide (Δ −0xa08000,
  uniform across all cache images — verified by comparing 10 image bases).

## `__DATA_DIRTY` is COW-per-process (strategic)

The landed writes died with the process: after the abort, a fresh app instance
reads zeros at the landing page. Shared-cache dirty pages are **privatized
(COW) per process** — writes do not propagate cross-process. Consequences:

- cross-process corruption via cache `__DATA`/`__DATA_DIRTY` targets is dead
  (clean `__DATA` is r-x post-fixup; dirty is private);
- the viable escalation is **in-extension self-corruption**: the write lands in
  the *extension's own* COW copy of its dirty data / its heap / its stack —
  the readout for that is the extension's own crash reports (pc/registers),
  not the app.

## App tooling added this session (JBApp/SSHServer.swift, rebuilt+reinstalled)

- `peekmem HEXADDR [NQ]` — vm_read_overwrite-based 8-byte word reads of the
  app's own address space (sees the shared cache mappings; safe on bad
  addresses).
- `cgbias` — dlsym-based live slide oracle for the app's own process.

## Extension-route protocol (for the next session)

1. Fire a control PDF (base `0x4000000000000000`, count 3, R=97): always faults
   at `0x400000000000002c`, slide-independent; the report gives the current
   extension slide.
2. Immediately fire the R=97 probe (base@95, count@96, extension map) with
   base = unslid_target + current_slide.
3. Read the outcome from the probe's own crash (fault addr = base+0x2c ⇒ not
   writable; abort-signature ⇒ landed, tail died — same as in-process).

## Probe index (results/shading_sweep_2026-11-01/)

- `dirtyinp.pdf` / `dirtyinp2.pdf` / `dirtyinp3.pdf` — the three in-process
  calibration probes (R=97/96/95, see crash trail above).
- `txt_*` / `dirty_*` — the pre-reboot interleave batch, fully decoded:
  txt_1/txt_2 crashed at `0x189f3256c` = base `0x189f32540`+0x2c (CG `__TEXT`,
  protection); dirty_0/dirty_2 crashed at `0x1ed31ff8c` = base+0x2c; dirty_1's
  "clean" was a post-crash backoff no-op; iso_a controls (count=0) benign by
  construction.

---

# 2026-11-02 evening — VLA architecture decoded; stack determinism; app-driven loop design

## Extension route: protocol works but renders are scarce

The staged protocol ran end-to-end: host bounce (app reinstall) reset the
crash-loop state (consec 85 → 4) and the control crashed at exactly
`0x400000000000002c` with slide `0x5200000` (same as the app's after the
bounce). But the extension suspends after 1–2 crashes per host generation and
does not relaunch (10+ min waits, app relaunch doesn't help — only a host
bounce does). Extension renders are ~1 per reinstall cycle: fine for final
delivery, too slow for development. **All primitive development moves
in-process** (`pdfdraw` renders every time, full crash reports, instant
relaunch via devicectl).

## Stack determinism (same-PDF renders)

`dirtyinp3.pdf` drawn in two separate app launches (071751, 074102):

| reg | launch 1 | launch 2 | delta |
|---|---|---|---|
| fp  | 0x16d1c5790 | 0x16f465790 | +0x172A0000 |
| x21 | 0x16d1c70e0 | 0x16f4670e0 | +0x172A0000 |
| x22 | 0x16d1c5880 | 0x16f465880 | +0x172A0000 |
| x27 | 0x16d1c7000 | 0x16f467000 | +0x172A0000 |
| x23 | 0x144a14000 | 0x12a984000 | varies |

All stack pointers shift by ONE uniform per-launch delta (64KB-aligned); the
sub-page layout is bit-identical. The heap is unpredictable. **Fake objects
must be stack-based (fp-relative); heap addresses are useless.** A cross-launch
brute force is out (~10^5 4KB candidates over the ~1GB stack range).

## VLA architecture of cg_shading_type5_draw (fully decoded)

```
VLA #1 (x24): the params out-array — THE DECODE DESTINATION. Allocated at
  0x183d747a4-0x183d747b0 (sp-relative); overflow/size-check fallback via
  0x188138470 (heap) at 0x183d747e0.
VLA #2 (x22/x23): the records array. Allocated at 0x183d74828-0x183d74830;
  x23 = x22 (stack) normally, heap fallback at 0x183d74878.
  [fp-0x140] = x22 (stored at 0x183d748bc), [fp-0x138] = x21.
Tail free guard (0x183d74b88): free(x23) is SKIPPED iff x23 == [fp-0x140].
```

So the abort signature = out[89]/out[90] trash broke the guard and free()
ran on the VLA pointer (stack or fallback — neither is freeable). Surviving a
landed write requires out[89] == x23 — i.e. knowing the current fp.

## The write is richer than "zero dwords"

The render loop (`0x183d748e0`-`0x183d74a10`):

```
0x183d74940: str w26, [x22, x24, lsl #2]  ; 4-byte TRIANGLE INDEX writes at
                                          ;   params + idx*16 + comp*4
0x183d748e4: str wzr, [x22, #0xc]         ; zero dword at +0xc (comp 3)
```
Per 16-byte record at the chosen base: `[t, t, t, 0]` dwords, t = 0..count-1.

**Arbitrary-read path via a fake mesh** (`0x183d7490c`-`0x183d74954`): each
record component is computed as `x9 = mesh[0x50] + 24*idx; comp = mesh[0x38] +
mesh[0x20]*records[comp]` and then **`ldr q0, [comp]` — the component is
dereferenced as a pointer and 16 bytes are copied into the out record** (which
feeds the rasterizer). With a fake mesh (base=0, scale=1) the record values
become raw pointers → **arbitrary 16-byte reads whose contents flow into the
rendered bitmap** — the read primitive's exfil channel is the image itself.

## Architecture decision: the app-driven exploit loop

The PDF must embed fp-relative stack addresses that only exist at render time.
Solution: the app builds the probe PDF itself at render time —
(1) read own fp (a local's address), (2) construct the PDF with correct
N-power values in-process, (3) draw, (4) verify survival / peekmem the
landing. No host-side generation, no extension dependency, no flakiness.
The `pdfdraw` command grows into `shading-selftest [BASE_HEX] [COUNT]`
which runs the whole loop and reports; the bitmap gets saved to Documents
for the read-primitive exfil.

## Updated primitive inventory (all disassembly-verified)

1. out-array: chosen 64-bit values → fixed fp-relative frame slots.
2. params writes: `[t,t,t,0]` dwords at a chosen 64-bit base + i*16.
3. fake mesh (out[95] in-process / out[97] extension): controlled inner
   bound, records pointer, scale/base → arbitrary 16-byte reads into the
   bitmap + arbitrary frees (cleanup frees mesh+0x10/0x18/0x38/0x50, mesh).
4. The rendered bitmap is the exfil channel.

---

# 2026-11-02 night — the app-driven loop is live; fp calibration = 0x1068

## New app command: `shading` (JBApp/ShadingSelftest.swift)

`shading [BASEHEX] [COUNT] [BASESLOT] [R] [PAD] [nosave]` — the app builds the
N-power PDF itself (bit-exact port of gen_shading_sweep.py: P = bitPattern 7,
C1 = %.17f of Double(bitPattern:B)/P), draws it in-process, saves the bitmap
to Documents/shading_bitmap.png, and journals the pre-draw state to
Documents/shading_journal.txt (the draw may kill the process — the journal
line and the crash report together carry the full observation).

Validated on-device:
- R=1 (no OOB): draw SURVIVED, bitmap saved (480 bytes) — the pipeline is
  fully functional in the benign case.
- R=95 base@93/count@94 targeting CG `__DATA_DIRTY` R5 (runtime
  `0x1e91c4040` at slide 0x5200000): **SIGABRT tail-free signature — the
  writes landed** — three times in a row (075124/075728/075841), i.e. the
  arbitrary write now fires from the app-built construction, no host-side
  generation involved.

## The fp calibration (the key that unlocks fake objects)

The selftest leaks its own stack address (a local's address) before drawing.
Comparing journal-leak vs crash-fp across two independent launches:

| render | leak | crash fp | leak − fp |
|---|---|---|---|
| 1 | 0x16fe9e668 | 0x16fe9d600 | **0x1068** |
| 2 | 0x16f7d2668 | 0x16f7d1600 | **0x1068** |

**shading_fp = leak − 0x1068 — deterministic across launches.** Every
fp-relative target is computable at render time:

- params base slot [fp−0x120] = leak − 0x1188
- count slot [fp−0x118] = leak − 0x1180
- mesh slot [fp−0x110] = leak − 0x1170
- out[k] (k ≤ 93) = leak − 0x1188 − (93−k)·8
- tail-free guards: [fp−0x140] = leak − 0x11A8, [fp−0x138] = leak − 0x11A0

## Next construction (staged, not yet fired): the survival render + fake mesh

1. Fake mesh object inside the out array (e.g. at out[70] = leak − 0x1240):
   [+0x00]=0 refcount (cleanup skips: ldadd makes −1, old 0 ≠ 1),
   [+0x20]=1 scale, [+0x38]=0 base, [+0x48]=2 inner bound,
   [+0x50]=READ TARGET → the render loop computes component = target's raw
   qword and `ldr q0, [component]` copies 16 bytes into the out record →
   the rasterizer → the bitmap (the arbitrary-read exfil).
2. Mesh pointer: out[95] = leak − 0x1240.
3. Guards: out[89]/out[90] = the values the tail expects (the store-time
   x22/x21 — offsets need one empirical iteration; abort-time registers
   measured fp+0xF0/fp+0x1A50 but store-time values may differ).
4. If the render survives: bitmap saved → decode the read. If the tail still
   aborts: the crash report tells which guard is off — iterate.

The remaining unknowns are one-or-two empirical iterations away; every piece
of machinery needed is now built and verified.



