# IOUserClient2022 Vuln Scan — kernelcache 24A446

> **Historical-target note:** This 2026-11-05 scan analyzed
> `lab/kc/kernel-24A446.decompressed` (the historical `iPhone14,6` / `t8110`
> image symlink). The active target on branch `ios-26.4.1-t8140-root-16e` is
> **iPhone 16e (`iPhone17,5`, `t8140` / A18, iOS 27.0.1 / `24A446`, `AiPhone`,
> UDID `<DEVICE_UDID_16E>`)**. Literal path and VAs below are preserved
> as historical provenance.

**Date:** 2026-11-05  
**Binary:** `lab/kc/kernel-24A446.decompressed` (67,403,776 B, arm64e)  
**Method:** Static scan of all `IOExternalMethodDispatch2022` tables in `__DATA_CONST`, filtering for large `inStructSize` / `outStructSize`; targeted disassembly of flagged handlers.  
**Claim labels:** [O] = observed in binary, [I] = inferred.

---

## Scan methodology

Decoded all 24-byte `IOExternalMethodDispatch2022` entries from `__DATA_CONST` (`DC_VMBASE=0xfffffff007bbc000`, `fileoff=0xbb8000`). Decoded fn-ptr fixups: `fn_va = KC_BASE + (word & 0xFFFFFFFF)` where `KC_BASE = 0xfffffff007004000`. Filtered entries with `inStructSize ≥ 0x400` or `outStructSize ≥ 0x400`. **60 tables** scanned; three flagged for detailed analysis.

---

## Finding F1 — DIDeviceIOUserClient: conditional kernel struct copy to userspace — **CLOSED 2026-11-07 (unreachable + bounded)**

> **Update (STATUS §168).** Owner is `com.apple.driver.AppleDiskImages2`
> (the string attribution below was off). Both sel[5] (write) and sel[6]
> (read) index the record array by the **internal** `record_count`
> (`[device+0x94]`, guarded `cmp w26,#9; b.lo`), never by a caller scalar, so
> neither is OOB. `DIDeviceIOUserClient::initWithTask` (0x8785dd0) calls
> `IOTaskHasEntitlement(task,"com.apple.diskimages.io-uc")` and fails on null;
> on-device `ioscensus 60` shows no `AppleDiskImageDevice` instance exists and
> the class is not openable. Not a read primitive reachable from uid 501.

**Class [O]:** `DIDeviceIOUserClient`  
Confirmed via method string at `0xfffffff0073dd78b` [O]:  
`static IOReturn DIDeviceIOUserClient::RequestGracefulShutdown(OSObject *, void *, IOExternalMethodArguments *)`

**Dispatch table [O]:** `0xfffffff007d685a8`, stride 24 bytes.

| Sel | fn VA | inSc | inSt | outSc | outSt |
|-----|-------|------|------|-------|-------|
| 0 | 0xfffffff00878504c | 0 | 0x440 | 0 | 0 |
| 5 | 0xfffffff00878579c | 1 | 0xc58 | 0 | 0 |
| **6** | **0xfffffff008785ab8** | **1** | **0** | **0** | **0xc58** |
| 7 | 0xfffffff008785ba8 | 0 | 0 | 0 | 0 |
| 8 | 0xfffffff008785c80 | 0 | 0 | 0 | 0 |

**Sel[6] analysis [O] — fn at `0xfffffff008785ab8`:**

