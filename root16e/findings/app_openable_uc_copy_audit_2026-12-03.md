/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254,
 *          iPhone17,5 / t8140 / arm64e); `lab/kext_callers.py:kext_regions`;
 *          capstone arm64; the openable-user-client census
 *          `findings/data/dev_svcscan_all.txt`; the JPEG model finding
 *          `findings/applejpegdriver_selector_audit_2026-12-03.md`.
 * [OUTPUT]: the 2022 external-method dispatcher ABI; a dispatch-table
 *           inventory (VA, entry count, owning kext) for the app-openable
 *           user clients; the variable-structure-size selector map; the
 *           copy/store audit result per resolved handler (bounded vs NONE);
 *           and the list of clients whose dispatch was not located.
 * [POS]: host-side static audit of app-openable user-client input→memory
 *        copies on 23E254. Same bug class as the AppleJPEGDriver selector-5/7
 *        unbounded `memmove`. Cross-kext; takes table VAs and the shared
 *        dispatcher/memmove helper as its anchors. Does not touch the device.
 */

# App-openable user-client input→memory copy audit — `23E254` (iPhone17,5)

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Flat Mach-O, 72 564 736 bytes.
Method: host-only static disassembly (capstone, `MD.skipdata = True`).
No device interaction; no trigger was sent. Every address below is a static VA
in the flat kernelcache (KASLR-slide-relative at runtime); file offsets are
given where useful. All addresses are **[O]bserved** in the named build unless
tagged otherwise.

Goal: find a caller-controlled length or index feeding a kernel memory access
(`memmove`/`memcpy`/stride store) with **no bound**, inside an IOKit user client
that a sandboxed app (uid 501) can **OPEN** on the target — the exact class of
the already-confirmed AppleJPEGDriver selector-5/7 `memmove`.

Reference instance (not re-audited here): AppleJPEGDriver sel-5/sel-7,
`memmove(dst, src=in+0x84, len=in[0x7c])`, table `0xfffffff007efd530`
(`findings/applejpegdriver_selector_audit_2026-12-03.md`).

---

## 1. The shared 2022 dispatcher and its ABI `[O]`

All per-client tables that the target clients use are `IOExternalMethodDispatch2022`
arrays, dispatched through one shared dispatcher function.

Dispatcher VA: **`0xfffffff00ae2e2c0`** (`kernel/__text+0x7d52c0`).

44 call sites tail-call or branch to it; the ones owned by app-openable kexts:

| caller VA | kext | kind |
| --- | --- | --- |
| `0xfffffff008a75f2c` | `AppleH16ANEInterface` | `bl` |
| `0xfffffff008a76100` | `AppleH16ANEInterface` | `bl` |
| `0xfffffff008d3f320` | `AppleJPEGDriver` | `b` |
| `0xfffffff00928ccfc` | `AppleSPU` | `b` |
| `0xfffffff009291698` | `AppleSPU` | `b` |
| `0xfffffff009c927e4` | `IOHIDFamily` | `b` |
| `0xfffffff009cb04c8` / `0xfffffff009cb04e4` | `IOHIDFamily` | `b` |
| `0xfffffff009ce757c` | `IOHIDFamily` | `b` |
| `0xfffffff009d00ca8` / `0xfffffff009d01df8` | `IOHIDFamily` | `b` |
| `0xfffffff009f03b74` | `IOSurface` | `b` |
| `0xfffffff008c9b238` | `AppleHapticsSupportLEAP` | `b` |
| `0xfffffff0093114d4` | `AppleSmartIO2` | `b` |
| `0xfffffff00931b994` | `AppleStockholmControl` | `b` |

Calling convention recovered from the ANE site `0xfffffff008a75f14`
(`[O]`):

```
ldr  x5, [x0, #0xd8]        ; x5 = target object (self->fProvider?)
adrp x3, <table>; add x3, ... #0xc58   ; x3 = dispatch table
mov  w4, #0x11              ; x4 = entry count (17)
mov  x6, #0                 ; x6 = 0
bl   0xfffffff00ae2e2c0     ; dispatcher(x1=selector, x2=IOExternalMethodArguments*,
                            ;            x3=table, x4=count, x5=self, x6=?)
```

