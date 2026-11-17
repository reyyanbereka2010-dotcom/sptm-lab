# CLCD/IMF setup replay — 2026-11-08

Target: MiPhone, iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

Commands:

```text
clcdfuzz
imfbringup
id
```

Relevant live output:

```text
sel 5 st_in=0x6e0 st_out=0 -> 0xe00002bc
imfbringup: AppleCLCD2 type 0 uid=501
sel 5 pre v0 -> 0x00000000
  immediate sel15 -> 0xe00002bc out=0
sel 5 pre v1 -> 0xe00002bc
sel 5 pre v2 -> 0xe00002bc
sel 5 pre v3 -> 0xe00002bc
sel 5 pre v4 -> 0xe00002bc
sel 5 post v0 -> 0xe00002bc
sel 5 post v1 -> 0xe00002bc
sel 5 post v2 -> 0xe00002bc
sel 5 post v3 -> 0xe00002bc
sel 5 post v4 -> 0xe00002bc
sel 15 ... -> 0xe00002bc
sel 20 -> 0xe00002c2
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

Conclusion: the provider transaction needed for the IMF sel15 race/OOB path
was not reached. No kernel write, credential mutation, or uid-0 transition was
observed.
