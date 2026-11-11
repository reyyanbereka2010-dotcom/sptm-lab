# APFS purgeable-record accounting: missing index bound (24A446) is an intra-object write, not a kern-RW primitive (2026-11-11)

Read-only static work on `lab/kc/kernel-24A446.decompressed` and
`lab/kc/kernel-24B119.decompressed` (kext `com.apple.filesystems.apfs`),
capstone via `venv`. No device run, no malformed image mounted, uid untouched.

This closes the lead ranked #1/#2 in
`results/full_guard_index_store_driver_recheck_2026-11-10.md` (§147 in
`STATUS.md`): the A446 `_remove_offline_purgeable_file` indexed
read-modify-write that 24B119 gates.

**Verdict: the delta is real and is a genuine missing bounds check, but the
write target stays inside the same typed allocation. It is not a heap
out-of-bounds write and cannot yield kernel read/write. Ceiling is
state/logic corruption, i.e. DoS.**

## 1. The delta, byte for byte

| | 24A446 | 24B119 |
|---|---|---|
| function | `_remove_offline_purgeable_file` `0x9ff2c2c` (size `0x5d8`) | `0xa02ee64` (size `0x5e8`) |
| index | `ldrb w8,[x21,#0x30]` `0x9ff314c` | `ldrb w8,[x21,#0x30]` `0xa02f38c` |
| gate | `cbz w8, skip` `0x9ff3150` | `sub w9,w8,#0xd` / `cmn w9,#0xc` / `b.lo skip` `0xa02f390..0xa02f398` |
| store | `0x9ff315c` / `0x9ff3164` | `0xa02f3a4` / `0xa02f3ac` |

The store is identical in both builds:

```
add  x11, x20, #0x48            ; table base (inline in the purge state)
ldr  x10, [x11, x8, lsl #3]     ; old qword
add  x10, x10, x9               ; x9 = [x21+0x20]  (record size delta)
str  x10, [x11, x8, lsl #3]     ; write back
```

Flag simulation of the two gates (all 256 byte values):

```
idx  A446  B119
0x00 False False     A446 accepts 0x1 .. 0xff   (255 values)
0x0c True  True      B119 accepts 0x1 .. 0x0c   (12 values)
0x0d True  False
0x10 True  False
0xff True  False
```

So A446 keeps the pre-hardening behaviour (`!= 0`), 24B119 restricts the
accounting bucket to the filesystem's own 12-value type range.

## 2. What the index actually is — and a retraction

The callback argument is assembled by the purgeable-record iterator at
`0xa0a0430..0xa0a045c`:

```
ldp   x8, x9, [x29, #-0x78]        ; key qword, value qword from the lookup
and   x10, x8, #0xffffffffffffff   ; 56-bit id
stp   xzr, x10, [sp, #0x40]
str   x9, [sp, #0x38]
lsr   x8, x8, #0x38
strb  w8, [sp, #0x50]              ; callback_arg+0x30 = key byte 7
add   x0, sp, #0x20
mov   x1, x20                      ; purge state
blraa x22, x17                     ; -> _remove_offline_purgeable_file
```

`callback_arg+0x30` — the byte `f2` indexes the table with — is **byte 7 of the
B-tree lookup key**, i.e. an on-disk field of the purgeable record. It is not
derived from any userspace purge request.

Retracted hypothesis (checked and disproven): `mark_ino_purgeable`
(`0x9fec434`) does read a `purgeable type` as `flags & 0xff` and only *logs*
when it is `>= 0xd` (`cmp x8,#0xd; b.lo` at `0x9fec6ec..0x9fec6f0`, log string
`marking ino %llu with unknown purgeable type: %d` at `0x9fec718`), then falls
through — but it never stores that byte. The only store of the low byte in the
function is `mov w8,#1; strb w8,[sp,#0x58]` (a boolean, `0x9fecb30`), and the
record arguments are built as `orr x3, x21, x8` from the remaining flag bits
(`0x9fecb44`). The APFS ioctls that reach this path (`0xc0184a4f` /
`0xc0184a32` dispatch at `0xa07d814`, wrappers `0xa084c70`/`0xa084ca8`) can
therefore not write the index byte.

