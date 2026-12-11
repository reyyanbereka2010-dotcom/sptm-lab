<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, exact function-start lists, the AppleSEPKeyStore parser-parent addresses, and the repository's authenticated-stub/GOT decoder.
[OUTPUT]: records the complete direct-BL caller census, the bounded direct caller chain, and the authenticated-stub indirect-entry census for the parser parent.
[POS]: host-only reachability evidence for the AppleSEPKeyStore parser lead; it does not close indirect dispatch, upstream influence, capacity, or lifetime.
-->

# AppleSEPKeyStore parser-parent caller recheck — 2026-11-27

Date: 2026-11-27  
Scope: iOS 27.0.1 (24A446) versus iOS 27.2.1 (24B156)  
Mode: host-only direct-branch census. No device operation was performed.

## Build pins

| Build | Kernel SHA-256 | Parser parent |
|---|---|---|
| 24A446 | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` | `0xfffffff00a7a8bc4` |
| 24B156 | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` | `0xfffffff00a7ec698` |

The parser parent is in the stripped `com.apple.kernel` `__text` region in
both builds. The census scans every four-byte-aligned direct `BL` instruction
in the kernelcache using the build-specific flat VA mapping.

## Direct callers

| Build | Direct caller site | Containing function start | Immediate boundary |
|---|---:|---:|---|
| 24A446 | `0xfffffff00a716968` | `0xfffffff00a712b84` | Internal wrapper passes stack-backed state and object arguments. |
| 24A446 | `0xfffffff00a7dccdc` | `0xfffffff00a7dc9cc` | Internal wrapper passes stack-backed state and object arguments. |
| 24B156 | `0xfffffff00a759e78` | `0xfffffff00a756094` | Relocation-equivalent internal wrapper. |
| 24B156 | `0xfffffff00a8208b4` | `0xfffffff00a8205a4` | Relocation-equivalent internal wrapper. |

The A446 caller at `0xfffffff00a716968` passes the parser-parent inputs from
the surrounding internal state and stack frame. The second A446 caller at
`0xfffffff00a7dccdc` does the same from its own stack-backed operation state.
The B156 sites are the corresponding build-local caller family. No direct
caller site resides in the AppleSEPKeyStore kext section.

## Direct caller-chain extension

A bounded recursive scan followed direct `BL` edges from the parser parent
through depth four. Every resolved containing function remained in stripped
`com.apple.kernel` in both builds:

| Build | Direct chain summary | Boundary result |
|---|---|---|
| 24A446 | Parent → `0xfffffff00a7dc9cc` → `0xfffffff00a7db204` → `0xfffffff00a7dabc0` / `0xfffffff00a7dd18c` → `0xfffffff00a72bf34` | The sibling parent wrapper `0xfffffff00a712b84` has no direct caller. The expanded branch remains core-kernel internal through the bounded depth. |
| 24B156 | Parent → `0xfffffff00a8205a4` → `0xfffffff00a81eddc` → `0xfffffff00a81e798` / `0xfffffff00a820d64` → `0xfffffff00a76f444` | The sibling parent wrapper `0xfffffff00a756094` has no direct caller. The expanded branch remains core-kernel internal through the bounded depth. |

The chain scan is a direct-`BL` graph only. It does not resolve indirect
branches, vtable calls, function-pointer tables, return-address reachability,
or data influence from an external descriptor. The result therefore narrows
the direct caller boundary without proving that the parser is unreachable
from every app-openable path.

## Authenticated-stub indirect-entry census

The repository's `indirect_calls.py` decoder was run against the
`AppleSEPKeyStore` kext in both pinned images. It resolves the fixed
`adrp`/`add`/`ldr`/`braa` stubs and the corresponding GOT call sites. The target
set contains no direct indirect-call edge to the parser, parser parent, either
parent-wrapper call site, or either containing wrapper function:

| Build | Kext indirect call sites | Distinct resolved targets | Direct target hits for the parser family |
|---|---:|---:|---:|
| 24A446 | 1,308 | 119 | 0 |
| 24B156 | 1,309 | 119 | 0 |

The same decoder was then checked against every containing function in the
resolved depth-four chain, not only the parser and immediate wrappers. The
chain-family target set contained 11 A446 addresses and 11 relocation-
equivalent B156 addresses. It produced **zero indirect-entry hits in each
build**.

The checked target family was:

| Build | Parser | Parent | Wrapper family |
|---|---|---|---|
| 24A446 | `0xfffffff00a7a5fcc` | `0xfffffff00a7a8bc4` | `0xfffffff00a716968`, `0xfffffff00a7dccdc`, `0xfffffff00a712b84`, `0xfffffff00a7dc9cc` |
| 24B156 | `0xfffffff00a7e9a98` | `0xfffffff00a7ec698` | `0xfffffff00a759e78`, `0xfffffff00a8208b4`, `0xfffffff00a756094`, `0xfffffff00a8205a4` |

This is a negative only for the decoder's resolved authenticated-stub/GOT
edges, including the resolved direct-chain ancestors. It does not cover virtual calls through object vtables, indirect calls
whose target is computed outside the decoder's fixed forms, or an entry path
that reaches the core-kernel wrappers through a different symbol-equivalent
address.

## Limits of the census

The result closes only the direct-`BL` caller question. It does not cover
indirect calls, vtable dispatch, return-address reachability, or data that an
internal record may inherit from an earlier external input. The parser parent
still receives its source and length through internal record fields, and the
downstream table-entry load still lacks an independently proven table-span
check.

## Verdict

**Reachability narrowed, parser lead remains OPEN.** The direct caller set and
the bounded direct chain are entirely inside the stripped core kernel, and the
resolved AppleSEPKeyStore authenticated-stub edges do not directly target the
parser family in either build. This is not evidence of an arbitrary kernel
read or write. The remaining questions are virtual/other indirect reachability,
upstream template influence, source capacity, and lifetime.

Tool receipt: repository direct-branch scanner, the exact `LC_FUNCTION_STARTS`
decoder, and `lab/kc/indirect_calls.py`. No install, reboot, restore, flash,
trigger, or exploit construction was performed.
