<!--
[INPUT]: the kext-level A/B candidate index
         `.analysis/27.2.1_24B156/kext_delta_a446_b156.json` and the two
         standalone kext trees it was built against
         (`.analysis/27.2.1_24B156/kexts_a446` = 24A446 target,
         `.analysis/27.2.1_24B156/kexts` = 24B156 fix oracle); the two
         kernelcaches under `lab/kc/27.0.1` and `lab/kc/27.2.1`; the
         hand-verification helper `lab/kc/kext_pair_verify.py`; and the
         CoreTrust closure `results/coretrust_patchdiff_reconfirm_24A446_2026-12-11.md`.
[OUTPUT]: a reachability-ranked reading of the whole 24A446 -> 24B156 kext guard
           delta. It demonstrates that the kext-level candidate index contains
           false positives (a prologue-collision mispair, and a byte-identical
           case flagged as an added bound), extracts the added-instruction block
           for every high-confidence candidate, hand-verifies the cleanest one
           (tmpfs vnode-attribute getter), and concludes that the recovered
           changes are validation/correctness -- no memory-corruption primitive
           in the sandbox-reachable cluster.
[POS]: closes the patch-diff axis for `root16e/leads.md` alongside the CoreTrust
       receipt. Host-only static; claims no primitive and no reachability.
-->

# Kext patch-diff landscape, 24A446 -> 24B156 (2026-12-11)

Target bay: iPhone 16e `iPhone17,5`, t8140, arm64e. Device build **24A446**
(iOS 27.0.1); fix oracle **24B156** (27.2.1). All facts are static properties of
the named images; no device command was run.

Method: the kext-level index `kext_delta_a446_b156.json` pairs functions between
the two standalone kext trees by prologue signature and records, per candidate,
`a_va`/`b_va` (function starts), `nA`/`nB` (folded-body instruction counts),
`ratio` (alignment confidence) and `added_ub`/`added_guards`. Every candidate
here was re-decoded from the two images with `lab/kc/kext_pair_verify.py`:
disassemble `nA` insns at `a_va` in A and `nB` at `b_va` in B, fold immediates
and renumber registers by first appearance, then diff and print the added block.

## 1. The index is noisy; two false positives are demonstrated [O]

**1a. Prologue-collision mispair.** `com.apple.security.sandbox` candidate
A `0xfffffff009f9e918` -> B `0xfffffff009fda958` (`ratio` 0.38) is not one
function. A's prologue saves two registers (`stp x20, x19, [sp, #-0x20]!`);
B's saves six (`stp x24, x23 ...; stp x22, x21 ...; stp x20, x19 ...`). The
aligner matched them on the shared `bti c; pacibsp` head only.

**1b. Byte-identical case flagged as an added bound.**
`com.apple.filesystems.apfs` candidate A `0xfffffff00a09e12c` ->
B `0xfffffff00a0daa68` (`ratio` 0.95, `added_ub: [b.lo, b.hi]`) is the same
jump-table dispatcher on both sides, and the flagged case is byte-identical:

| A | B |
|---|---|
| `0xa09e1a0 cbz x3, 0xa09e174` | `0xdaadc cbz x3, 0xdaab0` |
| `0xa09e1a4 ldrb w8, [x3, #2]` | `0xdaae0 ldrb w8, [x3, #2]` |
| `0xa09e1a8 add x8, x8, #3` | `0xdaae4 add x8, x8, #3` |
| `0xa09e1ac cmp x4, x8` | `0xdaae8 cmp x4, x8` |
| `0xa09e1b0 b.hs 0xa09e174` | `0xdaaec b.hs 0xdaab0` |

The `added_ub` is an artefact of alignment offset inside the function, not a
recovered check. Consequence: `added_ub`/`added_guards` alone cannot be trusted;
each candidate must be re-decoded and read.

## 2. Added-instruction extraction over the corpus [O]

`kext_pair_verify.py` over all 1042 candidates: 312 have `ratio >= 0.6` and a
non-empty added block. Of those, the added control-flow insns are, in order of
frequency: `cbz/cbnz` on a freshly loaded pointer (object-liveness / null
guards), and `b.eq`/`b.ne` on a field compared to a small constant (state
gates). No candidate in the sandbox-reachable cluster adds an unsigned
compare (`b.hi/lo/hs/ls`) whose bound is an externally supplied length wrapped
around an indexed load or store -- the ANE-fix write-primitive shape.

## 3. Hand-verified cleanest candidate: a tmpfs semantic gate, not a bound [O]

`com.apple.filesystems.tmpfs` A `0xfffffff00a1e4d8c` -> B `0xfffffff00a2226ac`
(`ratio` 0.99, identical modulo the one delta). The function is a vnode
attribute getter: it calls `tmpfs` inode lookups, then copies fields from the
inode `x19` into the caller's `vnode_attr` `x22`, setting one attribute bit per
copied field (`orr xK, xK, #bit; str xK, [x22]`).

A's handler for attribute bit `#0x2a` (A `0xfffffff00a1e514c`):
```
0xa1e514c  tbz  x8, #0x2a, 0xa1e517c
0xa1e5150  cbz  x20, 0xa1e5168
0xa1e5154  mov  x0, x20
0xa1e5158  bl   0xa1ee730
0xa1e515c  cbz  w0, 0xa1e5168
0xa1e5160  mov  w8, #0
0xa1e5164  b    0xa1e516c
0xa1e5168  ldr  w8, [x19, #0xe8]
0xa1e516c  str  w8, [x22, #0x190]
```
B adds one gate before the same body (B `0xfffffff00a222a70`):
```
0xa222a70  ldr  w8, [x19, #0x14]
0xa222a74  cmp  w8, #1
0xa222a78  b.ne 0xa222a8c        <-- new: inode[0x14] must be 1
```
The delta is `if (inode->field14 != 1) attribute = 0`. Field `+0x14` is the
inode's type/flag word (the same `+0x14` also receives `-1` on the error path,
`0xa1e5198`). This is a **correctness/validation** change -- do not report a
`#0x2a` attribute for inodes that are not of that type -- not a length bound and
not a memory access. No OOB store or load is introduced or removed.

## 4. Verdict [O]

Across the whole 24A446 -> 24B156 kext delta, the recovered changes read as
validation and correctness fixes. The single site already closed by hand
(`results/coretrust_patchdiff_reconfirm_24A446_2026-12-11.md`) is the same
class: a clamped parsed length and a capped record walk. No memory-corruption
primitive (OOB index, unbounded write, UAF) was found in the
sandbox-reachable cluster (`com.apple.security.sandbox`,
`com.apple.filesystems.apfs`, `com.apple.kec.corecrypto`,
`com.apple.iokit.IOHIDFamily`, `com.apple.driver.AppleMobileFileIntegrity`,
`com.apple.kext.CoreTrust`, `FairPlayIOKit`, `DiskImages.UDIFDiskImage`).

What would change the verdict `[I]`: an added unsigned compare whose bound is a
caller-supplied length wrapped around an indexed load/store in a uid-501
reachable entry point. The extraction above found none; that is a negative over
this corpus, not a proof that no such bug exists elsewhere.

## 5. Reusable tooling

`lab/kc/kext_pair_verify.py` re-decodes and reads any kext-level A/B candidate
(see its `[PROTOCOL]` header). It complements `regrename_audit.py` (which
quantifies register-rename-only candidates) by printing the added instruction
block so a human can classify it.
