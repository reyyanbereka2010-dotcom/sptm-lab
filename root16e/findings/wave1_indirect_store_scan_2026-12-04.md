/**
 * [INPUT]: flat target kernelcache `lab/kc/23E254/23E254__iPhone17,5/
 *          kernelcache.release.iPhone17,5` (23E254, iPhone17,5 / t8140 /
 *          arm64e); `lab/kext_func_diff.py:_regions` (3173 sections, 297 kexts);
 *          capstone arm64; the uid-501 open census
 *          `findings/data/dev_svcscan_all.txt` (18 app-openable classes); the
 *          prior copy/index sweeps (store_sites, store_taint, ioctl_audit,
 *          handler_scan, bounddelta, constdelta, guard_store_scan) and the
 *          app-open user-client copy audit
 *          `findings/app_openable_uc_copy_audit_2026-12-03.md`.
 * [OUTPUT]: whole-image census of the *indirect-store* shape (`ldr <reg>,
 *           [<base>,#imm]` then `str <val>,[<reg>,...]`) across the 17
 *           app-openable kexts; a 5-tier provenance ranking; a hand-verified
 *           ranked shortlist (address, kext, base provenance, verdict); and the
 *           new engine `lab/kc/indirect_store_scan.py`.
 * [POS]: closes the blind spot named by the copy-length sweeps: stores whose
 *        destination base is a *pointer read out of a structure field*, where
 *        the caller influence would be a pointer, not a length. Complements
 *        the app-open UC copy audit, which checked store *index* provenance
 *        only. Static only; no device command was run.
 */

# Whole-image indirect-store scan — `23E254` (iPhone17,5)

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e. Flat Mach-O, 72 564 736 bytes. Host-only static
disassembly (capstone; `MD.detail=True`). Every VA is a static VA in the flat
kernelcache (KASLR-slide-relative at runtime). No device interaction.

Engine: **`lab/kc/indirect_store_scan.py`** (new this pass).

## 0. Why this pass

The length/index sweeps asked "is a caller LENGTH or INDEX fed to an access?"
and returned clean negatives (`bounddelta`, `constdelta`, `branchdir`,
`regonly`, whole-kext guard/const). The app-open UC copy audit
(`findings/app_openable_uc_copy_audit_2026-12-03.md` §4c) checked register-
*indexed* stores and found that "all observed indexed stores used a `this`-
derived index" — i.e. it judged the **index** register, never whether the store
**base pointer** itself was read out of a struct field.

The remaining blind spot is therefore the **indirect store**:

```
ldr  <reg>, [<base>, #imm]          ; pointer loaded out of a structure field
str  <val>, [<reg>, #off]           ; store THROUGH that pointer
str  <val>, [<reg>, <idx>, lsl #3]  ; ... or through an array of pointers
```

Here the attacker influence, if any, is a **pointer value held in a struct
field**. This pass is the indirect-store analog of the copy-length sweeps.

## 1. Method `[O]`

One linear pass per kext `__text`; provenance reset at each ARM64e prologue
(`pacibsp` / `bti c`). Labels: `SELF` = `x0` at entry (the client object),
`ARGn` = `x1..x7`, `FLD(b, off)` = a value/pointer loaded from `[b, #off]`,
`FIDX(b, i)` = `[b, i]`, `STK` = `sp`/`x29`-derived, `GLOBAL` = `adrp`-derived.
A store whose base register carries a `FLD`/`FIDX` label is an indirect store.
The scan window is N = 24 instructions between the pointer load and the store.

Every store site is grouped by its originating pointer load. Ranking
(`tier`, lower = stronger) is by the ROOT of the loaded pointer's provenance
chain plus a kext-wide "could this field be caller-set?" test:

| tier | meaning |
| --- | --- |
| 0 | base = pointer from the client object (`SELF+off`), and the kext also writes that exact field from the **args struct** (`ARG2`) — the canonical caller-set pointer field. |
| 1 | base = pointer from the client object written from some other argument-derived value. |
| 2 | base = pointer from the client object; no in-kext writer found. |
| 3 | base = pointer read out of the args struct itself (`ARG2+off`). |
| 4 | base = pointer read out of another incoming pointer argument (`ARG1/3..7`). |

17 app-openable kexts were scanned (the 18 open classes map to 17 bundles;
`dev_svcscan_all.txt` OPENABLE list). Full command in §6.

## 2. Census `[O]`

