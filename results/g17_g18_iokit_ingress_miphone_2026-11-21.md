# G17/G18 IOKit ingress device attempt — MiPhone 24A446

Date: 2026-11-22  
Device: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446  
User context: uid 501 app  
Scope: G17 `IOConnectSetCFProperties`; G18 `IOConnectSetNotificationPort`, `IOConnectAddClient`, and `IOConnectGetService`

## Result

G17 and G18 are now **clean bounded device negatives** for the exact matrix
below. They are not arbitrary proofs over every private caller or every
possible CF graph, but the previously untested app-facing ingress is no longer
transport-gated.

The disposable probe compiled and codesigned as an arm64 iOS app. The first
launch reached the app lifecycle but stopped before the campaign because iOS
required scene-lifecycle adoption. The crash report identifies
`UIApplicationEvaluateRuntimeIssueForNoSceneLifecycleAdoption`; it contains no
IOKit call and is not kernel evidence.

A v2 probe fixed that lifecycle issue and was rebuilt and codesigned. The v2
binary SHA-256 is recorded in
`g17_g18_iokit_ingress_miphone_2026-11-21/binary-v2.sha256`.

The v2 device run completed. The app opened 49 service/type connections: all
49 `IOServiceOpen` calls returned success. It then delivered 294 G17 property
calls and 392 G18 calls. The app exited normally with `DONE campaign=G17+G18`.

G17 returned no success across its six variants per connection:

```text
294 total
 98 0xe00002e2 not permitted
 98 0xe00002e1 message too large
 72 0xe00002c7 unsupported
 26 0xe00002c5 exclusive access
```

G18 returned ordinary API results only. Notification-port types 0, 1, 2, 3,
and `UINT32_MAX` were exercised on every connection; the null-port, add-client,
and get-service paths were also exercised. The full return distribution was:

```text
392 total
182 0xe00002c7 unsupported
 80 0xe00002bc general error
 64 0x00000000 success
 48 0xe00002c1 not privileged
 10 0xe00002c2 bad argument
  8 0xe00002dd port already exists
```

The successful G18 returns were normal acceptance of a notification port or
return of the owning service object. They did not return kernel data, change
credentials, or produce a write oracle. No new `panic-full` file and no new
`G17G18Probe` crash file appeared. The device stayed booted on 24A446, and a
post-run helper exec round-trip returned uid/euid/gid 501/501/501.

**Verdict:** clean negative for this bounded G17/G18 app-facing matrix. The
broader branch remains scoped to private or privileged callers that the uid-501
app cannot open.

## Probe coverage prepared

The v2 app exercised every class and type in
the current 20-entry openable matrix. It records one return code per call for:

- empty and typed CF dictionaries;
- nested CF arrays/dictionaries;
- 4096-byte CF data;
- 4 MiB and 4 MiB+1 CF data;
- notification-port types 0, 1, 2, 3, and `UINT32_MAX`;
- a null notification port;
- `IOConnectAddClient` using the same connection;
- `IOConnectGetService` and its returned object state.

The app wrote `Documents/g17-g18.log`, exited, and left the existing helper
untouched. The post-run checks found no new app crash, no new `panic-full`
record, a booted device, and a uid-501 helper exec round-trip.

## Session precondition

Airplane Mode cannot be forced or made persistent by this ordinary third-party
app. If the research session requires the phone to stay offline, enable
Airplane Mode in Settings or Control Center before reconnecting MiPhone. The
probe itself does not claim to change that setting.

## Artifacts

- [probe source](g17_g18_iokit_ingress_miphone_2026-11-21/main.m)
- [signed app](g17_g18_iokit_ingress_miphone_2026-11-21/Payload/G17G18Probe.app/)
- [v1 lifecycle crash](g17_g18_iokit_ingress_miphone_2026-11-21/G17G18Probe.ips)
- [v2 binary hash](g17_g18_iokit_ingress_miphone_2026-11-21/binary-v2.sha256)
- [v2 launch transcript](g17_g18_iokit_ingress_miphone_2026-11-21/launch-console-v3.log)
- [v2 device log](g17_g18_iokit_ingress_miphone_2026-11-21/g17-g18-v3.log)
- [post-run helper identity](g17_g18_iokit_ingress_miphone_2026-11-21/helper-post-v3-id.txt)

Status: **CLEAN BOUNDED NEGATIVE — leave broader private/privileged coverage separate.**
