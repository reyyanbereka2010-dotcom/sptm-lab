# CVE-2026-112576 — the consumer half: a shipped, app-reachable kernel-context reader of an app's OOL structure input (24A446)

Date: 2026-11-27 · Scope: host-only static analysis of `lab/kc/kernel-24A446.decompressed`
(A = iOS 27.0.1 build 24A446, iPhone14,6). Device unavailable (thermal) — every claim below is
from the shipped binary plus public/source cross-checks, each marked with its VA.

**VERDICT: CONSUMER-FOUND.**
`IOSurfaceRootUserClient` (kext `com.apple.iokit.IOSurface`, the user client of the app-openable
`IOSurfaceRoot` service) takes a client's **large OOL structure input** (`args->structureInputDescriptor`),
**maps it read-only into the kernel task** (`IOMemoryDescriptor::map(kIOMapReadOnly)` →
`createMappingInTask(kernel_task, …)`), and **parses the mapped bytes in kernel context**.
Selectors doing this in the regular dispatch table: **0, 9, 10, 11, 24, 26, 46, 47, 48, 54**
(all `checkStructureInputSize = kIOUCVariableStructureSize`, `checkEntitlement = NULL`).
This is exactly the shape the 27.2 fix targets (`code_signed && pmap == kernel_pmap_store →
copy-on-read`): the kernel's first touch of each page is a **kernel-pmap fault** that resolves
down the COW chain to the app-owned (in the interesting case: code-signed) object.

Prior reports called the missing piece "a kernel-thread Mach-msg receiver **or** an IOKit client
whose OOL input is kernel-mapped". The Mach-receiver half is **not instantiated** in this build
(§4); the IOKit half **is**, and §2 names it.

---

## 1. The IOKit OOL plumbing in 24A446 (verified)

**OOL threshold.** `io_connect_method*` treats structure input ≤ 4096 bytes inline
(`io_struct_inband_t`) and **> 4096 as OOL** (kernel check: `ool_input && ool_input_size <= 1<<12
→ kIOReturnIPCError`; device code at `0xfffffff00a9ced78–0xfffffff00a9ceda4`). Three entry points
carry the OOL form:

| site | VA | evidence |
|---|---|---|
| `is_io_connect_method_var_output` | `0xfffffff00a9ce430` (`mov w2, #0x20002` at `…ce430`) | |
| `is_io_connect_method` | `0xfffffff00a9ce9f4` | |
| `is_io_connect_method_async` | `0xfffffff00a9cedb4` | OOL gate at `…ced78`; `bl 0x…a99ad70` at `…cedbc` |

At each site: `inputMD = IOMemoryDescriptor::withAddressRange(ool_input, ool_input_size,
kIODirectionOut|kIOMemoryMapCopyOnWrite, current_task())`, stored at `args+0x40`
(`structureInputDescriptor`; device layout confirmed at the sites — `str x21,[sp,#0x90]` = args base
`sp+0x50` + `0x40`, next to `structureInput` at `+0x30` and its size at `+0x38`).

* `IOMemoryDescriptor::withAddressRange` = `0xfffffff00a99ad70` (call-site target of all three
  sites; body matches mac twin `0xfffffe0007b9e654`).
* `kIODirectionOut|kIOMemoryMapCopyOnWrite` = `0x20002` (IOMemoryDescriptor.h: `kIOMemoryMapCopyOnWrite = 0x00020000`).
* The option makes the descriptor's kernel-side view a **COW reference over the client's memory**
  (`memoryReferenceCreate(… | kIOMemoryReferenceCOW)` → `prot |= MAP_MEM_VM_COPY`,
  `IOMemoryDescriptor.cpp:509/836`), i.e. the fault path is a real copy chain (shadow), not a direct map.

