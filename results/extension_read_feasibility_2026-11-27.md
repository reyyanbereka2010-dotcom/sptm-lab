# Can the crash-fault 8-byte read run inside QuickLookUIExtension? — feasibility assessment

Date: 2026-11-27 · Device refs: MiPhone iPhone14,6, 27.0.1 / 24A446 · Analysis only (no device runs this session)

**Verdict (bottom line first): NOT achievable as an *address-controlled* read inside the extension with
what we have — and the one remaining theoretical avenue (a position-independent, fixed-address read
using a pre-existing shared-cache structure) is insufficiently constrained to call "achievable"; it
needs a concrete offline shared-cache shape-scan (cheap, host-side, not yet run) whose success is
unknown, and even a hit would not restore address control.**

Grounds, in one paragraph: the reading primitive's *delivery* mechanism (an out-of-bounds component
fill) is already position-independent — its destinations are deterministic fp-relative slots and its
values are PDF constants. What is NOT position-independent is the *content*: every load-bearing value
must be an absolute address valid in the victim. With no fp, the only address space whose contents are
known in advance and boot-stable is the dyld shared cache — which is what makes a "structured fake
object hunt" the only live option — but that hunt can only encode a read of whatever the shared cache
already contains at dictated addresses, not a read of a chosen address. Every other route to the
extension's stack pointer (crash-log fp, brute force, side channels) is either stale-per-launch or
impractically slow; the bitmap-exfil channel cannot bootstrap the aim because it is downstream of it.

The rest of this note is the evidence, from the actual artifacts.

---

## 0. What was re-verified this session (from binaries on disk, not prose)

