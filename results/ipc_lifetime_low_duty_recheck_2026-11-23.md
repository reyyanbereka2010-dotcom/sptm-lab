# IPC lifetime leads — low-duty device cells survived cleanly

<!--
[INPUT]: depends on the installed SPBYHelper2 IPC1 and dnnotify commands,
         MiPhone iPhone14,6 on iOS 27.0.1 / 24A446, and the static panic-PC
         oracle ranges for the two candidate families.
[OUTPUT]: records bounded 10-second/one-thread device receipts for IPC1 and
          dnnotify and their exact schedule-level classifications.
[POS]: device-result note for the lower-duty continuation after the full IPC1
       arm was terminated by a helper CPU resource limit.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
UID: `501/501/501`  
Device action: ran the already-installed helper. No app install, IPSW flash,
restore, update, reboot, or new iOS image was used.

## Exact commands

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 45 run 'ipc1race 10 1'
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 45 run 'dnnotify 10 1'
```

## Device receipts

```text
ipc1race 10 1
  table_size=256 in_use=207 headroom=49 → start burst=177
  run: TIMEOUT (10s cap, workers stopped)
  entry-table grows completed=60 rounds=136 final_size=68266
  alloc: ok=64 fail=0
  notify: register_ok=7047560 cancel_ok=7047560
  sparm: arm_rounds=4884 {0x10000004:4884}
  kern_return histogram (7052444 notify calls): kr=0 count=7052444
  survived=yes

dnnotify 10 1
  run: TIMEOUT (10s cap)
  owner: destroy-with-requests loops=2739392
  cancel: ok=130653 fail=164361
  register_ok=8218176
  kern_return histogram (295014 calls):
    kr=0 count=130653
    kr=0xf count=164361
  survived=yes
```

The IPC1 oracle range was `0xfffffff00a214000–0xfffffff00a216000`. The
dnnotify oracle range was `0xfffffff00a215e24–0xfffffff00a215f18`. Neither
run produced a panic, reboot, helper loss, controlled address change, value
mutation, credential change, or UID transition. Both commands exited normally
with a receipt.

## Classification

| Lead | Exact cell | Result | Grade |
|---|---|---|---|
| IPC1 request-table grow race | 10 seconds, 1 thread, 60 grows, 7,052,444 notify calls | Survived with normal `kr=0`; oracle did not fire. | Clean negative for this schedule. |
| `dnnotify` request-table lifetime race | 10 seconds, 1 thread, 2,739,392 owner loops, 8,218,176 registrations | Survived with `kr=0`/`kr=0xf`; oracle did not fire. | Clean negative for this schedule. |
| Arbitrary `kread` or `kwrite` | Neither receipt reports an address/value effect. | No R/W primitive observed. | Clean negative for these cells. |

These are schedule-level clean negatives. They do not close the broader IPC1
or dnnotify reachability question: the full 45-second/4-thread IPC1 arm was
inconclusive because iOS killed the helper for CPU overuse before its receipt.
The exact full-arm resource-fatal evidence is in
`results/ipc1race_resource_fatal_recheck_2026-11-23.md`.

