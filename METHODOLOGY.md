# Methodology: SPTM/DART page-retype TOCTOU audit

> **Scope & target note:** This methodology covers the historical `iPhone14,6`
> (`t8110`) SPTM/DART TOCTOU audit (sibling/archived branch
> `ios-27.0.1-t8110-iphone14,6`). The active target on branch
> `ios-26.4.1-t8140-root-16e` is **iPhone 16e (`iPhone17,5`, `t8140` / A18,
> iOS 27.0.1 / `24A446`, `AiPhone`, UDID `<DEVICE_UDID_16E>`)**; its
> campaign charter lives in `root16e/README.md`.

## 1. Scope and claim boundary

This methodology tests a specific, falsifiable hypothesis about the supplied
SPTM 27.0.1 and 27.2 images:

> During a DART/GMMU page-retype transition, an already-issued DMA mapping may
> remain usable after the CPU-visible page state is changed to protected, but
> before the GMMU drain has removed the stale mapping.

If this timing property exists, it is a TOCTOU condition that can expose a
one-shot DMA access window. It is not, by itself, an SPTM bypass. Exploitation
would also require separate primitives for obtaining or predicting a physical
address/DART handle and for controlling a DMA-capable client. This package does
not implement either primitive and contains no device-executable exploit.

The following are separate claim classes and must not be conflated:

1. **Binary-derived:** a concrete instruction, ordering, synchronization, or
   control-flow difference in the supplied images.
2. **Model-derived:** a synthetic schedule demonstrates that a particular race
   model is possible.
3. **Hardware-derived:** an actual device transaction succeeds or fails in a
   measured window.

Only the first class can be established from the attached files alone.

## 2. Input provenance

| Label | Supplied filename | Bytes | SHA-256 |
|---|---|---:|---|
| SPTM 27.0.1 | `sptm_27.0.1 (1).bin` | 1,196,064 | `92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8` |
| SPTM 27.2 IM4P | `sptm_27.2 (1).im4p` | 201,945 | `095ac8eb13826be63923338aade9f8093038b5eff6e2d46b37c74e0b7e1a9bf3` |
| SPTM 27.2 | `sptm_27.2 (1).bin` | 1,212,448 | `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359` |

> **Provenance correction:** the 27.2 Mach-O hash above must match the supplied
> artifact exactly: `6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359`.
> The verifier is authoritative and will fail on any transcription error.

The files are analyzed as opaque data. They are never executed by the package.
The `.im4p` is retained as a separate provenance artifact; it is not assumed
to be a Mach-O image merely because its extension resembles an Apple signed
container.

For a public claim, the extraction record must additionally contain:

* the complete IPSW filename and build number;
* the exact Build ID (for example, the `21A...`/`21G...` identifier, as
  applicable);
* the applicable device identifier and hardware family;
* the extraction tool and version;
* the exact command line;
* the resulting hash.

Those fields cannot be inferred reliably from the three attached filenames.
They must remain `not supplied` until sourced from an exact IPSW manifest or
the extraction record.

## 3. Static analysis procedure

### 3.1 Baseline inventory

Run `lab/macho_metadata.py` over the two Mach-O files. Preserve the complete
JSON and Markdown output. The inventory records:

* Mach-O magic, CPU type/subtype, file type, flags, and load-command offsets;
* segment names, VM addresses, file ranges, and permissions;
* UUID load command;
* symbol table and string-table counts;
* candidate symbols and embedded strings.

A string such as `t8110dart_verify_bypass` is a locator hint only. It does
not establish that a matching function is reached on the claimed path.

### 3.2 Ghidra corpus and provenance

Import each Mach-O into a fresh Ghidra project and run
`ghidra/ExportSPTMFunctions.java`. Preserve:

* the Ghidra version and analysis options;
* the imported project or the raw export;
* the auto-analysis log;
* the candidate regex;
* function entry points and their stable image-relative addresses.

The exporter records decompilation, disassembly, direct call edges, and
unresolved references. It does not infer callers from adjacent functions or
silently convert a data reference into a call edge.

### 3.3 Entry-point audit

The claimed retype path must be established from exported entry points rather
than from prose. The audit record for each function should contain:

| Field | Required value |
|---|---|
| function | Ghidra name |
| entry | image-relative address and raw file offset if applicable |
| role | claimed purpose, marked as analyst inference |
| direct callers | exported function names/addresses |
| direct callees | exported function names/addresses |
| unresolved refs | exact target address/reference type |
| evidence | decompilation and disassembly excerpts |

The final report must explicitly say one of:

* **audited:** all retype entry points were enumerated and their direct call
  graphs were exported; or
* **partial:** some paths were not resolved, with the unresolved paths named.

A call graph is needed to show how the retype entry points reach the DART
mapping, GMMU drain, and protection publication operations. A linear
function diff is not a substitute.

