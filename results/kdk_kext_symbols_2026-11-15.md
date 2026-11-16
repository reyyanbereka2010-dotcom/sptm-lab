# 24A446 symbol table from the macOS KDK — kext functions and virtual methods

**Verdict up front.** The 24A446 map grew **12,771 → 42,123** names (+29,352,
+230%) by transferring names from the macOS Kernel Debug Kit *Extension* kexts
to the iOS fileset kexts. Two techniques: per-function mnemonic-multiset
transfer (+25,065) and per-method C++ vtable alignment (+4,287). The M2Scaler
target that `results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md` §5 left
"unresolved without a KDK" is now named:

> `0xfffffff008d5bc2c` = `AppleM2ScalerCSCHalMSR::setTransformFormat(DestinationOrSource, M2ScalerCSCRequest*) const`

**Negative.** The macOS **core** kernel in this KDK is x86_64 where it carries
symbols, and arm64e where it does not — there is no arm64e macOS core kernel with
function symbols. So `kalloc_type`/`kheap_alloc` still cannot be resolved on the
arm64e iOS core, and G5's named decisive test ("a KDK-supplied symbol table")
is **unbuildable as written** (§6).

Images: iOS A-side = `lab/kc/kernel-24A446.decompressed` (27.0.1, base
`0xfffffff007004000`). KDK = `Kernel_Debug_Kit_27.0.1_build_26A434`
(`kdk_270`), macOS kernels + `System/Library/Extensions`.

---

## 1. Why the kexts pair exactly, and the core does not

The iOS kernelcache is a fileset; its `LC_FILESET_ENTRY` names are kernel
identifiers such as `com.apple.driver.AppleM2ScalerCSCDriver`. Each macOS KDK
Extension bundle carries a `CFBundleIdentifier`, and for the shared drivers it
is **character-for-character the iOS fileset name** (measured: `AppleM2ScalerCSC`
→ `com.apple.driver.AppleM2ScalerCSCDriver`; `IOSurface` → `com.apple.iokit.
IOSurface`; `AppleJPEGDriver` → `com.apple.driver.AppleJPEGDriver`). Pairing is
therefore exact — no heuristic.

Measured this session `[O]`:

| | count |
|---|---|
| iOS fileset kexts | **256** |
| macOS KDK `.kext` bundles | 708 |
| bundles with a `CFBundleIdentifier` | 704 |
| **exact identifier matches with iOS fileset entries** | **179** |

The KDK's macOS *core* kernel is a different story (§6): the symbol-rich builds
are x86_64, so the core cannot be paired by code shape.

---

## 2. Method A — per-function mnemonic transfer (`lab/kc/kdk_kext_names.py`)

Same source compiled by the same toolchain yields the same instruction-*mnemonic*
multiset, so `kernel_func_match.mnem_key` (blake2b over the sorted
`mnemonic=count` string) transfers a name whenever it is unique on the macOS
side. For each paired kext:

1. thin the macOS universal binary to its arm64e slice;
2. key every macOS `nm` text symbol over `[addr, next_addr)` and keep keys with a
   **single** candidate name (ambiguity is dropped, never guessed);
3. enumerate the iOS kext's functions with the exact `LC_FUNCTION_STARTS` decoder
   (`funcstarts.decode`), key each, and take the macOS name on an exact key hit;
4. `--merge` an existing map so nothing is ever overwritten.

Coverage `[O]`: **125,864** iOS kext functions scanned, **25,065** named
(19.9%) across all 179 paired kexts → map **37,836**. Zero regressions against
the original 12,771 entries.

The KDK Extensions directory is auto-resolved (env `KDK_EXT_DIR` → the repo's
`lab/tmp_work/kdk_270/.../Extensions` → the sibling `sptm-resources` copy),
because one of the two checkouts may hold binaries without `Info.plist`.

## 3. Method B — per-method vtable alignment (`lab/kc/kdk_kext_vtables.py`)

Mnemonic transfer cannot name a large function whose body the macOS build
compiled differently (the A/B struct-layout churn is enough). Those methods are
still reachable: they sit in a C++ vtable whose **slot index is stable** across
the two builds. For each class present on both sides:

