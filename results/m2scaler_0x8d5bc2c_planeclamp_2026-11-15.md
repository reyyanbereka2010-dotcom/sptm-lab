# M2Scaler `0x8d5bc2c` — the 27.3 change is a loop-trip-count clamp on an index write

**Verdict up front:** the B-only `cmp w0,#2 / b.hi` at `0x8e59ef4` is **not** an
enum/version gate. It clamps the trip count of a loop whose body writes through
`x21` into three per-index arrays on the driver object, and two of those arrays
are provably **3 entries**. A (27.0.1) and 27.2 (24B119) use the raw count.
This corrects `STATUS.md` §335.4 and §8.1 of
`results/iogpufamily_dispatch_0x18_2026-11-15.md`, both of which called the
change enum-only and "not a bound defect".

Exploitability is **not** established statically: the count is an IOSurface
field and the method is an un-symbolicated virtual, so whether `>3` is
deliverable to it is the open branch (§5).

Images: A = `lab/kc/kernel-24A446.decompressed` (27.0.1, base
`0xfffffff007004000`); B = `kernel-24C5037i.decompressed` (27.3-beta);
M = `kernel-24B119.decompressed` (27.2). Kext
`com.apple.driver.AppleM2ScalerCSCDriver`.

---

## 1. Three earlier claims that were wrong

**(a) "merged multi-function blob".** It is a single function.
The prologue pattern (`sub sp,sp,#0x140` … `stur w1,[x29,#-0x64]`, 44 bytes,
free of PC-relative operands) matches exactly once in each image:

| image | function VA | insns | next `bti c; pacibsp` | delta |
|---|---|---|---|---|
| A 27.0.1 | `0xfffffff008d5bc2c` | 4662 | `0xfffffff008d60508` | `+0x48dc` = 4663 insns |
| B 27.3 | `0xfffffff008e55b38` | 4774 | `0xfffffff008e5a5d4` | `+0x4a9c` = 4775 insns |
| M 27.2 | `0xfffffff008d928f0` | ~4662 | — | — |

The next prologue lands exactly one instruction past `nA`, so `nA` is the
function length, not a scanner artifact.

**(b) "A already has the added `b.hi` at +0x4920".** `+0x4920` is instruction
index 4680 > `nA = 4662` — past the end of the function. Inside the function A
has **zero** `b.hi`:

| | `b.hi` | `b.lo` | `b.hs` |
|---|---|---|---|
| A | 0 | 2 | 1 |
| B | 1 | 3 | 1 |

A's three UBOUNDs all have B counterparts (register-renamed). B added exactly
two, both genuinely B-only.

**(c) "the B-only guards gate device enums / dead values".** Guard #1's value is
the loop trip count (§2); it is read at `cmp x26,x21`. It is not a dead store —
the earlier "written once, never read" claim came from grepping `w26` only, and
the read is `x26`.

## 2. Guard #1 — a capacity clamp on a loop-indexed write

### 2.1 Where the count comes from

Prologue: `(self=x0, u32 mode=w1, ctx=x2)`;
`sub = ctx + (mode==1 ? 0x750 : 0x490)` (`csel` at `0x8d5bc6c`), stored to
`[x29-0x70]`; `x20 = [sub+0x90]`.

`0x8d5fee4  bl 0x8dee608` is an import thunk
(`adrp x17,#0x7e68000; add x17,x17,#0x7a8; ldr x16,[x17]; braa x16,x17`).
Slot `0xfffffff007e687a8` = `0x8011000002c44d2c` → target
`0xfffffff009c48d2c`, in `com.apple.iokit.IOSurface/__TEXT_EXEC`:

```
0x9c48d2c: bti c
0x9c48d30: ldr w0, [x0, #0x98]
0x9c48d34: ret
```

So `n = ((IOSurface*)x20)->field_0x98`. The same field is used as the bound in
the surface's plane accessor at `0x9c48d90` (`ldr w9,[x0,#0x98]; cmp w1,w9;
b.hs fail`) against a `0x38`-stride array at `[x0+0x180]` — i.e. it is the
element count that the surface itself treats as authoritative. Every other
thunk called on `x20` in this function also resolves into IOSurface
(`+0x80`, `+0x234`, bitfield `+0x3d1`, …), so `x20` is an IOSurface.

### 2.2 A: raw count, unclamped

```
0x8d5fee4  bl thunk            ; w0 = surf[+0x98]
0x8d5fee8  cbz  w0, 0x8d60318  ; n == 0 -> no-plane path
0x8d5fef0  mov  w26, w0        ; <-- n, verbatim
0x8d5fef4  adrp x27, ...
0x8d5fef8  add  x27, x27, #0x270
0x8d5fefc  mov  x0, x20        ; <-- loop head (b.ne target)
   ...
