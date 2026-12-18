<!--
[INPUT]: the host-only kernelcache tools in lab/kc/ and the images they read
         (the T8110 `kernel-24A446.decompressed`, the T8140 24A446 and 23E254
         `kernelcache.release.iPhone17,5`); LC_FUNCTION_STARTS via funcstarts.py.
[OUTPUT]: the recorded defect, the fixed attribution helper, the before/after
          attribution for the known case and two T8140 instances, the migrated
          and unmigrated tool lists, the smoke commands with their raw output,
          and one next step.
[POS]: the change receipt for lab/kc/funcattr.py. Host-only: no device was
       contacted. Every claim is labelled [O] observed or [I] inferred.
-->
# Tooling: exact function attribution (funcattr) — 2026-12-11

Host-only. No target contact. Claims are `[O]` (observed on the named image) or
`[I]` (inferred).

## 1. The defect

Several `lab/kc` tools bounded "the function containing VA X" with a backward
scan for a prologue *word*: the nearest preceding `bti c` (opcode
`0xd503245f`), and/or `pacibsp` (`0xd503237f`). Two failure classes follow `[O]`:

1. **`bti c` is not only a prologue.** It is also an in-body branch-target
   landing pad, so the nearest preceding `bti c` is frequently *inside* the
   current function, not at its entry.
2. **A `pacibsp`-only function has no `bti c` at its entry.** A scan for
   `bti c` alone walks past the true entry to the previous `bti c` function, and
   logic in one function is then analysed against another function's bytes.

The authoritative source is `LC_FUNCTION_STARTS`, decoded per kext by
`lab/kc/funcstarts.py` (`[O]` validated against
`lab/kc/kernel-24A446.decompressed.symbols.json`: 864/1021 named symbols land
exactly).

## 2. The fix — `lab/kc/funcattr.py`

`[O]` New helper. `FuncAttr(data=None, image=None)` accepts the bytes a tool
already holds (`data=`) so no second read and no path binding is needed; it
exposes `starts_for(kext)`, `kext_for_va(va)` and
`fn_containing(va) -> FnHit(entry_va, kext, size)` with `.certain`/`.source`/
`.reason`. `FnHit` subclasses `tuple`, so `entry, kext, size = h` still works.
A VA the decoder cannot place is reported `certain=False`; the old backward scan
is offered only when a caller opts in (`allow_scan=True`) and is always marked
uncertain. The module owns no analysis — it only answers "which function".

## 3. Before / after attribution

### 3.1 The known case (proves the fix)

Image `lab/kc/kernel-24A446.decompressed` — `[O]` its `kcimage.py` identity is
**T8110 / iPhone14,6 (n_kexts=256, marker com.apple.driver.AppleH11ANEInterface)**,
*not* the T8140/iPhone17,5 build the file name "24A446" implies. This is the file
the STATUS copyin audit actually used.

```text
$ ~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a7377ac 2
0xfffffff00a7377ac  bl       #0xfffffff00a3acec0      ; copyin
0xfffffff00a7377b0  cbz      w0, #0xfffffff00a7376f0

$ ~/pwnenv/bin/python lab/kc/funcattr.py --image lab/kc/kernel-24A446.decompressed 0xfffffff00a7377ac
va            : 0xfffffff00a7377ac
kext          : com.apple.kernel
function      : 0xfffffff00a73718c  size 0xe2c  offset +0x620
source        : function-starts  certain=True
legacy scan   : 0xfffffff00a735778   <-- DIFFERS from the exact entry
```

`[O]` `0xfffffff00a73718c` is a `pacibsp` start; `0xfffffff00a735778` is the
previous `bti c` (a different function). The old heuristic blamed the copyin on
`0xfffffff00a735778`. Fixed attribution: **`0xfffffff00a73718c`**.

### 3.2 Error class reproduced on T8140

On the T8140 images (where the *numeric* VA `0xfffffff00a7377ac` is a different
kext) the two classes reproduce `[O]`:

```text
# T8140 24A446 — pacibsp-only start, bti-only legacy scan walks past it
0xfffffff00ab61d00  pacibsp                 (com.apple.kernel; exact entry, size 0x410)
  legacy scan -> 0xfffffff00ab61940  (the previous `bti c`)   [O  DIVERGES]

# T8140 24A446 — in-body `bti c` landing pad
fn entry 0xfffffff00ab62664
0xfffffff00ab62664  bti c     <- function entry
0xfffffff00ab62668  bti c     <- in-body landing pad
va 0xfffffff00ab62670 -> exact 0xfffffff00ab62664 ; legacy 0xfffffff00ab62668  [O  DIVERGES]

# T8140 23E254
0xfffffff00a7377ac -> exact 0xfffffff00a737714 size 0x204 ; legacy 0xfffffff00a736a1c [O]
```

