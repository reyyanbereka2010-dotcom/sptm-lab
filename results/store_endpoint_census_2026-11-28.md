# Store-endpoint hunt — decoder closed, kext census bounded

<!--
[INPUT]: results/decmpfs_zlib_oob_2026-11-25.md (instruction-level decoder
         analysis); lab/kc/indirect_calls.py (kext text access);
         the 12 kexts owning the 21 app-openable classes.
[OUTPUT]: lab/kc/store_sites.py + lab/tmp_work/store_sites_24A446.json — a
          provenance census of stores whose destination comes from a non-`this`
          argument.
[POS]: answers "find a reachable store endpoint with a caller-influenced
       destination". The decoder route is closed by evidence; the kext census is
       bounded to 1,238 sites and none is yet a primitive.
-->

Date: 2026-11-28

## 1. Decoder route: closed, with the reason already measured

`results/decmpfs_zlib_oob_2026-11-25.md` established at instruction level that in
the LZVN/zlib decoder the **destination** is bounded in both builds
(`remaining_output >= match_length + literal_length`, byte-identical in A and B),
and that the only stream-influenced quantity is the *match source*
(`dst - D`, `D = opc23 >> 2`). The defect permits overlapping matches, whose
effect is reading not-yet-written destination bytes — an information disclosure.
No store in that decoder takes its address from the compressed stream.

So the decmpfs path cannot supply a write primitive. Re-testing it would repeat
work that is already at instruction level in the repo.

## 2. Kext census: how many stores even *could* be caller-addressed

New tool `lab/kc/store_sites.py` walks the `__TEXT_EXEC` of the 12 kexts that own
the 21 app-openable classes and records every `str*`/`stp` whose base register
traces to an incoming argument:

| filter | sites |
|---|---|
| any argument provenance | 14,677 |
| excluding `this` (x0/x1), i.e. x2..x7 | **1,238** |

Breakdown of the 1,238: `from-x2` 325, `direct-x2` 310, `direct-x3` 152,
`direct-x4` 103, `from-x4` 70, `from-x6` 58, `direct-x5` 55, `from-x3` 49,
`direct-x7` 41, `direct-x6` 38, `from-x5` 19, `from-x7` 18.

Interpretation, stated as a limit rather than a result: `direct-x2`/`direct-x3`
stores are almost always writes into the *output* struct whose address the kernel
chose in `IOExternalMethodArguments` (`structureOutput`), and `from-xN` sites are
writes through a pointer read out of an argument — which is the shape a primitive
needs, but only if that argument is the user-supplied input and the pointer is not
validated. The census does not distinguish those; deciding it needs per-site
reading of the validation between the load and the store.

## 3. State

- Address-select backend: **absent**. `copyout`/`copyin`/`uiomove` stay
  unanchored on 24A446 (body 0.054, no gated callee-graph candidate).
- `write64`/`read64` still refuse with `E_NOSYS`; no store is issued.
- The census gives the next reading list: 1,238 sites, 702 of them `from-xN`
  (through a loaded pointer), concentrated in `AppleH11ANEInterface`,
  `AppleM2ScalerCSCDriver` and `IOHIDFamily`.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/store_sites.py --json lab/tmp_work/store_sites_24A446.json
```
