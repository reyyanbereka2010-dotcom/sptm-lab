# B1 verdict — the `"hid "` descriptor containers: sole constructor, all drivers, and who can reach the caps-table OOB reads

**Closes B1** (the open question pinned in
`unresolved_delta_review_27_0_1_vs_27_2_2026-11-16.md` §B1 and the
reachability footnote of `iohid_caps_siblings_272_repinned_2026-11-16.md`):
who constructs the `"hid "`-magic descriptor objects behind the confirmed
IOHID caps-table OOB reads, who dispatches that construction, and whether the
construction is reachable from this lab's profile (uid 501, no entitlements).
Host-only disassembly of `lab/kc/kernel-24A446.decompressed` (A, 27.0.1) and
`lab/kc/kernel-24B119.decompressed` (B, 27.2); **no device run** (device
disconnected all session). Both KCs base `0xfffffff007004000`.

## Method

`lab/tmp_work/b1_close_a.py`, `b1_close_b.py`, `b1_close_b2.py`,
`b1_close_b3.py`, `b1_close_b4.py` (scratch, gitignored; outputs
`b1_close_*.out` alongside). Three independent evidence classes, all
kernel-wide (every fileset entry, not just IOHIDFamily):

1. **Dispatch census**: byte-scan of every `__TEXT_EXEC.__text` for the
   unsigned-offset LDR encoding `ldr xT,[xN,#0x2b0]` (imm12 = 0x56; the
   pre-index `!` form cannot encode 0x2b0 — imm9 caps at 255 — so the 0xF9
   form is complete), each hit verified in a disassembly window for a
   following `blr`/`blraa` of the loaded register, then attributed to
   kext + function via per-kext `LC_FUNCTION_STARTS` (sorted-set + bisect).
2. **Binding census**: every qword in `__DATA_CONST`/`__DATA`
   (`__got`/`__auth_got`/`__const`/`__data`/`__bss`/`__common`) whose low32
   matches a target VA, classified as chained fixup (high nibble 8..F) or raw
   rebase (high `0x0010`), attributed to the nearest `vtable for` symbol.
3. **Caller census**: kernel-wide `bl`/`b` scans, b-target islands, and
   address-taken `adrp+add(+pacia)` sequences.

Address errata observed earlier this session were used throughout
(`0x99ff210` parse fn, `0x99ffe3c` container-builder with bl site
`0x99ffed4`, gate `0x99f8d40` with entitlement xref site `0x99f8ecc`;
B-side wrapper/funnel `0x9a96b00`/`0x9a96cbc` are B-side VAs).

## F1 — sole constructor and wrapper (recap, now vtable-pinned)

Unchanged from the static audit: exactly **13 `"hid "`-magic sites per
build** (12 CMP + 1 WRITE). Sole writer = `_HIDOpenReportDescriptor`
(A `0x9a16f10`, write site `0x9a16ff8`; B `0x9a53de0`, site `0x9a53ec4`);
its only non-self caller is the EC/DEC wrapper (A `0x9a59bcc`, caps funnel
`0x9a59d88`; B `0x9a96b00`, funnel `0x9a96cbc`). The wrapper is the
**slot +0x78 cell** of the ElementContainer/DescriptorContainer vtables:

| build | EC vtable | DEC vtable | wrapper cell | funnel cell | salt |
|---|---|---|---|---|---|
| A | `0x801b098` | `0x8022d20` | `0x801b110` | `0x8022d98` | `movk x17,#0x9997` |
| B | `0x8028700` | `0x8030388` | `0x8028778` | `0x8030400` | `movk x17,#0x9997` |

Construction is intra-kext: DEC `isa` EC (`DEC` MetaClass::alloc `0x9a47468`
calls EC base-ctor `0x9a1bc94`), the **live** factory is the
DEC-with-parse one `0x9a475a0` (single `bl` site `0x99ffed4`, inside
container-builder `0x99ffe3c`); the EC-with-parse factory `0x9a1c174` and all
four plain-new variants are unreferenced; no fileset outside IOHIDFamily
references the gMetaClasses (`0xaf4c620`/`0xaf4cbc8`) or either alloc.

## F2 — device-side slot #84: 12 classes bind the parse fn

