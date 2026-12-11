# Copy-on-read is enabled by default on the device build — CVE-2026-112576 lead

Date: 2026-11-27
Builds: **A = 24A446 / iOS 27.0.1 / xnu-13432.2.10~2 (the device, vulnerable)** vs
**B = 24B119 / iOS 27.2.0 / xnu-13432.42.3~28 (post-fix)**, cross-checked against 24B156 (27.2.1).
Status: **fix localised and the pre-fix path shown to be live and default-enabled.** NOT yet a
primitive — the mechanism below is a hypothesis with cited code, not a demonstrated effect.

## What is established (my own verification, not a subagent report)

1. **The copy-on-read decision inside `vm_fault_enter` was rewritten.** In A the predicate is
   `0xfffffff00a2fb630` (called from `vm_fault_enter` at `0xfffffff00a2f423c`); in B it is
   `0xfffffff00a337720`, called from two sites. Guard chains match; B adds a third condition:

```
A 0xfffffff00a2fb630:  <cbz x1>  <cmp x2,x1; b.eq>  <ldrb [x2+0x75]; tst #0x14; b.ne>  <ldrb [x2+0xa8]; tbnz #0>
                       → full path → returns the GLOBAL at 0xfffffff00ad408e0
B 0xfffffff00a337720:  <cbz x2>  <cmp x3,x2; b.eq>  <ldrb [x3+0x75]; tst #0x14; b.ne>  <ldrb [x3+0xa8]; tbz #0>
                       + cmp x1, #0xfffffff00add8c50 ; b.eq full path      ← NEW: object identity
                       → returns 1 only for that object
```

2. **The A global is 1 in the shipped image** — read straight out of `com.apple.kernel/__DATA`,
   fileoff `0x3d3c8e0`: bytes `01 00 00 00 00 00 00 00`, i.e. **the copy-on-read path is enabled at
   boot with nothing needing to set it.** In B the corresponding object is zero-initialised and the
   added identity check gates the path. So the behaviour that 27.2 removed was **active by default
   on the device**.

3. **Only reads, no writes, to that global in kernel text** (whole-image `adrp`+offset scan, after
   fixing three false-zero bugs in my own scanner — see below): two readers, one inside
   `vm_fault_enter` (`0xfffffff00a2f36e4`) and one inside the predicate itself
   (`0xfffffff00a2fb68c`). It is a policy flag set at boot, not a per-object state.

4. **The deleted guard** — the string `External objects are not implemented for CoW. %p %i %i %llx
   %llx @%s:%d` occurs once in A (referenced at `0xfffffff00a2fb214` in `vm_fault_page`) and
   **zero times in both B and 24B156**. 27.2 added `vm_object_get_locked_copy` /
   `vm_page_push_to_copy` (structural matches to the macOS KDK) into `vm_fault_page` /
   `vm_object_update`, i.e. it implemented the case that A merely panicked on.

5. **Reachability:** the site is `vm_fault_enter`, run on **every page fault**. Any app reaches it by
   ordinary `mmap` (197) + `fork` (2) / second mapping, then *reading* a page found down a COW
   shadow chain. The fault itself arrives via the Mach VM fault trap, not a BSD syscall.

## The hypothesis (NOT yet demonstrated)

"Copy on read" makes a COW page be copied when it is only *read*. The advisory wording is
"An app may be able to cause **unexpected changes to copy-on-write memory**", and 27.2's fix both
restricts the decision to a single specific object and implements the previously-panicking external
case. The natural reading is that on 27.0.1 the copy-on-read path could be taken for objects where
copying on read is wrong, causing a change to memory the faulting process should not be able to
change — a **write-shaped effect on shared/COW memory** rather than a mere perf difference.

That reading is *consistent* with all five facts above but is **not proven by them**. To promote it
to a finding, one of these must be shown:
- what the copy-on-read full path does to the *source* (shared) page — does it mark it dirty, move
  it, or write through to the backing object?
- whether the effect is visible to another process sharing that object (that is the difference
  between a bug and a curiosity);
- a minimal app-side sequence that reaches the path and observes the change.

