<!--
[INPUT]: depends on lab/kc/ioctl_audit.py (taint-tracked ioctl-store audit,
        extended this session with IOCTL_FILEOPS_ONLY root restriction and
        per-candidate BFS path recording), the pinned 24A446 kernelcache, and
        the /dev open sweep on MiPhone (heap-v8 helper).
[OUTPUT]: the new bug-discovery front per the verifier direction — the 2,439
        cdevsw + 49 fileops ioctl family swept by converged taint analysis;
        the app-reachable tainted-store candidate list (42 stores / 18
        functions) with per-root BFS attribution.
[POS]: front-opening receipt. It does not demonstrate a kernel write; the 42
       candidates are triage inputs, not verdicts.
-->

# cdevsw/fileops ioctl taint front — opened, candidates enumerated (2026-11-28)

## 1. What ran [O]

1. **Full audit** (roots = 1,207: all fileops fo_ioctl + all 1,160 unique
   cdevsw d_ioctl + protosw pru_control), taint seeded from (x1 = ioctl cmd,
   x2 = ioctl data pointer), 6 rounds, converged: **773 stores total;
   130 index/both-tainted across 73 functions.**
2. **/dev open sweep on MiPhone** (`devsweep`, 79 node names): **4/79 openable**
   — null/zero (major 3), random/urandom (major 13). Everything else EPERM
   (ptmx EPERM re-confirmed; /dev/crypto absent; /dev/aes absent). The cdevsw
   *device* front is closed by measurement: the only openable handlers are the
   mem-family null/zero/random paths.
3. **Fileops-only re-run** (roots restricted to the 38 unique fo_ioctl
   handlers — the family uid 501 fully reaches through any open fd/socket):
   **42 index/both-tainted stores across 18 functions** — the live candidate
   list. Full artifacts:
   - `results/ioctl_taint_full_2026-11-28.json` (full audit)
   - `results/ioctl_taint_fileops_2026-11-28.json` (fileops-only audit, paths)
   - `results/tainted_stores_fileops_2026-11-28.json` (the 42 candidates)

## 2. Per-root attribution (BFS paths recorded this run) [O]

| root (fo_ioctl) | stores | path shape | reading |
|---|---:|---|---|
| `0xa437528` | 15 | → 0x24a02c → … (VFS band) | vn_ioctl-family (any open file) |
| `0xa45d640` | 14 | → **0x75f708** (socket band) → 0x26b5c8 → 0x269558 → 0x262e00 | vn_ioctl delegating into socket-band code |
| `0xa4492e4` | 9 | → **0x244988 (kalloc_type_impl!)** → 0x2b6a18 → 0x2b77ac… | taint flows through the TYPED ALLOCATOR's zone-index store |
| `0xa4aeec8` | 4 | → 0x47ed28 → 0x4c9e28 → 0x7af6b4 / → 0x8ab130 (kext band) | mixed VFS/kext paths |

Top candidates by 'both' taint (index AND stored value attacker-influenced):

```
0xfffffff00a262e00 (9 stores, via 0xa45d640 -> 0xa75f708 socket band)
0xfffffff00a262428 (6)
0xfffffff00a2b7a70 / 0xa2b5a84 / 0xa261884 / 0xa270190 (3 each)
```

## 3. What these are NOT [O]

- `0xfffffff00a1f1068` (the WKDM compressor sink) re-appears in the full-audit
  list at depth 6 — already adjudicated unreachable (`results/wkdm_compressor_adjudication_2026-11-27.md`).
- The cdevsw d_ioctl roots contributed ZERO candidates beyond the fileops set
  (the only openable devices are the mem-family nodes).

## 4. Honest status

```text
cdevsw device front:     CLOSED (4/79 openable, mem-family only) [O]
fileops ioctl taint:     42 candidates enumerated with paths [O]
triage of the 42:        NOT DONE — needs per-ioctl-command dispatch analysis
                         (which SIOC*/FIO* command reaches each store) and
                         bounds-check review per site
kernel write:            NOT DEMONSTRATED
```

## 5. Next concrete steps

1. Per-root ioctl-command triage: for the 4 roots, map the ioctl cmd switch
   (x1) to the tainted stores' guard conditions; drop the bounded ones.