### 3.4 Readable normalized diff

`lab/diff_ghidra_exports.py` compares functions with the same stable name in
both exports. Normalization removes absolute and image-relative address syntax,
source-line metadata, and non-semantic whitespace. It retains function names,
constants, calls, branches, and statement ordering. The output is a unified
text diff plus a JSON report.

The diff report must be manually reviewed before interpreting it. In
particular:

* a changed address is not a changed instruction;
* a new helper call is not necessarily the synchronization primitive;
* compiler-generated spill code is not a security fix;
* a Dekker-style sequence is not proven merely because two memory operations
  appear close together;
* a reference counter is not proven merely because an increment and decrement
  exist; and
* a synchronous drain is not proven merely because a drain helper is called.

### 3.5 Patch-shape claims

The following are hypotheses to verify in decompiled output, not conclusions
that may be copied from an earlier writeup:

* a retyping lock serializes page transitions;
* store/load ordering prevents a reordering race;
* a per-client or per-stream outstanding-reference count prevents stale use;
* a drain completes before the protected state is published;
* a timeout or fallback path preserves the intended invariant.

For each claim, the report must quote the relevant decompilation, give the
function and address, and explain the happens-before relationship. If the
evidence is absent, the claim must be marked **not established**.

## 4. Synthetic timing model

`lab/sptm_toctou_sim.py` models two evaluators over a shared event schedule:

### Vulnerable model

1. A stale DART mapping is issued.
2. The page is retyped as protected on the CPU-visible side.
3. The stale mapping remains usable while the GMMU drain is pending.
4. A detector observes a DMA access to the protected canary before drain
   completion.

### Fixed reference model

1. A retype lock excludes a concurrent transition.
2. An outstanding reference is counted.
3. The drain is awaited synchronously.
4. Only after drain completion is the protected state published and access
   granted to a new client.

The fixed model expresses the expected invariant. It does **not** claim that
the supplied 27.2 binary implements exactly this algorithm.

The scheduler is deterministic for a supplied master seed. Each round derives
an independent round seed, and the result JSON records the master seed, all
round seeds, configuration, hit counts, first-hit iteration, and distribution
statistics. The synthetic canary and reason strings are detector labels, not
Apple crash or panic signatures.

## 5. Hardware-validation requirements (not included)

A hardware claim would need a controlled setup that records, at minimum:

* exact device identifier and hardware family;
* exact IPSW build, Build ID, and SPTM image hash;
* source and hash of the test harness;
* how the DART handle or physical address was obtained;
* how the DMA transaction was initiated and observed;
* clocks/timestamps around retype, drain completion, and access;
* the number of trials and the hit-rate estimator;
* panic/crash-log text and device state after each trial; and
* a negative control against the claimed fixed build.

Without these records, no hardware hit rate, drain duration, or crash signature
is supportable. A synthetic schedule must never be reported as a hardware
measurement.

## 6. Reproducibility package

A reviewer should receive, under one immutable revision:

```text
README.md
METHODOLOGY.md
ghidra/ExportSPTMFunctions.java
lab/*.py
lab/*.sh
results/macho-metadata.json
results/macho-metadata.md
results/27.0.1-to-27.2.diff
results/27.0.1-to-27.2.diff.json
results/sptm-toctou-results.json
Ghidra exports or a content-addressed archive of them
```

The generation environment (OS, Python version, Ghidra version, and Java
version) should be captured with `uname -a`, `python3 --version`,
`analyzeHeadless` version information, and `java -version`.

## 7. Reviewer-verifiable acceptance checks

A public report is ready only when all applicable checks pass:

* [ ] `verify_inputs.sh` reports all expected hashes.
* [ ] The exact IPSW build and Build ID are pinned.
* [ ] The exact device identifier is pinned.
* [ ] Extraction commands reproduce the supplied bytes.
* [ ] Ghidra analysis version and options are recorded.
* [ ] Every function-level claim cites a stable address and disassembly.
* [ ] The call graph covers all claimed retype entry points, or omissions are
      explicit.
* [ ] The diff is readable, normalized, and manually reviewed.
* [ ] The patch invariant is explained in happens-before terms.
* [ ] A separate address/handle-disclosure primitive is not smuggled in.
* [ ] A separate DMA-capable-client primitive is not smuggled in.
* [ ] Synthetic and hardware results are clearly labeled.
* [ ] Any panic signature is an observed literal, not a synthetic label.
* [ ] Apple was notified independently of repository publication.

## 8. Disclosure

Notify Apple through a separate security-reporting channel before public
release. Include the minimal reproducer, exact artifact provenance, claimed
impact assumptions, and the distinction between the timing defect and the
separate primitives needed for end-to-end exploitation. Do not make repository
publication the first notification and do not attach an operational bypass to
the initial report.