| quantity | value |
| --- | --- |
| kexts scanned | 17 app-openable (whole image: 297) |
| raw indirect-store instructions | 1439 (whole image: 8731) |
| grouped sites (one pointer load → its stores) | **1027** (whole image: 6654) |
| tier split | T0=24, T1=135, T2=699, T3=36, T4=133 (whole image: 319/691/4623/368/653) |
| fields written from the args struct (`ARG2`) | 42 |

Sites per kext:

```
AppleH16ANEInterface 273   IOHIDFamily 224   IOSurface 156   AGXG17P 134
AppleM2ScalerCSCDriver 98  AppleH16CameraInterface 65  AppleSPU 24
AppleEmbeddedTempSensor 12 AppleMobileDispH17P-DCP 10  AppleSEPKeyStore 10
AppleJPEGDriver 8          AppleM68Buttons 6  AppleHapticsSupportLEAP 4
IONVMeFamily 3
```

Reading: the indirect-store shape is **abundant** — it is ordinary kernel
object code (list inserts, queue nodes, arena bump pointers, sub-object field
writes). Abundance is not a primitive; the question is whether any loaded base
pointer is caller-set.

## 3. Ranked shortlist (hand-verified) `[O]`

Each row was disassembled with `indirect_store_scan.py --dump <VA>` and the
base register traced backward to its definition. Verdict column states what
the loaded pointer actually is.