1. demangle the macOS `__ZTV<N><Class>` symbols (`c++filt`) to `vtable for
   <Class>` and index the iOS map's own `vtable for <Class>` entries;
2. resolve the macOS slot targets (`dyld_info -fixups` for the thin slice, then
   `nm` for the address) and the iOS slots (chained-fixup rebase:
   `target = base + (word & 0xFFFFFFFF)`);
3. find the single byte shift that maximises agreement between the iOS
   slot-target names obtained by Method A and the macOS slot names;
4. accept a shift only at `--min-agree` (default 5) agreements, then name every
   still-unnamed iOS slot target with the macOS name it lines up with.

A slot is used **only if its decoded target lands inside the kext's own
`__text`**. Without that guard, pure-virtual markers and bind/index encodings
decode into bogus targets (observed: `0xfffffff0070040xx…`); the guard removed
71 such entries for M2Scaler alone.

Coverage `[O]`: **4,287** method names, over **50/179** kexts that have a vtable
class shared with the macOS twin → map **42,123**. Zero regressions against the
mnemonic map.

| kext | new methods |
|---|---|
| `com.apple.driver.AppleM2ScalerCSCDriver` | 2,194 |
| `com.apple.driver.ApplePPMCPMS` | 309 |
| `com.apple.driver.AppleJPEGDriver` | 200 |
| `com.apple.driver.AppleH11ANEInterface` | 122 |
| `com.apple.iokit.IOAVFamily` | 114 |

---

## 4. The M2Scaler result: `0x8d5bc2c` named

The 25 `__const` references to `0x8d5bc2c` found in
`results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md` §5 are each at **exactly
`+0x140` (slot 40)** of a distinct `vtable for AppleM2ScalerCSCHalMSR<N>`, and
`0x8d5bc2c` is inside M2Scaler `__text` (`0x8cad710..0x8dedef8`). Method B
resolves them:

* The iOS and macOS MSR vtable layouts differ by a constant **+0xD0** shift
  (iOS offset + 0xD0 = macOS offset), derived independently for five classes
  from the Method-A anchor names, with agreement
  **MSR21 24 / MSR9 25 / MSR10j 26 / MSR23 37 / MSR30 40** slots.
* iOS slot `+0x140` maps to macOS slot `+0x210` =
  `__ZNK22AppleM2ScalerCSCHalMSR18setTransformFormatE19DestinationOrSourceP18M2ScalerCSCRequest`.

Demangled: **`AppleM2ScalerCSCHalMSR::setTransformFormat(DestinationOrSource,
M2ScalerCSCRequest*) const`**, shared by all 25 MSR vtables. The clamp store
sites from the earlier doc (`0x8d602dc` / `0x8d602e4`, the `array1[i]`/`array2[i]`
writes off `obj+0x298`/`obj+0x2a4`) are inside this function (verified: the
owning `LC_FUNCTION_STARTS` entry of both sites is `0x8d5bc2c`).

This closes the *symbolic* half of that doc's §5 "cheaper prerequisite" — the
method is now named and its vtable family identified. The doc's **OPEN branch
(exploitability of `count > 3`)** is untouched; `T-M2S-PLANES` is unchanged and
now has its symbolication prerequisite satisfied.

Method B also names the surrounding API surface useful to that test, e.g.
`AppleM2ScalerCSCHalMSR24::setPlanePhysicalAddress` /
`getPlanePhysicalAddress`, `AppleM2ScalerCSCHal::validateAndAdjustTransformFormat`,
`AppleM2ScalerCSCHal::prepareClientForTransform`.

---

## 5. Map composition

| group | entries |
|---|---|
| C++ mangled (`__Z…`) | 23,209 |
| plain / original core + ObjC + trap names | 12,508 |
| `vtable for …` | 5,940 |
| compiler stubs (`_OUTLINED_FUNCTION_*`, `__GLOBAL__*`, `__chkstk…`) | 466 |

