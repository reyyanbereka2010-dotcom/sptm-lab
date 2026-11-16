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
* Direct calls only. Indirect (vtable) callees are not entered: where a user
  value is passed as a *virtual-call argument* (the 87–91 argpass rows) the
  callee is a runtime vtable slot that cannot be resolved statically. The
  direct-import case **is** covered (§6); the virtual-dispatch case is not.
* No return-value modelling: a pointer returned by a helper is treated as
  untainted (conservative for this class, but it can hide a helper that returns
  user data to be dereferenced later).
* No path sensitivity and no alias analysis; taint over-approximates across
  branches. Over-approximation can only add hits, and none were added.

## 5. Reproduce

```sh
python3 lab/kc/input_base_deref.py --depth 2 --json /tmp/ibd2.json
python3 lab/kc/input_base_deref.py --depth 3 --json /tmp/ibd3.json
python3 lab/kc/input_base_deref.py --abi trap --depth 2 --json /tmp/ibtrap.json  # §7
python3 lab/test_input_base_deref.py        # 6/6
```

The tool sources `OPENABLE_KEXTS` from `lab/kc/openable_audit.py` by AST parse
(no import side effects), so the root set cannot drift from the audit's
definition of "app-openable".

## 6. Import boundary — residual closed

A `bl` whose direct target lands in a `__auth_stubs` section (not `__text`) is not
entered by the sweep; it is logged as `importarg` when a user value (`L_VAL`)
sits in x0–x7. There are **101 such sites across 24 stub targets**, in 7 kexts.
Each stub is `adrp x17; add x17; ldr x16,[x17]; braa x16,x17`; the GOT word is a
chained **rebase** (`imports_count==0`), so the stub resolves to a real VA with
`target = BASE + (word & 0xFFFFFFFF)`.

Resolving the stubs yields **17 distinct `com.apple.kernel/__text` functions**
(symbol-map names absent; identified by body):

| target | sites | entry arg(s) carrying the user value | shape of callee |
|---|---:|---|---|
| `0xa6fee5c` | 24 | x1,x2,x3,x4 | per-thread setup (`mrs tpidr_el1`), then a large body |
| `0xa24a000` | 21 | x1,x2,x3,x4 | refcount helper: `add x10,x0,#8; casa x8,x9,[x10]` (x0 = object) |
| `0xa99ad70` | 13 | x0,x1 | `IOMemoryDescriptor` factory (virtual ctor via `blraa`) |
| `0xa94d848` | 10 | x1..x5 | `IOServiceCompatibility` virtual thunk (`ldr x16,[x0]` then `blraa`) |
| `0xa8f8968` | 8 | x1,x3 | name/string helper (`ldrb w8,[x0]`, ctor) |
| `0xa9c7aac` | 8 | x1,x3,x4,x5 | `IOUserClient2022` helper; derefs `[x0+0x310]`, `[x19]` |
| `0xa8eb038` | 4 | x0 | `OSNumber` ctor (`ldr x8,[x16,#0x68]!; blraa`) |
| `0xaa84d30` | 2 | x2 | `memmove` shape (`sub x3,x0,x1; cmp x3,x2; ldp/stp` loop) — x2 is the **length** |
| `0xa9228ac` | 2 | x1..x4 | `IOWorkGroup` method (stock frame, `memset` of a local) |
| `0xa8c12ec` | 2 | x1 | `OSDictionary` ctor (`blraa` to `OSDictionary::initWithCapacity`) |
| `0xa8b85e0` | 1 | x2 | `OSObject` ctor |
| `0xa74623c` | 1 | x1 | `mremap`-adjacent wrapper (`bl 0xa2bee44`) |
| `0xa9c6230` | 1 | x1,x2,x3 | `IOUserClient2022` field setter; **derefs `[x0]`** — x0 is the object, not tainted |
| `0xa2c22cc` | 1 | x0 | trap trampoline (`mov w2,#3; b …`) |
| `0xa99ba18` | 1 | x2,x3 | `IOMemoryDescriptor` path; derefs `[x0+0x20]` (x0 = object) |
| `0xa22cd30` | 1 | x0 | timebase/`mrs s3_4_c15_c10_6` arithmetic |
| `0xa92248c` | 1 | x0 | `IOWorkGroup` ctor (`bl 0xa244988`) |

**Method and control.** The sweep's own taint engine was used to enter each
resolved target with the exact argument taint the call site passes
(`L_VAL` on the observed arg regs), depth 2. A positive control guards the
result: entering `0xa9c6230` with `x0=L_VAL` flags its three `[x0]` accesses,
while `x1=L_VAL` flags nothing — so the engine fires on a real deref of a passed
argument.

