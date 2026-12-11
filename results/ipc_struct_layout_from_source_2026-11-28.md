# ipc index object — structural facts from Apple's source, type still unnamed

<!--
[INPUT]: apple-oss-distributions/xnu tag xnu-12377.121.6 (osfmk/ipc/ipc_port.h,
         ipc_space.h) — nearest published source to the device's xnu-13432.2.10;
         fn 0xa20b788 field accesses; free path 0xa214eac.
[OUTPUT]: this receipt; the residual narrowed (ipc_port layout confirmed; x27 not the port).
[POS]: round-30 — records what the public source settles and what it cannot, so the lead is
       not re-walked and the remaining gap is exact.
-->

Date: 2026-11-28
Image: `lab/kc/kernel-24A446.decompressed` (device, xnu-13432.2.10~2). No device operation.

## 1. What Apple's published source settles [O]

From `osfmk/ipc/ipc_port.h` (tag `xnu-12377.121.6`; the exact `13432.x` tag is not published —
newest upstream tag is `12377.121.6`, so this is the nearest source and carries version-drift
caveat):

```c
struct ipc_port {
    struct ipc_object  ip_object;      /* +0x00 */
    union { … struct waitq ip_waitq; }; /* +0x08 … */
    struct ipc_mqueue  ip_messages;
    union { ip_receiver / ip_destination / ip_timestamp; };
    union { ip_kobject / ip_nsrequest; };
    union { ip_imp_task / ip_sync_inheritor_port / …; };
    union { ip_pid / ip_twe / ip_pdrequest; };
    ipc_port_request_table_t ip_requests;   /* +0x68  <<< the request table */
    struct turnstile  *ip_send_turnstile;   /* +0x70 */
    mach_vm_address_t  ip_context;          /* +0x78 */
    natural_t          ip_impcount;         /* +0x80 */
    mach_port_mscount_t ip_mscount;         /* +0x84 */
    mach_port_rights_t  ip_srights;         /* +0x88 */
    mach_port_rights_t  ip_sorights;        /* +0x8c */
};                                          /* 144 = 0x90 in release */
```

This **matches the binary fingerprint exactly** (`ldr x16,[xN,#0x68]` for the table, struct
size 0x90 for the last field at +0x8c), so the table at `+0x68` is `ipc_port.ip_requests`,
i.e. a **per-port** request table, not the space's.

`ipc_space` was also read: its `+0xc` is `is_table_hashed` (an entry count), and it has no
`+0x68` table — so the space is ruled out for the +0x68 access.

## 2. What the caller actually touches [O]

In fn `0xa20b788` the object in `x27` is only ever accessed as:

```asm
0xa20be18  ldr  w20, [x26, #8]
0xa20c080  ldr  w26, [x27, #0xc]
```

There is **no `[x27+0x68]`** anywhere in the function — the port whose `ip_requests` sits at
+0x68 is `x0` inside the *callee* (`0xa214eac`), not this object. So `x27` cannot be shown to
be an `ipc_port`, and per the source an `ipc_port`'s `+0xc` falls inside `ip_object`/`waitq`
(pointer/flag material), not an index field.

## 3. Result

- **Confirmed**: the request table is `ipc_port.ip_requests` (+0x68), struct size 0x90.
- **Not established**: the type of the object in `x27` (it has a u32 at +8 and a u32 at
  +0xc, and is threaded through an ipc-right conversion helper), and therefore whether that
  +0xc value is a request index at all, let alone a user-influenceable one.
- The race-only verdict therefore stands unchanged, and the writer audit remains impossible
  without symbols — three independent routes (disassembly, helper probing, published source)
  converge on the same wall.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a20b788 60
```
Source: `https://raw.githubusercontent.com/apple-oss-distributions/xnu/xnu-12377.121.6/osfmk/ipc/ipc_port.h`
