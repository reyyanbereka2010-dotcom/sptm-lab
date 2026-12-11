<!--
[INPUT]: depends on the installed SPBYHelper2 IPC1 probe, MiPhone on iOS
        27.0.1 build 24A446, and the read-only port-table receipt.
[OUTPUT]: records the bounded Site-2 request-table grow-race schedule and its
          device oracle result.
[POS]: device receipt for one IPC producer schedule. It does not promote the
       static Site-2/Site-4 write shape to arbitrary kernel write.
-->

# IPC1 Site-2 20-second/2-thread recheck — 2026-11-23

## 1. Core implementation

The existing installed SPBYHelper2 ran the bounded IPC1 `site2` arm on MiPhone
over USB. No app build, install, iOS flash, restore, update, reboot, or
recovery transition was performed.

The preflight command was:

```text
portcount
```

It reported `table_size=170`, `in_use=118`, `headroom=52`, and
`burst_needed=180`.

The device command was:

```text
ipc1race 20 2 site2
```

The helper reported:

- 60 entry-table growth rounds, with a final table size of `68266`;
- 64 allocation successes and zero allocation failures;
- 18,140 `sparm` arm rounds, all `0x10000004`;
- 1,244,610 Site-2 carrier arms over 207,435 rounds;
- 1,227,613 slot arms, 1,289,451 slot cancels, and 205 stale names;
- 18,140 notify calls with `kr=0`;
- `survived=yes` and no panic or helper loss.

The helper timed out at its intentional 20-second bound and stopped its
workers normally. The target oracle was the 24A446 panic-PC range
`0xfffffff00a214000–0xfffffff00a216000`.

## 2. Taste self-check

This is a clean negative for the exact 20-second/2-thread `site2` schedule:
the device stayed alive, the helper returned a normal receipt, and no
controlled address/value change or privilege transition was observed. It does
not close the broader device reachability/oracle question. The host-side
`ie_request` producer invariant is separately closed for the reviewed 24A446
writers. In particular, the receipt shows no notify registrations in this
arm, so it is not evidence that every normal notification path exercised the
Site-2/Site-4 index input. The static `0xfffffff00a215050` store remains a
write-shape positive only.

Evidence from the same USB session:

```text
portcount: table_size=170 in_use=118 headroom=52
burst_needed: 180 ports to reliably trigger grow

ipc1race 20 2 site2
  table_size=256 in_use=183 headroom=73 -> start burst=201
  entry-table grows completed=60 rounds=281 final_size=68266
  notify: register_ok=0 cancel_ok=0
  sparm: arm_rounds=18140 {0x10000004:18140}
  site2 carrier: arms=1244610 rounds=207435 slot_arm=1227613
    slot_cancel=1289451 stale_name=205
  kern_return histogram: kr=0 count=18140
  survived=yes
```

## 3. Suggestions for improvement

Keep this schedule closed. The next IPC device arm should change the producer
state or notification-carrier construction, not merely repeat the same
20-second/2-thread cell. Any future positive needs a new panic receipt,
controlled mutation, or equivalent kernel-owned state oracle; normal `kr=0`
results are not a write primitive.

