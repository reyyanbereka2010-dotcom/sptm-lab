# Name-annotated re-census and the atomic-diff lead — what this round established

<!--
[INPUT]: KDK name map (lab/tmp_work/kdk_names_24A446.json), UC closure (207 fns),
         lab/kc/uc_index_census.py, atomic-instruction scans of both kernels (skipdata).
[OUTPUT]: this receipt — the KDK cannot name kext code; the atomic-diff lead is now
          scoped and its next step is a function-pairing pass.
[POS]: round-34 — honest limits of the naming lever plus a calibrated new instrument.
-->

Date: 2026-11-28
No device operation.

## 1. KDK names do not reach the UC closure [O]

```text
UC closure                207 functions (AppleH11ANEInterface)
named by the KDK map        0  (0%)
```

The KDK is a **macOS kernel** kit; it names `com.apple.kernel` only. Kept code — the ANE
kext where the whole app-reachable surface lives — has no donor. So "re-census the UC
closure with KDK names" cannot work, and the closure census keeps its earlier result:
2 data-dependent store indices, both bounded hash-bucket idioms, no caller-addressed store.

## 2. Atomic-op instrument repaired and calibrated [O]

The earlier scan reported zero `ldadd`/`ldaxr` because a linear capstone pass aborts at the
first literal pool in `__TEXT_EXEC`. With `skipdata=True`:

```text
24A446  2,249,742 insns decoded   19,445 atomic sites (ldadd/ldaxr/cas)
24B119  2,254,726 insns decoded   19,546 atomic sites
```

That is the surface for the one remaining write-graded, app-reachable lead on the board
(CVE-2026-84495/112474: `vm_map_entry` shared-lock count increment — 27.0 unchecked, 27.2
saturation traps).

A first discriminator — atomic op with an adjacent overflow trap (`cmn`/`adds` + `b.vs`/
`b.hs`/`brk`) — finds **95 sites in each build**, i.e. it does not separate the fix: the
window catches pre-existing checks and the build-to-build address drift makes "B-only"
meaningless (64 "B-only" functions are simply the same functions at different addresses).

## 3. What the next step requires

To isolate the 27.2 saturation fix the two kernels must be **function-paired**, then only
changed pairs inspected:

1. pair 24A446 ↔ 24B119 functions by identical mnemonic sequence (unchanged code), leaving
   a changed set;
2. in changed pairs, look for an atomic op where the B side has an added `cmn`/`b.vs` +
   trap and the A side has the bare `ldadd`;
3. read the A-side site at instruction level and decide whether the count is user-driven
   (vm syscalls: `mach_vm_*`, `vm_remap`, `vm_copy`) — if yes, that is a deterministic write
   surface candidate; if it needs a race, it is not.

That pipeline is not built yet. It is the concrete next action for this lead, and it is
bounded (a pairing pass plus a handful of instruction-level reads).

## 4. State

`address_select_implemented` stays `[]`; no store has been driven; the device harness is
healthy. No claim is made about 84495/112474 beyond "scoped, not yet localized on my images".
