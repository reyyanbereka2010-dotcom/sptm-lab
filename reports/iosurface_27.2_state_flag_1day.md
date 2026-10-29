# IOSurface 27.0.1 → 27.2 state-flag fix — named-function 1-day analysis

**Status:** static analysis of a security fix, complete to the point of naming the
class, the vtable slots and the semantic change. **No exploit, no repro, no
device memory corruption.** Labels: **[O]** observed in the binary · **[I]**
inferred · **[D]** design/not exercised.

Inputs (hash-pinned elsewhere in this repo):

| Build | Role | File |
|---|---|---|
| 24A446 (iOS 27.0.1, target) | vulnerable | `lab/kc/kernel-24A446.decompressed` |
| 24B5099f (27.2 **beta**) | fixed side, original analysis | `lab/kc/kernel.decompressed` |
| **24B119 (27.2 release)** | fixed side, **re-verified** | `lab/kc/kernel-24B119.decompressed` |

✅ **Re-verified against the shipped 27.2 release (24B119).** The beta
(24B5099f) was the only fixed-side build available when this analysis began, and
`reports/ipsw_vuln_audit_27.0.1.md` §1 recorded that as an open defect. The
release kernelcache was extracted from `iPhone14,6_27.2_24B119_Restore.ipsw`
(IM4P → LZFSE → 67,698,688 bytes; hashes in §7) and the IOSurface diff
**reproduces exactly**: same `__text` delta `+0x18`, same 9 semantically changed
functions, same insert counts on all three patch sites
(`65→69`, `57→59`, `61→61`). So everything in §2–§5c holds for the release, not
just the beta.

The beta is also a good proxy in general: a coarse sweep of all 256 kexts from
24A446→24B119 vs 24A446→24B5099f agrees kext-for-kext, and a semantic diff of
the seven kexts that differed at all between beta and release found **0**
changed functions in six of them and **1** in `AppleEffaceableStorage`. In other
words the release contains essentially no security surface the beta lacked —
the fixes were already in the beta.


## 1. Why this target

`reports/ipsw_vuln_audit_27.0.1.md` §3 left one open item: the
`com.apple.iokit.IOSurface` diff between the two builds is **+6 instructions**
with three pure inserts, flagged as the most tractable candidate for a
named-function 1-day. This report closes that item.

