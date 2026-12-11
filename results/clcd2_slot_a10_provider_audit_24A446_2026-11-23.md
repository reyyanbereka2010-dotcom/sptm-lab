# AppleCLCD2 DCP slot `+0xa10` provider audit — 24A446

<!--
[INPUT]: depends on the shipped 24A446 kernelcache, its symbol-backed
         AppleCLCD2 and IOMobileFramebufferAP vtables, local ARM64e
         disassembly, and the prior selector-27 DMA-mapping investigation.
[OUTPUT]: records whether the AppleCLCD2 `+0xa10` virtual-provider route
          accepts a caller-selected buffer or length that can become an
          arbitrary kernel read, kernel write, or controlled DMA operation.
[POS]: host-only continuation of the AppleCLCD2/DCP kern-rw investigation.
       It closes this exact 24A446 provider route only and does not claim
       that every DCP slot, provider, or privileged caller is closed.
-->

## Scope and device boundary

The prior DCP delta audit left virtual slot `+0xa10` as an indirect-provider
residual. This audit resolves the slot for the installed-build artifact
`24A446` and follows the AppleCLCD2 implementation one level farther.

The question is narrow:

> Does the AppleCLCD2 `+0xa10` provider route reach a caller-controlled
> buffer, length, address, or value before it can be turned into kernel R/W
> or controlled DMA?

The work was host-only. MiPhone was not installed to, flashed, restored,
updated, rebooted, or moved through recovery. No iOS image was put on the
device.

## Artifact and vtable identity

| Item | Value |
|---|---|
| Build | iOS 27.0.1 / `24A446` |
| Kernelcache | `/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed` |
| SHA-256 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| AppleCLCD2 vtable | `0xfffffff007e7aab0` |
| IOMobileFramebufferAP vtable | `0xfffffff00802ded0` |
| Common `+0xa10` target | `0xfffffff009aadc68` |

The symbol-backed vtable scan shows that the AppleCLCD2, IOMobileFramebufferAP,
IOMobileFramebufferShim, and UnifiedPipeline2 vtables all use the common
`+0xa10` target `0xfffffff009aadc68`. This is a vtable identity result from
the shipped kernelcache, not a guess based on a symbol name.

## Common `+0xa10` helper

The common target performs these operations:

```text
ldr     x16, [x0]              ; load the object's vtable
autda   x16, x17               ; authenticate it
add     x16, x16, #0x8b0       ; select the provider slot
ldr     x8, [x16]
add     x2, sp, #4              ; pointer to the saved x1 value
mov     x4, sp                  ; local fixed word at [sp] = 0xAAAAAAAA
mov     w1, #0x41343436         ; fixed ASCII value "A446"
mov     w3, #0xc                ; fixed length: 12 bytes
mov     w5, #4                  ; fixed selector/format value
blraa   x8, x16                 ; invoke the object's +0x8b0 provider
```

The incoming `x1` is saved and passed to the provider, but the length in `w3`
is fixed by this helper. The helper does not copy from `x1`, use `x1` as a
kernel address, or allow the caller to replace the fixed length.

## AppleCLCD2 `+0x8b0` provider

The AppleCLCD2 vtable resolves slot `+0x8b0` to
`0xfffffff008eb7a30` in `com.apple.driver.AppleMobileDispH14P-DCP`:

```text
ldr     x0, [x0, #0x5e28]
cbz     x0, 0x...              ; return 0xe00002d8 when absent
mov     w6, #0
b       0xfffffff008ecf088    ; authenticated-import stub
```

The provider loads a fixed object field at `client + 0x5e28`. It does not
replace the caller's `x1`, `x2`, `x3`, or `x4`. The downstream authenticated
import resolves in the 24A446 kernelcache to the DCP message routine beginning
at `0xfffffff009ab3ac0`.

## Downstream length gate

The first instructions of the resolved downstream routine are:

```text
cmp     w3, #0x4c
b.hs    valid_length
mov     w0, #0xe00002c2
b       return
```

The AppleCLCD2 route supplies `w3 = 0xc`, so the comparison always takes the
short-input return. The routine returns `0xe00002c2` before it dereferences
the supplied `x1` buffer, computes a destination, copies a caller value, or
dispatches the message. The first memory operations that copy a message record
are located only on the `w3 >= 0x4c` path, which this provider cannot reach.

This closes the exact 24A446 AppleCLCD2 `+0xa10` → `+0x8b0` → downstream
message route as a direct arbitrary-R/W sink. It does not establish that the
same slot has identical provider behavior in 24B156 or 24C5037i; those builds
remain separate static inputs.

## Verdict

**Clean static negative for arbitrary kread, kwrite, or controlled DMA in the
24A446 AppleCLCD2 `+0xa10` provider route.** The common helper fixes the
downstream message length to 12 bytes. The AppleCLCD2 provider supplies a
fixed client field and fixed `w6 = 0`. The resolved message routine rejects
the fixed 12-byte length before touching the incoming buffer or a kernel
destination.

This closes this exact provider route only. The known selector-27 zero-range
DMA-mapping failure remains a denial-of-service result, and the 24B156/27.3
provider implementations, privileged/non-app callers, and other DCP virtual
slots remain later-investigation items. No device test was justified because
the static gate rejects before the data path and flashing is prohibited.

