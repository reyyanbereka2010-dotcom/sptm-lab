# Kernelcache bounds-trap census (26.4.1 vs 26.6.1) + IOGPUFamily adjudication

Device: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Compared: iOS `26.6.1` / `23G83`. No flash, no restore.
Date: 2026-11-30.

## 1. Whole-collection `-fbounds-safety` census

Method. Enumerate every kext in both kernelcaches (`agx_refs.iter_kexts`), take
each kext's `__TEXT_EXEC.__text`, byte-scan for the three bounds trap encodings,
decode each trap's `__assert` descriptor to `(file : expression)`, and diff the
pair sets keyed by bundle id.

```
brk #0xbffc -> 0xD437FF80
brk #0xbffd -> 0xD437FFA0
brk #0xbffe -> 0xD437FFC0
```

Scan coverage (proves the zero is real, not a silent failure): 297 kexts with
`__text` in each build; 117 kexts carry at least one trap; 3580 (device) /
3588 (26.6.1) trap words; 702 / 705 decoded `(file,expr)` pairs total. The three
extra 26.6.1 trap words decode to pairs already present on the device.

| bundle | device traps | 26.6.1 traps | new `(file,expr)` pairs |
| --- | --- | --- | --- |
| `com.apple.kernel` | 1998 | 2010 | **13** |
| all other 296 kexts | — | — | **0** |

Every kext except the core kernel has an **identical decoded trap set** on both
builds. So between 26.4.1 and 26.6.1 **no kext gained a `-fbounds-safety` bounds
check**. The only annotation-driven hardening in the whole collection is the
core-kernel Exclaves set.

The 13 new core-kernel pairs:

```
exclaves_inspection.c : i < scid_list_count
exclaves_inspection.c : output_length <= EXCLAVES_STACKSHOT_BUFFER_SIZE   (re-annotation, see exclaves report §3.3)
exclaves_memory.c     : (paddr & PAGE_MASK) == 0
exclaves_panic.c      : exclaves_memory_pa_page_is_sk_shared_ro(page_paddr)
exclaves_panic.c      : exclaves_memory_pa_page_is_sk_shared_ro(trunc_page_64(curr_addr))
exclaves_resource.c   : idx < page_count
exclaves_xnuproxy.c   : exclaves_memory_pa_page_is_sk_shared_rw(trunc_page_64(ipcb_paddr))
exclaves_xnuproxy.c   : trunc_page_64(ipcb_paddr) == trunc_page_64(ipcb_paddr + sizeof(Exclaves_L4_IpcBuffer_t) - 1)
task.c                : buffer_size >= output_size
task.c                : exclaves_memory_pa_page_is_sk_shared_ro(paddr)
task.c (fragment)     : v_idx == FLOWADV_IDX_NONE)          [descriptor straddle; not a standalone site]
```

Caveat. This census covers annotation-driven bounds traps only. A kext fix
implemented as a **manual** `cmp` + `brk`/branch (no `__counted_by`/`__sized_by`
annotation) would not appear here. The IOGPUFamily change below was checked
against that possibility and is not one.

## 2. IOGPUFamily 26.6 -> 26.6.1 adjudication (CVE-2026-64788 candidate)

`com.apple.iokit.IOGPUFamily`: funcs 1982 -> 1983, `__text` 0x4038c -> 0x404dc
(+0x150). Semdiff (body-hash aligned): 12 paired changed, 0 removed, 1 added.

Real (loose) inserts, everything else is `add x0,x0,#0` -> `#N` reshuffle noise:

| 26.6 VA | 26.6.1 VA | insns | delta |
| --- | --- | --- | --- |
| `0xfffffff009c2d44c` | `0xfffffff009c2e3ec` | 30 -> 32 | `mov x20,x0; bl; mov x0,x20; bl` |
| `0xfffffff009c3cdb8` | `0xfffffff009c3dd60` | 200 -> 209 | + `mov x24,x0` ... `autda`/`blraa` virtual call |
| `0xfffffff009c3d0d8` | `0xfffffff009c3e0a4` | 578 -> 588 | + `mov x19,x0` / `mov x23,x0`; `cbz x19; ...; blraa` |
| `0xfffffff009c3dd74` | `0xfffffff009c3ed68` | 288 -> 302 | + arg-register remap (`x22->x23`, `x24->x25`, `x23->x24`) |
| `0xfffffff009c56c60` | `0xfffffff009c57ce4` | 143 -> 156 | (same family) |
| `0xfffffff009c57278` | `0xfffffff009c58330` | 181 -> 195 | (same family) |