**Caveat — compiler stubs and key collisions.** 466 names (1.1%) are
compiler-generated (`_OUTLINED_FUNCTION_0` etc.) that legitimately repeat on the
macOS side; a name is only taken when its key had one macOS candidate, but many
*near-identical iOS stubs* can share that key and all receive the same name. The
name is correct but uninformative for those, and any use of a
`_OUTLINED_FUNCTION_*` / `__chkstk*` name as an identity anchor should be
avoided. Distinct names in the map: 39,385.

---

## 6. The core-kernel negative (G5, and the G8/G9 prerequisite)

`core_symbol_names.py` (mnemonic transfer macOS core → iOS `com.apple.kernel`)
was run against both symbol-rich macOS cores. It matched **0** functions:

```
macOS kernel            : mac funcs 27100, named keys 12923, ios unique keys 13626, matched 0
macOS kernel.development: mac funcs 29089, named keys 21455, ios unique keys 13626, matched 0
```

The cause is not the method (which works for kexts) but the input:

| KDK core kernel | arch | `t`/`T` symbols |
|---|---|---|
| `kernel` | **x86_64** | 19,187 |
| `kernel.development` | **x86_64** | 29,197 |
| `kernel.dSYM/…/DWARF/kernel` | **x86_64** | 27,208 |
| `kernel.release.t8142` | arm64e | **0** |
| `kernel.development.t8142` | arm64e | **0** (73,992 symbols, all data `s/S/b/d/D`) |
| `kernel.development.t8112` | arm64e | **0** |

A spot check of the header confirms it: `kernel` is `Mach-O 64-bit executable
x86_64` (cputype `0x1000007`); disassembling its "functions" as arm64 yields
garbage prologues (`str z21,[x2,#0x4a,mul vl]`). Intersecting raw keys gives 3
of ~15,050.

**Consequence.** The KDK supplies an arm64e core kernel with **no function
symbols**; the symbol-rich macOS kernels are x86_64 and share no code shape with
arm64e. `kalloc_type_impl` / `kheap_alloc` therefore cannot be named on the
arm64e iOS kernel by transfer. G5's OPEN branch ("a KDK symbol table resolves
`kalloc_type`/`kheap_alloc`") is **refuted** [O]; its decisive test must be
re-scoped (e.g. identify the allocator structurally via its
`kalloc_type_view`/`zarray` metadata). G8/G9's "GOT-helper symbolication"
prerequisite is now cheap *for kext code* (Method B names kext targets), but the
two specific `__auth_got` slots cited in
`results/g9_dart_retype_inference_recheck_2026-11-15.md` (`0x…7f40580` /
`0x…7f40588`) are **not** in `AppleT8110DART.__auth_got` on 24A446 — that range
is `0x7f2ef20..0x7f2f0b0`, and the cited offsets fall in
`com.apple.driver.AppleTriStar.__const` — so those addresses are 27.2-KC values
and G9 must re-derive them per build. No G9 promotion is claimed here.

---

## 7. Artifacts

| path | what |
|---|---|
| `sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.ext.json` | 37,836 names (original + mnemonic kext transfer) |
| `sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.plus.json` | **42,123 names** (ext + vtable methods) — use this one |
| `sptm-resources/lab/kc/kernel-24A446.vtable_methods.json` | the 4,287 vtable-derived method names only |
| `sptm-resources/lab/kc/kernel-24A446.kext_transfer_stats.json` | per-kext mnemonic counts (179 rows) |
| `sptm-resources/lab/kc/kernel-24A446.vtable_stats.json` | per-kext vtable counts (179 rows) |
| `lab/kc/kdk_kext_names.py` | Method A tool (`--merge`/`--out`/`--json-stats`/`--kext`/`--limit`/`--min-insns`) |
| `lab/kc/kdk_kext_vtables.py` | Method B tool (`--sym`/`--out-funcs`/`--min-agree`/`--range`) |

Both tools run from the repo tree (`python3 lab/kc/kdk_kext_names.py --ios
lab/kc/kernel-24A446.decompressed …`); both resolve the KDK Extensions dir and
require the sibling `sptm-resources` KDK for the binaries.

## 8. Standing verdict

Unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501. This
builds a host-side symbol resource and names one static finding; it is not a
primitive on the lab device.
