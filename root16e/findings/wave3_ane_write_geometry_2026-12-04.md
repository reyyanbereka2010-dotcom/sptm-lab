<!--
[INPUT]: the 24A446 and 24B156 iPhone17,5 filesets (`AppleH16ANEInterface`),
         `lab/kc/ane_dump_adhoc.py`, `lab/kext_callers.py`, and the prior
         `results/ane_symbolindex_write_localization_2026-11-28.md` (H11 twin).
[OUTPUT]: the measured container geometry, the per-call count lifetime and
          zero-on-create proof, the exact OOB-write offsets per count value, the
          cleanup-walk panic gate, the read-channel verdict, and a correction to
          the prior receipt's storeback claim.
[POS]: rebased wave-3 ANE receipt for root16e. Supersedes the primitive-shape
       section of the wave-1 ANE finding and corrects the 2026-11-28 receipt.
       Closes the count-overflow write as a deterministic panic, not a primitive.
-->

# ANE `processInputBufferMappingInfo` — write geometry on `24A446`

Target: iOS 27.0.1 / `24A446`, iPhone 16e (`iPhone17,5`). Fix oracle: `24B156`.
Kext: `com.apple.driver.AppleH16ANEInterface`. Host-only; no device command run.

## 1. The two twins

| function | 24A446 entry | insns | 24B156 entry | insns |
| --- | --- | --- | --- | --- |
| `processInputBufferMappingInfo` | `0xfffffff008c2660c` | 358 | `0xfffffff008ccb41c` | 434 |
| `processOutputBufferMappingInfo` (twin) | `0xfffffff008c26ba4` | 354 | — | — |

Both twins carry the same two unguarded access families. All addresses below are
for the input twin; the output twin differs only by a constant offset.

## 2. Container geometry (measured)

The container is selected as `x14 + index * 0xc00`:

```text
0xfffffff008c269f0  mov  w9, #0xc00
0xfffffff008c269f4  umull x8, w8, w9        ; index * 0xc00
0xfffffff008c269fc  add  x9, x14, w8, sxtw  ; container
```

Layout, derived from the accesses inside the two functions:

| offset | field | access on `24A446` |
| --- | --- | --- |
| `+0x000` | `void *ptr[0xff]` (8 bytes each) | `str x27,[x11]` @ `0x8c26a28` |
| `+0x7f8` | `u32 count` | `ldr w8,[x9,#0x7f8]` @ `0x8c26a0c`; `str w8,[x9,#0x7f8]` @ `0x8c26a5c` |
| `+0x7fc` | `u32 symbolIndex[0xff]` (4 bytes each) | `ldr w12,[x13,#0x7fc]` @ `0x8c269a8`; `str w22,[x12]` @ `0x8c26a54` |
| `+0xbf8` | `u32 tag` | `str w10,[x9,#0xbf8]` @ `0x8c26a50` |
| `+0xc00` | **next container** | stride |

`0x7f8 / 8 = 0xff` pointer slots and `(0xbf8 - 0x7fc) / 4 = 0xff` index slots.
That 0xff is exactly the constant Apple tests in `24B156`.

## 3. The two bounds, both absent on the target

```text
24A446 (no symbolIndex bound)                 24B156
0x8c26780  lsl  x10, x22, #9                  0x8ccb4c4  ldr w8,[x22,#0x48]
0x8c26788  add  x11, x9, w10, sxtw           0x8ccb4c8  cmp w19, w8
           -> OOB read  [obj+0x40]+idx*0x200  0x8ccb4cc  b.hs <error>

24A446 (no count bound)                       24B156
0x8c26a0c  ldr  w8, [x9, #0x7f8]              0x8ccb82c  ldr  w10,[x9,#0x7f8]
0x8c26a10  lsl  x10, x8, #3                   0x8ccb830  cmp  w10,#0xff
0x8c26a28  str  x27, [x11]                    0x8ccb834  b.hs <error>
```

The `cmp <reg>, w<reg>, sxtw` / `csel` pairs around every access are the
multiply-overflow idiom (poison the pointer on 32-bit truncation). They are **not**
bounds checks: they pass for any index whose `index * scale` fits in 32 bits.

## 4. Count lifetime — per call, zero on container creation (corrected)

The container pool is allocated by `0x8c23bd0` once per request:

```text
0xfffffff008c2447c  ldr  w8,  [x10]        ; record.symbolCount
0xfffffff008c24480  add  x8, x8, x8, lsl #1
0xfffffff008c24484  lsl  x1,  x8, #0xa     ; size = symbolCount * 0xc00
0xfffffff008c24488  adrp x0,  #0xfffffff008001000
0xfffffff008c2448c  add  x0,  x0, #0x150   ; kalloc class view
0xfffffff008c24490  bl   #0xfffffff008d657d0
```

A second pool (class `0x8001000+0x1a0`) is allocated at `0x8c244d4`. The pool is
sized to hold exactly one `0xc00` container per record-level symbol entry.

