# AGX 27.3-only bound candidate recheck — 2026-11-08

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

## Static candidate

The three-way local kernelcache comparison (`24A446` == `24B119`, changed in
`24C5037i`) identified one high-confidence AGX change at the same function:

```text
24B119  0xfffffff00820d604
24C5037i 0xfffffff0082316b4
```

The only semantic difference in the 664-byte function is the indexed metadata
check:

```asm
24B119: cmp w8, w11
        b.lo reject

24C5037i: cmp w8, w11
          b.ls reject
```

The function indexes `x8 + w11, uxtw #3` before later object-field stores. This
is a real off-by-one hardening change, but static presence does not establish a
kernel write or a privilege boundary.

## Live reachability attempt

The installed helper ran the public Metal/AGX malformed-input campaign:

```text
agxfuzz 30 0xA6F0
```

Observed on the A15 GPU:

```text
ops=718 errors=0
alias-self: 116
getbytes-oob: 129
huge-len: 120
mip-oob: 115
stride-tiny: 117
tex-mismatch: 121
SURVIVED — no crash
```

The campaign exercised the reachable public paths for mismatched textures,
out-of-range texture reads, undersized row strides, source/destination aliasing,
oversized buffer blits, and invalid mip levels. No process fault, device fault,
kernel read/write signal, or credential mutation occurred.

## Identity result

```text
setuid(0) -> rc=-1, errno=1 (Operation not permitted)
getuid() still 501
```

Verdict: the 27.3-only AGX change is confirmed as a hardening diff, but this
reachable A15 public-API attempt did not turn it into a memory-corruption or
uid-0 primitive.
