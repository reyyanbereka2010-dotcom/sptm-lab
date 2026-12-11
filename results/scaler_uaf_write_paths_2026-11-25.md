# AppleM2ScalerCSCDriver UAF — kernel WRITE path enumeration (build 24A446)

Device target: iPhone14,6 / A15 / t8110 / iOS 27.0.1 / 24A446.
Builds compared: **A = 24A446** (`lab/kc/kernel-24A446.decompressed`),
**B = 24B119** (`lab/kc/kernel-24B119.decompressed`).
Kext: `com.apple.driver.AppleM2ScalerCSCDriver` (`__TEXT_EXEC` sva `0xfffffff008cad710`, fileoff `0x1ca9710`).
Method: `~/pwnenv/bin/python lab/kc/dis_va.py <kc> <VA>`; offset census by a capstone
sweep of the whole kext `__TEXT_EXEC`; caller map by fixed-opcode `bl` scan.

All addresses below are static (unslid) fileset VAs. Every claim in this file was
produced by disassembling the local kernelcaches; none is inherited from the public PoC.

---

## 1. What the local binaries actually contain (the "confirm which exist in A" question)

Census of the three public field offsets across the whole kext `__TEXT_EXEC`:

| offset | A (24A446) | B (24B119) | form in A |
|---|---|---|---|
| `+0xc94` | **present** — one site | present (2 sites) | `ldr w8,[x19,#0xc94]` @ `0xfffffff008cf8ca4` (read only) |
| `+0xc1c` | **present** — indirect only | present (accessors) | reached only via `add xN,x0,#0xc1c` in accessor methods `0xfffffff008d1e4c4` / `0xfffffff008d1e4e8`; no inline `[x,#0xc1c]` |
| `+0x1fe4` | **ABSENT** | **ABSENT** | no mem operand and no `add …,#0x1fe4` anywhere in the kext |
| `+0xc1c` string false positives | `0xfffffff008dd64ac`, `0xfffffff008ddd850` | — | `adrp x16,#0xfffffff0075fc000; add x16,x16,#0xc1c` → rodata format-string, **not** the object field |

So the public 26.4 bookkeeping triple is **not** a drop-in for either 27.x build:

- The `+0xc94` field exists in A but only as a **read inside one large flush routine**
  (`0xfffffff008cf8ca4`, function region starting ⟨see §6⟩). No store to `+0xc94` exists.
- The `+0xc1c` "credit" field exists in A only behind **two accessor methods** that hand
  `&obj[0xc1c]` to an imported helper (`0xfffffff008dee028` / `0xfffffff008dee008`, PLT slots
  in the kext `__DATA_CONST` at `0xfffffff007e684b8` / `0xfffffff007e684a8`). The increment/compare
  itself is not inline, so the "compare by `+0xc94`, increment `+0xc1c`, set `+0x1fe4`" recipe
  has no literal counterpart in A.
- `+0x1fe4` is **absent** in both A and B.

### The fix signature (dual-build, verified)

A close `0xfffffff008d0203c` — **no** closed-state store; scheduler read from `client+0x138`:

```
0xfffffff008d020c8:  ldr  x8, [x19, #0x138]     ; scheduler pointer
0xfffffff008d020e0:  ldr  x0, [x19, #0x138]
0xfffffff008d020e4:  bl   #0xfffffff008db8380  ; scheduler teardown
```

B close `0xfffffff008d38bc8` — **stores** a closed byte and relocates the scheduler to `+0x140`:

```
0xfffffff008d38be8:  strb w8, [x0, #0x138]      ; w8 = 1  -> closed flag
0xfffffff008d38c5c:  ldr  x8, [x19, #0x140]     ; scheduler pointer (moved)
```

Post-close **guard census** (`ldrb wN,[xM,#0x138]` across the kext):

- **A: 2** sites (`0xfffffff008ccb148`, `0xfffffff008d7656c`) — neither on the close / async /
  scheduler path.
- **B: 13** sites (`0xfffffff008cff130, …d01a84, …d27380, …d27484, …d5445c, …d58508, …d58690,
  …d58e24, …d59008, …d59490, …d82ebc, …d99de4, …dad198`).

Conclusion: A lacks the closed-state guard entirely on the operation paths; B adds a byte flag
at `+0x138` with many consumers and moves the scheduler to `+0x140`. This is a
**lifetime/layout fix, not removal of the `+0xc94/+0xc1c` fields** (both survive in B).

---

