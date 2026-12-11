<!--
[INPUT]: depends on the two target-source static facts (AppleM68Buttons
         __cstring + __text under 23E254) and on the device receipts for
         `probe -methods AppleM68Buttons 2` and `probe AppleCredentialManager 0..7`
         taken from the uid-501 helper over lab/spby_remote.py.
[OUTPUT]: closes the AppleM68Buttons / AppleCredentialManager (ACM
          LibSerialization) input-validation lead as NOT app-reachable: the
          count-trust deserializer consumes SEP-transport data from an internal
          threadcall, and no app-openable user client exposes a method into it.
[POS]: per-lead evidence for the "unresolved custom-dispatch clients" row of
       root16e/leads.md (row 19 and the M68 sub-row) and the candidate
       attribution of CVE-2026-65349. Static reachability + device openability;
       claims no primitive.
-->

# AppleM68Buttons / ACM LibSerialization — reachability closure (2026-12-03)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `26.4.1`, `23E254`.
Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 0. What was claimed before

`results/app_openable_bound_delta_sweep_2026-12-01.md` §5.5 localized two
`com.apple.driver.AppleM68Buttons` functions fixed first at `23G83` (26.6.1):

- `0xfffffff008e7754c` — `ins 88→123`, `+ sub x9,x23,x10 ; cmp x9,#3 ; b.ls`
  and `+ ldr w10,[x8],#4 ; sub x9,x9,#4 ; cmp x9,x10 ; b.lo <error>`.
- `0xfffffff008e77810` — `ins 52→72`, `+ ldr w8,[x0] ; cbz w8 ; + sub x9,x1,#4 ;
  cmp x9,x8 ; b.lo <error>`.

Both are clean caller-length bounds with a panic/assert record. The kext links
`AppleCredentialManager_KernelLibs/common/LibSerialization.c`. The open question
was whether an **app** can drive the deserialized buffer (making it a kernel
OOB read/write primitive) or whether the buffer is kernel/SEP-owned.

## 1. Device openability `[O]`

`probe -methods AppleM68Buttons 2` from the uid-501 helper: the type-2 client
opens (`svc=0x7553 open=0x0`), but selectors `0..<40` all return
`0xe00002c2 (kIOReturnBadArgument)` — **no external method is exposed**.

`probe AppleCredentialManager 0..7`: the service exists (`svc=0x76d3`) but every
open returns `0xe00002e2 (kIOReturnNotPermitted)`. The ACM service is not
app-openable from uid 501 on any type.

## 2. What the ACM library is used for in this kext `[O]`

The M68 `__cstring` set names the allocation sites in
`AppleM68Buttons::handleStart`:

```
"AppleM68Buttons::handleStart failed to allocate acm threadcall" @%s:%d
"AppleM68Buttons::handleStart failed to allocate state serializer" @%s:%d
"AppleM68Buttons::handleStart failed to allocate nvram sync threadcall" @%s:%d
"AppleM68Buttons::handleStart failed to allocate backlight threadcall" @%s:%d
```

The ACM / `LibSerialization` code is driven by an **internal `threadcall`**
(`acm threadcall`) and a **state serializer** owned by the driver, not by a user
client. The two fixed functions sit inside `LibCall_ACMSEPControl`
(`0xfffffff008e6fb58`), which builds a control request, calls the transport
vtable (`blraa x22,#0xc82`), and hands the **transport response** to
`0xfffffff008e77810`. The parsed buffer is the SEP/AAP transport reply, i.e.
kernel/SEP-origin data, not a userspace blob.

The type-2 client is the generic IOHID client: the kext `IOCFPlugInTypes` points
at `IOHIDFamily.kext/PlugIns/IOHIDLib.plugin`, and the class string is plain
`AppleM68Buttons` with no `…UserClient` subclass. The ACM deserializer is not
behind its method table.

## 3. Other linkers of the same library `[O]`

Whole-image scan for
`AppleCredentialManager_KernelLibs/common/LibSerialization.c`:

| kext | hits |
|---|---|
| `com.apple.driver.AppleM68Buttons` | 1 |
| `com.apple.driver.AppleLockdownMode` | 1 |

`AppleLockdownMode` has **no IOService instance** on the device
(`probe AppleLockdownMode 0..3 → svc=0`). So no app-openable path to this
deserializer exists on `23E254`.

## 4. Verdict `[O]`

The `23G83` M68 LibSerialization count-trust fix parses **SEP-transport /
internal-threadcall data**, and the only kexts that link the library are not
app-reachable (M68 → generic HID client with no methods; LockdownMode → absent).
Whether or not `CVE-2026-65349` maps to this fix, it is **not reachable from the
uid-501 helper and yields no app→kernel primitive** on the target.

**Lead closed** (reachability), not a primitive.

## 5. Limits

- The mapping of `CVE-2026-65349` to this specific fix is a hypothesis; no
  Apple component attribution is published. The closure holds regardless,
  because the reachability argument does not depend on the CVE identity.
- No runtime trigger was attempted (none would be reachable).