Inside the dispatcher `[O]`:

```
mov  w8, w1                 ; w8 = selector
cmp  x4, x8 ; b.ls reject   ; selector MUST be < count
add  x8, x8, x8, lsl #2 ; lsl x8, #3   ; selector * 0x28
add  x20, x3, x8            ; x20 = &table[selector]
ldr  w8,  [x20, #8]         ; +0x08 checkScalarInputCount  vs args[0x28]
ldr  w19, [x20, #0xc]       ; +0x0c checkStructureInputSize (vs input descriptor)
ldr  w8,  [x20, #0x10]      ; +0x10 checkScalarOutputCount vs args[0x50]
ldr  w19, [x20, #0x14]      ; +0x14 checkStructureOutputSize
ldrb w8,  [x20, #0x18]      ; +0x18 async flag
ldr  x19, [x20, #0x20]      ; +0x20 entitlement / delegate pointer (chained)
ldr  x16, [x20]             ; +0x00 HANDLER thunk pointer (chained)
braa x16, #0xbcad           ; tail-call handler(x0=self, x1=x6, x2=args)
```

Entry shape (stride **0x28**): `+0x00` handler thunk (PAC `bcad`); `+0x08`
scalar-in; `+0x0c` structure-in; `+0x10` scalar-out; `+0x14` structure-out;
`+0x18` async byte; `+0x20` entitlement/delegate.

**Key bound semantics** `[O]`: when `+0x0c` (structure-in) equals `0xffffffff`
(`kIOUCVariableStructureSize`) the dispatcher performs **no** size check — the
handler receives a raw user buffer of arbitrary length. This is the JPEG-class
precondition. `+0x0c`/`+0x14` are the only size gate the dispatcher applies;
the handler is otherwise trusted.

Each `+0x00` value is a per-selector **thunk** (not the handler body), e.g. the
JPEG sel-5 thunk `0xfffffff008d3f214`:
```
ldr x0, [x0, #0xe0]     ; cmd = self->fDelegate
ldr x8, [x2, #0x58]     ; size
ldr x1, [x2, #0x30]     ; structIn pointer
mov x2, x8
b   <handler body>      ; -> 0xfffffff008d3671c
```
So the real handler receives `x0 = cmd/delegate`, `x1 = structureInput pointer`,
`x2 = structureInputSize`, `x3..x5 = scalar inputs`.

The canonical **memmove** helper on this build is `0xfffffff00a658af0`
(`kernel/__hib_text+0xaf0`), confirmed by prologue
`sub x3,x0,x1; cmp x3,x2` (overlap check) followed by the `cmp x2,#0x40` block
copy `[O]`. It is the single copy primitive with this exact prologue in the
image (one match image-wide). Signature: `x0=dst, x1=src, x2=len`.

---

## 2. Dispatch-table inventory (app-openable clients) `[O]`

Each table was found by locating the `externalMethod` override that branches to
the shared dispatcher and recovering the `adrp/add` table pointer in the same
basic block (tool: `lab/kc/uc23_dispatch_refs.py`). Openable surface from
`findings/data/dev_svcscan_all.txt` (uid-501 open census).

| openable class(es) | kext | dispatch site | table VA | entries | dispatched count |
| --- | --- | --- | --- | --- | --- |
| `H11ANEIn` | `AppleH16ANEInterface` | `0x8a75f2c` | `0xfffffff007e88c58` | 26 | `0x11` (17) |
| `H1xANELoadBalancer` | `AppleH16ANEInterface` | `0x8a76100` | `0xfffffff007e88f00` | 9 | `0x9` (9) |
| `AppleJPEGDriver` (re-audited ref) | `AppleJPEGDriver` | `0x8d3f320` | `0xfffffff007efd530` | 10 | `0xa` (10) |
| `IOSurfaceRoot` | `IOSurface` | `0x9f03b74` | `0xfffffff0081824b8` / `0xfffffff008182e18` | 64 / 60 | `0x3c` (60) |
| `IOSurfaceRoot` (alt select) | `IOSurface` | `0x9f03b74` | `csel(x8,x10, [x0+0x127]&1)` | — | — |
| `AppleSPUHIDDriver` / `AppleSPUVD6287` | `AppleSPU` | `0x928ccfc` | `0xfffffff007fc1a98` | 4 | — |
| `AppleSPUHIDDriver` (alt) | `AppleSPU` | `0x9291698` | `0xfffffff007fc4ae8` | 3 | — |
| `IOHIDEventDriver` | `IOHIDFamily` | `0x9c927e4` | multiple (see §3) | 3/5/6 | `0x13` (19) |
| `AHSTemperatureReporter` | `AppleHapticsSupportLEAP` | `0x8c9b238` | `0xfffffff007edc7a0` | 2 | — |

