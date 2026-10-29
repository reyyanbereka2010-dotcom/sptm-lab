# TOCTOU in SPTM DART page retyping allows DMA access to a page during the GMMU drain window

## Status and claim boundary

This package is designed to audit a **suspected** timing property in Apple
System Platform Trust Management (SPTM), associated DART/GMMU page-retype
transitions, and the 27.2 change.  It is not evidence by itself that the
attached firmware is exploitable on hardware.

The defensible claim to investigate is:

> If a physical page is marked protected while a previously issued DART
> mapping is still usable, a non-secure DMA client may have a one-shot access
> window before the stale mapping is drained.

Two additional facts are required for real-world impact:

1. a valid physical-address or DART-handle disclosure; and
2. a DMA-capable client that can issue the access.

The timing defect and those primitives are separate.  The attached files and
the synthetic model establish neither a handle disclosure nor a device-level
DMA transaction.

This repository includes static analysis, synthetic timing models, reviewer
tools, and a separate iOS helper application with device-facing diagnostic and
experimental code. The presence of that app is **not** evidence of a working
SPTM bypass: the recorded on-device campaigns found no hit, and no end-to-end
kernel read/write primitive or root escalation is demonstrated. Consult
`BYPASS_DESIGN.md` and the dated evidence in `results/` for scope and status.

## Attached inputs and provenance

The firmware-analysis scripts treat supplied artifacts as data and do not
execute them. The iOS helper is a separate target; building or running it is
not required for the offline analysis and model tests described here.

| Label | Supplied filename | Size (bytes) | SHA-256 |
|---|---|---:|---|
| SPTM 27.0.1 | `sptm_27.0.1 (1).bin` | 1,196,064 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` |
| SPTM 27.2 IM4P | `sptm_27.2 (1).im4p` | 201,945 | `095ac8eb13826be63923338aade9f8093038b5eff6e2d46b37c74e0b7e1a9bf3` |
| SPTM 27.2 | `sptm_27.2 (1).bin` | 1,212,448 | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` |

The `.bin` files identify themselves as 64-bit Mach-O executables.  The
`verify_inputs.sh` script verifies the bytes before any comparison is made.

## Package contents

```text
README.md                         this document
METHODOLOGY.md                    threat model, provenance, and limitations
ghidra/ExportSPTMFunctions.java  headless Ghidra function/call-graph exporter
lab/verify_inputs.sh              hash and file-type verification
lab/macho_metadata.py             standard-library Mach-O metadata/symbol inventory
lab/diff_ghidra_exports.py        normalized, readable function diff
lab/sptm_toctou_sim.py            synthetic vulnerable/reference timing models
lab/test_sptm_toctou_sim.py       deterministic model tests
lab/run_lab.sh                    one-command local model + verification run
```

## 1. Verify the supplied artifacts

From the repository root:

```sh
chmod +x lab/verify_inputs.sh lab/run_lab.sh
./lab/verify_inputs.sh
```

The verifier accepts the supplied `(1)` filenames and also the cleaner
filenames `sptm_27.0.1.bin`, `sptm_27.2.im4p`, and `sptm_27.2.bin`.  It
uses `shasum -a 256` on macOS and falls back to `sha256sum` elsewhere.  It
never executes an input.

Expected result: exactly three `OK` lines and exit status 0.

## 2. Inventory the Mach-O inputs

The metadata tool uses only Python's standard library:

```sh
python3 lab/macho_metadata.py \
  'sptm_27.0.1 (1).bin' \
  'sptm_27.2 (1).bin' \
  --output results/macho-metadata.json \
  --markdown results/macho-metadata.md
```

The report records the Mach-O header, UUID, segment/load-command layout,
symbol counts, candidate symbol names, and embedded strings matching the
review vocabulary (`dart`, `gmmu`, `retype`, `drain`, `bypass`, and `t8110`).
A symbol-name match is only a locator hint, not proof that a function belongs
to the claimed path.

## 3. Export a Ghidra function/call-graph corpus

`ghidra/ExportSPTMFunctions.java` is a headless Ghidra script.  It exports
candidate functions, their decompiler output, disassembly, and direct caller/
callee edges to JSON and a text corpus.  It does not patch the program or
write to the input.