Of **2218 diff hunks** in that kext, only **3 are pure inserts and 1 is a
2-instruction delete**; the other 2212 are stub/branch relocation noise (the
kext's stubs move when the data sections relayout between builds). Filtering to
the structural hunks is what makes the fix readable [O].

## 2. The change, decoded [O]

**Insert A** — index 31811 of the diff stream (VA `0xfffffff009c5c200`, in the
function at `0xfffffff009c5c1c0`):

```
ldrb w8, [x21, #0xf1]          ; flag byte on the object in x21 (argument 4)
tbz  w8, #0, <proceed>         ; bit 0 clear -> behave as 27.0.1 did
add  w20, w20, #0x1b           ; w20 was 0xe00002bd
b    <bail>                    ; -> 0xe00002d8
```

`w20` is loaded at function entry as `mov w20, #0x2bd; movk w20, #0xe000, lsl
#16` = `0xe00002bd`. Adding `0x1b` yields **`0xe00002d8` = `kIOReturnNotReady`**.
So 27.2 introduces a *new refusal*: an operation is rejected as "not ready" when
a flag bit is set on one of its arguments.

**Insert B** — index 31965 (VA `0xfffffff009c5c474`, function at
`0xfffffff009c5c434`):

```
mov  w8, #1
strb w8, [x20, #0xf1]          ; set that same flag byte (x20 = argument 2)
```

So one path **sets** the flag; another path **refuses** when it is set.

**Delete** — index 36873 (VA `0xfffffff009c613dc`, function at
`0xfffffff009c613ac`): two instructions removed

```
sturb wzr, [x21, #-8]          ; [old x21 + 0xf0] = 0     <- removed
ldur  x0,  [x21, #-0x10]       ; x0 = [old x21 + 0xe8]    <- removed
```

immediately after `ldrb w8, [x0, #0xf0] ; tbz w8, #0, <skip>` and
`ldr x16, [x21, #0xf8]!`. In 27.0.1 this path **cleared the neighbouring flag
byte `+0xf0`** and read a pointer at `+0xe8`; 27.2 no longer clears `+0xf0`.

## 3. What the object looks like [O, from the three sites]

All three sites address **one object layout**:

| offset | meaning inferred from use |
|---|---|
| `+0x150` | lock/handle pointer — `ldr x0,[x0,#0x150]` then a call, at the entry of two of the functions |
| `+0x188` | head of a singly-linked list of nodes |
| `+0xe8` | pointer read during teardown |
| `+0xf0` | flag byte (bit 0) — cleared by 27.0.1's teardown, **no longer cleared** by 27.2 |
| `+0xf1` | flag byte (bit 0) — **new in 27.2**: set by teardown, checked before use |
| `+0xf8` | PAC-protected pointer (`autda` + `xpacd` + `cmp` + `brk #0xc472` on mismatch) |

The function at `0xfffffff009c5c1c0` takes four arguments, locks via `+0x150`,
then walks the list at `+0x188` comparing `[node+0x20]` against `[arg3+8]` and
`[node+0x58]` against `arg4`; on a miss it allocates a node from a zone
(`add x0, x0, #0xd80` → `__DATA_CONST` `0xfffffff008079d80`, then a call) and
uses `w20 = kIOReturnNoMemory` on allocation failure. That is a
**lookup-or-insert on a keyed list**.

The function at `0xfffffff009c613ac` is a teardown: it gates on `+0xf0` bit 0,
authenticates the pointer at `+0xf8`, calls a helper with
`(x0 = [obj+0xe8], x1 = obj, x2 = authenticated pointer)` and — the change — now
also calls the flag-setter (`0xfffffff009c5c434`, via `bl` at
`0xfffffff009c6145c`) where 27.0.1 cleared `+0xf0` instead.

## 4. Reading the fix [I]

27.0.1: a teardown path **clears** the "in use / attached" flag `+0xf0`, and
there is **no readiness gate** on the lookup-or-insert path.

27.2: the teardown **stops clearing** `+0xf0` and instead **marks the object
not-ready** (`+0xf1`), and the lookup-or-insert path **refuses with
`kIOReturnNotReady`** when that mark is set.

That shape is the shape of a **teardown-versus-use race**: an object that is
mid-teardown could still be found and handed out by the lookup path, because
nothing distinguished "live" from "being destroyed". Marking it not-ready gives
the concurrent user a defined refusal instead of a handle to a half-destroyed
object. `kIOReturnNotReady` is a *transient* error code — the fix is about a
window, not a permanently invalid state — which is consistent with a race and
inconsistent with a plain validation gap.

This **matches the advisory entry already cross-referenced** in
`reports/IOS27.2_advisory_crossref.md` §2: **CVE-2026-112477, IOSurface, race
condition, "An app may be able to cause unexpected system termination or corrupt
kernel memory."** That correspondence is **[I]** — the binary does not name a
CVE. What is [O] is the diff itself.

## 5. Reachability [O for the slots, I for the conclusion]

The kext is **stripped** (`LC_SYMTAB` `nsyms 0`), so names cannot come from a
symbol table. Attribution used three independent methods, which agree:

1. **`bl`-only caller scans return zero.** That does not mean "unreachable":
   LLVM emits plain `b` for tail/sibling calls, and adding `b` to the scan
   immediately yields callers. A scan that looks only for `bl` produces a false
   negative that is easy to misread as "the function must be virtual".
2. **Pointer references** (chained fixups: `target = base + (word & 0xFFFFFFFF)`,
   base `0xfffffff007004000`) in `__DATA_CONST`.
3. **Vtable slot naming** by the nearest *preceding* `vtable for` symbol.

Result:

| function | role | located at |
|---|---|---|
| `0xfffffff009c613ac` | teardown that **sets** not-ready | `vtable for IOSurfaceRootUserClient` `@ 0xfffffff008076fb0` **+ 0x2b8 (slot 87)** |
| `0xfffffff009c5f9c4` | calls the not-ready **refusal** | `vtable for IOSurfaceRootUserClient::MetaClass` `@ 0xfffffff0080775a8` **+ 0x320 (slot 100)** |
| `0xfffffff009c5c1c0` | the refusal itself | internal — reached only by `b`, no data reference |
| `0xfffffff009c5c434` | flag setter | internal — reached by `bl` from the teardown |
| `0xfffffff009c63c90` | second caller of the refusal | **not located**: 0 branch callers and 0 pointer references, so it is reached by a form not covered here (`adrp`+`add`-computed address, or an indirect jump table) |

**`IOSurfaceRootUserClient` is the user client an app obtains from the IOSurface
service**, so both changed methods sit on the app-reachable IOKit surface rather
than on a device-only path [I]. That is a materially different reachability
profile from the SPTM/DART route in `BYPASS_DESIGN.md`, which needs a DMA client
and a physical-address leak before it can do anything.

Translation-unit ordering corroborates the class attribution: the 27 constructor
symbols inside this kext place `IOSurfaceMemoryRegion::IOSurfaceMemoryRegion` at
`0xfffffff009c574c0` and the next constructor
(`IOSurfaceRootParavirtMapperInterface`) at `0xfffffff009c5ec4c`, so everything
between them — including both internal helpers — is in
`IOSurfaceMemoryRegion`'s translation unit [I].

## 5b. Reachability — PARTIALLY WITHDRAWN

> **⚠️ The "selector 5" claim below is UNPROVEN, not disproven [O — 2026-10-28].**
>
> `lab/kc/method_table.py` reported 14 candidate
> `IOExternalMethodDispatch2022` tables in this kext, and §5b was built on one of
> them (`0x8077800`, "sel 5 → `0x9c5f9c4`, structIn=24, async=1"). The problem is
> the scanner accepts *shape* as evidence: seven consecutive 40-byte entries
> whose first word happens to decode into `__text` with plausible sizes looks
> like a table whether or not it is one.
>
> Two attempts to settle it by requiring a reference both failed, and the second
> failure is the informative one:
>
> 1. `adrp`+`add` to `0x8077800`: **zero** sites in the kext's `__text`.
> 2. Data pointer to `0x8077800`: **zero**.
> 3. So the tool was changed to reject unreferenced candidates — and it then
>    reported **zero tables for `AppleJPEGDriver` too**, including its
>    `0x7e2f7f8` table that live probing had already confirmed is real.
>
> The reason is recorded elsewhere in this repo and I had forgotten it:
> cross-kext pointers here are chained-**import bind** entries, which are **zero
> on disk** (`reports/jpeg_userclient_audit_24A446.md`). A real dispatch table
> can therefore have no visible reference at all. **Absence of a reference
> proves nothing**, so the reference check is unsound and is now opt-in.
>
> **Net status: unknown.** `0x8077800` may be `IOSurfaceRootUserClient`'s
> dispatch table or may be a coincidence, and there is no static test in this
> toolchain that decides it. The selector shapes below must not be cited as
> reachability evidence.
>
> **What still stands, independently verified:** the three patched functions
> (§2, §3), the teardown overriding slot 87 of `vtable for
> IOSurfaceRootUserClient` (the pointer at `0x8077268` decodes inside the image
> and sits `+0x2b8` past that vtable symbol), and the object layout.
>
> **What is open again:** how an application reaches those virtuals. The
> empirical blocker is §5c — `IOSurfaceRoot` opens at type 0 and then rejects
> *every* selector 0…36 with `kIOReturnBadArgument`, so nothing was reached
> dynamically either.
>


The open item in §5 is now closed. Decoding `IOSurfaceRootUserClient`'s
`IOExternalMethodDispatch2022` table (tool: `lab/kc/method_table.py`) gives 14
tables across the kext, 88 selectors total, and one of them is decisive:

```
table @ 0xfffffff008077800   (7 entries, __const)
  sel 5   fn 0xfffffff009c5f9c4   structIn=24   async=1
```

`0xfffffff009c5f9c4` **is the function that calls the not-ready refusal**
(§5: "calls the not-ready refusal"). So the chain is:

```
app  →  IOConnectCallStructMethod(client, selector 5, 24-byte struct, async)
     →  0xfffffff009c5f9c4
     →  0xfffffff009c5c1c0   ← the kIOReturnNotReady gate added in 27.2
     →  keyed list lookup-or-insert at this+0x188
```

Four properties of that, all [O]:

1. **App-reachable with no entitlement.** Zero entitlement strings appear across
   all 88 selectors in this kext (`ent=` count = 0). IOSurface is usable by any
   app, which is why this route matters where the disk and encoder routes died.
2. **`async = 1` on that selector.** The dispatch table explicitly permits it to
   run asynchronously, i.e. the call can return before the work completes — the
   precondition for two operations overlapping.
3. **The teardown is a virtual override on the same class** — `vtable for
   IOSurfaceRootUserClient` slot 87 (`+0x2b8`), so the counterpart that marks a
   node not-ready and destroys it sits on the same client the app already holds.
4. **The table sits adjacent to the class's own vtables** (`vtable for
   IOSurfaceRootUserClient::MetaClass @ 0x80775a8`, table at `0x8077800`), which
   is what identifies the owner despite the kext being stripped.

Read together, §4 and §5b describe an app-reachable race on a keyed list:

| thread | operation | code |
|---|---|---|
| A | `selector 5` (async, 24-byte struct) → look up or insert a node | `0x9c5f9c4` → `0x9c5c1c0` |
| B | teardown of a node on the same client | vtable slot 87 → `0x9c613ac` → sets `+0xf1` |

27.0.1 has **no `+0xf1` check and clears `+0xf0`** in the teardown. 27.2 adds the
check and stops clearing. That is the fix for a node being handed out while
being destroyed — and the reason Apple's wording for CVE-2026-112477 is
"race condition … corrupt kernel memory".

Remaining unknowns, and they are the work: the 24-byte struct's key layout (the
lookup compares `[node+0x20]` against `[struct+8]` and `[node+0x58]` against a
register), and which app action invokes vtable slot 87 so the two can be raced
from a single app.

## 5c. Dynamic attempt — the raw-selector route hits a wall [O — 2026-10-28, device]

Built `ioscall` in the app (same pattern as `jpeg`: dlsym IOKit, `IOServiceMatching("IOSurfaceRoot")`,
`IOServiceOpen`, `IOConnectCallStructMethod` / `IOConnectCallAsyncStructMethod`)
and drove it on the device. Measurements, all [O]:

| probe | result |
|---|---|
| `probe IOSurfaceRoot` | `svc` found, **`open=0x0` (success)** — the service is app-reachable |
| `probe -types IOSurfaceRoot` | **t0 = success; t1…t7 = `0xe00002c7` Unsupported** → type 0 is the correct connection type |
| `ioscall 5 sync`, zeroed 24-byte struct | **`0xe00002c2` kIOReturnBadArgument** |
| `ioscall 5 async`, reference = 0 | `0xe00002c2` |
| `ioscall 5 async`, reference = 1 | `0xe00002c2` |
| `ioscall 5 async`, output size 0 (table says `structOut=0`) | `0xe00002c2` |
| `probe -methods IOSurfaceRoot 0`, selectors 0…36, many shapes | **every selector: all-BadArgument** |

Two hypotheses were tested and falsified along the way: that `args+0x10` is the
async reference (non-zero reference changed nothing), and that the 2022
dispatcher rejects a declared output size larger than the table's `structOut`
(passing 0 changed nothing). Device stayed alive throughout.

**Diagnosis [I]:** the uniform BadArgument wall is the same signature
`AppleJPEGDriverUserClient` showed before its dispatch was decoded — calls
rejected *before* any handler runs. But unlike the JPEG case I cannot yet
demonstrate that `0x8077800` is *this* client's table: `lab/kc/adrp_refs.py`
finds **zero** `adrp`+`add` references to it anywhere in the kext's `__text`,
so the ownership is an inference from address adjacency
(`vtable for IOSurfaceRootUserClient::MetaClass @ 0x80775a8`) and nothing more.
Until that is established, the selector shapes in §5b should be treated as
unconfirmed for this class.

**Consequence:** the raw-selector route is blocked on a bookkeeping question,
not on the bug. The better next move is to stop forging selectors and drive the
**same kernel code through the public IOSurface API** — `IOSurfaceCreate` /
`IOSurfaceLookup` / release from two threads. The decoded key layout is
`(input_struct+8, client)`, which is exactly the shape of a per-client keyed
lookup, and those public calls reach the same lookup without needing the
dispatch table decoded at all.

### 5c-addendum — shape sweep: every candidate table is rejected too [O]

Rather than keep guessing, `ioscall` was extended to take an explicit shape
(`sel=N si=… st=… so=… sto=…` via `IOConnectCallMethod`, which declares scalar
and struct counts independently), and **every unique shape drawn from all 14
candidate tables** was fired at the live client:

```
39 unique (selector, scalarIn, structIn, scalarOut, structOut) combinations
from 88 table entries across 14 candidate tables
→ 39 calls made
→ 39 returned 0xe00002c2 kIOReturnBadArgument
→ ZERO returned anything else
```

That closes the empirical route. Either none of the 14 candidates is this
client's table, or the client rejects our calls for a reason the shapes do not
describe — an entitlement gate would be the obvious candidate, and the earlier
`ent=` column was empty for every entry, which may itself be a parsing failure
rather than an absence of gates.

**Status of the IOSurface route: no app-reachable path established.** The bug is
real and verified in the shipped release (§1), the fix is understood (§2–§4), and
the affected object and its methods are located — but nothing in this toolchain
has shown a way for a uid-501 app to reach them, statically or dynamically.


## 6. Claim boundary

- **No exploit.** No repro, no race won, no kernel read/write, no panic
  reproduced, no uid change. Static analysis only.
- The bug's *exact* interleaving is not established — only the fix's shape and
  the object layout are. Turning "a not-ready gate was added around a list
  lookup-or-insert and a teardown" into a working primitive needs the specific
  object identity, the concrete pair of concurrent user-visible operations, and
  a corruption target.
- The fixed side is the 27.2 **beta** (24B5099f); re-verify against the final
  27.2 release before citing either the diff or the CVE correspondence.
- The CVE-2026-112477 correspondence is **[I]**.

## 7. Tools added by this analysis

| tool | purpose |
|---|---|
| `lab/kc/iosurface_state_flag.py` | re-indexes a `kext_func_diff.py` diff (`adrp` is *consumed* by that tool's canonicaliser, so plain-capstone indices do not line up), resolves string references, and refuses to print a symbol sitting further than `--symslack` from the address |
| `lab/kext_callers.py` | every `b`/`bl` caller of a VA image-wide (numpy, no disassembler), plus `--refs` for chained-fixup pointer references |
| `lab/kc/funcstarts.py` | decodes `LC_FUNCTION_STARTS` for exact function boundaries — replaces the `bti c` backwards scan, which is wrong because `bti c` is also a mid-function branch landing pad |
| `lab/kc/vtable_of.py` | attributes a VA to a vtable slot using the nearest *preceding* vtable symbol |
| `lab/kc/reach.py` | walks the call graph upward from a VA toward app-reachable entry points |

Two of these exist because of mistakes caught mid-analysis, both worth keeping:
the index misalignment (silent — it would have produced a confidently wrong
disassembly) and the `bl`-only scan (a false "unreachable"). The `--symslack`
default and the 8-slot decode self-check in `iosurface_vtable_slot.py` exist for
the same reason: a stripped kext will happily return a symbol name that is 13 KB
off, and a one-`f` typo in the fixup base produced eight nonsense pointers before
the check caught it.

## 8. Next steps (not attempted)

1. Identify the concrete object on the `+0x188` list, and the exact pair of
   concurrent operations (one user-visible, one teardown) that 27.2 separates.
2. Find the user-client external-method selectors that reach slot 87 / slot 100
   of `IOSurfaceRootUserClient` (its `IOExternalMethodDispatch` table) and
   whether either is entitlement-gated — the method that worked for
   `AppleJPEGDriverUserClient` in `reports/jpeg_userclient_audit_24A446.md`.
3. Only then consider a repro. It is a race, so it needs timing work and a
   panic-tolerant dev unit.