Note: the `AppleHapticsSupportLEAP` table (AHSTemperatureReporter) gates both
selectors on `com.apple.ahs.poweruserclientaccess` `[O]` — not granted to
ordinary apps, so it is recorded but **not** app-openable in practice.

`IOHIDFamily` owns five dispatch2022 tables (five user-client classes):
`0xfffffff00811ac20` (0 entries — pointer only), `0xfffffff00811a1c0` (3),
`0xfffffff008124fb0` (5), `0xfffffff008126650` (6), `0xfffffff00788bc70` (0).

---

## 3. Variable-structure-size selectors (JPEG-class precondition) `[O]`

Selectors whose `checkStructureInputSize` (`+0x0c`) or
`checkStructureOutputSize` (`+0x14`) is `0xffffffff` — i.e. the dispatcher does
**not** bound the buffer length. These are the only selectors where the
"caller-controlled length" precondition even exists.

### `IOSurfaceRoot` (openable, `IOSurface` table `0xfffffff0081824b8`, 60 dispatch)
`VAR-IN`: sel 0, 9, 10, 11, 19, 24, 26, 46, 47, 48, 50, 54, 60
`VAR-OUT`: sel 10, 26, 30, 49, 51
Handlers: sel0/sel60 `0xfffffff009efe3d8`; sel9 `0xfffffff009efe670`;
sel10 `0xfffffff009efe784`; sel11 `0xfffffff009efe964`;
sel19 `0xfffffff009efeb88`; sel24 `0xfffffff009efed38`;
sel26 `0xfffffff009efee8c`; sel30 `0xfffffff009eff0a0`;
sel46 `0xfffffff009eff3f8`; sel47 `0xfffffff009eff52c`;
sel48 `0xfffffff009eff640`; sel49 `0xfffffff009eff754`;
sel50 `0xfffffff009eff7fc`; sel51 `0xfffffff009eff830`;
sel54 `0xfffffff009eff8a0`.
(The alt table `0xfffffff008182e18` aliases the same handler VAs.)

### `AppleSPUHIDDriver` (`AppleSPU`)
`0xfffffff007fc1a98`: sel0 VAR-IN (handler `0xfffffff0092b674c`),
sel1 VAR-OUT, sel2 VAR-IN+VAR-OUT.
`0xfffffff007fc4ae8`: sel0 VAR-OUT, sel2 VAR-OUT.

### `IOHIDEventDriver` (`IOHIDFamily`)
`0xfffffff00811a1c0`: sel0 VAR-IN, sel2 VAR-IN+VAR-OUT.
`0xfffffff008124fb0`: sel2 VAR-IN+VAR-OUT, sel4 VAR-IN+VAR-OUT.
`0xfffffff008126650`: sel0 VAR-IN, sel2 VAR-IN (async), sel3 VAR-IN.

### `H11ANEIn` / `H1xANELoadBalancer` (`AppleH16ANEInterface`)
No variable-size selector. All inputs are **fixed** sizes:
`0x68, 0x948, 0x20, 0x38, 0x10, 0x18, 0x28, 0xc20, 0x820`. The dispatcher
therefore bounds every ANE structure-in; no unbounded input buffer reaches an
ANE handler.

---

## 4. Copy / store audit result `[O]`

Method: for every selector handler of the tables in §2, disassemble the whole
function extent (entry → next `pacibsp` prologue), follow same-kext
unconditional tail branches (`b`) up to depth 2, and record:
(a) every `bl` to the canonical `memmove` `0xfffffff00a658af0`; and
(b) every `bl` to a candidate helper classified strictly as a copy (loop,
no `mrs`, no `adrp`, no nested `bl`) — logged once for verification; and
(c) every register-indexed store (`str/strb/stp/stur`, `[base, index]`) whose
index register's provenance is a direct load from the external-method args.

