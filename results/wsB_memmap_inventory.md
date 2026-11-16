# WS-B — Memory-mapping inventory across app-openable IOKit user clients

Device: iPhone14,6 (A15 / t8110) · iOS 27.0.1 / 24A446 · kernelcache
`lab/kc/kernel-24A446.decompressed` (base `0xfffffff007004000`).
Method: static (capstone + `uc_paths.Image` vtable/region/string-xref helpers),
read-only. Generator: `lab/kc/wsB_memmap_inventory.py`
(`--json results/wsB_memmap_inventory.json`). DOI/status of each row below.

**Reachability basis for uid 501 (sandboxed app)** — `results/iokit_surface_map_2026-10-28.txt`
and `results/iokit_selsweep_nondisplay_2026-11-06.txt`: `IOSurfaceRoot` (type 0),
`AppleJPEGDriver` (type 0), `IOMobileFramebuffer` (types 0–7), `H1xANELoadBalancer`
(type 1) all open and dispatch from an app container. `AppleM2ScalerCSCDriver`
opens (type 0) but only selector 0 responds (Unsupported). `AGXAccelerator` opens
at a nonzero type.

**Evidence convention** — every row cites the handler VA and the decisive
instructions. "Reachable" = the owning IOService was opened and dispatches from
uid 501 in prior on-device sweeps.

---

## Section 0 — Headline and one correction to prior scoping

The generic map syscall path (`IOConnectMapMemory` / `IOConnectMapMemory64`) is
**dead for every app-openable user client except two**, because the only thing it
does is call the client's `clientMemoryForType` (IOUserClient vtable slot 178,
`+0x590`), and that method is the base **`kIOReturnUnsupported` stub** for almost
every client. Prior scoping recorded the live implementer set as **only
IOMobileFramebuffer**. That is incomplete on 24A446:

| client class | kext | slot 178 handler | body | reachable from uid 501 |
|---|---|---|---|---|
| `IOMobileFramebufferUserClient` | IOMobileGraphicsFamily | `0xfffffff009ac7a38` | real | yes (types 0–7) |
| `H11ANEInUserClient`, `H11ANEInDirectPathClient`, `H1xANELoadBalancerClient`, `H1xANELoadBalancerDirectPathClient`, `ANEClientInterface` | AppleH11ANEInterface | `0xfffffff008a029cc` | real | **yes (H1xANELoadBalancer, type 1)** |
| `IOSurfaceAcceleratorClient` | AppleM2ScalerCSCDriver | `0xfffffff008d02198` | `kIOReturnError (0xe00002bc)` stub | yes but dead |
| `IOSurfaceRootUserClient`, `AppleJPEGDriverUserClient`, `AGXDeviceUserClient`, `IOGPUDeviceUserClient`, `AppleKeyStoreUserClient`, Mesa | respective | inherit base stub `0xfffffff00a9c1524` | `kIOReturnUnsupported` | n/a |

Base stub (evidence):
```
0xfffffff00a9c1524  bti c
0xfffffff00a9c1528  mov  w0, #0x2c7
0xfffffff00a9c152c  movk w0, #0xe000, lsl #16     ; 0xe00002c7 kIOReturnUnsupported
0xfffffff00a9c1530  ret
```
So the map axis has **two live implementers**, not one: **IMF (type 3 only)** and
**ANE (type-keyed)**. The ANE one is new and is the top-ranked candidate below.