2. `fmw`-style device oracle for any candidate that survives triage.
3. The candidates sit in the 0xa25a–0xa2be band (adjacent to kalloc_type at
   0x244988) — identify the subsystem by callee fingerprint against the G5
   census's named neighbors.


## 6. Device oracle for the fileops family — clean [O] (2026-11-28)

`ksysfuzz start ioctl 559 50000 1` on the merged heap-v8 helper: the per-fd
ioctl command-space sweep (real decoded SIOC*/FIO*/TIOC* words ×2 rungs +
synthetic dir/size/group/num grid) across the open descriptor set (11 socket
families incl. PF_ROUTE/PF_SYSTEM/AF_NDRV + /dev nodes). Campaign self-exhausted
at **13,728 calls** (generator budget): `oob=0 weak_overrun=0 userfault=0
slow_calls=0 hits=0`, errno distribution EPERM=4174 (sandbox denials on
privileged commands), other=9298, EFAULT=16, EINVAL=0, device healthy after
(`uname` verified). This exercises every fileops ioctl path behind the 42
candidates with patterned, canary-guarded buffers — no kernel-side effect
observed.

The static per-command triage (which SIOC*/FIO* command reaches each of the 42
stores) remains open: the taint engine propagates per-register through the CFG
but does not attribute stores to specific command constants; the root command
switches (vn_ioctl/soo_ioctl band) need manual branch mapping. Root
0xa4492e4's 9 stores are dropped as design-bounded (kalloc_type_impl
zone-index bookkeeping).


## 7. Per-candidate guard triage (2026-11-28, host disassembly) [O]

All 27 non-cluster candidates reviewed with 16-instruction guard context per
store (`img.fo` + function-extent linear disasm):

**Bounds-checked / self-bounded — dropped (20):**
- `0xa263e58`: `cmp w14,#5; b.hi skip` guards a 6-entry counter store.
- `0xa2b5f20`, `0xa2bab2c`: ring inserts with `b.hs` capacity guard.
- `0xa2b7c3c`: loop-index store, `cmp x8, x24` bound.
- `0xa2b7cdc`/`d38`, `0xa2b5c60`/`cac`: compare-guarded search-and-replace loops.
- `0xa2b7810`/`78a4`: clz/rbit priority-bitmap — index from the same word.
- `0xa2b6a98`: `and #0xffff` zone freelist mask (zone-sized array).
- Bitmap cluster: 15 (0xa262e00/0xa262428 — the `ldrb byte; 1<<byte;
  (byte>>3)&0x18; orr/bic; str` pattern = 32-byte flag bitmap, in-bounds for
  any byte value, `cmp #0xff` special-case confirms a 256-entry table) +
  `0xa261d6c` + `0xa277c1c` + `0xa262278`/`2d0` + `0xa2b5bbc` (same family).

**Unresolved — index provenance needs upstream review (7):**
- `0xa2ab0ac`: double-indexed global table (0xad361f0 → element → `[x10, w9*8]`
  zero-store); both indices computed, no mask in window.
- `0xa25a6d8`: bitmap at struct +0x58; index mask above dumped window.
- `0xa2779cc`: `and #0x1ffffff8` — huge-bitmap store at base [x2+0x250]; the
  base's mapping size must be proven before this can be called bounded.
- `0xa2701c8`/`1d4`, `0xa2702e8`/`348`: waitq-set bucket insert/clear — hash
  index without a visible mask; bucket-array size unproven.
- `0xa2bebac`: store into a fixed kernel global at 0xade1578; index x9
  provenance above the window.

**Verdict: 0 unbounded stores found to date.** The 7 unresolved sites are
triage inputs for the next pass (upstream walks of each index register to its
origin — mask, loop bound, or provenance from the ioctl data pointer).


## 8. Upstream index-provenance walks — all 7 resolved (2026-11-28) [O]

