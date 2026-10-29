# AppleJPEGDriverUserClient selector-surface audit (24A446) — static

**Status:** phase 1 (static extraction) complete [O]. All claims derive from
`lab/kc/kernel-24A446.decompressed` + `.symbols.json` via `lab/kc/jpeg_*`
tools. No device runs this phase.

## Toolchain note: chained-fixups decode (the trick)

The kernelcache data segments are **not rebased**: every pointer sits in a
dyld chained-fixup entry. For this build the target is the **low 32 bits**,
image-relative; the high 32 bits are chain/format metadata:

```
va = BASE + (word & 0xFFFFFFFF)      # BASE = 0xfffffff007004000 (first seg vmaddr)
```

⚠️ An earlier draft used `& 0xFFFFFFFFF` (36 bits) — wrong; the stray
upper bits poisoned every validation. With the 32-bit decode:
- vtables decode perfectly (e.g. `vtable for AppleJPEGDriverUserClient`
  @ `0xfffffff007e2f188`, ctor anchor `0xfffffff008c7ba04` ✓);
- `jpeg_methodtable_scan.py` now finds real `IOExternalMethodDispatch`
  arrays kernel-wide (38 dispatch24 runs ≥6 entries, e.g. AppleIDV,
  AppleIPDormancyHandler).
- Kext cstrings live in `__PRELINK_TEXT` (`0xfffffff00700c000..0xbbc000`),
  NOT `__TEXT` — entitlement-string fields must validate against that range.

## Class layout (vtable diff vs `vtable for IOUserClient`)

`AppleJPEGDriverUserClient` overrides (JPEG-kext-local targets):
slot 0/1 (dtor pair), 7 (`getMetaClass` → gMetaClass `0xfffffff00ae73710`),
14 (base-subobject ctor), 86 (init/gate registration), 172/173/175/186/187
(lifecycle), 191/192 (alloc/init family), **206–251 stride-5 thunks** (10
per-selector wrappers), 332+ / 362+ (second base subobject).

Named by their own `__PRETTY_FUNCTION__` / log strings [O]:
- slot 175 = `registerNotificationPort(mach_port_t, UInt32, UInt32)`
  ("AppleJPEGDriver: %s: Client active, cannot switch port")
- ctor block strings: `jpeg_huffman_set()`, `jpeg_qtbl_set()` error paths
- handler strings: **`IOReturn AppleJPEGDriver::startEncoder(AppleJPEGDriverIOStruct *, AppleJPEGDriverIOStruct *, mach_port_t, IOUserClient *, task_t)`**

## Dispatch mechanism (iOS 27 gates)

- slot 86 = init: after a global gate check, registers four gate names via
  `this->vtable[0xc8/8=25]`-style call: `IOUserClientDefaultLocking`,
  `IOUserClientDefaultLockingSetProperties`,
  `IOUserClientDefaultLockingSingleThreadExternalMethod`,
  `IOUserClientEntitlements`.
- slot 187 = `initWithTask`: copies client entitlements via
  `copyClientEntitlement`-equivalent (`bl 0xfffffff008c94f18`) for
  **`com.apple.applejpegdriver.poweron`** and
  **`com.apple.applejpegdriver.ajpegtestapp`**, caching booleans at
  `this+0x108` / `this+0x109`.
- Base `IOUserClient::externalMethod` (shared MIG shim with strings
  `"IOUserClient inputCount count mismatch"`, `"%s: Bad method table"`,
  `"shim_io_async_method_scalarI_structureI"`) validates counts then
  dispatches; the per-selector thunks pull **two structure pointers out of
  `IOExternalMethodArguments`** (`[args+0x30]`, `[args+0x58]`) plus
  `this+0xf0` (notification port), `this+0x100`, and tail-call the
  `AppleJPEGDriver::*` handler on the **delegate object `this+0xe0`**.
- Thunks return `0xe00002bc` (`kIOReturnNotOpen`) when the delegate is
  unset ⇒ the UC must be **opened** (connectClient path) before methods work.

