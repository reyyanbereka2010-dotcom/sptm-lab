# IOGameController delta attribution — 2026-11-09

Target: iPhone SE (3rd generation), `iPhone14,6` / A15 / iOS 27.0.1
(`24A446`), with comparisons against `24B119` and the later local
`24C5037i` kernelcache.

## Verdict

The apparent IOGameController bounds candidate is **not a 24A446→24B119
security fix**. It came from the separate `24B119→24C5037i` scan. The
24A446→24B119 scan returns zero candidate functions for
`com.apple.iokit.IOGameControllerFamily` (`673` functions in each build,
`0` added-guard candidates).

Confidence: **High**.

## Attribution and code shape

The later-build-only row is:

```text
24B119:  0xfffffff0099f56cc  (34 instructions)
24C5037i:0xfffffff009abd3c8  (41 instructions)
```

The 24B119 body calls an internal object method and returns after constructing
a small stack-local structure. The 24C5037i body instead checks
`[object+0x98] <= 10`, checks a state byte at `[object+0x9c]`, and otherwise
dispatches through an authenticated internal vtable slot at `+0x2f0`; its
`b.hi` and `brk` are therefore a later-build state/index guard, not evidence
of an unchecked 24A446 user-controlled index.

The actual 24A446 IOGameController dispatch table found by the repository
triage has three entries:

```text
table: 0xfffffff008006510
sel 0: 0xfffffff0099c4ad0  scalarIn=0 structIn=0 scalarOut=1 structOut=0
sel 1: 0xfffffff0099c4bb8  scalarIn=0 structIn=0 scalarOut=0 structOut=0
sel 2: 0xfffffff0099c4c58  scalarIn=0 structIn=0 scalarOut=0 structOut=0
```

Selector 0's visible store is `str x8, [x9]`, where `x9` is loaded from the
framework-provided output object at `client+0x48` after internal object and
status checks. It is an output/result slot, not an attacker-supplied kernel
address. Selectors 1 and 2 do not expose a caller-sized copy or a
caller-controlled indexed destination in the inspected bodies.

## Reachability and device decision

No 24A446→24B119 delta remains to validate on MiPhone. The existing
app-openable driver audit covers 36 tables/298 selectors, but this attribution
does not establish that IOGameController is in that live set. A device call
would add no evidence for the target-build question and was not run.

This lead is closed as a kernel read/write candidate. It does not establish a
memory corruption condition, pointer disclosure, kread, kwrite, or a path to
uid 0.

## Reproduction commands

```text
venv/bin/python lab/kc/kext_delta_scan.py --kext IOGameControllerFamily --top 20 --min-added 1 --json /tmp/iogame_a446_b119.json
venv/bin/python lab/kc/func_dump.py lab/kc/kernel-24B119.decompressed 0xfffffff0099f56cc --no-strings
venv/bin/python lab/kc/func_dump.py lab/kc/kernel-24C5037i.decompressed 0xfffffff009abd3c8 --no-strings
```

