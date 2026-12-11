<!--
[INPUT]: kernelcaches A=24A446 (27.0.1) and B=24B119 (27.2) in lab/kc/, the
        recovered IOExternalMethod dispatch tables of the 21 app-openable
        kexts, the MiPhone USB helper (com.sptm-lab.SPBYHelper2), and prior
        sweeps (input_base_deref, openable_audit, openable_idxstore,
        scaler_uaf_reachability).
[OUTPUT]: per-class dispatch-table recovery, a ranked shortlist of
          user-size/index->copy candidates with the guard seen on A vs B, the
          live device observations, and a verdict per entry.
[POS]: the "openable user-client external-method handler" surface audit for
       24A446, continuing docs/VULN_SCAN_24A446_IOUSERCLIENTS.md after the
       F1-F4 closures.
-->

# Openable IOKit user-client external-method audit — 24A446 (27.0.1) vs 24B119 (27.2)

Device: MiPhone, iPhone14,6 / A15 / t8110, iOS 27.0.1 build `24A446`, helper
`com.sptm-lab.SPBYHelper2`, uid 501. No reboot, no reinstall, open/call/close
only. Host: 2026-11-25.

Targets: the 21 services proved openable from uid 501 by
`results/svcscan_openable_24A446.txt`.

A = `lab/kc/kernel-24A446.decompressed` (27.0.1).  B = `lab/kc/kernel-24B119.decompressed` (27.2).
Both are chained-fixup Mach-O filesets; `lab/kc/dis_va.py` maps static VAs in each.

---

## 1. Dispatch-table recovery (deliverable field 1)

Tooling note. `kctriage.py` / `method_table.py` only decode stride `0x18`
(`IOExternalMethodDispatch`) and `0x28` (`IOExternalMethodDispatch2022`). Nine
of the 21 backing kexts use the **legacy `IOExternalMethod`** layout with stride
`0x30` (`{IOService* object; IOMethod func(fn@+0x8); IOOptionBits flags@+0x18;
IOByteCount count0=structureInputSize@+0x20; count1=structureOutputSize@+0x28}`,
matching `xnu-12377.121.6/iokit/IOKit/IOUserClient.h:77`). A spacing-based
scanner over chained-fixup pointer runs (strides `0x18/0x28/0x30`, fn at `+0`
or `+0x8`) reproduces the two tables prior work already knew — the AppleJPEG
2022 table at `0x7e2f7f8` (10 sel) and the AppleM2ScalerCSC legacy table at
`0x7e42e70` (12 sel) — exactly, and recovers the rest.

Recovered tables (A; selector→handler + declared struct sizes). `stS`/`stO` =
structureInput/OutputSize (`0xffffffff` = `kIOUCVariableStructureSize`).

