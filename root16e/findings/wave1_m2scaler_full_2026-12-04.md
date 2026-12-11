/**
 * [INPUT]: flat targets `kernelcache.release.iPhone17,5` build 23E254
 *          (target), 23F77 (iOS 26.5), 24A446 (27.0.1); `lab/kc/kext_func_diff.py`
 *          `_regions`; `lab/kc/kext_semdiff.py`; `lab/kc/check_gap_scan.py`;
 *          `lab/kc/bounddelta_show.py`; capstone arm64; prior
 *          `findings/m2scaler_selector10_bound_recheck.md`,
 *          `findings/m2scaler_selector11_bounded_read.md`,
 *          `findings/m2scaler_schedulingpriority_closure_2026-12-03.md`,
 *          `findings/wave1_agx_extmethod_2026-12-04.md` (legacy-table layout).
 * [OUTPUT]: the complete 12-selector external-method surface of
 *           `AppleM2ScalerCSCDriver` / `IOSurfaceAcceleratorClient` on 23E254:
 *           table VA/stride, per-selector structure-in/out size and method kind,
 *           every direct store to client / provider / global, the provenance of
 *           every caller-supplied pointer and length, and the 23E254->23F77 and
 *           23E254->24A446 guard/bound deltas restricted to this surface.
 * [POS]: host-only wave-1 enumeration for `leads.md` row (M2Scaler). Anchors on
 *        the legacy `IOExternalMethod` 0x30-stride table family. Extends the
 *        selector-10/-11 write-ups from single selectors to all 12. Does NOT
 *        redo the known selector-10 fixed-destination finding. No device
 *        interaction; adds a scoping record, not a primitive.
 */

# M2Scaler full selector audit + guard deltas — `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1),
iPhone17,5 / t8140 / arm64e (SHA-256
`d9af6bcbbd3e00675f36899b7d92ebf87561bc32ebb38c1522279caa99a730a8`).
Comparison builds: `23F77` (26.5), `24A446` (27.0.1). Host-only static
disassembly. Every address is a full 64-bit static VA in the flat kernelcache
(KASLR-slide-relative at runtime). Facts observed in a named build are **[O]**;
inferences are **[H]**.

Reproduce (scripts saved under `findings/data/`):
```
D=root16e/findings/data
python3 $D/m2scaler_seltable.py <kernelcache>          # table + per-entry fields
python3 $D/m2scaler_handcmp.py <A.kc> <B.kc>           # per-handler exact diff
python3 $D/m2scaler_dis.py  <kernelcache> 0x<va> [n]   # raw disasm from a VA
python3 lab/kc/check_gap_scan.py <A.kc> <B.kc> com.apple.driver.AppleM2ScalerCSCDriver --min-gain 1
python3 lab/kc/bounddelta_show.py <A.kc> <B.kc> com.apple.driver.AppleM2ScalerCSCDriver 0x<va>
```
Saved outputs: `findings/data/m2scaler_seltable_23E254_23F77_24A446.txt`,
`findings/data/m2scaler_handcmp_23E254_to_23F77.txt`,
`findings/data/m2scaler_handcmp_23E254_to_24A446.txt`,
`findings/data/m2scaler_checkgap_23E254_to_23F77.txt`.

---

## 1. Dispatch table and lookup `[O]`

`getTargetAndMethodForIndex` on 23E254 is `0xfffffff008daf06c`:

```
0x8daf06c  cmp  w2, #0xb                 ; selector range 0..0xb (12)
0x8daf070  b.hi 0x8daf0a0                ; out of range -> return 0
0x8daf074  mov  w8, #0x30
0x8daf078  adrp x9, 0xfffffff007f0d000
0x8daf07c  add  x9, x9, #0xe98           ; base = 0xfffffff007f0de98
0x8daf080  umull x8, w2, w8              ; index * 0x30
0x8daf084  str  x0, [x1]                 ; out->target = self (the client)
0x8daf08c  add  x0, x9, w8, sxtw         ; 32-bit overflow check (csel)
0x8daf09c  ret
```

- Table VA **`0xfffffff007f0de98`** (`AppleM2ScalerCSCDriver/__const`), stride
  **`0x30`**, entries `0..0xb`. Return value = address of the **entry** (not
  entry+8).
- There is **no** in-kext `bl/b` to `0x8daf06c`: it is called virtually by the
  kernelcore `IOUserClient::externalMethod` path **[O]** (no in-kext consumer).

Each 0x30 entry, measured byte-by-byte, is the legacy `IOExternalMethod` shape
already established for AGXG17P (`findings/wave1_agx_extmethod_2026-12-04.md`);
fields at `+0x10`, `+0x1c`, `+0x24`, `+0x2c` are zero:

