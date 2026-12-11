# Callee-graph anchoring for copyout / uiomove on 24A446

<!--
[INPUT]: macOS arm64e kernel.release.t8142 nlist + code; 24A446 function starts;
         lab/tmp_work/sym_union_24A446.json (2,324 transferred names);
         mac_kernel_diff + sym_transfer_macos for parsing.
[OUTPUT]: lab/kc/callee_graph.py (build/validate/anchor), the call-graph cache,
          a calibrated accuracy statement, and the measured reason neighbour
          matching cannot anchor the copy endpoints.
[POS]: closes the last open question on the naming gap: the graph is available,
       the neighbours are not discriminative enough to gate an anchor.
-->

Date: 2026-11-27
Target: `iPhone14,6`, iOS 27.0.1 `24A446`. Device work paused (phone hot, helper
launch still blocked on certificate trust).

## 1. What was built

`lab/kc/callee_graph.py`:

1. Builds `{function: [direct callees]}` for the macOS kernel (nlist symbol
   boundaries) and for 24A446 (`LC_FUNCTION_STARTS`), decoding `bl`/`b` and
   mapping each target to its containing function.
2. Names a macOS function `F` on iOS by ranking candidates with

   ```text
   score = 0.45 * Jaccard(named callees)      + 0.25 * Jaccard(named callers)
         + 0.20 * cosine(mnemonic histogram)  + 0.10 * size ratio
   ```

   keeping only candidates that share at least two resolved named callees.
3. Caches both graphs with histograms (`lab/tmp_work/callee_graph_24A446.json`,
   6,014 macOS functions and 20,816 iOS functions, 11 s).

## 2. It is calibrated, and that matters

Validation hides the name of 60 randomly chosen functions that the exact
transfer already names, runs the matcher, and compares against the transferred
address:

```text
validation: 60 sampled
  top-1 48%   top-3 48%
  gated (score>=0.80, margin>=0.10): 14 cases, 100% correct
```

The ungated scorer is a coin flip; the **gated** scorer was right 14 of 14. That
is the only form in which a neighbour anchor may be quoted, and it is why the
endpoint run below is reported as "no gated candidate" rather than "best guess".

## 3. The endpoints do not anchor, and the reason is specific

```text
copyout    [(0.73, 0xfffffff00a6e9f70, 2, 15), (0.72, 0xfffffff00a7b3f04, 2, 9), ...]
copyin     [(0.71, 0xfffffff00a655d94, 2, 16), (0.71, 0xfffffff00a695740, 2, 26), ...]
uiomove    []
copyinstr  []
copyoutstr []
```

Every candidate is far below the 0.80 gate, and every one of them matched only
**two** named callees. Why:

| endpoint | macOS callees | named | resolvable to an iOS name |
|---|---|---|---|
| copyout | 13 | 13 | **2** (`panic`, `memcpy`) |
| copyin | 8 | 8 | **2** (`panic`, `memcpy`) |
| uiomove | 1 | 1 | **0** |

The two neighbours that do resolve are the two most ubiquitous callees in the
kernel, so they carry no discriminative power: every allocator, every driver
shim and every error path calls them. The neighbours that *would* discriminate
(the user-access helpers, the pmap/copyin plumbing) stay unnamed, because the
transferred name map covers 2,324 of ~20,816 functions — 11% — and those
particular functions are internal, not exported.

So the naming gap is not a missing technique. It is a coverage limit, and it is
now quantified: the neighbour method needs the *specific* callees of a copy
endpoint to be named, and none of them are.

## 4. Consequence for the address-select verdict

`lab/kc/indirect_calls.py` already resolves 23,021 kext→kernel call sites into
437 distinct targets. Answering "does any app-openable kext reach a copy
endpoint" needs the endpoint addresses; `copyoutstr` is the only one that is
anchored (`0xfffffff00a8b1ea0`) and it is **not** among the 437 targets. With
`copyout`/`copyin`/`uiomove` unanchorable by body shape (0.054) or by neighbours
(§3), that verdict stays open, and no `address_select` backend can be written
against an address nobody can name.

What would change it, in order of cost:

1. An iOS-side symbol source for 24A446 (authenticated Apple symbol server UUID,
   or an arm64e iOS KDK) — names every exported and most internal functions at
   once.
2. A user-access-helper anchor: identify the small `copyio` family by its
   fault-handling registration table, then re-run the neighbour matcher with
   those four names injected; that is the cheapest path that does not need
   Apple.

## 5. Files

| file | role |
|---|---|
| `lab/kc/callee_graph.py` | build / validate / anchor |
| `lab/tmp_work/callee_graph_24A446.json` | graphs + histograms for both kernels |

## 6. Reproduce

```sh
~/pwnenv/bin/python lab/kc/callee_graph.py --build
~/pwnenv/bin/python lab/kc/callee_graph.py --validate 60
~/pwnenv/bin/python lab/kc/callee_graph.py --anchor copyout,copyin,uiomove,copyinstr,copyoutstr
```
