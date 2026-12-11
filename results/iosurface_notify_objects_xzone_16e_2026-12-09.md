<!--
[INPUT]: lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 (target),
         com.apple.iokit.IOSurface; lab/kc/va_disasm.py (capstone decode);
         XNU source /path/to/sptm-resources/lab/tmp_work/xnu-main
         (osfmk/kern/kalloc.h kalloc_type_view + kalloc_type_flags_t);
         results/iosurface_uaf_CVE-2026-112477_16e_2026-12-09.md (prior model);
         skill xzone_malloc (type isolation / tagging rules).
[OUTPUT]: the measured kalloc_type view inventory for every IOSurface notify-path
          object (exact size + flags), and the reclaim verdict under xzone type
          isolation for the CVE-2026-112477 notify UAF victim.
[POS]: consumes the prior notify-UAF receipt and corrects its victim attribution:
       the object the notify dispatch dereferences is NOT the 0x20
       site.IOSurfaceEventNotifierClient. Adds the reclaim half of the lead.
       Claims no primitive and no device run.
-->

# IOSurface notify-path object model + xzone reclaim verdict (16e / 24A446)

Date: 2026-12-09
Target: iPhone 16e, `iPhone17,5`, A18/T8140, iOS 27.0.1 `24A446`, uid 501.
Kext: `com.apple.iokit.IOSurface`.
Standing verdict unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 0. Result in one screen

Reading the kernel's own `kalloc_type` view table (`__DATA_CONST`, stride `0x40`,
`kt_zv.zv_name` at `+0x10`, `kt_flags` at `+0x28`, `kt_size` at `+0x2c`) gives the
committed size and bucket flags for every object in the IOSurface notify path.
Two facts change the prior receipt's model:

1. **`site.IOSurfaceEventNotifierClient` is only `0x20` bytes** (`flags 0xe4`, a
   `KT_PTR_ARRAY`). It is allocated at `0xa371078` and holds exactly two qwords at
   `+0x10`/`+0x18` plus a retain. It **cannot** be the object the notify dispatch
   dereferences at `+0xd8`/`+0x108`/`+0x110` (that needs a `≥0x120`-byte object).
2. The `≥0x120` object in that path is the **`IOSurfaceRootUserClient`**
   (`0x148`, `flags 0x61`), allocated at `0xa371a14` (vtable `0x8324700`). The
   notify *node* is `IOSurfaceNotifyRequest` (`0x60`, `flags 0x64`).

Under the `xzone_malloc` rules, **no IOSurface notify-path object is `KT_DATA_ONLY`**
(`flags & 0x8 == 0` for all of them). The reclaim target therefore lives in a
type-isolated *general pointer* bucket, and the CVE-2026-112477 UAF is a
panic/UAF oracle, not a directly reclaimable primitive (see §4).

## 1. Method (measured, host-only)

```sh
P=~/pwnenv/bin/python
A=lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
# view table starts at 0xfffffff008326e18; stride 0x40
$P /tmp/sizes.py          # reads zv_name/kt_flags/kt_size per view
```

`kalloc_type_view` layout (XNU, `osfmk/kern/kalloc.h:336`):
`kt_zv` (`zone_view`, 4 pointers = `0x20`) → `kt_signature` (`+0x20`) →
`kt_flags` (`+0x28`, u32) → `kt_size` (`+0x2c`, u32) → `kt_zearly`/`kt_zsig`.
`KALLOC_TYPE_CAST_FLAGS` (`kalloc.h:1593`) always ORs in `KT_CHANGED|KT_CHANGED2`
(`0x60`), so a committed `kt_flags` low byte reads as `0x60 | semantic-flags`.

`kalloc_type_flags_t` (`kalloc.h:303`):
`KT_DEFAULT 0x01 · KT_PRIV_ACCT 0x02 · KT_SHARED_ACCT 0x04 · KT_DATA_ONLY 0x08 ·
KT_VM 0x10 · KT_CHANGED 0x20 · KT_CHANGED2 0x40 · KT_PTR_ARRAY 0x80`.

## 2. Measured IOSurface `kalloc_type` inventory (`24A446`)