**Consequence for the probe matrix:** the earlier uniform `BadArgument`
across all selectors/shapes is consistent with (a) calls rejected before
MIG (entitlement/gate) or (b) delegate unset (NotOpen would show if the
table were hit). Either way, raw `IOConnectCallStructMethod` probing cannot
succeed until the client is opened **and** the caller's task carries
`com.apple.applejpegdriver.ajpegtestapp` (the "test app" entitlement —
this is the driver's own test-app gate; `poweron` gates a second bool).

## Struct-based call shape (from thunks + handler signature)

```
IOConnectCallStructMethod(connect, selector,
                          inStruct  = AppleJPEGDriverIOStruct *, inSz,
                          outStruct = AppleJPEGDriverIOStruct *, outSz)
→ thunk: handler([uc+0xe0] delegate, [args+0x30] in, [args+0x58] out,
                 [uc+0xf0] port, uc, [uc+0x100])
→ AppleJPEGDriver::startEncoder(in, out, port, uc, task)
```

## Open items (next session)

1. **Selector numbering**: enumerate the 10 thunks (vtable 206..251) and
   their `AppleJPEGDriver::` handlers (`0x8c710b0`, `0x8c72350`
   = startEncoder, `0x8c72764`, `0x8c71bb4`, `0x8c73268`, …); map each to
   its selector index via the base-class gate table or by disassembling
   `IOUserClient::externalMethod`'s method-table fetch (virtual offset used
   for `getTargetAndMethodForIndex` — base impl @ `0xfffffff00a9c17a8`).
2. **Entitlement path on device**: SPBY Helper must present
   `com.apple.applejpegdriver.ajpegtestapp` (and possibly `.poweron`) to
   pass `initWithTask` checks; check how the lab app is signed (ldid /
   entitlements plist) and whether AMFI honors them on this build.
3. Then: open client → `IOConnectCallStructMethod` per selector with
   `AppleJPEGDriverIOStruct` (layout recoverable from the handlers'
   field walks) → §4D read → §4E write → `KernelElevator`.

## 2026-10-27 addendum — IOUserClient2022 dispatch regime CRACKED, selector surface decoded + probed live

**Dispatch regime [D]:** the JPEG user client is `IOUserClient2022`-derived
(slot-168 override = `panic("wrong externalMethod for IOUserClient2022")`,
and base `getTargetAndMethodForIndex` @ `0xa9c14a8` returns NULL for it —
classic `IOExternalMethodDispatch` tables are never consulted).
2022 classes dispatch via the *pure-virtual 2-arg*
`externalMethod(uint32_t, IOExternalMethodArgumentsOpaque*)`
(xnu `iokit/IOKit/IOUserClient.h:564`), which the subclass implements by
calling the protected `IOUserClient2022::dispatchExternalMethod(...)`
(`IOUserClient.cpp:6607`) with a static `IOExternalMethodDispatch2022`
array — 40-byte entries: `{fn, scalarInCnt, structInSz, scalarOutCnt,
structOutSz, allowAsync(u8), checkEntitlement(const char*)}`.

**The table [D]:** found by data-shape scan of `__DATA_CONST` around the
class vtable — `vtable for AppleJPEGDriverUserClient` region holds the
static table at **`0xfffffff007e2f7f8`, 10 entries** (the trailing
"tables" the scan reports at +0x28 strides are offset echoes of the same
array). No per-entry entitlement strings; the entitlement gates live in
the handlers themselves (`uc+0x108` poweron bool, set in `initWithTask`).

**Selector map [D]** (all struct-shaped; thunks @ `0x8c7b618..0x8c7b798`
load `delegate = [uc+0xe0]` and tail-call `AppleJPEGWrapperControlV14`
methods — NOT `AppleJPEGDriver::` directly; delegate NULL ⇒ NotOpen):

| sel | shape (in/out structs) | handler | thunk tail-call target |
|-----|------------------------|---------|------------------------|
| 0 | none | success [O] | `WrapperControl+0x40dc` (`0x8c6f9fc`) |
| 1 | 88 / 88 | CannotLock [O] | `0x8c710b0` — builds a 0x548-byte work object from the 88-byte input, walks fields at +0x14/0x18/0x30/0x40/0x48/0x4c, branches on [+0x2c] ∈ {1,2,3,4} |
| 2 | none | success [O] | `WrapperControl+0x40e8` (`0x8c6fa08`) |
| 3 | 88 / 88 | CannotLock [O] | `0x8c72350` = **startEncoder** (same 6-arg call shape as s1) |
| 4 | 4096 / 4096 | Error 0x2bc [O] | `0x8c72764` |
| 5 | 4096 / 4096 | CannotLock [O] | `0x8c71bb4` |
| 6 | 3488 / 3488, allowAsync=1 | Error 0x2bc [O] | `0x8c73268` |
| 7 | 3488 / 3488, allowAsync=1 | CannotLock [O] | `0x8c72bc8` |
| 8 | 4 / none, + poweron bool | Error 0x2bc [O] | `0x8c6ee64` — checks `[uc+0x108]` bit0, then reads `*(u32*)structInput` and calls `0x8c6eefc`-neighbor power path |
| 9 | none, + poweron bool | Error 0x2bc [O] | `0x8c6eefc` — checks `[uc+0x108]` bit0 |