**Result: 0 derefs at depth 2** — no core import uses the user-passed register as
a memory address. The two user-derived values that reach an address-shaped callee
are benign: `0xaa84d30` (`memmove`) receives the user value as **x2 = length**
(dest/src are the object's own buffers), and `0xa9c6230` receives it as x1/x2/x3
while x0 (the base it dereferences) is the untainted client object.

This closes the named residual: user values handed to the direct-call import
boundary do not become addresses. The remaining unentered surface is
virtual-dispatch (`argpass`) callees, which are vtable slots and cannot be
resolved statically.

**Bound on the virtual-dispatch residual.** The one virtual-dispatch sub-case
that *would* be a primitive is a user-controlled object pointer at a vtable call
(a user-controlled `this` ⇒ `ldr x16,[x0]; ldr x8,[x16,#off]; blraa x8,x16` ⇒
arbitrary function pointer). Of the 87 `argpass` rows, **0 have `x0` (the
`this` slot) user-tainted** — the tainted registers are x1–x6 only (48×x1, 37×x2,
18×x3, 8×x4, 1×x5, 1×x6), i.e. buffer pointers/lengths passed to a virtual
method. So the arbitrary-control-flow sub-case is empty; what remains unproven at
that boundary is only whether a virtual method dereferences its buffer argument,
which is the same shape the direct-call case (§3) already found clean.

No device test is implied; this class is fully static.

## 7. Trap-map ABI — a second taint source, swept separately

Sections 1–6 modelled every root with the **method ABI**: the
`IOExternalMethodDispatch` handler receives `(target, reference,
IOExternalMethodArguments *args)` in x0/x1/x2, so user data enters through
`args` and the taint sources are x2→struct loads.

The 6 `getTargetAndTrapForIndex` maps are a *different* entry point.
`IOConnectTrapN(connect, index, p1..pN)` calls `func(target, p1..pN)`:
**x0 = the kernel target object (untainted)** and **x1..x6 = the user's raw
`uintptr_t` scalars** — passed by value, not as a struct. Rooting those handlers
with the method ABI would taint the wrong registers (nothing: no `args` struct
exists), so they were re-swept with **`{x1..x6: L_VAL}`, x0 untainted**.

Disassembly confirms the ABI: `IOAudio2DeviceUserClient` handlers
(`0x98d0028`/`0x98d0104`) are `mov x24,x1 … mov x19,x6`; `IOGPUDeviceUserClient`
traps consume x1..x6; `IOStreamUserClient` (`0x9c3a92c`/`0x9c3a960`) and
`IOSurfaceRootUserClient` (`0x9c60b44`…) are `braa`/`b` trampolines into the real
bodies.

| metric (trap ABI, depth 2; `--abi trap`) | count |
|---|---:|
| trap maps | 6 |
| handler slots / distinct handler roots | 58 / 32 |
| **user scalar (x1..x6) used as an address / call target** | **0** |
| user scalar passed to a direct import (`importarg`) | 28 sites / 13 stub targets |
| user scalar passed as a virtual-call argument (`argpass`) | 7 |

**Result: 0 flags.** No trap handler dereferences a user scalar as an address
[O, static].

**Import boundary (trap side).** The 28 `importarg` sites resolve through the
chained-fixup GOT to **13 distinct stubs → 11 distinct core
`com.apple.kernel/__text` functions**, including the copy primitives themselves:
`copyin` (`0xa3acec0`), `copyout` (`0xa3ada3c`), plus `0xa24a000` (refcount
helper), `0xa923120`, `0xa9c7aac`, `0xa9c7a4c`, `0xaa6b974`, `0xa94d848`,
`0xa6fee5c`, `0xa74623c`, `0xa22cd30`. Entering each with the union of the call
sites' argument taint (depth 2) yields **0 derefs**. Two rows pass a user scalar
in x0 (the first argument): one lands on `copyin` (`0xa3acec0`, where x0 is the
user source address — its contract, not a deref) and one on the `0xa22cd30`
timebase routine (arithmetic, no memory access). The positive control
(`0xa9c6230` with `x0=L_VAL` flags its three `[x0]` accesses) fires in the same
harness.

**Virtual-dispatch bound (trap side).** Of the 7 `argpass` rows, **0 have `x0`
(the `this` slot) user-tainted** — tainted registers are x1–x6 only
(5×x1, 3×x2, 3×x4, 3×x5, 3×x6, 2×x3). The arbitrary-control-flow sub-case is
therefore empty here too.

**Bounded-array class (trap side).** The trap sweep's 2 `idxbase` rows are the
same IOSurface indexed-object accessor (base `[obj+0x108]`, count `[obj+0x110]`):
`ldr x16,[x17]` at `0x9c65a24` (callee `0x9c6599c`) and `str xzr,[x8]` at
`0x9c61ca8`. Both are **bound-checked and PAC-authenticated** — `cmp wIndex,
wCount; b.ls/b.hi` rejects out-of-range indices, `subs … ; b.lo` plus the
`movk #0xc8a2` pointer-range guard reject overflowed addresses, and the loaded
pointer is `autda`-authenticated. Same conclusion as the method-side `idxbase`
rows (§3): the object+index class is bounded on both ABIs.

**Verdict.** The T-INPUT-BASE negative now covers **both** entry ABIs: the
method maps (446 roots, §1–3+§6) and the trap maps (32 roots). Across both, no
user-supplied value is used as a kernel address, an import argument that is
dereferenced, or a virtual-call target. No device test is implied.