Findings:

- **(a) Canonical `memmove` calls:** exactly **one** across all resolved
  handlers —
  `AppleSmartIO2` sel3, `0xfffffff009311634`,
  `memmove(dst=x0, src=this[0xd8][0x1848], len=0x988)` — a **fixed** length
  (`mov w2, #0x988` at `0xfffffff009311630`), equal to the table's
  `structOut=0x988`. **Bounded.**
- **(b) Candidate copy helpers:** all flagged `bl` targets resolved, on
  inspection, to **PAC-authenticated internal accessors**, not raw copies —
  e.g. `0xfffffff009eec234` (`strb w1,[x16,#0x6e]` after `autda x16,#0xa39b`),
  `0xfffffff009ef1e04` (`str x3,[x16,#0x10]`), `0xfffffff009ef01e4`
  (`str x3,[x16,#0x10]` gated `cmp x1,#4; b.hi`). **Bounded / not copies.**
- **(c) Register-indexed stores with args-derived index:** **none** in any
  resolved handler. All observed indexed stores used a `this`-derived index.

Result: **no unbounded caller-controlled length or index reaches a kernel
memory access in any resolved app-openable handler.** The AppleJPEGDriver
selector-5/7 `memmove` does **not** recur in the ANE, IOSurface, SPU, IOHID,
SmartIO2 or StockholmControl tables.

Inline copy loops were also checked: across the variable-size handlers of
`IOSurfaceRoot`, `IOHIDEventDriver` and `AppleSPUHIDDriver`, the only handler
containing a `strb`+loop shape is `IOHIDEventDriver` sel0 → `0xfffffff009d01e0c`,
and its sole byte store is a flag write `strb w8,[x23,#0x16c]` (no length-fed
copy loop). `[O]`

Two spot-verifications behind this result:

1. `IOSurfaceRoot` sel0 (`createSurface`, handler `0xfffffff009efe3d8`), the
   openable entry, consumes its variable input through an input *descriptor*
   (`args[0x40]`), not a raw pointer: the descriptor method is called with
   `w1 = 0x1000` (a 4096-byte cap) at `0xfffffff009efe460`, and the actual
   copy/serialize is delegated to `0xfffffff009f00344`, which first rejects
   (`cmp w8, #0x4000; b.lo`) and parses via descriptor methods — no
   `len = args[0x58]` memcpy. `[O]`
2. `AppleSmartIO2` sel3 memmove length is the literal `0x988` (§4a). `[O]`

Coverage limit (stated, not inferred): the audit follows unconditional `b`
tails within the same kext only; a handler that reaches the memmove through a
nested `bl` to a copy helper in *kernel* text (outside the owning kext) would be
missed by the tail-follow. The canonical memmove is called directly where used
in this image (as in JPEG sel-5), so the risk of a fully hidden length-fed
memmove is low but not formally zero.

---

## 5. Clients whose dispatch was NOT located `[O] / [I]`

These openable classes have **no** dispatch2022 table and **no** classic
`IOExternalMethodDispatch` (stride `0x18`) array in their kext. They dispatch
through a custom `externalMethod`/`getTargetAndMethodForIndex` switch that was
not resolved in this pass. No copy claim is made for them.

| openable class | kext | evidence |
| --- | --- | --- |
| `AppleKeyStore` (`types=[0-7]`) | `com.apple.driver.AppleSEPKeyStore` | user-client class string `AppleKeyStoreUserClient` `[O]`; ~40 entitlement strings incl. `com.apple.keystore.class.d.allow` `[O]`; no 2022 table, no stride-0x18 table (`method_table.py` = 0; shape scan = 0) `[O]`. Device-tested (prior pass) to accept 32–8192-byte struct inputs on sel 0/1/16 — **highest prior**; handler body not located. |
| `AppleCLCD2` (`types=[0-7]`) | `com.apple.driver.AppleMobileDispH17P-DCP` | class string present `[O]`; no 2022/classic table located `[O]`. (Prior 24A446 note: DCP loads its table pointer from a global.) |
| `AppleM68Buttons` (`types=[2]`) | `com.apple.driver.AppleM68Buttons` | class string present `[O]`; no table located `[O]`. |
| `AppleProxHIDEventDriver` (`types=[2]`) | `com.apple.driver.AppleProxDriver` | class string present `[O]`; no table located `[O]`. |
| `AOPTouchHIDDriver` (`types=[2]`) | `com.apple.driver.AOPTouchKext` | class string present `[O]`; no table located `[O]`. |