> **Post-hoc closure (2026-11-08, STATUS §212) — the ANE candidate is CLOSED.**
> This section, row 1.3, §4.2/§6.3 and candidate #1 were written from the static
> 24A446 image (this inventory is the 2026-11-06 §162 snapshot). The ANE
> `clientMemoryForType` path was subsequently closed by status §212: the descriptor
> table at `UC+0x188` is **never populated** from any app-reachable selector (the
> `ANE_MemoryMapRequest` population is `blraa`-dispatched from a
> privileged/kernel-side handler with **0** BL/data-pointer references in the full
> 64 MB KC), confirmed live by the `anemapio` probe — `IOConnectMapMemory64` types
> **0–20** all return `kIOReturnBadArgument` (`0xe00002c2`), and the stateful B5/B6
> recheck returns `kIOReturnNotFound` (`0xe00002f0`) with **no mapping**. So the
> "POSITIVE (reachable)" verdicts below mean only that the *handler* is real and
> the *service* opens — **no descriptor is ever returned on the app path**, and
> candidate #1's ownership/lifetime question is therefore unreachable from uid 501.
> Receipts: `STATUS.md` §212; `results/krw_probe_2026-11-10b/anemapio.txt`;
> `results/ane_b5_b6_stateful_recheck_2026-11-11.md`;
> `results/krw_probe_2026-11-11j/anemapio_state.txt`. See STATUS §4 ("all wsB
> memmap inventory candidates are now closed") and §162 for the full closure list.

Two hooks stay closed by prior work, reported for completeness:
- §121 `clientMemoryForType` — **NEGATIVE-by-prior-work** for the type/index
  interpretation of the *generic* slot; see Section 2 for the 24A446 correction.
- §136 `withAddressRange(...,task)` — **NEGATIVE-by-prior-work**: the user address
  is resolved in the app's own map, so no cross-task aliasing.

---

## Section 1 — Memory-descriptor creation (who manufactures the `IOMemoryDescriptor*`)

The generic map path never accepts a descriptor from userspace; it consumes one
returned by a kernel handler. Below is what each app-openable client can hand
back, and whether its contents/geometry are attacker-influenced.

| # | producer | evidence | descriptor origin | uid-501 reachable | verdict |
|---|---|---|---|---|---|
| 1.1 | base `IOUserClient::clientMemoryForType` | `0xfffffff00a9c1524` (`mov w0,#0x2c7;ret`) | none — never returns a descriptor | n/a | **NEGATIVE** |
| 1.2 | `IOMobileFramebufferUserClient::clientMemoryForType` | `0xfffffff009ac7a38`: `cmp w1,#3; b.ne →0x9ac7a8c`; `ldr x0,[x0,#0x3b8]`; `ldr x8,[x16,#0xa0]!; blraa x8,x16`; `str x0,[x20]` | `[self+0x3b8]`, a **DCP service property object** obtained via `IORegistryEntry::copyProperty("function-frame_swap")`. Set at `0xfffffff009aa9f54` (`str x0,[x19,#0x3b8]`), where `x0 = fn([x19+0x198], "function-frame_swap")`. Only `type==3` returns it; other types return success **without** writing `*memory`. | yes (types 0–7) | **POSITIVE (reachable)** / descriptor kernel-owned |
| 1.3 | ANE `clientMemoryForType` (shared by all 5 ANE client classes) | `0xfffffff008a029cc`: `ldr x0,[x19,#0x188]`; `bl 0x89ff32c`; `… ldr x8,[x16,#0x20]!; blraa`; `str x23,[x22]` | descriptor looked up in a **type-keyed table at `[device+0x108]`** (open-addressed hashmap: helper `0x89ff504` computes `key mod capacity`, bounds-checks `idx < count`, walks buckets at `[+0x0]`, count `[+0x10]`). Table populated by ANE's memory-map selectors (`ANE_MemoryMapRequest`, `ANE_MapMutableWeightsBuffer`, `createANESurface`). `type` is a hash **key**, not pinned. | **yes (type 1)** | **POSITIVE (handler reachable)** / descriptor kernel-owned — **CLOSED for the app path** (table `UC+0x188` never populated; no descriptor ever returned — Section 0 note, STATUS §212) |
| 1.4 | `IOSurfaceAcceleratorClient::clientMemoryForType` | `0xfffffff008d02198`: `mov w0,#0x2bc; movk w0,#0xe000,lsl#16; ret` | none (`0xe00002bc` kIOReturnError) | service opens, method dead | **NEGATIVE** |
| 1.5 | `IOSurfaceRootUserClient` descriptor creation | table A sel 0/6/7 → `create_surface`/`create_surface_fast_path`/`create_surface_client_mem` (`0x9c614e4` / `0x9c62478` / `0x9c6289c`) | allocation via IOSurface allocator; user fields (size, plane offset) recorded via `setProperty("IOSurfaceAllocSize"/"IOSurfaceOffset"/"IOSurfacePlaneOffset")` — see `0xfffffff009c62a04` (`add x1,…#0x6a3` = `IOSurfaceAllocSize`) → `[x19 vtable+0x100]` | yes (type 0) | **NEGATIVE for descriptor fabrication** (kernel allocates); bounds see §3 |
| 1.6 | AGX / IOGPU / JPEG / KeyStore | slot 178 = base stub | none via map path | n/a | **NEGATIVE** |

Net: no app-openable client lets uid 501 *name or build* the descriptor that the
map path consumes. The two live ones return kernel-owned descriptors.

---

## Section 2 — Client mapping interfaces

### 2.1 Generic `IOConnectMapMemory` / `IOConnectMapMemory64`

Kernel entry points (MIG): `_Xio_connect_map_memory` `0xfffffff00a375dc8` and
`_Xio_connect_map_memory_into_task` `0xfffffff00a3725a0`; both tail-call the same
helper `0xfffffff00a9cda88`. Decisive sequence in the helper:

```
0xfffffff00a9cdb3c  ldr  x16,[x19]
0xfffffff00a9cdb44  mov  x17,#0x590
0xfffffff00a9cdb48  add  x16,x16,x17
0xfffffff00a9cdb4c  ldr  x8,[x16]          ; clientMemoryForType
0xfffffff00a9cdb50  add  x2,sp,#0xc        ; &options
0xfffffff00a9cdb54  mov  x3,sp             ; &memory
0xfffffff00a9cdb58  mov  x0,x19
0xfffffff00a9cdb5c  mov  x1,x21            ; type  (from userspace)
0xfffffff00a9cdb64  blraa x8,x16
0xfffffff00a9cdb7c  ldrh w8,[x0,#0x36]     ; descriptor flags
0xfffffff00a9cdb80  tbnz w8,#0, fail       ; bit0 set -> refuse
0xfffffff00a9cdb84  ldr  w3,[sp,#0xc]      ; options from clientMemoryForType
0xfffffff00a9cdb88  bfxil w3,w26,#0,#0xc   ; OR-in user options [11:0]
0xfffffff00a9cdb90  mov  x1,x20            ; task
0xfffffff00a9cdb94  mov  x2,x24            ; *address (kernel-set)
0xfffffff00a9cdb98  mov  x4,#0             ; offset  = 0
0xfffffff00a9cdb9c  mov  x5,#0             ; length  = 0
0xfffffff00a9cdba0  bl   0xfffffff00a990a70 ; IOMemoryDescriptor::createMappingInTask
0xfffffff00a9cdbe4  …    vtable+0x78        ; getVirtualAddress
0xfffffff00a9cdbf4  str  x0,[x23]          ; *address = mapped VA
0xfffffff00a9cdc04  …    vtable+0x88        ; getLength -> *x25
```

**uid 501 controls exactly two things: `type` and `options[11:0]`.** Offset,
length, task and target address are kernel-determined (offset/length hard-wired
to 0 → the *whole* descriptor). `options` is masked to 12 bits
(`kIOMapUserOptionsMask`), see Section 5.

| # | interface | handler VA | uid-501 control | verdict |
|---|---|---|---|---|
| 2.1 | `IOConnectMapMemory64` → `clientMemoryForType` | `0xa375dc8` → `0xa9cda88` | `type`, `options[11:0]` | **POSITIVE reachable** |
| 2.2 | offset/length | `0xa9cdb98/0xa9cdb9c` (`mov x4,#0; mov x5,#0`) | none | **NEGATIVE** |
| 2.3 | map-into-task variant | `0xa3725a0` | task is kernel-resolved, not attacker-named | **NEGATIVE** |

### 2.2 IOSurfaceRoot is *not* mapped through `clientMemoryForType`

`IOSurfaceRootUserClient` inherits the base stub, so its mapping goes through
table-A selectors instead (Section 3, rows 3.3–3.5). This matches prior §121.

---

## Section 3 — Offset / length / plane validation

| # | interface | evidence | control / bound | verdict |
|---|---|---|---|---|
| 3.1 | generic map offset/length | `0xa9cdb98 mov x4,#0` / `0xa9cdb9c mov x5,#0` | no user offset/length at all | **NEGATIVE** (nothing to overflow) |
| 3.2 | generic map `options` | `0xa9cdb88 bfxil w3,w26,#0,#0xc` | only `[11:0]` reach; see §5 | **NEGATIVE for length** |
| 3.3 | IOSurface create `IOSurfaceAllocSize`/`IOSurfaceOffset`/`IOSurfacePlaneOffset` | string `0xfffffff0078a26a3` (`IOSurfaceAllocSize`) xref `0xfffffff009c62a04`/`0xfffffff009c62594`; plane keys `0x78a26df`/`0x78a26f4` | user fields are *stored as properties* and the allocation is sized by the IOSurface allocator; offsets fed through `bounded_ptr` | **NEGATIVE / UNKNOWN** — prior §131: variable-size handlers self-bounded, no over-declared store to depth ≤4 |
| 3.4 | IOSurface `bounded_ptr` overflow guard | string `0xfffffff0078a247b` xref `0xfffffff009c40b3c`, `0xfffffff009c6fb20` | `bounded_ptr::operator+=` aborts on offset+len overflow | **NEGATIVE (hardened)** |
| 3.5 | IOSurface `map_client_shared` (sel 36/38) | table A `sel36 fn=0x9c601c0 so=2`, `sel38 fn=0x9c6025c so=4`; internal `map_client_shared` `0x9c6856c`/`0x9c68844` | shared-region mapping returns handle+size; range bounded by the shared region the root tracks (`%08x not known by IOSurfaceRoot`) | **UNKNOWN** (no length overflow found; geometry not fully proven) |
| 3.6 | IOSurface memory pool (sel 47/48/49) | `ensure_memory_pool_memory` `0x9c64ec8`, `flush_memory_pool` `0x9c651c4`, `gather_memory_pool_data` `0x9c654c0` | pool-managed, kernel-sized | **NEGATIVE / UNKNOWN** |
| 3.7 | IMF/ANE map length | IMF returns whole DCP descriptor; ANE returns whole table entry | no user length | **NEGATIVE** |

---

## Section 4 — Backing-object ownership and lifetime

| # | object | evidence | ownership | uid-501 reachable | verdict |
|---|---|---|---|---|---|
| 4.1 | DCP `function-frame_swap` memory object | stored `0xfffffff009aa9f54`; zeroed `0xfffffff009aa40c0`, `0xfffffff009a97a80` (release paths) | owned by the DCP service object `[self+0x198]`; IMF client only borrows it. `clientMemoryForType` returns it via `vtable+0xa0` and the map path retains it through `IOMemoryMap`. | yes | **UNKNOWN** — no evidence of free-before-map; the map holds a descriptor ref |
| 4.2 | ANE type-keyed descriptor table | `[device+0x108]`, lookup `0x89ff504`; populated by ANE memory-map selectors | owned by the ANE device object; entries removed by `ANE_MemoryUnMapRequest` / `dartUnmapHandler` | yes | **UNKNOWN** — need to check insert/remove ordering vs. an outstanding `IOMemoryMap` (moot on the app path: table never populated — Section 0 note) |
| 4.3 | `IOSurfaceRootUserClient` object itself | prior §133: CVE-2026-112477 lookup/teardown race; 0x148 bytes, `site.IOSurfaceRootUserClient`, zone ptr `0x807a100` | zone-allocated | yes | **NEGATIVE (prior)** — race victim not groomable |
| 4.4 | IOSurface shared-memory handle | `IOSurfaceRootUserClient: asked to allocate client shared id %08x not known by IOSurfaceRoot` (`0x78a4ac8`) | root-tracked | yes | **NEGATIVE** (id must be known to root) |

No dangling-mapping primitive (map outliving a free) was found in the static
evidence for 4.1/4.2; the two live paths both hand out objects with a service
owner and the generic map path takes a descriptor reference (`createMappingInTask`
→ `IOMemoryMap`).

---

## Section 5 — Permission / protection transitions

| # | mechanism | evidence | effect | verdict |
|---|---|---|---|---|
| 5.1 | user map options | `0xfffffff00a9cdb88 bfxil w3,w26,#0,#0xc` | user may overwrite **only bits [11:0]** of `options` = `kIOMapUserOptionsMask` (cache modes: inhibit/write-thru/copyback/write-combine). | see 5.2 |
| 5.2 | `kIOMapReadOnly = 0x1000` | bit 12 is **outside** the 12-bit user mask | uid 501 **cannot** clear a read-only mapping or force one writable through `options`; direction comes from the descriptor's `kIODirection`. | **NEGATIVE** (no read-only→writable flip) |
| 5.3 | IMF options | `0x9ac7a38` never writes `*x2`; helper pre-zeroes options (`str wzr,[sp,#0xc]`) | IMF mapping options = user cache bits only, no `kIOMapReadOnly` | **NEGATIVE** |
| 5.4 | ANE options | `0x8a029cc`: `str x23,[x22]` writes `*memory`; `str w8,[x21]` with `w8=1` writes `*options = 1` | `*options = 1` = `kIOMapAnywhere` (a placement hint, not a protection bit); still `< 0x1000`, so user cache bits apply, no read-only bypass | **NEGATIVE** |
| 5.5 | `kIODirectionOut/InOut` to CPU | `createMappingInTask` protection is derived from descriptor direction; user cannot change direction | a strictly `kIODirectionOut` (device→) descriptor is not made writable by the map call | **NEGATIVE (no user path to flip)** |
| 5.6 | IOSurface CPU lock/unlock | IOSurface lock/unlock selectors bound the *IOSurface* object, not an IOConnectMapMemory mapping | not a permission transition on the map path | **NEGATIVE for this axis** |

The generic path is deliberately hardened: user-supplied attribute bits are
confined to the cache-mode nibble, and the protection/direction bit (`0x1000`)
is out of reach.

---

## Section 6 — Cleanup / async completion

| # | path | evidence | verdict |
|---|---|---|---|
| 6.1 | async table-A selectors | `results/iosurface_table_a_24A446.json` marks sel 17 and sel 40 `async=1` (also sel 57 `append_transaction` `0x9c60a60`) | **UNKNOWN** — no DMA/write into a mapping whose owner was freed was found in static evidence |
| 6.2 | IMF swap/fence async | DCP strings `async_remap_lock`, `iomfb_swap_fn`, `function-frame_swap`; ANE `dartMapMemoryDescriptor`, `dartUnmapMemoryDescriptor` | **UNKNOWN** — async remap exists, but no confirmation that a freed mapping is the DMA target |
| 6.3 | ANE unmapping vs. outstanding map | `ANE_MemoryUnMapRequest`, `aneValidateVnodeFromMappedAddress`, `updateMemoryDescriptor` (`0x7448eb2`) | **UNKNOWN** — the classic "unmap while mapped" race is plausible here and is the highest-value follow-up (see candidate #1) — **no longer a follow-up: the table is never populated on the app path, so no mapping is returned (Section 0 note, STATUS §212)** |
| 6.4 | IOSurface teardown ordering | `IOSurface released with non-zero client retain count` (`0x78a316d`), `IOFence …queue is not empty` (`0x78a31af`) | **NEGATIVE** — retain-count asserts guard teardown |

No confirmed use-after-free write primitive on this axis; 6.3 is a candidate for
targeted dynamic work, not a static conclusion.

---

## Ranked candidate list

1. **ANE `clientMemoryForType` `0xfffffff008a029cc` — CLOSED (was HIGH; closed 2026-11-08).**
   *Superseded:* the static premise below ("maps a type-keyed kernel object", reachable
   via `H1xANELoadBalancer` type 1) holds for the *handler*, but the descriptor table
   at `UC+0x188` is never populated from any app-reachable selector, so the map path
   never returns a descriptor — every `IOConnectMapMemory64` type returns
   `0xe00002c2` and the stateful B5/B6 recheck returns `0xe00002f0` with no mapping.
   The "next steps" below (enumerate types, check unmap-vs-map ordering) cannot be
   reached from uid 501. **CLOSED** — STATUS §212 + `anemapio` receipts (see the
   closure note in Section 0). The original static text is retained for provenance:
   The only app-reachable `clientMemoryForType` that maps a **type-keyed** kernel
   object and does **not** pin `type`. Reachable from uid 501 via
   `H1xANELoadBalancer`, type 1 (selsweep: 8 selectors reached). Next steps:
   enumerate the valid `type` values and the descriptor class stored at
   `[device+0x108][type]+0x18`; check whether `ANE_MemoryUnMapRequest` /
   `dartUnmapHandler` can free an entry that an outstanding `IOConnectMapMemory64`
   still maps (Section 4.2 / 6.3).
2. **IMF `clientMemoryForType` type 3 (`function-frame_swap`, DCP) — MEDIUM.**
   Reachable at all IMF types; maps a DCP device-property memory object whole.
   Value is in whether that DCP range is writable-with-privilege by a GPU-less
   app; the map path forces offset/length 0 and cannot set `kIOMapReadOnly`.
   Follow-up: resolve the DCP descriptor's `kIODirection` at creation.
3. **IOSurface table-A shared-map / memory-pool (sel 36/38, 47/48/49) — MEDIUM.**
   Reachable, but prior §131 found the variable-size handlers self-bounded and
   §133 found the one known race victim un-groomable. Only worth further work if a
   new geometry bug appears; currently **NEGATIVE/UNKNOWN**.
4. **Permission transition via `options` — LOW (settled NEGATIVE).**
   `kIOMapReadOnly` is outside the 12-bit user mask; drop unless a client writes
   `options` with the read-only bit already set and direction can be abused.
5. **`IODARTMapperClient` — DROP (unreachable).**
   Selectors `0xa,0xb,0xc,0xd,0xe,0xf,0x10,0x6f,0xde` (`externalMethod`
   `0xfffffff009906e58`, vtable slot 168) belong to `IODARTMapperClient`
   (`com.apple.driver.IODARTFamily`, hierarchical under `AppleT8110DART`).
   `AppleT8110DART`/`IODARTFamily` are **not** in the openable-kext set and prior
   on-device work refused them at every type, so this selector surface is not
   reachable from uid 501. Cited for completeness; **NEGATIVE (unreachable)**.

---

## Files and reproduction

- Generator: `lab/kc/wsB_memmap_inventory.py`
  (`/usr/bin/python3 lab/kc/wsB_memmap_inventory.py --json results/wsB_memmap_inventory.json`),
  stdlib + capstone only.
- Machine output: `results/wsB_memmap_inventory.json`.
- Inputs reused (read-only): `lab/kc/kernel-24A446.decompressed` (+ `.symbols.json`),
  `lab/kc/uc_paths.py`, `lab/kc/funcstarts.py`,
  `results/iosurface_table_a_24A446.json`, `results/imf_selector_map_24A446.txt`,
  `results/imf_selsweep_2026-11-06.txt`, `results/iokit_surface_map_2026-10-28.txt`,
  `results/iokit_selsweep_nondisplay_2026-11-06.txt`,
  `results/dart_client_surface_24A446.txt`.

### Item requiring human/on-device verification
- ~~Candidate #1 (ANE type-keyed descriptor ownership/lifetime) is static-UNKNOWN;
  it needs a dynamic check of the descriptor class and the unmap-vs-map ordering,
  which cannot be settled from the kernelcache alone.~~ **RESOLVED — the dynamic
  check ran (2026-11-08/11) and closed it:** no app-reachable selector populates
  `UC+0x188`, so no mapping is ever returned and no unmap-vs-map ordering exists to
  test on the app path. CLOSED, STATUS §212 + `anemapio` receipts (Section 0 note).
  The residual is scoped, not "under test": an *independently obtained* valid ANE
  program state could in principle reach B5/B6, but the app-reachable path supplies
  no source of that state (STATUS §212; `ane_b5_b6_stateful_recheck_2026-11-11.md`).
