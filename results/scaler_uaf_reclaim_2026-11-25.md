# AppleM2ScalerCSCDriver UAF — kernel-memory reclaim routes

<!--
[INPUT]: 24A446 / 24B119 decompressed kernelcaches; __kalloc_type views;
        kalloc_type_impl/kfree_type_impl in com.apple.kernel.
[OUTPUT]: per-object zone/class, alloc+free call sites (build A quotes),
          refill candidates, gate1/gate2 verdicts.
[POS]: reclaim analysis for CVE-2026-43655 (AppleM2ScalerCSCDriver UAF).
-->

Device/build: iPhone14,6 / A15 / t8110 / iOS 27.0.1 / build 24A446 (build A).
Fix reference: 24B119 (build B). All disassembly below is `lab/kc/dis_va.py`
against `lab/kc/kernel-24A446.decompressed` unless a build-B VA is named.

## 0. Method / what was verified here vs inherited

- Every allocator identity was resolved from the binary: the kext calls a
  stub in its own `__auth_got`; decoding the chained fixup gives the callee in
  `com.apple.kernel`. `dee068 -> 0xfffffff00a8b85e0` reads `kt_size` from
  `[x0,#0x2c]` (the `kalloc_type_view` size field) and compares the requested
  size against it -> **kalloc_type_impl**. `dee058 -> 0xfffffff00a8b8644`
  takes `(view, ptr, size)` and does the same size check -> **kfree_type_impl**.
  Base `0xfffffff007004000` was validated by decoding `__mod_init_func` and
  the first `__auth_got` entries (all land on `bti c` / `pacibsp` prologues).
- The three objects are named by their `__kalloc_type` site views, read out of
  the kext's `__kalloc_type` section (`__kalloc_type` @ `0xfffffff007e621f0`,
  size `0x4e80` = 314 views), cross-checked on build B.
- `plausible / closed / cannot-determine` follows the skill's gate ordering;
  gate 1 = reclaim, gate 2 = linked-while-free.

## 1. The objects (build A quotes)

### Object 1 — client  `site.AppleM2ScalerCSCDriver`, size 0x640
View @ `0xfffffff007e64a30` (flags `0x0061`, sig
`12111112122212121222211122111222022121111111111111000000200000002000000020000000`).

Alloc call site (`kalloc_type_impl`):
```
0xfffffff008d3d63c:  adrp x0, #0xfffffff007e64000
0xfffffff008d3d640:  add  x0, x0, #0xa30        ; x0 = &site.AppleM2ScalerCSCDriver
0xfffffff008d3d644:  mov  w1, #0x640            ; size
0xfffffff008d3d648:  bl   #0xfffffff008dee068  ; kalloc_type_impl
```
Variant through the named `new` (also carries the view + `w3=0x640`):
```
0xfffffff008d3d5e0:  pacibsp
0xfffffff008d3d5f0:  adrp x1, #0xfffffff0075fa000 ; name cstring
0xfffffff008d3d604:  bl   #0xfffffff008dee0f8
```
Free call site (`kfree_type_impl`, args `(view, this, 0x640)`):
```
0xfffffff008d3d58c:  adrp x0, #0xfffffff007e64000
0xfffffff008d3d590:  add  x0, x0, #0xa30
0xfffffff008d3d594:  mov  x1, x19               ; this
0xfffffff008d3d598:  mov  w2, #0x640
0xfffffff008d3d5b4:  b    #0xfffffff008dee058  ; kfree_type_impl
```

### Object 2 — per-client scheduler  `site.IOAsynchronousScheduler`, size 0x2c50
View @ `0xfffffff007e66c70` (flags `0x0061`, sig
`12212111111112121111111121211111111212111111112121111111121211111111212111111112…`
— **identical signature to `site.AUCAsynchronousScheduler`**).

Alloc:
```
0xfffffff008db7408:  adrp x0, #0xfffffff007e66000
0xfffffff008db740c:  add  x0, x0, #0xc70        ; &site.IOAsynchronousScheduler
0xfffffff008db7410:  mov  w1, #0x2c50
0xfffffff008db7414:  bl   #0xfffffff008dee068  ; kalloc_type_impl
```
Free:
```
0xfffffff008db7354:  adrp x0, #0xfffffff007e66000
0xfffffff008db7358:  add  x0, x0, #0xc70
0xfffffff008db735c:  mov  x1, x19
0xfffffff008db7360:  mov  w2, #0x2c50
0xfffffff008db737c:  b    #0xfffffff008dee058  ; kfree_type_impl
```
Created by `0xfffffff008db752c` and stored into the client at `+0x138`:
```
0xfffffff008d01c94:  bl   #0xfffffff008db752c
0xfffffff008d01c98:  str  x0, [x19, #0x138]     ; client->scheduler
```
A second creation site builds a pool of five schedulers into an array
(`0xfffffff008cf766c..0xfffffff008cf7674`, loop count `w19=5`), i.e. the
scheduler is also used as a shared multi-engine pool, not only per-client.

