# `T-M2S-PLANES` — the caller question is resolved: no dispatcher of `setTransformFormat` exists in the fileset [O, static]

Objective part 1 (static). Closes the last *static* clause of `T-M2S-PLANES`.
The bound-defect reading of `0x8d5bc2c` is already CLOSED [O, static] and the
surface-side half of the OPEN clause is already answered (IOSurface's user path
reaches `+0x98 ∈ 1...20`). What remained was **delivery**: who dispatches vtable
slot `+0x140` — i.e. `AppleM2ScalerCSCHalMSR::setTransformFormat`
(`0xfffffff008d5bc2c`) — with a Hal receiver. This pass answers it.

Image: `kernel-24A446.decompressed` (iOS 27.0.1, flat, base
`0xfffffff007004000`; symbols from the `.plus.json` map; 256 fileset kexts).
All offsets below are VAs.

## 1. Question

`setTransformFormat` is a C++ virtual with no direct caller. For an OOB write it
must be **dispatched** — some code must load `[hal_vptr + 0x140]` and branch
indirectly, with the receiver being an `AppleM2ScalerCSCHal*`/`MSR<N>*`. The
delivery premise therefore requires, all three:

1. the function pointer is reachable (it is — via the 25 vtables);
2. a Hal-family **object** can be produced (constructor + vptr install);
3. some **dispatch site** performs `[receiver+0x140] → indirect` with a Hal
   receiver.

If (3) has no instance whose receiver can be a Hal, the OPEN (delivery) branch
fails statically and the residual is empirical only.

## 2. Measurement (1) — the function pointer occurs exactly 25 times

Whole-image, alignment-independent scan for any 8-byte value whose low 32 bits
equal `0x8d5bc2c − base = 0x1d57c2c` (the chained-fixup rebase encoding):

* **25 hits**, all with high-32 `0x8011785e` (one shared fixup auth-key/
  diversity value).
* Every one sits at `vtable for AppleM2ScalerCSCHalMSR<N> + 0x140`.
* A register-tracked `adrp+add` sweep over every kext's `__text` for a
  **code** reference to `0x8d5bc2c` returns **0**.

So the only way to reach the function is `[hal_vptr + 0x140]` where `hal_vptr`
is one of those 25 vtables. (Slot targets: all 25 derived `MSR<N>` vtables share
one target `0x8d5bc2c`; the base `AppleM2ScalerCSCHal` (`0x7e47c60`) `+0x140`
holds a **different** function `0x8d273f0`; `AppleM2ScalerCSCHalControl`
(`0x7e41278`) holds `0xa8b3fa8`, core-kernel.)

## 3. Measurement (2) — only AM2S ever constructs a Hal object

An `adrp+add`-chain register sweep (the constructor's vptr-install idiom is
`adrp; add; add #0x10; pacda; str x16,[obj]`, so chained `add`s must be summed)
for a computed pointer into **any** of the 27 Hal-family vtable address points:

* **132 sites, in exactly one kext** — `com.apple.driver.AppleM2ScalerCSCDriver`
  (AM2S). Example installer `AppleM2ScalerCSCHalMSR::C2Ev` @`0x8d5aa7c`:
  `adrp x16,#0x7e53000; add x16,x16,#0xac8; add x16,x16,#0x10; … str x16,[x0]`.
* **0 sites in any other kext.** No non-AM2S code materialises a Hal vtable
  pointer, so no other kext code can install a Hal vptr or type a Hal object
  from a constant.

A Hal pointer could in principle reach another kext only by being **passed as an
argument**; that is covered by (3) (§5).

## 4. Measurement (3) — the whole-image `[+0x140] → indirect` census

`m2s_global_slot.py` (open-ended register tracking, `ldr xN,[xM,#0x140]` whose
destination reaches an indirect branch never rewriting it) over every fileset
kext: **76 sites / 34 kexts**.

AM2S contributes **6**, and none has a Hal receiver:

| site | owning method | receiver | target reached |
|---|---|---|---|
| `0x8cc6be0` | `ApiodmaRegStream::initWithOptions` | `this` (`mov x20,x0`) | ApiodmaRegStream vptr slot |
| `0x8d169e8` | `AppleM2ScalerCSCHalMSR23::configureStart_gatedContext` | `safeMetaCast([this+0x140], IosaFirmwareControlMSR23)` | IosaFirmwareControlMSR23 |
| `0x8d16b98` | same | same | same |
| `0x8d1e6a8` | `AppleM2ScalerCSCHalMSR23::getClockIndexByWorkload_gatedContext` | static table `0x7e48b18+0x140` (= `MSR20` vtable −0x10) | `0x8d56e0c` = `IosaPolyphaseScalingPipeUnit::prepare+0x37c` — **not** `setTransformFormat` |
| `0x8d223e0` | `BlockDescriptorRegStreamMSR23::resizeNeighborChannel` | `this`, multi-arg | BlockDescriptorRegStream vptr slot |
| `0x8d22830` | `BlockDescriptorRegStreamMSR23::configureNeighborChannel` | `this`, multi-arg | same |

