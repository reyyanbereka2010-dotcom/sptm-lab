/**
 * [INPUT]: flat target kernelcache `lab/kc/23E254/23E254__iPhone17,5/
 *          kernelcache.release.iPhone17,5` (build 23E254, iOS 26.4.1,
 *          iPhone17,5 / t8140 / arm64e, 72 564 736 bytes, base
 *          `0xfffffff007004000`); `lab/kc/kext_func_diff.py:_regions` /
 *          `kext_sections` / `get_section`; `lab/kc/method_table.py`; capstone
 *          arm64 (`MD.detail=True` for adrp/add provenance); the uid-501 device
 *          open census `root16e/findings/data/dev_svcscan_all.txt`; the prior
 *          passes `results/iogpufamily_dispatch_0x18_2026-11-15.md`,
 *          `root16e/findings/app_openable_uc_copy_audit_2026-12-03.md`,
 *          `root16e/findings/iosurface_iogpu_agx_null_mtx_panic_2026-12-03.md`.
 * [OUTPUT]: the IOGPUFamily / AGXG17P / IOSurface external-method surface on
 *           23E254: per-client dispatch tables (VA, stride, entry count), the
 *           full selector inventory with declared scalar/struct sizes, the
 *           status of the `+0xf2cc` / `+0x1e288` functions (internal teardown,
 *           not entry points), the caller-derived length/index bound each of
 *           the seven unbounded-struct selectors applies, the uid-501 vs
 *           privileged-daemon reachability per class, and the result of the
 *           "user handle + kernel pointer write destination" search.
 * [POS]: host-side static enumeration of the GPU/accelerator user-client input
 *        surface. Complements `app_openable_uc_copy_audit_2026-12-03.md`
 *        (which did NOT enumerate IOGPUFamily: it uses classic dispatch, not
 *        the 2022 dispatcher) and corrects the selector count for 23E254's GPU
 *        table where it differs from the 24A446 baseline. Static only; no
 *        device command was run.
 */

# IOGPUFamily / IOAccelerator user-client external-method surface — `23E254` (iPhone17,5)

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Flat Mach-O, base `0xfffffff007004000`, mapping
`VA = base + file_offset`. Every address is **[O]bserved** in the named build
(static VA, KASLR-slide-relative at runtime) unless tagged `[I]` (inference) or
`[D]` (needs device). Host-only static disassembly with capstone. No device
interaction; no trigger was sent. Comparison builds named where a delta matters:
26.5 / `23F77`, 26.6.1 / `23G83`, 27.0.1 / `24A446`.


================================================================================
## 0. Bottom line
================================================================================

1. There is **no `com.apple.iokit.IOAcceleratorFamily2`** kext on 23E254, and
   **no `IOAcceleratorFamily2` / `IOAccelerator` class string**. The GPU
   user-client surface is delivered by `com.apple.iokit.IOGPUFamily`
   (`IOGPUDeviceUserClient`, `IOGPUMemoryInfoUserClient`) plus
   `com.apple.AGXG17P` (`AGXDeviceUserClient`) and `com.apple.iokit.IOSurface`.
2. `IOGPUDeviceUserClient` dispatch is a **classic `IOExternalMethodDispatch`
   array, stride `0x18`**, at `0xfffffff0080fe040`, **56 live selectors
   (`0..55`)**. A near-duplicate 56-entry block follows it. The 24A446 note that
   the block is *byte-identical* does **not** hold on 23E254: ten handlers in
   the second block are replaced by the unsupported stub `0xfffffff009c11bfc`.
3. The `+0xf2cc` (`0xfffffff009c1868c`) and `+0x1e288` (`0xfffffff009c2767c`)
   functions are **internal teardown code**, reached only by direct `b`/`bl`
   from other IOGPUFamily functions — **no dispatch-table entry points at them**
   (verified: zero of the 56/112 table handler words equal either VA). They are
   not reachable as selectors.
4. All seven unbounded-struct selectors (`6, 8, 22, 25, 45, 52, 53`) are
   length-checked in the handler; `22` is a bare `kIOReturnUnsupported` stub.
   No selector feeds a caller-controlled length *and* a caller-chosen kernel
   destination.