**`map()` maps into kernel_task — proven in-binary.** `IOMemoryDescriptor::map(options)` =
`0xfffffff00a991724` (IOMemoryDescriptor vtable slot `0xe8`; readBytes = slot `0xc8` = `0xfffffff00a9919f8`,
writeBytes = `0xa991790`, getLength = `0xa991bfc`, all verified by body). Body: loads a global
`[0xfffffff007c6bf10]`, calls `getLength()` (slot `0xb0`), then tail-calls
`createMappingInTask` (`0xfffffff00a990a70`) with `options|1` (`kIOMapAnywhere`).
The macOS 27.0 KDK twin of the same function (`0xfffffe0007b94ffc`) loads
`_kernel_task` (`0xfffffe0007286610`) — so the global is `kernel_task` and the mapping lands in
**kernel_map**. (`IOMemoryDescriptor::map()` is documented "create a mapping in the kernel task";
the canonical driver idiom `structureInputDescriptor->createMappingInTask(kernel_task, 0,
kIOMapAnywhere|kIOMapReadOnly)` is exactly what the handlers below inline.)

## 2. The consumer: `IOSurfaceRootUserClient` (kext `com.apple.iokit.IOSurface`)

**Dispatch.** `IOSurfaceRootUserClient::externalMethod` = `0xfffffff009c6576c`:

```
0x…576c  bti c
0x…5770  adrp x8, 0x8077000 ; add x8, #0x620      ; x8 = &sMethodDescs   (0xfffffff008077620)
0x…5774  ldrb w9, [x0, #0x127]                     ; client restricted flag (entitlement-derived)
0x…5778  adrp x10, 0x8077000 ; add x10, #0xf80    ; x10 = &sMethodDescsRestricted (0xfffffff008077f80)
0x…5780  tst w9, #1 ; csel x3, x10, x8, ne         ; unentitled → regular table
0x…5788  mov w4, #0x3c                             ; 60 methods
0x…5794  b 0x…9c7024c                              ; kext stub → IOUserClient2022::dispatchExternalMethod
```
Stub `0x9c7024c` resolves (`[0x807b170]`) to `0xfffffff00a9d0774` = `IOUserClient2022::dispatchExternalMethod`.
The restricted table contains `s_restricted` stubs (`0x9c60b34` = `movz/movk w0,#0xe00002e2; ret`) at
16 selectors; **the regular table contains none** — ordinary (unentitled) apps get the real handlers.

**The regular table (`sMethodDescs`, stride 40 = `IOExternalMethodDispatch2022`) entries that
consume the OOL descriptor.** Each handler loads `[args+0x40]`, calls slot `0xe8` (`map`) on it with
`w1=0x1000` (`kIOMapReadOnly`), then slot `0x78` (`IOMemoryMap::getVirtualAddress`, body `ldr x0,[x0,#0x28]`
= `0xfffffff00a991378`) and slot `0xb0` (`getLength`) — then hands **(kernel VA, length)** to its parser:

| sel | entry bytes `st` / `ent` | handler | `ldr x0,[x2,#0x40]` | `desc->map(0x1000)` |
|---|---|---|---|---|
| 0 (create) | `0xffffffff` / 0 | `0xfffffff009c5f1e4` | `0x…f254` | `0x…f26c` |
| 9 (setValue) | `0xffffffff` / 0 | `0xfffffff009c5f484` | `0x…f4b4` | `0x…f4cc` |
| 10 (getValue) | `0xffffffff` / 0 | `0xfffffff009c5f59c` | `0x…f5f8` | `0x…f610` |
| 11 | `0xffffffff` / 0 | `0xfffffff009c5f7ac` | `0x…f7dc` | `0x…f7f4` |
| 24 | `0xffffffff` / 0 | `0xfffffff009c5fc18` | `0x…fc44` | `0x…fc5c` |
| 26 | `0xffffffff` / 0 | `0xfffffff009c5fda0` | `0x…fdfc` | `0x…fe14` |
| 46 | `0xffffffff` / 0 | `0xfffffff009c603d0` | `0x…0420` | `0x…0438` |
| 47 | `0xffffffff` / 0 | `0xfffffff009c60534` | `0x…0560` | `0x…0578` |
| 48 | `0xffffffff` / 0 | `0xfffffff009c6064c` | `0x…0678` | `0x…0690` |
| 54 | `0xffffffff` / 0 | `0xfffffff009c608b4` | `0x…08e0` | `0x…08f8` |