```
0x8785ae4  ldr x16, [x19]      ; x19 = device obj (UC+0xf8)
           ...autda...
0x8785afc  ldr x8, [x16,#0x20] ; vtable+0x20
0x8785b08  blraa x8, x16        ; lock(device)
0x8785b0c  ldr x0, [x21,#0x58] ; x0 = args->structureOutput
0x8785b10  cbz x0, skip         ; null check
0x8785b14  ldr w8, [x21,#0x60] ; args->structureOutputSize
0x8785b18  cmp w8, #0xc58       ; exact size check
0x8785b1c  b.ne skip
0x8785b20  ldr x8, [x21,#0x20] ; task counter ptr
0x8785b24  ldr x8, [x8]         ; deref
0x8785b28  ldr w9, [x19,#0x94] ; device->record_count (w9)
0x8785b2c-0x8785b30 cmp+ccmp
0x8785b34  b.hi COPY_PATH       ; if device_count > task_count → COPY_PATH
; ZERO_PATH: fn@0x8787988(output_ptr, 0xc58) = bzero
0x8785b38  mov w1, #0xc58
0x8785b3c  bl #0x8787988        ; bzero(output_ptr, 0xc58) [O - inferred from args]
           → return 0

; COPY_PATH @ 0x8785b4c:
0x8785b50  add x9, x19, #0x9c   ; x9 = device_obj + 0x9c (array base)
0x8785b58  umull x8, w8, #0xc58 ; x8 = task_count * 0xc58
0x8785b60  add x1, x9, w8       ; x1 = src = device_obj+0x9c + task_count*0xc58
0x8785b70  mov w2, #0xc58
0x8785b74  bl #0x8787a48        ; copy(dst=output_ptr, src=x1, size=0xc58)
```

**Behavior [O]:** when `device->record_count > task_last_seen_count`, the fn copies 3160 bytes from `device_obj + 0x9c + task_last_seen_count * 0xc58` directly to `args->structureOutput`. No destination zeroing occurs before the copy.

**Info-leak assessment [I]:** if the 0xc58-byte record structs at `device_obj+0x9c` contain padding bytes or stale pointer-sized fields that are not explicitly written on every update, those bytes are copied verbatim to userspace. This is a **static-evidence info-leak candidate** [I]; the struct layout is not established without further analysis.

**Gate:** `UC+0xf8` must be non-null (device object present); entitlement unknown — `probe` needed once device is online.

---

## Finding F2 — ApplePPMUserClient: 9984-byte output delegation without pre-zeroing

> **CLOSED 2026-11-16 — unreachable-with-caveat `[O]`.** Owner is
> `com.apple.driver.ApplePPMCPMS`; that kext is **not** in the on-device
> app-openable set (`lab/kc/openable_audit.py::OPENABLE_KEXTS`, the uid-501
> `ioscensus` openable classes), and the client class declares a **required
> entitlement**, so no app (uid 501) path instantiates `ApplePPMUserClient` and
> sel[30] / sel[24] are unreachable. Evidence: the entitlement pair
> `{"com.apple.private.ppm.superclient" @0x…767c075, "com.apple.private.ppm.client"
> @0x…767c097}` is stored at `[metaclass+0x100]` with flag `0xa` at `[mc+0xe8]` by
> the `ApplePPMUserClient` metaclass thunks (`MetaClass::alloc` `0x…8fff440`; ctor
> thunks `0x…8fff2d0`/`0x…8fff320`/`0x…8fff444`; class ctor `0x…8fff280` calls the
> `OSMetaClass` ctor `0x…9035458` with name `"ApplePPMUserClient"`, instance size
> `0x110`); `ApplePPMUserClient::initWithTask` (`0x…9000f5c`) then refuses to
> initialize unless the gate `[0x…7eafee8]+0x560` (→ `0x…a9c16f4`, an `IOUserClient`
> vtable thunk forwarding to `this->vtable[+0x558]`) returns true, else it logs and
> returns false. **Decisive device test:** `IOServiceGetMatchingService("ApplePPMCPMS")`
> → `IOServiceOpen` from the app; expect *no match* / `kIOReturnNotPermitted`; if a
> handle is somehow obtained, call sel[30] and byte-count the output. Caveat: the
> entitlement→gate linkage is `[I]` (the string declaration and the gate are each
> `[O]`, but the `+0x560` kernel virtual is unnamed/generic), and the delegate
> (`UC+0xe0`, set in `start` `0x…9001044` from a stub-veneered imported call
> `0x…90355f8`) is not a statically-named kernel class. Registry:
> `docs/GREY_AREAS.md` G19, STATUS §376.

