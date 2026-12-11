<!--
[INPUT]: depends on the two iPhone17,5 fileset kernelcaches 23E254 (target)
         and 23F77 (26.5) and 24A446 (27.0.1); the AMFI kext section map from
         /tmp/amfi_diff/amfi_disp.py (parse_kext); capstone from
         /Users/USER/pwnenv; and the named 23E254->23F77 delta artifacts
         (namechain/names_chain.json, names_23F77.json, /tmp/pair_guard.json).
[OUTPUT]: records the corrected stored-pointer base, resolves the owning table
          of the AMFI cert/hash helper 0x8ed40e8 (candidate 3), measures its
          static reachability to an exhaustive negative, refutes the prior
          "missing bound on 23E254" premise, and records that CVE-2026-28951 is
          not localizable inside the kernelcache. Ranks both by reachability
          toward a kernel read/write primitive.
[POS]: per-lead evidence for root16e leads.md row 15 (AMFI cert/hash
       algorithm-index bound) and row 5 / row 13 (CVE-2026-28951). It supersedes
       the reachability premise of findings/coretrust_amfi_signing_delta_23E254_2026-12-03.md
       section 2.2 and the matching sentence in leads.md row 15. Static only and
       claims no primitive.
-->

# Wave 1 - AMFI cert/hash helper owner + CVE-2026-28951 localization (2026-12-04)

Target (fixed): iPhone 16e `iPhone17,5`, t8140, iOS 26.4.1, build **23E254**, arm64e.
Comparison builds (same device model): **23F77** (26.5) and **24A446** (27.0.1).
Analysis host: static, read-only, on the local lab copies. No device command was
run in this pass, so every statement here is a static fact of the named image.

Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 0. Why this pass exists

Lead 15 left two open questions:

1. Reachability of the AMFI cert/hash helper `0xfffffff008ed40e8` - reached only
   through the PAC trampoline `0xfffffff008ed4294`, whose owning table was not
   statically referenced.
2. Localization of `CVE-2026-28951` ("an app may be able to gain root";
   authorization / state management; fixed 26.5 / `23F77`).

This pass answers (1) with an exhaustive negative and re-measures the premise
itself, and answers (2) with a same-device-model delta over the whole kernelcache.

## 1. Ground truth: the stored-pointer base [FACT]

The prior pass decoded AMFI `__const` function pointers as
`base + (w & 0xffffffff)` with `base = 0xfffffff007000000`. That base is wrong by
`0x4000`. The correct base is the kernel `__TEXT` vmaddr, `0xfffffff007004000`.

Proof. The 15-slot run at AMFI `__const` VA `0xfffffff007f3b4b8` decodes to a
function entry under exactly one base:

| slot file off | word | base `0xfffffff007000000` | base `0xfffffff007004000` |
|---|---|---|---|
| `0xf374b8` | `0x8010ecdf01ed00e0` | `0x8ed00e0` = `ldrh w9,[x8,#0x18]` (mid-body) | `0x8ed40e0` = `bti c; b 0x8ed3f80` |
| `0xf374c0` | `0x801065a201ed0294` | `0x8ed0294` = `movk x8,#0xe123,lsl#48` (mid-body) | `0x8ed4294` = `bti c; b 0x8ed40e8` |
| `0xf374c8` | `0x8010665301ecfcb8` | `0x8ecfcb8` = `mov w1,#2` (mid-body) | `0x8ed3cb8` = `bti c; mov x4,x3` |
| ... all 15 | | every target mid-body | every target `bti c` / `pacibsp` |

15 of 15 slots are valid function entries under `0xfffffff007004000` and 0 of 15
under `0xfffffff007000000`. The same base also reports correctly for the
23E254->24A446 pair table, so it is the single fixup base, not a local choice.

## 2. The owning structure of the helper [FACT]

`0xfffffff008ed40e8` (helper) is slot 1 of a contiguous function-pointer run in
AMFI `__const` at VA `0xfffffff007f3b4b8` (file `0xf374b8`). Layout, decoded:

