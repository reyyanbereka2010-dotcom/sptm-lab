# AMFI/amfid parser recheck — 2026-11-08

Device: iPhone14,6 / A15 / iOS 27.0.1 / 24A446. Helper identity: uid 501.

The repository's root-daemon parser harness was exercised against the live
`amfid` path. A valid-shape control reached code-signature validation and was
rejected by the normal signature policy (`errno=85`), confirming the parser
was consulted rather than the file being ignored.

Commands:

```text
amfid control
amfid fuzz 200 0x51a7
amfid fuzz 1000 21159
amfid fuzz 5000 21159
```

The first run used seed zero because the helper accepts a decimal seed; the
later runs used seed `0x21159` and together exercised 6,000 distinct mutated
SuperBlob inputs. All mutations were rejected as ordinary invalid signatures:

```text
loaded/unusual surfaced: 0
```

No daemon crash, hang, unusual loader result, kernel read/write, credential
mutation, or uid transition was observed. A fresh `tryroot` check still
returned uid/euid 501 and `setuid(0)` returned `EPERM`.