Consequence: driving the index above `0xc` requires a purgeable record whose
key byte 7 lies outside the filesystem's enum — a malformed or crafted APFS
volume, not an unprivileged in-sandbox operation. That is the only producer
path found.

## 3. Why the write is not heap OOB

The purge state (`x20` in `f2`) is allocated in `purge_files_with_ino`
(`0x9ff0d28`):

```
0x9ff0e58  adrp x0, 0xfffffff0080f3000
0x9ff0e5c  add  x0, x0, #0xd38          ; kalloc_type descriptor
0x9ff0e60  bl   0xfffffff00a125954     ; kalloc_type
0x9ff0e78  mov  w8, #0xd38
0x9ff0e7c  ldadd x8, x8, [counter]      ; size bookkeeping = 0xd38
```

`0xfffffff0080f3d38` is a `__kalloc_type` descriptor with the encoded size
`0xd38` (`desc[0]=0x0060000000b4a55d`, `desc[8]=0x00000d3800000064`). The
descriptor is referenced from exactly one allocation site (`0x9ff0e5c`) and
one free/accounting site (`0x9ff0ec8 -> 0x80f3d78`).

Therefore:

* table base `state+0x48`, qword stride 8;
* maximum index `0xff` -> `0x48 + 0x7f8 = 0x840`;
* object size `0xd38` -> **`0x840 < 0xd38`: in bounds of the same allocation**.

Every field of this state actually addressed by the purge code is outside the
corruptible span or is a scalar: `+0x00` volume, `+0x08` request, `+0x10` ino,
`+0x18/0x20/0x24/0x30` counters, `+0x38/+0x40` bytes/files, `+0x48` 13-qword
table, `+0xb0` records seen, `+0xb8` start time, `+0xc8`, `+0xce` limit flag,
`+0x8d0` token, `+0x950`/`+0x9a0` pointers, `+0x9f0` iterator cursor, `+0xd30`.
No code in the purge path loads or stores the `0xd0 .. 0x840` span, so the
worst case is corrupting reserved/padding bytes of the state object.

The one adjacent read `ldr x9,[req+0x10 + 8*type]` (`0x9ff2d90`, limits
compare) is a bounded-input comparison in a kernel copy of the request; it
cannot disclose data and is skipped entirely when `req+0x10 == 0`, which is
how the traced callers build the request (`0xa084ce8`).

## 4. Callers (why the entitlement did not decide it)

`f2` is installed as a PAC-signed callback at `0x9ff114c` inside
`purge_files_with_ino` (`0x9ff0d28`), which is reached from:

* `0xa01ef24` — the offline-purge driver (`performOfflinePurge` family,
  entitlement `com.apple.private.apfs.purge_files_offline`);
* `0xa084d64` — the single-file purge wrapper, called from the vnode/ioctl
  dispatcher `0xa07bf5c` at `0xa07c4a4`.

Both paths funnel through the same state object, so the bound argument above is
independent of which entry point is used.

## 5. Result

* **Confirmed:** 24A446 accepts index `1..0xff` where 24B119 accepts `1..0xc`
  at `_remove_offline_purgeable_file`; the site is a real indexed RMW.
* **Confirmed:** the index is a B-tree key byte, not a userspace purge flag;
  the `flags & 0xff` "purgeable type" is diagnostic only.
* **Confirmed:** the destination is an inline table in a `0xd38`-byte
  `kalloc_type` object; `0x48 + 8*0xff = 0x840` is in bounds.
* **Verdict:** hardening delta with a DoS/logic-corruption ceiling; **not a
  kern-RW primitive**. The §147 lead is closed negative.

Residual unknown, recorded rather than resolved: the 12-value bucket enum is
not named here (the `9`/`0x10` values validated by
`get_purgeable_record_details` at `0x9feb404` are the *j_key record* types,
a different field), and no writer of key byte 7 other than the filesystem's own
record creation was found; a hostile-volume mount remains the only reachability
path seen.
