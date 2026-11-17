# App-openable driver audit recheck — iOS 27.0.1 / 24A446

Date: 2026-11-09  
Target: iPhone14,6 (iPhone SE 3rd generation), A15/T8110, iOS 27.0.1 build
24A446  
Scope: static recheck of the app-openable IOKit dispatch surface, with emphasis
on indexed stores and user-buffer geometry. This is a read-only analysis; no
payload, credential mutation, or kernel-memory primitive was constructed.

## Inputs and tooling

The analysis used the repository's clean-room kernelcache tools against:

```text
results/kctriage_all_24A446.json
lab/kc/kernel-24A446.decompressed
```

The system Python lacked Capstone, so the repository virtual environment was
used explicitly:

```text
venv/bin/python lab/kc/openable_idxstore.py \
  results/kctriage_all_24A446.json --depth 4 --ctx 8 \
  --json /tmp/openable_idx_24A446.json

venv/bin/python lab/kc/openable_audit.py \
  results/kctriage_all_24A446.json --depth 4 \
  --json /tmp/openable_audit_24A446.json

venv/bin/python lab/kc/openable_audit.py \
  results/kctriage_all_24A446.json --depth 8 \
  --json /tmp/openable_audit_24A446_d8.json
```

## Results

### Indexed-store scan

The depth-4 scan produced 94 indexed-store rows. All 94 belong to
`com.apple.driver.AppleH11ANEInterface`; no other kext in the configured
app-openable set produced a row.

The rows are internal ANE state/table stores. The scan alone does not prove
that every index is safe, so these rows were followed by the declared-buffer
audit below.

### Declared-buffer and taint audit

Both depth-4 and depth-8 runs analyzed 36 openable-kext dispatch tables and
298 selectors. Both produced zero findings:

```text
depth 4: selectors analyzed=298, selectors with findings=0
depth 8: selectors analyzed=298, selectors with findings=0
```

The audit did not find a user-indexed store, a variable-size store whose index
was derived from the declared input/output size, or a store whose computed end
exceeded the declared user buffer under the tool's interprocedural model.

This is negative static evidence, not a proof that the kernel has no bug. It
does not cover unmodeled indirect behavior, privileged-only paths, hardware
microcode, or logic bugs that do not manifest as the audited store/copy
patterns.

## Relation to the remaining ANE map lead

The older WS-B inventory ranked ANE `clientMemoryForType` as a static-unknown
candidate. That lead is closed by the later repository record in `STATUS.md`
(§212): the required `UC+0x188` descriptor table is not populated by an
app-reachable selector, and the on-device `anemapio 20` run returned
`kIOReturnBadArgument` for every tested type. Therefore this static recheck
does not justify another mapping probe or a new MiPhone campaign.

## Verdict

No new app-reachable kernel read/write candidate was found in this frontier.
The current evidence remains:

```text
kernel read backend: NONE
kernel write backend: NONE
uid/euid/gid: 501/501/501
```

The next useful work requires a genuinely new reachable code path or new
version-specific input, not more repetitions of the already-closed ANE map and
indexed-store probes.