## 2. The object model on the async path (all verified in A)

**Client object C.** Constructed by `0xfffffff008d01be8`:
`C+0x100` = embedded sub-object, `C+0x15c` = mode word (ctor arg w2), `C+0x160` = 2 (default),
`C+0x168/+0x170` = defaults `0xc350 / 0x7a120`, `C+0x138` = scheduler (from `bl 0xfffffff008db752c`).
Close reads `C+0x138` as the scheduler and tears it down; **A never marks C closed.**

**Scheduler S = *(C+0x138).** Fields seen in teardown `0xfffffff008db8380` and enqueue:
`S+0x10` = array of `0x80` nodes × `0x58` bytes; `S+0x2c18` = default callback;
`S+0x2c20`, `S+0x2c28` = sub-objects; `S+0x2c30` = list head (node base);
`S+0x2c38` = head-link (`&node+0x38`); `S+0x2c40` = node count (bounded `0x80`);
`S+0x2c48` = lock. Teardown returns early unless both `+0x2c20` and `+0x2c28` are set
(→ "shared" scheduler, `S+0x2c10` set to 1 at `0xfffffff008db80b0`).

**Scheduler node N** (at `S+0x10+i*0x58`), filled by enqueue core `0xfffffff008db783c`:

| field | set by | meaning |
|---|---|---|
| `N+0x00` | `str w0,[x27]` `0x…db7898` | slot id |
| `N+0x08` | `str x26,[x20,#8]` `0x…db78b4` | **callback function pointer** |
| `N+0x10` | `strb w8,[x20,#0x10]` `0x…db7660` | in-use bit |
| `N+0x11` | `strb w25,[x20,#0x11]` `0x…db78b0` | flag |
| `N+0x12` | `strb w8,[x20,#0x12]` `0x…db78ac` | flag (idx==0) |
| `N+0x13` | `strb w21,[x20,#0x13]` `0x…db8210` | fired/done |
| `N+0x18/0x20` | `stp x24,x23,[x20,#0x18]` `0x…db78b8` | callback arg0 / arg1 |
| `N+0x28/0x30` | `stp x22,x21,[x20,#0x28]` `0x…db78bc` | callback arg2 / arg3 |
| `N+0x38/0x40` | insert `0x…db7ae4` | list link / next |
| `N+0x48/0x50` | drain `0x…db817c` | local-drain link pair |

**Operation object O** (the small object the public report calls the "operation"):
allocated in async submission `0xfffffff008d026a4` via `bl 0xfffffff008dedfc8` + `bl 0xfffffff008dee138`
(import = alloc/construct), then:
```
0xfffffff008d0275c:  str  x19, [x20, #0x48]   ; O+0x48 = client  (x19 = C)
0xfffffff008d02778:  str  x8,  [x20, #0x40]   ; O+0x40 = input[0x18]
0xfffffff008d02788:  strb w8,  [x20, #0x50]   ; O+0x50 = bit10 of input[0x20]
```
(Note: `O+0x48` = client here; the 26.4 public report's `operation->+0x50->+0x158` maps in A to
`operation+0x50`? — in A, the request-build object sets `+0x50 = client` at `0xfffffff008da8a78`,
and the marker read is `C+0x160`, see §4. Layout differs per build.)

**Request object R (`0x2380` bytes)** — built by the big routine `0xfffffff008d44eb0`
(fn region from `0xfffffff008d3a078`) from the `0x1b0`-byte selector-1 user struct:
`R+0x30`=size, `R+0x50`=client (`0xfffffff008da8a78`), `R+0xc28`=`C+0x100`, `R+0xcc0`=timestamp,
`R+0xd2c`=index, `R+0xd34`=**`C+0x160`** (`0xfffffff008d44fe4`), `R+0x4b8/0x4bc/0x778/0x77c/0xc4c…0xc58/0xc88/0xdf0`
etc. = user fields copied in. `0xfffffff008da8a78: str x21,[x19,#0x50]` is the operation→client link.

---

## 3. The stale-object consumption path (the CVE shape)

Entry (selector 1 async) `0xfffffff008d02518`: reads `input[8]` into x21; atomic-inc `C+0xdc`;
if `input[8]!=0` → `0xfffffff008d026a4` (async submission), else → `0xfffffff008d0258c` (request enqueue).
Both build an operation/request and hand it to the scheduler via the thin wrapper `0xfffffff008db7950`
→ core `0xfffffff008db783c` → list insert `0xfffffff008db7a70` (list head `S+0x2c38`, count `S+0x2c40 ≤ 0x80`).

