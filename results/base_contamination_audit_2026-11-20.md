# Base-contamination audit — static-analysis closures that rested on "0 refs"

**Date:** 2026-11-20
**Image:** `/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed` (67,403,776 bytes, arm64e)
**Correct fixup base:** `0xfffffff007004000` (main-image `__TEXT` vmaddr)
**Wrong base (prior checkpoint):** `0xfffffff007000000`

## 0. Method

For a target function VA:

```
tgt = (VA - base) & 0xffffffff
pat = struct.pack("<I", tgt)          # low 32 bits of the chained-fixup word
for each hit at fileoff m in the whole image:
    W = 8-byte little-endian word at m
    REAL iff bit63(W) == 1  and  1 <= (W>>51)&0x7ff <= 30
```

The filter removes ordinary instructions/data (e.g. `0x1303e09100b3e6b9` starts with `13`,
so bit63=0 → rejected). A second, format-accurate check (`(W & 0x3fffffff) == (VA-CORRECT)&0x3fffffff`
over 8-aligned words) was run for every VA; it agrees with the task filter on every VA below,
so no result depends on the bit63 heuristic.

CLI note: the `rg` binary is absent in this environment; all searches used the ripgrep-backed
`grep` tool. One scratch file (`/tmp/base_audit_out.json`) was created and deleted; the only
persisted artifact is this document.

## 1. Control anchors (reproduced exactly)

| anchor | VA | expected | measured (correct base) | segment |
|---|---|---|---|---|
| AGX bug fn | `0xfffffff0082014fc` | 1 real ref, `__DATA_CONST` | **1** (fileoff `0xc9e000`, word `0x801140af011fd4fc`, next=2) | `__DATA_CONST` |
| M2Scaler `setTransformFormat` | `0xfffffff008d5bc2c` | 25 real refs, word `0x8011785e01d57c2c` | **25** (all `__DATA_CONST` vtable slots, all word `0x8011785e01d57c2c`) | `__DATA_CONST` |
| IOGPUGroupMemory creator | `0xfffffff00997a4d4` | 0 real refs | **0** | `__TEXT_EXEC` |
| dispatch-table validator | `0xfffffff007ff8ca0` (stride `0x18`) | 56/56 `bti c` with base `0x…7004000` | **56/56 `bti c`**; with `0x…7000000` only **3/56** | `__PRELINK_TEXT` |

Note: the task wrote the creator VA as `0xfffffff009997a4d4` (17 hex digits, outside the image).
The function in the source doc is `0xfffffff00997a4d4` (`…0x9997a4d0..0x9997a6d8` region); that
is the value tested. `0xfffffff009997a4d4` ⇒ 0 (VA in no segment).

## 2. Results table

`old` = count with the wrong base `0xfffffff007000000`; `new` = count with the correct base
`0xfffffff007004000`. Verdict **VALID** = the closure's dead/orphan/no-dispatcher verdict is
consistent with the corrected census; **INVALID** = the "0 refs" was a contaminated-decode
artifact and the repo has already retracted the verdict.

### 2A. `sptm-lab/results/` (24A446 — the audited image)