All ten entries: `scalarInputCount=0|1|2`, `checkStructureInputSize=0xffffffff
(kIOUCVariableStructureSize)` and `checkEntitlement` pointer `= 0 → NULL` (raw bytes in
`results/_sub_cow_consumer_ioseq_table_24A446.txt`). Contrast: sibling **sel 50**
(`0xfffffff009c60810`) deliberately **rejects** any descriptor (`ldr x8,[x2,#0x40]; cbz; else return
kIOReturnBadArgument` — 0xe00002c2) — the family is OOL-aware in both directions, which is why the mapping
handlers read as intentional consumers.

**The bytes are then read in kernel context.** e.g. sel 9 (`s_set_value` per public IOSurface
reverse engineering: `surface_id = *(u32*)input; OSUnserializeXML((char*)input+8, input+size)`):

```
0x…f4cc  ldr x8, [x16, #0xe8]!    ; desc->map()
0x…f4d0  mov w1, #0x1000          ; kIOMapReadOnly
0x…f4fc  blraa                    ; → IOMemoryMap*
0x…f500  mov x23, x0
0x…f4f4  (map)->[0x78]()          ; getVirtualAddress() → x23 = KERNEL VA of the client's pages
0x…f504  (desc)->[0xb0]()         ; getLength() → w2
0x…f538  cmp x23,#0; ccmp w2,#0xd, #0, ne; b.lo          ; need ≥13 bytes
0x…f550  bl 0x9c62d10             ; set_value(this, kernelVA, size, out)
0x…f56c  (map)->[0x28]()          ; release mapping
```
Sel 24 (`0x9c5fc18`) reads the mapped bytes through `sub_9c63eb8` (first dword = object id, record
fields at +8/+0x10 — `ldr w1,[x1]` at `0x9c63ee8`). Same idiom at sels 0/10/11/26/46/47/48/54.

## 3. App reachability (no entitlement)

