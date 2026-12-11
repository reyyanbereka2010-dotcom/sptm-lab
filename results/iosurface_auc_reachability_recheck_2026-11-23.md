<!--
[INPUT]: depends on the already-installed SPBYHelper2 reachability probe,
         MiPhone iOS 27.0.1 / build 24A446, and the AUC candidate identified
         in the IOSurface selector-17 replacement analysis.
[OUTPUT]: records whether the AUC service can be opened from the uid-501
          container at any supported IOServiceOpen client type.
[POS]: device-result note for the IOSurface UAF replacement branch. It closes
       only AUC reachability and makes no kernel read/write claim.
-->

# AUC reachability recheck — clean negative

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
UID: `501/501/501`  
Device action: read-only service matching and open-type probing. No app install,
IPSW flash, restore, update, reboot, or new iOS image.

## Question

The IOSurface selector-17 replacement analysis listed the AUC user-client
family as a possible 0x148-sized reclaimer. This check asks whether the
uid-501 container can open the matched AUC service at any supported client type.

## Device receipt

Initial type-0 probe:

```text
AUC svc=0xbc13 open=0xe00002e2 close=n/a
```

Full type sweep:

```text
AUC svc=0xbc13 t0=0xe00002e2 t1=0xe00002e2 t2=0xe00002e2
    t3=0xe00002e2 t4=0xe00002e2 t5=0xe00002e2
    t6=0xe00002e2 t7=0xe00002e2
```

`0xe00002e2` is the open failure returned by the helper for every tested
client type. The matched service existed, but no AUC user-client connection
was obtained.

## Verdict

**Clean negative for uid-501 AUC reachability.** The AUC candidate cannot serve
as a device-side same-zone reclaimer from this sandbox under client types 0–7.
This removes that candidate from the current app-driven IOSurface replacement
set. It does not close the IOSurface selector-17 UAF itself, the remaining
in-flight allocator question, or the broader kernel R/W goal.

No kernel pointer, arbitrary read, arbitrary write, credential mutation, UID
transition, or privilege transition was observed.