| view VA | size | flags | class |
|---|---:|---:|---|
| `0xfffffff008326e18` | `0x10` | `0x61` | `IOSurfaceRootParavirtMapperInterface` |
| `0xfffffff008326e58` | `0x4a0` | `0x61` | `IOSurfaceRoot` |
| `0xfffffff008326e98` | `0x18` | `0x64` | `IOSurfaceMemoryRegionNode` |
| `0xfffffff008326ed8` | **`0x60`** | `0x64` | **`IOSurfaceNotifyRequest`** (the list node) |
| `0xfffffff008326f18` | `0x60` | `0x64` | `IOSurfaceNotifyRequest` |
| `0xfffffff008326f58` | `0x60` | `0x64` | `IOSurfaceNotifyRequest` |
| `0xfffffff008326f98`..`0x327058` | `0x28` | `0x64` | `IOSurfaceSharedListEntry` (×4) |
| `0xfffffff008327098` | **`0x20`** | `0xe4` | **`IOSurfaceEventNotifierClient`** |
| `0xfffffff0083270d8` | **`0x20`** | `0xe4` | `IOSurfaceEventNotifierClient` |
| `0xfffffff008327258` | **`0x148`** | `0x61` | **`IOSurfaceRootUserClient`** |
| `0xfffffff0083272d8` | `0x48` | `0x61` | `IOSurfaceShared` |
| `0xfffffff008327318`..`0x327418` | `0x18` | `0xe4` | `IOSurfaceClientSharedListEntry` (×5) |
| `0xfffffff008327458` | `0x40` | `0x61` | `IOSurfaceDescriptorContext` |
| `0xfffffff008327498` | `0x20` | `0x61` | `IOSurfaceDescriptorComponent` |
| `0xfffffff0083274d8` | `0x48` | `0x61` | `IOSurfaceMemoryPoolBunch` |
| `0xfffffff008327518` | `0xb0` | `0x61` | `IOSurfaceMemoryPool` |
| `0xfffffff008327558` | `0x28` | `0x61` | `IOSurfaceSendRight` |
| `0xfffffff008327598` | `0x28` | `0x61` | `IOSurfaceWiredSendRight` |
| `0xfffffff0083275d8` | `0x60` | `0x61` | `IOSurfaceSmaMemoryRegion` |
| `0xfffffff008327618` | `0x30` | `0x61` | `IOSurfaceTransaction` |

The `0x0`-flags views (`IOSurfacePlaneInfo`, `IOSurfaceTransactionSerialized`, …)
are `kalloc_type_var_view`s (different layout); their `kt_size` field is not at
`+0x2c` and is not decoded here.

Flag decode: `0x61 = KT_CHANGED|KT_CHANGED2|KT_DEFAULT`; `0x64 =
KT_CHANGED|KT_CHANGED2|KT_SHARED_ACCT`; `0xe4 =
KT_CHANGED|KT_CHANGED2|KT_PTR_ARRAY|KT_SHARED_ACCT`. **No view sets `KT_DATA_ONLY`
(`0x08`).**

## 3. The allocation sites (measured)

| object | alloc site | view | evidence |
|---|---|---|---|
| `IOSurfaceNotifyRequest` (node) | register `0xa36eb70` @ `0xa36ebdc` | `0x8326ed8` | `adrp/add #0xed8; bl 0xa38291c` then `stp x8,x21,[x24,#0x50]` (node+0x58 = bound client) |
| `IOSurfaceEventNotifierClient` (`0x20`) | `0xa371078` @ `0xa37109c` | `0x8327098` | `stp x23,x22,[x19,#0x10]`; retains `x22` via `[x22]+0x20` |
| `IOSurfaceRootUserClient` (`0x148`) | `0xa371a14` @ `0xa371a2c` | `0x8327258` | `mov w2,#0x148; b 0xa3829dc` |
| `IOSurfaceRootUserClient` metaclass | `0xa371a84` | — | string `0x7a11cbf`; `mov w3,#0x148`; `str x16,[x0]` with vtable `0x8324700` |

