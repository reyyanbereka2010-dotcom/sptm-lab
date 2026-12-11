# IOSurface nonzero stale-field dereference regrade — kernel R/W still unresolved

<!--
[INPUT]: depends on the run-local `kc1` device receipt, its new panic report,
the iOS 27.0.1 / 24A446 MiPhone state, and the IOSurface selector-17 oracle
definition in the ReclaimA15 protocol.
[OUTPUT]: classifies the exact nonzero stale-field dereference and separates it
from a kernel-valued reclaim, an attacker-controlled pointer, and kernel R/W.
[POS]: evidence record for the IOSurface 112477 UAF-shaped branch. It regrades
one historical run and leaves the in-flight same-zone replacement branch open.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Harness: `com.example.iosurface-reclaim.miphone`  
Harness source: `main.reclaim.v5.m`, source SHA-256 recorded by the run as
`f0bbd7dde1ee2c782a82702e76fbed23a4a9b685c1e114835d213aa568be6de4`  
Device action for this regrade: no new device action. The receipt is from an
already completed run. No app install, IPSW flash, restore, update, or new iOS
image was used.

## Question

Does the earlier nonzero `RECLAIM-DEREF` establish a kernel pointer or a
kernel read/write primitive?

## Run provenance

The run was `kc1`:

```text
--mode race-spray --post-spray none --spray-dur 0
--exit-after 40 --tag kc1
```

The run-local build record says `stagedInflight=1`, `reclaimN=0`, and
`postKind=none`. The console explicitly records:

```text
no concurrent sprayer (postKind='none' sprayDur=0)
```

Therefore this receipt does not demonstrate a controlled same-type reclaimer.
It is useful as a baseline for the stale-field oracle, not as a reclaim-control
receipt.

## Panic evidence

The run created one new panic report:

`results/iosurface_reclaim_miphone_2026-11-18/devruns/kc1/panic-full-2026-11-19-212715.0002.ips`

The report contains:

```text
pc   = 0xfffffff037046014
lr   = 0xfffffff036a62060
x0   = 0x0000000137a607bc
far  = 0x0000000137a607c4
esr  = 0x0000000096000005
```

The oracle relationship is exact:

```text
far = x0 + 8
0x0000000137a607c4 = 0x0000000137a607bc + 8
```

The program counter and link register match the previously identified
IOSurface lock-site instruction pair. The panic backtrace names
`com.apple.iokit.IOSurface`, `com.apple.iokit.IOGPUFamily`, and
`com.apple.AGXG14P`.

## Address classification

The observed `x0` is not a kernel virtual address:

```text
x0 >> 48 = 0x0000
```

The same panic contains kernel text and zone addresses in the
`0xfffffff...` / `0xffffffe...` ranges. The nonzero value is therefore a
low, non-kernel address-valued stale field. `x7=0x0000000137a66b16` is in the
same low address region, which is consistent with user-space residue, but this
receipt does not by itself prove the allocator source of that residue.

Because `far` is the low value plus eight, the lock-site access faulted before
it reached a mapped kernel lock field. This run does not show a completed
condition write, a token mutation, or an observable kernel-side write effect.

## Verdict

**Clean positive for the nonzero stale-field dereference oracle.** The
selector-17 notification path reached the expected lock-site fault with a
nonzero field value, and the fault address exactly equals that value plus
eight.

**Clean negative for the kernel-R/W claim in this run.** The value is not a
kernel pointer, there is no controlled replacement object, and the fault does
not demonstrate an arbitrary kernel read, arbitrary kernel write, KASLR leak,
credential mutation, UID transition, or privilege transition.

This result also regrades the historical label `RECLAIM-DEREF`: it is valid as
the protocol's nonzero-oracle classification, but it must not be promoted to
`RECLAIM-DEREF-KERNEL` or to a completed write primitive. The absence of a
concurrent sprayer means the run cannot attribute the value to an attacker
controlled same-zone replacement.

## Existing receipt sweep

A bounded search across the IOSurface run receipts and the prior regrade notes
found no actual `RECLAIM-DEREF-KERNEL` receipt and no high-address
`x0_top16` marker. The sole text match for `RECLAIM-DEREF-KERNEL` is the
protocol's definition table. The two nonzero JSON receipt lines in the device
runner logs are the same two low-address values already documented elsewhere;
the `kc1` line is duplicated in the aggregate `i3` log and is not an
independent run.

This sweep found no existing kernel-valued `+0xd8` positive that would change
the verdict above.

## Remaining lead

The in-flight selector-17 branch remains open. A meaningful next positive
would require run-local evidence that a replacement `client+0xd8` contains a
mapped kernel address, or an independent observable effect from the lock's
condition write. The 2026-11-23 inflight-0 control and eight-client ring are
not substitutes for that test because they stopped the async workers before
closing the victim.

The persistent objective remains **no arbitrary kread, arbitrary kwrite, or
kernel PC demonstrated**.

## Evidence

- Run log: `results/iosurface_reclaim_miphone_2026-11-18/devruns/kc1/devrun.log`
- Console: `results/iosurface_reclaim_miphone_2026-11-18/devruns/kc1/console.log`
- New-panic list: `results/iosurface_reclaim_miphone_2026-11-18/devruns/kc1/panics_new.txt`
- Protocol: `results/iosurface_reclaim_miphone_2026-11-18/PROTOCOL.md`
- Prior classification history: `results/recreate_2026-11-18/STATUS-2026-11-19.md`

