# `ipc1race site4` mode validation — fallback to default grow path

<!--
[INPUT]: depends on the installed SPBYHelper `ipc1race` command and the
        24A446 MiPhone device receipt.
[OUTPUT]: records whether the current helper exposes a distinct Site-4 device
          mode and preserves the exact receipt when the mode falls back.
[POS]: harness-validation note for the IPC request-table branch. It prevents
       the default grow schedule from being mislabeled as Site-4 coverage.
-->

## Exact command

```text
ipc1race 30 4 site4
```

## Receipt

The helper printed `mode=grow`, not `mode=site4`. The supplied mode therefore
did not select a distinct Site-4 carrier in the installed build.

```text
seeded live pool=64
table_size=68266 in_use=193 headroom=68073 -> start burst=68201
run: TIMEOUT (30s cap, workers stopped)
entry-table grows completed=0 rounds=254 final_size=68266
alloc: ok=9185624 fail=0
notify: register_ok=5163283 cancel_ok=5159150
sparm: arm_rounds=25636 {0x10000004:25636}
kern_return histogram (5191311 notify calls):
  kr=0 count=5188919
  kr=0xf count=2392
survived=yes
```

The receipt is a clean negative for the exact default grow schedule that was
actually run: no panic, reboot, helper loss, mutation oracle, or privilege
transition occurred. It is **not** evidence for or against a distinct Site-4
device schedule. The Site-4 mode remains an open harness item until a helper
build with an explicit mode is available or the existing implementation is
decoded sufficiently to identify another selector that reaches that consumer.

No arbitrary kread or kwrite was demonstrated.