Classic tables that *were* found in the sensor/other openable kexts are
**scalar-only** (no structure input), so they cannot feed a variable-length copy:

- `AppleEmbeddedTempSensor` (`AppleARMPMUPowerSensor` / `AppleARMPMUTempSensor`):
  table `0xfffffff007e53de0`, 6 entries, `stIn=0`/`stOut=0` on all `[O]`.
- `IONVMeFamily` (`AppleEmbeddedNVMeTemperatureSensor`): tables
  `0xfffffff00813df90` (3), `0xfffffff008142a28` (9), `0xfffffff008142b18` (7);
  `stIn=0` on every entry; two tables have a fixed `stOut=0x118` `[O]`.

`AppleEmbeddedNVMeTemperatureSensor` and `AppleARMPMUPowerSensor` here refer to
the temperature-reported classes; the storage/sensor data path is not part of
the openable user-client copy surface.

---

## 6. Ranked candidates (for the next pass)

1. **`AppleKeyStore` (`AppleSEPKeyStore`) — unresolved, highest prior.**
   Device-confirmed variable-size struct inputs (32–8192 B) on sel 0/1/16 and an
   app-open client. The audit's remaining actionable target. Next: locate
   `AppleKeyStoreUserClient::externalMethod` by xref to the class-metadata /
   the entitlement strings, or by the `kalloc` sites fed by
   `args->structureInput`, and check the ipc.c/msg.c decode path for a
   length-fed copy.
2. **`IOSurfaceRoot` VAR-IN selectors — resolved, bounded by construction.**
   sel0 verified bounded (descriptor + 0x1000 cap); the remaining VAR-IN
   handlers (9,10,11,19,24,26,46,47,48,50,54) were scanned and showed no
   canonical memmove call and no args-derived indexed store. Keep as a
   documented, low-priority surface: re-check the sub-handlers reached via
   nested `bl` (out of tail-follow scope) if a new signal appears.
3. **`IOHIDFamily` VAR-IN selectors — resolved, no copy.**
   Same result as (2); `IOHIDEventDriver` sel0/2/3/4 are the openable entries.
4. **`AppleCLCD2` (DCP), `AppleM68Buttons`, `ProxDriver`, `AOPTouch` —
   unresolved.** No table. Next: symbol/string-anchored location of their
   `externalMethod` overrides; they are lower prior than AppleKeyStore (no
   prior variable-size observation).
5. **`AppleSPUHIDDriver` VAR-IN selectors — resolved, no copy.** `stIn` is
   variable but no length-fed memory access found.

**Standing verdict:** the same bug class as the AppleJPEGDriver selector-5/7
unbounded `memmove` was **not** found in any resolved app-openable user client
on `23E254`. The one direct `memmove` call is fixed-length. The unresolved
custom-dispatch clients (led by `AppleKeyStore`) are the only remaining surface
of this class.

---

## 7. Tooling and reproduction

- `lab/kc/uc23_dispatch_refs.py` — finds dispatch2022 tables via the shared
  dispatcher's callers and their `adrp/add`.
- `lab/kc/uc23_table.py` — decodes a dispatch2022 table (stride `0x28`,
  fields/entitlement) and the per-selector handlers.
- `lab/kc/uc23_copyscan.py` — handler extractor + `memmove`/copy-helper/
  indexed-store scanner (`func_extent`, same-kext tail follow, provenance).
- `lab/kc/uc23_recon.py` — per-kext section map + pointer-run heuristic.
- `lab/kc/method_table.py` — classic (stride `0x18`) table decoder.
- Shared dispatcher `0xfffffff00ae2e2c0`; canonical memmove `0xfffffff00a658af0`.
- Chained-fixup decode on this image: `target_va = 0xfffffff007004000 +
  (word & 0xFFFFFFFF)` (low 32 bits = file offset).

