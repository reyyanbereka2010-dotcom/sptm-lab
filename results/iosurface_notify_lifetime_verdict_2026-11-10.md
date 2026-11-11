# CVE-2026-112477 (IOSurface notify) on 24A446 — lifetime and exploitability verdict

Measured on `lab/kc/kernel-24A446.decompressed` (kext `com.apple.iokit.IOSurface`)
and on device (MiPhone, iPhone14,6, T8110, 27.0.1 / 24A446, uid 501).

Scope: close the 2026-11-07 18:57:35 panic thread. Question: is the stale-client
dereference reachable as a kernel R/W primitive, or is it DoS-only?

## 1. Object graph (all offsets measured)

| Object | Size | Where |
|---|---|---|
| notify list owner | `IOSurfaceRoot` 0x4a0 | global singleton; lock `+0x150`, head `+0x188` |
| registration node | plain struct, no vtable | allocated `0x9c6ff6c`; linked `node+0/+8` into `root+0x188` |
| registrant | `IOSurfaceRootUserClient` 0x148 | cached root ptr at `+0xe8`; node back-ref at `node+0x58` |
| node payload | queue object at `node+0x10` | init `0x9c7014c(node+0x10, [args+0x10], struct[0], struct[8])` |

Selector ABI (table A @ `0xfffffff008077620`, row 0x11):
`si=0, structIn=24, async=1`. Handler `0x9c5f9c4`:

```
x1 = [args+0x10]          ; async ref, non-null or 0xe00002c2
x3 = client
x2 = [args+0x30]          ; 24-byte struct
x0 = [client+0xe8]        ; root
b  insert 0x9c5c1c0
```

`insert 0x9c5c1c0` (dup key): `(node+0x20 == struct[8]) && (node+0x58 == client)`
→ `0xe00002c9` (kIOReturnInternalError). Else allocate + link:
`[node]=head; [head+8]=node; [root+0x190]=node; [node+8]=&root+0x188`.

Selector 0x12 → `remove 0x9c5c2c4`: the **only** unlink+free of a node.
Callers of remove: `0x9c5fa00` (selector trampoline) and `0x9c63cac`
(internal wrapper `0x9c63ca4`). No other static caller.

## 2. Teardown does not purge

`IOSurfaceRootUserClient` dtor `0x9c60fd4`:

* iterates the `+0x108` array (count `+0x110`), PAC-authenticates each entry,
  calls entry `vtable+0x28` (release), zeroes the slot;
* frees the array (`0x9c6fedc`) and sets `+0x108=0`, `+0x110=0`;
* frees `+0xd8` IOLock (`0x9c6fefc`) and zeroes it; frees `+0xe0`;
* releases the `+0xf8` PAC'd pointer; `OSObject::free`.

There is **no walk of `root+0x188` and no call to the remove path**. Consequently
`node+0x58` remains pointing at the destroyed client for every registration the
client ever made. This is not a narrow race — it is the invariant on 24A446.

Empirical confirmation: panic 2026-11-07 18:57:35 — VTDraw died 18:43:23, was not
in the 153-process stackshot, yet its node was walked 14 min later by an AGXG14P →
IOGPU completion broadcast. Registers `x22 = 0xffffffe0d06d3260` (freed client),
`x0 = [client+0xd8] = 0`, fault `lck_mtx_lock` `casa` `far=0x8`.

24B119 fix boundary (from the same kext in the fixed kernel): registration
`0x9c98390` tests dead flag `client+0xf1`; purge `0x9c98614` sets it; delivery walk
`0x9c985a0` remains unguarded. 24A446 has no `+0xf1` access at all.

## 3. Exploitability: no write primitive

Assume the ideal case — the freed 0x148 client is fully reclaimed with
attacker-controlled bytes. The delivery path `walk 0x9c5c3c0` → `callback 0x9c66018`
then reaches exactly two attacker-influenced sinks:

1. `ldr x0,[client+0xd8]; bl lck_mtx_lock` — `lck_mtx_lock(P)` fast path is
   `mov x8,0; ldr w9,[tpidr_el1+0x4e8]; add x10,P,8; casa x8,x9,[x10]`.
   A 4-byte store of the **per-CPU ownership token** (not attacker-chosen), and
   only when `[P+8]==0`. `lck_mtx_unlock` then clears it. No persistent effect.
2. `0x9c6599c(client, idx, &out)` — bounds-checked read of
   `[client+0x108 + idx*8]`, then

   ```
   autda x16, x17      ; x17 = slot address with top16 <- 0xf69b
   xpacd; cmp; b.eq else brk #0xc472
   ```

   The stored pointer is PAC-signed with the **slot address as the modifier**, so a
   forged entry cannot authenticate. Failure is `brk`, i.e. a panic, not control.
   The follow-up `[entry+0x10] == [client+0x118]` mismatch is likewise a panic
   (`0x9c6fc18`).

The node itself is never freed by teardown, so `node+0x10` (the enqueue target
`0x9c7013c`) is not attacker-reclaimable either. Controlled reclaim of the client
moves the panic site; it does not produce a read, a leak, or a write.

## 4. Verdict

```
CVE-2026-112477 on 24A446
  root cause : missing notify-node purge at IOSurfaceRootUserClient teardown
               (no +0xf1 dead flag, unlike 24B119)
  trigger    : register notify, client dies, later surface/GPU event walks list
  reliability: deterministic (invariant, no race required)
  primitive  : kernel panic (DoS). NOT an R/W primitive, even with ideal reclaim.
  blocker    : callback sinks are PAC-hardened (autda/xpacd, address-diverse)
               or write a non-attacker per-CPU token conditionally
```

The thread is closed as a privesc path. Retained value: a deterministic
kernel-DoS repro and a validated map of the notify lifecycle.

## 5. If this is ever revisited

The only way this becomes a primitive is an independent kernel address leak
(KASLR + heap) *plus* a PAC bypass that yields a validly signed array entry.
Neither exists in the current workspace. Without both, do not spend device
reboots on it.
