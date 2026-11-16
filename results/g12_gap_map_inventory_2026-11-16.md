# G12 gap-map inventory — the 8 uncovered census selector maps, decoded [O, static]

Objective part 2 (static surface prep). Host-only; no device. Advances the
coverage half of `docs/GREY_AREAS.md` §G12 (6/14 covered, 8/14 gaps) by fully
decoding the 8 gap maps — entry format, per-selector handler inventory, and
handler class — so the on-device sweep has a target list. **Openability stays
device-gated** (`svcscan all 30`); nothing here claims a surface is reachable.

Image: `kernel-24A446.decompressed` (iOS 27.0.1, flat, base
`0xfffffff007004000`); names from the 24A446 `.plus.json` map. Map bases/strides
from `results/device_surface_matrix_2026-11-15/matrix.json`.

## 1. Entry format [O]

Every gap map is an array of 0x30-byte (stride-`0x30`) or 0x18-byte
(stride-`0x18`) records. In **all eight**, the handler is a chained fixup at
`entry + 8`:

```
handler_VA = base + (qword[entry+8] & 0xffffffff)
```

The `high32` is the fixup auth diversity (values `0x8060705d`, `0x8020705d`,
`0x8030705d` — the leading nibble tracks the fixup kind/auth). This **corrects**
the earlier assumption that the handler was at `entry + 0` (entry+0 is always 0
in these maps). Verified on every entry of every map below; each resolved target
carries a `bti c` prologue and (per `funcstarts.decode`) is a **true function
start**.

## 2. Two handler families [O]

The resolved handlers are one of two shapes:

* **Direct method body** — `bti c; pacibsp; stp …` (a real C++ method with a
  frame). E.g. `AppleActuatorDeviceUserClient::setHostClickControlRequested`.
* **Authenticated vtable-dispatch adapter** ("thunk") — an ~11-insn
  `bti c`-prefixed trampoline that re-dispatches on the receiver object's vtable:

  ```
  bti   c
  ldr   x16, [x0]              ; x16 = receiver vptr
  mov   x17, x0
  movk  x17, #0xcda1, lsl #48  ; obj-level PAC diversity
  autda x16, x17               ; authenticate vptr
  mov   x17, #<slot>
  add   x16, x16, x17          ; x16 = vptr + slot
  ldr   x8,  [x16]             ; x8 = [vptr+slot]  (the real method ptr)
  mov   x1/x2/x3/x5, x16
  mov   x16, x8 ; mov x17, x1
  movk  x17, #<disc>, lsl #48  ; per-slot PAC discriminator
  braa  x16, x17               ; authenticate + tail-branch
  ```

  So for these entries the **real selector handler is the vtable slot
  `[receiver + slot]`** of the driver object the UserClient is bound to; the map
  only stores the adapter. The adapter is class-specific via the `#0xcda1`
  object diversity and slot-specific via `<disc>`.

Summary across the 8 maps:

| map | kext | stride | n | method bodies | adapters |
|---|---|---|---:|---:|---:|
| AppleActuatorDriver | `AppleActuatorDriver` | 0x30 | 10 | 9 (+1 trivial) | 0 |
| AppleMultitouchDriver | `AppleMultitouchDriver` | 0x30 | 12 | 10 (+2 trivial) | 0 |
| AppleSMC | `AppleSMC` | 0x30 | 3 | 2 | 1 |
| FairPlayIOKit | `FairPlayIOKit` | 0x30 | 21 | 7 | 14 |
| IOAudio2Family | `IOAudio2Family` | 0x30 | 16 | 2 | 14 |
| IOAudio2Family/trap | `IOAudio2Family` | 0x18 | 2 | 2 | 0 |
| IOStreamFamily | `IOStreamFamily` | 0x30 | 8 | 0 | 8 |
| IOStreamFamily/trap | `IOStreamFamily` | 0x18 | 2 | 0 | 2 |

("trivial" = a `bti c; ret`-sized body, e.g. `setSendsLogs`, which the
family classifier flags as not-`pacibsp`.)

## 3. Per-map handler inventory [O]

### AppleActuatorDriver — map `0x7d0cf48`, stride `0x30`, 10 selectors
Direct methods on `AppleActuatorDeviceUserClient`:

| sel | handler | name |
|---:|---|---|
| 0 | `0x8592114` | `setHostClickControlRequested(EPv)` |
| 1 | `0x8592298` | `getReport(MTDeviceReportStruct*,MTDeviceReportStruct*,unsigned long long,unsigned long long*)` |
| 2 | `0x8592404` | `setReport(...)` |
| 3 | `0x8592570` | `setSendsLogs(EPv)` (trivial) |
| 4 | `0x85925d4` | `issueDriverRequest(MTDriverRequestStruct*,MTDriverRequestResultStruct*,unsigned long long,unsigned long long*)` |
| 5 | `0x8592864` | `changeHostClickControl(EPv)` |
| 6 | `0x859299c` | `setWaveform(MTActuatorSetWaveformStruct*,MTActuatorSetWaveformStruct*,unsigned long long,unsigned long long*)` |
| 7 | `0x8592b08` | `reservedMethod()` |
| 8 | `0x8592b08` | `reservedMethod()` |
| 9 | `0x8592b84` | `recacheProperties()` |