### Object 3 — queued operation  `site.M2ScalerCSCRequest`, size 0x2380
View @ `0xfffffff007e66730` (flags `0x0061`, sig
`121111222212222222222222222222…`). Matches the public report's 0x2380 object.

Alloc:
```
0xfffffff008da88a0:  adrp x0, #0xfffffff007e66000
0xfffffff008da88a4:  add  x0, x0, #0x730        ; &site.M2ScalerCSCRequest
0xfffffff008da88a8:  mov  w1, #0x2380
0xfffffff008da88ac:  bl   #0xfffffff008dee068  ; kalloc_type_impl
```
Free:
```
0xfffffff008da87ec:  adrp x0, #0xfffffff007e66000
0xfffffff008da87f0:  add  x0, x0, #0x730
0xfffffff008da87f4:  mov  x1, x19
0xfffffff008da87f8:  mov  w2, #0x2380
0xfffffff008da8814:  b    #0xfffffff008dee058  ; kfree_type_impl
```

### Object 4 (adjacent, same lifetime race) — async wrapper
`site.UserAsyncObjectsWrapper`, size 0x58, flags **0x0064** (note: not 0x61).
Allocated in the async-submission slow path and **freed inside the completion
callback**, so it is a first-class reclaim target:
```
0xfffffff008d02738:  adrp x0, #0xfffffff007e63000
0xfffffff008d0273c:  add  x0, x0, #0xab0        ; &site.UserAsyncObjectsWrapper
0xfffffff008d02740:  bl   #0xfffffff008dedfc8
...
0xfffffff008d0275c:  str  x19, [x20, #0x48]     ; wrapper->client = client
0xfffffff008d0278c:  ldr  x0, [x19, #0x138]     ; scheduler
0xfffffff008d027b8:  bl   #0xfffffff008db7950  ; scheduler submit
```
Completion (frees the wrapper with the *third* wrapper view `+0xa70`):
```
0xfffffff008d028e0:  ldr  x20, [x19, #0x48]     ; wrapper->client
0xfffffff008d028e4:  adrp x0, #0xfffffff007e63000
0xfffffff008d028e8:  add  x0, x0, #0xa70
0xfffffff008d028ec:  mov  x1, x19
0xfffffff008d028f0:  bl   #0xfffffff008dedf18  ; kfree_type variant
```

### Zone / size class

| object | view | size | flags | size class (bucket) |
|---|---|---|---|---|
| client | `site.AppleM2ScalerCSCDriver` | 0x640 | 0x61 | **1664** |
| scheduler | `site.IOAsynchronousScheduler` | 0x2c50 | 0x61 | **12288** |
| operation | `site.M2ScalerCSCRequest` | 0x2380 | 0x61 | **12288** |
| wrapper | `site.UserAsyncObjectsWrapper` | 0x58 | 0x64 | **96** |

`flags=0x0061` = the normal fixed-size typed zone (bit `0x08 KT_DATA_ONLY` and
bit `0x10 KT_VM` clear, per `osfmk/kern/kalloc.h`). **The scheduler and the
operation are in the same 12288 size class.**

## 2. Gate 1 — reclaim

Every one of the four objects is a **typed `kalloc_type` allocation with a
per-call-site descriptor**: the call site materialises `&site.<Type>` into
`x0` and passes it to `kalloc_type_impl`, whose body validates the size against
that view's `kt_size` (`ldr w8,[x0,#0x2c]; and x8,#0xffffff; cmp x1,x8`). So a
freed slot is refilled **only** by an allocation that resolves to the same zone.

That zone is *not* uniquely the same type, because XNU collapses the
signature budget in large size classes (`zone_map.py` re-implements
`kalloc_type_distribute_budget` / `create_zones_fixed`):

- size class **1664**: 28 unique signatures, **4 signature zones** -> ~7
  signatures share a zone (~6 co-tenants). Co-tenants include
  `struct necp_client`, `JpegRequest`, `AppleSMC`, `AppleBCM4750`,
  `IODPService`, `AppleUSBHostController`.