`0x99ff210` = IOHIDDevice-family virtual **slot #84** (methods +0x2a0 =
vtable +0x2b0). Kernel-wide, exactly **12 chained cells** bind vtable slot
+0x2b0 to it:

| kext | vtable | cell |
|---|---|---|
| AppleCSEmbeddedAudio | AppleEmbeddedAudioButtons | `0x7d4e3a0` |
| AppleCSEmbeddedAudio | AppleEmbeddedButtonController | `0x7d4eb80` |
| AppleCSEmbeddedAudio | AppleMikeyReceiver | `0x7d4f388` |
| AppleCSEmbeddedAudio | AppleCSCodecMikey | `0x7d4fc18` |
| AppleCSEmbeddedAudio | AppleCSDS911CodecMikey | `0x7d50550` |
| AppleCSEmbeddedAudio | AppleCSHTDCodecMikey | `0x7d50ea0` |
| AppleMikeyBusAudio | AppleMikeyBusCSMikey | `0x7e76490` |
| IOAccessoryManager | IOAccessoryIDBusHIDDevice | `0x7fb6288` |
| IOAccessoryManager | IOAccessoryHIDDeviceEndpoint | `0x7fcb8a0` |
| IOHIDFamily | IOHIDDevice | `0x8017030` |
| IOHIDFamily | IOHIDUserDevice | `0x8021600` |
| IOMikeyBusFamily | IOMikeyBusHIDDevice | `0x8028ee8` |

No other class in the kernelcache binds this slot to the parse fn, and the
parse fn has **zero `bl` callers** — it is entered exclusively by vtable
dispatch.

## F3 — the dispatchers, split by receiver

Kernel-wide the census verified **77** dispatch sites at vptr offset +0x2b0
(most belong to unrelated hierarchies — `newUserClient`-family overrides in
AppleARMPlatform, AppleFirmwareKit, USB/AV/audio families, etc.). The ones
that matter here:

**Client-side (gates, not parse).**
`IOHIDDevice::newUserClient` (`0x9a03a14`) tail-calls (verified `b` at
`0x9a03c34`) `newUserClientInternal` (`0x9a03c38`, symbolized), which:
allocates a `0x1a0` client (`bl 0x99f7dd0` with `w0=0x1a0` + init helper
`0x99f7de4`), runs `client->slot+0x550(client, task, secID, FourCC
0x00484944 `'HID\0'`, x3)`, `client->slot+0x360(client, device)`, then

```
0x9a03d30  add  x8, x16, #0x2b0
0x9a03d34  ldr  x9, [x16, #0x2b0]      ; client vptr, self-PAC (0xcda1)
0x9a03d38  mov  x0, x21                ; client
0x9a03d3c  mov  x1, x20                ; device
0x9a03d48  blraa x9, x17               ; client->slot84(client, device)
```

That slot on the **client** is the device-access gate — see F5: cell
`0x8016398` = `vtable for IOHIDLibUserClient @ 0x80160e8` slot +0x2b0 →
`0x99f8d40`. So the client-open path dispatches a *gate*, never the parse.

**Device-side (the parse).** Exactly two shapes dispatch slot84 on device
receivers:

- **In-KC, live**: `IOAccessoryManager` ×6 (fns `0x97eee40`, `0x98057d8`
  `IOPortTransportState::registerService`, `0x983018c`, `0x986ff04`
  `IOPort::_createAndStartFeatures_block_invoke`, `0x98a66f4`, `0x98c62a4`)
  and `IOMikeyBusFamily` ×1 (fn `0x9a8e760`, site `0x9a8eb48`). These
  dispatch on their own HID device classes — the accessory/Mikey rows of the
  F2 table, reached through the base-class pointer (one site drives all
  subclasses).
- **Unreferenced wrappers** (see F7): `0x9a06448` (an unnamed IOHIDDevice
  method sitting between `IOHIDDevice::postElementValues` and
  `IOHIDDevice::_HandleReport_Impl`) and `0x9a2a3f8` (unnamed, between
  `IOHIDEventService::dispatchExtendedGameControllerEvent…` and
  `IOHIDEventService::_DispatchKeyboardEvent_Impl`). Both do
  `this->setProperty("HIDDKStart", *( *(0x8025f08) ))` via slot+0xc8 then
  `slot84(this, arg1)` under self-PAC. **They have zero static references in
  this kernelcache** — no chained/raw pointer cell in any section of any
  kext, no `bl`, no `b`/island, no address-taken `adrp+add`.