5. **No selector mixes a user-supplied handle with a kernel pointer write
   destination.** Every handler write lands on the dispatcher-provided
   `scalarOutput` (`args+0x48`) or `structureOutput` (`args+0x58`), whose lengths
   are declared in the table and enforced by the caller (and by the 2022
   dispatcher for the IOSurface clients). Search result: **none `[O]`**.

================================================================================
## 1. Kext / section topology on 23E254 `[O]`
================================================================================

| kext | `__text` | notable `__const` / other |
| --- | --- | --- |
| `com.apple.iokit.IOGPUFamily` | `0xfffffff009c09420..0xfffffff009c48dd4` (size `0x3f9b4`) | big `__const` `0xfffffff0080fcc70..0xfffffff008103bf0` (size `0x6f80`); `__cstring` `0xfffffff00786d278..0xfffffff00787309f`; `__kalloc_type` `0xfffffff008103bf0..0xfffffff008104db0`; `__data` `0xfffffff00b422810..0xfffffff00b422c70` |
| `com.apple.AGXG17P` | `0xfffffff008282d70..0xfffffff008357d94` (size `0xd5024`) | `__const` `0xfffffff00710d840..0xfffffff0071114f4`; `__const` `0xfffffff007d4a550..0xfffffff007d59810`; `__cstring` `0xfffffff0071124f3..0xfffffff007124628`; `__kalloc_type` `0xfffffff007d59810..0xfffffff007d5bd90` |
| `com.apple.iokit.IOSurface` | `0xfffffff009eddfa0..0xfffffff009f0ce94` | `__const` incl. `0xfffffff0081824b8` and `0xfffffff008182e18` (dispatch) |

Class strings present `[O]`:
* IOGPUFamily `__cstring`: `IOGPUDeviceUserClient`, `IOGPUMemoryInfoUserClient`,
  and 23 handler assert strings (`IOGPUDeviceUserClient::s_new_command_queue`,
  `s_delete_command_queue`, `s_new_resource`, `s_async_signal_mtlLateEvalevent`,
  `s_query_mtlLateEvalevent`, `s_submit_command_buffers`, `t_signal_shared_event`,
  `t_wait_shared_event`, `t_signal_mtl_event`, `t_wait_mtl_event`, …).
* AGXG17P `__cstring`: `AGXDeviceUserClient`.
* Absent `[O]`: `IOAcceleratorFamily2`, `IOAccelerator` class, `IOAcceleratorClient`.

================================================================================
## 2. `IOGPUDeviceUserClient` — dispatch table `[O]`
================================================================================

* Table VA `0xfffffff0080fe040` (IOGPUFamily big `__const`, file `0x10fa040`).
* Stride `0x18` = `IOExternalMethodDispatch` `{ fn*(8), u32 checkScalarInputCount,
  u32 checkStructureInputSize, u32 checkScalarOutputCount,
  u32 checkStructureOutputSize }`.
* **56 live entries (`0..55`)**; range `0xfffffff0080fe040..0xfffffff0080feac0`.
* `0xffffffff` = `kIOUCVariableStructureSize` (unbounded; dispatcher applies no
  length check — see `app_openable_uc_copy_audit_2026-12-03.md` §1).
* No in-image `adrp+add` or pointer word references this VA (cross-kext chained
  bind is zero on disk) — SHAPE-ONLY is expected and is **not** a negative.

Selector inventory (`fn` is the static VA; `fn-tva` is the offset in IOGPUFamily
`__text`; `i`=structInputSize, `o`=structOutputSize):