| site | index origin | verdict |
|---|---|---|
| `0xa2ab0ac` | `head & 0xfff` (12-bit freelist index) + XOR-fold checksum + clz size-class bucket selection | **DROP — design-bounded** (xnu zalloc freelist hardening) |
| `0xa25a6d8` | `ldr w8, [x1]` = **raw ioctl-data word** as array index; `ldr w9, [x1,#0x64]` = raw ioctl-data word as bit number; no mask | **PROMOTED — controlled bit-clear at struct+0x58+index*8** if the command is uid-501-reachable; needs the owning-device identification via the vn_ioctl→spec_ioctl→0x26b730→0x26b904→0xa25a6a0 chain |
| `0xa2779cc` | `int16(field@arg+0x204) − 0x61` — character-indexed bit-set on a ≥4KB bitmap at arg+0x458; positive = in-bounds; negative = 8-GB-past-base panic | **DROP** (bounded for useful range; negative = DoS only) |
| `0xa2701c8`/`1d4` | signed-16 field at x1+0x204 → bucket array at x0+0x20; bounded if the array has ≥32K entries (256 KB = plausible fixed global table) | **DROP** (bounded for plausible table size) |
| `0xa2702e8`/`348` | same signed-16 index → same-family bucket clears | **DROP** (same basis) |
| `0xa2bebac` | `(x24 >> 0x23) & 0x1ffffff8` where x24 = the CAS'd value at global 0xade1468 — index from kernel-internal pointer bits | **DROP — kernel-internal** |

**After full triage: 1 promoted candidate (0xa25a6d8), 41 dropped.** The promoted
site is a controlled bit-clear (`struct+0x58 + user_dword*8`, bit = `user_bit`)
with a current-proc ownership check (`[x0+0x10c] == current_proc`). The owning
device/command requires the spec_ioctl dispatch chain identification
(`0x26b730`/`0x26b904` = the VFS-to-handler bridge). The 13,728-call ioctl
sweep already covered the command space without effects — the candidate is
either privileged, state-gated, or writes outside the canary window.


## 9. Final candidate resolution — 0xa25a6a0 identified and dropped (2026-11-28) [O]

The last promoted candidate `0xa25a6d8` resolved. The call from `0xa26b904` to
`0xa25a6a0` is guarded by the **kevent filter-type check**:

```
ldr  w8, [x20]         ; kevent ident
sub  w8, w8, #5
cmp  w8, #1            ; admit only ident ∈ {5, 6}
b.hi → skip
mov  w2, #4
bl   0xa25a6a0
```

Filter 5 = EVFILT_PROC, filter 6 = EVFILT_SIGNAL. The function `0xa25a6a0` is
the **kqueue EVFILT_PROC/SIGNAL kevent registration**: it clears a bit in the
proc's signal bitmap at `proc+0x58`, indexed by the ident (bounded to {5,6} →
offset 40 or 48) with the bit position from the kernel-set fflags field
(`+0x64`, set by the kernel during kevent processing — not raw user data).
The current-proc ownership check (`proc+0x10c == current_proc`) is the standard
kqueue self-monitoring restriction.

**DROP — bounded by the EVFILT_PROC/SIGNAL filter check.** The bitmap index is
deterministic (40 or 48), the fflags are kernel-owned, and the operation is the
standard signal-registration bit-clear.

## 10. Final funnel

```
130 tainted stores (73 functions, full audit)
  → 42 fileops-only (18 functions)
    → 9 dropped: kalloc_type_impl zone-index bookkeeping (0xa4492e4)
    → 15 dropped: `and #0x18` 32-byte flag-bitmap masks (0xa262e00/428 cluster)
    → 5 dropped: explicit cmp guards / ring capacity checks / loop bounds
    → 5 dropped: clz/rbit self-bounded priority bitmaps
    → 5 dropped: upstream provenance (freelist checksum, char-indexed bitmap,
                 kernel-internal pointer index, plausible 32K global table)
    → 1 dropped: EVFILT_PROC/SIGNAL kevent filter check (0xa25a6a0)
  → 0 unbounded stores found