All disassembly below is from `.analysis/glyph_24A446/out/CoreGraphics` (the extracted 24A446 shared
cache image). For that file, **file offset == DSO offset** (verified: bytes at file 0x1471a4 =
`7f 23 03 d5 e9 23 b9 6d ...` = `pacibsp; stp d9,d8`, matching the doc's qwords, and the symbol
table's `_cg_shading_type5_draw` at VA 0x183d741a4 maps to file offset 0x1471a4 exactly).
Working artifacts: `~/.hermes/cache/scratch/ext_analysis/dis_cg_shading_type5_draw.txt` (751 insns,
0x1471a4–0x147d60), `dis_render_triangle_mesh.txt`, `find_slots.py` (frame-slot access census).

### `cg_shading_type5_draw` control flow (DSO 0x1471a4, size 0xbbc)

Three stages, all in one function:

1. **Decode/fill stage** (row loop 0x1473c4→0x147758 + decode loop 0x147400–0x14767c): decodes the
   vertex stream into per-row value arrays (VLAs), then evaluates / fills per-vertex component
   values. The component store loop (`str d2, [x14], #8`, 0x147660) walks **8 bytes per component
   per vertex** with a per-vertex stride of 0x90 — with the app's 98-output function this marches
   far past each vertex's 144-byte slot and **deposits PDF-controlled constants into fixed
   fp-relative frame slots, including the three control slots** ([fp-0x120]/[fp-0x118]/[fp-0x110]).
   This is device-proven (below) and is the plant mechanism.
2. **Span/record stage** (the "t-loop", 0x1478c8–0x1479d8; entry via 0x147898→0x1478a8 or via the
   `[x20+0x10]==0` path at 0x147d18→0x1478c8). Per triangle t, per vertex j∈{0,1,2}:
   ```
   0x1478e0: x22 = x24 + t*16            ; x24 = [fp-0x120]  ("params")
   0x1478e4: str wzr,[x22,#0xc]          ; WRITE 0x... (extension fault site, DSO 0x1478e4)
   0x1478f0: cmp t, [x24m+0x48]; b.hs    ; x24m = [fp-0x110]  ("mesh")
   0x147908: x10 = [x24m+0x50]           ; records base
   0x147914: x10b = [x24m+0x38]          ; base
   0x147918: x11 = [x24m+0x20]           ; scale
   0x147920: x13 = [records + 24t + 8j]  ; records[3t+j]
   0x147924: component[j] = x10b + x11 * x13
   0x147940: str  w26, [x22 + j*4]       ; params[t*16 + j*4] = vertex index; [x22+0xc]=0
   0x14794c: x9 = component[j]
   0x147950: ldr  q0, [x9]               ; READ 16 bytes at component[j] (read fault site, DSO 0x147950)
   0x147954: str  q0, [x23 + v*72]       ; payload into the output record (feeds the rasteriser)
   0x14795c: ldr  d0, [x9,#0x10] + color conversion / ncomp-double copy
   0x1479ac: str  x25(=1.0), [rec+0x20+ncomp*8]  ; alpha
   0x1479c4: cmp  t, [fp-0x118]          ; NOTE: [fp-0x118] is overwritten by code (0x1478b4) with [mesh+0x48]
   0x1479d0: x24 = [fp-0x120]            ; params RELOADED from [fp-0x120] every t
   ```
3. **Render stage** (0x147a0c): `bl #0x3f43f4` = **RenderTriangleMesh**, called with x0 = the record
   buffer (x23), x1 = vertex count, x3 = [fp-0x118] (bound), etc. RenderTriangleMesh then consumes
   the records (it is the fault site of the Nov-23 "group B" extension crashes at DSO **0x3F4744** =
   RenderTriangleMesh+0x350, reading `[x10+8]`). Cleanup at 0x1479e0 runs `#0x47f894` (refcount
   release) on [fp-0x110]: `ldadd -1` on +0x00; only if old==1 does it release +0x10/+0x18/+0x38/+0x50
   — so a fake mesh with +0x00 = 0 skips the free path (as the harness does).

### Exact shape required of the three control slots (this is the answer to "what must be at what offsets")

The t-loop consumes **exactly** these fields (nothing at mesh+0x30 is read; +0x30 was the harness's
name for `records+0x30` = records[6], the wait-until-t=2 deref index):

| slot / field | where | type | requirement |
|---|---|---|---|
| `params` | [fp-0x120] | ptr | **writable** ≥ 16·B bytes; per triangle t: `{w_v0, w_v1, w_v2, 0}` dwords at +16t |
| `bound` B | [fp-0x118] (then := [mesh+0x48]) | u64 | `3 ≤ B ≤ 0x100` (≥3 to reach the t=2 deref; ≤0x100 avoids the VLA size collapse at ≥0x101, which is only relevant to stack layout) |
| `mesh` M | [fp-0x110] | ptr | readable; refcount at +0x00 (32-bit) must not be 1 **if** the render is meant to survive to cleanup (crash-reads die at the read, before cleanup, so it only matters for the bitmap variant) |
| `M+0x20` | mesh field | u64 | scale; must be **1** for a pass-through read (`component = base + scale·records[3t+j]`) |
| `M+0x38` | mesh field | u64 | base; must be **0** for pass-through |
| `M+0x48` | mesh field | u64 | = B (it is also copied into [fp-0x118] by the code at 0x1478b4 and drives the t-loop bound and VLA sizes) |
| `M+0x50` | mesh field | ptr | records base R; `R[0..3B-1]` are loaded (readable); each loaded qword is used as a **pointer** whose target is read for 16+8·ncomp bytes |
| deref order | — | — | t=0 derefs component[0..2] = R[0..2]; t=1 derefs R[3..5]; **t=2 derefs R[6] first — this is the probe index: `far` = the qword at R+0x30** (the verified read: set R = X−0x30 ⇒ far = *(X)) |

So a read of memory at X requires: `R = X−0x30`, `M+0x20 = 1`, `M+0x38 = 0`, `M+0x48 ∈ [3,0x100]`,
`M+0x50 = R`, and **R[0..5] must all be valid pointers to ≥24 readable bytes** (t=0/t=1 must complete
for the fault to occur at R[6] — bit-verified on device: `hrec 0x1 0x18dbf8174 3 3` returned
far = 0x6db923e9d503237f = *(fn+0x00) of the CoreGraphics text, i.e. exactly the intended index).

---

## 1. Can the fake-mesh plant be made position-independent? (structured-fake-object hunt)

**What is already position-independent:** the fill that deposits the plants. Its write addresses are
deterministic fp-relative frame offsets (same function, same frame, same PDF ⇒ same offsets in any
process), and its values are PDF constants. No fp knowledge is needed to *deposit*. The only
fp-dependent thing is **which constants you deposit**, i.e. the values that must be absolute addresses.

**Therefore the question reduces to: can every address-valued plant be replaced by a boot-stable
address that exists in every launch?** The candidate set is the dyld shared cache (and its writable
segments). Confirmed on disk:

- Shared-cache base / per-image addresses are identical across processes and stable within a boot:
  - boot D42318CD (Nov-23): app `VTDraw` *and* every `QuickLookUIExtension` pid crashed at
    pc=0x1986b48e4 / 0x198961744 with CoreGraphics base = **0x19856d000** in both;
  - boot B14DBCEF (Nov-25): CoreGraphics base = **0x18dab1000**.
- But **fps are re-randomized per launch** (25 distinct fps over 28 extension launches in one boot) — see §3.

### (a) M (mesh object) and R (records chain) must be pre-existing shared-cache structures

They cannot be built: the plants can only *name* constants, and the frame's own addresses are unknown.
So we need a `(M, R)` pair already present in the read-only shared cache satisfying the table above:

- `M+0x00 ≠ 1` (32-bit)
- `M+0x20 == 1` exactly
- `M+0x38 == 0`
- `M+0x48 ∈ [3,0x100]`
- `M+0x50 = R`, with `R` a readable data region whose **first six qwords are themselves valid
  pointers to ≥24 readable bytes**, and whose seventh qword `R+0x30` is the (fixed) "read payload".

Plausibility: this is a conjunction over ~10 structured qwords. Individually, each condition is
common in cache data (size fields, small counters); jointly they are restrictive — in particular
`M+0x20 == 1, M+0x38 == 0` adjacent-ish, and six consecutive valid pointers in R. This is
**not scannable in the abstract — but it IS scannable offline**: the 24A446 shared cache is on disk
(`.analysis/glyph_24A446/`, and the file offsets map to boot addresses exactly once the slide is
applied). A shape scan is a cheap host-side experiment (no device) and should be run before this
avenue is called either way. My judgment: **low-to-moderate chance a pair exists; and if it does,
its product is a FIXED-address read** — the value read is `*(R+0x30)` for whatever the cache happens
to hold there, not an address we choose, and one pair buys at most a couple of qwords. It would
demonstrate "the read ran inside the extension", not an arbitrary read in the extension.

### (b) `params` (the write target) — writable and boot-stable

Even the crash-read needs `params` writable before the read (each t writes `{...}` dwords at
`params+16t`; the extension's existing crash is exactly this store failing at `1.0+0x10+0xc`). A
boot-stable writable address is needed: the natural candidates are the **writable shared-cache
segments (__DATA / __DATA_DIRTY of cached dylibs — private COW, same VA in every process, writable)**.
That is a solved problem class (any specific writable DSC page chosen; address stable per boot). If
the operative behaviour is instead that `[fp-0x120]` is code-set to a stack VLA (see the open item in
§5), then `params` is benign automatically and only (a) remains.

### (c) What the PI variant cannot do

- Cannot choose the read address (dictated by cache content).
- Cannot restore address control in the extension: address control would need the *frame's* addresses,
  which is fp, which is the blocker.
- Still carries residual gates: the trigger must actually fire out-of-process (the Nov-25 session
  could not produce a fresh extension render at all; the extension backs off after crashes —
  `consecutiveCrashCount=4`, `throttleTimeout=10` in the 11-25 report); and after a successful read
  the payloads flow into RenderTriangleMesh (the group-B crash shows it faults on garbage records —
  acceptable for the crash channel, fatal for any surviving render).

---

## 2. Non-crashing leak channel (bitmap exfil): does any exist from the extension? — No, and here is the exact reason

The bitmap channel is real in outline: the read payload (`ldr q0,[x9]` → `str q0,[x23+v*72]`) is copied
into the vertex records, and those records are what RenderTriangleMesh rasterises — so bytes read by
the primitive *do* have a path into rendered output. But:

1. **It is downstream of the aim, not a substitute.** To leak *a stack pointer* you must read from a
   memory location that contains one. The extension frame does contain stack pointers (e.g. the
   function itself stores `sp` into [fp-0x148] at DSO 0x147298, and saved x29s live all over the
   frame) — but addressing any of those locations requires knowing fp, which is exactly what is
   missing. There is no location outside the frame that is *known addressable without fp* and
   contains a stack pointer. So the bitmap channel cannot produce the first fp; it can only exfiltrate
   *after* aiming is solved.
2. **Today it is blocked earlier still: the render never survives.**
   - Extension, control/app PDF: dies at the params store (far = 0x3ff000000000001c, t=1) — the OOB
     fill itself clobbers the control slot with the default 1.0, so the store base is the bits of 1.0.
   - Extension, group B: dies inside RenderTriangleMesh (DSO 0x3F4744) on garbage records.
   - In-process: "survival" was never achieved either — it is structural: when the records alias the
     frame (the default construction), the consumed derefs are the control slots themselves, and one
     of them is the triangle count, which must hold a small integer (observed far = 3).
3. Even with survival, the leaked bytes must simultaneously be a *renderable* vertex record for
   RenderTriangleMesh — an extra shape constraint on the exfiltrated value. And the extension must
   hand the bitmap back (it does render into a surface the presenter displays; reading it back via the
   app is plausible but has never been demonstrated here).

So: no non-crashing leak of a stack address exists with this primitive, and the bitmap path does not
change the aiming equation. It becomes interesting only *after* fp is solved by some other means.

---

## 3. Any other route to the extension's stack address within one boot?

Measured facts (from 28 QuickLookUIExtension crash reports of boot D42318CD — 25 distinct fps — plus
the 11-25 report; script output `~/.hermes/cache/scratch/ext_analysis/ql_samples.json`):

- fp per launch, two recurrent thread sites with **constant low 16 bits**:
  `fp ∈ {0x1_0WW_858a0}` (params-write fault) and `fp ∈ {0x1_0WW_852f0}` (RenderTriangleMesh fault),
  plus occasional main-thread-stack hits (0x16f_xxxx_92f0). Observed W values span 0x138–0x678
  (≈5.5 MB range, granularity ≥0x10000 — every sample is X*0x10000 + constant-suffix).
- So fp = (per-launch random slide ≥ ~8–10 bits) + (deterministic per-site offset). A crash-leaked fp
  tells you nothing about the next launch — **confirmed by data**, not assumed.

Routes considered:

1. **Crash-report fp** — stale by construction (above). Useless for a next-render construction.
2. **Brute-force the slide** — cost it: one aimed PDF per trial (host regeneration), one extension
   render + crash per trial, ~1000+ candidate slides per read at the observed granularity, with a
   throttled, UI-driven trigger (~1 render/minute best case, extension backoff between generations,
   crash-report pull to score each hit). Order of magnitude: **tens of hours per qword**, with an
   automation surface (present-and-hold + pull) this repo has never built. Exists in principle,
   impractical, and out of scope here.
3. **Self-leak in the extension** (the app's stackLeak approach) — requires code execution in the
   extension, which is what the chain is trying to obtain. Circular.
4. **In-frame stack values as read targets** — every concrete idea (read the saved-sp slot
   [fp-0x148], read a saved x29 near fp) reduces to "aim at fp−K", i.e. needs fp. Circular.
5. **Entitlement/debug channels (task_for_pid/debugserver on a system extension)** — not available to
   a sandboxed app; same class of blocker as documented elsewhere in the repo. Not re-litigated.

Conclusion for (3): no viable route within a boot. The only fp-free readouts of this process are
(a) crash reports of dead launches, and (b)... nothing else identified.

---

## 4. Why the extension's observed behaviour matches this model (for the record)

- The extension's own crashes are **the same bug, same build, same DSO offsets** as the app's:
  params-write fault `str wzr,[x22,#0xc]` at DSO 0x1478e4 with `x24 = [fp-0x120] = 1.0-bits`,
  `x27 = ncomp = 1`, `x26 = 3` (t=0 had completed), `x28 = 1` — i.e. the extension ran the whole
  phase-1 chain, survived t=0, and died when the params slot held a default `1.0` instead of a valid
  address. That is the plant-not-transferred failure, observed at register level.
- The 18:39:57 crash (far=0x414148ad ⇒ `[fp-0x120] = 0x41414141` at t=0x76) shows a **non-default
  value was delivered into the control slot in an extension run** — i.e. the deposit mechanism in the
  extension carries non-default constants, which is the one fact the PI plan needs to build on (it has
  not yet been shown with an *address-valued* plant intended for it, e.g. a boot-stable constant).
- Nov-23 fps in one boot: 0x1013858a0 … 0x1067858a0 (params-write site) and 0x1014852f0 … 0x105b852f0
  (RenderTriangleMesh site) — the full sampled list is in §3's artifact.

## 5. Open item (flagged honestly, does not change the verdict)

Static reading and device behaviour disagree on one micro-detail: the code stores `x24` (a VLA base —
a stack address) into [fp-0x120] once before the t-loop (0x1478d8–0x1478dc, byte-verified A8 83 00 D1 /
18 01 10 F8), and reloads it every iteration (0x1479d0); yet device register dumps show [fp-0x120]
holding the **planted constant** at fault time (fm21: x22 = plant+0x20; Nov-7 frame dump: s95 = the
planted params). Both cannot be naively true; the device wins as the operative model (and the
extension's `1.0` crash requires it too — a stack-based [fp-0x120] would not fault). The unresolved
detail is *which store to [fp-0x120] lands last* (a fill-writer ordering subtlety I could not pin
down statically). It does not affect the assessment: in both models the destination is a
deterministic fp-relative slot and the stored value is either a PDF constant or a stack address; the
PI question (can the value be a boot-stable constant) and the marks of §1–§4 are unchanged.

## 6. Bottom line and what would change it

- **Address-controlled read in the extension: NOT achievable with what we have.** No fp-independent
  way to name the extension's frame; no leak channel that returns a stack address; brute force
  impractically slow (~10³ tries/read at measured entropy).
- **Fixed-address read via a shared-cache `(M, R)` pair: needs-a-scan-to-decide.**
  - Concrete next step (host-only, no device): scan the extracted 24A446 shared caches for pairs
    `(M, R)` matching the §1(a) table (m=1 · size field in [3,0x100] · six consecutive valid-pointer
    qwords at R · refcount≠1 at M+0x00). If none exist, the extension read is closed outright.
  - If one exists: the remaining device work is a render-success + trigger campaign (engineer the PI
    PDF with M/R/params constants; get the extension to render it; read `far` from its crash report),
    with the known throttling caveats. That campaign was not (and could not be, per scope) run here.
- **Bitmap exfil**: orthogonal and downstream; cannot leak fp; requires survival + a renderable
  payload; not a path to the aim.

**What would change the answer:** a shared-cache pair from §1(a) plus a reliable out-of-process fire;
or a second, independent leak primitive in the extension that returns a live stack address; or an
aiming primitive whose targets are all boot-stable by construction (none identified).

## Artifacts

- `~/.hermes/cache/scratch/ext_analysis/dis_cg_shading_type5_draw.txt` — full annotated disasm
  (751 insns, DSO 0x1471a4–0x147d60), the ground truth for §0/§1.
- `~/.hermes/cache/scratch/ext_analysis/dis_render_triangle_mesh.txt` — RenderTriangleMesh head
  (fault site 0x3F4744 = +0x350).
- `~/.hermes/cache/scratch/ext_analysis/ql_samples.json` — all QuickLookUIExtension crash reports
  parsed (boot, pid, fp, pc, far) incl. the 26-sample fp distribution of boot D42318CD.
- `~/.hermes/cache/scratch/ext_analysis/find_slots.py` — census of all frame-slot accesses in
  cg_shading_type5_draw (writers/readers of [fp-0x110]/[fp-0x118]/[fp-0x120] and friends).
- Evidence reports: `results/QuickLookUIExtension-2026-11-25-145053.ips`,
  `results/iosurface_reclaim_miphone_2026-11-18/devruns/m2scaler_filtered_ring_2026-11-23/panics_post/QuickLookUIExtension-2026-11-23-*.ips`,
  `results/cg_shading_span_store_2026-11-07.txt` (device frame dump showing s95/s97 plant delivery).