**Class [O]:** `ApplePPMUserClient`  
Confirmed via strings `"ApplePPMUserClient"` and `"com.apple.private.ppm.client"` at `0xfffffff00767c0b4` [O].

**Dispatch table [O]:** `0xfffffff007eaccc8`, 56 selectors total.  
Key entries:

| Sel | fn VA | inSt | outSt |
|-----|-------|------|-------|
| 23 | varies | 0xa58 (2648) | 0 |
| 24 | vtable+0x608 → `0xfffffff00900214c` | 0x9be8 (39912) | 0 |
| **30** | vtable+0x648 → **`0xfffffff009002c34`** | **0** | **0x2700 (9984)** |

**Sel[30] analysis [O] — fn at `0xfffffff009002c34`:**

```
0x9002c60  ldr x8, [x0,#0xe0]    ; delegate ptr
0x9002c64  cbz x8, error          ; null → kIOReturnNotAttached
0x9002c68  mov x19, x2            ; x19 = IOExternalMethodArguments
0x9002c74  bl #0x90357f8          ; predicate check
0x9002c78  tbz w0,#0, error
0x9002ca0  ldrb w8, [x22,#0xf8]  ; UC state flag
0x9002ca4  tbz w8,#0, error
0x9002ca8  ldr x0, [x22,#0xe0]   ; delegate object
           ...autda vtable...
0x9002cc0  add x16, x16, #0x650  ; delegate vtable+0x650
0x9002cd4  mov x2, x19            ; x2 = args (9984-byte output via args->structureOutput)
0x9002d00  braa x16, x17          ; tail-call delegate->vtable+0x650(uc, x20, args)
```

**Behavior [O]:** the fn checks delegate/predicate/state, then immediately tail-calls `delegate_vtable[+0x650]` with args passed through. No `memset` / `bzero` of the 9984-byte output buffer is observed in this fn before the tail-call.

**Info-leak assessment [I]:** whether the output buffer is zeroed depends on:  
(a) whether IOKit's `dispatchExternalMethod` layer zeroes the output struct allocation before dispatch — not confirmed [I], and  
(b) whether the delegate's vtable+0x650 fn fully initializes all 9984 bytes — requires delegate class identity, which is runtime-set at `UC+0xe0` and not statically traceable.

**Delegate class [O]:** set via `UC+0xe0` in `ApplePPMUserClient::start`
(`0x…9001044`) from a stub-veneered **imported** call (`0x…90355f8`) — an object
handed in from outside the kernelcache `__text`, not a statically-named kernel
class. The vtable+0x608 fn used by sel[24] implements the same delegation
pattern to vtable+0x608 of the same delegate.

**Gate:** a **required entitlement** on the class — `com.apple.private.ppm.client`
(+ `com.apple.private.ppm.superclient`), declared on the metaclass (see closure
above). Not app-reachable: `com.apple.driver.ApplePPMCPMS` ∉ `OPENABLE_KEXTS`.

---

## Finding F3 — ApplePPMUserClient sel[24]: 39912-byte input, delegation to unknown handler

> **CLOSED 2026-11-16 — unreachable-with-caveat `[O]`.** Same gate as F2: the
> class is gated by `com.apple.private.ppm.client` on `com.apple.driver.ApplePPMCPMS`,
> which is **not** app-openable (see the F2 closure / `docs/GREY_AREAS.md` G19), so
> sel[24] is unreachable from uid 501. No separate branch.

**Sel[24] [O]:** fn at vtable+0x608 → `0xfffffff00900214c`.  
Passes the **39912-byte user-supplied input struct** as-is to `delegate_obj->vtable+0x608(delegate, input_ptr)` via PAC-authenticated indirect call. No static struct-size or field-count validation observed in the wrapper fn [O].