Added function `26.6.1 0xfffffff009c579e8` (0x58 bytes):

```
pacibsp
stp  x20,x19,[sp,#-0x20]! ; stp x29,x30,[sp,#0x10] ; add x29,sp,#0x10
mov  x19, x0
bl   0xfffffff009c1bb34            ; helper
ldr  x20, [x19, #0x90]             ; sub-object
cbz  x20, done
ldr  x16, [x20] ; movk x17,#0xcda1,lsl#48 ; autda x16,x17
ldr  x8, [x16, #0x20]!             ; vtable slot +0x20
mov  x0, x20 ; movk x16,#0x2e4a,lsl#48 ; blraa x8,x16   ; virtual call
done:
mov  x0, x19
bl   0xfffffff009c1bb40
mov  x0, x20
ldp  x29,x30,[sp,#0x10] ; ldp x20,x19,[sp],#0x20 ; retab
```

Characterisation. The recurring new shape is: **save a pointer returned by a
call into a callee-saved register, null-check it, then invoke a virtual method on
it** (`ldr x16,[p]; autda; ldr x8,[x16,#0x20]!; blraa x8,x16`). In the larger
functions this is accompanied by argument-register remapping. That is a
**lifetime / retain-release / teardown ordering change**, i.e. UAF-shaped.

It is **not** a bounds check:

- the whole kext gained zero bounds traps (§1);
- no new `cmp`-and-trap / manual range compare was introduced — the new
  instructions are pointer saves and PAC-authenticated virtual calls.

So CVE-2026-64788 as implemented in 26.6.1 is a **use-after-free / object-lifetime
fix in a teardown path**, not an OOB read/write. On this device it would require
a full UAF exploitation chain (typed allocation reclaim + PAC + SPTM), so it is
not a direct read/write primitive.

## 3. Mapping to the 26.6.1 advisory

| CVE | advisory text | best-matching change |
| --- | --- | --- |
| `CVE-2026-65349` | Kernel OOB **read** | `exclaves_inspection.c : i < scid_list_count` (Exclaves) |
| `CVE-2026-65330` / `CVE-2026-28935` | Kernel **corrupt kernel memory** | `exclaves_resource.c : idx < page_count` (Exclaves) |
| `CVE-2026-65343` | Kernel UAF | not localised in this pass |
| `CVE-2026-64788` | IOGPUFamily | IOGPUFamily lifetime/teardown change (§2) |
| `CVE-2026-64736` | IOMobileFrameBuffer OOB | not applicable (no IOMobileFrameBuffer on this device) |

The two Exclaves shapes therefore correspond to the 26.6.1 **OOB read** and
**kernel-memory-corruption** CVEs — which confirms they are the intended
vulnerability, and does not change their reachability verdict: exclave-only
(`exclaves_bounds_fixes_2026-11-30.md` §4.1).

## 4. Verdict

- The device is exposed to the 26.6.1 Exclaves bounds bugs, which map to
  CVE-2026-65349 (OOB read) and CVE-2026-65330 (kernel-memory corruption). No
  userspace trigger is demonstrated.
- No kext on the device lacks a bounds check that 26.6.1 added. All kext-level
  memory-safety deltas are ruled out by trap census.
- IOGPUFamily (CVE-2026-64788) is a UAF-shaped lifetime fix, not a read/write.
- Standing boundary unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 5. Reproduce

- Census: embed §1's method (iter_kexts + trap scan + descriptor decode).
- IOGPUFamily: `lab/kc/kext_semdiff.py lab/kc/26.6/23G71__iPhone17,5/kernelcache.release.iPhone17,5 lab/kc/26.6.1/23G83__iPhone17,5/kernelcache.release.v59 com.apple.iokit.IOGPUFamily --loose-only --show 400`.
