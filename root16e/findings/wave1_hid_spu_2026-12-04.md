/**
 * [INPUT]: flat `kernelcache.release.iPhone17,5` on BOTH sides of the delta — A
 *          `lab/kc/23E254/23E254__iPhone17,5/…` (build 23E254, iPhone17,5 /
 *          t8140 / arm64e) and B `lab/kc/27.0.1/24A446__iPhone17,5/…` (build
 *          24A446, same device); shared dispatch2022 dispatcher
 *          `0xfffffff00ae2e2c0`; tooling `uc23_dispatch_refs.py`,
 *          `uc23_table.py`, `uc23_copyscan.py`, `iohid_caps_enum_v2.py`,
 *          `kext_idxstore_delta.py`, `kext_delta_scan.py`; the openable-user-
 *          client copy audit `findings/app_openable_uc_copy_audit_2026-12-03.md` and
 *          the caps-table closure `results/iohid_caps_false_positive_check_2026-11-18.md`.
 * [OUTPUT]: per-service external-method inventory on 23E254 (IOHIDFamily shared
 *           type-2 tables + AppleSPU tables); the caps-table reader family (8 sites)
 *           with the two unguarded fixed-index readers and exact instructions; the
 *           23E254→24A446 indexed-store/guard delta (clean negative) for IOHIDFamily
 *           and AppleSPU*; the concrete OOB-read candidate and its limits.
 * [POS]: host-only static audit of the six app-openable HID/SPU services on 23E254.
 *        Cross-kext; anchors on the 2022 dispatcher/table ABI and the caps-table
 *        reader fingerprint. No device interaction; no trigger sent. Every address
 *        is a KASLR-slide-relative static VA in the named build.
 */

# Wave 1 — HID / SPU external-method surface and input→memory trace, `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1), iPhone17,5 /
t8140 / arm64e. Diff side (B): flat `kernelcache.release.iPhone17,5`, build
`24A446` (iOS 27.0.1), same device `iPhone17,5` / t8140.
**Correction (2026-12-11):** the first version of this receipt used
`lab/kc/kernel-24A446.decompressed` as the B side — that file is the iPhone14,6 /
t8110 (A15, 256-kext) image, not the 16e, so §4's delta was a cross-device
T8140→T8110 comparison. §4 is re-measured below on the flat t8140 pair. §1 and
§3 are 23E254-only measurements and were already the correct t8140 image.
Method: host-only capstone disassembly, `[O]bserved` in the named build unless
tagged `[I]nferred`. The shared 2022 dispatcher `0xfffffff00ae2e2c0` and the
`IOExternalMethodDispatch2022` ABI (stride `0x28`; `+0x0c` structure-in
`0xffffffff` = unbounded) are reused unchanged from the app-openable audit.

Scope: the six app-openable type-2 services named for this wave —
`AOPTouchHIDDriver`, `AppleProxHIDEventDriver`, `AppleSPUHIDDriver`,
`AppleSPUVD6287`, `IOHIDEventDriver`, `AppleM68Buttons` (all `types=[2]` in
`findings/data/dev_svcscan_all.txt`).

---

## 1. External-method inventory — many clients, one shared table

Dispatch2022 tables on `23E254`, re-derived from the shared dispatcher's callers
(`uc23_dispatch_refs.py`, 44 call sites image-wide). None of `AOPTouchKext`,
`AppleProxDriver` or `AppleM68Buttons` owns a 2022 table `[O]` — their type-2
clients dispatch through IOHIDFamily's shared tables. This is the "clients share
one table" property: the six services differ by driver instance, not by the
external-method table.

| service | owning kext | external-method table |
| --- | --- | --- |
| `IOHIDEventDriver` | `com.apple.iokit.IOHIDFamily` | shared IOHIDFamily tables (§1a) |
| `AOPTouchHIDDriver` | `com.apple.driver.AOPTouchKext` | none owned → IOHIDFamily type-2 client |
| `AppleProxHIDEventDriver` | `com.apple.driver.AppleProxDriver` | none owned → IOHIDFamily type-2 client |
| `AppleM68Buttons` | `com.apple.driver.AppleM68Buttons` | none owned → IOHIDFamily type-2 client |
| `AppleSPUHIDDriver` | `com.apple.driver.AppleSPU` | `AppleSPUHIDDriverUserClient` tables (§1b) |
| `AppleSPUVD6287` | `com.apple.driver.AppleSPU` | `AppleSPUHIDDriverUserClient` tables (§1b) |