### AppleMultitouchDriver — map `0x7e885c0`, stride `0x30`, 12 selectors
Direct methods on `AppleMultitouchDeviceUserClient`:

| sel | handler | name |
|---:|---|---|
| 0 | `0x8f149d8` | `setSendsFrames(EPv)` |
| 1 | `0x8f14c8c` | `getReport(...)` |
| 2 | `0x8f14df8` | `setReport(...)` |
| 3 | `0x8f14f64` | `setSendsLogs(EPv)` (trivial) |
| 4 | `0x8f14fc8` | `issueDriverRequest(...)` |
| 5 | `0x8f15e84` | `postRelativeMouseEvent(int,int,unsigned int)` (trivial) |
| 6 | `0x8f15e94` | `postScrollWheelEvent(int,int,int)` |
| 7 | `0x8f15ea4` | `postKeyboardEvent(unsigned int,unsigned int)` |
| 8 | `0x8f15eb4` | `setMapClicks(EPv)` |
| 9 | `0x8f15ec4` | `recacheProperties()` |
| 10 | `0x8f15f1c` | `postMomentumScrollWheelEvent(int,int,int)` |
| 11 | `0x8f15f2c` | `injectFrame(int)` |

### AppleSMC — map `0x7ee64a8`, stride `0x30`, 3 selectors

| sel | handler | kind | slot | name (nearest sym) |
|---:|---|---|---:|---|
| 0 | `0x91f8a18` | adapter | `0x5d0` | `AppleSMCClient::getTargetAndMethodForIndex+0x124` |
| 1 | `0x91f8a4c` | method | — | `…getTargetAndMethodForIndex+0x158` |
| 2 | `0x91f8a80` | method | — | `…getTargetAndMethodForIndex+0x18c` |

### FairPlayIOKit — map `0x7f79a50`, stride `0x30`, 21 selectors

| sel | handler | kind | slot |
|---:|---|---|---:|
| 0 | `0x9527f80` | adapter | `0x5d0` |
| 1 | `0x9527fb4` | adapter | `0x5d8` |
| 2 | `0x9527fe8` | adapter | `0x5e0` |
| 3 | `0x952801c` | adapter | `0x5e8` |
| 4 | `0x9529240` | method | — (`FairPlayIOKit::Kp0289aEmoqcAa(...)`) |
| 5 | `0x95292a8` | method | — (`…UserClient::ucRunVersioned`) |
| 6 | `0x9529364` | method | — (`ucRunVersioned+0xbc`) |
| 7 | `0x95293b8` | method | — (`ucRunVersioned+0x110`) |
| 8 | `0x9528050` | adapter | `0x618` |
| 9 | `0x9528084` | adapter | `0x620` |
| 10 | `0x95280b8` | adapter | `0x628` |
| 11 | `0x95280ec` | adapter | `0x630` |
| 12 | `0x9528120` | adapter | `0x638` |
| 13 | `0x9528154` | adapter | `0x640` |
| 14 | `0x9528188` | adapter | `0x5f0` |
| 15 | `0x95281bc` | adapter | `0x600` |
| 16 | `0x95281f0` | adapter | `0x608` |
| 17 | `0x9528224` | adapter | `0x5f8` |
| 18 | `0x9528258` | method | — (`getTargetAndMethodForIndex+0x330`) |
| 19 | `0x952828c` | method | — (`…UserClient::ucSendFPMessage`) |
| 20 | `0x952ec14` | method | — (symbol-gap: `_kernelUnmapOOLFile+0x548`) |

### IOAudio2Family — map `0x7fd72b0`, stride `0x30`, 16 selectors

| sel | handler | kind | slot |
|---:|---|---|---:|
| 0 | `0x98cfd1c` | adapter | `0x548` |
| 1 | `0x98cfd50` | adapter | `0x550` |
| 2 | `0x98cfd84` | adapter | `0x5b8` |
| 3 | `0x98cfdb8` | adapter | `0x5d8` |
| 4 | `0x98cfdec` | adapter | `0x5e0` |
| 5 | `0x98cfe20` | adapter | `0x5e8` |
| 6 | `0x98cfe54` | adapter | `0x5f0` |
| 7 | `0x98cfe88` | adapter | `0x5f8` |
| 8 | `0x98cfebc` | adapter | `0x5c0` |
| 9 | `0x98cfef0` | adapter | `0x5c8` |
| 10 | `0x98cff24` | adapter | `0x558` |
| 11 | `0x98cff58` | adapter | `0x560` |
| 12 | `0x98cff8c` | adapter | `0x600` |
| 13 | `0x98cffc0` | adapter | `0x578` |
| 14 | `0x98cfff4` | method | — (`IOAudio2Device::IOAudio2Device+0x310`) |
| 15 | `0x98d0028` | method | — (same, `+0x344`) |