**Risk assessment [I]:** if the delegate's vtable+0x608 fn parses the 39912-byte struct with field-derived counts or offsets without adequate bounds checks, heap overflow or info-read-past-end is possible. The delegate class is not statically determined — requires dynamic analysis or additional xref tracing.

---

## Finding F4 — IOWatchdogUserClient sel[2]: 2048-byte input — NOT a vulnerability

**Class [O]:** `IOWatchdogUserClient`  
Confirmed via string `'IOWatchdogUserClient'` at `0xfffffff00716e86f` in PRELINK_TEXT [O].

**Dispatch table [O]:** `0xfffffff007cee230`, ~10 real selectors.

**Sel[2] fn at `0xfffffff00834ff8c` [O]:**
```
0x834ffa4  adrp x1, #0xae54000
0x834ffa8  add  x1, x1, #0x98     ; x1 = global_singleton_ref (DATA)
0x834ffac  bl   #0x8350ea4         ; get_singleton(x0=0, singleton_ref)
0x834ffb0  cbnz x0, #0x834ffc8    ; if null: return error
0x834ffc8  mov  x0, x19            ; x0 = IOExternalMethodArguments*
0x834ffcc  bl   #0x8350c4c

; In 0x8350c4c:
0x8350c60  ldr x8, [x0,#0x30]     ; x8 = args->structureInput (input buf ptr)
0x8350c64  strb wzr, [x8,#0x7ff]  ; input[0x7ff] = 0  (null-terminate at end of 2048-byte buf)
0x8350c68  str x8, [sp]
           mov w2, #0x8400
           ...bl #0x8351114        ; logging fn
```

**Assessment [O]:** `strb wzr, [x8, #0x7ff]` null-terminates the 2048-byte input buffer in-place — a **defensive pattern**, not a write-what-where. The input buffer pointer is `args->structureInput` (kernel-managed) and writing at offset 0x7ff is within the allocated 0x800-byte buffer. No vulnerability.

---

## Priority / next steps

| Finding | Evidence strength | Entitlement | Priority |
|---------|------------------|-------------|----------|
| F1: DIDevice sel[6] 3160-byte copy | **CLOSED 2026-11-07** — entitlement `com.apple.diskimages.io-uc` + service absent on device; index internal (`record_count<9`) | `com.apple.diskimages.io-uc` | **Closed** |
| F2: PPM sel[30] 9984-byte output delegation | **CLOSED 2026-11-16** — required entitlement + `ApplePPMCPMS` not app-openable | `com.apple.private.ppm.client` (+ `.superclient`) | **Closed** |
| F3: PPM sel[24] 39912-byte input | **CLOSED 2026-11-16** — same gate as F2 | `com.apple.private.ppm.client` | **Closed** |
| F4: IOWatchdog sel[2] | Closed — defensive null-term | — | Closed |

**Device-side follow-ups (require device online):**
1. Add `probe -didevice` mode to test DIDeviceIOUserClient reachability from app container (uid 501)
2. If reachable: call sel[6] with `args->structureOutputSize = 0xc58`, read back 3160 bytes, grep for non-zero values in expected-padding regions
3. For PPM (the **OPEN** branch of G19): determine whether `com.apple.private.ppm.client` can be provisioned via SPBY Helper entitlement injection (stage C dependency); if so, sel[30]/sel[24] become reachable and re-open the leads

**Static follow-up:**
- ~~Identify delegate class for ApplePPMUserClient `UC+0xe0`~~ — **resolved 2026-11-16**: set in `start` (`0x…9001044`) from stub-veneered **imported** call (`0x…90355f8`); not a statically-named kernel class (F2 closure)
- Determine if `0x8787a48` (DIDevice copy fn) is `memmove` / `copyout_user` to verify the dst is userspace
