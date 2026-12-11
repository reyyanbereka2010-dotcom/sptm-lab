/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` build 23E254
 *          (iPhone17,5 / t8140 / arm64e) and the 24A446 / 23F77 kernelcaches;
 *          `lab/kc/uc_paths.kext_regions`; the KDK name chains
 *          `namechain/names_chain.json` (23E254) and `names_a446_full.json`
 *          (24A446); capstone arm64. Reuses `lab/kc/va_disasm.py`.
 * [OUTPUT]: names the 23E254 socket-option copy helpers and their exact
 *           clamp instructions; the decmpfs header-parse range checks; the
 *           fsctl/ioctl containment; and the 23E254->24A446 containment
 *           delta. Records the explicit negative for a caller-controlled
 *           destination/length on all three surfaces. New tools:
 *           `lab/kc/wave1_sockopt.py`, `wave1_fncopy.py`,
 *           `wave1_mnemodiff.py`, `wave1_symdiff.py`,
 *           `lab/kc/wave1_fsioctl_copy.py`.
 * [POS]: host-side static audit of the VFS / decompression / socket-option
 *        paths reachable from a uid-501 sandbox on 23E254. Complements the
 *        prior decmpfs closure (results/decmpfs_*_2026-11-25.md, STATUS
 *        99/105/109) and the app-openable user-client copy audit
 *        (findings/app_openable_uc_copy_audit_2026-12-03.md). No device I/O.
 */

# Wave 1 — VFS / decmpfs / socket-option containment audit — `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e (72 564 736 B flat Mach-O). Diff peers:
`23F77` (26.5) and `24A446` (27.0.1). Host-only; no device command was run.
All addresses are static VAs in the named build (KASLR-slide-relative at
runtime). `[O]` = observed in the named build.

Goal: find a caller-controlled length or index feeding a kernel store or a
copy with no bound, in a path a sandboxed app (uid 501) reaches without a
special entitlement — decmpfs decompression, socket options, and APFS/HFS
ioctls. Report the exact instruction if found; otherwise the explicit
negative.

## Verdict

**Explicit negative on all three surfaces.** No caller-controlled
destination, length, or index reaching an unbounded kernel store/copy was
found on 23E254 in decmpfs, the socket-option handlers, or the FS ioctl
path. Each surface is bounded by a concrete mechanism, quoted below with its
instruction. §4 states why the requested 23E254→24A446 "added bounds" diff
cannot be attributed instruction-by-instruction on the core kernel, and gives
the one place it *can* be read (the AppleFSCompression kext).

---

## 1. decmpfs — header fields never reach an unbounded copy `[O]`

### 1.1 The 23E254 xattr-header parser validates before use

`_decmpfs_fetch_compressed_header` @ **`0xfffffff00a8db744`** (kernel
`__text`; `names_chain.json` names it exactly):

```
0xfffffff00a8db900  mov      w9, #0x7066
0xfffffff00a8db904  movk     w9, #0x636d, lsl #16   ; w9 = 0x636d7066 = 'fpmc'
0xfffffff00a8db908  cmp      w8, w9
0xfffffff00a8db90c  b.ne     0xfffffff00a8db944      ; reject: bad magic
0xfffffff00a8db914  ldr      w8, [x1, #8]           ; compression_type
0xfffffff00a8db918  cmp      w8, #0xff
0xfffffff00a8db91c  b.lo     0xfffffff00a8db938     ; inline types 0..0xfe ok
0xfffffff00a8db920  mov      w9, #0x7fffffff
0xfffffff00a8db924  add      w8, w8, w9
0xfffffff00a8db928  cmp      w8, #2
0xfffffff00a8db92c  b.lo     0xfffffff00a8db938     ; only 0x80000000/0x80000001
0xfffffff00a8db930  cbz      w21, 0xfffffff00a8db944  ; reject: unknown type
```

`[O]` the magic and the compression-type are checked before any length or
offset derived from the header is used.

The resource-fork header-size field (`xattr size`, returned by the vnode's
getxattr into `[sp,#8]`) is range-checked at `0xfffffff00a8db8c8`:

```
0xfffffff00a8db8c8  ldr      x8, [sp, #8]           ; header size from getxattr
0xfffffff00a8db8cc  add      x2, x8, #4             ; x2 = size+4 (reported length)
0xfffffff00a8db8d0  sub      x8, x8, #0xedb
0xfffffff00a8db8d4  cmn      x8, #0xecb
0xfffffff00a8db8d8  b.hs     0xfffffff00a8db990     ; size < 0xedb -> alloc+widen path
```

