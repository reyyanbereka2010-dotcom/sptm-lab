<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the IOSurface OOL-consumer receipt, and the regular IOSurfaceRootUserClient dispatch table.
[OUTPUT]: records the selector-wide direct-sink review for the remaining app-openable variable-size OOL consumers.
[POS]: host-only COW/OOL contract evidence; it separates confirmed kernel-context consumers from direct kernel R/W sinks and leaves indirect parser contracts open.
-->

# IOSurface OOL selector sweep — 2026-11-27

Date: 2026-11-27  
Scope: iOS 27.0.1 (24A446) versus iOS 27.2.1 (24B156)  
Mode: host-only static analysis. No device test, install, reboot, restore, or
flash was performed.

## Build pins

| Build | Kernel SHA-256 |
|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The review covers the regular, app-openable IOSurfaceRootUserClient selectors
`0`, `9`, `10`, `11`, `24`, `46`, `47`, `48`, and `54`. Selector `26` has a
separate helper-boundary receipt. Selector `50` rejects the OOL descriptor and
is outside this consumer set.

## Selector results

| Selector | 24A446 handler / parser | 24B156 handler / parser | Direct-sink verdict |
|---:|---|---|---|
| 0 | `0xfffffff009c5f1e4` → `0xfffffff009c614e4` | `0xfffffff009c9b3cc` → `0xfffffff009c9d6cc` | Consumer confirmed; no direct caller-selected kernel R/W sink. |
| 9 | `0xfffffff009c5f484` → `0xfffffff009c62d10` | `0xfffffff009c9b66c` → `0xfffffff009c9eef8` | Consumer confirmed; no direct mapped-input store or caller-selected kernel destination. |
| 10 | `0xfffffff009c5f59c` → `0xfffffff009c62e90` | `0xfffffff009c9b784` → `0xfffffff009c9f078` | Consumer confirmed; output source and destination are internal/object-derived at the reviewed boundary. |
| 11 | `0xfffffff009c5f7ac` → `0xfffffff009c63318` | `0xfffffff009c9b994` → `0xfffffff009c9f500` | Consumer confirmed; fixed-record output targets the caller output slot, not a kernel address. |
| 24 | `0xfffffff009c5fc18` → `0xfffffff009c63eb8` | `0xfffffff009c9be00` → `0xfffffff009ca00a0` | Consumer confirmed; no direct mapped-page write-back or caller-selected kernel destination. |
| 46 | `0xfffffff009c603d0` → `0xfffffff009c64cdc` | `0xfffffff009c9c5b8` → `0xfffffff009ca0ec4` | Consumer confirmed; result writes to the internal arguments result slot. |
| 47 | `0xfffffff009c60534` → `0xfffffff009c64ec8` | `0xfffffff009c9c71c` → `0xfffffff009ca10b0` | Consumer confirmed; direct parser stores are local or object-state stores, not caller-selected kernel R/W. |
| 48 | `0xfffffff009c6064c` → `0xfffffff009c651c4` | `0xfffffff009c9c834` → `0xfffffff009ca13ac` | Consumer confirmed; no direct mapped-input store or caller-selected kernel destination. |
| 54 | `0xfffffff009c608b4` → `0xfffffff009c63154` | `0xfffffff009c9ca9c` → `0xfffffff009c9f33c` | Consumer confirmed; the reviewed object-field store is internal, not a mapped-input write-back. |

## Common wrapper evidence

Each reviewed handler loads the OOL descriptor from the external-method
arguments, maps it read-only into the kernel task, obtains the mapped address
and length, and passes those values to a selector-specific parser. The direct
stores observed in the wrappers and first parser layer target stack locals,
internal object fields, or the standard caller-output slot. No reviewed path
forms a caller-selected kernel destination from the mapped input.

The selector-specific parsers contain indirect object or virtual calls. Those
contracts are not fully resolved by this sweep. Their presence keeps the
broader COW impact question OPEN; it is not evidence of a kernel read/write
primitive.

## Verdict

**Confirmed kernel-context consumers, clean direct-sink negatives.** The nine
reviewed selectors accept app-reachable variable-size OOL input and parse it in
kernel context. None provides a statically demonstrated arbitrary kernel read,
arbitrary kernel write, mapped-page write-back, or direct kernel disclosure.
The remaining indirect parser/object contracts and the broader COW impact
question stay OPEN.
