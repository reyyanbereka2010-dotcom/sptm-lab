# IPC1 grow-race recheck — helper CPU resource fatal, kernel oracle unresolved

<!--
[INPUT]: depends on the installed SPBYHelper2 diagnostic helper, MiPhone
         iPhone14,6 running iOS 27.0.1 / 24A446, the 24A446 IPC1 static
         oracle, and the 24B119 comparison kernel.
[OUTPUT]: records the exact 45-second IPC1 device attempt, the process-level
          termination evidence, and the resulting unresolved kernel-oracle
          classification.
[POS]: device-result note for the G1/G2 IPC request-table branch. It keeps a
       helper resource kill separate from a kernel panic, clean negative, or
       arbitrary kernel R/W result.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Device action: ran the already-installed helper. No app install, IPSW flash,
restore, update, reboot, or new iOS image was used.

## Exact command

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 120 run 'ipc1race 45 4'
```

The SSH channel closed before the helper emitted its normal IPC1 receipt. The
helper was then unreachable until the already-installed app was relaunched.

## Device-side termination evidence

CoreDevice copied a new report:

```text
/tmp/coredev-crash.P5IyYi/VTDraw.cpu_resource_fatal-2026-11-23-013104.ips
```

The report identifies the same installed helper and build:

```text
OS Version:       iPhone OS 27.0.1 (Build 24A446)
Command:          VTDraw
Identifier:       com.sptm-lab.SPBYHelper2
Event:            cpu usage
Action taken:     Process killed
CPU:              48 seconds cpu time over 58 seconds (83% cpu average), exceeding limit of 80% cpu over 60 seconds
```

The heaviest stack remained inside the helper's dispatch work while the
IPC1 arm was active. The report is a process resource-fatal report, not a
`panic-full` kernel report. The existing
`panic-full-2026-11-23-003726.0002.ips` predates this arm and was not counted
as an IPC1 result.

The already-installed helper was relaunched with:

```text
xcrun devicectl device process launch \
  --device <DEVICE_UDID_14_6> \
  --terminate-existing com.sptm-lab.SPBYHelper2 -- -startHelper
```

It answered again as `uid=501`, and `devicectl` continued to report MiPhone as
available and paired.

## Static comparison of the targeted write shape

The 24A446 site contains computed-index stores, but the site alone does not
prove an app-controlled destination or value:

```text
24A446 0xfffffff00a2150c4  add  x12, x8, x10, lsl #4
24A446 0xfffffff00a2150e8  str  w11, [x12, #8]
24A446 0xfffffff00a2150ec  str  xzr, [x12]
24A446 0xfffffff00a21510c  str  xzr, [x8]
24A446 0xfffffff00a215110  str  w2, [x8, #8]
```

The corresponding 24B119 function adds an upper-bound branch before the
computed index and routes the invalid case to `brk #0xbffc`:

```text
24B119 0xfffffff00a2550b0  cmp  x8, x11
24B119 0xfffffff00a2550b4  b.hi #0xfffffff00a255100
24B119 0xfffffff00a2550b8  mov  w10, w2
24B119 0xfffffff00a2550bc  add  x8, x9, x10, lsl #4
...
24B119 0xfffffff00a255108  adrp x8, #0xfffffff007c7b000
24B119 0xfffffff00a255110  brk  #0xbffc
```

This confirms the patch shape and the 24A446 static write sink. It does not
turn the interrupted device attempt into a demonstrated `kwrite`.

## Classification

| Question | Result | Grade |
|---|---|---|
| Did the 45-second IPC1 arm complete its kernel oracle receipt? | No. The helper was killed by the CPU resource limit first. | Inconclusive; keep for later. |
| Did the arm produce a new kernel panic in the copied logs? | No `panic-full` attributable to this arm was observed. | Clean negative for an observed kernel panic in this run; not a reachability proof. |
| Did the arm demonstrate a controlled kernel address or value change? | No. There was no receipt, address delta, mutation, or privilege transition. | Clean negative for demonstrated R/W in this run. |
| Does the 24A446 site contain a computed-index store shape? | Yes. | Static write-shape positive only. |
| Does 24B119 add an upper-bound check and assertion path? | Yes. | Static patch confirmation. |

The exact 45-second/4-thread device attempt remains **INCONCLUSIVE for the
IPC1 kernel oracle** because the helper's CPU limit terminated the process
before the oracle receipt. It is **not** a clean IPC1 negative and it is **not**
a kernel R/W positive. The shorter two-second/one-thread receipts remain
clean survival negatives for their exact bounded cells. A later device run
needs a lower-duty or bounded campaign that stays below the helper resource
limit before it can decide IPC1 reachability.