| # | slot VA | target | first insn |
|---|---|---|---|
| 0 | `0xfffffff007f3b4b8` | `0xfffffff008ed40e0` | `bti c; b 0x8ed3f80` (trampoline) |
| 1 | `0xfffffff007f3b4c0` | `0xfffffff008ed4294` | `bti c; b 0x8ed40e8` (**helper trampoline**) |
| 2 | `0xfffffff007f3b4c8` | `0xfffffff008ed3cb8` | `bti c; mov x4,x3` |
| 3 | `0xfffffff007f3b4d0` | `0xfffffff008ed3abc` | `bti c; ldr x0,[x0,#0x18]` |
| 4 | `0xfffffff007f3b4d8` | `0xfffffff008ed3d90` | `bti c; cbz x1,0x8ed3da4` |
| 5 | `0xfffffff007f3b4e0` | `0xfffffff008ed3db8` | `bti c; ldr x0,[x0]` |
| 6 | `0xfffffff007f3b4e8` | `0xfffffff008ed3dc4` | `bti c; mov x2,x1` |
| 7 | `0xfffffff007f3b4f0` | `0xfffffff008ed3dd8` | `bti c; mov x2,x1` |
| 8 | `0xfffffff007f3b4f8` | `0xfffffff008ed3dec` | `bti c; mov x2,x1` |
| 9 | `0xfffffff007f3b500` | `0xfffffff008ed3dac` | `bti c; ldr x0,[x0]` |
| 10 | `0xfffffff007f3b508` | `0xfffffff008ed3ef8` | `pacibsp; stp x22,x21,[sp,#-0x30]!` |
| 11 | `0xfffffff007f3b510` | `0xfffffff008ed39c4` | `bti c; mov x8,x0; mov w0,#0x2505` |
| 12 | `0xfffffff007f3b518` | `0xfffffff008ed3a2c` | `pacibsp; sub sp,sp,#0x30` |
| 13 | `0xfffffff007f3b520` | `0xfffffff008ed3b30` | `bti c; cbz x0,0x8ed3b58` |
| 14 | `0xfffffff007f3b528` | `0xfffffff008ed3ac8` | `bti c; mov x8,x0; mov w0,#0x2507` |

The structure looks like a C++ dispatch table: the run is preceded by
`0xfffffff007f3b490 -> 0x8edcbd8`, `0xfffffff007f3b4a0 -> 0x8ec3cf0`, a null, and
`0xfffffff007f3b4b0 = 0x4`. The helper is reachable in the image **only** through
slot 1's trampoline.

## 3. Static reachability of the helper: exhaustive negative [FACT]

Five independent searches over the whole 23E254 fileset (single ~40 MB file, all
kexts, `KF._regions` -> 3173 sections / 298 `__text`):

1. **Direct branches.** Zero `b`/`bl`/`braa`/`blr` anywhere target
   `0x8ed40e8`, `0x8ed4294`, or `0x8ed40e0`.
2. **Address materialization (`adrp`+`add`).** Across all 298 `__text` regions,
   zero references land in `[0xfffffff007f3b4b8, 0xfffffff007f3b560]`.
3. **`adrp`+`ldr` / `ldur` into the window.** Zero.
4. **Constant materialization (`movz`/`movk` chain).** Widened window
   `[0xfffffff007f3b440, 0xfffffff007f3b600]`: the only in-window references are
   four `add` sites to the **neighbouring** table, never the vtable base:
   `0x8ebda44 add x16,x16,#0x5d0` (-> `f3b5d0`),
   `0x8ec53f0`/`0x8ec5e24`/`0x8ec60c4 add #0x5a8` (-> `f3b5a8`).
5. **Stored pointer (raw bytes).** The stored-pointer low32 of the vtable base,
   `(0xfffffff007f3b4b8 - 0xfffffff007004000) = 0x00f374b8`, occurs **0 times**
   as a 4-byte little-endian word in the whole image; the full 64-bit VA occurs
   0 times. The slot targets' own low32s occur exactly once each - at their own
   slot - so nothing points at them either.

Verdict: the table base and the helper are **not address-taken statically**. The
helper has no direct caller and its dispatch table is unreferenced by any
instruction or stored pointer in the image. Reachability is therefore
**indirect-only and unproven from the image**: the vtable must be installed by a
mechanism outside this fileset (a runtime/hook installer, or a userspace
component). The `braa` through `__bss` seen at `0x8ed429c`
(`ldr x16,[__bss+0xe28]; mov x17,#0xe4fe; braa x16,x17`) is the AMFI hook
pattern; on this image that hook site has no local writer among the searched
references.

Consequence for the lead: the earlier premise that the helper is
"plainly caller-reachable from userland" (delta doc section 2.2) is **not
supported**. Candidate 3 is not a demonstrated signature-path defect.

## 4. Correction: the "missing bound" is present on the target [FACT]

The delta doc section 2.2 claimed 23E254 **lacks** an algorithm-index upper bound
that 24A446 adds (`sub w8,w20,#4; cmp w8,#0x15; b.hs`; require `4<=w20<=0x18`).
Measurement on 23E254 shows the bound is **already present** on the target:

* 23E254 `0x8ed40e8` contains `sub w8,w20,#4; cmp w8,#0x15; b.hs 0x8ed4260` at
  `0x8ed41fc`-`0x8ed4204`.
* 24A446 counterpart `0x920f448` contains the same `4<=w20<=0x18` gate, and
  **adds** `sub w8,w20,#0x1a; cmp w8,#2; b.lo 0x920f568` at `0x920f5c0`.

So the 24A446 change is a **widening** that additionally accepts algorithm ids
`0x1a`/`0x1b` - a feature, not a security fix, matching the calibration in delta
doc section 10. There is no target-side missing bound in this helper.

Net for candidate 3: no reachable path shown (section 3) **and** no missing bound
(section 4). The lead is refuted on both legs and is closed.

## 5. CVE-2026-28951 localization over the same-device-model delta [FACT]

