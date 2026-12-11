# G14 jump-table and path-sensitive follow-up (2026-11-21)

This report resolves the 75 SP-changing G14 `copyout` sites that were left
after the affine-frame pass. It records clean negatives and clean positives
separately. It does not claim an arbitrary kernel read or write primitive.

## Scope

The review targets the exact 24A446 A15 kernel from
`/Users/USER/Downloads/yourfile.ipsw`.

The decompressed kernel is
`/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed`.

The `copyout` target is `0xfffffff00a3ada3c`.

The original G14 pass skipped these sites because a second stack-pointer
adjustment changed the coordinate system before the call. The affine pass
reached all 75 sites with a known source and constant length. This report
adds path-sensitive must-write analysis, complete disassembly of the failed
CFG cases, and a bounded device readback probe for the three initially positive
static shapes and the remaining indirect-callback lead.

## Final accounting for the 75 sites

| Class | Count | Classification |
|---|---:|---|
| Direct-store sites proved by path-sensitive must-write analysis | 41 | Clean negative |
| One path-length false candidate | 1 | Clean negative |
| CFG, jump-table, or indirect cases manually resolved | 7 | Clean negative |
| Helper-only or callback-backed cases manually resolved | 21 | Clean negative |
| Two affine apparent holes manually resolved | 2 | Clean negative |
| `sys_fcntl_nocancel`, `F_PREALLOCATE` command 42 (`0x2a`) | 1 | Clean negative; the eligible writable-file path writes `fst_bytesalloc` |
| `csops`, operation `5` | 1 | Clean positive for stack-copyout behavior |
| `csops`, operation `0x12` (18) | 1 | Clean positive for stack-copyout behavior |
| **Total** | **75** | **This 75-site subset has no remaining static lead; G14 remains open because the wider class has other residuals** |

The two `csops` positives are not arbitrary kernel reads. They are fixed-size
kernel stack-copyout paths whose source ranges are not fully initialized in
the exact disassembly, and whose successful device calls returned
non-canary bytes.

## Path-sensitive direct-store results

The affine pass found 52 sites with direct-store coverage under a
whole-function union. The must-write analysis proved 41 sites on every
reachable path. Their copyout virtual addresses are:

```text
0xfffffff00a224bc0  0xfffffff00a224d98  0xfffffff00a3e44b4
0xfffffff00a4484e0  0xfffffff00a481c98  0xfffffff00a4b14c8
0xfffffff00a501a9c  0xfffffff00a503ce0  0xfffffff00a504268
0xfffffff00a52c068  0xfffffff00a52c35c  0xfffffff00a52de3c
0xfffffff00a52fc2c  0xfffffff00a57bf70  0xfffffff00a57cb9c
0xfffffff00a57d2d8  0xfffffff00a57d464  0xfffffff00a57d980
0xfffffff00a57e030  0xfffffff00a5829e8  0xfffffff00a583d7c
0xfffffff00a5ba904  0xfffffff00a5c6690  0xfffffff00a5c6cc8
0xfffffff00a682194  0xfffffff00a723c50  0xfffffff00a737488
0xfffffff00a7378fc  0xfffffff00a7379f0  0xfffffff00a737ac0
0xfffffff00a737c40  0xfffffff00a737ca0  0xfffffff00a737e10
0xfffffff00a737f80  0xfffffff00a73c23c  0xfffffff00a73c2a4
0xfffffff00a73c35c  0xfffffff00a74f238  0xfffffff00a797054
0xfffffff00a7ceb48  0xfffffff00a7d323c
```

The one path-sensitive hole was `0xfffffff00a73769c`. It is a false
candidate caused by a path-dependent length:

* The first path copies `0x18` bytes from `sp+0xa0`. Stores at `sp+0xa0`,
  `sp+0xa8`, and `sp+0xb0` cover all 0x18 bytes.
* The second path copies `0x20` bytes from `sp+0xa0`. `str x8,[sp,#0xa0]`,
  `str x8,[sp,#0xb8]`, and `stur q0,[sp,#0xa8]` cover all 0x20 bytes.

It is a clean negative after path-specific length tracking.

## The 21 helper-only sites

The earlier affine report treated these as conservative call coverage. Full
disassembly resolved every site to a bounded helper, a caller-side zeroed
range, or an exact `copyin`/store range. They are clean negatives:

```text
0xfffffff00a224830  0xfffffff00a4274ec  0xfffffff00a42ee28
0xfffffff00a42ee3c  0xfffffff00a42ee50  0xfffffff00a4a70c8
0xfffffff00a52ea80  0xfffffff00a531444  0xfffffff00a5829a0
0xfffffff00a71558c  0xfffffff00a716a70  0xfffffff00a737a68
0xfffffff00a737ce0  0xfffffff00a737f5c  0xfffffff00a73b8fc
0xfffffff00a798084  0xfffffff00a7cf430  0xfffffff00a7cf454
0xfffffff00a7cfb98  0xfffffff00a7eed1c  0xfffffff00a7efb8c
```

