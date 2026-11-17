# External IPC UAF cross-check — MiPhone / 24A446

Date: 2026-11-08  
Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446

## External claim checked

The current `Ping-2o/duper-cves` HEAD (`a063f89`) identifies the 27.2
`ipc_port` request-table validation wave as the strongest shape match for the
112507/112474 kernel-UAF family. Its receipt describes three pre-fix shapes:

- unchecked request-table type lookup;
- free-path OOB read/write after a discarded bounds result; and
- mark-path read-modify-write through a saved request-table index.

The external repository does not ship the referenced `k_ipc1_racer.c`; it ships
the analysis receipt only. Its source build is also 24A435/24B115, not this
phone's 24A446/24B119 pair.

## Local 24A446 comparison

The local kernel contains the matching request-table family. The local disasm
pins the free-path handler at `0xfffffff00a215050`, with 13 callers, and the
alloc sibling at `0xfffffff00a21475c`. The local static caller audit shows the
`ie_request` value is read from kernel object fields and is normally cleared or
allocated under the space/port locking protocol; no attacker-controlled index
producer was identified.

## Device evidence

The corrected MiPhone harness already exercised the only plausible producer
race:

```text
ipc1race 30 6: 43 table-growth windows, 9,721,301 allocations,
          1,592,915 registrations, survived, uid=501
ipc1race 60 8: 9 table-growth windows, 25,270,100 allocations,
          2,289,483 registrations, survived, uid=501
ipclong 2 4000 4: 389 rounds, 5,400/5,400 successes per round,
                   survived, uid=501
```

No kernel abort, helper loss, credential mutation, kernel read/write, or
privileged identity transition was observed. MiPhone is currently unavailable
to the host, so no additional device run can be issued from this state.

## Verdict

The external receipt corroborates the local **static** request-table defect
shape, but it does not turn it into a working primitive on A15. The producer
race remains unpinned after the bounded live runs, and the stores are not an
arbitrary write even if reached. This cross-check therefore adds no kernel
read/write or uid-0 result; it closes the external-repo claim as a hardware-
and-trigger-dependent lead for the current MiPhone state.