The register path stores the caller's client into the node:
`0xa36ec08  stp  x8, x21, [x24, #0x50]` → `node+0x58 = x21 = x3` (the 3rd arg).
Both callers of `register` set `x3 = x0` (the incoming `this`):
`0xa376644 mov x3,x0; ldr x0,[x0,#0xe8]; b register` and
`0xa372378 ldr x1,[x2,#0x10]; mov x3,x0; ldr x0,[x0,#0xe8]; b register`.
So the object bound at `node+0x58` is the object the notify selector is invoked
on — the per-connection object, whose `+0xe8` is the `IOSurfaceRoot`.

## 4. Reclaim verdict under `xzone_malloc`

The CVE-2026-112477 UAF frees the object bound at `node+0x58` while a later
`dispatchNotify` (`0xa36ed70`) → `perRequestDispatch` (`0xa3789c8`) dereferences
it. Applying the xzone rules to the measured types:

1. **Type isolation blocks generic sprays.** The victim is a typed,
   pointer-bearing object (`flags 0x61` if it is the `IOSurfaceRootUserClient`,
   `0xe4` if it is the `0x20` array client). A same-bucket allocation is required;
   a generic `kalloc`/`IOMalloc` spray of the same size will not land in the
   bucket. This is the exact blocker `findings/wave1_zone_reclaim_2026-12-04.md`
   measured for the other app-reachable victims.
2. **Same-signature reclaim is kernel-controlled.** The only deterministic
   same-signature reclaim is *another `IOSurfaceRootUserClient`*
   (open a second connection) — but its `+0xd8`/`+0x108`/`+0x110` fields are
   kernel-initialised, so the reclaimed object is benign: the dispatch would walk
   a valid element array and send a mach message to `node+0x10`. No corruption.
3. **Attacker control of the reclaimed fields is the real gate.** To corrupt, an
   attacker must place chosen values at `fake+0xd8` (an `IOLockLock` operand),
   `fake+0x108` (array base) and `fake+0x110` (count). That needs a *different*
   pointer-bearing signature of compatible size whose content the app controls,
   co-resident in the victim's bucket (per-boot `kmem_shuffle`, ~11–13
   signatures/zone). No such co-tenant is demonstrated.
4. **Tagging is a non-issue on this device.** All types are non-`KT_DATA_ONLY`;
   with MIE/MTE off (`hw.optional.arm.FEAT_MTE*` read empty on the device,
   measured this session) there is no tag-on-free fault, so the stale deref does
   not fault — it reaches the consumer. That is *why* the lead is usable at all;
   it does not make it reclaimable.
5. **The element pointer is PAC-gated.** `lookupElement` (`0xa37834c`) auths the
   loaded array entry with `autda x16, 0x0000_0000_0000_f69b` (fixed diverter),
   so even a controlled `fake+0x108` cannot name an arbitrary kernel address
   without the PAC key.

**Verdict:** the notify UAF is a **panic/UAF oracle** on `24A446`, not a
reclaim-to-primitive path, unless a same-bucket attacker-content co-tenant is
found. This matches the lead's standing `lead (latent; delivery gated)` treatment
and extends it to the reclaim half.

## 5. What this corrects in the prior receipt

`results/iosurface_uaf_CVE-2026-112477_16e_2026-12-09.md` §3 labels the object at
`+0xd8/+0xe8/+0xf0/+0x108/+0x110` "`IOSurfaceEventNotifierClient`". The binary's
own `kalloc_type` table sizes that class at `0x20`; the `+0x108`/`+0x110` element
array cannot live in it. The `≥0x120` object in the path is the
`IOSurfaceRootUserClient` (`0x148`). The consumer-chain VAs in that receipt's §4.1
are unchanged and still correct; only the victim *class name/size* is corrected.

## 6. Decisive next step (needs a device run; destructive-class)

Landing the stale pointer needs a thread in `sel 17` register racing the
connection teardown in the same process. The existing harness is
`iosclirace sel17=<n> churn=<n> storm=<n> secs=<n>` (helper, `SSHServer.swift`
`cmdIOSCliRace`). Its designed failure marker **is a kernel panic** (`0xa373e0c`
removeNotifyForObj ordering), and a panic reboots the target, so the run is held
until the operator says go.

For the reclaim half, the only host-side step left is to pick a pointer-bearing
signature of size `0x148` whose content the app controls *and* verify it shares a
bucket with `IOSurfaceRootUserClient` on a live boot (`kmem_shuffle` is per-boot).