## Hypothesis killed: `cow_defeatured` is NOT the fix

A promising-looking clue turned out to be pre-existing, and the evidence is a one-line grep:

| kernel | `cow_defeatured` strings | old CoW panic |
|---|---|---|
| 24A446 (27.0.1, device / vulnerable) | **3** | 1 |
| 24B119 (27.2.0) | **3** | 0 |
| 24B156 (27.2.1) | **3** | 0 |
| 24C5037i (27.3.0) | **3** | 0 |

Identical count in all four, including the vulnerable build — so this machinery predates the fix. What
the iOS kernels actually contain is **telemetry only**:

```
vm_cow_defeated_telemetry.c
event_idx < VM_COW_DEFEATURED_GUARD_COUNT
site.vm_cow_defeatured_guard_count_s
```

macOS 27.2 additionally carries the *enforcement* side — `vm_map_cow_defeatured_enforce`,
`vm_cow_defeatured_soft_report_limit`, `imgact_cow_defeatured_enablement_override` — which iOS does
not. So: a COW-defeaturement policy exists in macOS and an iOS counter exists in both builds, and
neither is the 27.2 change for this CVE. The **copy-on-read predicate rewrite remains the primary
candidate**; this lead is withdrawn.

(Kept in the record because the next session will otherwise rediscover the same symbol family, assume
it is the fix, and repeat this detour.)

## MECHANISM FOUND (source-grounded): the protection is skipped for any code-signed object, while the comment says it should also require cs_enforcement

The subagent's INCONCLUSIVE asked for exactly one fact: whether the pre-fix path leaves a privileged
process relying on an untrusted object (write-shaped) or merely panics (DoS). **The source answers it.**
`~/sptm-resources/lab/tmp_work/xnu-12377.121.6/osfmk/vm/vm_fault.c` (lines ~6886-6924) holds the
pre-extraction form of the decision, and the binary's guards match it field for field
(`pager_trusted`, `code_signed`, the global, `current_proc_is_privileged`):

```c
if (!need_copy &&
    !fault_info->no_copy_on_read &&
    m != VM_PAGE_NULL &&
    VM_PAGE_OBJECT(m) != object &&
    !VM_PAGE_OBJECT(m)->pager_trusted &&
    vm_protect_privileged_from_untrusted &&
    !VM_PAGE_OBJECT(m)->code_signed &&        /* <-- tests ONLY code_signed */
    current_proc_is_privileged()) {
        /*
         * We found the page we want in an "untrusted" VM object down the shadow
         * chain.  Since the target is "privileged" we want to perform a
         * copy-on-read of that page, so that the mapped object gets a stable copy
         * and does not have to rely on the "untrusted" object to provide the same
         * contents if the page gets reclaimed and has to be paged in again.
         *
         * Special case: if the mapping is executable and the untrusted object is
         * code-signed AND THE PROCESS IS CS_ENFORCED, we do not copy-on-read
         * because that would break code-signing enforcement expectations ... and
         * we can rely on code-signing to re-validate the page if it gets evicted
         * and paged back in.
         */
        vm_copied_on_read++;
        need_copy_on_read = TRUE;
        need_copy = TRUE;
} else {
        need_copy_on_read = FALSE;
}
```

**The comment states a two-part condition — "code-signed **and the process is cs_enforced**" — and the
code implements only the first part.** The `code_signed` term alone diverts *every* code-signed object
into the `else` branch and disables copy-on-read for it, with no test of whether the code-signing
re-validation the comment leans on is actually in force for that process.

### Why that is security-relevant rather than a DoS

The protected asset is a **privileged** (platform) process's view of a page that lives in an
**untrusted** process's object. The whole mechanism exists because the untrusted object can change
what that page contains (reclaim + repage). Copy-on-read is what gives the privileged process a
*stable copy*. Skip it, and the privileged process keeps depending on the untrusted object — which the
attacker owns. Where the comment's second condition fails, the "we can rely on code-signing to
re-validate" escape hatch is not actually there, so **the attacker controls bytes the privileged
process will see** — "unexpected changes to copy-on-write memory", and an attacker-influenced-memory
condition in a privileged process.

