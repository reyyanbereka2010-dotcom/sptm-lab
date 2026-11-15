# Root cause: how the pre-27.2 SPTM page-retype race worked

Reconstructed **from the 27.0.1 → 27.2 patch diff** (Ghidra decompilation of
both shipped images). This is n-day root-cause analysis: it explains the defect
the patch closed. It is **not** an exploit, and — per this lab's own
methodology — it establishes neither of the two real-world primitives that an
end-to-end attack would additionally require (a physical-address / DART-handle
disclosure, and a controllable DMA client). Confidence labels: *observed* =
directly in the decompiled code; *inferred* = deduced from the diff.

## TL;DR

In 27.0.1 the page-retype path published a page's new (protected) type while a
previously-issued DART/GMMU mapping could still be live, because it:

1. gated retype on a **single read-reference count** that did **not** separately
   account for outstanding **IOMMU/DMA** read references; and
2. **issued** the GMMU/DART TLB invalidation at retype time but never
   **verified it had completed**, and serialized the sequence with only a
   simple one-holder flag rather than real mutual exclusion.

The gap between "type changed on the CPU side" and "stale DART/GMMU mapping
actually drained" is the one-shot window. 27.2 closes all three legs.

## Evidence, leg by leg

### Leg 1 — retype eligibility ignored outstanding IOMMU reads *(observed)*

Old FTE retype-eligibility check `FUN_0270dc7b0` (27.0.1):

```c
bVar3 = *(byte *)(fte + 4);                 // page_flags
... 
if ((bVar3 & 3) == 0 && (<flag conditions>) || *(int *)(fte + 8) == 0) {
    ... allowed: clear bits, return ...     // proceeds when read_refcnt(+8)==0
}
... else panic ...
```

It decides purely on `read_refcnt` at `fte+8` (and page flags). There is **no
`fte+5` field and no IOMMU read-reference count** anywhere in the function.

New check `FUN_0270dd084` (27.2) adds exactly that, *before* it mutates FTE
state (`*(fte+4) &= 0xfc`):

```c
uVar4 = *(uint *)(fte + 8);                         // read_refcnt
if ((int)uVar4 < (int)(uint)*(byte *)(fte + 5))     // NEW field +5 = iommu_read_refcnt
    panic("iommu_read_refcnt (0x%hhx) > read_refcnt(0x%x) for FTE %p");
if (uVar4 != *(byte *)(fte + 5))                    // outstanding IOMMU reads?
    uVar1 = *(byte *)(fte + 4);                      // -> stricter handling
```

So pre-patch, a page whose CPU-side `read_refcnt` was satisfied could be
retyped **even though a DMA/IOMMU read reference was still outstanding** — the
counter that would have caught it did not exist. *(This is the core missing
invariant.)*

> **Correction after tracing `sptm_retype()` directly (observed):** the old path
> does *not* skip the drain — old `sptm_retype` (`FUN_0270e8d9c`) issues the TLBI
> and then waits by polling for a fixed status token (`do{…}while(x != 0x102)` /
> `0x103`). What it lacks is a **hardware-confirmed completion check**: there is
> no read of a GMMU TLBI *verification register* to prove the invalidation
> actually retired. New `sptm_retype` (`FUN_0270e96f8`) adds exactly that
> (`uat+0x648` + verification-reg bit → `"Failed to verify TLBI"`) inside a
> timeout-bounded, Dekker-guarded drain-wait, before publishing the new type.
> `"Failed to verify TLBI"`, the `0x648` field and `dekker` occur **0×** in the
> old image. So Leg 2 is "drains but does not *verify* completion," not "no
> drain." Both versions publish the new type only *after* the drain step.

### Leg 2 — "issue TLBI at retype", but never verify completion *(observed → inferred)*

Old UAT init `FUN_0270af4d4` reads device-tree knob **`issue-gmmu-tlbis-at-retype`**
and stores it as the boolean `uat->flag_0x80`. The old flush `FUN_0270abc74`
reads `uat->0x80` only to **bump a per-context counter**, then does:

