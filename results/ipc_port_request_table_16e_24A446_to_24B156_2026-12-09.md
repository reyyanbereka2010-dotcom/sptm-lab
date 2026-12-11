# ipc_port request-table OOB write live on the 16e (iPhone17,5 / 24A446)

<!--
[INPUT]: lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 (vulnerable),
         lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5 (fixed),
         fileset entry com.apple.kernel;
         lab/kc/{kcfileset,funcstarts,va_disasm}.py; capstone (skipdata);
         XNU source tree /path/to/sptm-resources/lab/tmp_work/xnu-main.
[OUTPUT]: this receipt; the three A/B site addresses and the fix shape on our build.
[POS]: re-localizes the "ipc_port request-table validation wave" (CVE-2026-112507 /
       112476 family, per Ping-2o/duper-cves 09_kernel_uaf) from the reference's
       24A435->24B115 onto OUR 16e pair. Confirms the bug is present in 24A446
       and the guard in 24B156. It does NOT claim app reachability (see 5-6).
-->

Date: 2026-12-09
Target: iPhone 16e, iPhone17,5, A18/T8140, iOS 27.0.1 `24A446`, uid 501.
Reference: `Ping-2o/duper-cves` `09_kernel_uaf/FINDINGS.md` (map-localized on
iPhone17,5 24A435→24B115; AI-generated, treated as a pointer to verify, not
truth). All addresses below are measured on OUR pair.

## 1. Fingerprint match (object + table) [O]

The request table is `port->ip_requests` (`ipc_port.h:186`), a PAC-armed
pointer at `port+0x68` with diversity constant `0xb9dc`, 16-byte entry stride.
Scanning `com.apple.kernel` `__text` for `movk xN,#0xb9dc,lsl#48`:

| build | __text | `movk #0xb9dc` hits |
|---|---|---|
| 24A446 (A) | `0xfffffff00ab61000` + `0x8d6fb8` | 12 |
| 24B156 (B) | `0xfffffff00aba5000` + `0x8de40c` | 12 |

11 are function-body anchors (the 12th, `x11`, is a stack store). The consumer
set is identical in both builds (paired 1:1):

| A VA | B VA | role |
|---|---|---|
| `0xab863dc` | `0xabca3dc` | grow/alloc-from-freelist |
| `0xab864ac` | `0xabca4c4` | grow/alloc-from-freelist |
| `0xab86b2c` | `0xabcab54` | mark path (sparm) — **write** |
| `0xab86c64` | `0xabcace0` | type query — **read** |
| `0xab86cd0` | `0xabcada0` | cancel/free — **read+write** |
| `0xab86db0` | `0xabcae8c` | (adjacent consumer) |
| `0xab8ab80` | `0xabced1c` | whole-table walker |
| `0xab872b8` | `0xabcb398` | consumer |
| `0xab87aa4` | `0xabcbb84` | consumer |
| `0xab94ebc` | `0xabd9064` | whole-table walker |
| `0xab990d8` | `0xabdd280` | whole-table walker |

## 2. The defect — site 2 `ipc_port_request_cancel` [O]

A `0xab86cd0` (our build):

```asm
0xab86ce0  ldr   x16,[x0,#0x68]!    ; table = port->ip_requests
0xab86cec  movk  x17,#0xb9dc,lsl#48
0xab86cf0  autda x16,x17            ; PAC-auth; size bits live in the same word
...        (trap-on-null decode of base into x8 / size into x9) ...
0xab86d38  mov   w10,w2
0xab86d3c  ubfiz x11,x2,#4,#0x20    ; idx*16
0xab86d40  add   x11,x11,#0x10      ; idx*16+0x10
0xab86d44  add   x12,x8,x10,lsl#4   ; x12 = base + idx*16          <<< unchecked
0xab86d58  cmp   x11,x9             ; bounds computed against size
0xab86d5c  csel  x10,xzr,x12,hi     ; x10 = (oob ? 0 : x12)        <<< RESULT DISCARDED
0xab86d60  ldr   x9,[x12]           ; OOB READ  via unchecked x12
0xab86d64  ldr   w11,[x8,#8]        ; base->ipr_next (table-global u32)
0xab86d68  str   w11,[x12,#8]       ; OOB WRITE via unchecked x12
0xab86d6c  str   xzr,[x12]          ; OOB WRITE (zero 8B slot field)
...
0xab86d84  cmp   x16,x10            ; x10 used ONLY for the hn_slot equality compare
0xab86d88  b.ne  0xab86d90
0xab86d8c  str   xzr,[x8]           ; clear base->ipr_hn_slot only if in-range
0xab86d90  str   w2,[x8,#8]         ; base->ipr_next = index
0xab86d94  and   x0,x9,#0xfffffffffffffffc  ; return ([slot] & ~3) as send-once right
```

