# IMF `imfrace5b` rotating bridge recheck — clean gate negative

<!--
[INPUT]: depends on the already-installed SPBY Helper, MiPhone's 24A446 device
state, and the existing `imfrace5b` selector harness.
[OUTPUT]: records the bounded rotating bridge-profile receipt and its oracle
classification for the IOMobileFrameBuffer race lead.
[POS]: device-result record for the 112459 investigation. It closes only this
selector-order shape and leaves the broader race and kernel-R/W objective open.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Device action: launched the already-installed helper through the paired USB
connection. No app install, IPSW flash, restore, update, or new iOS image.

## Run

The existing helper was reached through the already-running USB `iproxy`
listener. The bounded command was:

```text
imfrace5b 200 AppleCLCD2 4 90 rotate
```

The `rotate` profile changes the order of the bridge selectors across rounds.
It exercises the existing 4-to-7-to-8-to-sel-5 setup, then bridge selectors
20, 6, and 12, followed by sel15. It does not write kernel memory or alter
device credentials.

## Receipt

```text
imfrace5b: 200 round(s), AppleCLCD2, bursts/round=4, profile=rotate
  sel5 ok/fail: 400/0
  bridge sel20 ok=0 kr: 0xe00002bc=7 0xe00002c2=1593
  bridge sel6 ok=1 kr: 0x00000000=1 0xe00002e3=1599
  bridge sel12 ok=1600 kr: 0x00000000=1600
  sel15 ok: 0
  sel15 kr histogram: 0xe00002bc=1600
  uid=501 — survived (no panic this window)
```

## Classification

This is a **clean negative for the rotating bridge-selector shape**:

1. Both connections completed sel5 setup in every round (`400/0`).
2. Sel15 never reached a successful call. All 1,600 attempts returned
   `0xe00002bc`.
3. Sel12 completed successfully in all 1,600 bridge calls, so the helper did
   exercise the bridge loop rather than stopping at setup.
4. Sel20 stayed in its expected error classes, and sel6 succeeded once before
   returning `0xe00002e3` for the remaining calls.
5. The process remained uid 501 and the device stayed alive. No panic, reboot,
   non-null reclaimed object, kernel pointer, read primitive, write primitive,
   credential change, or UID transition appeared.

The result is a **gate negative**, not evidence that the IOMobileFrameBuffer
race is impossible. The race oracle requires a reachable successful sel15/20
operation; this profile did not arm that oracle. The earlier fixed-order bridge
profiles reached the same sel15 gate result. The broader 112459 lead therefore
remains an unresolved reachability/state question, while this rotating order is
closed as a clean negative.

## Kernel R/W status

No arbitrary `kread`, arbitrary `kwrite`, attacker-selected kernel address,
attacker-selected kernel value, KASLR leak, or privilege transition was
demonstrated. The IOSurface 112477 consumer remains the best write-shaped
static lead, but its same-type reclaim and consumer-side replacement oracle are
still open. The bounded decmpfs disclosure remains a separate read-side
positive and is not an arbitrary read.