Consequence: for `IOHIDDevice` and `IOHIDUserDevice` proper, slot84 has **no
in-KC dispatcher**; the only live in-KC parse drivers are the
accessory/Mikey device classes.

## F4 — parse fn body: descriptor origin

`0x99ff210(this, arg1)`, decoded end-to-end:

1. Log entry; **super-dispatch** `*(0x8025ec8)` slot+0x2c0 `(this, arg1)`
   (kernel base implementation of the same virtual — kext slot +0x2b0 ↔
   kernel-global slot +0x2c0, the consistent +0x10 header shift; same
   pattern as DEC init's `*(0x801b110)` and both gates below). `cbz` → fail.
2. `this->slot+0x378(this)` → stored at `[this->0xc8]+0x40` (provider/context
   accessor); `bl 0x9a42490(this, 0)` → `[..]+0x48`.
3. Workloop/event-source setup (PAC'd `0x99ffc28` salt `0x73d8` via
   `0x9a6e5e0`); `copyProperty("RequestTimeout")` (slot+0x118), clamped
   (bounds `0x47868c00` low / `0x0c35` shift-high) → default `0xf4240`.
4. `this->slot+0x540(this, arg1)` → bool check (`tbz` → fail).
5. **`this->slot+0x5a0(this, &out)`** → out = descriptor object (OSData
   family); `out->slot+0xe8(out, 0)`, then `+0x78` (bytes) and `+0x88`
   (length) accessors → `bl 0x9a6e190(bytes, len)` = defensive copy →
   **`this->setProperty("ReportDescriptor", copy)`** (slot+0xc8, salt
   `0xff53`).
6. `bl 0x99ffe3c(this, out)` — container-builder; on success:
   `bl 0x9a000e8(this)` post-build, container ref at `[..]+0x58`, its
   `+0x10/+0xf0/+0xf8/+0x100` stats stored, `slot+0x658(this,1,2)` kick.

Container-builder `0x99ffe3c(this, descriptorOSData)`: retains/validates the
descriptor (slot+0xb0), `bl 0x9a6dc30` → auxiliary object, descriptor
`slot+0xc8(descriptor, 0, aux, len)` marshal, then
`bl 0x9a475a0(aux, len, this)` — the **DEC-with-parse factory** → DEC init
`0x9a6db08` → EC wrapper `0x9a59bcc` (super-dispatch `*(0x801b110)`,
`mov w0,#1; ret` probe first) → `_HIDOpenReportDescriptor` (`"hid "` magic)
→ caps funnel `0x9a59d88`. It also propagates `MaxInputReportSize` and
count fields into the device.

**The descriptor argument is never a client-open argument.** It is produced
by the device/provider pair (`slot+0x540`/`slot+0x5a0` virtuals — hardware
descriptor for the accessory/Mikey classes) at device-start context. For
`IOHIDUserDevice` it would be the client-supplied descriptor — but that
class's slot84 has no in-KC dispatcher (F3).

## F5 — device-access gate `0x99f8d40` (= `IOHIDLibUserClient` slot +0x2b0)

Receiver = the new client (`x19`), arg = the device (`x20`). Decoded:

1. Log; `device->slot+0x118("ProtectedAccess")` (slot+0x118 = the
   copyProperty/copyClientEntitlement family) compared against the canonical
   object `*( *(0x8025f08) )`. If it matches **and** `client->[0x175] == 0`
   → **deny** (log, `return 0`). Otherwise fall through.
2. **Entitlement allowlist loop** over the client's entitlement dictionary
   `[client+0x128]`: for each entry (`count` via slot+0x90, name via
   slot+0x118(idx)), a kernel compare helper `0x9a6dfa0` against the
   canonical allowlist object `*( *(0x8025e70) )`; on name match, the dict
   value is fetched (`0x9a6de10`, the PLT island — F6) and must
   pointer-equal the canonical value; mismatch logs (fmt `0x78530275`) and
   continues. Exhausting the loop → **deny** (`return 0`, fmt `0x785302a6`).
3. Second **super-dispatch** `*(0x8025eb0)` slot+0x568 `(client, device)`
   (kernel base impl of the same slot — `0x8025eb0 → 0x7c69380 =
   'vtable for IOUserClient2022' − 0x10`). `cbz` → fail path
   (`IOHIDLibUserClient::start.cold.1`).
4. `0x9a6dfa0(IOHIDDevice::gMetaClass (global `0x8016d60`), device)` →
   stored at `[client+0xd8]` (meta-cast to IOHIDDevice); `cbz` → fail.
5. Property marks via slot+0xc8 (`0xff53`): `IOUserClientMessageAppSuspended`,
   `IOUserClientDefaultLocking`, `IOUserClientDefaultLockingSetProperties`,
   `IOUserClientDefaultLockingSingleThreadExternalMethod`,
   `IOUserClientEntitlements` — all set to the canonical value.
6. `copyProperty("PrimaryUsage")` / `"PrimaryUsagePage"` on the cast device;
   unsigned value ∈ {1, 6, 7} → `client->[0x172] = 1` (keyboard-class flag).
7. Callback registrations with PAC-signed code pointers:
   `0x99f9690` (salt `0x12f7` — the async handler; its body reads
   `client->[0x174]` and the `hid.manager.user-access-custom-queue-size`
   flag), `0x9a52864` (salt `0x61de`) via an `"IOResources"` match
   notification, `0x9a522a0` (salt `0xbcad`).
8. `return 1` (allow).

Deny is `return 0`; the summary's earlier decode (log
`'%s:0x%llx Missing entitlement to access protected service'` at xref site
`0x99f8ecc`) is the fmt-arg path of step 2. **The gate never dispatches
device-side parse** — it only decides client creation.

