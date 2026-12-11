# Growth-shaped ipcrace — userland cannot grow the request table (4 slots max)

<!--
[INPUT]: JBApp/KRWRepeat.swift `KRWIpcRace` grow/growmix modes (new), device 24A446.
[OUTPUT]: this receipt — the growth route is closed by measurement, not by argument.
[POS]: round-33 — answers the round's instruction and removes the last mechanism that
       could have made the ipc OOB reachable from an app.
-->

Date: 2026-11-28
Device: MiPhone `<DEVICE_UDID_14_6>`, iOS 27.0.1 `24A446`, uid 501.
Operations: Mach port allocation, notification requests, sends, destroys. No write.

## 1. What was built

`ipcrace grow|growmix` in `JBApp/KRWRepeat.swift`:

- allocate N **long-lived** ports (kept alive for the whole run),
- on each port, arm up to `slots` notification requests with **distinct msgids**
  (`MACH_NOTIFY_FIRST + m`), counting accepted vs rejected,
- sender threads hammer exactly those ports (100 ms send timeout),
- tear everything down at the end.

A request table that grows would show `maxSlotsOnOnePort > 4`; the count of accepted
msgids per port is the direct evidence.

## 2. Result [O]

```text
ipcrace grow    : ports=64  slots/port=64  armed=256   rejected=3840   maxSlotsOnOnePort=4  tornDown=64
ipcrace growmix : ports=512 slots/port=128 armed=2048  rejected=63488  maxSlotsOnOnePort=4  tornDown=512
```

**Exactly four request slots are accepted per port; every further msgid is rejected.**
Those four are the standard notification kinds (port-deleted, dead-name, no-senders,
send-possible). No run produced `maxSlotsOnOnePort > 4`, so `ipc_port_request_grow` is
never reached from userland, and no panic occurred (device alive after both runs).

## 3. Consequence

- The growth-shaped trigger is **structurally unavailable**: an app cannot make a port's
  request table exceed four entries, so the capacity can never be contradicted by a
  user-driven slot count.
- Combined with the earlier evidence — 1,000,000 churn iterations with no anomaly, and the
  KDK naming showing the index rides an argument through `_ipc_right_copyin` in the kmsg
  copyin path — the ipc request-table OOB write is **not reachable deterministically from
  an app on this build**, and its race reading has no remaining userland mechanism.
- The code defect stays real and both-build verified (`0xa2150e0/0xa2150e8/0xa2150ec` vs the
  27.2 gate at `0xa25517c`); what is absent is any way to violate its precondition from the
  container.

## 4. State

`address_select_implemented` stays `[]`. No store has been driven. The device harness is
healthy, `ipcrace` now has five modes (`sp`, `dead`, `mix`, `grow`, `growmix`).

## 5. Reproduce

```sh
bash lab/krw_build.sh /tmp/krw_out5
xcrun devicectl device install app --device <DEVICE_UDID_14_6> /tmp/krw_out5/dd/Build/Products/Release-iphoneos/VTDraw.app
xcrun devicectl device process launch --terminate-existing --device <DEVICE_UDID_14_6> com.sptm-lab.SPBYHelper2 -- -startHelper
python3 lab/spby_remote.py run "ipcrace 1000 grow 2 64 64" --host 127.0.0.1
```
