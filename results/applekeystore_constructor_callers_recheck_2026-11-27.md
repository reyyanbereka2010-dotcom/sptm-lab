<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the two matching
        AppleSEPKeyStore 0x8000 constructor families, vectorized direct-BL
        census over __TEXT_EXEC, exact com.apple.kernel LC_FUNCTION_STARTS,
        and bounded callsite disassembly.
[OUTPUT]: records the immediate callers and input-register contract for the
          parser-facing 0x8000 record constructors.
[POS]: host-only constructor-provenance receipt for the AppleSEPKeyStore
       parser lead. It narrows immediate caller control without claiming an
       app-reachable OOB, disclosure, kread, or kwrite.
-->

# AppleSEPKeyStore constructor caller recheck — 2026-11-27

Date: 2026-11-27  
Baseline: iOS 27.0.1 build `24A446`  
Comparison: iOS 27.2.1 build `24B156`  
Mode: host-only static analysis; no device operation

## Scope

The earlier record-provenance receipt found two matching `0x8000` record
constructors per build. This receipt answers the narrower question: which
direct callers invoke those constructors, and what is in `x0` at each direct
call boundary?

The census uses a vectorized scan of the outer `__TEXT_EXEC` segment for
four-byte-aligned direct `BL` instructions. Containing functions come from the
exact `com.apple.kernel` `LC_FUNCTION_STARTS` list. The disassembly below is
limited to the constructor callsites and nearby argument setup.

## Direct caller census

| Build | Constructor | Direct callsites | Containing caller functions |
|---|---|---:|---|
| 24A446 | `0xfffffff00a73d198` | 4 | `0xfffffff00a445078`, `0xfffffff00a70dda4`, `0xfffffff00a70e658` |
| 24A446 | `0xfffffff00a73e48c` | 2 | `0xfffffff00a73d198` |
| 24B156 | `0xfffffff00a780750` | 4 | `0xfffffff00a4860fc`, `0xfffffff00a7512b4`, `0xfffffff00a751b68` |
| 24B156 | `0xfffffff00a781a44` | 2 | `0xfffffff00a780750` |

The exact callsites are:

| Build | Constructor | Callsite | Immediate `x0` setup |
|---|---|---|---|
| 24A446 | `0xfffffff00a73d198` | `0xfffffff00a445114` | `mov x0, sp` |
| 24A446 | `0xfffffff00a73d198` | `0xfffffff00a70df28` | `add x0, sp, #0x30` |
| 24A446 | `0xfffffff00a73d198` | `0xfffffff00a70e930` | `add x0, sp, #0x68` |
| 24A446 | `0xfffffff00a73d198` | `0xfffffff00a70ea00` | `add x0, sp, #0x68` |
| 24A446 | `0xfffffff00a73e48c` | `0xfffffff00a73d6c8` | `mov x0, x21` |
| 24A446 | `0xfffffff00a73e48c` | `0xfffffff00a73dbb8` | `mov x0, x21` |
| 24B156 | `0xfffffff00a780750` | `0xfffffff00a486198` | `mov x0, sp` |
| 24B156 | `0xfffffff00a780750` | `0xfffffff00a751438` | `add x0, sp, #0x30` |
| 24B156 | `0xfffffff00a780750` | `0xfffffff00a751e40` | `add x0, sp, #0x68` |
| 24B156 | `0xfffffff00a780750` | `0xfffffff00a751f10` | `add x0, sp, #0x68` |
| 24B156 | `0xfffffff00a781a44` | `0xfffffff00a780c80` | `mov x0, x21` |
| 24B156 | `0xfffffff00a781a44` | `0xfffffff00a781170` | `mov x0, x21` |

## Input contract

The four stack-backed callsites pass a stack address in `x0`. The two
`0xfffffff00a73e48c`/`0xfffffff00a781a44` callsites pass an existing internal
record in `x21`. None of the twelve direct callsites loads `x0` from an
external-method argument register or from the AppleSEPKeyStore descriptor
helper at the immediate constructor boundary.

The constructor bodies then read the template fields from the internal record
passed in `x0`:

```asm
24A446  0xfffffff00a73d1cc  ldr x19, [x0, #8]
24A446  0xfffffff00a73d1d0  ldr x22, [x0, #0x20]
24A446  0xfffffff00a73d1d4  ldr x23, [x0, #0x30]
24B156  0xfffffff00a780784  ldr x19, [x0, #8]
24B156  0xfffffff00a780788  ldr x22, [x0, #0x20]
24B156  0xfffffff00a78078c  ldr x23, [x0, #0x30]
```

At the allocation sites, both builds pass an immediate `0x8000` size to the
allocator helper. The new record receives `+0x50` and `+0x40..+0x4f` from the
internal template, while the final `+0x40` value is synthesized from the new
record address. This confirms the earlier fixed-size and immediate-source
observations at one additional caller boundary.

## Non-text pointer census

To check the alternate direct-data entry form, the non-text segments were
scanned for 64-bit encoded pointers whose low 32 bits decode to the file
offset of either constructor. The scan covered 14,600,813 non-text qwords in
24A446 and 14,613,696 in 24B156.

| Build | Constructor pointer references | Control observations |
|---|---:|---|
| 24A446 `0xfffffff00a73d198` / `0xfffffff00a73e48c` | 0 / 0 | The same scan recovered the expected parser pointer in AMFI `__DATA_CONST` and one core wrapper pointer. |
| 24B156 `0xfffffff00a780750` / `0xfffffff00a781a44` | 0 / 0 | The same scan recovered the expected parser pointer in AMFI `__DATA_CONST`; no constructor pointer was present. |

This is a negative for the scanned encoded raw-pointer form. It does not
classify vtable slots, authenticated pointers with a different encoding, or
computed dispatch that does not leave a matching non-text pointer.

## Verdict

| Question | Verdict |
|---|---|
| Is the matching constructor allocation size caller-controlled? | **Clean negative at the reviewed boundary.** Both builds pass immediate `0x8000`. |
| Do direct constructor callers pass descriptor pointers directly? | **No direct path observed.** They pass stack-built or existing internal records. |
| Is either constructor referenced by the scanned encoded non-text pointer form? | **No.** Zero references per constructor per build. |
| Does this close the parser source-capacity or lifetime question? | **No.** Upstream template influence, ownership, lifetime, indirect dispatch, and parser table-span validation remain OPEN. |
| Does this demonstrate an app-reachable OOB, disclosure, `kread`, or `kwrite`? | **No.** |

This receipt narrows immediate constructor provenance. It is not a global
reachability proof because virtual dispatch, computed dispatch, upstream object
construction, and complete object lifetime remain outside this bounded census.

No exploit code, device trigger, install, reboot, restore, flash, or firmware
operation was performed.

