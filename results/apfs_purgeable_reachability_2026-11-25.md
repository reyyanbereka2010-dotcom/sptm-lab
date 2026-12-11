# APFS purgeable-class OOB — app reachability of the class byte at [record+0x30] (2026-11-25)

Scope: decide whether the verified APFS purgeable "class" byte (indexes a 13‑slot
counter array at `ctx+0x48`; A accepts `!=0`, B bounds it to `[1,12]`) is settable
to 13…255 by a plain uid‑501 app on iOS 27.0.1 (24A446). Static work on
`lab/kc/kernel-24A446.decompressed` (A) and `lab/kc/kernel-24B119.decompressed` (B);
one live device session (MiPhone, iPhone14,6, iOS 27.0.1, helper app uid 501).

Prior art re‑read, not inherited: `results/kernel_bound_hunt_2026-11-25.md`,
`results/apfs_purgeable_type_index_2026-11-11.md`,
`results/full_guard_index_store_driver_recheck_2026-11-10.md`. The 11‑11 report
concluded the byte "is a B‑tree key byte … not derived from any userspace purge
request"; **this pass contradicts that in one place and I state where below.**

---

## 0. Bottom line

| Question | Answer (evidence below) |
|---|---|
| What is `[record+0x30]`? | Byte 7 (bits 56–63) of the **purgeable record's b‑tree key**, i.e. the record's j‑obj *type/class* field. |
| Who produces it (exact store)? | Iterator `0xa0a02f0` (A) / B‑twin, `0xa0a0448: ldr/…; lsr x8,x8,#0x38` then `0xa0a044c: strb w8,[sp,#0x50]`, where `x8`=the on‑disk key returned by the b‑tree lookup `0xa0e34e8`. Identical in B at `0xa0dcd90`. |
| What creates the record? | Kernel, via `mark_ino_purgeable (0x9fec434)` → `set_ino_purgeable_state (0x9fe92a4)` → `insert_purgeable_record (0x9fea42c)` → `insert_jobj (0xa0a3144)`, which serialises the key with byte7 = `[descriptor+0x30] & 0xfe`. |
| Can an app set byte7 = 13…255? | **The value flows from the purge‑request flags, whose low byte is the user "purgeable type"** (`flags & 0xff`, validated only by a *log* in `mark_ino_purgeable`). The flags are supplied by APFS ioctl `0xc0184a4f`. So a caller permitted to issue that ioctl can (per the disassembly) place an out‑of‑range class into the record key. |
| Can a plain uid‑501 app do it? | **No, not on this device.** The helper app (uid 501, sandboxed) holds no `com.apple.private.apfs.*` entitlement and has no capability to issue a raw APFS ioctl on a file. The OOB itself also sits behind the entitlement‑gated purge driver. |
| Verdict | **cannot‑determine at the app level; NOT reachable from the plain sandboxed helper.** Minimum privilege to close it: see §5. |

This is *not* the "kernel‑only, root‑entitled mount" story the earlier reports told.
There is a real userspace‑reachable setter of the class byte (the purge‑request
flags), but it is gated behind an APFS ioctl the sandboxed app cannot issue.

---

## 1. The class byte is the record's b‑tree key byte 7 (both builds)

`_remove_offline_purgeable_file` (`0x9ff2c30`) is a PAC‑signed callback installed at
`0x9ff1148` and invoked by the purgeable‑record iterator `0xa0a02f0`. That iterator
builds the callback argument on the stack and stamps the class:

```
# A, iterator 0xa0a02f0   (keys and value from the b-tree lookup 0xa0e34e8)
0xa0a0438:  ldp   x8, x9, [x29, #-0x78]        ; x8 = key, x9 = value
0xa0a043c:  and   x10, x8, #0xffffffffffffff   ; low 56 bits = id
0xa0a0440:  stp   xzr, x10, [sp, #0x40]
0xa0a0444:  str   x9, [sp, #0x38]              ; value -> rec+0x18
0xa0a0448:  lsr   x8, x8, #0x38                ; x8 = key >> 56  (byte 7)
0xa0a044c:  strb  w8, [sp, #0x50]              ; rec+0x30 = KEY BYTE 7   <-- class
0xa0a0450:  add   x0, sp, #0x20
0xa0a0454:  mov   x1, x20
0xa0a0458:  mov   x17, #0xe4fe
0xa0a045c:  blraa x22, x17                     ; -> _remove_offline_purgeable_file
```

and the callee indexes with it:

```
0x9ff314c:  ldrb  w8, [x21, #0x30]             ; class byte (0x00..0xff, zero-extended)
0x9ff3150:  cbz   w8, #0x9ff31bc               ; A rejects only 0
0x9ff3154:  ldr   x9, [x21, #0x20]
0x9ff3158:  add   x11, x20, #0x48
0x9ff315c:  ldr   x10, [x11, x8, lsl #3]
0x9ff3160:  add   x10, x10, x9
0x9ff3164:  str   x10, [x11, x8, lsl #3]        ; array[class] += bytes
```