| off  | field | measured |
|------|-------|----------|
| 0x00 | object/reserved | `0x0` for all 12 |
| 0x08 | handler VA | decoded from chained fixup (`target = 0xfffffff007004000 + (word & 0xffffffff)`) |
| 0x18 | flags/kind | `3` struct-in methods, `2` the struct-out method (sel11), `0` the no-buffer methods |
| 0x20 | structureInputSize | verified by each handler's own `cmp x2,#size` |
| 0x28 | structureOutputSize / scalar-out count | verified by sel11 (`0x288`) |

## 2. Handler ABI `[O]`

Consistent with every handler's own guards: **x0 = client/self**, **x1 =
structureInput buffer**, **x2 = structureInputSize** for the kind-3
(struct-in) methods. sel11 (kind 2) is passed **x2 = pointer to the
structureOutputSize** (`ldr x8,[x2]; cmp x8,#0x288`). The handlers take **no
scalar-in arguments** and read no `IOExternalMethodArguments` struct: all
inputs arrive through x1/x2, so the framework check values in §1 are the only
sizes validated before the handler runs.

## 3. Per-selector census (23E254) `[O]`

`in`/`out` are the table-declared sizes at `+0x20`/`+0x28`. Handler VAs are the
decoded `+0x08` fields.

| sel | handler | flags | in | out | caller inputs consumed | writes |
|----:|---------|:-----:|---:|---:|------------------------|--------|
| 0 | `0x8db01b0` | 3 | 0xffffffff | 0 | none | none; returns `0xe00002c7` |
| 1 | `0x8dafaa8` | 3 | 0x1b0 | 0 | `[x1]`, `[x1+8]`, `[x1+0x10]`, `[x1+0x18]` | `ldaddal w10,[x0+0xdc]` (client refcount++); forwards `[x1+8..0x18]` as args to `0x8e3eadc` |
| 2 | `0x8db01c0` | 0 | 0 | 0 | none | none; `0xe00002c7` |
| 3 | `0x8db01d0` | 0 | 0 | 0 | none | none; `0xe00002c7` |
| 4 | `0x8daff54`→`0x8dafbcc` | 3 | 0x20 | 0 | `[x1+0]..[x1+0x18]` incl. pointer `[x1+0x18]` | kernel buffer from `0xad80a70`; wrapped caller buffer; provider/accelerator object fields via vtables |
| 5 | `0x8dafef8` | 0 | 0 | 1 | none | `str w0,[x19]` = 4 B to the scalar-out storage (value = provider vtable `+0x548`) |
| 6 | `0x8db015c`→`0x8de25f0` | 3 | 0xfa8 | 0 | `[x1]` (count), `[x1+0xfa4]` | fills the caller `structureInput` buffer (4 blocks) via provider vtable `[+0xb0]` |
| 7 | `0x8daffb4` | 3 | 8 | 0 | `[x1]` (address) | descriptor over `[x1]`; new object via `0x8de8060` |
| 8 | `0x8db0254` | 3 | 8 | 0 | `[x1]` (address) | descriptor over `[x1]`; new object via `0x8de8114` |
| 9 | `0x8db0330` | 3 | 0x10 | 0 | `[x1]`, `[x1+8]` (addresses) | two descriptors (`0x1b0`,`0x18`); objects via `0x8de8618` |
| 10 | `0x8db04f8` | 3 | 0x18 | 0 | `[x1]` (value), `[x1+8..0x18]` (16 B) | `str w8,[x0+0x158]`; `str q0,[x0+0x160]` (fixed client offsets) |
| 11 | `0x8db0560` | 2 | 0 | 0x288 | none | `memmove(caller structureOutput, provider-data, 0x288)` |

Method-kind observation: every "3" entry is invoked with a struct-in buffer and
its handler re-checks the size (sel1 `0x1b0`, sel6 `0xfa8`, sel9 `0x10`, sel10
`0x18`). The "2" entry (sel11) checks the output size through the x2 pointer.
sel2/sel3/sel0 are unimplemented (`0xe00002c7`).

## 4. Provenance of caller-supplied pointers `[O]`

Four selectors take a **caller pointer** out of `structureInput`:

- sel4: `ldr x1,[x20,#0x18]` (`0x8dafd38`), then `bl 0x8daf218`.
- sel7: `ldr x0,[x1]` (`0x8dafffc`).
- sel8: `ldr x0,[x1]` (`0x8db029c`).
- sel9: `ldr x0,[x1]` and `ldr x0,[x1,#8]` (`0x8db0360`, `0x8db037c`).