IOHIDFamily user-client classes present as strings `[O]`:
`IOHIDEventServiceUserClient`, `IOHIDLibUserClient`,
`IOHIDEventServiceFastPathUserClient`, `IOHIDResourceDeviceUserClient`,
`IOFastPathUserClient`. AppleSPU exposes `AppleSPUHIDDriverUserClient`
(`AppleSPUHIDDriverUC.cpp`) `[O]`. The exact vtable→table attribution is not
resolved (the class vtables are PAC-signed, so no plain pointer to the
`externalMethod` bodies exists image-wide `[O]`); the tables below are therefore
reported as the IOHIDFamily shared type-2 set, not one-per-class.

### 1a. IOHIDFamily type-2 tables `[O]` (`uc23_table.py`)

All entries have empty entitlement strings, i.e. no `ent=` gate.

| table VA | entries | variable-size selectors (`structIn=0xffffffff`) |
| --- | --- | --- |
| `0xfffffff00811a1c0` | 3 | sel0 (sIn=1), sel2 (sIn=2, sOut var) |
| `0xfffffff008124fb0` | 5 | sel2 (sIn=2), sel4 (sIn=0, sOut var) |
| `0xfffffff008126650` | 6 | sel0 (sIn=1), sel2 (sIn=1, async), sel3 (sIn=2) |
| `0xfffffff00811ac20` | 0 | — (helper/property table, pointer-only) |
| `0xfffffff00788bc70` | 0 | — (helper/property table, pointer-only) |

Dispatch sites (the `externalMethod` overrides): `0x9ce757c`→T1, `0x9d00ca8`→T2,
`0x9d01df8`→T3, `0x9c927e4`→`0x811ac20`, `0x9cb04c8`/`0x9cb04e4`→`0x788bc70` `[O]`.
Selectors 0/2 etc. are the `open`/`close`/report/element entries; selectors 1/3/5
with `structIn=0` are scalar-only.

### 1b. AppleSPU (`AppleSPUHIDDriverUserClient`) tables `[O]`

| table VA | entries | selectors |
| --- | --- | --- |
| `0xfffffff007fc1a98` | 4 | sel0 sIn=1/VAR; sel1 sIn=1/0, sOut var; sel2 sIn=1/VAR, sOut var; sel3 sIn=2/0 |
| `0xfffffff007fc4ae8` | 3 | sel0 sIn=0, sOut var; sel1 sIn=0/0; sel2 sIn=1/0, sOut var |

Dispatch sites: `0x928ccfc`→T1, `0x9291698`→T2 `[O]`.

---

## 2. Input→memory trace — no caller-indexed store in any handler

`uc23_copyscan.py --table` over all five tables reports **zero** register-indexed
stores whose base or index derives from the external-method args; the only
`bl` targets its copy heuristic flagged are PAC-authenticated internal accessors
(`copy[byte]` false positives, e.g. `0x9cdba30`, `0x92b6780`), matching the
app-openable audit's resolution `[O]`.

Consequence: **no selector on these tables exposes a `setReport` /
`setElementValue` / property path that feeds a caller-controlled element index or
report length into a store** (the classic OOB-write shape) or into a
length-driven `memmove`. Same negative as the resolved surface in
`findings/app_openable_uc_copy_audit_2026-12-03.md`, re-confirmed for the exact
six-service table set `[O]`.

The one caller-influenced *index* into kernel memory on this surface is a cap
read in IOHIDFamily, which is **not** an external-method handler (§3).

---

## 3. Caps-table reader family — the fixed-index OOB read `[O]`

`iohid_caps_enum_v2.py` on `23E254` finds 9 `×0x14` multiply sites in 9
functions: 8 caps-table readers + 1 allocator (`umull`, size arithmetic). All 8
readers classify `WRAP-ONLY` — the only check is the 32-bit multiply-overflow
poison (`cmp x8, w8, sxtw` + `movk #0x2bad, lsl #48` + `csel`); **none** has the
`cmp index, caps_count ; b.ge` bound.

