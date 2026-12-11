# AppleSEPKeyStore blob-consuming selectors — 24B156 recheck

<!--
[INPUT]: pinned 24A446 and 24B156 AppleSEPKeyStore __text sections, the
         selector dispatchers, the shared blob helper, the blob factory, the
         output-size helper, and the selector-specific static review.
[OUTPUT]: records the clean outer inline-boundary result and the unresolved
          out-of-line descriptor and downstream blob-parser scope.
[POS]: bounded AppleSEPKeyStore dataflow record for the kern-rw campaign. It
       does not claim that an unresolved parser path is safe or vulnerable.
-->

Date: 2026-11-27  
Target: iPhone14,6, iOS 27.2.1 build 24B156  
Baseline: iOS 27.0.1 build 24A446  
Mode: host-only static review; no MiPhone I/O

## 1. Pinned artifacts

| Build | Artifact | SHA-256 |
|---|---|---|
| 24A446 | lab/kc/kernel-24A446.decompressed | 786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71 |
| 24B156 | .analysis/27.2.1_24B156/kernel-24B156.decompressed | 7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4 |

## 2. Dispatch and coverage

Both builds use the same normalized selector-dispatch structure. The range
check covers 169 selector slots. The blob-consumer census contains 35 selector
entries. Selectors 0, 1, and 16 were separately reviewed and do not consume
structureInputSize at the handler boundary.

The shared helpers are:

| Helper | 24A446 | 24B156 |
|---|---:|---:|
| Generic blob helper | 0xfffffff00915c5a8 | 0xfffffff009195798 |
| Blob factory target | 0xfffffff00919cb1c | 0xfffffff0091d5eac |
| Output-size helper | 0xfffffff00915c8b8 | 0xfffffff009195aa8 |

## 3. Inline pointer and length flow

The generic helper loads the argument fields at offsets +0x30, +0x38, and
+0x40. On the inline path, it forwards the input pointer and input length to
the common factory after rejecting a zero length. The reviewed boundary does
not write into a fixed-size kernel record and does not perform kernel-address
arithmetic.

The output-size helper selects a constant record field offset, compares the
existing size with the helper-produced size, and stores the result. The
reviewed indexed store is not indexed by structureInputSize, a blob length,
or a caller-selected array index.

## 4. Unresolved paths

The out-of-line descriptor path passes a fixed 0x1000 value into indirect
descriptor operations. The descriptor method semantics and its downstream
destination contract were not fully resolved.

Selectors 101, 162, and 168 contain multiple shared-helper callsites. The
first downstream parser, internal length fields, destination allocations, and
all length-to-capacity relations were not fully localized.

These paths remain OPEN. They are not clean negatives because an unresolved
indirect target or unproven length relation cannot be treated as safe.

## 5. Scoped verdicts

| Scope | Verdict | Reason |
|---|---|---|
| Selector dispatcher | CLEAN_NEGATIVE | No direct +0x30, +0x38, or +0x40 field use creates an address-selected backend. |
| 35 handlers at the generic-helper boundary | CLEAN_NEGATIVE | The handlers forward the argument object to the same shared helper. |
| Inline pointer/length boundary | CLEAN_NEGATIVE | No fixed-size destination, caller-selected kernel source, or caller-selected kernel destination was observed. |
| Output-size helper | CLEAN_NEGATIVE | The reviewed indexed store uses a constant-selected internal field and a bounds comparison. |
| Out-of-line descriptor path | OPEN | Indirect descriptor semantics and destination capacity are unresolved. |
| Selectors 101, 162, and 168 downstream parsing | OPEN | Multiple callsites and internal length relations remain unresolved. |
| Arbitrary kread/kwrite | NOT DEMONSTRATED | No caller-selected address or value was observed at the reviewed boundary. |

No clean positive was found in this bounded review. The OPEN rows must remain
open until their indirect targets and length contracts are proved or falsified.

## 6. Tooling and device boundary

The review used the pinned arm64e kernelcaches and the installed static
disassembly tooling. No device I/O, install, flash, restore, update, reboot,
or exploit construction occurred.

The pre-review and post-review checker is:

    /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios

The pre-review result was exit 0, with 21/66 known tools present and 4/5
iOS tools present. plutil, codesign, otool, and lipo were present;
class-dump was missing. No tooling was installed. The post-review result was
also exit 0, with the same 21/66 and 4/5 counts.

