# copyout anchoring attempts — both routes measured, neither yields an anchor

<!--
[INPUT]: lab/kc/indirect_calls.py slot decoder (2,142 kext-imported targets);
         macOS kernel.release.t8142 `_copyout` profile (930 insns);
         the endpoint candidates from endpoint_anchor_probe.py.
[OUTPUT]: lab/kc/copy_anchor.py + lab/tmp_work/copy_anchor_24A446.json.
[POS]: records why copyout/copyin/uiomove still cannot be named on 24A446, so
       the next round does not repeat a method that is now measured.
-->

Date: 2026-11-28

## Route 1 — are the endpoint candidates even exported to kexts?

`copyout`/`copyin` are exported, so if an openable kext bound them the address
would appear in that kext's GOT slots. Checked against the 437 targets resolved
from the 12 openable kexts:

```text
distinct kext-imported targets: 437
copyout   candidates 0xfffffff00a73866c / a34120c / a4ee148 -> none present
copyin    candidates 0xfffffff00a7358ac / a9373f4 / a537840 -> none present
copyinstr candidates 0xfffffff00a3acec0 / a3065f0 / a834760 -> none present
```

These kexts do not import the copy endpoints at all, so the import route cannot
confirm or refute the candidates.

## Route 2 — rank every kext-imported target against the macOS profile

Decoded the GOT slots of all **256** kernelcache filesets: **2,142** distinct
imported targets. Ranked by importer count and by cosine against macOS
`_copyout`'s mnemonic histogram:

```text
importers   target                cosine
241         0xfffffff00a8b4f9c    0.947
241         0xfffffff00a8b5b24    0.924
241         0xfffffff00a8b85e0    0.924
236         0xfffffff00a8b5144    0.942
191         0xfffffff00a9228ac    0.956
```

The top of this list is the IOKit core (`OSMetaClass`, `IOLog`) — functions every
kext binds. Cosine cannot separate them from a copy routine: a function whose
operand-shape similarity to macOS `copyout` was **0.054** already scored cosine
0.975 in the earlier probe. Importer count is a measure of how generic a function
is, not of what it does, so the ranking is unusable as an anchor.

## Route 3 — copyio fault-handling registry: not attempted

The proposal is to locate the table that registers copyin/copyout fault recovery
and read the four addresses out of it. No description of that table's layout
exists in this repo, and the image is stripped, so building it would mean guessing
field offsets. Guessing an address and then registering it as a backend is exactly
the failure mode the capability gate exists to prevent, so the route was left
untried rather than faked.

## Result

- `copyout`/`copyin`/`uiomove`: **still unanchored** on 24A446.
- `address_select_implemented` stays empty; nothing registered.
- `write64` refuses with no store issued (device, `24A446`, gate MATCH).

## Reproduce

```sh
~/pwnenv/bin/python lab/kc/copy_anchor.py --top 10 --json lab/tmp_work/copy_anchor_24A446.json
```