```
sel  fn-tva   sIn  i         sOut  o          | sel  fn-tva   sIn  i         sOut  o
 0   0x0666c   0   0x0        0   0x40        | 28   0x074cc   0   0x0        2   0x0
 1   0x0677c   0   0x0        0   0x40        | 29   0x07500   1   0x0        0   0x0
 2   0x067ac   0   0x0        0   0x218       | 30   0x07538   2   0x0        0   0x0
 3   0x0687c   0   0x0        0   0x8         | 31   0x07604   1   0x0        2   0x0
 4   0x068ac   0   0x0        0   0x20        | 32   0x076d8   2   0x0        0   0x0
 5   0x06984   0   0x0        0   0x10        | 33   0x07714   2   0x0        0   0x0
 6   0x069e4   0   0xffffffff 0   0x10        | 34   0x07750   1   0x0        1   0x0
 7   0x06ce4   1   0x0        0   0x0         | 35   0x077b4   2   0x0        0   0x0
 8   0x06d74   0   0xffffffff 0   0xffffffff  | 36   0x077cc   3   0x0        1   0x0
 9   0x06ef8   1   0x0        0   0x0         | 37   0x07864   1   0x0        0   0x0
10   0x06f0c   2   0x0        0   0x0         | 38   0x07878   0   0x18       0   0x0
11   0x06f24   2   0x0        1   0x0         | 39   0x07888   0   0x18       1   0x0
12   0x06f44   2   0x0        0   0x10        | 40   0x078d4   1   0x0        2   0x0
13   0x06f6c   1   0x0        0   0x0         | 41   0x07a04   1   0x0        0   0x0
14   0x06f80   2   0x0        0   0x10        | 42   0x07a2c   2   0x0        2   0x0
15   0x06fa0   1   0x0        0   0x0         | 43   0x07c0c   1   0x0        0   0x0
16   0x06fb4   0   0x0        0   0x8         | 44   0x07c8c   2   0x0        0   0x0
17   0x06fc4   0   0x0        0   0x4         | 45   0x07dd8   1   0xffffffff 0   0x0
18   0x06fd4   1   0x0        0   0x0         | 46   0x08040   1   0x0        2   0x0
19   0x06fe8   1   0x0        0   0x18        | 47   0x080f8   2   0x0        0   0x0
20   0x07000   1   0x0        0   0x0         | 48   0x081b0   2   0x0        0   0x0
21   0x07014   0   0x0        0   0x30        | 49   0x08268   1   0x0        0   0x0
22   0x07024   0   0x0        0   0xffffffff  | 50   0x0830c   1   0x0        0   0x0
23   0x07034   0   0x0        1   0x0         | 51   0x083ac   3   0x0        0   0x0
24   0x07044   2   0x0        0   0x0         | 52   0x08468   2   0xffffffff 0   0x0
25   0x070fc   4   0xffffffff 1   0x0         | 53   0x085f4   2   0xffffffff 0   0x0
26   0x07388   1   0xc        1   0x0         | 54   0x08780   2   0x0        1   0x0
27   0x0742c   1   0x4        0   0x0         | 55   0x087d0   0   0x0        0   0x0
```

Selector `0` handler `0xfffffff009c0fa8c`; selector `55` handler
`0xfffffff009c11bf0`. The nearest `kIOReturnUnsupported` stub `0xfffffff009c11bfc`
(`mov w0,#0x2e2; movk w0,#0xe000,lsl#16; ret`) sits after entry 55 and is used
in the duplicate block.

**Duplicate block `[O]`.** Entries `56..111` form a second 56-entry array
(entry `56+k` mirrors selector `k`). On 23E254 it is **not** byte-identical to
`0..55`: second-block entries mirroring selectors `0..20`, `22..26`, `35`, `55`
are real, while those mirroring selectors `21`, `27..34`, `36..54` carry the
stub `0xfffffff009c11bfc` (i.e. table indices `77`, `83..90`, `92..110`).
**Device-relevant count is the live 56** (24A446 device measurement: selectors
`>= 56` return `kIOReturnUnsupported`).

================================================================================
## 3. Second client table (candidate `IOGPUMemoryInfoUserClient`) `[O]`
================================================================================

* Table VA `0xfffffff0080feac8` (immediately after the 56-entry block), stride
  `0x18`, **27 entries**.
* All declared sizes are `0`; handlers `[O]`:
  `0..13`: `0x9c11c0c, 0x9c11d14, 0x9c11d20, 0x9c11d2c, 0x9c11d88, 0x9c11e40,
  0x9c11efc, 0x9c11f90, 0x9c12070, 0x9c120a4, 0x9c12160, 0x9c12228,
  0x9c122e4, 0x9c123ac`; entries `14..17` repeat `0x9c11c0c..0x9c11d2c`;
  `18..21` are the stub `0x9c12450`; `22..26` are `0x9c12070, 0x9c120a4,
  0x9c12160, 0x9c12228, 0x9c122e4`.
