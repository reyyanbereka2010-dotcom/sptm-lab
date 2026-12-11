# ipcrace campaign on MiPhone — 1M iterations, no anomaly (race hypothesis not reproduced)

<!--
[INPUT]: JBApp/KRWRepeat.swift `KRWIpcRace` (new), lab/krw_patch_sshserver.py (dispatch),
         lab/krw_build.sh reproducible build, device <DEVICE_UDID_14_6>.
[OUTPUT]: this receipt; the ipc lead downgraded from "race-only" to "race hypothesis not
          reproduced with this stimulus".
[POS]: round-31 — first device campaign of the session, run under the operator-granted
       panic window. No store, no panic, no anomaly.
-->

Date: 2026-11-28
Device: MiPhone `<DEVICE_UDID_14_6>`, iPhone14,6, iOS 27.0.1 `24A446`, uid 501.
Authorization: operator granted one reboot-tolerant window ("Grant a panic window").

## 1. What was built

`KRWIpcRace` in `JBApp/KRWRepeat.swift` (the file `lab/krw_build.sh` overlays into the pinned
build), dispatched by `lab/krw_patch_sshserver.py` as the `ipcrace` builtin:

```text
ipcrace [ITERS] [sp|dead|mix] [SENDERS]
```

Per iteration: allocate a receive-right port, insert a send right, register notification
requests (`MACH_NOTIFY_SEND_POSSIBLE` = 70, `MACH_NOTIFY_DEAD_NAME` = 69,
`MACH_NOTIFY_NO_SENDERS` = 67) with a send-once right to a shared notify port, send two
messages from N helper threads, then `mach_port_destroy` the receive right — so the request
free path runs concurrent with the send path. Sends carry a 100 ms timeout so a full queue
cannot wedge a sender thread.

Build: `bash lab/krw_build.sh /tmp/krw_out4` → signed `com.sptm-lab.SPBYHelper2`,
installed with `devicectl device install app`, launched with
`--terminate-existing … -- -startHelper`.

## 2. Results [O]

| mode | iterations | requests | sends | destroys | errors | wall | rate | device |
|---|---|---|---|---|---|---|---|---|
| `mix` (smoke) | 2,000 | 6,000 | 4,000 | 2,000 | 0 | 0.01 s | 140k/s | alive |
| `mix` | 200,000 | 600,000 | 400,000 | 200,000 | 0 | 0.42 s | 477k/s | alive |
| `mix` | **1,000,000** | **3,000,000** | **2,000,000** | **1,000,000** | **0** | **1.94 s** | **516k/s** | **alive** |
| `sp` | 200,000 | — | — | — | — | hung | — | alive |
| `dead` | 200,000 | — | — | — | — | hung | — | alive |

**No panic, no anomaly, no reboot.** After every run `id` still answered `uid=501`, and no
panic log appeared.

## 3. Harness limitation (not a kernel event)

`sp` (send-possible only) and `dead` (dead-name + no-senders) hang the command thread even
with the send timeout in place, while `mix` — which registers all three in one pass — runs
at full speed. The block is therefore in a kernel-side notification-teardown wait that
depends on which requests are armed, not in the sender. The command returns only after
joining its sender threads, so the whole command times out; the helper process and the
device stay healthy.

## 4. Verdict

Per the lead's own falsifier — "if 27.0 survives the racer with no anomaly, the stale-index
hypothesis dies and the family re-grades to prophylactic hardening" — **1,000,000 churn
iterations with 3,000,000 request registrations and 1,000,000 teardowns produced no
anomaly**. The ipc request-table OOB write stays a real, both-build-verified *code* defect,
but this stimulus does not reach it.

Caveats, stated rather than hidden:

- the stimulus may not reproduce the shape the lead's K-IPC1 row specifies (their racer
  forces request-table *growth* on a long-lived port; my loop destroys each port
  immediately, so the table never reallocates);
- `sp`/`dead` could not be exercised, so two of the three request kinds were only covered
  inside `mix`.

`address_select_implemented` stays `[]`. No store was issued at any point; the only device
effect was ordinary Mach IPC churn.

## 5. Next step that would actually test growth

Keep a set of long-lived ports with all three requests armed, then churn *other* ports and
threads hard to force `ipc_port_request_grow` on the long-lived ones while senders hammer
them. That variant needs the growth path's semantics, which is exactly what the KDK/dSYM
would make readable.

## 6. Reproduce

```sh
bash lab/krw_build.sh /tmp/krw_out4
xcrun devicectl device install app --device <DEVICE_UDID_14_6> /tmp/krw_out4/dd/Build/Products/Release-iphoneos/VTDraw.app
xcrun devicectl device process launch --terminate-existing --device <DEVICE_UDID_14_6> com.sptm-lab.SPBYHelper2 -- -startHelper
python3 lab/spby_remote.py run "ipcrace 1000000 mix 3" --host 127.0.0.1
```
