# What gets closer to kern rw — ranked moves (2026-11-15)

**Ask:** "what will get us closer to kern rw".
**Standing gate (unchanged):** `target proof: CLOSED`, `kread backend: NONE`,
`kwrite backend: NONE`, uid 501.
**Method:** this session did one piece of new host work (below) and consolidated
the rest from in-repo receipts. No device run; no device claim.

---

## Bottom line

Nothing already in the inventory gets closer by more reading — every write- or
read-shaped lead is either patched, unreachable, or non-convergent. "Closer"
therefore means exactly three things, in order of leverage:

1. **Re-run the app-openable method-table census + write audit on the corrected
   0x18 stride.** *New evidence this session: the negative that closed the IOKit
   surface was computed with a decoder now known to be wrong.* Host-only.
2. **`T-M2S-PLANES`** — the only confirmed post-window *real bound fix* that is
   live (unfixed) on the target build. One cheap device test + one artifact
   (a 24A446 KDK) for the reachability half.
3. **A 24A446 symbol table** (KDK or reconstructed) — the single structural
   blocker; unblocks #2, G5, and G8/G9 at once.

---

## 1. The IOKit census ran on the wrong stride — [O]

`IOExternalMethodDispatch` is 24 bytes (stride **0x18**), not 32/40. The G10
session corrected `lab/kc/method_table.py` and validated it end-to-end on device
(`results/iogpufamily_dispatch_0x18_2026-11-15.md` §1, §7.2). **The census tool
`lab/kc/kctriage.py` still carried `("classic", 32)` in both its scan and its
emit loops**, and every "the app-openable IOKit surface is clean" audit is fed
by its JSON:

| artifact | fed by | status |
|---|---|---|
| `results/openable_audit_recheck_2026-11-10.md` ("298 selectors, 0 findings") | `kctriage.py` JSON | **stale stride** |
| STATUS §4 coverage ledger ("59 tables / 344 sels, 0 findings") | `kctriage.py` JSON | **stale stride** |
| `openable_idxstore.py` ("154 indexed stores") | `kctriage.py` JSON | **stale stride** |
| `kctriage_all_24A446.json` (input to both) | `kctriage.py` | **absent from tree** |

**Done this session — see `results/kctriage_0x18_reaudit_2026-11-15.md`.** The
census was re-run with the fixed stride, every new table validated for its real
stride, and both audit tools re-run. Controlled comparison (same tools, same
kext set, *only* `("classic", 32)` → `("classic", 24)`):

| metric | 0x20/0x28 | 0x18/0x28 |
|---|---:|---:|
| tables / selectors (openable) | 30 / 368 | 36 / 436 |
| selectors with findings | 8 | 10 |
| indexed stores (openable) | 513 (4 kexts) | 427 (6 kexts) |

**Result: +2 findings** (`AppleSPU` classic sel4, `IONVMeFamily` classic sel9),
**+2 kexts** newly appearing in the indexed-store scan (`IONVMeFamily`,
`AppleSPU`), **0 stride artifacts** (all 183 tables validated stride-consistent —
the earlier "`IOSurface @0x80788e8` is an 8-byte array" guess was wrong; it is a
real 0x18 table with `frac_in_text = 0.333`). Both new findings read as
**bounded** (AppleSPU: two capacity `b.lo` guards before the store; IONVMe: the
destination is `this`, and `structureInputSize == 0x18` is enforced), and the new
kexts' indexed stores are count-bounded loops. No new primitive — the negative
holds under the corrected stride.

Also corrected there: the trailing "298 selectors / 0 findings / ANE-only"
baseline does **not** reproduce at either stride (0x20 already gives 8 findings /
513 stores across 4 kexts) — that is pipeline drift, not a stride delta.

## 2. `T-M2S-PLANES` — the one live post-window bound defect — [O static / D reach]

The 27.3 change at `AppleM2ScalerCSCDriver` `0xfffffff008d5bc2c` is a capacity
clamp on a loop-indexed kernel write (`min(n,3)` guarding two provably 3-entry
arrays at `obj+0x298` / `obj+0x2a4`; count is the IOSurface field `+0x98` read
via `0x9c48d2c`). 27.0.1 (24A446) and 27.2 (24B119) use the count **raw** —
i.e. the defect is present, unfixed, on the lab device. It is the **only**
identified post-window *real* bound fix among the app-openable GPU/display kexts
(`results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md`).

* **Device test (cheap, decisive):** build a 4-plane `kIOSurfacePlaneInfo`
  surface; if `IOSurfaceGetPlaneCount` reads back 4, install it as the M2Scaler
  source through the §125 `IOSurfaceAcceleratorClient` set-surface selector and
  drive `IOSurfaceAcceleratorTransferSurface`. *Pass* = writes at index 3 land on
  `array2[0]` / `obj+0x2b0` (or `kpanic` for larger); *Fail* = surface rejected
  or plane count capped at 3. The harness already creates surfaces and drives
  the scaler (`f1test`/`agxSel8Span`/scaler transfer in `JBApp/SSHServer.swift`),
  so this is a small extension.
* **Reachability half:** the function has 0 direct callers and no dispatch-table
  entry; it is referenced by 25 chained-fixup slots in
  `AppleM2ScalerCSCDriver/__DATA_CONST` (`0x7e38e30..0x7e60ca0`) that cannot be
  named without a 24A446 KDK.

## 3. A 24A446 symbol table — the structural blocker — [D]

No KDK for build 24A446. It blocks (a) #2's caller resolution, (b) **G5** the
`kalloc`-reach rerun of the undersized-alloc hunt (11/416 reach,
`/tmp/kovf.py`), (c) **G8/G9** the GOT-helper symbolication for the DART leg.
Two routes: obtain the KDK if it exists for 27.0.1, or reconstruct by
content-pairing the 27.2/27.3 KDK symbols onto 24A446 (`lab/kc/func_divergence.py`
already recovers function identity across the struct-layout churn).

## 4. Read half — decmpfs stable-offset oracle — [O measured / low prospect]

The only device-measured kernel heap disclosure (CVE-2026-113910), but **0
offsets stable in 50 runs** (`results/decmpfs_stability_2026-11-05.md`) —
uninitialized-slot residue, not a channel to a named object. To become an aiming
read it needs deterministic occupancy of the freed 64 KiB slot with a
pointer-bearing object, which needs kalloc reach (#3). Shaping works
(`groom-ports` pushes attacker bytes into the slot); provenance does not.

---

## What will **not** get closer (stop spending)

| Track | Why it is spent |
|---|---|
| SPTM / DART retype TOCTOU | excluded + patched in 27.2; fix localised (`uat_dekker_gate_lock`); 0 structured PTE reads |
| `ipc_port_request` producer hunt | G2 CLOSED: the only unlocked writer (`ipc_entry_grow_table` rescan) provably converges under the space lock; 27.2's `b.hi`→`brk` is defence-in-depth. The family is only a **post-corruption amplifier**, never an entry point |
| AGXG14P off-by-one `0x82014fc` | statically orphaned (nothing constructs the class); do not reopen without a reachability result |
| KASLR-leak sweeps | exhausted (§320): AGX sel-out, IOSurface sel6-out, decmpfs all dead |
| Reading already-classified CVEs | every in-window write/UAF shape has a localised 27.2 fix |

---

VERDICT: next-move ranking recorded — (1) re-audit app-openable IOKit at stride 0x18 (census tool fixed this session), (2) T-M2S-PLANES, (3) 24A446 symbols. Standing gate unchanged.