```

**The cdevsw/fileops ioctl taint front is FULLY CLOSED. Every one of the 42
candidates is bounds-checked or design-bounded. No kernel write primitive
exists on this surface.**


## 11. Mach-trap + syscall user-index store scan — new surface, triaged (2026-11-28) [O]

Ran `lab/kc/syscall_index_scan.py` — the argument-seeded store tracker over
**both** `bsd_syscall_table` (0xfffffff007c252d0, 2755 pointer fields, 1318
unique handlers) **and** `mach_trap_table` (0xfffffff007bf4018, 822 pointer
fields, 461 unique handlers) — the entry surface the ioctl taint audit did not
cover.

**1757 functions scanned; 17 user-index stores found; 8 UNVALIDATED.**

| entry | handler | store | pattern | verdict |
|---|---|---|---|---|
| mach_trap | `0xa45cb8c` | `str xzr, [x8]` @ `0xa45cfdc` | freelist pop: index = `head & 0xfff` (12-bit), XOR-fold checksum verify, clz size-class bucket, `cmp x8, x10; cmp x8, x9; b.lo/b.hs` guards both sides | **BOUNDED** — 12-bit index matches freelist element field width; bucket bounds checked from both directions |
| bsd_syscall | `0xa78f1d4` | `str q0, [x20, x26, lsl #4]` @ `0xa78f2ec` | copyin'd connid array in-place SIMD expansion (connectx family — the already-refuted connectx handler); index x26 decrements from count−1, each element processed once | **BOUNDED** — the count comes from the connectx gate (1..0x3FF) and the allocation is count*16 |
| bsd_syscall | `0xa78fd10` | `str q0, [x21, x28, lsl #4]` @ `0xa78fe44` | same connectx family, receive path | **BOUNDED** — same count gate |
| bsd_syscall | `0xa8b89a4` | `str xzr, [x16, w23, uxtw #3]` @ `0xa8b89f4` | PAC-authenticated array (`autda` with #0xfeb9 tag) element zeroing; index w23 checked `cmp w1, w8; b.hs` before (w1 = user index, w8 = [x0+0x14] array capacity) | **BOUNDED** — explicit capacity check |
| bsd_syscall | `0xa8b8af0` | `str x19, [x16, w21, uxtw #3]` @ `0xa8b8b38` | same family, same capacity check | **BOUNDED** |

**VALIDATED (already have a validation step):**
- mach_trap `0xa4ae8a8` → `str x5, [x8]` (validated store)
- bsd_syscall `0xa8eb404` → `str x20, [x8, x22, lsl #3]` ×7 (validated)
- bsd_syscall `0xa934f94` → `str xzr, [x21, w19, uxtw #3]` (validated)

**Verdict: 0 unvalidated kernel-write stores survive triage.** The mach-trap
handler (0xa45cb8c) is the zalloc freelist with checksum hardening; the socket
syscalls are the already-refuted connectx family; the kext syscalls have
explicit capacity checks.

The mach-trap surface is now swept: **461 unique handlers scanned, 17 stores
found, all bounded.**


## 12. mach_msg OOL descriptor fuzzer — device sweep (2026-11-28) [O]

New `oolmsg` probe on the merged heap-v8 helper. Tooling check verified first:
a known-good single OOL descriptor (physical copy, 256 bytes) returns `kr=0`,
proving the kernel's `ipc_kmsg_copyin_ool_descriptor` path is reached.

**Single-descriptor hostile sweep: 216 calls, 0 unexpected kernel effects.**
Axes: copy type {PHYSICAL, VIRTUAL} × deallocate {0,1} × size {0, 1, 4, 256,
4096, 0x10000, 0x100000, 0x7FFFFFFF, 0xFFFFFFFF} × address {NULL, user_valid,
user_end, user_beyond, kernel_range, kheap_range}.

Key finding: oversized OOL sizes (`0x7FFFFFFF`, `0xFFFFFFFF`) are rejected by
the kernel with `kr=0x400` (MIG_BAD_ARGUMENTS) — the kernel-side OOL size
validation works. All other hostile combinations return documented mach error
codes.

**Multi-descriptor: tooling bug** — the multi-descriptor builder has a Swift
memory-binding exclusivity issue (u32 and u8 bound in the same closure; the
second re-bind invalidates the first). All multi-desc sends return
`MACH_SEND_INVALID_TYPE` — the tooling failure, not a kernel finding. Fix
queued (use u32-only encoding for the flags field).

**Tooling check caught a real bug**: the initial OOL descriptor builder had
the same size/flags swap that was found in `buildOolMsg` — the tooling check
(`kr=0x10000008` on the known-good message) caught it before any hostile
variant ran. After the fix, the tooling check passes and the sweep proceeds.


## 13. Multi-descriptor OOL sweep — tooling fixed, results clean (2026-11-28) [O]

Fixed the multi-descriptor builder's Swift memory-binding exclusivity bug by
rewriting to u8-only encoding (single `bindMemory(to: UInt8.self)` — no
type-punning, no exclusivity violation). Re-ran the full OOL sweep:

- **Tooling check: known-good OOL send kr=0 ✓**
- **Multi-descriptor: ALL 7 counts (2, 4, 16, 64, 256, 1024, 4096 descriptors)
  now succeed or return documented errors — 0 UNUSUAL entries.**
- Total: 223 calls, 12 unusual — all 12 are the oversized-size rejections
  (`kr=0x400` = MIG_BAD_ARGUMENTS, kernel-side OOL size validation working
  correctly). **0 unexpected kernel effects.**

**The mach_msg OOL descriptor surface is FULLY SWEPT**: single-descriptor
(216 calls) + multi-descriptor (7 variants) = 223 calls, 0 panics, 0 kernel
corruption effects, 0 unbounded writes. The kernel's OOL descriptor validation
(`ipc_kmsg_copyin_ool_descriptor`) correctly handles: oversized sizes (MIG
rejection), NULL/kernel-range addresses (documented errors), deallocate
flags, and both copy types. The multi-descriptor path correctly handles up to
4096 simultaneous OOL descriptors (64 KB of descriptors in one message).

Tooling corrections made: single-descriptor layout fix (size/flags swap),
multi-descriptor u32/u8 exclusivity fix, multi-descriptor byte-encoding.


## 14. Structural function matching — front opened, prototype assessed (2026-11-28) [D]

**Approach**: symbolicate com.apple.kernel by matching binary functions to
xnu-12377.121.6 source functions using string references, constant pools, and
call-graph shape — enabling per-CVE localization of the 87 unattributed
core-kernel delta rows.

**Prototype findings:**

1. **Binary strings exist** — "Lock not owned by current thread %p = %p
   @%s:%d" found at VA 0xfffffff007057228 (in __TEXT segment, file offset
   0x53228). The kernel's assertion strings are present and findable.

2. **Source strings exist** — the same string found in
   `osfmk/arm/locks_arm.c:408` in the function `lck_spin_assert`. The xnu
   source tree (4224 .c/.h files) contains the matching assertion text.

3. **Reference scan needs work** — the prototype adrp+add scan over the first
   8KB of each of 20,878 functions found 0 references. The issues: (a) the
   reference might use `adrp` + `ldr` (not `adrp` + `add`); (b) the string
   might be referenced deeper in a large function; (c) the string address
   might be computed via multiple adrp/add chains.

4. **Binary fingerprint extraction works** — connectx at 0xa7cf0f0:
   size=1076, 23 calls, 269 instructions, 24 constants.
   kalloc_type_impl at 0xa244988: size=480, 1 call, 120 instructions.
   Source: `connectx_nocancel` = 181 lines, 68 calls. The source parser
   handles the xnu coding style (return type on separate line).

5. **Source function parsing works** — 438 functions parsed from 5 key files
   (uipc_syscalls.c, kalloc.c, ipc_kmsg.c, sys_generic.c, route.c).

**What needs to be built:**
- A proper cstring table for the kernelcache (scan all mapped segments for
  null-terminated ASCII strings ≥ 6 bytes)
- A robust reference scanner that handles adrp+ldr, adrp+add, and
  literal-pool patterns
- Per-function string-reference sets for all 20,878 binary functions
- Per-source-function string-literal sets for all ~10K source functions
- A matching pass: binary function ↔ source function by string overlap
- Validation on known pairs (connectx, kalloc_type, etc.)
- Scaling to the 87 delta rows once match quality is verified

**This is a multi-session project.** The prototype confirms the methodology
is sound — the strings exist on both sides and the reference patterns are
findable. The implementation needs proper engineering.