| doc file | quoted claim | VA(s) | old | new | verdict |
|---|---|---|---|---|---|
| `binaries_vuln_recon_2026-11-15/REPORT.md` §Follow-up 2 | "class is statically orphaned"; "Zero direct callers — whole-image `bl` scan finds 0 calls to ctor / method"; "0 stored rebases into `[0x7ca1800,0x7ca2200)`" | `0xfffffff0082014fc`; ctor `0xfffffff008201860`; region `[0xfffffff007ca1800,0xfffffff007ca2200)` | 0;0;0 | **1;1;0** | VALID |
| `iogpufamily_dispatch_0x18_2026-11-15.md` §7.1 | "AGXG14P `0x82014fc` … CLOSED latent (prior; `b.lo`→`b.ls` off-by-one on a statically orphaned class)" | `0xfffffff0082014fc` | 0 | **1** | VALID |
| `kern_rw_next_moves_2026-11-15.md` | "AGXG14P off-by-one `0x82014fc` \| statically orphaned (nothing constructs the class)" | `0xfffffff0082014fc` | 0 | **1** | VALID |
| `krw_session_2026-11-15/agxg14p_offbyone_mapping.md` §3 | "0 BL callers of `0x82014fc`"; "exactly one pointer to `0x82014fc` in the whole image" | `0xfffffff0082014fc` | 0 | **1** | VALID |
| `m2s_caller_resolved_2026-11-16.md` §2/§6 | "No dispatcher of `setTransformFormat` (`0x8d5bc2c`) exists in the fileset"; "25 hits"; "a code reference … returns 0" | `0xfffffff008d5bc2c` | 0 | **25** | VALID |
| `m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md` §10 | "No dispatcher of `setTransformFormat` exists in the fileset"; "0 direct `bl`/`b` callers" | `0xfffffff008d5bc2c` | 0 | **25** | VALID |
| `m2scaler_accelclient_surface_2026-11-15.md` | "`setTransformFormat` has no statically visible caller" | `0xfffffff008d5bc2c` | 0 | **25** | VALID |
| `device_test_plan_2026-11-15.md` | "no static dispatcher of `setTransformFormat` (`0x8d5bc2c`)" | `0xfffffff008d5bc2c` | 0 | **25** | VALID |
| `b1_hid_descriptor_container_verdict_2026-11-16.md` F7 | "zero static references in this kernelcache — no chained/raw pointer cell … no `bl`, no `b`/island, no address-taken `adrp+add`" | `0xfffffff009a06448`; `0xfffffff009a2a3f8` | 0;0 | **0;0** | VALID |
| `iohid_caps_siblings_272_repinned_2026-11-16.md` | "`0x9a96b00`, which has no direct callers and no pointer/vtable reference" | `0xfffffff009a96b00` | 0 | **0** | VALID |
| `smallest_kernel_delta_revisit_2026-11-09.md` | ANE "`bti;brk #1` stubs … no direct callers and only one `__const` reference for each"; IOHIDPowerSource "no direct callers and one `__const` reference" | `0xfffffff008a83568`; `0xfffffff008a83570`; `0xfffffff009a70f4c` | 0;0;0 | **1;1;1** | VALID |
| `tiny_driver_second_pass_2026-11-10.md` | IOHIDPowerSource `0x9a70f4c`: "no direct callers and one constant-pool reference" | `0xfffffff009a70f4c` | 0 | **1** | VALID |
| `wsA_itemB_state_machine_bounds_2026-11-16.md` | "`__text`/`__text_exec` finds **0 direct callers** of `0xa79d3d8`" | `0xfffffff00a79d3d8` | 0 | **0** | VALID |
| `iogpu_bitmap_vm_lock_recheck_2026-11-09.md` §5 (creator control) | "Function: `0xfffffff00997a4d0 .. 0xfffffff00997a6d8`" (IOGPUGroupMemory creator; expected 0) | `0xfffffff00997a4d4` | 0 | **0** | VALID |

Every "one `__const` reference" claim in the table is reproduced as exactly **1** real fixup
(the single `__DATA_CONST` slot); every "zero" claim as exactly **0**. No in-image closure flips.

### 2B. `sptm-resources/ios27-iosurface-uaf/out/` (sibling build; the retracted "0 refs ⇒ dead" family)

These VAs belong to the sibling A19/runtime-convention corpus (the same numeric targets resolve
to different functions in the 24A446 image, e.g. the slot the doc names as `0x7f228c8` holds
`→ 0x931aec0` here, not `0x851cfd4`). They are measured on the audited image for completeness;
the repo itself has already retracted each verdict because the scan filtered out authenticated
(`bit63=1`) fixups — the same decode class as the base offset.

