# DVT device-path launch recheck — 2026-11-08

The raw DVT process-control launch was retried using the repository's
`lab/dvt_launch.py` against `/usr/bin/id`.

- With an empty bundle identifier, the device rejected the request.
- With the installed helper bundle identifier, the request returned a PID but
  launched the helper application binary, not `/usr/bin/id`.
- The launch did not provide a root process or a uid transition; the helper's
  verified identity remains `uid=501(mobile) euid=501(mobile) gid=501(mobile)`.

This does not create a path to uid 0. It confirms that the DVT field does not
turn the installed app launch into an arbitrary root-owned executable launch on
this device/build.