- size class **12288** (scheduler **and** operation): 14 unique signatures,
  **3 signature zones** -> ~4 co-tenants per zone. `IOAsynchronousScheduler`
  and `AUCAsynchronousScheduler` carry an **identical** signature.

Verdicts are given per (object, refill source) in the table below. Because the
same-type re-allocation is the only refill that is *guaranteed* to land in the
freed slot, same-type rows are marked plausible; cross-type rows depend on the
budget-wrap mapping, which is model-derived here and not confirmed on the
device, so they are `cannot-determine`.

## 3. Gate 2 — linked-while-free

- **Scheduler entries** are a pool inside the scheduler object
  (`scheduler+0x10`, 0x80 slots x 0x58). Allocation and unlink both run under
  the scheduler's lock at `+0x2c48`. Insert (link) is inside the lock:
  ```
  0xfffffff008db7a8c:  ldr  x0, [x0, #0x2c48]
  0xfffffff008db7a90:  bl   #0xfffffff008dedf58  ; lock
  0xfffffff008db7ad4:  str  xzr, [x9, #0x38]!    ; entry->next = 0
  0xfffffff008db7ad8:  ldr  x10, [x19, #0x2c38]
  0xfffffff008db7adc:  str  x10, [x20, #0x40]
  0xfffffff008db7ae0:  str  x20, [x10]
  0xfffffff008db7ae4:  str  x9, [x19, #0x2c38]
  0xfffffff008db7b34:  ldr  x0, [x19, #0x2c48]
  0xfffffff008db7b38:  bl   #0xfffffff008dedf88  ; unlock
  ```
  Teardown unlinks the same list inside the same lock:
  ```
  0xfffffff008db83a8:  ldr  x0, [x19, #0x2c48]
  0xfffffff008db83ac:  bl   #0xfffffff008dedf58  ; lock
  ... unlink: str x12,[x11,#0x40] / str x11,[x13] / count--   (0xdb83e8..0xdb8418)
  0xfffffff008db8458:  bl   #0xfffffff008dedf88  ; unlock
  ```
  So the **entry** is unlinked under the lock — gate 2 is closed **for the pool
  entry**.
- **But the payload the entry points at is not covered by that same critical
  section.** The completion callback frees the wrapper *outside* the
  scheduler's lock (`0xfffffff008d028f0 bl kfree`), and teardown, after
  unlocking at `0xfffffff008db8458`, then makes further vtable/release calls on
  `scheduler+0x2c20` / `+0x2c28` (`0xfffffff008db845c..0xfffffff008db84c4`).
  A queued wrapper/operation that the completion path still holds a raw pointer
  to can therefore be freed while the scheduler still references it (the
  "shared entry survives teardown" shape). Gate 2 is **open for the operation /
  wrapper payload**, closed only for the pool slot itself.
- **Client (build A close `0xfffffff008d0203c`)** calls the scheduler teardown
  and then the close vtable, and **does not** set a closed-state byte at
  `+0x138`, nor null the scheduler pointer (the `str xzr,[x19,#0x138]` is in a
  different function, `0xfffffff008d01d80`). Build B (`0xfffffff008d38bc8`)
  does `strb w8,[x0,#0x138]` (w8=1) first and moved the scheduler to `+0x140`
  (`ldr x0,[x19,#0x140]; bl 0xfffffff008deefd0`), i.e. a post-close guard plus
  the pointer relocation. Same view sizes/signatures on B
  (`0x640 / 0x2380 / 0x2c50`, flags 0x61), so only the lifetime/layout changed.

## 4. What the stale reader consumes (content controllability)

- The only literal public offset present in build A is `+0xc94`
  (`ldr w8,[x19,#0xc94]` @ `0xfffffff008cf8ca4`, a register-programming
  struct, not obviously the 0x2380 request). `+0xc1c` and `+0x1fe4` produce no
  literal store/load in A's `__text` in this scan.
- Attacker-controlled bytes that a refilling object can carry:
  - **client**: selector-10 (`0xfffffff008d035ec`) requires a `0x18` input
    struct and writes `input[0]` into `client+0x160` and 16 bytes of
    `input+8` into `client+0x168`:
    ```
    0xfffffff008d03668:  mov  w19, #0
    0xfffffff008d0366c:  str  w8, [x0, #0x160]
    0xfffffff008d03670:  add  x8, x0, #0x168
    0xfffffff008d03674:  ldur q0, [x20, #8]
    0xfffffff008d03678:  str  q0, [x8]
    ```
    So a re-instantiated client's `+0x160/+0x168` are attacker-chosen.
  - **wrapper**: `wrapper+0x48` is the client pointer and `wrapper+0x50` is a
    bit (from input word `[x21+0x20]` bit 0xa); `wrapper+0x18` takes two
    caller-supplied qwords (`stp x24,x23,[x20,#0x18]` @ `0xfffffff008db78b8`).
    Partly attacker-influenced.
  - **operation / scheduler**: driver-initialised; only a subtype is copied
    from a caller `0x1b0` input via the selector-1 async path. The deep
    bookkeeping offsets the public PoC names are not attacker-set on A.