0x8d602d8  add  x9, x8, #0x298
0x8d602dc  str  w23, [x9, x21, lsl #2]   ; array1[i] = w23
0x8d602e0  add  x9, x8, #0x2a4
0x8d602e4  str  w22, [x9, x21, lsl #2]   ; array2[i] = w22
0x8d602e8  add  x21, x21, #1
0x8d602ec  cmp  x26, x21
0x8d602f0  b.ne 0x8d5fefc
```

`x26` appears four times in the whole function: save/restore on the stack, the
`mov w26,w0`, and the `cmp x26,x21`. There is no clamp, mask, or second check.

### 2.3 Array capacity is exactly 3

Object offsets touched in `[0x280,0x2d0)` (A):

```
0x282 0x286 0x28c 0x292   (byte-array bases, separate)
0x298  add x9,x8,#0x298   -> str w23,[x9,x21,lsl #2]
0x2a4  add x9,x8,#0x2a4   -> str w22,[x9,x21,lsl #2]
0x2b0  str w0,[x8,#0x2b0]      <- scalar field, unindexed
0x2b4  strb w8,[x9,#0x2b4]     <- scalar field
0x2bc  ldrb w9,[x8,#0x2bc]     <- scalar field
```

`0x2a4 - 0x298 = 0xC` = 3 words, and `0x2b0` is a distinct scalar field written
unindexed. Both arrays are therefore 3-entry, and the two `str`s are 4 bytes
each: iteration `i = 3` writes `array1[3]` onto `array2[0]` and `array2[3]` onto
the `0x2b0` scalar. Larger `n` walks further into (and eventually past) the
object.

A third array, `obj+0x200`, is written through the same counter
(`0x8d60204  add x8,x8,#0x200; mov w9,#2; str w9,[x8,x21,lsl #2]`).

### 2.4 B: the clamp

```
0x8e59ef4  cmp  w0, #2
0x8e59ef8  b.hi 0x8e59f60
0x8e59efc  mov  x0, x20
0x8e59f00  bl  thunk            ; same thunk, same arg
0x8e59f04  cbnz w0, 0x8e59f64
   ...                          ; n == 0 -> success path (0x8e59f08..)
0x8e59f60  mov  w0, #3
0x8e59f64  mov  x21, #0
0x8e59f68  mov  w27, w0         ; <-- trip count
   ...
0x8e5a3e4  str  w19, [x9, x21, lsl #2]   ; obj+0x298
0x8e5a3ec  str  w22, [x9, x21, lsl #2]   ; obj+0x2a4
0x8e5a3f0  add  x21, x21, #1
0x8e5a3f4  cmp  x27, x21
0x8e5a3f8  b.ne 0x8e59f74
```

The second call is the identical thunk on the identical argument, and the target
is a pure `ldr; ret`, so both calls return the same `v`:

* `v > 2` → trip count `3`
* `1 <= v <= 2` → trip count `v`
* `v == 0` → no loop

i.e. **`min(v, 3)` for `v > 0`**. Behaviour is identical to A for `v ∈ {0,1,2,3}`
and differs only at `v > 3` — the signature of a minimal bound patch.

### 2.5 27.2 already has the A shape

M's function (`0x8d928f0`, located by the byte-identical prologue) retains the
A shape exactly, at the same instruction indices:

```
0x8d96f9c  add x9, x8, #0x298
0x8d96fa0  str w23, [x9, x21, lsl #2]
0x8d96fa4  add x9, x8, #0x2a4
0x8d96fa8  str w22, [x9, x21, lsl #2]
0x8d96fac  add x21, x21, #1
0x8d96fb0  cmp x26, x21
0x8d96fb4  b.ne 0x8d96bc0
```

and contains **no** `cmp w0,#2`. So the clamp entered in 27.3, after the
27.0.1→27.2 window — it is a post-window change, not something the closed
window fork already covers.

## 3. Guard #2 is an enum-set widening, not a bound

```
B 0x8e5a1e0  add  x9, x8, #0x27c
B 0x8e5a1f8  ldrb w9, [x10]        ; x10 = obj+0x27c+idx (poison-select)
B 0x8e5a1fc  sub  w9, w9, #3
B 0x8e5a200  cmp  w9, #2
B 0x8e5a204  b.lo 0x8e5a22c        ; taken for byte in {3,4}
   ...
B 0x8e5a22c  add  x9, x8, #0x24c   ; per-index reads, not an error path
B 0x8e5a244  ldr  w23, [x10]
B 0x8e5a248  add  x9, x8, #0x258
B 0x8e5a260  ldr  w24, [x10]
```

A's counterpart is `0x8d60260 cmp w9,#4; 0x8d60264 b.ne 0x8d602e8`. A accepts
only the state byte `4`; B accepts `{3,4}` and both branches perform the
per-index array read. The change **widens** the accepted state set; it is not a
range check on an index.

## 4. No other added comparison is a length check

644 diff hunks, but the added comparisons are exhausted by:

* **12 immediate `cmp`s** — enum/flag tests: `#2`, `#1`, `#9`, `#7`, `#5`,
  `#4`, `#0x10`, `#0x20`.
* **10 register `cmp`s** — nine are `cmp xN, wN, sxtw`, the compiler
  `-fbounds-safety` truncation check that feeds the `movk …,#0x2bad,lsl#48;
  csel …,eq` poison-pointer select (present in A too). The tenth is
  `cmp x27, x21` — the loop bound itself (§2.4).

Zero added comparisons load a length/count from memory and compare an index
against it. The `cmp w0,#2` clamp is the only bound added, and it is the only
one that needed to be.

The remaining churn is dominated by a struct-layout change, which is why the
aligned diff is noisy rather than patch-like:

```
ldr d0,[x9,#0xf88] -> #0x1b8
ldr d0,[x9,#0xf80] -> #0x1b0
ldr q0,[x9,#0x100] -> #0x330
```

## 5. Reachability and the open branch

**Reference set.** `0xfffffff008d5bc2c` appears as 25 chained-fixup rebases, all
inside `AppleM2ScalerCSCDriver/__DATA_CONST` (`0x7e368f8..0x7e68b40`), each the
identical qword `0x8011785e01d57c2c` → `base + 0x1d57c2c`. Neighbouring slots
hold other functions of the same kext, i.e. real method tables. There are **0**
direct `bl`/`b` callers and no `IOExternalMethodDispatch` entry. Which virtual
methods these slots are (and therefore which selector can reach the function)
cannot be resolved without a KDK for 24A446.

**What amplification would require.** For an OOB write, a caller must hand the
method an IOSurface whose `field_0x98 > 3`. That field is the surface's own
element count (the plane accessor bounds indices against it), and it is set from
the surface's `kIOSurfacePlaneInfo` at creation. Whether IOSurface caps it at 3
for this path, and whether a caller-supplied surface reaches this virtual, is
not settled by the instructions alone.

**Status.**

* **CLOSED [O, static]:** the 27.3 change at `0x8d5bc2c` is a capacity clamp on
  a loop-indexed kernel write (`min(count, 3)` guarding two provably 3-entry
  arrays). The §335.4/§8.1 reading — merged blob, A already had the guard,
  guards gate enums, "no bound defect" — is refuted at instruction level.
* **OPEN [D]:** whether `count > 3` is deliverable to this method, i.e.
  whether the clamp closed a reachable OOB write.

**Named decisive test `T-M2S-PLANES`.** Create an IOSurface with
`kIOSurfacePlaneInfo` = 4 entries, install it as the M2Scaler source through
the `IOSurfaceAcceleratorClient` set-surface selector (the §125 surface), and
drive the transform path. *Pass* = 27.3 writes index 3 as a clamp while
27.0.1/27.2 write `array1[3]`→`array2[0]` and `array2[3]`→`obj+0x2b0`
(intra-object corruption; kpanic for larger counts). *Fail* = the surface is
rejected or the method never sees it → the clamp is defensive and the branch
closes negative. Cheaper prerequisite: a 24A446 KDK, to symbolicate the 25
`__DATA_CONST` slots and read the caller that populates `ctx+0x90`.

## 6. Standing verdict

Unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501. This is
a static finding about a 27.3 patch, not a primitive on the lab device.

---

## 7. Update (2026-11-15, later) — §5's symbolication gap is closed [O]

The "un-symbolicated virtual" of §5 is now named. `0xfffffff008d5bc2c` is
**`AppleM2ScalerCSCHalMSR::setTransformFormat(DestinationOrSource,
M2ScalerCSCRequest*) const`** — slot `+0x140` of every `vtable for
AppleM2ScalerCSCHalMSR<N>` (25 classes), resolved by aligning the iOS and macOS
C++ vtables (+0xD0 shift) against the macOS KDK's `AppleM2ScalerCSC.kext`. The
clamp stores of §2 (`0x8d602dc` / `0x8d602e4`) are confirmed inside this
function. Method and evidence: `results/kdk_kext_symbols_2026-11-15.md` §4,
STATUS §337.

What this does **not** change: §5's **OPEN** branch — whether an IOSurface with
`field_0x98 > 3` is deliverable to this method — remains open, and
`T-M2S-PLANES` keeps its pass/fail definition. The naming removes §5's
"cheaper prerequisite" blocker; it is not a reachability result.

---

## 8. Update (2026-11-15, later still) — the surface-side question is answered [O]

§5 left two sub-questions in one sentence: *"Whether IOSurface caps it at 3 for
this path, and whether a caller-supplied surface reaches this virtual."* The
first is now settled, and the answer is **no, it does not cap at 3** — the user
creation path caps at **20**.

### 8.1 Two IOSurface layout paths exist, with different caps

`IOSurface` keeps the plane count at `+0x98` and a plane array pointer at
`+0x180`. Where that array *lives* depends on which creation path ran.

**Descriptor path — cap 3.** `IOSurface::setLayoutFromDescriptor`
(`0xfffffff009c50854`):

```
0x9c50990  ldr w8, [x19, #0x98]     ; count read out of the descriptor
0x9c50998  cmp w8, #3
0x9c5099c  b.ls  0x9c509a8          ; <= 3 -> inline array
0x9c509a0  mov w0, #0                 ; > 3 -> return failure
0x9c509a8  add x9, x19, #0xa8
0x9c509ac  str x9, [x19, #0x180]     ; inline 3x0x38 array at +0xa8
0x9c509b0  mov w8, #3
0x9c509b4  str w8, [x19, #0x188]     ; capacity 3
```

**Properties path — cap 20.** `IOSurface::init…` from a properties dictionary
(`0x9c41884`, reached from `0x9c41284`):

```
0x9c41b50  adrp x1, "IOSurfacePlaneInfo"
0x9c41b5c  bl   <dict lookup>
0x9c41b80  blraa <obj->vtable[0x90]>   ; w0 = plane-info element count
0x9c41b84  str w0, [x19, #0x98]        ; <-- authoritative count, as given
0x9c41bdc  cmp w8, #3
0x9c41be0  b.hi  0x9c41d80             ; > 3 -> heap array, not failure
0x9c41be4  add x9, x19, #0xa8          ; <= 3 -> inline array
0x9c41d80  cmp  w8, #0x14              ; > 3 branch:
0x9c41d84  b.hi  <error>               ;    reject only above 20
0x9c41d88  lsl  x9, x8, #6
0x9c41d8c  sub  x1, x9, x8, lsl #3     ;   x1 = count * 0x38
0x9c41d98  bl   <alloc>
0x9c41da0  str  x0, [x19, #0x180]      ;   heap plane array
0x9c41da4  str  w8, [x19, #0x188]      ;   capacity = count
```

So the object is internally consistent at any count in `1...20`; the array is
always `count` entries of `0x38` bytes. The cap of 3 belongs to the
kernel-internal descriptor constructor, not to the object model.

### 8.2 The user path is the 20-plane one

```
IOSurfaceRootUserClient::s_create_surface_fast_path  0x9c5f424
  -> IOSurfaceRoot::createSurface                    0x9c5a52c
     -> 0x9c5a5a4                                     (init from properties)
        -> 0x9c41284                                  (IOSurface::init…)
           -> 0x9c41884                               (plane parsing, §8.1)
```

`IOSurfaceRoot::createSurfacePtr` (`0x9c5a4d8`) wraps the same
`createSurface`. There is exactly one caller of `0x9c41284` in the kext
(`bl @0x9c5a61c`), so the properties path is the user-client path.

**Consequence.** `IOSurface+0x98 ∈ 1...20` is user-reachable: an
`IOSurfaceCreate` dictionary carrying a `kIOSurfacePlaneInfo` array of 4 to 20
entries yields a live, fully-consistent surface whose count field is `> 3`.
§5's "whether IOSurface caps it at 3" is therefore **answered no**, and §2.3's
capacity argument now bites: the request-side arrays at `+0x298` / `+0x2a4`
hold 3 words each, and a count `n` in `4...20` makes the loop at `0x8d5fefc`
run `n-3` iterations past them.

### 8.3 What is still not established — the caller

The in-kext evidence for a call to slot `+0x140` was re-audited with a
register-tracking scan over the whole `AppleM2ScalerCSCDriver/__text`
(`0x8cad710..0x8dedef8`, 328 186 decoded instructions, `ldr xN,[xM,#0x140]`
tracked to an indirect branch with the destination register never rewritten).
Result: **6 sites, none of them `setTransformFormat`.**

| site | owning method | receiver |
|---|---|---|
| `0x8cc6be0` | `ApiodmaRegStream::initWithOptions(AppleM2ScalerCSCHal*, unsigned int)` | `this` (ApiodmaRegStream), 1 arg |
| `0x8d169e8` | `AppleM2ScalerCSCHalMSR23::configureStart_gatedContext(M2ScalerCSCRequest*)` | `safeMetaCast([this+0x140], x25)`, 1 arg |
| `0x8d16b98` | same | same |
| `0x8d1e6a8` | `AppleM2ScalerCSCHalMSR23::getClockIndexByWorkload_gatedContext(...)` | static table `0x7e48b18+0x140` |
| `0x8d223e0` | `BlockDescriptorRegStreamMSR23::resizeNeighborChannel(M2ScalerCSCRequest*, ...)` | `this`, multi-arg |
| `0x8d22830` | `BlockDescriptorRegStreamMSR23::configureNeighborChannel(M2ScalerCSCRequest*)` | `this`, multi-arg |

The two `configureStart_gatedContext` receivers are now identified exactly. In
the macOS KDK build the identical sequence is

```
0x158148  adrp x8, 0x26d000
0x15814c  add  x8, x8, #0x6d8
0x158150  ldr  x25, [x8]                 ; -> IosaFirmwareControlMSR23::metaClass
0x158158  bl   OSMetaClassBase::safeMetaCast   ; (via auth stub 0x236f18)
0x158184  ldr  x9, [x16, #0x200]
0x158194  blraa x9, x17                  ; IosaFirmwareControlMSR23 method, 1 arg
```

`[0x26d6d8]` is a rebase to `0x25adb8` = `IosaFirmwareControlMSR23::gMetaClass`
(`nm`), so the cast target — and therefore the class whose vtable slot is
called — is **`IosaFirmwareControlMSR23`, not a `HalMSR`**. `safeMetaCast`
being the callee also explains why the iOS side saw an unnamed
`com.apple.kernel` function at `0xa8b5144` (§ earlier note): it is
`OSMetaClassBase::safeMetaCast`, a core-kernel export.

So `setTransformFormat` has **no in-kext caller**: 0 direct `bl`/`b`, and no
virtual call at its slot with its `(this, u32, M2ScalerCSCRequest*)` shape.
Its 25 vtable slots are the only references in the image. The caller is
therefore either in another kext that holds a `HalMSR*`, or is reached through
the abstract `AppleM2ScalerCSCHal` base, which has its own
`setTransformFormat` (`0x16ede8` in macOS) and could be dispatched from a base
method compiled into a different translation unit.

### 8.4 Status after §8

* **CLOSED [O, static]:** `IOSurface+0x98 > 3` is user-reachable (cap 20 on the
  `IOSurfaceRoot` user-client path). §5's surface-side objection is dead.
* **OPEN [D]:** delivery of such a surface to `setTransformFormat`. The method's
  caller is not in `AppleM2ScalerCSCDriver/__text`; that is the remaining gap,
  and it is now a specific, bounded question rather than a whole-kext search.
* `T-M2S-PLANES` keeps its pass/fail definition, but its **prerequisite now
  holds statically**, so the device test can be built: a 4-plane surface is
  creatable from userland and only the plumbing into the transform path is
  unproven.