| row | fn VA (`23E254`) | `×0x14` site | index source | guard |
| --- | --- | --- | --- | --- |
| 1 | `0xfffffff009c9f898` | `0x9c9fa3c` | caller `w2` (bounded by `cmp w2,record_count`) | WRAP-ONLY |
| 2 | `0xfffffff009c9fc20` | `0x9c9fdd0` | caller `w2` | WRAP-ONLY |
| **3** | **`0xfffffff009ca0004`** | **`0x9ca0054`** | **fixed `records+0x30`** | **WRAP-ONLY** |
| **4** | **`0xfffffff009ca0258`** | **`0x9ca02a8`** | **fixed `records+0x30`** | **WRAP-ONLY** |
| 5 | `0xfffffff009ca5194` | `0x9ca5204` | loop range | WRAP-ONLY |
| 6 | `0xfffffff009ca5250` | `0x9ca52b8` | loop range | WRAP-ONLY |
| 7 | `0xfffffff009caca90` | `0x9cacc54` | caller `w2` | WRAP-ONLY |
| 8 | `0xfffffff009cace84` | `0x9cad054` | caller `w2` | WRAP-ONLY |

Rows 1/2/7/8 are pre-bounded on the record index (`cmp w2, [x19,#0x10] ; b.hs`),
exactly as in 24A446; rows 5/6 tile the caps array and are false positives (prior
closure). Rows **3 and 4 are the surviving defect**: the index is a fixed
`records+0x30` field read with no count check.

### Exact instructions — OOB candidate, `0xfffffff009ca0004` `[O]`

```
0x9ca0030  ldr   w8, [x20]                ; tag
0x9ca0034  mov   w9, #0x6420
0x9ca0038  movk  w9, #0x6869, lsl #16     ; w9 = "hid " (0x68696420)
0x9ca003c  cmp   w8, w9
0x9ca0040  b.ne  ...                      ; not a "hid " container -> bail
0x9ca0044  ldr   x8, [x20, #8]            ; x8 = Feature-record base [container+8]
0x9ca0048  ldp   w9, w8, [x8, #0x2c]      ; w8 = records[1]+8  (fixed off 0x30)
0x9ca004c  sxtw  x8, w8
0x9ca0050  mov   w10, #0x14
0x9ca0054  smull x8, w8, w10              ; index * 0x14
0x9ca0058  ldr   x10, [x20, #0x38]        ; caps base
0x9ca005c  add   x8, x8, #8
0x9ca0060  cmp   x8, w8, sxtw             ; ONLY the 32-bit wrap check
0x9ca006c  movk  x16, #0x2bad, lsl #48    ; wrap poison
0x9ca0070  csel  x11, x11, x16, eq
0x9ca0074  ldr   w8, [x11]                ; *** OOB READ: caps[index]+8 ***
0x9ca0078  stp   w8, w9, [x19]            ; value + records[1]+4 -> output struct
```

Sibling `0xfffffff009ca0258` is instruction-for-instruction identical: site
`0x9ca02a8`, read `0x9ca02c8 ldr w8,[x11]`, copyout `0x9ca02cc stp w8,w9,[x19]`.

Index provenance: `records+0x30` is `record[1]+8`. With fewer than two Feature
records, `record[1]` is not an initialised Feature record — the byte at
`records+0x30` is then the first word of the `+0x18` Input/Output/Collection
array (a descriptor-derived field, not a caps index), so the load is never
compared to the caps count. A 16-bit value gives `0xffff × 0x14 + 8 = 0x13fff4`
(≈1.31 MB) past the caps base; a 4-byte payload gives an index up to `2^32−1`.
The read word is copied into the caller-supplied output struct (`stp`), so the
shape is a disclosure shape, not only a fault shape. [I] on the descriptor field
width; [O] on the missing bound and the read→output store.

### Reachability `[O]`

The reader is reached from the internal element-container method
`0xfffffff009cf067c`, which `bl`s `0x9ca0258` (`@0x9cf06b8`) and folds the
returned struct into the element-container object (`str d0,[x8,#0xf0]` etc.).
`0x9cf067c` has no plain `bl` caller (vtable-dispatched). The input is the
`"hid "` container built by `_HIDOpenReportDescriptor` from a report descriptor,
which the prior B1 closure found hardware/entitlement-gated for uid 501. So: the
unguarded read is **present in the target [O]**, but delivery of an
attacker-controlled descriptor from a sandboxed app is **not established**, and
no user-visible output channel is established.

---

## 4. `23E254` → `24A446` delta — IOHIDFamily and AppleSPU* (CORRECTED, both sides flat t8140)

