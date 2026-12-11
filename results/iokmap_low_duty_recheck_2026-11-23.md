# iokmap H2 recheck — no map entered, lifetime oracle unresolved

<!--
[INPUT]: depends on the installed SPBYHelper2 `iokmap` command, MiPhone
         iPhone14,6 on iOS 27.0.1 / 24A446, and the static H2 panic-PC oracle.
[OUTPUT]: records the bounded H2 device attempt and separates a survived
          no-map run from a tested negative for IOSKMapper::free.
[POS]: device-result note for the CVE-2026-84495 H2 lifetime branch. It does
       not promote failed setup calls to proof that the race is absent.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
UID: `501/501/501`  
Device action: ran the already-installed helper. No app install, IPSW flash,
restore, update, reboot, or new iOS image was used.

## Exact command

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 45 run 'iokmap 10 1'
```

## Device receipt

```text
iokmap — H2 `IOSKMapper::free` teardown race (CVE-2026-84495)
oracle: panic PC static 0xfffffff00aa064c4-0xfffffff00aa065fc (24A446)
IOSurfaceRoot connections=4 types 0..15
run: TIMEOUT (10s cap)
map ok=0 fail=362179 head_reachable=0
unmap=0  connection_closes=260290 reopen_fail=0
survived=yes  (no kernel abort observed this run)
```

## Classification

| Question | Result | Grade |
|---|---|---|
| Did the helper survive the bounded attempt? | Yes. | Clean survival result. |
| Did the test reach a successful `IOConnectMapMemory64` mapping? | No. `map ok=0`, `unmap=0`, and `head_reachable=0`. | Setup-path negative only. |
| Did the test exercise the `IOSKMapper::free` mapped-lifetime race? | No, because no mapping was established. | Inconclusive; keep for later. |
| Did a kernel panic, controlled address/value change, or arbitrary R/W appear? | No. | Clean negative for observed R/W effects, not for H2 reachability. |

This run is **INCONCLUSIVE for the H2 lifetime lead**. It closes only the
exact setup cell in which four connections and types 0–15 produced no mapping.
It must not be described as a clean negative for `IOSKMapper::free`; a future
run needs a reachable mapping configuration before the teardown race is
tested.