* Correlated with the `IOGPUMemoryInfoUserClient` class string and its
  `gather_memory_data(uint32_t, uint32_t*, uint32_t*, void*)` symbol. **`[I]`**
  (class→table mapping is by symbol/count adjacency; not device-confirmed).

`__kalloc_type` views in IOGPUFamily `[O]` include `site.IOGPUDeviceUserClient`
and `site.struct IOGPUDeviceUserClientPrivate` (each with a `0x20` type view and
an associated signature string). Sizes here are kalloc-type class metadata, not
the user-client method argument sizes; the method struct sizes are the table's
`structInputSize`/`structOutputSize` values in §2.

================================================================================
## 4. `+0xf2cc` and `+0x1e288` — internal teardown, not entry points `[O]`
================================================================================

**`+0x1e288` = `0xfffffff009c2767c`** (`fn 0x9c2767c..0x9c27764`, 232 B). Device
user-client stop/teardown:
* `ldr x9,[x0,#0x1a8]; ldr w8,[x9,#0x238]` — reads a per-client flag word.
* `tbz w8,#6` → `ldr x0,[x9,#0x150]; bl 0xfffffff009c190f4` (which tail-branches
  into `+0xf2cc`).
* `tbz w8,#7` → `bl 0xfffffff00a6ddc44` (a lock/`IOLockTry`-style helper),
  `bl 0xfffffff00a6ddd88` (unlock/free helper), `bl 0xfffffff009c13a1c`.
* Tail-dispatches a virtual at `[obj+0x20]` vtable `+0xf8` with zeroed args
  (`braa x16, #0xa28c`) — the final release.

**`+0xf2cc` = `0xfffffff009c1868c`** (`fn 0x9c1868c..0x9c187b0`, 292 B). List
destructor:
* `ldr x0,[x0,#0x20]; bl 0xfffffff00a6dd258` — lock acquire on `this+0x20`.
* Iterates the list at `this+0x28` (`count` at `this+0x38`), unlinks each entry,
  calls `0xfffffff009f05d74` on `entry+0x40` (IOSurface-side release), then
  `bl 0xfffffff00ad8070c` to free the entry (`kfree`-class).
* `bl 0xfffffff00a6ddd88` on exit (`b 0xa6ddd88`).

**Reachability of these two functions `[O]`** (manual `B`/`BL` immediate decode
of the full IOGPUFamily `__text`, 5145 branch sites):
* `+0xf2cc` (`0x9c1868c`): exactly **1** inbound edge — `b` at
  `0xfffffff009c19128`, inside `0x9c190f4`.
* `0x9c190f4`: **2** inbound edges — `bl` at `0xfffffff009c276a4` (inside
  `+0x1e288`) and `bl` at `0xfffffff009c27a34` (inside `fn 0x9c27a10`).
* `+0x1e288` (`0x9c2767c`): **7** inbound edges —
  `b 0x9c18674` (fn `0x9c185bc`), `b 0x9c188bc` (fn `0x9c187b0`),
  `b 0x9c190e0` (fn `0x9c190d4`), `b 0x9c190f0` (fn `0x9c190e4`),
  `bl 0x9c289c0` (fn `0x9c289a8`), `b 0x9c29d48` (fn `0x9c29c58`),
  `b 0x9c3ac04` (fn `0x9c3abfc`).
* **None** of those enclosing functions is a dispatch-table handler
  (checked against the 57 unique handler VAs of the 56-entry table): the whole
  subgraph is internal `stop`/`free`/teardown plumbing. `+0xf2cc`/`+0x1e288`
  are entered from the object lifecycle, not from `IOConnectCallMethod`.

================================================================================
## 5. The seven unbounded-struct selectors — caller-derived bound `[O]`
================================================================================

`checkStructureInputSize`/`checkStructureOutputSize == 0xffffffff` means the
framework does not bound the buffer; the handler must. Each was disassembled in
full (entry → next `pacibsp`):

* **sel 6 — `0xfffffff009c0fe04`** (`sIn=0, structIn=unbounded, structOut=0x10`).
  Reads the input size/pointer (`args+0x38`, `args+0x30`), compares device
  config words (`[dev+0x248]`, `[dev+0x244]`, `[dev+0x278]`), and `panic()`s
  (`0xfffffff00ad5e850`) on any mismatch; the only write is `stp x8,x9,[args+0x58]`
  (structureOutput, 16 B).