The one AM2S site using the non-immediate form (`add x8,x8,#0xb18; …
ldr x16,[x8,#0x140]; braa` @`0x8d1e6a8`) is the static-table entry above: the
receiver is a **non-Hal** static object (`0x7e48b18`), and the slot target is
`IosaPolyphaseScalingPipeUnit::prepare`, not `setTransformFormat`. A dedicated
`add xR,xvptr,#0x140; ldr xT,[xR]; <indirect>` sweep over AM2S `__text`
(328 186 insns) returns exactly this one site — **1 hit, same non-Hal target** —
so no Hal dispatch hides in the non-immediate form.

## 5. Receiver provenance across all 76 sites

Backward register tracking on each site's load base:

* **Every AM2S site's receiver is the authenticated `this` vptr** — the sequence
  `ldr x16,[x0]; … autda x16,x17; add x8,x16,#0x140; ldr x9,[x16,#0x140]; blraa`.
  None derives from a Hal-typed argument.
* The **70 non-AM2S sites** are ordinary C++ `[this+0x140]` virtual calls in
  unrelated drivers (charger, actuator, USB, HID, HDCP, Skywalk, corecapture,
  USBHub, etc.). Their receivers are `this`/member loads; the only two whose
  base register is not a local `this`/member are
  `com.apple.kernel 0xa3b6668` (a MIG-routine-table region) and
  `com.apple.kec.pthread 0x8161208` (call-return into a pthread policy helper).
  Neither kext references a Hal type or a Hal vtable (§3), so neither can hold
  a Hal pointer.

The complete receiver set that could even *nominalise* `[receiver+0x140]` to
`setTransformFormat` is therefore the 6 AM2S sites, and all six are resolved to
non-Hal objects.

## 6. Conclusion

**No dispatcher of `setTransformFormat` (`0x8d5bc2c`) exists in the fileset.**
The function pointer lives only in the 25 Hal-MSR vtables; those vtables are
materialised only by AM2S constructors; and of the 76 whole-image `[+0x140]`
indirect dispatches, the 6 in AM2S (the only kext that can hold a Hal) all have
non-Hal receivers. The OPEN-branch **delivery** premise — "a caller hands the
method a `[+0x98] > 3` surface" — fails on static evidence.

## 7. Residual caveats (why it is a bounded negative, not a proof of absence)

* **Runtime-loaded non-fileset kexts.** Only the 256 in-image kexts were swept.
  A kext loaded at runtime (e.g. a vendor/development kext) would need a code
  reference to the AM2S export or a Hal type; none is in the fileset.
* **Cross-kext argument passing.** A Hal pointer passed to another kext's
  function with a Hal-typed parameter would let that kext dispatch `+0x140`. Not
  observed: no non-AM2S kext references a Hal vtable or Hal type, and the two
  ambiguous sites are in `com.apple.kernel`/`pthread` with no Hal linkage. Not
  proven impossible by type recovery (no KDK for 24A446).
* **Exotic computed-offset dispatch.** The census matches immediate `#0x140`
  loads; a dispatcher computing `0x140` into a register first is covered for
  AM2S by the dedicated `add #0x140` sweep (1 site, non-Hal) but not swept
  image-wide in that exact form. No such site was seen in the census.

## 8. Consequence for `T-M2S-PLANES`

* **CLOSED (negative) [O, static]:** the delivery premise has no dispatcher in
  the fileset. The bound-clamp reading of `0x8d5bc2c` stands (CLOSED [O, static]
  as a bound-defect fix), and it is now shown to be **not reachable by any
  static caller**.
* **Remaining gap:** empirical only — the device-side confirmation that no
  runtime path (dynamic kext, cross-kext Hal API) delivers a `[+0x98] > 3`
  surface. This is the decisive test as originally framed; it is no longer
  blocked on a static unknown.
* Standing verdict unchanged: `target proof: CLOSED`, kread `NONE`, kwrite
  `NONE`, uid 501.

Artifacts: `docs/GREY_AREAS.md` (`T-M2S-PLANES` entry),
`results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md` §10, `STATUS.md` §361.
Tool: `lab/kc/m2s_global_slot.py` (census JSON `/tmp/m2s_global_A.json`).