**Consumption / drain** = `0xfffffff008db8114`:

1. takes `S+0x2c48` lock (`0x…db8144`), walks `S+0x2c30`, and for each in-use node:
   if `N+0x08 == 0` it copies the stored default callback `str x10,[x0,#8]` from `S+0x2c18`
   (`0xfffffff008db8174`);
2. **releases the lock** (`0xfffffff008db8198: bl 0xfffffff008dedf88`) **before** invoking callbacks;
3. unlinks each node from the local list (`0x…db81d4`, `0x…db81f4`, `0x…db81f8`) and then calls:
```
0xfffffff008db81fc:  ldr  x8, [x20, #8]        ; N+0x08 callback
0xfffffff008db8200:  ldp  x0, x1, [x20, #0x18] ; arg0,arg1
0xfffffff008db8204:  ldp  x2, x3, [x20, #0x28] ; arg2,arg3
0xfffffff008db8208:  mov  x17, #0x61de
0xfffffff008db820c:  blraa x8, x17             ; CALL node callback
```

**This is the bug surface**: the callback (and the operation it references) is invoked *after*
the scheduler lock is dropped, so a concurrent client teardown can free the operation while the
node still points at it (gate 3 below is **open**). Node callbacks used by the async path:
`0xfffffff008d02888` (new-operation completion) and `0xfffffff008d02944` (a PAC re-signing
trampoline that tail-calls a signed pointer passed in `x1`).

Callback `0xfffffff008d02888` (consumes the operation):
```
0xfffffff008d028a0:  ldrb w8, [x1, #0x50]      ; op+0x50 flag
0xfffffff008d028a8:  ldr  x8, [x19, #0x48]     ; op+0x48 -> client
0xfffffff008d028ac:  ldr  x8, [x8, #0x120]
0xfffffff008d028c4:  bl   #0xfffffff008dee128 ; (x0=op, x2=op+0x40, w3=1)  [only caller in kext]
0xfffffff008d028e0:  ldr  x20, [x19, #0x48]    ; op+0x48 -> client
0xfffffff008d02934:  braa x16, x17             ; client vtable +0x28  (release)
```

---

## 4. The selector-10 "marker/credit" value (verified)

Selector-10 handler `0xfffffff008d035ec` (size check `cmp x2,#0x18`):

```
0xfffffff008d03610:  ldr  w8, [x1]             ; w8 = input[0]
0xfffffff008d03614:  cmp  w8, #4
0xfffffff008d03618:  b.lo 0xfffffff008d03668
0xfffffff008d03668:  mov  w19, #0
0xfffffff008d0366c:  str  w8, [x0, #0x160]     ; C+0x160 = caller value, but BOUNDED <4
0xfffffff008d03670:  add  x8, x0, #0x168
0xfffffff008d03674:  ldur q0, [x20, #8]
0xfffffff008d03678:  str  q0, [x8]             ; C+0x168 = 16 caller bytes
```
So the value placed in the client is **constrained to {0,1,2,3}** (unsigned `b.lo`), plus 16 free
bytes at `C+0x168`. It is *not* a free-form credit.

Where the marker is consumed:
```
0xfffffff008d44fe0:  ldr  w8, [x22, #0x160]    ; C+0x160
0xfffffff008d44fe4:  str  w8, [x19, #0xd34]    ; R+0xd34
...
0xfffffff008cc7ebc:  ldr  w9, [x8, #0xd34]     ; R+0xd34
0xfffffff008cc7ec0:  cbnz w9, 0xfffffff008cc8040   ; marker!=0 -> different path
0xfffffff008cc7ed8:  ldr  x8, [x8, #0x50]      ; R+0x50 -> client
0xfffffff008cc7edc:  ldr  w2, [x8, #0x160]     ; client+0x160 again
```
So the selector-10 marker flows `C+0x160 → R+0xd34` and gates the branch at `0xfffffff008cc7ebc`
(taken branch `0xfffffff008cc8040` calls `0xfffffff008dcdef0` / `0xfffffff008dcdf34`). It is a
**state bit that selects a processing path**, and it is additionally logged through the trace
helper `0xfffffff008dee928` (71 call sites across the kext).

---

## 5. Enumerated STORE sites reachable with a pointer to a freed/reused object

Legend: **addr-ctrl** = is the destination address attacker-influenced; **val-ctrl** = is the
stored value attacker-influenced. "Fresh" means the object was just allocated on this path and
is not itself the stale object; "stale-able" means the destination object can be the freed/reused one.