## F6 — `0x9a6de10` is a PLT island, and the user-device gate

`0x9a6de10` is not a function: it is the first entry of a **stub island**
(`adrp x17, page; add x17, x17, #off; ldr x16, [x17]; braa x16, x17`,
16 bytes each, globals `0x80259c0`/`0x9c8`/`0x9d0`/…). `bl 0x9a6de10` enters
the first stub and tail-calls `*( *(0x80259c0) )` = kernel
`0xa9c6a80` (kernel `__TEXT_EXEC`, unnamed in the plus map). All **13** `bl`
sites pass `(dictionary-object, name)` and consume the returned OSObject by
pointer-identity against a canonical object — `OSDictionary::getObject`
semantics. The B-side twin islands follow the same pattern.

The IOHIDUserDevice gate `0x9a43c20` = cell `0x8021fd8` =
`vtable for IOHIDResourceDeviceUserClient @ 0x8021a80` **slot +0x558**
(receives `(this, dict)`):

1. **Super-dispatch** `*(0x8025eb0)` slot+0x568 `(this, dict)` — kernel base
   `IOUserClient2022` behavior of the same virtual; `tbz` → deny
   (`bl 0x9a6d910`, `return 0`).
2. `dict->getObject("com.apple.hid.manager.user-access-device")` →
   pointer-equal to the canonical object → **allow** (sets
   `client->[0x16d] = 1`, the manager-approved flag) → common success init
   (`[client+0x120] = 0xf4240` budget, dict at `[client+0x108]`, allocs at
   `+0x118/+0x138`).
3. else `dict->getObject("com.apple.developer.hid.virtual.device")` →
   canonical → **allow** (same success path, no flag).
4. else: `0x9a6e470` + 0xff-byte buffer staging (`0x9a6e550/0x9a6e540`),
   log (fmt `0x78566a32`), **`return 0`**.

Reconciliation with §149.3: the device-tested `e00002e2 NotPermitted` on
`IOHIDDevice` open is gate F5; this gate (F6) guards *virtual device
creation*. Both require entitlement-or-manager-canonical state a plain
uid-501 task does not carry. The `com.apple.hid.manager.user-access-device`
property lives in the client-side policy/entitlement dictionary supplied by
the HID-manager context — it is not a registry property an arbitrary opener
can set, so **uid 501 cannot satisfy step 2 without the entitlement**.

## F7 — the two unreferenced slot84 wrappers (residual, narrowly defined)

