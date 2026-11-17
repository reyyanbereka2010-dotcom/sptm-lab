# Workstream A IOAccessory follow-up — no app-openable path

Date: 2026-11-08  
Device: iPhone14,6 / A15 t8110 / iOS 27.0.1 / 24A446

## Static clarification

The Workstream-A row at `0xfffffff0098bd7f8` is in
`IOAccessoryManager` function `0xfffffff0098bd6c0`. The apparent indexed
dispatch is the `IOAccessoryDock9Pin` vtable at
`0xfffffff007fccd30`; the relevant entries resolve to ordinary virtual
methods at:

```text
vtable + 0x0e0 -> 0xfffffff00a92f0ec
vtable + 0x1b0 -> 0xfffffff00a92d020
vtable + 0x1d8 -> 0xfffffff00a92c5d8
```

The preceding call also uses the same object/vtable chain. The selector is
therefore not a raw user-controlled table index; the static resolver's
`indexed_table` classification is a vtable-shaped false positive caused by
post-indexed loads.

## Live reachability

The repository helper ran:

```text
selsweep svc=IOAccessoryManager pats=4 secs=20
IOAccessoryManager: cannot open (t0..t3)
total calls: 0
```

A complete `ioscensus` then walked 1,075 IOService instances and found 32
openable `(class,type)` pairs. No IOAccessoryManager, IOAccessory*,
Dock9Pin, or related accessory user-client class was present in the
openable list. The helper stayed alive.

## Verdict

This row does not currently provide an app-reachable selector or a new
kernel write/credential path on 24A446. It is closed as a live privilege-
escalation lead; the remaining unresolved work requires a different
openable surface or a demonstrated kernel memory primitive.
