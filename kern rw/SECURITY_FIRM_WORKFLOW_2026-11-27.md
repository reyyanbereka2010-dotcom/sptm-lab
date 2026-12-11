<!--
[INPUT]: depends on the pinned kernelcaches, local IPSW extracts, existing
         result ledgers, device receipts, and the multi-agent runner.
[OUTPUT]: defines the static-audit roles, wave order, tooling gates, evidence
          contract, and verdict gates for the kernel-R/W investigation.
[POS]: operating runbook for the kern-rw module. It coordinates independent
       audits and sends every result to one adjudication ledger.
-->

# Security-firm workflow — kernel R/W investigation

## 1. Core implementation

This workflow runs independent static audits against the same pinned inputs.
Each role owns one question and one evidence area. Roles do not edit another
role's report. The lead agent merges facts into the continuation ledger.

The workflow applies to:

- iOS 27.0.1 / `24A446` on `iPhone14,6`.
- iOS 27.2 / `24B119` as the intermediate comparison.
- iOS 27.2.1 / `24B156` as the newest local stable reference image.

The local IPSW is authoritative when it exists. Do not download a duplicate.
Do not flash, restore, update, reboot, or move MiPhone into recovery.
Do not treat a helper's default path as a target declaration. Every run must
name the exact A and B images in its record. `24B119` is an intermediate
comparison only. `24C5037i` is outside this campaign unless a separate task
explicitly selects it.

### Evidence contract

Every role returns one record with these fields:

```text
ROLE:
SCOPE:
INPUTS:
OBSERVED:
INFERENCE:
MISSING_EVIDENCE:
DEVICE_STATUS:
VERDICT: CLEAN_NEGATIVE | OPEN | CLEAN_POSITIVE
ARTIFACTS:
REPRO_COMMANDS:
```

`OBSERVED` contains measured bytes, instructions, addresses, counts, or
device receipts. `INFERENCE` never replaces missing evidence. `OPEN` is the
required verdict when a caller, producer, lifetime, or oracle is unresolved.

### Tooling gate

Before every new bug execution or static lead run, the lead performs a
readiness check and records its result. Use the installed checker when the
documented skill path is absent:

```text
python3 /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios
```

The lead also records the interpreter used, the Capstone/NumPy/fontTools
imports needed by the selected tools, and any missing optional binary tool.
The lead searches the invoked helper for stale `24B119`, `24C5037i`, or
`/Users/USER` defaults before trusting its output. A missing tool blocks only
the dependent check. It does not justify a guessed substitute or a verdict.

The lead also verifies that tool state is artifact-keyed. A mutable cache must
include the kernel identity, not only the kext name. A scan must not use an
older-build endpoint constant when the selected image has a different endpoint.
The lead independently counts the selected call target before accepting a
zero-result scan. A cache collision, hard-coded old endpoint, or count mismatch
is a tooling finding and leaves the security lead OPEN.

After every bug execution or static lead run, repeat the same readiness check.
Compare the pre-run and post-run output, record the command exit status, and
verify that the result names the intended build. A tool failure, stale-target
fallback, or missing artifact is an execution issue, not a security result.

### Delegation gate

Before a new lead runs, start at least two bounded read-only review roles with
disjoint questions. One role checks the selected lead and one role checks an
independent surface or the tooling/artifact state. Roles do not run the
device, flash firmware, edit the shared worktree, or construct an exploit.
Close completed roles before starting another wave. The lead does not turn a
timed-out role into a negative; it records the role as pending and continues
with non-overlapping work.

### Verdict gates

#### CLEAN_NEGATIVE

Use this verdict only when the named path is closed by exact evidence. The
report must identify the input source, destination or consumer, size relation,
caller reachability, and the reason that arbitrary kernel address or value
selection cannot occur.

#### OPEN

Use this verdict when any material link is unresolved. Preserve the lead in
the continuation ledger. Name the shortest next check. Do not call an absent
device receipt a negative.