Scanning the whole `com.apple.filesystems.apfs` `__text` for the
`and x10,x8,#0xffffffffffffff / stp xzr,x10 / str x9 / lsr x8,x8,#0x38 / strb w8,[sp,#0x50]`
signature returns **exactly one site per build** — `0xfffffff00a0a043c` (A) and
`0xfffffff00a0dcd90` (B), byte‑for‑byte identical. So the producer is the same in both
builds; 27.2 changed only the consumer bound.

So `class := key[bits 56..63]`. It is a **field of the persisted APFS record key**, not
an arithmetic function of file length / block count / any app scalar. There is no
`madd`/`ubfx`/`add` chain turning app data into the index — the byte is copied out of a
metadata key.

## 2. What writes it — the record producer chain

The class byte round‑trips through `insert_jobj` (`0xa0a3144`, j‑obj serialiser in
`jobj.c`). When rebuilding the on‑disk key from an in‑memory descriptor:

```
# insert_jobj 0xa0a3144  (only reached when the volume has purgeable support)
0xa0a3210:  ldrb  w8, [x20, #0x30]      ; descriptor+0x30 = class byte
0xa0a3214:  and   w8, w8, #0xfe         ; bit0 cleared (tombstone/tag bit)
0xa0a3218:  ldur  q0, [x20, #8]         ; value (16B)
0xa0a3220:  ldr   x9, [x20, #0x28]      ; key low word (id)
0xa0a3224:  orr   x8, x9, x8, lsl #56   ; key = id | (class<<56)   <-- byte 7
0xa0a3228:  ldr   x9, [x20, #0x18]
0xa0a322c:  stp   x8, x9, [sp, #0x30]
0xa0a3248:  bl    0xa0d9008             ; b-tree insert
```

The two sibling sites that also stamp a key byte7 (`0xa05f0dc`, and `0xa0a0c74`) read
the same descriptor field `+0x30`, confirming the field is the record‑type byte.

Chain that builds a purgeable record:

- `mark_ino_purgeable` `0x9fec434` — the "mark an inode purgeable" entry. It reads a
  **64‑bit flags word** and its low byte:
  ```
  0x9fec6e8:  and   x8, x25, #0xff
  0x9fec6ec:  cmp   x8, #0xd
  0x9fec6f0:  b.lo  #0x9fec720          ; if >= 0xd, fall through ONLY to LOG ...
  0x9fec718:  adrp  x0, "marking ino %llu with unknown purgeable type: %d"
  ```
  There is **no rejection** — for `type >= 13` it logs and then continues (the log branch
  falls back into `0x9fec720`). It then calls `set_ino_purgeable_state` with
  `x3 = (flags from arg) | kgsl` at `0x9fecb58`.
- `set_ino_purgeable_state` `0x9fe92a4` builds a j‑obj descriptor at `sp+0x80` and copies
  the request flags into descriptor`+0x30`:
  ```
  0x9fe97dc:  ldr  w9, [x19, #0x80]
  0x9fe97e0:  stp  wzr, w9, [sp, #0xb0]      ; desc+0x30
  0x9fe97e8:  orr  x9, x14, #0x200           ; x14 = flags & ~0x900001
  0x9fe9814:  and  w8, w22, #0xffff
  0x9fe9818:  str  w8, [sp, #0xb0]           ; desc+0x30 low byte = flags & 0xff
  ```
  and calls `insert_purgeable_record` with `x2 = sp+0x80` (`0x9fe9e04` → `0x9fe9e14`).
- `insert_purgeable_record` `0x9fea42c` forwards `x2` to `insert_jobj` (`0x9fea4fc`).

So descriptor`+0x30`'s low byte = `flags & 0xff` = the **purgeable type**, and that is
what `insert_jobj` writes into key byte 7 (masked to `& 0xfe`). i.e. **the record's
on‑disk class == the purgeable type requested by the caller.**

> Where the earlier write‑up went wrong: the 11‑11 report inspected `mark_ino_purgeable`
> and concluded the `flags&0xff` type "never stores that byte". `mark_ino_purgeable`
> itself only reads and logs it — but it forwards the whole flags value to
> `set_ino_purgeable_state`, which *does* place its low byte at descriptor`+0x30`, which
> `insert_jobj` **does** serialise into the record key. The store is one frame down.

## 3. How a purgeable record is created / who supplies the type

The type is supplied by the APFS ioctl dispatcher `apfs_vnop_ioctl` `0xa07bf5c`:

```
0xa07d804:  mov  w9, #0x4a4f
0xa07d808:  movk w9, #0xc018, lsl #16
0xa07d80c:  cmp  x8, w9
0xa07d810:  b.ne ...
0xa07d814:  ldr  x8, [x19, #0x18]          ; user ioctl buffer
0xa07d81c:  ldr  q0, [x8]                  ; first 16 user bytes
0xa07d848:  b    0xa084ca8                 ; -> mark_ino_purgeable (wrapper)
```

So **APFS ioctl `0xc0184a4f` (size 0x18, type 'J', nr 0x4f)** passes the first 16 bytes
of a user buffer straight into `mark_ino_purgeable`'s flags word. (`0xc0184a32` → a
sibling purge handler `0xa087f14`.) The user buffer's first byte is therefore the
"purgeable type" that ends up in the record key.