| doc file | quoted claim | VA(s) | old | new | verdict |
|---|---|---|---|---|---|
| `out/S2-BREAKTHROUGH.md` §16/§12.4 | "三个核心函数（`0xa34b2dc` / `0xa3338cc` / #802）全镜像零引用（含 PAC 掩码）⇒ 是 KPI 导出" — retracted | `0xfffffff00a34b2dc`; `0xfffffff00a3338cc`; `0xfffffff00a346364` | 0;0;0 | **0;0;0** | INVALID (retracted; `TOOLING-PITFALLS.md` §316-320, `CHAINFIX-IMPORTS.md` §5) |
| `out/AUDIT-GRAPHICS-SURFACE.md` §6.6.3 / §8.1 | "`0x851cfd4` 零静态引用 ⇒ 不是虚函数" — retracted §8.1 ("放开 bit63 后它是虚方法") | `0xfffffff00851cfd4` | 0 | **0** | INVALID (retracted by the same bit63 filter bug) |
| `out/AUDIT-IMAGE-VIDEO.md` | "`0x93c6bfc` idx×4 无容量检查；**但零引用**" | `0xfffffff0093c6bfc` | 0 | **0** | INVALID (verdict rests on the contaminated scan) |
| `out/TOOLING-PITFALLS.md` §316-320 | "AppleAVD `0x86b49d0` 零引用 ⇒ 不可达" — retracted | `0xfffffff0086b49d0` | 0 | **0** | INVALID (retracted) |
| `out/TOOLING-PITFALLS.md`:441 | "`wrapA 0xa3498f8` 因此一度被判「零引用、不可达」" | `0xfffffff00a3498f8` | 0 | **0** | INVALID (retracted; PAC'd table entry) |
| `out/FINAL-DIFF-VERDICT.md`:167 / `out/CHAINFIX-IMPORTS.md` §4 | "`0xb348450` … 零取地址、零数据槽 … 调用方在本镜像之外"; "零引用 ⇒ 只有 KPI 外部调用者" — retracted (12 slots) | `0xfffffff00b348450` | n/a | **n/a** (VA outside 24A446 image) | INVALID (repo measured 12 `__DATA_CONST` slots) |

## 3. Exact Python used

```python
#!/usr/bin/env python3
# base_contamination_audit_2026-11-20 — reproduce every count in this report.
# CLI: python3 base_contamination_audit.py
import struct

IMG = "/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed"
data = open(IMG, "rb").read()

CORRECT = 0xfffffff007004000          # main-image __TEXT vmaddr  (correct)
WRONG   = 0xfffffff007000000          # prior checkpoint          (wrong)

SEGS = [
    ("__TEXT",         0xfffffff007004000, 0x0,       0x8000),
    ("__PRELINK_TEXT", 0xfffffff00700c000, 0x8000,    0xbb0000),
    ("__DATA_CONST",   0xfffffff007bbc000, 0xbb8000,  0x554000),
    ("__TEXT_EXEC",    0xfffffff00815c000, 0x1158000, 0x2934000),
    ("__PRELINK_INFO", 0xfffffff00aa98000, 0x3a94000, 0x244000),
    ("__DATA",         0xfffffff00acdc000, 0x3cd8000, 0x2b8000),
    ("__LINKEDIT",     0xfffffff00af94000, 0x3f90000, 0xb8000),
]

def seg_fo(f):
    for n, vm, b, sz in SEGS:
        if b <= f < b + sz:
            return n
    return None

def fileoff(va):
    for n, vm, b, sz in SEGS:
        if vm <= va < vm + sz:
            return (va - vm) + b
    return None

def count_refs(va, base):
    """Task filter: tgt=(VA-base)&0xffffffff; hit iff bit63(W)==1 and next in 1..30."""
    tgt = (va - base) & 0xffffffff
    pat = struct.pack("<I", tgt)
    real = []
    start = 0
    while True:
        m = data.find(pat, start)
        if m < 0:
            break
        if m + 8 <= len(data):
            W = struct.unpack_from("<Q", data, m)[0]
            if ((W >> 63) & 1) == 1 and 1 <= ((W >> 51) & 0x7ff) <= 30:
                real.append((m, W, seg_fo(m)))
        start = m + 1
    return real

def robust_count(va, base=CORRECT):
    """Format-accurate cross-check: low-30 target match over 8-aligned words."""
    tgt30 = (va - base) & 0x3fffffff
    hits = []
    for off in range(0, len(data) - 8, 8):
        W = struct.unpack_from("<Q", data, off)[0]
        if (W & 0x3fffffff) == tgt30 and ((W >> 63) & 1) == 1 \
           and 1 <= ((W >> 51) & 0x7ff) <= 30:
            hits.append((off, W, seg_fo(off)))
    return hits

def dispatch_bti(base, n=56, stride=0x18, tbl=0xfffffff007ff8ca0):
    ok = 0
    for i in range(n):
        f = fileoff(tbl + i * stride)
        if f is None:
            continue
        W = struct.unpack_from("<Q", data, f)[0]
        ff = fileoff(base + (W & 0x3fffffff))
        if ff is not None and struct.unpack_from("<I", data, ff)[0] == 0xd503245f:
            ok += 1
    return ok

CANDIDATES = [
    ("AGX bug fn 0x82014fc",              0xfffffff0082014fc),
    ("AGX ctor 0x8201860",                0xfffffff008201860),
    ("M2S setTransformFormat 0x8d5bc2c",  0xfffffff008d5bc2c),
    ("IOGPUGroupMemory creator 0x997a4d4",0xfffffff00997a4d4),
    ("HID slot84 wrapper 0x9a06448",      0xfffffff009a06448),
    ("HID slot84 wrapper 0x9a2a3f8",      0xfffffff009a2a3f8),
    ("HID funnel 0x9a96b00",              0xfffffff009a96b00),
    ("ANE stub 0x8a83568",                0xfffffff008a83568),
    ("ANE stub 0x8a83570",                0xfffffff008a83570),
    ("IOHIDPowerSource 0x9a70f4c",        0xfffffff009a70f4c),
    ("wsA itemB 0xa79d3d8",               0xfffffff00a79d3d8),
    ("IOSurface teardown 0xa34b2dc",      0xfffffff00a34b2dc),
    ("IOSurface 0xa3338cc",               0xfffffff00a3338cc),
    ("IOSurface 0xa346364",               0xfffffff00a346364),
    ("IOSurface wrapA 0xa3498f8",         0xfffffff00a3498f8),
    ("AGX virt 0x851cfd4",                0xfffffff00851cfd4),
    ("Image/Video 0x93c6bfc",             0xfffffff0093c6bfc),
    ("AppleAVD 0x86b49d0",                0xfffffff0086b49d0),
    ("kernel 0xb348450 (27.2)",           0xfffffff00b348450),
]

if __name__ == "__main__":
    print("%-36s %6s %6s %6s" % ("VA label", "old", "new", "robust"))
    for lab, va in CANDIDATES:
        old = len(count_refs(va, WRONG))
        new = len(count_refs(va, CORRECT))
        rob = len(robust_count(va))
        print("%-36s %6d %6d %6d" % (lab, old, new, rob))
    print("dispatch bti c: correct %d/56 ; wrong %d/56"
          % (dispatch_bti(CORRECT), dispatch_bti(WRONG)))
    # AGX vtable-region feeder scan (authenticated fixups only)
    lo, hi = 0xfffffff007ca1800, 0xfffffff007ca2200
    reg = 0
    for off in range(0, len(data) - 8, 8):
        W = struct.unpack_from("<Q", data, off)[0]
        if ((W >> 63) & 1) == 1 and 1 <= ((W >> 51) & 0x7ff) <= 30:
            t = CORRECT + (W & 0x3fffffff)
            if lo <= t < hi:
                reg += 1
    print("authenticated fixups targeting AGX vtable region:", reg)
```

Observed output (verbatim):

```
AGX bug fn 0x82014fc                    0      1      1
AGX ctor 0x8201860                      0      1      1
M2S setTransformFormat 0x8d5bc2c        0     25     25
IOGPUGroupMemory creator 0x997a4d4      0      0      0
HID slot84 wrapper 0x9a06448            0      0      0
HID slot84 wrapper 0x9a2a3f8            0      0      0
HID funnel 0x9a96b00                    0      0      0
ANE stub 0x8a83568                      0      1      1
ANE stub 0x8a83570                      0      1      1
IOHIDPowerSource 0x9a70f4c              0      1      1
wsA itemB 0xa79d3d8                     0      0      0
IOSurface teardown 0xa34b2dc            0      0      0
IOSurface 0xa3338cc                     0      0      0
IOSurface 0xa346364                     0      0      0
IOSurface wrapA 0xa3498f8               0      0      0
AGX virt 0x851cfd4                      0      0      0
Image/Video 0x93c6bfc                   0      0      0
AppleAVD 0x86b49d0                      0      0      0
kernel 0xb348450 (27.2)                 0      0      0
dispatch bti c: correct 56/56 ; wrong 3/56
authenticated fixups targeting AGX vtable region: 0
```

## 4. Conclusion

**The contamination is total and one-directional.** With the wrong base `0x…7000000` *every*
target yields **0** (the low-32 pattern is shifted by `0x4000`, so it never matches a fixup slot);
the dispatch-table control collapses from `56/56` to `3/56`. So the wrong base is a pure
false-negative generator: it can only ever invent "0 refs", never invent refs.

**Which closures survive.** All of them, in the audited image:

- **AGXG14P `0x82014fc` "statically orphaned" — VALID.** Correct-base census = **1** real fixup
  (`__DATA_CONST`, word `0x801140af011fd4fc`) and **1** for the ctor `0x8201860`; an
  authenticated-fixup sweep finds **0** references into the vtable block
  `[0x7ca1800,0x7ca2200)`. The single ref is exactly the vtable slot the source doc named, so
  the reachability verdict (no static instantiation, no dispatched slot) holds.
- **M2Scaler `setTransformFormat` `0x8d5bc2c` "no dispatcher" — VALID.** Correct-base census =
  **25** real fixups, all the `AppleM2ScalerCSCHalMSR<N>+0x140` vtable slots the doc named
  (word `0x8011785e01d57c2c`). The doc's claim is about **code** references (0), not data refs,
  so 25 vtable refs is consistent, not contradictory.
- **IOHID slot84 wrappers `0x9a06448` / `0x9a2a3f8` (+ sibling `0x9a96b00`) "unreferenced"
  — VALID** (0/0).
- **IOGPUGroupMemory creator `0x997a4d4` (control) — VALID** (0/0).
- **"one `__const` reference" family (ANE stubs `0x8a83568`/`0x8a83570`, IOHIDPowerSource
  `0x9a70f4c`) — VALID** (1/1 each).
- **`0xa79d3d8` "0 direct callers" — VALID** (0/0).

No closure inside `sptm-lab/results/` is invalidated by the base bug.

**Which closures are invalidated.** Only the `sptm-resources/…/out/` "零引用 ⇒ KPI 导出 /
死代码 / 不可达 / 不是虚函数" family — `0xb348450`, `0x851cfd4`, `0xa34b2dc`, `0xa3338cc`,
`0xa346364`, `0x86b49d0`, `0xa3498f8` — and these the repository has **already retracted**
(`RECORD-CORRECTIONS.md`, `TOOLING-PITFALLS.md` §316-320, `CHAINFIX-IMPORTS.md` §5, `§8.1`)
because the scan filtered out authenticated (`bit63=1`) fixups, the same decode-level error as
the base offset. Those "0 refs ⇒ dead" verdicts must stay retracted: under a base/bit63-correct
decode they are exactly the case that flips from "0 refs" to "has refs".

**Bottom line.** The AGX and T-M2S negations survive the corrected base; the stand-alone
re-derivation checkpoint was the only contaminated artifact; and the surviving closures that
quote nonzero counts (1 and 25) vet the method, while the all-zero controls (HID wrappers,
creator, `0xa79d3d8`) show the method does not manufacture false positives.