#### CLEAN_POSITIVE

Use this verdict only when a reproducible, non-destructive test or complete
static proof demonstrates the stated bug. A crash alone is a denial-of-service
positive. It is not a kernel read or write positive.

### Wave 0 — intake and safety gate

The lead verifies the build identifiers, file hashes, extraction paths, and
device boundary. The lead checks that no role is using an absent image or an
old report as current evidence.

Required checks:

```text
file lab/kc/kernel-24A446.decompressed
file .analysis/27.2.1_24B156/verified_extract/24B156__iPhone14,6/kernelcache.release.iPhone14,6
git diff --check
```

The lead also runs the tooling gate and records the exact target paths before
delegating Wave 1.

### Wave 1 — independent static roles

Run these roles in parallel. Each role reads existing reports before starting
and does not duplicate a closed row.

| Role | Question | Primary evidence |
|---|---|---|
| Intake | Is the target image present and pinned? | IPSW manifest, hashes, extraction receipt |
| CoreTrust | What validation boundary changed? | paired functions, callers, input provenance |
| DCP/DMA | Does `map_block_buf` or `set_block` expose a bad address or size? | changed bodies, vtables, provider state |
| IPC | Can an app-selected value reach a kernel table index or store? | syscall roots, producer invariant, device oracle |
| Copy direction | Can `copyin` or `copyout` select an arbitrary kernel endpoint? | allocator size, source/destination taint, caller reachability |
| Allocator | Does the suspected overwrite survive the target allocator? | type, bucket, zero-on-free, PAC, MTE, guard-page limits |
| PDF/scaler | Does parser or scaler input cross into kernel memory? | parser owner, renderer receipt, scaler dispatch and object bounds |
| Device gate | Is a non-flash receipt available? | build identity, logs, crash class, mutation oracle |

### Wave 2 — adversarial review

The adjudicator compares every role's `OBSERVED` section against the binary
and the ledger. The adjudicator rejects these invalid promotions:

- panic → arbitrary read or write;
- bounded disclosure → address oracle;
- changed function → vulnerability;
- static indexed store → attacker-controlled destination;
- missing device test → clean negative;
- zero tool hits → proof that a producer does not exist.

The adjudicator then requests one focused recheck for each disagreement. A
recheck must use a different evidence source, such as a caller scan after a
function diff or an instruction-level dataflow check after a heuristic scan.

No lead leaves the ledger as closed without one of the two clean verdicts.
If the evidence is incomplete, keep the lead `OPEN` and name the next check.

### Wave 3 — ledger update

The lead appends the result to `KRW_CONTINUATION_2026-11-23.md`. The lead also
updates the relevant result report and this module map when a new artifact is
created. The lead keeps unresolved leads visible.

### Device boundary

Device work is allowed only on the already-installed build and only after the
device gate confirms identity and trust. The workflow never installs an IPSW.
Device tests collect liveness, crash class, bounded output, and mutation
evidence. They do not claim a kernel read or write without a caller-selected
address or value and a repeatable oracle.

### Fast fallback when agents are unavailable

If the parallel runner is unavailable, the lead executes the same roles in
the same wave order. The evidence contract and verdict gates do not change.
Agent quota exhaustion is an execution constraint, not a security result.

## 2. Taste self-check

- Roles have disjoint questions.
- A pre-run and post-run tooling check surrounds every lead.
- At least two bounded review roles start before a new lead runs.
- Static facts and runtime receipts are separate.
- The local IPSW is reused.
- No firmware action is part of the workflow.
- Open leads remain open.
- The ledger records negative evidence without overstating it.

## 3. Suggestions for improvement

1. Add a small machine-readable manifest when the runner exposes stable job
   identifiers and artifact upload support.
2. Add a fixed report template for each role so adjudication can compare rows.
3. Keep device receipts append-only and tie each receipt to a build hash.