| # | store VA | kext | shape | base provenance | verdict |
| - | -------- | ---- | ----- | --------------- | ------- |
| 1 | `0xfffffff008db7318` | `AppleM2ScalerCSCDriver` | `ldr x9,[x21,#0x10]; str w8,[x9, w27, uxtw #2]` | `SELF+0x10` — buffer allocated 3 instructions earlier by `0x8db710c str x0,[x21,#0x10]`, size `w26 = min(w2>>w3,0x40000000)<<2` | **benign** — buffer and index derive from the same param; the fill loop is bounded by the allocation. Indexed indirect store, bounded by construction. |
| 2 | `0xfffffff0082a6f54` | `AGXG17P` | `ldr x12,[x11,#0x68]; add x13,x12,#0x4c; str x13,[x11,#0x68]; stp …,[x12]` | `x11 = [x20+0x138]`, `x12 = x11+0x68` | **candidate (AGX)** — bump-pointer arena write: cursor `x11->0x68 += 0x4c` with **no end check at this site**; 0x4c bytes are written at the old cursor. A hand read of the enclosing command-buffer builder is warranted (distinct from the closed AGX slot-17 row, `leads.md` #2). |
| 3 | `0xfffffff008a23378` | `AppleH16ANEInterface` | `ldr x8,[x0,#8]; str x2,[x8, w1, uxtw]` | `SELF+0x8` — array base `obj->8` | **accessor, no bound in helper** — generic `arr[w1]=x2`; the helper (8 insns, leaf) imposes no bound. Reachability/size of `w1`/`x2` decided by callers; no caller-set index observed in this pass. |
| 4 | `0xfffffff008a808f8` | `AppleH16ANEInterface` | `ldr x9,[x0,#0x18]; strb w2,[x9,x8]` | `SELF+0x18` | **benign** — guarded: `cmp x8,[x0+0x10]; b.ls` and `cmp [x0+0x20],x8; b.ls` bound the index before the store. |
| 5 | `0xfffffff009efe65c` | `IOSurface` | `ldr x8,[x19,#0x48]; str xzr,[x8]` | `ARG2+0x48` | **object field, kernel-owned** — a NULL/zero store through an object member at `+0x48`; the same `+0x48` destination field recurs in 11 IOSurface sites and in `AppleH16CameraInterface`/`AppleSPU`/`AppleEmbeddedTempSensor`, i.e. it is a structural member, not caller data. |
| 6 | `0xfffffff009ede9a0`, `0xfffffff009f08724` | `IOSurface` | `ldr x9,[x19,#0x20]; str x20,[x9]` (likewise `+0x38`) | `SELF+0x20` / `SELF+0x38` | **benign** — doubly-linked-list insertion: `prev->next = new` where the head pointer is `self->0x20`/`self->0x38`. Base is a kernel list head. |
| 7 | `0xfffffff009cb3d0c` | `IOHIDFamily` | `ldr x9,[x0,#0x10]; str w8,[x9,#0x100]` | `SELF+0x10` | **fixed-offset field write** — a user scalar (`[x1+0x30]`) written to `subobj+0x100`; destination offset is constant, not an index or pointer. |
| 8 | `0xfffffff008a76470` | `AppleH16ANEInterface` | `ldr x8,[x20,#0x58]; … stp q…,[x8]` | `ARG2+0x58` | **benign** — a 0x68-byte struct copy guarded by `cmp w8,#0x68; b.lo` on both `[x20+0x38]` and `[x20+0x60]`. |
| 9 | `0xfffffff008e603b8` | `AppleM68Buttons` | `ldr x20,[x8,#0x70]!` then list walk | `SELF+0x70` | **benign** — list-head load; M68 reachability already closed (`m68_acm_libserialization_closure`). |

**Standing verdict:** the indirect-store shape is present image-wide in the
app-openable kexts, but **no hand-verified site has a caller-set base
pointer**. The loaded bases resolve to kernel-owned object members (list
heads, `+0x48` structural fields, in-function-allocated buffers, callback
slots). The single residual candidate worth a follow-up read is row 2
(`AGXG17P 0x82a6f54`, arena bump write with no local end check), and row 3
(ANe generic `arr[idx]=val` accessor, caller-bounded).

## 4. Cross-check against closed rows `[O]`

Every shortlist VA was grepped against `root16e/findings/` and `results/` — no
match; none of these addresses is a row already reported. The indirect-store
*shape* was not covered by the prior passes:

* `app_openable_uc_copy_audit` §4c checked store **index** provenance, not the
  **base pointer** provenance; its "no args-derived indexed store" finding is
  orthogonal to (and consistent with) this result.
* `store_taint.py` encodes the same nested-taint idea (`arg2 → ins →
  in_field → in_ptr`) but its `indirect_calls.Image` is bound to the 24A446
  image; it was never pointed at 23E254. This pass ports the question to 23E254
  and widens the base from "argument struct" to "any struct field".
* `store_sites`/`ioctl_audit`/`handler_scan` record `str` sites by argument-
  derived **destination register**; they do not follow a pointer loaded from a
  field into a second store. No overlap.
* Closed surfaces remain closed: JPEG sel-5/7 (`leads.md` #18), M2Scaler
  sel-10/11 (#9/#10), AGX slot-17 (#2), M68/ACM (#19) — the sites above are
  different functions/shapes from those rows.

No row of `root16e/leads.md` is reopened; this pass adds a static record only.

## 5. Limits

* The `x0 = SELF` seed is per-function and unconditional. In an internal
  helper whose `x0` is not the user-client object, a `SELF+off` label is an
  over-approximation. This is why tier 0 (field also written from `ARG2` in
  the same kext) is a *heuristic*, not proof: a `+0x20` field written from
  `ARG1` in one function can alias a `+0x20` write from `ARG2` elsewhere. Every
  row above was therefore hand-verified by `--dump`; the 1027-site census is a
  scoping bound, not a claim.
* The window is N = 24 instructions; a pointer loaded and stored far apart (or
  across a call) is not correlated.
* Same-kext only; a value flowing through a callee is not followed (the same
  tail-follow limit stated in the UC copy audit §4).
* The 297-kext whole-image run is the census bound; this report's shortlist is
  the 17 app-openable kexts per the task scope.

## 6. Reproduce

```text
~/pwnenv/bin/python lab/kc/indirect_store_scan.py \
  --json /tmp/iss_23E254.json                 # 17 app-openable kexts
~/pwnenv/bin/python lab/kc/indirect_store_scan.py --all-kexts   # 297 kexts
~/pwnenv/bin/python lab/kc/indirect_store_scan.py --dump 0xfffffff008db7318
```

Output on 23E254 (17 app-openable kexts): `raw hits=1439 sites=1027
(ARG=294 SELF=1145) ARG2_settable_fields=42 tiers={0:24,1:135,2:699,3:36,4:133}`;
`--all-kexts` (297): `sites=6654 tiers={0:319,1:691,2:4623,3:368,4:653}`.

## 7. Rung

This ladder records how much of the indirect-store primitive is established:

* **RUNG 0** — no site of the shape exists.
* **RUNG 1** — the shape is catalogued and ranked; bases resolve to
  kernel-owned object members; **no caller-set base pointer confirmed**.
* **RUNG 2** — a base pointer is statically traced to a user-set field.
* **RUNG 3** — the pointer destination is confirmed on the target.

This pass reaches **RUNG 1**: the blind spot is now measured (1027 sites,
5-tier ranking, hand-verified shortlist), and the strongest residual is
`AGXG17P 0xfffffff0082a6f54`.