| # | store site (A) | instruction | writes to | consumed afterwards as | addr-ctrl | val-ctrl |
|---|---|---|---|---|---|---|
| 1 | `0xfffffff008d0275c` | `str x19,[x20,#0x48]` | fresh O+0x48 = client C | callback reads O+0x48 → client; drives `client vtable+0x28` release and `client+0x120` | no | no |
| 2 | `0xfffffff008d02778` | `str x8,[x20,#0x40]` | fresh O+0x40 = input[0x18] | passed as `x2` to helper `0xfffffff008dee128` in the callback | no | **yes** |
| 3 | `0xfffffff008d02788` | `strb w8,[x20,#0x50]` | fresh O+0x50 = bit10(input[0x20]) | callback gates on O+0x50 bit0 | no | **yes** (1 bit) |
| 4 | `0xfffffff008d0366c` | `str w8,[x0,#0x160]` | client C+0x160 | → R+0xd34 → gate `0xfffffff008cc7ebc` | no | **yes** (∈{0,1,2,3}) |
| 5 | `0xfffffff008d03678` | `str q0,[x8]` (x8=C+0x168) | client C+0x168 (16 B) | read by request build (`C+0x168` neighbours) | no | **yes** (16 B) |
| 6 | `0xfffffff008d44fe4` | `str w8,[x19,#0xd34]` | fresh R+0xd34 | path gate `0xfffffff008cc7ebc`; trace | no | **yes** (indirect) |
| 7 | `0xfffffff008d44f10` | `str x23,[x0,#0x30]` | fresh R+0x30 = size | buffer sizing downstream | no | **yes** |
| 8 | `0xfffffff008d44fb8` | `str x8,[x19,#0xcc0]` | fresh R+0xcc0 = time | bookkeeping | no | no |
| 9 | `0xfffffff008db78b4` | `str x26,[x20,#8]` | **fresh node N+0x08 = callback** | invoked via `blraa` at `0xfffffff008db820c` (diversifier `0x61de`) | no | no |
| 10 | `0xfffffff008db78b8` | `stp x24,x23,[x20,#0x18]` | fresh N+0x18/0x20 = callback args | passed as `x0/x1` to the callback; **on the selector-1 "existing op" branch these are user input[8],input[0x10]** | no | **yes** |
| 11 | `0xfffffff008db78bc` | `stp x22,x21,[x20,#0x28]` | fresh N+0x28/0x30 = callback args | passed as `x2/x3` (user input[0x18] on that branch) | no | **yes** |
| 12 | `0xfffffff008db8174` | `str x10,[x0,#8]` | **stale-able N+0x08** = S+0x2c18 default callback | invoked via `blraa` at `0xfffffff008db820c` | no | no |
| 13 | `0xfffffff008db81d4` | `str x9,[x22,#0x50]` | `*(N_next+0x50)` | list relink during drain (touches freed node if stale) | no | no |
| 14 | `0xfffffff008db81f4` | `str x22,[x9]` | `*[N+0x50]` — **address read from the (stale-able) node** | list relink; sanity-checked `cmp x10,x20`→`brk` | **yes if N reclaimed** | no (kernel ptr) |
| 15 | `0xfffffff008db8210` | `strb w21,[x20,#0x13]` | N+0x13 | second drain pass frees node (`strb wzr,[x9,#0x10]`) | no | no |
| 16 | `0xfffffff008d028c4` | `bl 0xfffffff008dee128` (x0=op, x2=op+0x40) | imported helper; may store around O+0x40 | only caller of that helper in the kext | ? | **yes** |
| 17 | `0xfffffff008cf8c88`→`0x…cf8c8c` | `ldr x9,[x19,#0xf20]; str w8,[x9]` | `*[obj+0xf20]` (pointer-following) | flush of pending counters into a backing object | no (obj+0xf20 kernel-set) | no |
| 18 | client release method (reached at `0xfffffff008d02934`) | (`braa` to `client vtable+0x28`, body not disassembled) | client refcount field | refcount decrement | **yes if O+0x48 reclaimed** | no |

Notes on the table:
- Rows 1–3, 6–8, 9–11 are writes into **freshly allocated** objects; only their *values* can be
  attacker-influenced, never their addresses. They are the "value-in" surface, not a write primitive.