* **sel 8 — `0xfffffff009c10194`** (`structIn=unbounded, structOut=unbounded`).
  Optional input descriptor at `args+0x40` (OSObject, retain/release via vtable);
  length gate `cmp x3,#0x58; ccmp x23,#0,#4,hs; b.eq` → reaches the copy
  `bl 0xfffffff009c129a8` only when the descriptor length `x3 >= 0x58` and the
  output pointer `x23` (from `args+0x58`) is non-null; the copy fills the
  output buffer.
* **sel 22 — `0xfffffff009c10444`**: `mov w0,#0x2c7; movk w0,#0xe000,lsl#16;
  ret` → **`kIOReturnUnsupported`**. Declared unbounded sizes are moot.
* **sel 25 — `0xfffffff009c1051c`** (`sIn=4`). Requires `argumentCount == 4`
  (`ldr w8,[args+0x28]; cmp w8,#4`); reads input descriptor `[args+0x20]` → two
  u64 `{w,h}`; `umulh` overflow check; requires `structInSize == w*h` **exactly**
  (`mul x9,w,h; cmp x0,x9; b.ne fail`). Result u32 written to `[args+0x48]`
  (scalarOutput) after `bl 0xfffffff009c3c540`.
* **sel 45 — `0xfffffff009c111f8`** (`sIn=1`). Requires
  `(structInSize - 8) % 0x18 == 0` (`subs x9,x0,#8` + multiply-shift modulo),
  i.e. a fixed 8-byte header followed by 0x18-byte records; then compares a u32
  read from the input to a per-object u32. No length-fed store.
* **sel 52 — `0xfffffff009c11888`** (`sIn=2`). Reads `[args+0x20]` → two u32
  `{idx,w21}`; requires `structInSize >= w21*4` (`cmp x0,x21,lsl#2; b.lo fail`);
  `bl 0xfffffff009c2eca0(dev, idx, in, w21)`.
* **sel 53 — `0xfffffff009c11a14`** (`sIn=2`). Same shape; requires
  `structInSize >= w21*8`; `bl 0xfffffff009c2eda4(dev, idx, in, w21)`.

Helper `0xfffffff009c2eca0` (and its sibling `0x9c2eda4`) additionally bound the
count: `cmp x21,#0x80,lsl#12; b.hi` (reject `count > 0x80000`), require
`[lookup_obj+0x10] == 3` (object type), then `lsl x24,x21,#3` and copy. **All
seven are hardened** — no unbounded length reaches a memory access. This matches
the 24A446 result (`results/iogpufamily_dispatch_0x18_2026-11-15.md` §3).

================================================================================
## 6. Reachability — uid 501 vs privileged daemon `[O]` / `[I]`
================================================================================

Source: `root16e/findings/data/dev_svcscan_all.txt` (device uid-501 open census,
1157 nodes / 308 classes, 18 OPENABLE).

| class | type(s) openable from uid 501 | section surface reached |
| --- | --- | --- |
| `AGXAcceleratorG17P` | `1` | type-1 vends `IOGPUDeviceUserClient` → the 56-selector table `0xfffffff0080fe040` `[I]` |
| `IOSurfaceRoot` | `0` | `IOSurfaceRootUserClient` → 2022 tables `0xfffffff0081824b8` / `0xfffffff008182e18` |
| `AppleCLCD2` | `0..7` | display; not IOGPU |
| `AppleJPEGDriver`, `AppleM2ScalerCSCDriver`, `AppleKeyStore`, HID/SPU/ANE classes | `0..7` | out of scope for this wave |

* `AGXAcceleratorG17P` is an `IOGPUDevice` subclass; its standard type-1 user
  client is `IOGPUDeviceUserClient` **`[I]`** — consistent with the 24A446
  *device* measurement on `AGXAcceleratorG14P` (`iogpufamily_dispatch_0x18`
  §3). Net: the 56-selector IOGPU table is app-reachable from uid 501.
