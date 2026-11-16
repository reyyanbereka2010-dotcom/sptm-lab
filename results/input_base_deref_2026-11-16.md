# App-reachable handler sweep — user data used as a kernel address (T-INPUT-BASE)

Host-only static analysis. No device run; no primitive claim. Standing gate
unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

**Verdict up front.** Across **446 app-reachable user-client handler roots**
(every selector of the 36 openable `IOExternalMethodDispatch` tables + every
handler of the 14 C++ selector maps), a forward taint sweep found **0 sites
where a value read out of the method-arguments structure is used directly as a
kernel address or as an indirect-call target**. This closes a class that the
prior audits did not test as a class: the bound hunts (G11/T-ACCEL, G13–G16)
asked whether an indexed/copied access stays in bounds; the IOSurface
selector-17 provenance pass asked the same of one handler. None asked whether a
handler dereferences *user data itself* as a pointer.

This is a **negative**, not a primitive. It extends the "app-openable surface is
clean" result to the arbitrary-dereference shape.

| metric (depth 2 / depth 3) | count |
|---|---:|
| handler roots | 446 |
| functions entered (incl. direct callees) | ~800 / ~840 |
| **user data used as an address / call target** | **0 / 0** |
| object base + user index (bounded-array class) | 9 / 13 |
| store through an args-struct pointer (structure buffer) | 153 / 159 |
| user data passed as a virtual-call argument | 87 / 91 |

## 1. Tool and method

`lab/kc/input_base_deref.py` (unit test: `lab/test_input_base_deref.py`, 6/6).

* **Roots.** `results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json`
  filtered to `openable_audit.OPENABLE_KEXTS` (the 21-kext openable set) supplies
  every selector `fn` of the 36 openable tables / 436 selectors; the 14 maps in
  `results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json` supply the
  selector-map handlers. Deduped → **446** handler roots. (`openable_audit_0x18.json`
  alone is insufficient: it stores only the 10 rows *with findings*, so the root
  set would be 9 classic handlers — a trap this pass initially fell into and
  corrected.)
* **ABI.** `IOExternalMethodDispatch` hands the handler
  `(OSObject *target, void *reference, IOExternalMethodArguments *args)` —
  x0/x1/x2. Verified against real handlers (e.g. AppleSPU `0x9279214`
  loads `args->structureInput` at `[x2+0x58]`).
* **Taint.** Forward register taint over the handler body, following direct
  `bl`/`b` into in-kext callees to depth 2 (and 3), when a tainted register is
  passed:
  * `L_ARGS` — the args pointer (x2 at entry, `mov`-propagated);
  * `L_PTR` — a 64-bit pointer field loaded from the args struct
    (`scalarInput`/`structureInput`/`structureOutput`);
  * `L_VAL` — a value read from an `L_PTR` buffer, **or** a 32-bit scalar field
    (`scalarInputCount`, `structureInputSize`, …). Both are user-controlled.
  * `L_OFF` — an untainted object base plus a user-derived index
    (`add Rd,Rbase,Ridx`), i.e. the bounded-array class, tracked separately.
* **Flag.** A load, store, or indirect call whose address/target register is
  `L_VAL`. `L_OFF` is informational (bounded indexed access), never a strong
  hit.
* **Alias/call rules.** `wN`/`xN` share one taint slot; a `bl`/`blr` clobbers
  x0–x18 (AAPCS64 caller-saved), so a returned pointer is never treated as
  user-controlled.

## 2. Detection controls (why the negative is meaningful)

`lab/test_input_base_deref.py` pins each rule on hand-encoded AArch64:

| control | expected | result |
|---|---|---|
| `ldr w8,[x2,#0x38]` (scalar) → `ldr w9,[x8]` | strong flag | PASS |
| `ldr x8,[x2,#0x58]` → `ldr x9,[x8]` → `ldr x10,[x9]` | strong flag | PASS |
| `ldr x8,[x2,#0x58]` → `ldr x9,[x8]` (read user buf only) | clean | PASS |
| `add x10,obj,idx` → `ldr x11,[x10]` | idxbase, not strong | PASS |
| w8 destination / x8 base alias | tracked | PASS |
| user value in x8 across `bl` | no stale flag | PASS |