The container index is a stack counter passed as the 8th argument (`x7` at
`0x8c24538` = `x29-0x8c`, i.e. the `u32` at `[sp+0x60]` inside the callee). It
starts at zero and names the next free slot:

```text
0xfffffff008c266ac  ldr  x8,  [sp, #0x60]  ; &nextContainer
0xfffffff008c266b0  ldr  w8,  [x8]         ; idx
0xfffffff008c266b8  umull x8, w8, #0xc00
0xfffffff008c266d8  str  wzr, [x9]         ; pool[idx].count = 0  (new slot)

0xfffffff008c269dc  add  w9, w8, #1        ; no tag match -> new container
0xfffffff008c269e4  str  w9, [x10]         ; nextContainer = idx + 1
```

A container that matches an existing tag is **not** re-zeroed. The search at
`0x8c2698c` derives the incoming tag from the current symbol index through the
tag table (`[obj+0x20] + idx*0x10`), compares it with the tag recovered from the
container's first symbol index (`[container+0x7fc]`), and on a match
(`0x8c269cc b.eq 0x8c269ec`) falls straight into the append at `0x8c269f0`.
The count then increments at `0x8c26a5c` without any reset.

Consequence: within **one request** a matched container's count grows
monotonically across (a) matching input-buffer descriptors in the
`[x20+0x1090]` loop and (b) record symbol entries that map to the same tag.
It does not survive the request. The caller frees both pools after the cleanup
walk; the next request allocates a fresh pool and restarts `nextContainer` at 0.

Correction to the previous revision of this section: the earlier claim "no
zero-store to `+0x7f8` in the whole kext / the count is never reset" is wrong.
The zero store is at `0x8c266d8`, and it targets the next free slot before the
container is created. Cross-call count persistence is disproven. The `24B156`
`cmp w10,#0xff` exists because a single request can append `0x100`+ times to one
container, not because counts accumulate across requests.

The append sits inside the per-descriptor match loop: one matching input buffer
per append, all against the one container selected for the current symbol tag.

## 5. Exact out-of-bounds offsets on `24A446`

`ptr` store address = `container + count*8`; `symbolIndex` store address =
`container + 0x7fc + count*4`. Capacity is `0xff` entries (`count = 0..0xfe`).

| count | `str x27,[container+count*8]` | `str w22,[container+0x7fc+count*4]` |
| --- | --- | --- |
| `0xfe` | `+0x7f0` (last legal slot) | `+0xbf4` (last legal slot) |
| `0xff` | `+0x7f8` → **overwrites `count`** (repaired by the next store) | `+0xbf8` → **overwrites `tag`** |
| `0x100` | `+0x800` → first symbolIndex slot clobbered with a kernel pointer | `+0xbfc` → last 4 bytes of the container |
| `0x101` | `+0x808` | `+0xc00` → **first 4 bytes of the next container** |
| `0x180` | `+0xc00` → **first 8 bytes of the next container** | `+0xdfc` → next container `+0x1fc` |
| `0x1ff` | `+0xff8` → next container `+0x3f8` | `+0xffc` → next container `+0x3fc` |

So the write leaves the object at `count = 0x101` for the index store and
`count = 0x180` for the pointer store, and corrupts the object's own
symbolIndex array from `count = 0x100`.

**Written values** — neither is caller-chosen:

- `x27` is the return of `bl 0xfffffff008c5f974(w0=1, x1=x21, x2=symbolIndex)` at
  `0x8c2672c`, i.e. a kernel object pointer keyed by the symbol index.
- `w22` is the caller-supplied `symbolIndex` (`ldr w22,[x10]` @ `0x8c266d4`), a
  32-bit value.

This is a **pool-relative OOB write inside the ANE mapping-info container pool**,
not an address-selectable write. The `0x100..0x17f` range replaces the object's
own symbolIndex entries with kernel pointers. Those entries are read again by the
tag search (`[container+0x7fc]` → tag table) in the same call, but the cleanup
walk panics before the call can return (see §8). There is no later call that can
consume the corrupted table.

## 6. Read channel — log only, no leak to the caller

The two symbolIndex-indexed OOB reads feed a varargs log call:

```text
0xfffffff008c267a4  add  x12, x9, w10, sxtw   ; [obj+0x20] + idx*0x10
0x8c267b4           ldr  w9,  [x12]           ; OOB read
0x8c267bc..0x8c267d0  stp  into [sp]
0x8c267f0           bl   0xfffffff008d661e0  ; printf-style log, fmt @ 0x745b000+0xf23
```

No copyout and no `structureOutput` path in this function. A sandboxed app cannot
read the kernel log, so the read side is **not** a usable disclosure channel on
its own.

## 7. Correction to `results/ane_symbolindex_write_localization_2026-11-28.md`

That receipt (§3) states the `symbolIndex`-indexed access is a *storeback*: a
"32-bit kernel write of the index value itself at `[obj+0x20] + symbolIndex*16`".
On the target build that base is used by a **load only**:

```text
0x8c2679c  lsl  x10, x22, #4
0x8c267a4  add  x12, x9, w10, sxtw    ; [obj+0x20] + idx*0x10
0x8c267b4  ldr  w9,  [x12]            ; LOAD — no store to this base exists
```

The only `str w22,[x12]` in the function is at `0x8c26a54`, and its `x12` is
`container + 0x7fc + count*4` (`0x8c26a2c`–`0x8c26a44`), i.e. **count-indexed,
not symbolIndex-indexed**. Therefore there is no caller-chosen-address write from
`symbolIndex`; the address-selection belongs to `count`, and `count` is
kernel-maintained. The prior receipt's "± 2^31/16 bytes in 16-byte granularity"
reach does not hold for this access.

## 8. Reachability and the cleanup gate

Direct callers of `processInputBufferMappingInfo` on `24A446`:

```text
0xfffffff008c24548  in 0xfffffff008c23bd0
0xfffffff008c24730  in 0xfffffff008c23bd0   (second path, same function)
```

Callers of `0x8c23bd0`: `0xfffffff008c23a90` (in `0x8c234c4`) and
`0xfffffff008c26228` (in `0x8c26148`). The second chain reaches the external
method surface: `0x8c26148` ← `0x8cb9318` ← `0x8cbdde4`, which is the body behind
the H1xANELoadBalancer DirectPath table-B selector-5 wrapper `0x8cbcbe4`.

The DirectPath attach path is **not entitlement-gated**. `0x8cbbbac0` calls
`0x8cbb284` unconditionally; `0x8cbb284` sets `+0xd8=1` after creating the
`+0x198` context. The `0x8cbb43b4` entitlement checker writes the
`com.apple.ane.iokit-user-access` result to `out+0x10`, and only the plain path
`0x8cbb828` tests it (deny if unset). The DirectPath caller at `0x8cbbbac0` never
reads it. Type 1/4 opens select meta `0xb8b4478` (DirectPath client), so a uid-501
app that opens `H1xANELoadBalancer` with type 1 or 4 reaches selector 5 without
the ANE entitlement. The remaining gate is whether the program artifact that
supplies `symbolIndex` / the tag tables can itself be installed by uid 501; that
is a program-load question, not an attach-entitlement question.

Even if every reachability link holds, the write cannot return to userspace.
On the success path `0x8c23bd0` calls the pool cleanup `0x8c285b4` with
`x1 = pool`, `w2 = containerCount` (`*nextContainer`) and
`w3 = record.symbolCount`, after both mapping-info calls:

```text
0xfffffff008c285b4  bti   c
0xfffffff008c285dc  cbz   w2, 0xfffffff008c28654
0xfffffff008c28604  ldr   w8, [x23, #0x7f8]      ; count
0xfffffff008c28610  ldr   x0, [x23, x24, lsl #3] ; ptr[i]
0xfffffff008c28618  ldr   x16, [x0]
0xfffffff008c28624  autda x16, x17              ; #0xcda1
0xfffffff008c28628  ldr   x8, [x16, #0x28]!
0xfffffff008c28630  blraa x8, x16
```

At `count = 0x100` the walk reaches `ptr[0xff]`, which is the qword at
`container+0x7f8`: the count store has just left `0x100` there and
`symbolIndex[0]` at `+0x7fc`, so the value is
`(symbolIndex[0] << 32) | 0x100`. That is not a pointer. The walk dereferences
it (`ldr x16,[x0]`) and panics before the pool is freed. `count > 0x100` only
adds more bad entries; the first bad slot is still `0xff`. No path performs the
OOB append and skips the walk.

Therefore the count overflow is a **deterministic kernel panic**, not a usable
write. It matches the advisory class ("unexpected system termination") rather
than a memory-corruption primitive.

uid-501 program-artifact installation remains the one unproven reachability
link, but it no longer changes the primitive verdict: every successful overflow
ends in the cleanup panic.

## 9. Rung

- Static (measured on `24A446`): **WRITE shape present**, but gated by the
  cleanup walk in §8 — every trigger ends in the `blraa` on `ptr[0xff]` before
  the call returns. This is a panic oracle, not a primitive.
- Device (executed): **NONE**. Nothing was submitted to the phone; the helper
  channel is down and the first test would panic by construction.

## 10. Next step

1. Close this lead: do not design a device oracle for the count overflow. Any
   `count >= 0x100` submission panics in cleanup, so the write cannot be used.
2. The only remaining question worth static work is whether a *bounded* read
   channel exists from the symbolIndex-indexed loads; §6 shows the values go to
   the log only, so there is none.
3. Redirect the write hunt to a surface where the corrupting store is not
   followed by an unconditional metadata walk. Re-run the `24A446`→`24B156`
   guard pass with the new engine only on kexts whose fix delta is still
   untriaged (`AppleSEPKeyStore` 23, `IONVMeFamily` 28).

