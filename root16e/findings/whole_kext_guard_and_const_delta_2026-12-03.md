<!--
[INPUT]: depends on the 23E254/23F77 iPhone17,5 fileset kernelcaches, on
         lab/kc/constdelta.py (bound-immediate diff), on lab/kc/bounddelta_sweep.py
         run over the full 297-kext fileset, and on the KDK-27 name chain.
[OUTPUT]: the whole-kext-set guard delta and the whole-set bound-constant delta
          for 23E254->23F77; classifies every small-delta store-guard row; and
          localizes the one genuine logic delta, the FLEH exception-vector stack
          redzone gate, as hardening rather than an address-selectable primitive.
[POS]: extension of results/app_openable_bound_delta_sweep_2026-12-01.md from the
       app-openable subset to the whole fileset, plus the changed-constant pass
       its §9 named as a blind spot. Evidence for root16e/leads.md rows 3 and 9.
       Static localization only; claims no primitive.
-->

# Whole-kext guard + bound-constant delta, 23E254→23F77 (2026-12-03)

Target: iPhone 16e `iPhone17,5`, `t8140`, iOS `26.4.1`, `23E254`.
Comparison: iOS 26.5 `23F77__iPhone17,5` (same device model, same XNU branch
`12377`). Static only. Standing verdict unchanged: `kread backend: NONE`,
`kwrite backend: NONE`.

## 0. Why this pass

`results/app_openable_bound_delta_sweep_2026-12-01.md` swept 22 **app-openable**
kexts and, in §9, named two blind spots: (a) it could not see a bound *tightened
in place*, because `kernel_func_align`/`kext_semdiff` fold every `#imm`→`#N`;
and (b) it covered only the app-openable subset, so an app-reachable fix living
in a non-openable kext or the core kernel was out of scope. `CVE-2026-28972` is
an app OOB **write** fixed at `23F77`; it must be one of those two shapes.

This pass closes both gaps:

1. `lab/kc/constdelta.py` (new) — aligns functions by the `loose` sequence and,
   for pairs whose loose sequence is **unchanged**, diffs the immediate operands
   of the bound-carrying instructions (`cmp/cmn/ccmp/tst/subs/adds/ands/bics`).
   A changed bound that added no instruction is now visible.
2. `lab/kc/bounddelta_sweep.py` run over all **297** kexts of the fileset (not
   just the app-openable subset), then filtered to store-bearing guard runs.

## 1. Bound-constant delta — no security-relevant result `[O]`

`--all` over 297 kexts, `23E254`→`23F77`: **27** functions have an unchanged
loose sequence but changed bound immediates. All 27 are benign:

| kext | n | change | reading |
|---|---|---|---|
| `com.apple.driver.ApplePMGR` | 5 | `cmp #0x5f` → `#0x60` | power-domain map count 95→96 (new domain) |
| `com.apple.driver.ApplePearlSEPDriver` | 1 | `cmp #0x56` → `#0x57` | Pearl SEP channel/state count |
| `com.apple.kernel` | 2 | `cmp #0xb` → `#0xc` | small count increment |
| `com.apple.kernel` | 19 | `adds/subs #0x5d0` → `#0x5d8` | a struct grew by 8 bytes (fixed member offset) |

No tightened input bound. Script: `lab/kc/constdelta.py <old> <new> --all`.

## 2. Whole-kext guard delta — 55 store-guard rows, all recompile or non-reachable `[O]`

1594 `kept` rows across the 297 kexts; filtering to rows whose new inserted run
contains a **store** *and* a compare+branch (a "guard before a store") leaves
**55** rows. Nearly all sit inside large `replace` runs (`deletes` 30–380) and
are recompile diff artifacts, not targeted guards.

Rows with a **small, self-contained** delta:

| kext | target VA | Δins | del | reading |
|---|---|---|---|---|
| `com.apple.kernel` | `0xfffffff00a65c134` | +14 | 0 | **FLEH vector redzone gate** (§3) — hardening |
| `com.apple.kernel` | `0xfffffff00a65c1bc` | +14 | 0 | same, FIQ twin (§3) |
| `com.apple.driver.ApplePearlSEPDriver` | `0xfffffff00902d88c` | +6 | 0 | `cmp w8,#2` + `strb` state byte; Face-ID SEP path, not app-openable |
| `com.apple.iokit.IOAccessoryManager` | `0xfffffff009aa4994` | +17 | 0 | `autda`/`blraa` vtable dispatch + `cmp w8,#2` result gate; accessory-event path |
| `com.apple.filesystems.hfs.kext` | `0xfffffff00999c6f8` | +6 | 6 | `cmp w10,w9,uxth ; b.ls` bound; HFS not mountable from an app on iOS |
| `com.apple.driver.IODARTFamily` | `0xfffffff009bad338` | +4 | 3 | `cmp w8,#1 ; b.ne` state gate; DART not app-openable |

