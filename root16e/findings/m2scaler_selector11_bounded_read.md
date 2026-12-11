<!--
[INPUT]: depends on the pinned 23E254 iPhone17,5 kernelcache, the
         AppleM2Scaler selector-11 source trace, and the device receipt in
         reports/scaler_cve_2026_43655_status.md.
[OUTPUT]: records the target-observed bounded kernel-data read and its
          address-selection boundary.
[POS]: per-lead evidence for root16e. It separates a real fixed-source
       kernel read from an address-selectable kread backend.
-->

# AppleM2Scaler selector 11 — bounded kernel read

Device: iPhone 16e, `iPhone17,5`, `t8140`, iOS `26.4.1`, `23E254`.

Kernelcache SHA-256:

```text
d9af6bcbbd3e00675f36899b7d92ebf87561bc32ebb38c1522279caa99a730a8
```

## Observed receipt

The earlier `scalerleak` receipt returned 648 bytes from selector 11:

```text
scalerleak — AppleM2ScalerCSCDriver sel 11 structOut=0x288 (kernel object read)
  open type 0
  ctrl 0x298 -> 0xe00002c2
  sel11 pass1 kr=0x00000000 bytes=648
    0000  16 00 00 00 01 00 00 00 01 01 01 01 01 01 01 01
    0010  01 01 01 00 01 01 01 01 01 01 01 01 01 01 01 01
    0020  01 01 01 01 40 00 00 00 04 00 00 00 20 00 00 00
    0030  00 00 01 00 00 00 01 00 00 80 00 00 00 80 00 00
```

The receipt reports the same 648-byte result across the tested mode values.
The source trace shows selector 11 loading the provider's first populated slot,
adding `0xb0`, and copying `0x288` bytes to the caller's output buffer.

## Boundary

This is a target-observed bounded kernel-data disclosure. It does not accept a
kernel address. It does not select the source slot or the source offset.
Therefore it is not an address-selectable `kread64` backend.

Current live checks were read-only:

```text
Darwin Kernel Version 25.4.0: ... RELEASE_ARM64_T8140 iPhone17,5
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

The currently installed helper does not expose `scalerleak`; its older
`scalerfuzz` command uses the rejected `0x298` output size for selector 11.
No reinstall was performed for this record.

```text
sel 11 st_in=0 st_out=0x298 -> 0xe00002c2
```

Campaign gates remain:

```text
kread backend: NONE
kwrite backend: NONE
```

`NONE` here means no address-selectable backend. The bounded read itself is
confirmed by the receipt above.