| service (kext) | table VA | stride | sel | notable stS/stO |
|---|---|---|---|---|
| **AppleJPEGDriver** | `0x7e2f7f8` | 0x28 | 10 | sel1/3 stS=stO=0x58; sel4/5 =0x1000; **sel6/7 stS=stO=0xda0 async=1** |
| **AppleM2ScalerCSCDriver** | `0x7e42e70` | 0x30 | 12 | sel1 stS=0x1b0; sel6 stS=0xfa8; sel0/sel11 var |
| **AGXAcceleratorG14P** (AGXG14P) | `0x7c98850` | 0x30 | 7 | max stS=0x48, stO=0x1c8 |
| | `0x7c98a00` | 0x30 | 5 | small |
| **H1xANELoadBalancer** (AppleH11ANEInterface) | `0x7dcf878` | 0x28 | 11 | stS ≤ 0x88 |
| | `0x7dcfaf8` | 0x28 | 11 | **sel2 stS=0xc50 stO=0x40 async=1**; sel4=0xc20; sel5/6=0x828 |
| | `0x7dd3910` | 0x30 | 13 | legacy |
| | `0x7dd61e0` | 0x28 | 4 | — |
| **IOSurfaceRoot** (IOSurface) | `0x8077620` | 0x28 | 60 (scanner over-read to 120) | sel2 stS=0xc stO=0xc68; sel0/60 var→0xc68; sel27 stS=0xa0 |
| | `0x80788e8` | 0x18 | 26 | 8-byte stub array (false-positive stride) |
| **IOHIDEventDriver / AppleUserHIDEventService** (IOHIDFamily) | `0x80141e0`,`0x8015d00`,`0x8016788`,`0x8020af0`,`0x8022190` | 0x28/0x30 | 3..18 | several `0xffffffff` variable |
| **AppleSPU\*** (AppleSPU) | 9 tables `0x7ef6a50..0x7f089b0` | 0x18/0x28 | 3..12 | many `0xffffffff` variable |
| **AppleICA60** (AppleTemperatureSensor) | — | — | — | **no table found** |
| **AppleKeyStore** (AppleSEPKeyStore) | — | — | — | **no table found** (data is a dense function-pointer region; no `umull` dispatch) |
| **AppleCLCD2** (AppleMobileDispH14P-DCP) | *(ptr in global `0x7e7e288`)* | 0x30 | — | dispatch at `0x8eaf458` loads the table via `adrp;ldr [x9,#0x288]`; table is a list of object ptrs, not a Dispatch struct |
| **AHSTemperatureReporter** (AppleHapticsSupportLEAP) | `0x7e0ea48` | 0x28 | 4 | scalar-only |
| **AppleARMPMU{P,T}empSensor** (AppleEmbeddedTempSensor) | `0x7d9e350` | 0x18 | 6 | scalar-only |
| **AppleEmbeddedNVMeTemperatureSensor** (IONVMeFamily) | `0x803be40`,`0x8041108` | 0x18 | 3/18 | stO up to 0x118 |
| **AppleM68Buttons** | — | — | — | **no table found** |
| **AppleMesaShim** (AppleBiometricSensor) | — | — | — | **no table found** |
| **AppleProxHIDEventDriver** (AppleProxDriver) | — | — | — | **no table found** |
| **AppleSMC** | `0x7ee3098`,`0x7ee64a8` | 0x18/0x30 | 7/3 | scalar-only |
| **AppleSmartIO2** | `0x7f19e58` | 0x28 | 4 | **sel3 stO=0x988** |
| **AppleStockholmControl** | `0x7f1c670` | 0x28 | 14 | stS=stO=0 |

Six classes (AppleICA60, AppleKeyStore, AppleCLCD2, AppleM68Buttons,
AppleMesaShim, AppleProxHIDEventDriver) expose **no `IOExternalMethod(Dispatch)`
table** by either stride; they either override `externalMethod` with a switch or
use a non-Dispatch table (DCP loads its table pointer from a global). Those rows
are `cannot-determine` in the shortlist, not negatives.

---

## 2. Ranking: how much user-controlled length/index flows into a copy

The `IOExternalMethod` layer is a **size gate**: for a fixed declared
size it rejects any other `structureInputSize` with `0xe00002c2`
(`IOUserClient.cpp` `inputCount != method->count0`), so only two surface classes
exist:

* **variable-size selectors** (`stS/stO = 0xffffffff`) — the handler is handed
  whatever size the caller chose and must bound it at use; and
* **internal** lengths/indices read from a *fixed*-size input struct.

Ranked by exposed user-sizable surface:

1. **AppleKeyStore** — device-confirmed to accept arbitrary struct input sizes
   (32 … 8192) on sel 0/1/16 → variable-size dispatch. Highest priority; handler
   not statically located (see §5).