* `AGXG17P` defines `AGXDeviceUserClient` `[O]` but has **no** stride-`0x18` or
  stride-`0x28` dispatch table anywhere in its `__const`/`__data` (exhaustive
  scan, relaxed size filter: 0 tables). So `AGXG17P` contributes **no separate
  external-method surface**; the openable type-1 path is the IOGPUDeviceUserClient
  table above `[I]`.
* `IOSurfaceRoot` type 0 is openable `[O]`; its surface is the 2022-dispatched
  `IOSurfaceRootUserClient` (two 60-entry tables, `csel` on `[uc+0x127]&1`; the
  "flag=1" variant replaces many handlers with the unsupported stub
  `0xfffffff009effab8`). Variable-size selectors and their handlers are
  catalogued in `app_openable_uc_copy_audit_2026-12-03.md` §3 — VAR-IN:
  `0,9,10,11,19,24,26,46,47,48,50,54`; VAR-OUT: `10,26,30,49,51`. That pass
  read them and found the variable input consumed through a descriptor, not fed
  to an unbounded copy.
* Privileged-daemon-only: the remaining IOGPUFamily classes
  (`IOGPUMemoryInfoUserClient`, the second-table owners) are not in the OPENABLE
  census; they are reached by privileged GPU daemons (`AGXG17P` server process).
  No entitlement string was observed gating the IOGPUDeviceUserClient table on
  23E254 (classic dispatch carries no entitlement field).

================================================================================
## 7. "User handle + kernel pointer write destination" search — NONE `[O]`
================================================================================

Question: does any selector accept a **user-supplied handle** and use it to pick
a **kernel pointer write destination**?

* Dispatcher ABI (classic and 2022): the only writable destinations handed to a
  handler are `scalarOutput` (`args+0x48`) and `structureOutput` (`args+0x58`),
  both kernel-owned buffers sized by the table's declared fields and validated by
  the framework before the handler runs. Handlers do not receive a
  user-provided destination pointer.
* Audit of every IOGPUDeviceUserClient handler (`0..55`) for a store to an
  address derived from a user scalar/index: the writes are either (a) to
  `args+0x48` / `args+0x58`, (b) to fields of an object obtained by a
  **bounds-checked** index lookup (`0xfffffff009c2ea38` / `0x9c2cd48` /
  `0x9c13a1c` family, all reject bad indices with `kIOReturnBadArgument`), or
  (c) `panic()` on invariant violation (sel 6/25). None dereferences a
  user-supplied pointer as a store base.
* IOSurface: the variable-input handlers consume the buffer through a kernel
  descriptor (`args+0x40` OSObject) or an exact-size product (`app_openable_uc_copy_audit_2026-12-03.md`
  §4); no caller-chosen destination.
* `+0xf2cc` / `+0x1e288` (§4) are unreachable from any selector, so their writes
  (list unlink + `kfree` of `this`-owned nodes) are not a user-reachable
  destination either.

**Result: no such selector on 23E254 `[O]`.** The surface is a fixed-selector,
framework-sized I/O surface with index lookups that fail closed.

================================================================================
## 8. Reproduce
================================================================================

```
cd <repo>
KC=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5

# selector inventory (IOGPUDeviceUserClient, 56 live)
python3 lab/kc/method_table.py "$KC" IOGPUFamily --style classic --min-entries 3

# IOSurfaceRootUserClient (2022)
python3 lab/kc/method_table.py "$KC" IOSurface --style 2022 --min-entries 3

# raw decode of the GPU table (56 + duplicate block) and the 27-entry table:
#   table VA 0xfffffff0080fe040, stride 0x18,  foff(va)=va-0xfffffff007004000,
#   dec(fo)=0xfffffff007004000+(u64@fo & 0xffffffff)
```

All method offsets in §2 use IOGPUFamily `__text` base `0xfffffff009c09420`.

**Open inputs (needs device `[D]`):** (1) device confirmation that
`AGXAcceleratorG17P` type 1 yields `IOGPUDeviceUserClient` on 23E254 (inferred
here from the 24A446 G14P measurement); (2) the class→table binding for the
27-entry table (§3, `[I]`). No other unresolved item; the `+0xf2cc`/`+0x1e288`
teardown graph, the 56/112 table split, and the unbounded-selector bounds are
all read directly from the named build.