```c
... invalidate TTBAT entries ...
DataSynchronizationBarrier(0,2,0);          // DSB
SysOp_W(0,8,1,2,(ctx)<<0x30);               // TLBI by ASID  (or FUN_ac080)
DataSynchronizationBarrier(0,3,0);          // DSB
... release guard ...
```

It *issues* the invalidation and relies on DSB ordering. There is **no readback
that the GMMU/DART invalidation actually landed.** 27.2 renames the whole
concept from **issue**-at-retype to **verify**-at-sync: new config
`FUN_0270afb68` parses **`verify-gmmu-tlbis-at-sync`** / `gmmu-tlbi-verification-reg`
/ `gmmu-tlbi-verification-bit`, and the new flush `FUN_0270abc74` adds:

```c
if ((*(byte*)(uat+0x648) & 1) && (verification_reg_bit_for_this_ctx))
    panic("Failed to verify TLBI");          // confirm the invalidation completed
```

*Inference:* the pre-patch path could proceed past the invalidation before the
hardware had actually drained the stale mapping, because nothing checked the
completion bit — only barrier ordering, which does not guarantee the IOMMU/GMMU
side has retired outstanding translations.

### Leg 3 — serialization was a single flag, not mutual exclusion *(observed)*

Old `FUN_0270abc74` guards the critical section with a one-holder flag:

```c
if (*(byte *)(uat + 0x60) != 0) panic(...);        // must be free
*(byte *)(uat + 0x60) = (cpu_token << 1) | 1;      // claim
... critical section ...
if (*(byte *)(uat + 0x60) == ((cpu_token<<1)|1)) *(byte*)(uat+0x60) = 0;  // release
```

New `FUN_0270abc74` replaces this with a two-stage **Dekker** gate+lock with
spin and timeout (`uat_dekker_gate_lock`, `uat_dekkerlock_lock`,
`UAT Dekker … acquisition timed out`). *Inference:* the old single-flag guard
asserts single-entry but does not order two agents racing the same transition
the way the Dekker construction does; combined with Legs 1–2 it widens the
window rather than closing it.

## The window, assembled *(inferred from the above)*

1. A DART/GMMU mapping for a physical page is live (a DMA client can read it).
2. The page is retyped to a protected type. Old `dc7b0` permits this on
   `read_refcnt==0` **without** checking outstanding IOMMU reads (Leg 1).
3. The GMMU/DART TLBI is *issued* (Leg 2) but the code proceeds on DSB ordering
   without confirming the stale entry is gone, under a non-exclusive guard
   (Leg 3).
4. Until the hardware actually drains, the stale DART mapping remains usable →
   a DMA read of the now-"protected" page can still land. One-shot, timing
   dependent.

27.2 removes the window by: refusing the retype while IOMMU reads are
outstanding (Leg 1), **verifying** the invalidation completed before continuing
(Leg 2), and serializing the transition under the Dekker lock (Leg 3).

## What is proven vs assumed

- *Observed:* the three code-level differences above, and that all three new
  guards are live handlers in SPTM's dispatch/descriptor tables
  (see `docs/analysis/FINDINGS_27.0.1_to_27.2.md`).
- *Inferred:* that these differences compose into the retype/drain race as
  described, and the exact happens-before of "publish protected type" vs
  "drain complete" in the top-level retype op (the op that sequences set-type
  then flush was not fully decompiled here).
- *Not established (and out of scope):* any address/handle-disclosure primitive,
  any DMA-client control primitive, a measured hit rate, a device crash, or that
  this maps to one specific CVE. No operational bypass is provided.

### Addresses (sptm_27.2.bin / sptm_27.0.1.bin, base 0xfffffff027004000)
- retype check: new `0xfffffff0270dd084` / old `0xfffffff0270dc7b0`
- UAT flush: `0xfffffff0270abc74` (both; body differs)
- UAT init (DT knobs): old `0xfffffff0270af4d4`
- TLBI-verify config: new `0xfffffff0270afb68`