## 4. Tools migrated

Each migrated tool keeps its own `Image`/`data` and passes it to `FuncAttr(data=…)`;
each keeps a marked `pacibsp`/`bti c` fallback for the case the decoder cannot
place a VA (never guessing when the starts exist). Its `[INPUT]`/`[POS]` header
was updated.

| tool | change | pre → post output |
|---|---|---|
| `store_taint.py` | provenance reset at exact entries, not `pacibsp` | `A(kernel field)=5` → **4**; `B(input bytes)=1`; documented B site `0xfffffff008967cb4` preserved `[O]` |
| `double_fetch.py` | function entries from exact starts (fallback `pacibsp`); re-seed kept at a prologue OR in-body `bti c` | 460 copyin sites / 286 functions unchanged; the FIELD group at `0xa6ff6a8`/`0xa6ff6c0` now attributed to entry **`0xfffffff00a6ff670`** (LC entry) `[O]` |
| `indirect_store_scan.py` | reset at exact starts, not every `pacibsp`/`bti c` word | raw 1439→**1445**, sites 1027→**1030**; tiers `{0:24,1:135,2:699,3:36,4:133}` → `{0:24,1:135,2:702,3:36,4:133}`; **all +3 in tier 2, strong tiers 0/1 unchanged** `[O]` |
| `input_base_deref.py` | `starts_of` from exact starts; `bti c` word scan is a marked fallback | runs; **no observable change** (its root inputs are absent in this checkout, so it reports `handler roots: 0`) `[O]` |
| `uc23_copyscan.py` | `func_extent` from exact `fn_bounds`, not the next `pacibsp` word | extent corrections, e.g. `0xfffffff008280000` old `0x48` → **`0x24`**; `0xfffffff008281304` old `0xe0` → **`0x74`** (old over-ran into the next `bti c`-framed function) `[O]` |
| `pb_uaf_sweep.py` | `func_bounds` from exact starts, not the nearest `pacibsp` | findings stable: 1038 classified, **LIVE 9 unchanged**; 5 sites `INVALIDATED`→`NO_PTR_SRC` `[O]` |
| `free_site_census.py` | inherits the above via its `exec` of the `pb_uaf_sweep` prefix | findings stable: 331 sites, **LIVE 16 unchanged**, same VAs; entry VAs corrected −4; 3 sites `INVALIDATED`→`NO_PTR_SRC` `[O]` |

Why `store_taint` A 5 → 4 is a correction, not a lost positive `[O]`: the removed
site `0xfffffff0089eda7c` (`str s0, [x1, x9, lsl #2]`) lies in the `bti c`-framed
function `0xfffffff0089ed9c8`, which contains **no `pacibsp`**. The old reset
fired at the mid-function `pacibsp` `0xfffffff0089ed80c` (not an LC entry; it is
inside function `0xfffffff0089ed808`), so provenance leaked across the true
boundary and the store was mislabeled `A_field_kernel`. The exact-start reset
fires at `0xfffffff0089ed9c8` and the false positive disappears; B is unchanged.

### Not migrated (with reason)

- `taint_index_scan.py` — `[O]` already splits on `funcstarts.decode`
  (LC_FUNCTION_STARTS) and uses `(bti, pacibsp)` only as a fallback. Already
  correct; no change needed.
- `selmap_census.py` — `[O]` not an offender: its `bti`/`pacibsp` mentions are an
  instruction-skip list inside a dataflow-form invalidator (`decode_idiom`,
  `dispatcher_bound`), not function bounding. It never attributes a site to a
  function by prologue scan.

## 5. Smoke battery

```text
$ ~/pwnenv/bin/python lab/kc/va_disasm.py lab/kc/kernel-24A446.decompressed 0xfffffff00a7377ac 2
0xfffffff00a7377ac  bl       #0xfffffff00a3acec0
0xfffffff00a7377b0  cbz      w0, #0xfffffff00a7376f0

$ ~/pwnenv/bin/python lab/kc/funcattr.py --image lab/kc/kernel-24A446.decompressed 0xfffffff00a7377ac
function      : 0xfffffff00a73718c  size 0xe2c  offset +0x620
source        : function-starts  certain=True
legacy scan   : 0xfffffff00a735778   <-- DIFFERS from the exact entry
```

`funcattr` unit battery `[O]`:

```text
starts_for(com.apple.kernel) : 21692 starts, first 0xfffffff00ab60000
fn_containing(first start)   : entry 0xfffffff00ab60000 size 0x1000 certain=True src=function-starts
tuple unpack                 : (0xfffffff00ab60000, 'com.apple.kernel', 0x1000)
starts_for(nonexistent)      : None                 # "unknown", never "empty"
fn_containing(0x0)           : entry=None certain=False src=unresolved  # never guesses
fn_containing(0x0, allow_scan=True): entry=None certain=False src=unresolved
mid-pad va 0xab62670         : exact 0xab62664  legacy 0xab62668  differs=True
```

Re-run of a migrated tool, diffed against its pre-change output `[O]`:
`indirect_store_scan.py` raw hits **1439 → 1445**, sites **1027 → 1030**, all
added rows in tier 2 (SELF, no in-kext writer) with the strong tiers 0/1
unchanged; `store_taint.py` **A=5 → 4** with the B site preserved. Both changes
are conservative: a mid-function `bti c` no longer clears provenance (a few more
tier-2 indirect stores are seen), while a mislabeled `A` site whose provenance
had leaked across a boundary is removed. Neither tool gains or loses a
strong-tier finding.

`pb_uaf_sweep` / `free_site_census` (heavy; run on the T8140 24A446 image):

```text
PB_PRE  classified sites 1038
        discipline {'NO_PTR_SRC': 962, 'INVALIDATED': 42, 'LIVE': 9, 'BASE_FREED(destructor)': 19, 'DESTRUCTOR_PROLOGUE': 6}
PB_POST classified sites 1038
        discipline {'NO_PTR_SRC': 967, 'INVALIDATED': 37, 'LIVE': 9, 'BASE_FREED(destructor)': 19, 'DESTRUCTOR_PROLOGUE': 6}
FSC_PRE census typed-free sites (13 kexts) 331
        {'NO_PTR_SRC': 225, 'INVALIDATED': 61, 'LIVE': 16, 'BASE_FREED(destructor)': 21, 'DESTRUCTOR_PROLOGUE': 8}
FSC_POST census typed-free sites (13 kexts) 331
        {'NO_PTR_SRC': 228, 'INVALIDATED': 58, 'LIVE': 16, 'BASE_FREED(destructor)': 21, 'DESTRUCTOR_PROLOGUE': 8}
```

`[O]` Both migrated heavy tools re-run to completion with exit code 0 and byte-
identical output on a second run (deterministic). In both the **finding sets are
identical**: `LIVE` stays 9 / 16,
`BASE_FREED` 19 / 21, `DESTRUCTOR_PROLOGUE` 6 / 8, same site VAs. The change is:
5 (`pb`) / 3 (`free_site_census`) sites moved from `INVALIDATED` to `NO_PTR_SRC`
(the alias window changed with the exact bounds, so the reaching-def search no
longer finds a source for them — a weaker, not stronger, classification), and in
`free_site_census` each LIVE row's reported entry VA moved 4 bytes earlier to the
true LC start (e.g. `0xfffffff008c624b0` → `0xfffffff008c624ac`). No finding was
added or removed by the migration.

## 6. `lab/krw_build.sh` stale-build guard

`[O]` The script extracts pinned commit `cacdf228` (`git archive`), overlays
`JBApp/KRWRepeat.swift`, and patches `JBApp/SSHServer.swift`; it compiles neither
`cacdf228` alone nor the working tree. Any other edit to `JBApp/` was therefore
built as the OLD code with no error.

Fix: after the overlays are applied (so `$SRC` holds exactly the bytes that will
be compiled), the script diffs `$SRC` against the workspace and prints every
`DRIFT` (workspace differs from what is built) and `IGNORED` (workspace file not
in the build) entry, then **exits 3** unless `KRW_ALLOW_WORKSPACE_DRIFT=1`. The
emulated dry run `[O]` reports the real drift (`JBApp/SSHServer.swift`,
`DecmpfsSweep.swift`, `IpcRace1.swift`, `JBAppApp.swift`, `KFuzz.c`,
`PayloadExecutor.swift`, `SPBYHelper-Bridging-Header.h`, `SPBYHelper.entitlements`,
`project.yml`; plus `IGNORED` for `JitProbe.swift`, `SandboxProbes.swift`,
`apfsrep.h`) and correctly does **not** flag the overlaid `KRWRepeat.swift`.
`bash -n lab/krw_build.sh` passes `[O]`.

The overlay-the-whole-tree alternative was not taken: this script's contract is a
byte-reproducible hunt harness from a named commit; the separate tree builder is
`lab/sbx_build.sh` (per the 2026-12-11 root `CLAUDE.md` update).

## 7. Next concrete step

Add `lab/kc/funcattr.py` to the `lab/kc/CLAUDE.md` member map (the L2 map update
was off-limits this session under the no-`CLAUDE.md`-edit constraint).