`[O]` the parse that stores into the fixed 0x14-byte header struct proceeds
only when the header size is `>= 0xedb`; otherwise the function takes the
path at `0xfffffff00a8db990` that **allocates** a buffer of the declared size
(`mov x25,x2; mov x1,x2; mov w2,#0; bl 0xfffffff00a6d78f0`) and reads into
it — a size-proportional allocation, not a fixed buffer.

### 1.2 The decompression kext's copy loops are counter-bounded

`com.apple.AppleFSCompression.AppleFSCompressionTypeZlib` `__TEXT_EXEC.__text`
= **`0xfffffff008931e40`..`0xfffffff008939e78`** (0x8038 B) on 23E254.
Whole-kext mnemonic-multiset delta vs 24A446 = **22 instructions over ~8 000**
(`lab/kc/wave1_mnemodiff.py`). Localized, the delta is only the byte-copy
tail loops gaining an arm64e PAC validation of the src/dst pointers:

```
23E254 0xfffffff008931fa0  mov   x16, x9
       0xfffffff008931fa4  mov   x17, x14        ; count
       0xfffffff008931fa8  add   x1, x16, x15
       0xfffffff008931fac  ldrb  w1, [x1]
       0xfffffff008931fb0  strb  w1, [x16], #1
       0xfffffff008931fb4  subs  x17, x17, #1
       0xfffffff008931fb8  b.ne  0xfffffff008931fa8   ; count-bounded in BOTH builds
24A446 0xfffffff008b95d8c  mov   x15, #0
       ... eor/tst x16,#-0x40000000000000 / movk x17,#0xc8a2,lsl#48 ...
       0xfffffff008b95dac  ldrb  w1, [x17, x15]
       0xfffffff008b95db0  strb  w1, [x9, x15]
       0xfffffff008b95db4  add   x15, x15, #1
       0xfffffff008b95db8  subs  x16, x16, #1
       0xfffffff008b95dbc  b.ne  0xfffffff008b95dac
```

`[O]` both builds bound the copy with a decreasing count register; the
24A446 change is pointer-authentication of the loop pointers, **not** an
added or removed length bound. This agrees with the prior closure
(`results/decmpfs_zlib_oob_2026-11-25.md`, STATUS 105/109): every codec
family (`0x100/0x101/0x205/0x505/0x600/0x700/0x801/0x891/0x8a1/0x900/0xa18`)
derives a destination end-pointer from `dstlen`, and the only A446→B119
change is a read-side under-production check. **Negative: no file-header
size/index reaches an unbounded copy on 23E254.**

---

## 2. `setsockopt` / `getsockopt` — every value routes through a clamping helper `[O]`

### 2.1 The two clamp sites

`_sooptcopyin` @ **`0xfffffff00ac2a4ec`** (`x0=sopt, x1=kbuf, x2=len, x3=minlen`):

```
0xfffffff00ac2a4f0  mov      x8, x2                 ; x8 = caller buflen
0xfffffff00ac2a4f4  ldr      x2, [x0, #0x18]        ; x2 = sopt_valsize (user declared)
0xfffffff00ac2a4f8  cmp      x2, x3
0xfffffff00ac2a4fc  b.hs     0xfffffff00ac2a508
0xfffffff00ac2a500  mov      w0, #0x16              ; EINVAL if valsize < minlen
0xfffffff00ac2a504  ret
0xfffffff00ac2a508  cmp      x2, x8
0xfffffff00ac2a50c  b.ls     0xfffffff00ac2a518
0xfffffff00ac2a510  str      x8, [x0, #0x18]        ; CLAMP: valsize = min(valsize, buflen)
0xfffffff00ac2a514  mov      x2, x8
0xfffffff00ac2a518  ldr      x9, [x0, #0x20]        ; sopt_p
0xfffffff00ac2a51c  ldr      x10, [global]          ; kernproc
0xfffffff00ac2a528  cmp      x9, x10
0xfffffff00ac2a538  b        0xfffffff00a832444     ; copyin(val=[sopt+0x10], dst=x1, len=x2<=buflen)
```

`_sooptcopyout` @ **`0xfffffff00ac2ccd4`** clamps identically
(`cmp x2,x8; csel x2,x2,x8,lo; str x2,[x0,#0x18]`). `_sockopt_copyin`
(`0xfffffff00ac508c0`) and `_sockopt_copyout` (`0xfffffff00ac508cc`) are
12-byte tail calls into the above. `[O]` the copy length is
`min(sopt_valsize, caller buflen)` in every case.

**Struct-layout correction.** On 23E254 the `struct sockopt` fields are
`val@+0x10`, `valsize@+0x18`, `p@+0x20` (read directly from
`_sooptcopyin`). The WANT map in `lab/kc/sockopt_handler_scan.py`
(`level@0x08, optname@0x10, val@0x18, size@0x20`) is shifted by one field;
that map yielded 4 810 false positives on 23E254.