* **Open**: device receipts show `IOSurfaceRoot` openable as **type 0 from uid 501**
  (`results/toolfix_live_ioscensus_sweep_2026-11-10.txt:23`; the lab's iospin/iosrace/selsweep
  harnesses opened it repeatedly as the sandboxed helper — e.g.
  `results/iosurface_samezone_512_ring_release_2026-11-22.md` opens 512 same-zone clients;
  `results/iosurface_sel17_uaf_closure_2026-11-09.md:76` "the sandboxed helper can open
  IOSurfaceRoot and invoke selector 17"). `IOSurfaceRoot::newUserClient` builds the client only
  for `type==0` and does not require an entitlement.
* **Entitlements only choose the restricted table.** `com.apple.private.gpu-restricted`
  (checked into client byte `+0x127` here; `+0x11F` in the iOS-16 writeup) selects
  `sMethodDescsRestricted`; *unentitled* clients get `sMethodDescs` — the table above. The
  entitlement string check is `checkEntitlement=NULL` on all cited selectors (raw bytes in the
  attachment) so `dispatchExternalMethod` performs no entitlement check for them.
* **Producing an OOL input is ordinary.** Any >4096-byte structure input becomes OOL. The
  handlers' sizes are `kIOUCVariableStructureSize`, so there is no size gate: e.g. selector 0/9/10
  are the `IOSurfaceCreate` / `IOSurfaceSetValue` / `IOSurfaceGetValue` paths of the public
  `IOSurface.framework` — an app supplying a large serialized property (multi-KB `CFData`) makes
  the call OOL. (The 2022 crash-analysis literature used exactly this dynamic-length input to
  spray `kalloc` through `set_value`.)

## 3.1 Sink adjudication

The selector-specific post-map review separates kernel-context parsing from
arbitrary memory access:

| Selectors | Observed sink | Verdict |
|---|---|---|
| 0 and 9 | Mapped bytes reach typed IOSurface create/set-value parsers and update IOSurface object state. | **Consumer confirmed.** No caller-selected address write or direct copyout was found. |
| 10, 11, 24, 46, 47, 48, 54 | Mapped bytes reach parser/state helpers and bounded local or object-result storage. | **Parser/state path.** No write-back into the mapped pages, caller-selected destination, or direct copyout was found. |
| 26 | Mapped bytes reach the corresponding parser/helper in both builds. | **Open sink review.** No positive R/W evidence was found, but the complete B-side callee contract remains to be checked. |

### 3.2 Selector-26 A/B callee comparison

The selector-26 handler is `0xfffffff009c5fda0` on 24A446 and
`0xfffffff009c9bf88` on 24B156. The mapped-input parser is
`0xfffffff009c660d4` on 24A446 and `0xfffffff009ca22bc` on 24B156. The
handler and parser decode to 131 and 132 instructions respectively, and
their mnemonic sequences are identical after relocation.

Both builds keep the mapped input in the same dataflow position. The wrapper
reads the first input word, checks the mapped length before the parser call,
and releases the map on every completed path. The parser reads the mapped
bytes and forwards derived values to internal object/parser helpers. The exact
handler and parser bodies contain no store through the mapped-input register
and no direct `copyout` or caller-selected destination.

This closes only the direct sink question for selector 26. The contracts of
the indirect parser/object helpers remain unresolved, so selector 26 stays an
**OPEN parser-contract residual**, not a clean negative and not a kernel R/W
finding.

The shared wrapper behavior is unchanged in the reviewed A/B pairs: load the
descriptor from `args + 0x40`, map it read-only, obtain the mapped address and
length, call the selector-specific parser, then release the mapping. The
review therefore strengthens the consumer finding but does not promote it to
an arbitrary kernel read or write.

## 4. Step-3 result: kernel-thread Mach-msg receivers — bounded negative (and a correction)

The earlier report's alternative — "`mach_msg` OOL to a **kernel-thread receiver** →
`vm_map_copyout_size(receiver map)` with `current_map()==kernel_map`" — is **not instantiated on
this build**:

* App-visible kernel ports are **kobject ports** (task/host/io_connect). Messages to them are
  demuxed by `ipc_kobject_server` / the MIG routine **in the sender's thread** — the
  `is_io_connect_method*` sites above run during the app's send trap, `current_map()` there is the
  app's map, not `kernel_map`. No `vm_map_copyout` into `kernel_map` occurs on this path; the
  descriptor is handed to the client object directly.
* No kext in 24A446 ships a message-receive loop: the symbol set has no `<x>_server_routine` in
  kexts (the 18 `*_server_routine`s are core-kernel MIG subsystems next to the mach traps), and
  the `SubsystemStart(866900)` entry near them belongs to the core-kernel MIG table, not a kext
  receiver. The one receive-named kext function (`IOPMrootDomain::receivePowerNotification`)
  consumes a notification, not mach messages.
* Therefore apps cannot hand OOL descriptors to a kernel *thread*; the kernel-pmap case the 27.2
  fix changes is reached the other way — the **IOKit user-client OOL descriptor**, mapped into
  kernel_task by the driver (as found in §2). This also matches the fix shape: the new test is
  `fn pmap == &kernel_pmap_store`, i.e. "this fault's map IS the kernel map" — a condition no
  user-context fault satisfies, and which the IOSurface `map()` path satisfies by construction.

## 5. What would have to be true for the lead to become an attack

1. **App controls the OOL range's backing object.** Stock `IOConnectCallStructMethod` allocates
   the OOL buffer itself (anonymous memory; `code_signed=0` → A *does* copy-on-read → no bug).
   To hit the skip, the app must set `ool_input` to a VA range backed by a **code-signed** object
   it owns — e.g. `mmap` of its own bundle executable/dylib — by hand-building the
   `io_connect_method` MIG message (it holds a send right to its own user-client port, so this is
   ordinary `mach_msg`), as the attacker-side report already sketched.
2. **The kernel reads a page not yet materialised down the copy chain.** In A, `vm_fault_need_copy_on_read`
   (`0xfffffff00a2fb630`) returns 0 at `tbnz w9,#0` (code_signed) *before* the kernel-pmap test —
   so the kernel's PTE maps the app's object page directly; no stable copy is taken.
3. **The app changes that backing afterwards** (reclaim/repage of the signed file's page, or an
   equivalent repopulation) so the kernel observes different bytes than it validated — the
   "unexpected changes to copy-on-write memory" effect; and the consumer must do something
   security-relevant with the changed bytes (the residual from `sub_cow_attacker_side_2026-11-27.md`
   §4.2 — still open, device-side check needed; not this report's scope).
4. For the *mutation-visible* variant, the app's mapping of that signed file must not itself be
   copy-on-write at the moment it changes content (write-through to the shared page).

None of 1–4 is blocked by an entitlement on the consumer found here: steps 1–2 need only
`io_connect_method` to `IOSurfaceRootUserClient` (selector 9/10/24/…), which uid 501 can do.

## 6. Broader surface (candidate-grade, not claimed)

A whole-image scan for the same idiom (`args+0x40` → descriptor → readBytes/map slot) flags the
same pattern in other kexts' code — `com.apple.iokit.IOGPUFamily` (5 sites), `com.apple.driver.AppleAVE2` (3),
`AppleFirmwareKit`, `AppleDiskImages2`, `AppleHapticsSupportLEAP`, `AppleConvergedPCI`,
`AppleSEPManager`, `IOUSBDeviceFamily`, etc. (`results/_sub_cow_consumer_desc_scan_24A446.txt`).
These are **leads**: the scan pattern-matches, and each needs hand-verification (and an
openability check) before being called consumers. IOSurface is the one verified end-to-end here.

## 7. Instrument notes / evidence index

* `va_xrefs.py` returns **0 references for VAs that are referenced**: it only matches
  `ldr/str [reg,#off]` after `adrp`, so `adrp+add` table addresses look unreferenced (verified
  against the JPEG table `0xfffffff007e2f7f8`, whose reference `adrp+add x3` at `0xfffffff008c7b7c8`
  exists). A corrected scanner (`lab/kc/va_refs2.py`) found the single reference to
  `sMethodDescs` (in `IOSurfaceRootUserClient::externalMethod`). Do not trust `va_xrefs` zeros.
* Capstone `adrp` immediates are signed; mask to 64 bits (existing pitfall, honoured here).
* New tools this pass (all in `lab/kc/`): `va_refs2.py` (adrp+add/ldr refs), `desc_read_scan.py`
  (args+0x40 → readBytes/map slot scan), `ioseq_map_sites.py`, `mac_vtable_names.py` /
  `mac_vtable_slots.py` (KDK vtable slot names), `kdk_func_locate.py` (fuzzy KDK→iOS VA locate),
  `cow_options_sites.py`.
* Vtable slot numbers used here (0xc8 readBytes / 0xe8 map / 0xb0 getLength / IOMemoryMap 0x78
  getVirtualAddress / 0x28 release) were derived from the **iOS** `vtable for IOMemoryDescriptor`
  (`0xfffffff007c338e0`) and `vtable for IOMemoryMap` (`0xfffffff007c330e8`) arrays and confirmed
  by bodies + call-site semantics (e.g. getPhysicalSegment is called at slot 0x98 inside iOS
  `readBytes`); the macOS symbol-table vtables are numbered differently — do not mix them.
* Attachments: `results/_sub_cow_consumer_ioseq_table_24A446.txt` (raw entries 0..119 of
  `sMethodDescs` + `sMethodDescsRestricted`), `results/_sub_cow_consumer_desc_scan_24A446.txt`
  (whole-image descriptor-consumer candidate scan).

**VERDICT: CONSUMER-FOUND** — `IOSurfaceRootUserClient`, selectors 0/9/10/11/24/26/46/47/48/54
(map sites cited above), reachable from an ordinary sandboxed app via `IOSurfaceRoot` type-0 open
+ an OOL (>4096 B) structure input, no entitlement; the kernel-context read is
`IOMemoryDescriptor::map(kIOMapReadOnly)` into `kernel_task`, which is the `pmap ==
kernel_pmap_store` case the 27.2 fix adds to `vm_fault_need_copy_on_read`. The post-map sink review
found typed object-state updates or bounded parser/state storage, with no arbitrary kread/kwrite;
selector 26 remains the only incomplete sink review in this set.