Each pointer is handed to `0xfffffff00adf8af0` (23F77 `0xfffffff00ae02f48`,
24A446 `0xfffffff009192d38`) together with **(address, length, options, task)**.
`0xadf8af0` selects a class object from a PAC-protected global and calls the
`+0x68`/`+0x78` vtable slots — the `IOMemoryDescriptor` "address range + task"
factory shape (`IOMemoryDescriptor::gMetaClass` is `0xfffffff00adbf0d0` in the
24A446 symbol table) **[H]**. The 4th argument is a **task** taken from the
client object: `ldr x3,[self+0x128]` (24A446 `self+0x130`); the client free path
(`0x8daf0a8`) clears `self+0x128` and `self+0x130` on termination **[O]**. A
task-scoped address resolution means the value is a **user VA in that task**, not
a kernel VA **[H]** (field origin is the base `IOSurfaceAcceleratorClient`,
assigned outside this kext; see §8).

Lengths bound to those descriptors are **not** caller-selected:

- sel7 length = `[self+0x140]` (24A446 `+0x148`), a client field.
- sel8 = `(config_count + {0x40|0x200}) * 0x7c + 0x20`, `config_count` from a
  driver global (`0xfffffff00b3b4c10+0x48`).
- sel9 fixed `0x1b0` and `0x18`.
- sel4's length `2*(w24*w25 + w22*w23)` uses caller fields `[x1+4]`,`[x1+8]`,
  `[x1+0x10]`,`[x1+0x14]` only **after** four equality checks against
  provider-derived geometry (`cmp w8,w2x; b.ne error` at `0x8dafcf0`–`0x8dafd18`);
  a mismatch aborts. So the caller cannot pick the length.

## 5. Writes inventory `[O]`

- **Client object:** sel1 `[x0+0xdc]` (atomic ++); sel10 `w8→[x0+0x158]` and
  16 B `[x0+0x160]` (source = `structureInput`).
- **Caller buffer:** sel5 4 B to the scalar-out slot; sel6 fills the 0xfa8-byte
  `structureInput` buffer; sel11 copies `0x288` B into `structureOutput`.
- **Kernel-owned allocations:** sel4 (buffer via `0xad80a70`), sel7/sel8/sel9
  (objects via `0x8de8060`/`0x8de8114`/`0x8de8618`).
- **Globals:** no handler stores to any `__data`/global VA. sel8 only *reads*
  the config global.

No handler performs `str <val>,[<reg-derived-from-x1>]`; every store destination
is a fixed client offset, a freshly allocated kernel object, or the caller's own
`structureOutput`/scalar-out storage.

## 6. Guard / bound deltas on the dispatch surface

### 23E254 → 23F77 `[O]`

Whole-kext `check_gap_scan` reports exactly **two** functions gaining ≥1 `cmp`
and ≥1 conditional branch:

| old | new | Δins | Δcmp | Δbr | surface |
|-----|-----|-----:|-----:|----:|---------|
| `0x8de1560` | `0x8de58d0` | +20 | +2 | +2 | not a dispatch handler (§7) |
| `0x8db04f8` | `0x8db4824` | +13 | +1 | +2 | **sel10** |

**sel10 (the only guarded store/copy on the surface).** 23E254:

```
ldr  w8, [x1]            ; w8 = *(u32*)structureInput   (caller-influenced)
str  w8, [x0, #0x158]    ; store caller value -> client+0x158
ldur q0, [x1, #8]        ; 16 B from structureInput+8
str  q0, [x0, #0x160]    ; store caller bytes -> client+0x160
```

23F77 inserts before the stores:

```
cmp  w8, #4
b.lo <error path>        ; 0x8db489c
```

This is a **guard on a caller-influenced value immediately before a store and a
16-byte copy**, and it is the CVE-2026-43655 shape already tracked
(`findings/m2scaler_selector10_bound_recheck.md`,
`findings/m2scaler_schedulingpriority_closure_2026-12-03.md`). It survives into
24A446 with the same shape and the destination moved to `client+0x168`.

No other handler's instruction stream changes semantically: the remaining
`DIFF` rows are relocation-only (`bl` target VAs that moved between builds) or
the uniform struct-field shift (see §7).

### 23E254 → 24A446 `[O]`

The kext is recompiled/refactored (`__text 0xf41dc → 0x1407e8`, `+0x4c60c`;
8549 → 10262 functions; 3337 paired / 1971 removed / 3684 added). Across the
**whole** kext 171 functions gain ≥1 `cmp`+conditional branch, but the entire
gain on the 12-selector surface is still just sel10 plus one **behavioral
rewrite of sel11**:

**sel11.** 23E254 rejects any output size other than `0x288` and copies the
fixed constant:

```
ldr  x8, [x2]                 ; *structureOutputSize
cmp  x8, #0x288
b.ne <error>                  ; else kIOReturnBadArgument
...
mov  x0, x20                  ; caller structureOutput
ldr  x1, <provider data>
mov  x2, #0x288               ; FIXED copy length
bl   memmove
```