This is `ipc_port_request_cancel` verbatim (XNU `ipc_port.c`): it unlinks `ipr`
from the free list and returns `IPR_SOR_PORT(ipr->ipr_soright)`. The struct
layout in-binary is `+0 = ipr_soright` (flags in low bits), `+8 = ipr_next`.

B `0xabcada0` — the fix:

```asm
0xabcadf4  ubfiz x9,x2,#4,#0x20
0xabcadf8  add   x9,x9,#0x10
0xabcadfc  cmp   x9,x10             ; size
0xabcae00  b.hi  0xabcae5c          ; -> mov x9,#0; cbnz; never-taken; brk #0xbffc
0xabcae08  add   x9,x8,x10,lsl#4    ; x9 = CHECKED base + idx*16
0xabcae20  ldr   x10,[x9]           ; all accesses now via checked x9
0xabcae28  str   w11,[x9,#8]
0xabcae2c  str   xzr,[x9]
```

## 3. The other sites [O]

Site 1 `ipc_port_request_type` `0xab86c64`: `ubfiz x9,x2,#4,#0x20;
ldr x8,[x8,x9]` — reads a request slot with **no bound at all**; the loaded
bits classify the notification type returned to the caller (an OOB read
oracle). B adds the same `idx*16+0x10 vs size; b.hi -> brk`.

Site 3 `0xab86b2c` (send-path mark): `add x8,x8,w2,uxtw #4; ldr x9,[x8];
tbz w9,#1,...; orr x9,x9,#1; str x9,[x8]` — a conditional OOB RMW that
**sets bit 0** of a 64-bit word at `base+idx*16`. Exactly one caller: the
ipc_kmsg send path `0xab7d408` (`bl` at `0xab7df1c`), index passed in `x2`.

## 4. Callers (index consumers) [O]

`ipc_port_request_cancel` (`0xab86cd0`) — 13 `bl` callers, e.g.
`0xab8d4c0` (`0xab8d604`), `0xab8e634` at `0xab8e8f8/0xab8ead0/0xab8ec6c`
(three), `0xab8f5e8` (three), `0xab94670`, `0xab97734`. This caller set
matches the reference map 1:1, which is how the family is pinned.

## 5. Index provenance [O + I]

XNU source (same file family as the shipped binary):

- `ipc_right.c:420` `ipc_right_request_cancel`: `request = entry->ie_request;
  ... ipc_port_request_cancel(port, name, request)`.
- `ipc_right.c:1877/1889` `ipc_right_info` (mach_port_type): `ipc_port_request_type(port, name, request)`.
- `ie_request` is set only by `ipc_right_dnrequest` from `ipc_port_request_alloc`
  (returns an index ≥ 1 from the port's table free list), and is cleared on
  many transitions (asserted `IE_REQ_NONE` throughout `ipc_right.c`/`ipc_entry.c`).

So the index is **kernel-managed**, allocated from `port->ip_requests`, and the
only way it exceeds the current table count is a stale/mismatched
`entry->ie_request` (reference hypothesis: stale saved index vs concurrent
table realloc). The index is **not** a raw app-supplied value at these sites.
App influence is [I].

## 6. Reachability and the known negative [O]

Mach-IPC reachable from an unentitled app (`mach_port_request_notification`
family), but this lab already built and ran the oracle:
`JBApp/IpcRace1.swift` / `KRWIpcRace` drives register/cancel of
DEAD_NAME/NO_SENDERS/SEND_POSSIBLE notifications plus entry-table growth
churn. Prior runs (`results/ipc1race_*_2026-11-0{8,9}.md`, A15 / 24A446):

```text
entry-table grows: 43 windows; alloc ok=9,721,301 fail=0;
notify register_ok=1,592,915 cancel_ok=1,576,478;
sparm arm_rounds=25,253; survived=yes; uid=501 euid=501 gid=501
```

**Negative.** No fault, no write, no uid change. So the fix family is PROVEN
both sides on the 16e, but the *trigger* (index ≥ table count) is still
unpinned, and the obvious race is a negative.

## 7. Reproduce

```sh
A=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
B=lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5
~/pwnenv/bin/python lab/kc/va_disasm.py "$A" 0xfffffff00ab86cd0 60   # vulnerable cancel
~/pwnenv/bin/python lab/kc/va_disasm.py "$B" 0xfffffff00abcada0 60   # fixed cancel
# fingerprint scan: movk xN,#0xb9dc,lsl#48 == bytes 80 3b f7 f2 | Rd
```

## 8. Status

- Bug PRESENT in 24A446, FIXED in 24B156 — measured, not quoted.
- Primitive shape if triggerable: 32-bit/64-bit write at `port->ip_requests +
  idx*16` (idx u32, ±2^27 slots) + OOB read returning slot bits to the caller.
- Blocker: the index is kernel-managed; the app-side producer is unpinned and
  the obvious IPC race oracle is a negative on the same build number.