None of these is an app-reachable, caller-length→copy OOB write. The
`IOAccessoryManager` row is the only app-adjacent one and its new code is a
**dispatch type-check** (return value `& 2 == 2`) gating a state store, not a
size bound.

## 3. The one genuine logic delta — FLEH exception-vector redzone gate `[O]`

`23F77` prepends a stack sanity gate to the `_el1_sp0_irq_vector_long`
(`0xa664134`) and `_el1_sp0_fiq_vector_long` (`0xa6641f4`) prefixed by the
`_fleh_check_map_redzone` call. `23E254` lacks the gate.

**23E254** (`0xfffffff00a65c134`):
```
stp  x0, x1, [sp, #-0x10]!
mrs  x0, currentel ; cmp x0,#8 ; b.ne 0xa65c150
mrs  x0, hcr_el2   ; tbnz w0,#0x1b, 0xa65c150 ; b _guest_irq
0xa65c150:
ldp  x0, x1, [sp], #0x10
msr  spsel, #0                 ; use SP_EL0
sub  sp, sp, #0x350            ; carve the exception frame on SP_EL0
...
mov  x0, sp ; mrs x1, tpidr_el1 ; ldr x0,[x1,#0x1a8] ; ... ; mov sp, <per-cpu>-derived
```

**23F77** (`0xfffffff00a664134`) inserts between `ldp` and `msr spsel,#0`:
```
stp  x0, x1, [sp, #-0x10]!
mrs  x0, sp_el0
sub  x1, x0, #0xe10
eor  x0, x0, x1
tst  x0, #-0x4000              ; sp_el0 and sp_el0-0xe10 share bits [63:14]?
b.eq 0xa664188                ; yes -> proceed normally
mrs  x0, tpidr_el1 ; ldr w0,[x0,#0x1b8] ; cbnz w0, 0xa664184
adr  x0, 0xa664184 ; pacia x0, sp ; b _fleh_check_map_redzone
0xa664184: bti j              ; (also the normal continuation)
```

Semantics: before using `SP_EL0` as the exception-frame base, verify it has at
least `0xe10` bytes of headroom above a 16 KiB boundary; if not, and a per-CPU
flag permits, route through `_fleh_check_map_redzone` (FLEH full-save handler,
`0xfffffff00a664f98`). FLEH itself is **pre-existing** in `23E254` — the chain
names `_fleh_irq/_fleh_fiq/_fleh_fiq_generic/_fleh_serror/_fleh_synchronous`
on the target. Only the vector wiring and `_fleh_check_map_redzone` are new in
`23F77` (absent from the `23E254` chain). Related new symbols: 
`_sop_try_map_redzone_page`, `_sop_unmap_redzone_page`.

**Classification: kernel stack redzone / overflow hardening in the exception
entry.** It is a reliability guard (detect a bad `SP_EL0` and hand it to FLEH
instead of faulting mid-entry). It becomes security-relevant only if a prior bug
lets `SP_EL0` reach a bad value; by itself it is not an address-selectable
read/write, and triggering the pre-fix path needs an interrupt in the SPSel=0
window (not app-controllable). **Not a primitive.**

## 4. Verdict `[O]`

- Bound-constant pass: **no** tightened input bound anywhere in the fileset.
- Whole-kext guard pass: the only targeted, logic-shaped kernel change is the
  FLEH vector gate, classified as hardening.
- No app-reachable new "bound before a store" exists beyond the rows already
  recorded (AGX, M2Scaler, JPEG, M68-closed, IOSurface, IOHID).
- `CVE-2026-28972` stays **unpinned**; neither the in-place-bound shape nor the
  non-openable-kext shape produces a candidate.

## 5. Reproduce

```text
python3 lab/kc/constdelta.py \
  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5 --all
python3 lab/kc/bounddelta_sweep.py \
  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5 \
  $(cat /tmp/kexts_all.txt) --json /tmp/bdguard_23F77.json
```

## 6. Limits

- The guard filter keys on store+compare in the inserted run; a guard whose
  store is in an out-of-line callee is not caught by this shape.
- The const pass only sees immediates in `cmp/cmn/ccmp/tst/subs/adds/ands/bics`;
  a bound carried in `mov`/`movz` or in a data-table constant is not caught.
- No device operation was performed.