24A446 replaces the fixed check with a dynamic, clamped copy:

```
ldr  x22, [x2]                ; *structureOutputSize (caller-influenced)
cmp  x22, #0x299
b.lo skip_ext
sub  x1, x22, #0x298
add  x0, x20, #0x298
bl   0x9193388                ; clear/fill the tail beyond 0x298
...
cmp  x22, #0x298
mov  w8, #0x298
csel x21, x22, x8, lo         ; x21 = min(size, 0x298)
bl   0x9193468                ; copy x21 bytes
str  x21, [x19]               ; write back actual size
```

So the changed 24A446 instruction **adds a clamp (`min(size, 0x298)`) around a
`memmove` whose length is caller-influenced**. On 23E254 the length was the
compile-time constant `0x288`, so no caller length influenced the copy. This is
a hardening of the *new* dynamic-size feature, not a fix that reverses a 23E254
bug (23E254 had no caller-length path here).

### Structural relocation, not a semantic change `[O]`

Every other handler diff between 23E254 and both successors is the **uniform +8
client-struct offset shift** introduced by the 27.x rebase, e.g. sel5/sel6/sel7
`[x0+0x154]→[x0+0x15c]`, `[self+0xf8]→[self+0x100]`, `[self+0x128]→[self+0x130]`,
`[self+0x140]→[self+0x148]`, `[self+0x150]→[self+0x158]`, `[self+0x158]→
[self+0x160]`. After masking immediates and relocations, handlers sel0–sel9 are
**instruction-for-instruction identical** across all three builds; only sel10
(new guard) and sel11 (new clamp) differ.

## 7. The other 23E254→23F77 cmp-gain function `0x8de1560` `[O]`

The delta inserts a walk over `[x22+0x598]` entries whose index load uses the
recurring 32-bit-overflow idiom (`lsl; cmp x8, w8, sxtw; csel`). It is not a
dispatch handler, receives no `structureInput`, and its new `cmp` is a
*bounds-of-array* idiom (the same `csel` overflow guard already present ~40×
across the kext), not a caller-size bound.

## 8. Verdict

- **Destination address:** no selector stores to a caller-selected address.
  Stores go to fixed client offsets (sel10 +0x158/+0x160), freshly allocated
  kernel objects (sel4/7/8/9), the caller's own output storage (sel5/11), or a
  client refcount (sel1).
- **Copy length:** no selector takes an unconstrained copy length from
  `structureInput`. sel11 = fixed `0x288` (23E254–23F77) / `min(size,0x298)`
  (24A446); sel4's length is equality-pinned to provider geometry; sel7/8/9 use
  client/global-derived lengths; sel6's count is bounded `<= 0x3e8` at the
  handler (`0x8db0178`).
- **Caller-supplied addresses** (sel4 `[x1+0x18]`; sel7 `[x1]`; sel8 `[x1]`;
  sel9 `[x1]`,`[x1+8]`) reach `IOMemoryDescriptor` address-range factories with a
  per-client **task** argument, i.e. they are resolved as user VAs in the
  client's task, not as kernel addresses **[H]**; the client frees that task
  reference on close. This is the standing "kread backend NONE / kwrite backend
  NONE" result for M2Scaler, now demonstrated for all 12 selectors rather than
  the individual rows.
- **The only guard that protects a caller-influenced value** is the 23F77/24A446
  sel10 `cmp w8,#4; b.lo` in front of `str w8,[x0,#0x158]` +
  `str q0,[x0,#0x160]`.

Surface verdict: static negative — no caller-selectable destination or copy
length, no new primitive. This is a complete enumeration of the 12 selectors and
their guard deltas (RUNG 1 as a scoping record; below CRASH for any primitive).

## 9. Blockers / limits

- The kernelcore `IOUserClient::externalMethod` is not exported in the
  `kernel-24A446.decompressed.symbols.json` (12 771 exported symbols; only
  `IOUserClient::gMetaClass`/ctor present), so the dispatch consumer was not
  disassembled directly. The per-entry field mapping in §1 is derived
  **empirically** from the handler self-checks and the AGXG17P legacy-layout
  precedent, not from XNU headers; §2's ABI statement carries that caveat.
- The `0xadf8af0` factory's exact symbol (`withAddress` vs `withAddressRange`)
  is **[H]**: the class global it dereferences is zero-filled in the file image
  and populated by chained fixups, which were not decoded. The `task` argument's
  4th position and the client-side free of `self+0x128`/`+0x130` are the evidence
  for task-scoped (user) addresses.
- The 24A446 kext refactor breaks positional semdiff pairing (many functions
  report `REMOVED`), so the 24A446 statement is scoped to the 12 selectors and
  their decoded bodies, not a whole-kext instruction delta.
- Host-only: nothing was flashed, rebooted, or sent to the device.

