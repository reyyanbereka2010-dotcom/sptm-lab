# worse_query MiPhone boundary test — iOS 27.0.1 / 24A446

## Target

- Device: iPhone14,6 / A15 (`MiPhone`)
- OS: iOS 27.0.1, build 24A446
- Adapted bundle: `com.sptm-lab.worsequery`
- Process identity: `uid=501`, `euid=501`

## Observed result

The adapted `worse_query` app returned sandbox-extension handle `2` for:

```text
/private/var/containers/Data/System
```

It then enumerated root-owned system-container directories and successfully
created, read, and removed a temporary file under one container's `tmp`
directory. The only root-owned writable regular files found within the bounded
scan were:

```text
/private/var/containers/Data/System/1F70BBE8-3B87-46B6-BD1A-DBD321D14D61/Library/activation_records/activation_record.plist
/private/var/containers/Data/System/1F70BBE8-3B87-46B6-BD1A-DBD321D14D61/Library/internal/data_ark.plist
```

Both files were readable and reported mode `100666`. Their plist keys were
read-only inspected; neither file was modified.

## Rejected boundaries

The same query returned a negative handle for:

```text
/private/var/root
/private/var/db
/private/var/mobile/Library
/private/var/mobile/Containers/Data/Application
/private/var/mobile/Containers/Shared/SystemGroup
/private/var/containers/Shared/SystemGroup
/private/var/containers/Bundle/Application
/private/var/containers/Bundle/System
/private/var/log
/private/var/run
/private/etc
```

## Verdict

This is a real filesystem sandbox-extension boundary on MiPhone, but it is not
kernel read/write and it does not change the process credentials. No uid-0
transition was observed. The activation records remain untouched because
changing them could alter device activation state without providing a verified
privilege transition.

The post-test helper oracle was also unchanged:

```text
setuid(0) -> rc=-1, errno=1 (Operation not permitted); getuid() still 501
```