Representative proofs include:

* `0xfffffff00a224830`: `copyin` initializes the exact 4-byte source, and
  the later store keeps the copied range initialized.
* `0xfffffff00a42ee28`, `0xfffffff00a42ee3c`, and
  `0xfffffff00a42ee50`: the prologue zeroes the source ranges before the
  4-byte and 8-byte copyouts.
* `0xfffffff00a4a70c8`: `copyin` fills `sp+0x40..sp+0x52`, with the final
  byte explicitly zeroed.
* `0xfffffff00a716a70`: the caller zeros `sp+0xe0..sp+0xf8` before the
  callback; the callback receives no pointer to that caller range.
* `0xfffffff00a73b8fc`: each branch calls a helper that fills exactly the
  branch's 0x48-byte or 0x90-byte output range.
* `0xfffffff00a737a68`, `0xfffffff00a737ce0`, and
  `0xfffffff00a737f5c`: caller-side zero or pair stores cover the exact
  copyout ranges.
* `0xfffffff00a7eed1c` and `0xfffffff00a7efb8c`: the shared helper is called
  with a bounded output size larger than the later copyout length.

## The two affine apparent holes

`0xfffffff00a2ce7d8` copies 16 bytes from `sp+8`. The pair store at `sp+8`
and the 8-byte store at `sp+0x10` cover the full source.

`0xfffffff00a583d34` copies `0x100` bytes from `sp+0x30`. Eight
`stp q0,q0` stores zero `[sp+0x30,sp+0x130)` before the copyout.

Both are clean negatives.

## Ten CFG and jump-table cases

The simplified CFG did not model all indirect or jump-table edges. Complete
function disassembly and image-wide branch-reference checks resolved the ten
sites as follows.

| Site | Function or dispatch | Result | Evidence |
|---|---|---|---|
| `0xfffffff00a714c3c` | `sys_fcntl_nocancel` | Clean negative | `copyin(sp+0x130, 0x10)` covers the later 4-byte source at `sp+0x13c`; the byte is then overwritten. |
| `0xfffffff00a715edc` | `sys_fcntl_nocancel`, `F_PREALLOCATE` command 42 (`0x2a`) | Clean negative | The exact `posmode=4` path was reached on a writable temporary regular file. Five fresh launches returned `rc=0`, `errno=0`, and replaced the input `fst_bytesalloc` canary with eight zero bytes. |
| `0xfffffff00a716838` | `sys_fcntl_nocancel` | Clean negative | `sp+0x110` is zeroed and then conditionally replaced by the value copied from the object; the copyout is 8 bytes. |
| `0xfffffff00a716a00` | `sys_fcntl_nocancel` | Clean negative | The exact 4-byte source at `sp+0x110` is written before copyout. |
| `0xfffffff00a716c24` | `sys_fcntl_nocancel` | Clean negative | No image-wide branch reference reaches the block containing the site, and the full function CFG cannot reach it. It is dead linear-sweep code, not an exercised copyout path. |
| `0xfffffff00a74bd7c` | `csops`, operation `5` | Clean positive | The fixed 0x14 copyout reads from `sp+0x90`; this range is not initialized by the case or by `a7ac1b4`, which writes only through `sp+0x40` and `sp+8`. |
| `0xfffffff00a74bda4` | `csops`, operation `6` | Clean negative | The case stores the object value at `sp+0x38` and copies exactly 8 bytes from that slot. |
| `0xfffffff00a74c010` | `csops`, operation `0x12` | Clean positive | The fixed 0x42 copyout starts at `sp+0x90` after a variable-length memcpy. Bytes after the variable length are not initialized by the case. |
| `0xfffffff00a74c04c` | `csops`, operation `0x11` | Clean negative | The helper fills the 4-byte slot at `sp+0x40`, then the exact slot is copied out. |
| `0xfffffff00a74c168` | `csops`, operation `0x12` dispatch tail | Clean negative | `sp+0x40` is zeroed and `sp+0x44` receives the reversed input; the 8-byte copyout is fully covered. |

The last `csops` row is a separate clean dispatch tail at the listed address;
the positive `0x12` case is the fixed 0x42 copyout at `0xfffffff00a74c010`.

## Device-side confirmation

The disposable signed probe was installed and launched on MiPhone:

```text
Device: iPhone14,6 / iOS 27.0.1 / build 24A446
Bundle: com.sptm-lab.KernLeakProbe
Runs: 5 repeated launches
```

The probe used a 0xa5 canary and called the exact syscall shapes.

### `F_PREALLOCATE` `fcntl` command 42 (`0x2a`)

