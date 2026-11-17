# IOSurface selector `0x11` recheck — A15 / 24A446

## Result

The literal hexadecimal selector `0x11` is decimal selector 17 in the
24A446 `IOSurfaceRootUserClient` table. The pinned table shape is an async
24-byte input with no scalar or struct output. A single bounded call returned:

```text
IOServiceOpen kr=0x00000000
shape scalarIn=0 structIn=24 scalarOut=0 structOut=0
ASYNC sel 17 -> 0x00000000
OUT[0/1]
KPTR 0:
```

This is dispatch/lifecycle success only. There is no output buffer from which
to read kernel data, and no address or value change was observed. It does not
demonstrate kread, kwrite, or a kernel pointer leak. It remains consistent
with the separately tracked selector-17 lifecycle-UAF candidate, whose
exploitability is still unproven.

## Post-run integrity

```text
uid/euid/gid = 501/501/501
krwprep: target proof CLOSED; kread NONE; kwrite NONE
selftest: 14/14 passed
```

## Verdict

`KERN_SUCCESS` is **not a kernel-R/W result** here. The selector is reachable,
but this run supplied no readback, no controlled write, no crash, and no
privilege transition.