2. **AppleSPU\*** and **IOHIDEventDriver/AppleUserHIDEventService** — many
   `0xffffffff` variable selectors (the `openable_audit_0x18.json` "variable-size
   SIN/SOUT store" hits at `0x9a6db4c`/`0x928aee4` come from these).
3. **IOSurfaceRoot** — variable selectors sel0/9/10/11/19/24/26/46/47 and
   0xc68-byte struct outputs.
4. **H1xANELoadBalancer** — 0xc50/0xc20/0x828 fixed-size inputs, async sel2.
5. **AppleJPEGDriver** — 0x1000/0xda0 fixed-size inputs (JPEG bitstream surface).
6. **AGXAcceleratorG14P, AppleCLCD2, AppleSmartIO2 (stO=0x988), IONVMeFamily**
   — fixed-size, small (AGX ≤0x48) or single large output.

---

## 3. Handler analysis on A (with guards)

### 3.1 IOSurfaceRoot sel2 — closed by an exact size gate
`sel2 → 0x9c5f3c4` (trampoline) → `0x9c61d04`:

```
0x9c61d04  bti c ; pacibsp ; ...
0x9c61d40  cbz  x2, out          ; args non-null
0x9c61d44  cbz  x1, out          ; structureInput non-null
0x9c61d48  cmp  w3, #0xc         ; structureInputSize MUST be exactly 12
0x9c61d4c  b.ne out
0x9c61d50  ldr  w8, [x4]         ; x4 = &args->structureOutputSize
0x9c61d54  cmp  w8, #0xc68       ; structureOutputSize MUST be exactly 0xc68
0x9c61d58  b.ne out
```

Both sizes are exact-gated before any copy. **No user size reaches a copy
unbound.** Verdict: closed (named gate).

### 3.2 AppleJPEGDriver sel1/3, sel4/5 — fixed-size dispatch, handler passes no size
`sel1 → 0x8c7b624`:

```
0x8c7b624  bti c
0x8c7b628  mov  x4, x0
0x8c7b62c  ldr  x0, [x0, #0xe0]     ; delegate (this+0xe0)
0x8c7b630  cbz  x0, 0x8c7b64c       ; unset -> 0xe00002bc
0x8c7b634  ldr  x8, [x2, #0x58]     ; args->structureOutput
0x8c7b638  ldr  x1, [x2, #0x30]     ; args->structureInput
0x8c7b63c  ldr  x3, [x4, #0xf0]
0x8c7b640  ldr  x5, [x4, #0x100]
0x8c7b644  mov  x2, x8
0x8c7b648  b    #0x8c710b0          ; real command processor
```

The handler passes the input/output **pointers** but **not** `structureInputSize`
`[x2,#0x38]`; the size is fixed by dispatch (0x58 resp. 0x1000). The command
processor `0x8c710b0` copies fixed fields from a 0x58-byte struct
(`ldr q0,[x19,#0x30]; str q0,[x21,#0x10]`, `ldr x8,[x19,#0x40]; str x8,[x21,#0x20]`,
a 64-bit field at input+0x40 relocated into the command object at +0x20) — no
user length. The 0x1000 (sel4/5) and 0xda0 (sel6/7) inputs carry the JPEG frame
itself; the parser surface behind them was **not** traced this pass.

### 3.3 H1xANELoadBalancer sel2 (0xc50, async) — logging + bounded index
`0x8a04638`: entry checks a debug bit, then builds an IOLog record; a selector
sub-index is bounded `ldr w8,[x8]; cmp w8,#3; b.hi …; lsl x8,x8,#3; add x10,x9,w8,sxtw`
(a ≤3-entry table, `cmp #3` guard). The 0xc50 fixed-size struct is copied fieldwise
(no user length). The heavier ANE program path uses a descriptor, not the method
length.

### 3.4 AppleM2ScalerCSCDriver sel10/11 — pre-existing (closed)
Unchanged from `results/scaler_uaf_reachability_2026-11-25.md`; the only handler
with a real A→B structural change (§4).

---

## 4. A vs B (27.0.1 → 27.2) — where would a bound be added?

**Dispatch tables: identical.** All 39 recovered tables pair 1:1 A↔B (same
strides, same entry counts) and the declared per-selector `structIn/structOut`
values are byte-identical. **No dispatch-level bound changed between 27.0.1 and
27.2 for any of the 21 classes.**

**Handler bodies: identical except one.** Pairing handlers by
(kext, table, selector) and comparing masked-instruction skeletons
(immediates/branch targets masked, so relink churn does not register), the only
structural change across the recovered openable surface is:

```
AppleM2ScalerCSCDriver tbl0 sel10: A 0x8d035ec (41i) vs B 0x8d3a180 (40i)
AppleM2ScalerCSCDriver tbl0 sel11: A 0x8d03690 (31i) vs B 0x8d3a220 (26i)
```

This is the CVE-2026-43655 lifecycle/layout change already analysed (B relocates
the scheduler `+0x138`→`+0x140` and adds the `closed-state` byte), and its async
transport is refused for app callers (`0xe00002c7`). Every other handler —
JPEG, AGX, ANE (all 4 tables), IOSurface, IOHIDFamily, SPU, IONVMe, SMC,
SmartIO2, Stockholm, ALSColor, Haptics, EmbeddedTempSensor — is **structurally
identical** between 27.0.1 and 27.2.

**No 27.2-added bound was found on the recovered app-openable handler surface.**
(Limit: the skeleton mask hides a *changed constant* bound — e.g. a clamp
tightened from `cmp #0x10` to `cmp #0x8` reads as equal; only added/removed
instructions are detected.)

---

## 5. Device observations (real output)

### 5.1 Selector maps

```
probe -methods AppleJPEGDriver   -> open t0=0x0 conn set; s0..s39 all-BadArgument
probe -methods IOSurfaceRoot     -> open t0=0x0; s38 scalar n1 -> 0xe00002bf outCnt=4; rest all-BadArgument
probe -methods AppleKeyStore     -> open t0=0x0; s0,s1,s16 accept scalar n0..8 AND struct 32..1024 -> 0x0(success);
                                    s5,s6,s20,s21,s33,s34,s36-39 -> 0xe00002c1(NotPrivileged);
                                    s8,s19,s32 -> 0xe00002e2; s17,s35 -> 0xe00002f0
```

(`probe -methods` fires `IOConnectCallScalarMethod`/`IOConnectCallStructMethod`
with in-size == out-size == N for N in {32..1024}; "success" means the handler
returned `kIOReturnSuccess`.)

### 5.2 AppleJPEGDriver exact shapes (`probe -mjpeg`)

```
  s0 ()            -> 0x00000000
  s1 (88/88)       -> 0xe00002cc     ; kIOReturnNotAttached (delegate this+0xe0 unset)
  s3 (88/88)       -> 0xe00002cc
  s4 (4096/4096)   -> 0xe00002bc     ; kIOReturnError/NotOpen
  s5 (4096/4096)   -> 0xe00002cc
  s6 (3488/3488)   -> 0xe00002bc
  s7 (3488/3488)   -> 0xe00002cc
  s8 (4/0)         -> 0xe00002bc
  s9 ()            -> 0xe00002bc
```

Handlers are reachable and past BadArgument; the 0xe00002cc/0xe00002bc reflect
the unset delegate, not a size rejection.

### 5.3 AppleKeyStore — arbitrary struct size accepted (headline observation)

```
ioscall 0 sync svc=AppleKeyStore type=0 si=0 st=2048 so=0 sto=2048
  IOServiceOpen kr=0x00000000 conn=0x5ed3
  SYNC  sel 0 -> 0x00000000        # SUCCESS at 2048 bytes
ioscall 0 sync svc=AppleKeyStore type=0 si=0 st=8192 so=0 sto=8192
  SYNC  sel 0 -> 0x00000000        # SUCCESS at 8192 bytes
ioscall 1 sync svc=AppleKeyStore type=0 si=0 st=8192 so=0 sto=8192
  SYNC  sel 1 -> 0x00000000        # SUCCESS at 8192 bytes
```

The AppleKeyStore client declares **variable** structure sizes and returns
success for 32 … 8192 bytes of input on sel 0/1/16. If the handler copies
`structureInputSize` into a fixed buffer this is an OOB write; it did **not**
crash at 8192, so either it allocates by size or the zero-filled op did not reach
the copy. The handler body was **not** located statically (AppleSEPKeyStore
exposes no `umull`-style dispatch and my x1/x2-args scans found no
`externalMethod`-shaped reader inside the first 28-40 instructions of any
function — the dispatch is a switch, or lives behind a helper). Verdict:
**cannot-determine** (highest-value follow-up).

### 5.4 Crash / privilege state

`id` after all device calls: `uid=501(mobile) euid=501(mobile) gid=501(mobile)`,
`(not root — stage C's kernel-write ucred patch has not landed)`. **No crash, no
panic, no privilege transition observed.** (A dedicated `.ips` pull for
SPBYHelper/panic after the AppleKeyStore calls was not performed — see unverified.)

---

## 6. Ranked shortlist and verdicts

| # | class | sel | handler VA (A) | user value | guard in A | guard in B | device | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | AppleKeyStore | 0,1,16 | not located | `structureInputSize` (32–8192 accepted) | variable-size dispatch; bound must be at use (unverified) | not located | `ioscall st=8192 → 0x0` | **cannot-determine** — top follow-up |
| 2 | H1xANELoadBalancer | 2 (tbl `0x7dcfaf8`) | `0x8a04638` | stS=0xc50 (fixed); internal index | fixed-size dispatch; index `cmp w8,#3` | identical | not called | **closed** (fixed size, bounded index) |
| 3 | IOSurfaceRoot | 2 | `0x9c5f3c4`→`0x9c61d04` | `structureInputSize` w3 / structOutSize | `cmp w3,#0xc` + `cmp w8,#0xc68` exact gate | identical | not called | **closed with named gate** |
| 4 | AppleJPEGDriver | 4,5 | `0x8c7b698`→`0x8c72764` | none (fixed 0x1000) | handler passes no size | identical | `s4/s5→0xe00002bc` | **closed** (parser behind 0x1000 not examined) |
| 5 | AppleJPEGDriver | 6,7 | `0x8c7b700` | none (fixed 0xda0, async) | fixed size | identical | not called | **closed** (async; fixed size) |
| 6 | AGXAcceleratorG14P | 0–6 | `0x81ae8dc…` | none (stS≤0x48) | fixed small sizes | identical | prior AGX campaign no crash | **closed** (command path via shared memory, not method args) |
| 7 | AppleM2ScalerCSCDriver | 10,11 | `0x8d035ec`,`0x8d03690` | marker plant + 0x1b0 submit | pre-fix (A) | B relocates +0x138→+0x140, adds closed-state | `sel1→0xe00002c7 async` | **closed** (CVE-2026-43655; async refused) |
| 8 | AppleCLCD2 | — | not recovered | — | table ptr in global `0x7e7e288` | — | not called | **cannot-determine** (table not recovered) |
| 9 | AppleSmartIO2 | 3 | `0x92e4d58` | stO=0x988 (fixed) | fixed-size output | identical (table) | not called | **closed** (fixed-size output) |
| 10 | IONVMeFamily temp sensor | 0,1,17 | `0x9afbdc8…` | stO=0x118 (fixed) | fixed-size output | identical | not called | **closed** (fixed-size output) |

`AppleICA60`, `AppleM68Buttons`, `AppleMesaShim`, `AppleProxHIDEventDriver`
(Mesa/prox/M68 services): **no dispatch table recovered** → `cannot-determine`,
not examined.

---

## 7. Limits / what was not done

* AppleKeyStore handler body not located; the 32–8192 size acceptance is not yet
  shown to reach a fixed buffer.
* AppleCLCD2, AppleICA60, AppleM68Buttons, AppleMesaShim, AppleProxHIDEventDriver
  tables not recovered (no scannable Dispatch table).
* The A/B handler diff compares masked skeletons — an added/removed instruction
  (the "bound added" shape) is detected, but a **changed constant** bound is not.
* Callee bodies beyond the handler entry were compared only at the handler
  level; only the JPEG/IOSurface/ANE sel handlers were diffed manually A↔B.
* No dedicated `.ips` pull after the AppleKeyStore 8192-byte calls (id oracle only).
* The JPEG 0x1000/0xda0 bitstream parser was not traced.
