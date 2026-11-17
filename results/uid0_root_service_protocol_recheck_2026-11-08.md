# UID-0 root-service protocol recheck — 2026-11-08

Target: iPhone14,6 / A15 t8110 / iOS 27.0.1 build 24A446, attached SPBYHelper
process running as `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.

## cfprefsd

`JBApp/ExploitCore.swift` was extended so `xpcsend` can emit native XPC booleans
and signed 64-bit integers. This was required because `CFPreferencesOperation`
is decoded as a signed integer by the iOS 27 CoreFoundation handler.

The corrected source-message request reached both daemons:

```text
CFPreferencesOperation=1
CFPreferencesUser=kCFPreferencesCurrentUser
CFPreferencesCurrentApplicationDomain=true
CFPreferencesShouldWriteSynchronously=true
```

Results:

- `com.apple.cfprefsd.daemon.system`: structured error `Access to user
  preferences from system session not allowed`.
- `com.apple.cfprefsd.daemon`: app-container write succeeds only for the
  current application domain; an uncanonicalized `/tmp` target is rejected
  with `setting preferences outside an application's container requires
  user-preference-write or file-write-data sandbox access`.
- No `/tmp/codex-cfprefsd-test` file was created.

## containermanagerd

The 24A IPSW dyld cache was extracted and the real implementation was analyzed
in `ContainerManagerCommon`; `/usr/libexec/containermanagerd` is only a stub.
The message key is case-sensitive (`Command`, not `command`). The reachable
system service accepted command dispatch, including `Command=0x20`, which
returned an empty persona array. Query and create/lookup commands reached their
parsers but failed their required-object or authorization checks. No sandbox
extension, filesystem write, process launch, or credential change was returned.

## final device oracle

```text
setuid(0) -> rc=-1, errno=1 (Operation not permitted); getuid() still 501
```

No UID-0 transition or kernel write primitive was demonstrated in this pass.
