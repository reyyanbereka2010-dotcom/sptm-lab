<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the parser addresses,
        the authenticated-stub/GOT decoder, exact AMFI caller function starts,
        and register-level disassembly at each parser call site.
[OUTPUT]: records the AMFI-to-core-parser caller census and the immediate
          source/length argument contract.
[POS]: host-only reachability and provenance receipt for the shared parser
       bound lead. It does not claim an app-reachable OOB, disclosure, or R/W.
-->

# Shared parser AMFI caller recheck — 2026-11-27

Date: 2026-11-27  
Scope: iOS 27.0.1 (24A446) versus iOS 27.2.1 (24B156)  
Mode: host-only authenticated-stub and register-dataflow review. No device
operation was performed.

## Build pins

| Build | Kernel SHA-256 | Shared parser |
|---|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a7a5fcc` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a7e9a98` |

## AMFI call census

The authenticated-stub/GOT decoder found three direct AMFI-to-parser call
sites in each build:

| Build | Parser call sites | Containing AMFI functions |
|---|---|---|
| 24A446 | `0xfffffff008ed5f60`, `0xfffffff008edef2c`, `0xfffffff008edefe8` | `0xfffffff008ed5ecc`, `0xfffffff008ede674` |
| 24B156 | `0xfffffff008f0e1c0`, `0xfffffff008f171f0`, `0xfffffff008f172ac` | `0xfffffff008f0e12c`, `0xfffffff008f16938` |

The first containing function in each build has five direct callers. The
second has no direct `BL` callers. The direct caller families remain inside
`com.apple.driver.AppleMobileFileIntegrity` through the reviewed depth-two
expansion:

| Build | First parser-containing function callers | Next direct caller families |
|---|---|---|
| 24A446 | `0xfffffff008ed7fec`, `0xfffffff008ed82c4`, `0xfffffff008edab40` | `0xfffffff008ed7dbc`, `0xfffffff008ed8b44`, `0xfffffff008ed96d4` |
| 24B156 | `0xfffffff008f1024c`, `0xfffffff008f10524`, `0xfffffff008f12e04` | `0xfffffff008f1001c`, `0xfffffff008f10da4`, `0xfffffff008f11998` |

No direct core-kernel or AppleSEPKeyStore-kext caller was found for these AMFI
containing functions in the scanned direct-call graph. This does not classify
AMFI vtable or computed dispatch that does not materialize as a direct `BL`.

## Immediate source and length contract

The parser callsites use shared core-kernel authenticated stubs for the
source and length getters:

| Build | Source getter | Span-bound getter (`x1`) | Parser call form |
|---|---|---|---|
| 24A446 | `0xfffffff008efa318` → `ldr x0, [x0, #0x50]` | `0xfffffff008efa3d8` → `ldr x0, [x0, #0x40]` | `x0 = object->+0x50`, `x1 = object->+0x40` |
| 24B156 | `0xfffffff008f325dc` → `ldr x0, [x0, #0x50]` | `0xfffffff008f3269c` → `ldr x0, [x0, #0x40]` | `x0 = object->+0x50`, `x1 = object->+0x40` |

At the three callsites per build, the parser source is therefore obtained from
an internal object field and the parser's numeric span-bound argument is
obtained from a second field of the same object. The callsites do not load
either value directly from an AMFI external-method argument or a caller-owned
pointer. The remaining parser arguments are constants or internal state values
in the reviewed cells.

The parser's register use confirms that `x1` is a byte-span at the parser
interface: it forms `x0 + x1` and compares `x1 - 8` against the indexed table
entry's encoded offset before later record-end checks. This does not make every
`+0x40` field a numeric span. In particular, the matching `0x8000` constructor
family ends with `str (new_object + 0x38), [new_object + 0x40]`, which is
pointer-shaped internal list state. The same field offset therefore does not
prove that the AMFI object was produced by those constructors or that the
constructor output is a parser record.

The AMFI callers also construct and validate stack-backed records around the
parser call. For example, A446 `0xfffffff008ed7fec` passes a stack record to
the first AMFI parser-containing function, while its preceding pointer checks
use authenticated local records and bounded pointer arithmetic. The analogous
B156 function is relocation-equivalent. These observations narrow immediate
caller control; they do not prove the backing allocation capacity or lifetime
for `object->+0x50` through the complete parser call.

## Verdict

**AMFI caller family identified; parser lead remains OPEN.** The shared parser
has an internal object source/span pair at the immediate AMFI boundary, and
the direct caller families stay within AMFI. The existing pre-load table-span
gap remains unresolved. Upstream object construction, source capacity,
ownership, lifetime, and indirect AMFI entry remain open. No confirmed
app-reachable OOB read, kernel disclosure, arbitrary `kread`, or `kwrite` was
demonstrated.

Tool receipt: repository `indirect_calls.py`, exact `LC_FUNCTION_STARTS`
decoding, and `va_disasm.py` register-level disassembly. No install, reboot,
restore, flash, trigger, or exploit construction was performed.
