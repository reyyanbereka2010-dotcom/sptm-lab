# KRW repeat harness — repeatability as a measured property

> **Historical-target note:** This protocol and `kern rw/krw_pin.json` are
> pinned to the historical `iPhone14,6` (`t8110` / `MiPhone`, UDID
> `<DEVICE_UDID_14_6>`) unit on `24A446`. The active target on branch
> `ios-26.4.1-t8140-root-16e` is **iPhone 16e (`iPhone17,5`, `t8140` / A18,
> iOS 27.0.1 / `24A446`, `AiPhone`, UDID `<DEVICE_UDID_16E>`)**.

<!--
[INPUT]: depends on the pinned MiPhone build 24A446, the SPBY helper's
         DecmpfsSweep read-back path, lab/spby_remote.py for USB transport, and
         kern rw/krw_pin.json for every build-specific value.
[OUTPUT]: defines the `krw` command contract, the stability statistics and
          their thresholds, the parity check, and the build recipe that carries
          the command onto the device.
[POS]: protocol document for the kern-rw module. KRW_CONTINUATION records what
       is true; this file records how repeatability is measured.
-->

## 1. Core implementation

### 1.1 Why this exists

Every earlier kernel-read lead in this module was graded by hand: run a sweep,
read the log, decide whether the disclosure was stable. That produced evidence
that cannot be compared across sessions, and it could not answer the actual
question behind "repeatable": does the same offset carry the same
kernel-shaped value in a *later* process lifetime?

The harness makes that question mechanical:

- one command owns the measurement (`krw repeat`),
- one file owns the build-specific values (`krw_pin.json`),
- one verdict vocabulary is used everywhere (four values, below),
- the host recomputes every number from the same bytes and fails on disagreement.

### 1.2 Primitive contract

| capability | accepts a caller address | may be graded as |
|---|---|---|
| `bounded_disclosure` | no | stability of returned bytes only |
| `address_select` | yes | `kread64` / `kwrite64` |

`krw read64` and `krw write64` are gated on an `address_select` backend. The
gate has two parts: the backend must be declared available in the pin file **and**
listed in `implementedAddressBackends[]` in `JBApp/KRWRepeat.swift`. A JSON edit
alone cannot open it. With no implemented backend they return `E_NOSYS`, print
the reason, and **do not touch the address**. A refusal is a recorded result: it proves the gate holds, not that a
read was attempted.

Current inventory (both `kern rw/krw_pin.json` and `JBApp/KRWRepeat.swift`):

```text
decmpfs          bounded_disclosure   available
csops            bounded_disclosure   absent (no reusable call path in this build)
address_select   address_select      ABSENT
```

### 1.3 Stability statistics

Definitions, all over 8-byte little-endian words of each captured read-back:

- **kernel-shaped word**: `value >= 0xffff000000000000`. This is the threshold
  every earlier receipt in this repo used (`krwprep leak`, `g14_*`), kept
  identical so new numbers compare with the historical ledger. It is a coarse
  filter, not a pointer test — hence the three sub-classes below.
- **fill sentinel**: `0xffffffffffffffff`. Free-memory fill; never an address.
- **sign-extended data**: top word `0xffffffff` (e.g. `0xffffffff91c43290`).
  The 2026-11-27 captures are full of these; they are not addresses.
- **pointer-shaped word**: top word `0xfffffff0` (kernel text/kexts) or
  `0xffffffe0` (kernel heap). Only these count as a candidate address.
- **pair**: `(offset, value)` of one kernel-shaped word.
- **within-run stable offset**: offset present with the same value in *every*
  sample of the run.
- **adjacent Jaccard**: `|A ∩ B| / |A ∪ B|` of the pair sets of two
  consecutive samples. Empty against empty scores 1.0.
- **cross-run match**: a within-run stable pair that is byte-identical to a pair
  in the previous ledger record, i.e. produced in an earlier invocation.

Verdicts:

| verdict | condition |
|---|---|
| `NO_STABLE_OFFSET` | no offset repeats with the same value inside the run |
| `UNSTABLE_BOUNDED_READ` | an offset repeats inside the run but not across invocations |
| `REPEATABLE_BOUNDED_READ` | an offset repeats inside the run **and** matches the previous ledger record |
| `CONTROLLED_FILL_PRESENT` | groom mode: the sprayed fill byte returned in the read-back |
| `NO_CONTROLLED_FILL` | groom mode: no fill word of any sample returned |
| `KREAD` | never emitted by this harness |

Promotion to `KREAD` requires an `address_select` backend and an oracle that
proves a caller-chosen address was read. The harness has no such backend, so it
cannot emit that verdict at all.

### 1.4 Commands

Groom mode (`krw repeat N 0 groom`) sprays twelve 4–64 KiB xattr buffers with a
per-run fill byte, frees half, allocates 64 Mach receive ports, then reads back.
It answers a different question: does the disclosed buffer ever contain
*attacker-chosen content*, and does a kernel pointer ever appear? Verdicts:
`CONTROLLED_FILL_PRESENT` / `NO_CONTROLLED_FILL`. It cannot promote to `KREAD`
either: controlled content is not address selection.

The pin file is pushed into the app container and read by the device on every
`status`/`start`; `candidates[]` carries the CVE hunt state (id, site, state,
note) so a localization result travels with the harness instead of living only in
a report.

