# App-openable external-method recheck — A15 / 24A446

## Scope

This is an independent rerun of the repository's two static checks over the
current A446 external-method inventory. It is a read-only audit: no malformed
kernel state, credential mutation, crash pressure, or device test was used.

Inputs:

```text
results/kctriage_all_24A446.json
lab/kc/kernel-24A446.decompressed
```

Commands:

```text
venv/bin/python lab/kc/openable_audit.py results/kctriage_all_24A446.json --depth 8 --json /tmp/openable_audit_24A446_current.json
venv/bin/python lab/kc/openable_idxstore.py results/kctriage_all_24A446.json --depth 8 --ctx 8 --json /tmp/openable_idx_24A446_current.json
```

## Results

The audit rebuilt the global function-start index and analyzed 36 openable
tables / 298 selectors. It reported:

```text
selectors analyzed: 298
selectors with findings: 0
```

The indexed-store scan reported 154 reachable indexed stores. Every row was
in `com.apple.driver.AppleH11ANEInterface`; no other app-openable kext
produced a row. The scan is intentionally broader than the declared-buffer
audit, so its ANE rows are candidates for interpretation, not automatic bugs.

The rows include internal zeroing loops, ring/table updates, and object-local
state stores. They do not by themselves establish a user-indexed destination,
an input-size-derived out-of-bounds store, or an arbitrary kernel address/value
pair. The depth-8 declared-buffer audit found no such pattern across the
complete app-openable set.

## Decision

This independently rerun does not expose a new small app-reachable sink. The
ANE mapping/lifetime lead is already closed by the later repository evidence
that its descriptor table is not populated by app-reachable selectors, so no
new MiPhone probe is justified from these results. The remaining KRW state is
unchanged: no verified arbitrary kernel read or write.