- Rows 12–15 are the drain's own writes; rows 13/14 touch list-link fields of a node that may have
  been freed/reused (the UAF target), and row 14 takes its **destination address out of node memory**.
- Row 17 is the only *pointer-following* store I found (`ldr addr; str val,[addr]`); its backing
  pointer `+0xf20` is set by kernel code (`0xfffffff008cf2c04`), not from the selector-1 input, so it
  is not attacker-aimed and I could not tie its containing routine to the async UAF path.
- Row 18 is the store that actually dereferences the object the callback got through the stale
  operation: the callback loads `client = *(O+0x48)` and calls `client vtable+0x28` (release). If `O`
  is reclaimed, `O+0x48` is attacker bytes → the release store's **base is attacker-chosen**.

---

## 6. Where `+0xc94` is used in A (read-only)

`0xfffffff008cf8ca4: ldr w8,[x19,#0xc94]` sits in a large state-machine region (multiple `bti j`
entry points; enclosing region near `0xfffffff008ce0d5c`), inside a block that flushes pending
counters into their backing stores:
```
0xfffffff008cf8c84:  ldr  w8,  [x19, #0xf1c]
0xfffffff008cf8c88:  ldr  x9,  [x19, #0xf20]
0xfffffff008cf8c8c:  str  w8,  [x9]            ; write through obj+0xf20
...
0xfffffff008cf8ca4:  ldr  w8,  [x19, #0xc94]   ; read only — no matching store exists
```
No `str` to `+0xc94` exists anywhere in the kext. In B the same read survives at
`0xfffffff008d2f830`. So the public "gated on `+0xc94`" logic is present only as a **read of a
config/state word**, and there is no `+0xc94`/`+0xc1c`/`+0x1fe4` store triple to weaponise in 27.x.

---

## 7. Ranked write candidates

**#1 (best) — client-release store reached through the stale operation's `O+0x48`.**
Call chain: drain `0xfffffff008db8114` → `blraa` `0xfffffff008db820c` → callback `0xfffffff008d02888`
→ `ldr x20,[x19,#0x48]` → `braa` to `client vtable+0x28` (release). The verb is a store (refcount
update) whose **base pointer is read from the operation object**. If the operation is freed and its
slot reclaimed with attacker data, `O+0x48` becomes an attacker pointer and the release store lands
at `attacker_ptr + fixed_offset`.
*To be a controlled write it would require*: (a) the operation is drawn from a **generic** size
class, so cross-type reclaim is possible; (b) the reclaimed bytes place an attacker pointer at
`O+0x48`; (c) `*(O+0x48)` passes the vtable authentication. The value written is a refcount derived
from that object, not a free-form attacker value → address-controlled, value-constrained.
*Which gate closes it*: **Gate 5 (pointer auth).** The client method is reached by
`ldr x16,[x20]; autda x16, x17(=x20)` with `movk x17,#0xcda1,lsl#48` and then `blraa`/`braa` — the
vtable entry is authenticated with the object address as diversifier and verified (`xpacd`/`brk`),
so a forged `client` cannot pass. **Gate 1 (typed reclaim)** may also close it: the operation is
allocated through an OSMetaClass alloc (`bl 0xfffffff008dedfc8` + `bl 0xfffffff008dee138`), and if
that resolves to a `kalloc_type` per-call-site zone, no controlled bytes ever land in the slot.

**#2 — drain list relink store `0xfffffff008db81f4: str x22,[x9]` where `x9 = [N+0x50]`.**
Destination address is read from the (reclaimable) node; value is a kernel node pointer.
Address-controlled, value not. Enclosed by a sanity check (`0xfffffff008db8260 cmp x9,x8; b.ne brk`),
so the node's `+0x50` must be self-consistent → at best a constrained write of a kernel pointer.
Gated by **Gate 1 (reclaim)** and **Gate 6 (the write stores kernel data, not attacker data)**.

**#3 — pointer-following flush `0xfffffff008cf8c88/0xfffffff008cf8c8c` (`str w8,[ [obj+0xf20] ]`).**
The only generic "load addr then store value" in the driver. Both operands come from the object
(`+0xf1c` value, `+0xf20` destination), so a reclaimed object could in principle give a fully
controlled write — but I could **not** tie this routine to the async-scheduler path nor show
`+0xf20` is influenced by selector-1 input. Fails **reachability**, not a gate.

