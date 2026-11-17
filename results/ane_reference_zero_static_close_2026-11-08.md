# ANE table-B reachability closure — 24A446

Date: 2026-11-08
Target: iPhone14,6/A15, iOS 27.0.1, build 24A446

## Static result

The two reachable H1x ANE 2022-dispatch overrides at `0xfffffff008a026ac`
(table A) and `0xfffffff008a028b0` (table B) both set the dispatcher reference
argument with:

```text
mov x6, #0
```

The generic 2022 dispatcher passes that value to each handler as the reference
argument. `ANE_DoProgramCreate` (`0xfffffff008a039e4`) tail-calls
`0xfffffff0089fca98`; that helper takes the two descriptor addresses from the
reference object (`[reference]` and `[reference+0x10]`) and uses them as the
inputs to the two `IOMemoryDescriptor` constructions. The user-provided
0x20-byte structure supplies only the required lengths (`0xd88` and `0xe8`);
it does not replace the null reference object.

Consequently, the observed `0xe00002c2` from selector 2 is expected: the
descriptor construction receives a null address before the program parser is
called. The table-B PIBMI path cannot be reached through the reachable H1x
client unless a separate state transition installs a non-null reference, and
the current selector surface contains no such transition.

## Refreshed openable-driver audit

The current 24A446 triage data was re-run locally:

```text
openable_audit.py: 298 selectors analyzed, 0 selectors with findings
openable_idxstore.py depth=4: 94 indexed stores, all in internal ANE/helper
state or fixed-size bookkeeping; no new app-tainted OOB store was identified.
```

## Verdict

This closes the ANE program-create/PIBMI route as an app-reachable kernel
read/write path on 24A446. It does not establish a kernel primitive or uid 0.