**CORRECTION (2026-12-11).** The first version of this section used
`lab/kc/kernel-24A446.decompressed` as B. That file is the iPhone14,6 / t8110
(A15, 256-kext) image. The 23E254 (A) side was already the flat t8140 image, so
the A-side VAs are unchanged; the B-side VAs below were t8110 addresses and are
corrected. Proof the old B-side VAs were the wrong device (`va_disasm.py`, both
images): `0x92a0fcc` lands in `AppleSPURose` on t8110 but in `ApplePMGR` on
t8140, and `0x926f1ec` lands in `AppleSPU` on t8110 but in `AppleOnboardSerial`
on t8140. `kext_delta_scan.py` now refuses a cross-device A/B and accepts
`--expect t8140`.

Two lenses were re-run on the flat t8140 pair (A
`lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5`, B
`lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`).

### 4a. Writer-shape lens (`kext_idxstore_delta.py`) — the lens of the §4 table

Functions paired by mnemonic signature then register-preserving Jaccard; only
inserted register-indexed stores and guard→indexed-store hunks are reported. The
per-kext result is **identical** to the pre-correction table:

| kext | paired-changed inserted idx store | new-in-B fn with idx store |
| --- | --- | --- |
| `com.apple.iokit.IOHIDFamily` | 0 | 0 |
| `com.apple.driver.AppleSPU` | 0 | 1 |
| `com.apple.driver.AppleSPUSphere` | 0 | 0 |
| `com.apple.driver.AppleSPURose` | 1 | 0 |

No `guard→indexed-store` hunk in any of them. The two flagged stores are
additive/recompile, not added bounds — B-side VAs corrected to t8140:

- **`AppleSPURose` A `0x92dfd0c` → B `0x96f8d2c`** (old B `0x92a0fcc`, t8110).
  B store `0x96f8dac str x22,[x8,x10]`, `x10 = count*0x14`. The bounding guard
  `ldrb w8,[x0,#0x531] ; cmp w8,#0x3f ; b.ls` is present on **both** sides
  (`23E254` `0x92dfd10`–`0x92dfd18`; t8140 `24A446` `0x96f8d30`–`0x96f8d38`).
  The delta is an addressing-form refactor (`umaddl`+`stur x22,[x8,#0x31]` in the
  target → `add/lsl`+`str x22,[x8,x10]` in 24A446). No bound added `[O]`.
- **`AppleSPU` new fn B `0x96c6f4c`** (old B `0x926f1ec`, t8110).
  `str w11,[x10,x8,lsl #2]` at `0x96c6f74` is bounded by `cmp w5,#6`
  (`0x96c6f60`) + `csel w9,w5,#6,lo` (`0x96c6f68`); the later loop is wrap-poison
  guarded (`cmp x11,w11,sxtw ; movk #0x2bad`). A new, bounded 6-element copy
  helper in 24A446; absent from the target `[O]`.

### 4b. Guard-census lens (`kext_delta_scan.py --expect t8140`)

The broader added-unsigned-bound census on the same pair (guard signal = newly
added `cmp` + unsigned branch / tbz / cbz, address-folded mnemonic diff):

| kext | functions A→B | candidate fns | added unsigned bounds |
| --- | --- | --- | --- |
| `com.apple.iokit.IOHIDFamily` | 2789 → 2808 | 111 | 76 |
| `com.apple.driver.AppleSPU` | 2238 → 2330 | 223 | 43 |
| `com.apple.driver.AppleSPURose` | 667 → 670 | 35 | 4 |
| `com.apple.driver.AppleSPUSphere` | 59 → 59 | 4 | 0 |
| `com.apple.driver.AOPTouchKext` | 94 → 96 | 7 | 1 |
| `com.apple.driver.AppleProxDriver` | 190 → 196 | 24 | 9 |
| `com.apple.driver.AppleM68Buttons` | 328 → 328 | 39 | 61 |

These are candidate guarded branches, not caller-derived-index bounds:
26.4.1→27.0.1 is a major release jump and the list is dominated by
low-similarity mispairs (e.g. `nA=13 nB=146`, `ratio 0.10`) and in-function
internal loop/counter bounds. None is a new bound around a caller-supplied index
or length; the 4a writer-shape lens stays a clean negative.