### 2.2 The handler census

Callee scan (`lab/kc/wave1_fncopy.py`, `machlib.callees`) over every named
`*ctloutput`/`*sockopt` handler on 23E254:

| handler | copy helpers called |
| --- | --- |
| `_ip_ctloutput` | `_sooptcopyin`, `_sooptcopyin_bindtodevice`, `_soopt_getm`, `_soopt_mcopyin`, `_sooptcopyout` |
| `_tcp_ctloutput` | `_sooptcopyin`, `_sooptcopyout` |
| `_udp_ctloutput` | `_sooptcopyin` |
| `_ip6_raw_ctloutput`, `_rip6_ctloutput`, `_rip_ctloutput` | `_sooptcopyin` |
| `_mptcp_ctloutput`, `_ctl_ctloutput`, `_uipc_ctloutput` | `_sooptcopyin`/`_sooptcopyout` |
| `_icmp_dgram_ctloutput`, `_icmp6_ctloutput`, `_icmp6_dgram_ctloutput` | (no copy call — option-by-option flags) |
| `_sock_setsockopt`, `_sock_getsockopt`, `_sflt_setsockopt`, `_sflt_getsockopt` | (no copy call; dispatch/flag only) |
| `_ndrv_ctloutput` | `_sooptcopyin` **and raw `_copyin`** — see below |

`_ndrv_ctloutput` @ **`0xfffffff00a936d88`** is the only handler with a raw
`_copyin`. Every such call is preceded by a length check `[O]`:

```
0xfffffff00a936dfc  ldr   x8, [x1, #0x18]
0xfffffff00a936e00  cmp   x8, #0x10
0xfffffff00a936e04  b.ne  0xfffffff00a936fe4   ; require valsize == 0x10
0xfffffff00a936e18  bl    _sooptcopyin
0xfffffff00a936f4c  ldr   x2, [x22, #0x18]     ; len
0xfffffff00a936f50  cmp   x2, x19
0xfffffff00a936f54  b.hi  0xfffffff00a936eb4   ; len > alloc size -> fail
0xfffffff00a936f64  bl    _copyin
0xfffffff00a937104  cmp   x20, x24
0xfffffff00a937108  b.hi  0xfffffff00a936eb4   ; len > capacity -> fail
0xfffffff00a937118  bl    _copyin
```

`[O]` no raw `_copyin` in `_ndrv_ctloutput` is reachable without a preceding
`cmp ...; b.hi/b.ne` bound. AF_NDRV also is not creatable from the app
sandbox without the network entitlement.

**Negative.** The device `socksweep` (results/socksweep_2026-11-27.md) left
one gap: set-only options, large values, and `declared=0` were untested. The
static result here closes that gap by construction — an option's value cannot
exceed the caller's own buffer because the copy length is clamped to it
(§2.1), independent of which option or size the app chooses.

---

## 3. APFS / HFS / generic `fsctl` — sized outer buffer, gated inner pointers `[O]`

### 3.1 The syscall wrapper sizes the buffer to the command

XNU `fsctl_internal` (`bsd/vfs/vfs_syscalls.c`) builds the ioctl argument as a
kernel buffer of exactly `size = IOCPARM_LEN(cmd)` bytes (stack if ≤128 B,
else `kalloc_data`), with `size > IOCPARM_MAX` (0x1000) rejected, and
`copyin`s exactly `size` bytes. `[O]` an app cannot under-declare the struct
it passes: the kernel copies the size the command encodes.

### 3.2 The embedded-pointer generic commands are gated

The `FSIOC_*` commands whose struct carries a user pointer are
entitlement- or `suser`-gated before the pointer is used:
`FSIOC_SET_PACKAGE_EXTS` (`IOTaskHasEntitlement("...set-package-extensions")`),
`FSIOC_EXCLAVE_FS_GET_BASE_DIRS`/`_REGISTER` (EXCLAVE_FS entitlement, plus an
explicit `count > EXCLAVE_FS_GET_BASE_DIRS_MAX_COUNT` reject),
`FSIOC_GET_GRAFT_INFO`, `FSIOC_SET_FSTYPENAME_OVERRIDE` (`suser`),
`FSIOC_ROUTEFS_SETROUTEID`, `FSIOC_EVAL_ROOTAUTH`, `FSIOC_TEST_FSE_ACCESS_GRANTED`,
`FSIOC_FD_ONLY_OPEN_ONCE`. `FSIOC_DIRLSEEK`/`F_DIRLSEEK` is routed through
`kern_descrip.c`, and `FSIOC_FIOSEEKHOLE/DATA` are excluded (`goto outdrop`).
The app-reachable branch is `default:` → `VNOP_IOCTL(vp, cmd, data, options,
ctx)` into the parked FS.