`0x9a06448`/`0x9a2a3f8` are real functions (bti/pacibsp prologues) that
mark `HIDDKStart` and drive the parse — the DriverKit-transport device-start
shape. Every reference class in this kernelcache is empty for them (F3).
Either their dispatch plumbing lives outside this fileset (DK/runtime
linkage), or they are vestigial in 24A446. This does not change the verdict:
no in-KC path reaches them, and the live parse drivers are the hardware
classes.

## Reachability verdict per branch

| branch | trigger | descriptor origin | gate in front | uid-501 (no ent.) outcome |
|---|---|---|---|---|
| Accessory/Mikey HID (6 AppleCS classes, 2 IOAccessory, IOMikeyBus) | device attach/start (`IOAccessoryManager` ×6, `IOMikeyBusFamily` ×1) | hardware/provider via `slot+0x5a0` | none static before parse | **needs physical accessory hardware** |
| `IOHIDDevice` client open | `IOServiceOpen` → `newUserClient` → client slot84 | none (parse not dispatched per-open) | entitlement allowlist + `ProtectedAccess` + base super-dispatch (F5) | **deny** — matches §149.3 `e00002e2` |
| `IOHIDUserDevice` (virtual, client-controlled descriptor) | resource client slot+0x558 (F6) | client-set descriptor | manager property or `com.apple.developer.hid.virtual.device` | **deny before any descriptor exists**; slot84 additionally has no in-KC dispatcher (F3/F7) |
| DK transport (`HIDDKStart` wrappers) | out-of-KC (unreferenced in-KC) | provider | out-of-KC | **out of scope** |

**Verdict (B1 closed).** The `"hid "` containers are constructed by one
statically-proven chain — parse fn (device slot84) → container-builder →
DEC-with-parse factory → DEC init → EC wrapper → `_HIDOpenReportDescriptor`
— driven at **device-start/attach time** for hardware accessory/Mikey HID
classes, and behind **entitlement gates** (`HIDDeviceAccessEntitlement`
allowlist on client open; `com.apple.developer.hid.virtual.device` on
virtual device creation) everywhere a client could influence the input. The
caps-table OOB reads remain **latent**: live code, hardware-triggered, or
entitlement-gated. **Not reachable from uid 501 through userspace-openable
kernel surfaces without an entitlement or physical accessory hardware.**
Read-only class (all six sibling loads); no KRW evidence; no KRW label.

## Erratum — `iohid_caps_siblings_272_repinned_2026-11-16.md`

The sibling doc states the funnel/wrapper `0x9a96b00` "has no direct callers
and no pointer/vtable reference found anywhere in the kernelcache". Two
corrections: (a) `0x9a96b00`/`0x9a96cbc` are **B-side VAs** (the doc's own
super-dispatch global `0x8033528` is the B-side one); the A-side pair is
`0x9a59bcc`/`0x9a59d88`. (b) The "no pointer/vtable reference" negative is
**refuted** by the chained cells found this pass: B wrapper/funnel cells
`0x8028778`/`0x8030400` (B vtable bases `0x8028700`/`0x8030388`), A cells
`0x801b110`/`0x8022d98` (F1 table). The unapplied-chained-fixup decoding
(`low32 + BASE`) does resolve these cells; the earlier full-file scan missed
them because its section set/encoding filter was narrower (raw-rebase-only
and no `__auth_got`).

## Validation

- Attribution via per-kext `LC_FUNCTION_STARTS` with `sorted(set(...))`
  starts (no `bti c`-heuristic attributions).
- `va2fo` returned None only in segment holes; every load-bearing qword was
  re-read after a segment-containment check (no false "NOT MAPPED").
- The 0x2b0 byte-scan is encoding-complete for unsigned-offset LDR (imm12
  only); the 77 verified sites were each confirmed by window disassembly
  with `blr`/`blraa` target-register match.
- Outputs: `lab/tmp_work/b1_close_a.out`, `b1_close_b.out`,
  `b1_close_b2.out`, `b1_close_b3.out`, `b1_close_b4.out`.

Residual (narrow): naming the kernel-side classes behind the unnamed
super-dispatch vtables (`0x7c69380`, `0x7c6cfb8`) and the PLT target
`0xa9c6a80` — cosmetic; does not affect the verdict.

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE` · uid 501