**#4 — the node callback call site is *control flow*, not a write.**
`0xfffffff008db820c: blraa x8,x17` calls `N+0x08`. On the selector-1 "existing op" branch the
trampoline callback `0xfffffff008d02944` is invoked with `x1 = N+0x20`, and that trampoline
re-signs `x1` (`autiza`/`pacia #0xc231`) and `braa`s to it — i.e. `N+0x20` is a call target. Whether
selector-1 user bytes reach `N+0x20` depends on the external-method ABI (see §8); if they do, this is
an **indirect-call primitive**, gated by **Gate 5 (PAC)** on the final `braa`.

**Ranking summary:** #1 > #2 > #3 (unreachable) ≫ #4 (call, not write). None is a *demonstrated*
controlled write: every candidate either fails to carry attacker data (Gate 6), is closed by
pointer authentication (Gate 5), or likely sits in a typed zone (Gate 1).

---

## 8. Bug / reachability / controlability — separate verdicts

- **The bug exists (A):** yes, structurally. A's client close performs no closed-state marking, the
  scheduler lives at `C+0x138`, and there is no `+0x138` guard on the operation paths (2 sites, both
  unrelated). B marks closed and adds 13 guard sites. This is consistent with a real pre-fix
  lifetime hole. (Matches the earlier teardown-delta note, re-verified here.)
- **Reachable (A):** selector 1 (async, `0x1b0` struct) and selector 10 (marker, `0x18` struct) are
  app-reachable per prior device probes; the async submission/enqueue/drain chain is present and
  reachable. The **write** consumers, however, sit behind object reclamation.
- **Controllable (A): can't demonstrate statically.** No store on the consumption path writes an
  **attacker-chosen value to an attacker-chosen address**. Attacker data enters the fresh operation
  as *values* (rows 2,3,6,7,10,11) and the marker is bounded to `{0,1,2,3}` (row 4). Address control
  requires reclaiming the freed operation (or node) first, and the only address-bearing stores
  (#1/#2) are then closed by pointer auth (#1) or constrained to kernels pointers (#2).
- **The single field the public report calls a "credit" is bounded** in A: `C+0x160 ∈ {0,1,2,3}`.

---

## 9. Device work

None performed in this task. Other subagents were using the shared device; this deliverable is
purely static (dual-build disassembly), so no crash pull or helper launch was needed. The op
reclaim class (typed vs generic) and the exact object sizes remain a **runtime** question —
`cannot-determine` statically.

## 10. Unverified / cannot-determine

- The **operation free** site and the reclaim class (kalloc_type vs generic) — not resolved
  statically; no direct `bl` to a free import on the async path was found in the disassembly.
- The exact identity/return of imports `0xfffffff008dee128`, `0xfffffff008dee928`,
  `0xfffffff008dedfc8/48`, and the `+0xc1c` accessor helper `0xfffffff008dee028` — the kext PLT
  slots are chained fixups that did not decode to scaler symbols with my resolver, so their names
  are **unverified**; I used behaviour only.
- Whether selector-1 user bytes genuinely reach the callback args `N+0x18..0x30` (the external
  method ABI) — marking rows 10/11 as value-controlled assumes x1 in `0xfffffff008d02518` is the
  copied-in user struct; not proven end-to-end here.
- The `+0xc94` field's owning object identity (the flush routine operates on a large vtable object;
  whether it is the request/operation object is not proven).
- Row 18's release body (the client's `vtable+0x28` method) was not disassembled.

## 11. Six-gate status for the async UAF write path

1. **Reclaim** — operation alloc is via OSMetaClass alloc; typed-zone membership **cannot-determine**.
   If typed, this gate alone kills every write candidate.
2. **Linked-while-free** — drain unlinks inside the lock but *invokes the callback after releasing
   it*; free-without-unlink-under-use is **open** (this is the bug).
3. **Consumer locking** — **open**: lock dropped at `0xfffffff008db8198`, callback fires at
   `0xfffffff008db820c`.
4. **Bounds at use** — node count bounded `≤0x80`; drain uses a fixed `0x80`×`0x58` walk with a
   `b.eq → brk` guard (`0xfffffff008db84d4/0xfffffff008db84dc`); **closed** for indexing.
5. **Pointer auth** — **closed** for the callback (`blraa …#0x61de`), the client vtable
   (`autda …0xcda1`), and the trampoline target (`pacia #0xc231`). This is what kills candidate #1/#4.
6. **What the write stores** — attacker data reaches the operation only as **values**; every
   address-bearing store carries a **kernel pointer** or a **kernel-chosen base**. **closed** for a
   pure value-controlled write.