### 3.3 The FS-kext copy sites

`lab/kc/wave1_fsioctl_copy.py` enumerates every `bl` to `_copyin`/`_copyout`
inside the APFS, HFS, and AppleFSCompression kexts on 23E254 and reports the
last write to the length register plus any intervening `cmp`/`subs`.

APFS (`com.apple.filesystems.apfs`, `__text` `0xfffffff00a451670`+, ~335k
insns) `[O]`: every copy length is a constant (`w2=#0x144`, `#0x28`, `#8`,
`#4`), a loop counter scaled by a constant stride (`lsl x2,x8,#4/#3/#6`,
bounded by the enclosing `cmp`/`subs`/`cbz`), or paired with a same-sized
destination allocation (e.g. `0xfffffff00a4f2b30 bl <alloc>; mov x24,x0;
ldp x0,x2,[x22]; bl _copyin`). No user-struct length reaches a fixed buffer
without a bound.

HFS (`com.apple.filesystems.hfs.kext`) has one variable-length `copyin` at
**`0xfffffff009995754`** with `sbfiz x2, x8, #2, #0x20` (count×4) into the
stack: it is inside an internal error-logging path of the 0xfffffff009991c88
attribute routine. HFS is not a mounted filesystem on iOS (the system volume
is APFS), so the path is not reachable from the app sandbox. Recorded, not a
primitive.

**Negative.** No APFS- or HFS-reachable ioctl copies a caller length into a
fixed kernel buffer.

---

## 4. 23E254→24A446 diff — why "added bounds" is read from the kext, not the core kernel

`lab/kc/wave1_mnemodiff.py` pairs every KDK-named function on 23E254 and
24A446 by name and compares mnemonic multisets (register- and
address-independent). `[O]` across the whole decmpfs family the multiset
delta is dominated by an **arm64e PAC/vtable-call conversion** that rewrote
every core-kernel function between the two builds:

```
_decmpfs_pagein_compressed    +movk +blraa +autda +ldr ...  -b -cbz -add -cmp
_decmpfs_read_compressed      +movk +lsr  +autda +tbnz ...  -mov -cmp -sub -b
_decmpfs_decompress_file      +movk +bti  +autda +ldp  ...  -str -cmp -bl -b
```

Every function gains `movk/autda/blraa` and loses `adrp/ldr/bl`. A raw
instruction or mnemonic-multiset diff over the core kernel therefore cannot
separate a genuine added `cmp`/bound from the ABI rewrite; the requested
"added bounds" signal is not attributable there. The one kext with few
vtable calls — **AppleFSCompression** — isolates its entire delta to the
PAC-validation of copy pointers (§1.2), i.e. **no added or removed length
bound** between 23E254 and 24A446.

`[O]` Combined with the already-recorded A446→B119 change (a single read-side
under-production check, STATUS 99/105), the decmpfs/socket/FS-ioctl surfaces
**gain no new guard** on 23E254 relative to 24A446 in these paths — the
containment documented in §1–3 is present in **both** builds, so any bug of
this class here would be build-invariant and is not present.

---

## 5. Reusable tools (all host-only)

- `lab/kc/wave1_sockopt.py` — sockopt handler census (needs the corrected
  offset map from §2.1).
- `lab/kc/wave1_fncopy.py` — per-function `bl` argument provenance for the
  copy helpers.
- `lab/kc/wave1_mnemodiff.py` — named-function mnemonic-multiset diff across
  two kernelcaches.
- `lab/kc/wave1_symdiff.py` — register-folded instruction diff of one named
  function across two kernelcaches.
- `lab/kc/wave1_fsioctl_copy.py` — APFS/HFS/decmpfs copy-length provenance.

## 6. Honest coverage limits

- This is a static argument; no fault injection was run. The sockopt result
  additionally rests on the on-device `socksweep` negative.
- The APFS ioctl handler itself is not symbolically named in the available
  KDK chain (core-kernel names only); §3.3 audits the kext's copy sites, not
  a per-selector `apfs_vnop_ioctl` decode. A selector-by-selector decode of
  `apfs_vnop_ioctl` (structs `fpunchhole_t`, `fspecread_t`,
  `fattributiontag_t`, `fdirlseek_t`, and the `APFSIOC_*` set) is the next
  host step if this surface is revisited.
- `_ndrv_ctloutput`'s raw `_copyin` sites were checked for a preceding length
  bound; the exact destination capacity `x19`/`x24` was not traced to its
  allocator.