The iPhoneOS SDK defines command 42 as `F_PREALLOCATE` and its argument as the
32-byte `fstore_t` shape: flags, position mode, offset, length, and output
`fst_bytesalloc`. The corrected probe passes the exact shape, uses
`F_VOLPOSMODE` (`posmode=4`) with `offset=1` to reach the statically positive
branch, and initializes the output field to `0xa5`. It also exercises the
ordinary `F_PEOFPOSMODE` (`posmode=3`) control path. The matrix uses
`/dev/null`, `/dev/zero`, the current directory, a writable app-temporary
regular file, the probe executable, and its bundle `Info.plist`.

Five repeated launches reached the eligible writable temporary regular-file
path with `posmode=4`, `offset=1`, and `length=0x1000`. Each returned
`rc=0`, `errno=0`, and this 32-byte result:

```text
0400000004000000010000000000000000100000000000000000000000000000
```

The final eight bytes replaced the input `0xa5` canary with zeroes. The
`posmode=3` control also returned success and a fully initialized
`fst_bytesalloc` value. `/dev/null`, `/dev/zero`, the current directory, the
probe executable, and `Info.plist` returned `rc=-1`, `errno=9` (`EBADF`) for
both position modes and preserved the canary. Every probe process exited 0.

This is a clean negative for the exact `F_PREALLOCATE` candidate: the
eligible branch was reached, the output field was written, and no caller-
observable uninitialized tail appeared. The earlier command-108 tests were
unrelated to this candidate and are not used as evidence for G14.

### Indirect-callback candidate `0xfffffff00aa46ba4`

This site was the one unresolved member of the 41 non-constant-length
stack-source sites. Its function `0xfffffff00aa46834` passes
`sp+0x40` and `sp+0x48` to an indirect callback, then has a conditional
`copyout` at `0xfffffff00aa46ba4`.

The two callback output slots are zeroed before the callback. The later
`copyout` is guarded by bit 0 of the fresh staging object's halfword at
offset `0x34`. The allocation path at `0xfffffff00a7f1e8c` writes
`strh wzr, [x19, #0x34]` and zeroes the surrounding fields. The subsequent
helper at `0xfffffff00a2ce64c` cannot set that bit on this path: its optional
callback pointer at offset `0xd8` is in the zeroed range, and the helper has
no store to offset `0x34`. The branch therefore takes the bounded `memcpy`
path at `0xfffffff00aa46a94`, not the `copyout` path.

The eligible caller was exercised on MiPhone with
`F_ADDFILESIGS_FOR_DYLD_SIM` command 83 against Apple-signed `/usr/lib/dyld`.
Five fresh launches returned `rc=0`, `errno=0`, and the same documented end
offset. The probe's initialized canary tail remained unchanged. The ad-hoc
probe executable and `/dev/null` returned `EBADEXEC` with the canary intact;
the directory control returned `EISDIR` with the canary intact. Each process
exited 0.

This is a clean negative for the formerly unresolved indirect-callback site.
It is not a positive and does not establish a controlled kernel read or write.

### `csops` operation `5`

All five calls returned `rc=0`. The 0x14-byte result was:

```text
92a4496dd349c05baa01782eaae1a86648a643f0
```

The canary was replaced by deterministic non-canary bytes. This is a clean
positive for the stack-copyout behavior identified statically. It is not a
controlled arbitrary kernel read: the result is a fixed syscall structure,
not attacker-selected kernel memory.

### `csops` operation `0x12`

All five calls returned `rc=0`. The 0x42-byte result was:

```text
92a4496dd349c05baa01782eaae1a86648a643f0bf703f87a993a7978595227000000000000000000000000000000000000000000000000000000000000000000220
```

The canary was replaced by deterministic non-canary bytes. This is a clean
positive for the fixed-size stack-copyout behavior. It remains a disclosure
class result, not an arbitrary kread or a kernel-write primitive.

The probe process exited 0 on every run. The resident helper remained
available, and no new kernel read/write backend was established.

## Remaining open items

G14 is not closed.

1. The broader G14 dynamic complement and the historical device filesystem
   gate remain separate residuals.

Standing remains `kread: NONE`, `kwrite: NONE`, `uid: 501`, and target proof
`CLOSED`. The two `csops` findings are clean positives for a bounded kernel
stack-copyout disclosure behavior, not a controlled kernel R/W primitive.

## Reproduction records

* `results/g14_sp_aware_followup_2026-11-21.md`
* `results/g14_nonconstant_length_followup_2026-11-21.md`
* `JBApp/SSHServer.swift` (`kernleak` diagnostic command; syntax-checked)
* Standalone disposable probe sources: `/tmp/kernleak_probe.c`,
  `/tmp/kernleak_fds.c`, `/tmp/kernleak_sig.c`,
  `/tmp/KernLeakProbe-Info.plist`,
  `/tmp/KernLeakProbe-entitlements.plist`