Example on macOS:

```sh
mkdir -p /tmp/sptm-ghidra-project /tmp/sptm-export
export GHIDRA_HOME=/Applications/Ghidra.app/Contents/Resources/ghidra

"$GHIDRA_HOME/support/analyzeHeadless" /tmp/sptm-ghidra-project sptm_2701 \
  -import 'sptm_27.0.1 (1).bin' \
  -overwrite \
  -postScript ghidra/ExportSPTMFunctions.java /tmp/sptm-export/27.0.1

"$GHIDRA_HOME/support/analyzeHeadless" /tmp/sptm-ghidra-project sptm_272 \
  -import 'sptm_27.2 (1).bin' \
  -overwrite \
  -postScript ghidra/ExportSPTMFunctions.java /tmp/sptm-export/27.2
```

If the local Ghidra build uses another launcher path, use its equivalent
`analyzeHeadless` command.  The script accepts an optional second argument: a
case-insensitive regular expression used to narrow the candidate set.  The
default expression is:

```text
(?i)(dart|gmmu|retype|retyping|drain|bypass|t8110|page.?protect)
```

The export explicitly distinguishes:

* **candidate functions** selected by a name or string hint;
* **direct call edges** present in the current program database; and
* **unresolved references**, which are not silently treated as calls.

A hostile reviewer must confirm the entry points from the exported names,
addresses, and call edges; a matching string alone is not provenance.

## 4. Produce a readable function diff

```sh
python3 lab/diff_ghidra_exports.py \
  /tmp/sptm-export/27.0.1/functions.json \
  /tmp/sptm-export/27.2/functions.json \
  --output results/27.0.1-to-27.2.diff
```

The normalizer removes absolute addresses, image-relative address syntax,
source line artifacts, and whitespace that does not affect the displayed
control flow.  It preserves function names, constants, calls, and ordering.
The result is a unified text diff, not a byte-count diff.

If the same function exists in both images, it is compared directly.  A
**renamed-function report** is also emitted using similarity heuristics, but
those links are labeled as candidates and require manual confirmation.

## 5. Run the synthetic race model

```sh
./lab/run_lab.sh
```

This performs hash verification, runs the deterministic tests, and writes:

```text
results/sptm-toctou-results.json
```

The model uses a shared event schedule for two evaluators:

* `vulnerable`: stale mapping is usable after protection and before drain
  completion;
* `fixed-reference`: retype waits for the outstanding reference and completes
  drain synchronously before protection is published.

The fixed model is a **reference repair model**, not proof that the 27.2
firmware implements precisely that algorithm.  The reverse-engineering report
must establish the actual patch independently.

The JSON includes iterations, hits, hit rate, first-hit iteration, per-round
hit rates, min/median/max spread, the master and per-round seeds, and sample
timelines.  A synthetic hit is identified by:

```text
SPTM_PROTECTED_CANARY_d34db33f
```

and the reason:

```text
dma_access_after_protect_before_drain_complete
```

These are **synthetic detector signatures**, not observed Apple panic strings.
No device crash or panic was measured from the supplied files.

## Hardware-validation boundary

The binaries can establish code-shape and patch differences.  They cannot by
themselves establish a wall-clock hit rate, a GMMU drain duration, a stable
crash signature, or successful DMA access.  Those claims require a controlled
device experiment with independently sourced handle disclosure and DMA
capability, and are deliberately outside this package.

Do not describe the synthetic result as a hardware hit rate, and do not call
this artifact an SPTM bypass.  A reviewer-verifiable report should separately
state which claims are binary-derived, model-derived, and hardware-derived.

## Reproducibility and disclosure

Every generated artifact should be committed together with:

* the exact input hashes;
* the tool and script versions/commits;
* the Ghidra project or raw exports;
* the complete command lines;
* the seed and configuration for model results; and
* the exact IPSW build number, Build ID, and device identifier used for any
  hardware claim.

Apple should be notified through a separate channel with a minimal,
reproducible description and explicit impact assumptions.  A repository link
must not be the only notification.  Do not attach or link an operational
bypass in the initial report.