A real-kernel control also holds: the known AppleSPU `structureInput` store
`0x9279284 stp q0,q1,[x8]` is reported as a weak (structure-buffer) store, so
`L_PTR` detection is live on the actual image.

## 3. The only user-dependent address formations — all bounded

The 9 (depth 2) / 13 (depth 3) `L_OFF` sites are **object base + user index**,
and each has a dominating capacity check before the access. Depth-2 sites:

| # | site | kext | access | bound evidence |
|---|---|---|---|---|
| 1 | `0x99fbff4` | IOHIDFamily | `ldr w27,[x8]` | `add w9,w22,#4; cmp w9,w21; b.hi` (w21 = length) |
| 2 | `0x9c65a24` | IOSurface | `ldr x16,[x17]` | `lsl w11,w10,#3; add w11,w11,#8; cmp w11,w9; b.hi` |
| 3 | `0x9c51170` | IOSurface | `ldr x0,[x24]` | `add w11,w10,#0x10; cmp w11,w9; b.hi` (w9 = 0x60) |
| 4 | `0x9c51178` | IOSurface | `ldr x1,[x24,#8]` | same |
| 5 | `0x9c51184` | IOSurface | `stp xzr,xzr,[x24]` | same |
| 6 | `0x9c51194` | IOSurface | `str x0,[x24]` | same |
| 7 | `0x9c5119c` | IOSurface | `str x22,[x24,#8]` | same |
| 8 | `0x9c512b8` | IOSurface | `ldp x1,x2,[x8]` | same loop shape, array `obj+0x1b0..+0x210` |
| 9 | `0x9c61ca8` | IOSurface | `str xzr,[x8]` | `lsl w10,w10,#3; add w11,w10,#8; cmp w11,w9; b.hi` |

Rows 3–7 are one loop (`fn 0x9c510dc`); the index (`w21`) is bounded to
`(0x210−0x1b0)/16 = 6` entries. These are the same closed indexed-store class
as `results/wsA_idxstore_triage_2026-11-16.md` / G11, not an arbitrary address:
the address is `object + k·index`, never `index` itself.

The 153 weak stores write through `args->structureInput`/`structureOutput`
pointers (kernel buffers), which is normal; whether the *size* is enforced is
G13–G16, already closed bounded. The 87 argpass sites pass a user buffer
pointer/length to a virtual method — normal I/O, and the call target is always
a vtable slot, never a user value.

## 4. Limitations (what this does not prove)

* Depth 2 and 3 only; deeper direct chains are not entered. The depth-3 result
  is identical (0), so this is not hiding a hit in the first three levels.
* Direct calls only. Out-of-kext imports and unresolved indirect callees are
  not entered (import arguments are not analysed). A user value handed to an
  import that dereferences it would be outside this sweep.
* No return-value modelling: a pointer returned by a helper is treated as
  untainted (conservative for this class, but it can hide a helper that returns
  user data to be dereferenced later).
* No path sensitivity and no alias analysis; taint over-approximates across
  branches. Over-approximation can only add hits, and none were added.

## 5. Reproduce

```sh
python3 lab/kc/input_base_deref.py --depth 2 --json /tmp/ibd2.json
python3 lab/kc/input_base_deref.py --depth 3 --json /tmp/ibd3.json
python3 lab/test_input_base_deref.py        # 6/6
```

The tool sources `OPENABLE_KEXTS` from `lab/kc/openable_audit.py` by AST parse
(no import side effects), so the root set cannot drift from the audit's
definition of "app-openable".

**Residual / next.** The one un-entered surface is import callees: a systematic
audit of user values passed to out-of-kext imports (resolving `__auth_stubs`
names via the 42,123-name map) would extend this result to the import boundary.
No device test is implied; this class is fully static.