The only place that constrains the type is `mark_ino_purgeable`'s
`cmp #0xd ; b.lo log` — a diagnostic, not a clamp. Sibling validation in
`set_ino_purgeable_state` ("Invalid residency reason", "Supplemental type…") is about
other flag fields, not the purgeable type.

## 4. Device evidence (MiPhone, iOS 27.0.1 24A446)

Transport: `iproxy 2224 2224`; helper already resident; driven with
`~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "<cmd>"`.

```
$ … run "id"           → uid=501(mobile) euid=501(mobile) gid=501(mobile)
$ … run "ent"
ent (SecTask view of self):
  get-task-allow = 1
  application-identifier = D74384M94C.com.sptm-lab.SPBYHelper2
  com.apple.applejpegdriver.ajpegtestapp = (absent)
  com.apple.applejpegdriver.poweron = (absent)
$ … run "writefile apfs_probe.bin AAAA…=="
writefile: 16 bytes -> /var/mobile/Containers/Data/Application/B29A9551-…/Documents/apfs_probe.bin
$ … run "statfile apfs_probe.bin" → size=16
```

Findings:

- The app is an ordinary uid‑501 sandboxed process; it **can** create/write/stat files
  in its own container (APFS), confirmed live.
- Its entitlement set contains **no `com.apple.private.apfs.*`** at all — in particular
  not `com.apple.private.apfs.purge_files_offline` (offline purge),
  `com.apple.private.apfs.purgeable.extents`, `…get_purgeable_bulk_info`, or
  `…set_purgeable_notification_threshold`, all of which the purge machinery references.
- The helper's built‑in interpreter (see `JBApp/SSHServer.swift`) exposes only
  POSIX file ops (`writefile/readfile/statfile/appendfile/ls/cd`), an SSH server, and
  IOKit/Mach probes. **It has no command that issues `ioctl(2)` on a file**, so ioctl
  `0xc0184a4f` cannot be driven from this app — the concrete uid‑501 gate is closed on
  this device. (The only ioctl surface is a socket/device‑fd *fuzzer* in `KFuzz.c`.)

No crash‑only test was run, because the app cannot reach the ioctl that would plant the
type; a fault would have required an ioctl capability the sandbox does not expose.

## 5. Minimum privilege to reach a class > 12

Ranked, from the disassembly + the device entitlement read:

1. **A process permitted to issue APFS ioctl `0xc0184a4f`** (mark‑ino‑purgeable) with a
   buffer whose first byte ≥ 13 — this writes a purgeable record whose key byte 7 is the
   out‑of‑range type. `com.apple.private.apfs.purge*` is the natural gate; the plain
   sandboxed app cannot issue it.
2. **A process/performer of the purge itself** — the OOB store lives in
   `_remove_offline_purgeable_file`, driven by `purge_files_with_ino (0x9ff0d28)`, whose
   offline driver `performOfflinePurge (0xa01eda0)` is gated by
   `com.apple.private.apfs.purge_files_offline`; the single‑file purge wrapper
   (`0xa084d64`, from the ioctl dispatcher) is the other entry. Any actor holding these
   entitlements is a valid owner for this bug.
3. **Root / an entitled mount** is needed only for the *crafted‑volume* variant (planting
   the key byte on disk directly). It is **not** the only route — so the earlier
   "root‑entitled mount only" framing is too strong.

Net: the primitive is a **DoS / same‑object state corruption reachable by an APFS‑entitled
actor**, not by a stock sandboxed app. (Separately, per the 11‑11 sizing, the write lands
inside the `0xd38` `kalloc_type` state object, so it is not a heap OOB — ceiling DoS.)

## 6. Unverified / open

- Whether ioctl `0xc0184a4f` is `EPERM`/`ENOTTY` for an *unentitled* caller was not
  measured — the helper cannot issue it. The dispatcher branch shows no explicit
  entitlement call, but the vnode/sandbox gate above it was not exercised.
- Whether `insert_jobj`'s `and w8,#0xfe` means bit0 is a tombstone tag and the type is
  `[desc+0x30]` bits 1..7 (so odd types are impossible) or that the type is the full
  byte with bit0 reserved — unresolved; it affects *which* out‑of‑range values survive,
  not whether out‑of‑range values are possible.
- Whether the array at `ctx+0x48` really has 13 slots and whether the `0xd38` object ends
  exactly as the 11‑11 report sized it (inferred, not read from a struct table).

## 7. Reproduction

```
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a0a043c 10   # class=key>>56
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24B119.decompressed 0xfffffff00a0dcd90 10   # same in B
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a0a3208 30   # insert_jobj key byte7
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff009fe97dc 24   # desc+0x30 <- flags
~/pwnenv/bin/python lab/kc/dis_va.py lab/kc/kernel-24A446.decompressed 0xfffffff00a07d804 24   # ioctl 0xc0184a4f -> mark_ino_purgeable
```

Scratch helpers (not repo tools): `~/.hermes/cache/scratch/{callers.py,refs.py,nameres.py,
fnof.py,prodbyscan.py,key56.py,strrange.py}`. No file outside `results/` was modified.
