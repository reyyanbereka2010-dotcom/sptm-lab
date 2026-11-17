# Developer-root launch probe — 2026-11-08

Target: MiPhone, iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

Command:

```text
xcrun devicectl device process launch --device <UDID> \
  --user root --terminate-existing --no-activate \
  com.sptm-lab.SPBYHelper2
```

`devicectl` returned success, but its process record contained audit token:

```text
[4294967295, 501, 501, 501, 501, 1200, 0, 3297]
```

The helper's direct identity check after relaunch was:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
(not root — stage C's kernel-write ucred patch has not landed)
```

Conclusion: the developer launch `--user root` option does not create a uid-0
application process on this device. It is closed as a userspace shortcut.