### IOAudio2Family/trap — map `0x7fd7580`, stride `0x18`, 2 selectors

| sel | handler | kind |
|---:|---|---|
| 0 | `0x98d0028` | method (`IOAudio2Device` region) |
| 1 | `0x98d0104` | method |

### IOStreamFamily — map `0x8074630`, stride `0x30`, 8 selectors
All adapters on `IOStreamUserClient`:

| sel | handler | slot |
|---:|---|---:|
| 0 | `0x9c3a780` | `0x5d0` |
| 1 | `0x9c3a0a0` | `0x5d8` |
| 2 | `0x9c3a7b4` | `0x5e0` |
| 3 | `0x9c3a7e8` | `0x5e8` |
| 4 | `0x9c3a81c` | `0x5f0` |
| 5 | `0x9c3a850` | `0x5f8` |
| 6 | `0x9c3a884` | `0x600` |
| 7 | `0x9c3a8b8` | `0x608` |

### IOStreamFamily/trap — map `0x80747b0`, stride `0x18`, 2 selectors
Both adapters (`IOStreamUserClient::getTargetAndTrapForIndex`):

| sel | handler | slot |
|---:|---|---:|
| 0 | `0x9c3a92c` | `0x610` |
| 1 | `0x9c3a960` | `0x618` |

## 4. Declared dispatch parameters — raw [I]

Each stride-`0x30` entry carries three more qword fields after the handler
(`entry+0x18`, `+0x20`, `+0x28`); stride-`0x18` entries carry fewer. Observed
values (0, small counts, or sizes like `0x208`/`0x20`):

| map | entry0 (+0x18/+0x20/+0x28) | entry1 |
|---|---|---|
| AppleActuatorDriver | `0 / 1 / 0` | `3 / 0x208 / 0x208` |
| AppleSMC | `0 / 0 / 0` | `0 / 0 / 0` |
| FairPlayIOKit | `3 / 0 / 4` | `3 / 0x20 / 0x20` |
| IOAudio2Family | `0 / 0 / 0` | `0 / 0 / 0` |
| IOStreamFamily | `3 / 4 / 0` | `3 / 0 / 0` |

These look like the classic per-selector **scalar in/out counts + structure
in/out sizes** (`IOExternalMethodDispatch`-family checks), but this table's
layout differs from the 0x18-byte SDK struct (handler is at `+8`, not `+0`), so
the exact field→meaning mapping is **[I]** and is deliberately **not** named
here. Naming requires the matching SDK header / KDK for 24A446 (none on disk).
Handlers are [O]; the parameter-field semantics are left unresolved rather than
guessed.

## 5. Grade and consequence

| Claim | Label |
|---|---|
| Handler field is the chained fixup at `entry+8`; targets are function starts | [O] |
| All 8 gap maps decoded (74 selectors: 10+12+3+21+16+2+8+2) | [O] |
| Handler class: 32 direct method bodies, 39 authenticated vtable adapters, 3 trivial `bti`-only bodies | [O] |
| Adapter target = `[receiver + slot]` on the bound driver object | [O] |
| Declared parameter-field semantics | [I] (needs SDK header) |
| On-device **openability** of each surface | **device-gated** — not claimed |

The G12 coverage gap is now fully **characterized statically**: for every gap
selector, the sweep target is known — either a named `*UserClient` method (call
it directly / by name in the device log) or an adapter whose effect must be read
back as `[driver_vptr + slot]`. Coverage itself (6/14 → 14/14) still needs the
device: `svcscan all 30` plus the generic sweep, per
`results/device_test_plan_2026-11-15.md` §4. No surface is asserted reachable.

**Residual caveats.** (a) The census map bases/strides are taken as given from
`matrix.json`; this pass did not re-derive them, and AppleSMC's 3-selector table
is small for that client — worth re-confirming on device. (b) Symbol names for
the AppleSMC/FairPlay/IOAudio/IOStream adapters are nearest-preceding artifacts
(they are separate `bti`-prologue function starts, spaced evenly inside the
`getTargetAndMethodForIndex*` region); the **class** is right, the exact method
name is not resolvable without the map's local symbols. (c) Adapter slots are
reported as raw offsets; the target method at each slot was not resolved (that
is a further static step, or a device-time read).

Artifacts: `results/device_surface_matrix_2026-11-15/matrix.json` (bases/strides),
`/tmp/g12_gap_maps.json` (raw decode dump), `lab/kc/device_surface_matrix.py`.

Standing verdict unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`,
uid 501.
