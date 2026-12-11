# `dnnotify` kernel lifetime-race recheck — 24A446

<!--
[INPUT]: depends on the installed SPBYHelper `dnnotify` command, the
        24A446 MiPhone device session, and the static `_ipc_port_dnnotify`
        oracle band recorded in the kern-rw evidence chain.
[OUTPUT]: records the exact 30-second/4-thread device receipt and its
          kernel-R/W classification.
[POS]: device-result note for the H1 IPC lifetime branch. It separates a
       survived stress schedule from a kernel write primitive or a panic oracle.
-->

## Scope

MiPhone was tested in place on iOS 27.0.1 / build `24A446`, product
`iPhone14,6`, through the existing wired helper connection. The already-
installed helper ran as uid/euid/gid `501/501/501`. No iOS image was
installed. No flash, restore, update, reboot, or recovery transition was
requested or performed.

The target was the `_ipc_port_dnnotify` request-table walk. The helper's
declared oracle is a panic PC in `0xfffffff00a215e24`–
`0xfffffff00a215f18` on 24A446. A normal return or a survived stress run is
not a proof that the static lifetime issue is absent; it only classifies the
tested schedule.

## Exact command

```text
dnnotify 30 4 ring
```

## Device receipt

```text
mode=ring
oracle: panic PC static 0xfffffff00a215e24-0xfffffff00a215f18 (24A446)
        neighbouring 112507 band 0xfffffff00a21475c-0xfffffff00a21512c
run: TIMEOUT (30s cap)
owner: destroy-with-requests loops=1713935
cancel: ok=273364 fail=321512
register_ok=5141805
kern_return histogram (594876 calls):
  kr=0 count=273364
  kr=0xf count=321512
survived=yes (no kernel abort observed this run)
```

The `TIMEOUT (30s cap)` line is the helper's intentional worker bound, not an
SSH failure. The command returned normally, the helper remained reachable,
and no panic or reboot occurred during the arm. No controlled address/value
mutation, kernel-pointer disclosure, credential change, uid transition, or
arbitrary kread/kwrite oracle was observed.

## Verdict

This is a **clean negative for the exact 30-second/4-thread `ring` schedule**.
It does not disprove the static `_ipc_port_dnnotify` lifetime concern, close
other IPC request-table consumers, or establish that every producer and
callout path is unreachable. It supplies no arbitrary kernel read or write.