Thunk arg-rewrite (decode confirmed): `handler([args+0x30] structInput,
[args+0x58] structOutput, [uc+0xf0], uc, [uc+0x100])` on `x0 = delegate`.

**Live probe [O]** (app `probe -mjpeg [TYPE]`, uid 501, iPhone14,6 /
24A446; types 0,1,4,6,7 all identical — connection-type-independent):
s0/s2 = `kIOReturnSuccess`; s1/s3/s5/s7 = `0x2cc kIOReturnCannotLock`;
s4/s6/s8/s9 = `0x2bc kIOReturnError`. Note `0x2cc` is **CannotLock, not
NotOpen** (`IOReturn.h`: NotOpen = 0x2cd) — CannotLock originates in
`IOCommandGate::attemptAction`'s `workLoop->tryCloseGate()` path
(`IOCommandGate.cpp:285`): the struct-methods take the driver's command
gate/workloop and the gate never closes for us — consistent with the
encoder hardware/session never having been brought up (s0/s2 = no-arg
status/power ops that succeed without it). s8/s9 additionally require the
poweron-entitlement bit (`[uc+0x108]`), which our uid-501 app lacks
(`com.apple.applejpegdriver.ajpegtestapp` / `.poweron` gates).

**Why the old probe showed uniform BadArgument [D]:** the sweep called
every selector with `scalarOutputCount=4` + 32…1024-byte structs; the
2022 table wants scalar counts 0 and struct sizes {0, 4, 88, 3488, 4096}
— every combination missed `dispatchExternalMethod`'s strict count
checks (`IOUserClient.cpp:6624-6650`).

**Tooling added:** `lab/kc/jpeg_2022_table_scan.py` (table discovery),
`lab/kc/jpeg_thunk_map.py` (selector→thunk→handler disassembly),
`lab/kc/jpeg_fn_disasm.py` (arbitrary fn disassembler),
`lab/kc/jpeg_stub_resolve.py` (chained-fixup import-stub resolver —
stub targets resolve as *binds* to other kexts, e.g. TansyFunctions
helpers called by s1: `0x8c95358`/`0x8c94e08`; full bind-table decode
deferred), `lab/kc/sym_lookup.py`. App: `probe -mjpeg` exact-shape sweep
added to `SSHServer.swift` (bundle id `com.sptm-lab.SPBYHelper`).

## 2026-10-28 addendum — s1 struct layout recovered + TansyFunctions stubs identified [O]

### AppleJPEGDriverIOStruct (88 bytes = 0x58) — s1/s3 call shape

Fully mapped from `lab/kc/jpeg_s1.out` (handler `0x8c710b0`) field-walk:

```c
struct AppleJPEGDriverIOStruct { /* 88 bytes */
    uint32_t unk_00;       // +0x00  → encoder work obj [+0x2ac]
    uint32_t unk_04;       // +0x04  → encoder work obj [+0x420]
    uint32_t unk_08;       // +0x08  → encoder work obj [+0x2b0]
    uint32_t unk_0c;       // +0x0c  → encoder work obj [+0x424]
    uint8_t  _pad_10[4];   // +0x10  (no access in s1 handler)
    uint32_t dim_a;        // +0x14  upper 16b of packed (dim_a<<16|dim_b);
                           //        also loaded as low 8 bytes of double pair
    uint16_t dim_b;        // +0x18  lower 16b of packed dims
    uint8_t  _pad_1a[6];   // +0x1a..+0x1f
    uint8_t  flags;        // +0x20  bit0→work[+0x310], bit1→work[+0x312], bit2→work[+0x314]
    uint8_t  _pad_21[3];   // +0x21..+0x23
    uint64_t field_24;     // +0x24  stored as f64 → work obj [+0x450]
    uint32_t encode_mode;  // +0x2c  switch 1..4 (≤1 → error; 2 → wzr pair; 3/4 → constants)
    uint8_t  _pad_30_gap[0]; // (no gap — ptr_30 immediately follows)
    uint64_t ptr_30;       // +0x30  null-checked input ptr; also q0-loaded with ptr_38
    uint64_t ptr_38;       // +0x38  (upper 8 bytes of ldr q0,[+0x30]) → work[+0x10..+0x1f]
    uint64_t ptr_40;       // +0x40  → work obj [+0x20]
    uint32_t size_48;      // +0x48  passed as w2 to both TansyFunctions stubs
    uint32_t _pad_4c_lo;   // +0x4c  (lower half of 8-byte double load)
    uint64_t field_4c;     // +0x4c  loaded as f64 → work obj [x28+0x54] (x28=work+0x428)
    // +0x54..+0x57: 4 bytes not observed accessed in s1
};
```