Search 1 - core kernel `com.apple.kernel`, 23E254 -> 23F77 (named delta,
`namechain/names_chain.json` / `names_23F77.json`, `/tmp/pair_guard.json`, 100
verified pairs): no changed or inserted function name matches
`setuid|setreuid|setresuid|setgid|cred|authoriz|kauth|priv|root|entitle|codesign|cs_|sandbox|posix|persona|task_conversion|label|uid|gid`.
The only name-classed sequence-changed entries are networking/VM/FLEH hardening
(e.g. `thread_set_state_internal`, `vnode_create_internal`, `vm_fault_internal`,
`renameat_internal`, CFIL/flow-divert - all entitlement-gated). The 39 inserts
new in 23F77 are boot/page-table/lock/CFIL code. No authorization/state function
changed.

Search 2 - kext-level delta `kext_guard_23E_23F.json` (296 kexts): exactly 12
kexts differ. None is an authorization surface except AMFI and sandbox:

| kext | change | read |
|---|---|---|
| `com.apple.driver.AppleMobileFileIntegrity` | 898->900 fns, +0x20c text, 8 paired, 2 added, **strings byte-identical** | refactor only |
| `com.apple.security.sandbox` | 651->652 fns, 1 added = `0xfffffff00a4322e0: bti c; ret` (no-op stub); one 1354-insn fn constant `mov w1,#8`->`#9` | feature toggle |
| `com.apple.kec.corecrypto` | 1849->1847, 7 unpaired, 5 new | crypto, no auth wording |
| PMGR/Pearl/ProxDriver/M2Scaler/H16ANE/apfs/IOHID/DCP | count/layout only | not authorization |
| `com.apple.kext.CoreTrust` | **byte-identical** 23E254->23F77 | no CoreTrust fix in 26.5 |

AMFI 23F77 detail: the paired shrink `0x8ec2504 (259 ins)` -> `0x8ec6974 (31 ins)`
is a split. The 31-insn replacement is a **global-slot hook installer** -
`alloc(0x20)`; load `[__bss+0xef8]`; `autda`+`blraa` a virtual method if non-null;
store the new pointer; then tail-call `0xa6e6e34`. The two added functions
(`0x8ec69f0` len `0x550`, `0x8ec6f40` len `0x48`) are a duplicated copy of the
old cert/hash body and a helper. This is a refactor plus a hook install, with no
new validation and no new strings - not an authorization fix.

Conclusion: `CVE-2026-28951` is **not localizable inside the kernelcache**. The
only kernelcache changes in the 26.5 window are a refactor (AMFI), a no-op stub
and a version constant (sandbox), and byte-identical CoreTrust. The fix therefore
lives in a userspace component (rootfs framework or daemon) that is not part of
the fileset and not on disk for host-side analysis. Even if localized, it is a
privilege-class bug ("gain root"), not memory corruption, so it does not yield a
kernel read/write primitive directly.

## 6. Ranking by reachability toward the root16e objective [FACT + inference]

Objective: a kernel read/write primitive on 23E254.

| rank | item | app-reachable? | gives kernel R/W? | basis |
|---|---|---|---|---|
| - | AMFI cert/hash helper (candidate 3) | no path shown | no | section 3 (unreferenced vtable) + section 4 (bound present) |
| - | CVE-2026-28951 | unknown (userspace) | no | section 5 (privilege class; not in kernelcache) |

Both are closed as kernel-R/W routes. The two concrete read-side results already
on record stay the strongest leads: `CVE-2026-43654` (bounded CMSG disclosure,
leads.md row 4) and the M2Scaler selector-11 bounded read (row 10). The only
app->kernel **write** CVE in the window remains `CVE-2026-28972` (row 3), still
unpinned.

## 7. Reproduction

```
# AMFI sections + VA<->file map
python3 -c "import sys;sys.path.insert(0,'/tmp/amfi_diff');import amfi_disp as A;a=A.parse_kext(open('lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5','rb').read(),'com.apple.driver.AppleMobileFileIntegrity')"
# vtable at VA 0xfffffff007f3b4b8 -> file 0xf374b8; decode low32 + 0xfffffff007004000
# doc section 3 searches: KF._regions + capstone over all __text; raw 4B search for 0x00f374b8
# 23E254->23F77 kext delta:
python3 lab/kc/kext_semdiff.py lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5 com.apple.driver.AppleMobileFileIntegrity --loose-only --summary
```

## 8. Unresolved

1. Which subsystem installs the AMFI vtable at `0xfffffff007f3b4b8` (the `__bss`
   hook site `0x8ed429c` has no local writer in this image). Requires the userspace
   installer or an SPTM/boot-side table - not in the fileset.
2. `CVE-2026-28951` component. Needs the iOS 26.5 rootfs (dyld shared cache /
   daemons), which is not on disk; the kernelcache is a clean negative.
3. `CVE-2026-28972` - still unpinned (unchanged from the 2026-12-03 recheck).

RUNG: NONE (below CRASH - static only; vtable unreferenced; premise refuted; no fault, leak, write, or exec primitive confirmed)