Caps-table family guard status is **identical** across the two builds
(`iohid_caps_enum_v2.py`: both `{WRAP-ONLY: 8, NO-GUARD: 1}`; the two Class-3
readers pair target↔24A446 at loose similarity 0.79 / 0.80 with the same
instruction shape `ldp w9,w8,[x8,#0x2c] ; smull … #0x14 ; ldr w8,[x11] ;
stp w8,w9,[x19]`). The 24A446-side readers `0xa0e4eec`/`0xa0e5150` were
re-measured on the flat t8140 `24A446` in
`findings/wave2_hid_caps_leak_2026-12-04.md` (§1, with the missing bound as a
**signed** `cmp w8,w9 ; b.ge` landing in `24B119` `0x9a447b4` / `24B156`
`0xa127ab4`). The `index < caps_count` bound is **not** in 24A446 either — it
lands in the later fixed build `24B119` (27.2 per the prior closure).

**Delta verdict — holds on the same-device t8140 pair: no bound was added in
24A446 around a caller-derived index or length in IOHIDFamily or AppleSPU\*.**
The 23E254 caps-table OOB read therefore persists into 27.0.1 unchanged.

---

## 5. Candidates (ranked) and verdict

1. **HID caps-table fixed-index OOB read — `23E254` IOHIDFamily
   `0xfffffff009ca0004` / `0xfffffff009ca0258`.** Exact read
   `0x9ca0074 ldr w8,[x11]` (and `0x9ca02c8`), `x11 = caps_base + index*0x14 + 8`,
   `index = records[0x30]` with no count check; value copied out by
   `0x9ca0078 stp w8,w9,[x19]`. This is exactly the caps-reader defect the prior
   closure localised to 27.0.1; this pass pins it on the **target** `23E254` and
   confirms 24A446 (flat t8140) does not fix it
   (`findings/wave2_hid_caps_leak_2026-12-04.md`, readers `0xa0e4eec`/
   `0xa0e5150`). An OOB **read** (disclosure-shaped), not a
   write, and not proven uid-501-reachable (descriptor delivery gated).
2. **No OOB-write candidate.** The `setReport`/`setElementValue`/property
   selectors of the shared IOHIDFamily tables and the two AppleSPU tables contain
   no caller-args-derived indexed store.
3. **No added bound around a caller-derived index or length** in the two kexts
   between `23E254` and `24A446` (writer-shape lens, §4a). The broader guard
   census (§4b) does list candidate added branches, but they are mispairs and
   internal loop/counter bounds, not caller-derived bounds.

**Standing verdict unchanged:** this pass adds a target-side, exact-instruction
OOB-read candidate (caps table, §3) and a clean bound delta (§4), but yields no
kernel read channel and no write. The objective (a kernel read **or** write
primitive) is not met by this surface.

---

## 6. Tooling and reproduction

```
# tables / selectors
~/pwnenv/bin/python lab/kc/uc23_dispatch_refs.py
~/pwnenv/bin/python lab/kc/uc23_table.py 0xfffffff00811a1c0   # +T2/T3/SPU tables
~/pwnenv/bin/python lab/kc/uc23_copyscan.py --table 0xfffffff00811a1c0
# caps reader family, both builds (both flat t8140)
~/pwnenv/bin/python lab/kc/iohid_caps_enum_v2.py lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
~/pwnenv/bin/python lab/kc/iohid_caps_enum_v2.py lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
# guard-census lens 23E254 -> 24A446 (both flat t8140; refuses a cross-device A/B)
~/pwnenv/bin/python lab/kc/kext_delta_scan.py \
  --a lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  --b lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 \
  --expect t8140 --kext com.apple.iokit.IOHIDFamily   # + AppleSPU/SpUSphere/SpURose/AOPTouchKext/AppleProxDriver/AppleM68Buttons
# indexed-store writer lens 23E254 -> 24A446 (both flat t8140)
python3 -c "import sys;sys.path.insert(0,'lab/kc');import kext_idxstore_delta as T; \
T.A_PATH='lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5'; \
T.B_PATH='lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'; \
T.main(['--kext','IOHIDFamily','--txt','root16e/findings/data/idxstore_delta_IOHIDFamily_23E254_24A446.txt'])"
```

Artifacts: `root16e/findings/data/idxstore_delta_{IOHIDFamily,AppleSPU,AppleSPUSphere,AppleSPURose,AOPTouchKext,AppleProxDriver,AppleM68Buttons}_23E254_24A446.{json,txt}`
and `root16e/findings/data/guarddiff_{IOHIDFamily,AppleSPU,AppleSPUSphere,AppleSPURose,AOPTouchKext,AppleProxDriver,AppleM68Buttons}_23E254_24A446.json`.