## 5. Reclaim route table

One row per object per candidate. `zone_and_class` names the view + size class.

| # | object | refill_source | verdict |
|---|---|---|---|
| 1 | client (AppleM2ScalerCSCDriver, 0x640) | same-type: fresh instance via the open/init path (`kalloc_type_impl(&site.AppleM2ScalerCSCDriver,0x640)`) | **plausible** — typed same-call-site zone; `+0x160/+0x168` attacker-set via selector-10 |
| 2 | client | cross-type: other bucket-1664 signature co-tenants (`struct necp_client`, `JpegRequest`, `AppleSMC`, `IODPService`, `AppleUSBHostController` …) | **cannot-determine** — depends on budget-wrap zone assignment (model-derived, not device-confirmed) |
| 3 | scheduler (IOAsynchronousScheduler, 0x2c50) | same-type: new per-client scheduler from client setup (`0xfffffff008db752c`), or the 5-scheduler pool (`0xfffffff008cf7670`) | **plausible** — typed zone; content driver-initialised |
| 4 | scheduler | cross-type: bucket-12288 co-tenants, notably `AUCAsynchronousScheduler` (identical signature) | **cannot-determine** — same budget-wrap caveat |
| 5 | operation (M2ScalerCSCRequest, 0x2380) | same-type: new request via selector-1 async path (`kalloc_type_impl(&site.M2ScalerCSCRequest,0x2380)`) | **plausible** — typed zone; a subtype of fields copied from the 0x1b0 input |
| 6 | operation | cross-type: shares size class 12288 with the scheduler and the other bucket-25 signatures | **cannot-determine** — model-derived co-tenancy |
| 7 | async wrapper (UserAsyncObjectsWrapper, 0x58) | same-type: next async submission (`kalloc_type_impl`/named-new, view `+0xab0`) | **plausible** — typed, freed in completion callback outside the scheduler lock |
| 8 | scheduler pool entry (in-object, 0x58 slot) | same scheduler's next submit reuses the slot | **closed by gate 1** — not a kalloc object; entry alloc/unlink are both under lock `+0x2c48` (gate 2 closed for the slot) |

## 6. Verdict

The bug exists on build A (pre-fix layout: scheduler at `+0x138`, no closed
byte). It is reachable (the class was opened on-device; selectors 10/11 answer).
Turning it into a reclaim **with attacker-influenced content** is gated:

- gate 1 (reclaim) is **partially closed** — all four objects are typed
  `kalloc_type` with per-call-site descriptors, so only same-zone refills land
  in the freed slot. Same-type re-instantiation is plausible; cross-type reuse
  is possible only through the size-class signature-budget wrap, which this
  analysis predicts (scheduler and operation share class 12288) but has not
  confirmed on the device.
- gate 2 (linked-while-free) is **closed for the scheduler pool entry** (alloc
  and unlink both take the `+0x2c48` lock) but **open for the operation/wrapper
  payload**, which is freed by the completion callback outside that lock while
  the scheduler/entry can still reference it.
- Content control exists only for the client (`+0x160/+0x168`) and partially
  for the wrapper; the operation/scheduler fields the public PoC reads are
  driver-set on A.

The single most promising route is the **same-type refill of the 0x2380
operation** (class 12288) followed by the completion/teardown ordering
(gate 2 open), with the client object's attacker-set fields as the content
carrier. Nothing here demonstrates arbitrary kread/kwrite or uid change.

## 7. cannot-determine / unverified

- Kernel core is stripped: the allocator/free identities are established from
  call-site argument shape and body (`kt_size` at `[x0,#0x2c]`), not from a
  symbol name.
- Exact runtime zone co-tenancy (which signatures share a 12288/1664 zone) is
  model-derived from `zone_map.py`'s re-implementation; not confirmed on-device.
- `+0xc1c` / `+0x1fe4` (public offsets) have no literal access in A's `__text`.
- The precise instruction that frees the operation in the normal (non-teardown)
  path was not isolated; the wrapper free (completion callback) and the entry
  free (teardown) were.
- No device run was performed for this pass (read-only static analysis).