**After every install, verify the running binary, not the install result.**
A dev-signed app can be reverted to an older build while `ideviceinstaller`
reports `InstallComplete`; the symptom is `builtin: unknown command 'krw'`.
Run `python3 lab/krw_repeat.py status` and require `kread backend:` and
`candidates:` in the output before trusting anything the device reports.

**An install can also wipe `Documents`**, which removes the decmpfs vectors;
`run` then refuses with `only 0 usable sample(s); vectors missing in
Documents`. A capture set that decompresses to nothing is refused too
(`run: every sample is empty … refusing to grade`, exit 2) — an empty run is
never graded as `NO_STABLE_OFFSET`. Regenerate the set with `python3 lab/decmpfs_sweep.py --out
results/decmpfs_vectors_regen` (self-checking) and push it with
`python3 lab/krw_push_vectors.py results/decmpfs_vectors_regen`. Restore them with `python3 lab/krw_push_vectors.py
results/decmpfs_vectors` before grading. The refusal is correct behaviour,
not a bug: the harness never grades an empty sample set.

Core-kernel names come from `lab/kc/sym_transfer_macos.py`, which transfers the
arm64e nlist of the host's `kernel.release.t8142` onto the iOS image by
mnemonic multiset (`lab/tmp_work/sym_map_24A446.json`, 1103 names). The map
covers exported API only; the fuzzy tier (`lab/kc/sym_fuzzy_names.py`) adds a second pass and names 75 of the 426 changed pairs, with duplicates flagged. Copy endpoints are not all addressable: see `endpoint_anchor` in the pin file.

Device (`krw`, dispatched from the helper's built-in interpreter):

```text
krw status              identity, build gate, backend inventory, ledger size
krw backends            capability table and the address_select gate state
krw repeat <n> <gap_ms> n decmpfs samples, gap between them, one ledger record
krw ledger [n]          last n ledger records
krw reset               delete the ledger (samples are kept)
krw read64 <hex>        E_NOSYS while no address_select backend exists
krw write64 <hex> <hex> same gate
krw selftest            statistics core on synthetic samples, PASS/FAIL
```

Host (`lab/krw_repeat.py`):

```text
status | selftest | run --samples N --gap-ms G --receipt | read64 ADDR | write64 ADDR VAL
```

`run` pulls `Documents/decmpfs_reads/chunked-produce0-one_r<k>.bin`, recomputes
the statistics in Python and requires exact agreement with the device's
`KRW_JSON` line. A mismatch exits 2; the receipt is only written after parity
passes.

### 1.5 Ledger

`Documents/krw/repeat_ledger.jsonl`, append-only, one JSON object per run:

```json
{"ts":0,"build":"24A446","samples":4,"kernel_words":0,"jaccard_min":1.0,
 "stable":[],"verdict":"NO_STABLE_OFFSET"}
```

The ledger is the cross-run oracle. It survives app relaunch and reinstall of
the same container, so "repeatable" can mean "repeatable in a later process",
which is the only useful definition for an exploit primitive.

### 1.6 Build recipe

The working tree's `JBApp/SSHServer.swift` is a WIP that references sources
never committed (`DnnotifyRace`, `PtmxKqueueRace`, …) and does not compile. The
installed harness is therefore built from the last buildable commit plus two
overlays:

```sh
bash lab/krw_build.sh /tmp/krw_build_out
# = git archive cacdf228 JBApp project.yml SPBYHelper.xcodeproj
# + sed: private func c_proc_pidinfo -> func c_proc_pidinfo
# + JBApp/KRWRepeat.swift
# + lab/krw_patch_sshserver.py (help line + dispatch case)
# + xcodebuild -configuration Release -destination generic/platform=iOS
```

`OTHER_SWIFT_FLAGS=-disable-sandbox` is required on this host: the outer
sandbox denies the compiler's nested `sandbox-exec`, which otherwise makes
`swift-plugin-server` return a malformed response and every SwiftUI macro fail.

### 1.7 Device receipts

Five plain invocations on 2026-11-27 (3, 4, 6, 6, 6 samples) all returned
`NO_STABLE_OFFSET` with host/device parity `OK`; 2 pointer-shaped words in
98,304 sampled words, both single-occurrence.

Two groom runs (5 samples each) returned `NO_CONTROLLED_FILL`: no sprayed fill in
163,840 words. One groomed sample in ten contained a live kernel pointer table
(101 page-aligned pointers, 0xfffffff0…/0xffffffe0…) at a non-repeating offset.
That is an address disclosure, never an oracle.

`read64`/`write64` return `E_NOSYS` with exit 3.

Full evidence: `results/krw_repeat_receipt_2026-11-27.md`.


## 2. Taste self-check

- One place owns build-specific values (`krw_pin.json`); the Swift copy is
  validated against `kern.osversion` at runtime and refuses to grade on a
  mismatch.
- The refusal path is a first-class result, not an error to work around.
- Host and device implement the same formula independently; a divergence is a
  test failure, not a rounding difference.
- The ledger is append-only, so a later run cannot erase the earlier evidence it
  is compared against.

## 3. Suggestions for improvement

1. Add a backend plugin point keyed by `krw_pin.json` capability so a new
   primitive needs no edit to the statistics core.
2. Persist a per-sample hash chain so a receipt can be tied to exact device
   bytes without pulling 128 KB per sample.
3. When an `address_select` backend lands, add the oracle first (a known kernel
   object with a self-describing header), then the read path, then the write.

