<!--
[INPUT]: depends on the installed SPBYHelper2 IPC probes, MiPhone on iOS
        27.0.1 build 24A446, and the existing 24A446 IPC static audit.
[OUTPUT]: records fresh low-water and high-water IPC device schedules,
          their kernel-oracle results, and the remaining reachability gap.
[POS]: device receipt for the IPC branch of the kern-rw investigation. It
       separates exact-schedule negatives from the unresolved producer path.
-->

# IPC device matrix — fresh helper and high-water recheck — 2026-11-23

## 1. Core implementation

Target: MiPhone, iPhone SE (3rd generation), iPhone14,6 / A15, iOS 27.0.1,
build `24A446`. The existing installed `com.sptm-lab.SPBYHelper2` ran as
uid/euid/gid `501/501/501` over the USB tunnel. The helper was relaunched
between the font/PDF work and the low-water IPC arm. No app build, install,
iOS flash, restore, update, reboot, or recovery transition was performed.

The device remained connected and booted. `krwprep status` after the matrix
reported:

```text
target proof: CLOSED until a controlled address change is observed
kread backend: NONE
kwrite backend: NONE
uid=501 euid=501 gid=501
self vm_read_overwrite kr=0x0 bytes=16
```

### Fresh low-water grow arm

After relaunching the existing helper, `portcount` reported:

```text
table_size=256 in_use=162 headroom=94
burst_needed=222
```

The device command was:

```text
ipc1race 12 2
```

The installed helper used its default `mode=grow` path. It completed 60
entry-table growth rounds and reached a final table size of `68266`. It made
`7,444,925` successful register operations and the same number of cancels;
the `sparm` arm ran `11,272` rounds, all with selector `0x10000004`. The
kernel-return histogram contained `7,456,197` `kr=0` results. The helper
stopped at its intentional 12-second cap and reported `survived=yes`.

This is the useful low-water control: the table did grow, the notification
producer ran at high volume, and the process survived without a panic, a
kernel-owned mutation marker, a privilege change, or a caller-selected
address/value result.

### Request-carrying Site-2 arm

The device command was:

```text
ipc1race 12 2 site2
```

At the time of this arm the task table was already at `68266` entries with
`195` in use. The table did not grow during the 12-second run. The helper
reported `11,837` `sparm` arm rounds, all `0x10000004`, and the Site-2
carrier reported `832,836` arms over `138,806` rounds. Its slot counters were
`752,276` arms, `793,461` cancels, and `113` stale names. All `11,837`
kernel calls returned `kr=0`, and the helper survived.

The Site-2 carrier therefore ran, but this receipt contains no out-of-range
index, no panic-PC or `brk` oracle, and no controlled kernel-state change.

### Additional IPC controls

The same connected session also completed these exact schedules:

| Command | Device result |
|---|---|
| `dnnotify 12 1` | `2,979,569` owner loops; `8,938,707` registrations; `kr=0` `208,339`; `kr=0xf` `225,716`; helper survived. |
| `ipcfuzz 12000 2` | 12,000 requested operations; 1,152 replace-storm rounds; 30-port destroy pool; `kr=0` `13,464`; `kr=0xf` `6`; helper survived. |
| `ipc1race 12 2` from the existing high-water table | 0 growth rounds; 227 rounds; 7,391,568 notify registrations and cancels; helper survived. |
| `ipc1race 12 2 site2` from the existing high-water table | Site-2 carrier ran; all observed kernel calls returned `kr=0`; helper survived. |

The earlier request `ipc1race 30 4 site4` remains a harness result, not Site-4
coverage: the installed helper printed `mode=grow` for that token. The source
implementation supports `site2` and defaults every other mode to `grow`; no
distinct Site-4 carrier ran on the device.

## 2. Taste self-check

The exact low-water default-grow arm is a clean negative for the schedule that
actually exercised 60 table-growth rounds. The Site-2 arm is a clean negative
for its observed 12-second carrier schedule. The `dnnotify` and `ipcfuzz`
arms are clean negatives for their exact controls.

These results do not close the broader IPC1 producer/reachability question.
The static 24A446 request-table sink still has a discarded-bounds write shape,
but the device producer has not supplied an out-of-range index or a kernel
mutation oracle. A normal `kr=0` result is not an arbitrary write. The
high-water runs are also not growth coverage because the table was already at
its enlarged size.

No arbitrary `kread` or `kwrite` was demonstrated. The device stayed on
24A446 throughout.

## 3. Suggestions for improvement

Keep the exact schedules closed. The next IPC step must change the producer
invariant or construct a distinct carrier that can be shown to feed the
discarded index. Do not call the Site-4 arm complete until the installed
binary reports a distinct Site-4 mode and its input reaches the target sink.

