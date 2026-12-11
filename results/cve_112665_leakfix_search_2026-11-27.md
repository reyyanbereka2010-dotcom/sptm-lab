# CVE-2026-112665 — layout-disclosure fix search (RW-relevant filter applied)

Date: 2026-11-27
Scope asked for: only vulnerabilities that lead to kernel access or a read/write primitive.
DoS-class rows explicitly excluded by instruction.

## Why 112665 and not the four "never examined" ones

Advisory wording, Kernel bucket (authoritative list: `results/kernel_cve_list_authoritative_2026-11-24.json`):

| CVE | Impact wording | RW-relevant? |
|---|---|---|
| 112516 | "unexpected system termination" — UAF | **No — termination-worded** |
| 112698 | "unexpected system termination" — improved memory handling | **No — termination-worded** |
| 112501 | "unexpected system termination" — race condition | **No — termination-worded** |
| 112624 | privacy bypass | **No — no memory-corruption signal** |
| **112665** | **"an app may be able to determine kernel memory layout"** — info disclosure | **Yes — this is the read/leak half** |

So the four scheduled for audit are all out under the stated filter, and the live target is
**112665**: a kernel-layout disclosure is the prerequisite every chain in this repo has been
missing (`target proof: CLOSED`, `kread backend: NONE`).

## Method

An uninitialised-memory-disclosure fix has a distinctive shape: the fixed build **clears a
local struct before filling or returning it**, so padding bytes stop carrying stale kernel
pointers. Searched the whole A→B kext delta
(`results/kext_delta_scan_a446_b119_2026-11-25.json`, 255 kexts, 968 candidates carrying any
new store) for that signature with `lab/kc/leakfix_filter.py`:

- filter: a candidate whose `added_store` contains **>= 2 stores of `wzr` into `[x29, #-...]`**
  (frame-relative locals), i.e. newly added stack-frame zeroing.

## Result — one candidate, and it does not survive inspection

```
com.apple.driver.AppleH11ANEInterface
   A 0xfffffff008940f38 -> B 0xfffffff00896dea4    insns 85 -> 1273   ratio 0.05
   added stack zeroes: 10  (e.g. sturb wzr,[x29,#-0xc8], [x29,#-0xb4], [x29,#-0xac], [x29,#-0xa0])
```

**This is a function-pairing artifact, not a fix.** Disassembly of both sides:

- **A** `0xfffffff008940f38` — 85 instructions, `sub sp,sp,#0x40`; body
  `pacda x16, x17 ; str x16, [x0]` with `movk x17, #0x282, lsl #48` — an object/vtable
  initialiser that PAC-signs a pointer into `[x0]`.
- **B** `0xfffffff00896dea4` — 1273 instructions, `stp x28,x27,[sp,#-0x60]!` + `sub sp,sp,#0x1c0`
  (frame 0x220), reads `[x1,#0x88]` and `[x1,#0x78]` — an unrelated, much larger function.

These are different functions. The delta matcher paired them because its similarity key is
mnemonic-multiset based; at `ratio 0.05` the pairing is not meaningful. The ten "added
zeroes" belong to B's own frame, not to a change in A's behaviour. **Rejected.**

No other candidate in the corpus matched the >=2 stack-zero signature.

## Verdict

**No disclosure-fix signature found by this method.** The stack-zeroing heuristic over the
whole fileset delta yields zero genuine candidates. This does not prove 112665 is unfixed or
unlocalizable; it means this particular shape — the cheapest and most common form of an
uninitialised-disclosure fix — is not present in the delta, so the fix for 112665 (if it is
in these kexts at all) takes a different form, most likely in the **core kernel**, which is
where this row has always been blocked:

`com.apple.kernel` is stripped (`nsyms=0`). Every artifact in this repo that has tried to
pin a core-kernel CVE names the same blocker. Localising 112665 needs symbols/DWARF/source
for the arm64e iOS core kernel — the macOS KDK in this lab supplies names for *kexts* only
(42,123 transferred names), and its core kernel is x86_64-symbolic / arm64e-symbol-less.

## What would change this

1. A KDK whose core kernel carries arm64e symbols, or matching XNU source — then the 87
   escalated + 182 unresolved core-kernel rows become separable per function.
2. An external writeup naming the 112665 site.
3. A different heuristic targeted at "field left uninitialised then copied out" — i.e.
   functions reachable from `copyout`/`copyoutstr`/`sysctl`/`ioctl` paths where B adds any
   field initialisation. This is a reachability-constrained search, not a mnemonic filter,
   and would need the inter-procedural machinery that does not exist here yet.