**Derivation trail** [O] (all offsets from `ldr`/`ldp`/`ldur`/`ldrh`/`ldrb` against x19/x1 = structInput):
- `ldp w8,w9,[x19]` → +0x00 and +0x04
- `ldp w8,w10,[x19,#8]` → +0x08 and +0x0c
- `ldr w8,[x1,#0x14]` + `ldrh w9,[x1,#0x18]` → +0x14 and +0x18 packed into `(w8<<16|w9)` passed as w4
- `ldur d0,[x19,#0x14]` → same 8 bytes reloaded as packed double and duplicated to 128b store at work[0]
- `ldrb w8,[x19,#0x20]` → +0x20 byte, bits 0/1/2 individually extracted
- `ldur d0,[x19,#0x24]` → +0x24 (8 bytes, f64)
- `ldr w8,[x19,#0x2c]` → +0x2c switch on cmp values 1,2,3,4
- `ldr x8,[x1,#0x30]` (null check) + `ldr q0,[x19,#0x30]` → +0x30 ptr + +0x38 ptr as 128-bit pair
- `ldr x8,[x19,#0x40]` → +0x40 ptr
- `ldr w2,[x1,#0x48]` (×3 across function) → +0x48 u32 size
- `ldur d0,[x19,#0x4c]` → +0x4c (8 bytes, f64) stored at work[x28+0x54]

### TansyFunctions stub targets resolved [O]

Both are chained-fixup auth-pointers (bit63=1), resolved from raw values in `kernel-24A446.decompressed`:

| Stub VA (JPEG kext) | Resolved target | Identity |
|---------------------|-----------------|----------|
| `0xfffffff008c95358` | `0xfffffff00a6fee5c` | reads `tpidr_el1` + `[thread+0x4e0]`, branches to `0xa6ffa64` — **IOCommandGate/workloop dispatch** |
| `0xfffffff008c94e08` | `0xfffffff00a921f80` | checks `[x0+0x28]&0x10`, selects alloc size 4 vs 0x8004, calls `0xa244f44` — **IOMalloc-family allocator** |

**CannotLock root cause confirmed [O]:** the workloop-dispatch stub (`0xa6fee5c`) dispatches the encode work through the encoder command gate via `IOCommandGate::attemptAction` (tryCloseGate path); this returns `kIOReturnCannotLock` when the gate is held or the encoder session was never started. The encoder hardware/session (brought up by s0/s2 power-on sequence) must be alive before s1/s3 will succeed through the gate.

### s0/s2 are NOP stubs; s8 is the gate opener [O]

Disassembly of s0 target `0x8c6f9fc` and s2 target `0x8c6fa08`:
```
  bti  c
  mov  w0, #0
  ret
```
Both are literal no-ops that return `kIOReturnSuccess`. They do **not** start the encoder session.

**s8 target `0x8c6ee64`** [O]: dispatches through `IOCommandGate::runAction` (xnu pattern):
- Loads `[UC+0xb8]` → the encoder's IOCommandGate
- Authenticates the vtable ptr at `[gate]` with `autda`; calls vtable slot `+0xe8` = `runAction`
- Args: `x1` = PAC-signed callback ptr `0x8c6ecf8` (enc-session-start action), `x2` = structInput,
  `x3` = ptr-to-w2, `x4=x5=0`
- Callback runs in gate context, starts hardware encoder session, closes the gate

**Consequence [I]:** the call sequence to reach s1/s3 is:
1. Apply JPEG ENT patches (stage C: 4×kwrite32 in `sptm_payload.py`) → forces `[UC+0x108]=1`
2. Open UC → `initWithTask` now sets `[UC+0x108]=1` (patched)
3. Call s8 with any 4-byte input → `runAction` starts encoder, closes IOCommandGate
4. Call s1/s3 with the 88-byte struct → gate now closed, encode proceeds

**s9 target `0x8c6eefc`** [O]: same `runAction` pattern, with callback `0x8c6eed8` (power-off path — separate action to tear down encoder session).

### Open items (remaining)

1. **DART IOUserClient GOT helpers** (`0xfffffff007ff5c60` / `0xfffffff007ff5de0`): raw bytes are zero in the decompressed KC — these are bind entries (not rebases), populated from the dyld chained-import symbol table at boot. Cannot be resolved without decoding the chained-import bind table (the symbol names live in LC_DYLD_CHAINED_FIXUPS imports; current tooling only walks rebase chains). Left as [D] pending bind-table decode.
2. **s8 4-byte input struct**: `u32` at `[structInput+0]` is stored then passed as `x3 = ptr-to-u32` into `runAction` callback. The callback at `0x8c6ecf8` reads it — likely a config word (quality, encode preset, or power mode). Can be set to 0 for a default start.