## CORRECTION + verified control flow: on iOS the fix is the KERNEL-PMAP escape, not cs_enforcement

The paragraph above claiming 27.2 "adds a `cs_process_enforcement_enable` check for code-signed
objects" is correct for **macOS** but **wrong for iOS**, and it has been verified by reading both iOS
predicates directly:

**A (`0xfffffff00a2fb630`) — the code-signed test fires before anything else can rescue the fault:**

```
ldrb w9, [x2, #0x75] ; tst w9, #0x14 ; b.ne → return 0     ; pager_trusted|internal
ldrb w9, [x2, #0xa8] ; tbnz w9, #0    → return 0            ; code_signed → NO copy-on-read, always
   … full path (below) …
   ldr x16, [x17, #0x58]! ; autda x16, x17                  ; map->pmap, PAC-authenticated
   adrp/adr x9 = 0xfffffff00ad940b90 ; cmp x16, x9          ; == &kernel_pmap_store ?
```

The kernel-pmap test **exists in A but is unreachable for code-signed objects**, because the
`tbnz` above returns 0 first.

**B (`0xfffffff00a337720`) — the kernel-pmap test is hoisted so it rescues code-signed objects:**

```
ldrb w8, [x3, #0xa8] ; tbz w8, #0 → full path                ; NOT code_signed → full path
adrp/add x8 = 0xfffffff00add8c50 ; cmp x1, x8 ; b.eq → full path   ; code_signed AND pmap==kernel_pmap_store → full path
mov w8, #0 ; return 0                                         ; everything else still skipped
```

So the iOS fix is: **a code-signed object faulted through the kernel pmap must take copy-on-read
anyway.** The macOS 27.2 twin additionally tests `cs_process_enforcement_enable` and a pmap field; the
iOS build compiles to the kernel-pmap escape alone (enforcement-enabled is a constant policy there).

### What the bug therefore is, concretely

The unprotected case is a **kernel-context fault on an app-owned, code-signed object**: the kernel maps
the app's memory (e.g. an OOL descriptor in a `mach_msg` to a kernel-thread receiver, or IOKit wrapping
a client's OOL structure input as a `kIOMemoryMapCopyOnWrite` `IOMemoryDescriptor`), the page is not yet
materialised, and the fault resolves down the copy chain to the app's object. Pre-fix, no copy-on-read
is taken, so **the kernel keeps depending on the app's object for those page contents** — and the app
can change that backing (it owns the file), so the kernel observes attacker-changed bytes.
27.2 forces the stable copy exactly there. Attacker-side sequence and residual: see
`results/sub_cow_attacker_side_2026-11-27.md`.

### What is NOT yet established

- The source read is `xnu-12377.121.6` (an older train), not the device's `xnu-13432.2.10`. The
  **binary guards match**, which is why this reading is credible, but the device's exact condition set
  (e.g. whether `no_copy_on_read` can be set per-fault by a caller) has not been re-derived from the
  device image beyond the predicate's guard chain.
- The **attacker side** is unsolved: what app-reachable operation puts a page from an attacker-owned
  object down a *privileged* process's shadow chain, with the object code-signed but enforcement
  absent? Without that, this is a mechanism, not a trigger.
- No device confirmation is possible while the phone is unavailable.

## Instrument honesty note

Finding (3) required a scanner I had to fix **three times**, each bug producing a confident
"0 references" for an address that demonstrably is read:
1. capstone returns the `adrp` immediate **signed** (`-0xff52c0000` for `0xfffffff00ad40000`);
2. the `adrp` map was keyed by register *id* but looked up by register *name*;
3. a linear `Cs.disasm()` sweep **desyncs at the first undecodable word** and silently skips the
   rest of the region — must use `lab/arm64_sweep.py:disasm_all()`.
The lab's existing `adrp_refs.py` does not find this reference either (it only matches `adrp`+`add`
pairs, not `adrp`+`ldr [reg,#off]`), which is why the global looked unreferenced at first.
**Tool: `lab/kc/va_xrefs.py`.** Do not trust a zero from a scan that has not been validated against a
site you already know exists.
