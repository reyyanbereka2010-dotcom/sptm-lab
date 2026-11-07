# F1OOB artifact bundle

IOSurface compressed-plane 32-bit wrap (F1OOB) — source, live device evidence,
and the consumer audit for iOS 27.0.1 / 24A446.

Collected 2026-11-07 from the workspace `/path/to/sptm-lab`.
Device: iPhone14,6 (iPhone SE 3), iOS 27.0.1 / 24A446, uid 501 (mobile),
app `com.sptm-lab.SPBYHelper2` (product `VTDraw.app`).

This is a copy-only bundle. The canonical files remain in the repo:
`results/f1oob_live_24A446.txt`, `lab/kc/plane_region_consumers.py`, and the
harness in `JBApp/SSHServer.swift`.

## Verdict in one paragraph

The kernel bug is real and reachable from a uid-501 app: the IOSurface kext
validates the per-slice data and header region sizes individually, then computes
`(DataRegionBytesPerSlice + HeaderRegionBytesPerSlice) * SliceCount` in 32 bits,
so a 4 GiB + 64 KiB logical region wraps to `0x10000` and is accepted against a
64 KiB allocation. The same geometry without the wrap is rejected with
`0xe00002c2`. However, no kernel **write** primitive has been demonstrated:
the AGX resource the GPU driver builds is sized from the allocation
(`0x10000`), not from the wrapped logical geometry, so the PoC's Metal step
cannot reach a cross-object address, and an in-kext arithmetic consumer of the
wrapped stored fields (`+0x34` / `+0x38`) does not exist — the only consumer is
the validator that produced them. `uid` stays 501; there is no panic, no
KASLR/ucred leak, and no `kern rw`.

## Contents

| File | What it is |
|---|---|
| `main.m` | F1OOB-PoC source: builds the wrapping surface, keeps the `IOSurfaceRoot` connection open, maps it through AGX selector 8 / type `0x82`, wraps it in a 64 KiB `MTLBuffer`, and attempts a GPU write at a victim buffer's GPU address. |
| `Makefile` | Theos application build; `make ipa` also bundles/signs with `ldid`. |
| `Info.plist` | PoC app bundle (`app.lake9674.aquila8809`). |
| `entitlements.plist` | Empty entitlements — the PoC runs unentitled, as a normal app. |
| `f1oob_live_24A446.txt` | Live evidence from the in-app `f1test` harness: wrap accepted, no-wrap control rejected, AGX span measurement, static decode of the validator and the AGX `new_resource` path, and why the PoC's Metal guard cannot produce an OOB write on this build. |
| `f1test_geom_live_24A446.txt` | Live run of `f1test geom`: primary-geometry truncation sweep, including huge logical geometry accepted on a 64 KiB allocation. |
| `f1test_harness.swift` | Excerpt of `JBApp/SSHServer.swift` (lines 4826–5207): the exact `cmdF1Test` probe that produced the wrap, AGX, and geom evidence. Depends on helpers defined earlier in that file. |
| `plane_region_consumers.py` | Capstone audit of every load of the wrapped stored fields in the IOSurface kext `__TEXT_EXEC`. Exits 0 when the only arithmetic consumer is the validator itself (the negative result). |
| `plane_region_consumers_output.txt` | Output of that audit on `kernel-24A446.decompressed`: 86 loads, one arithmetic consumer — the validator function at `0x9c41888`, arithmetic load at `0x9c42e68` — exit 0. |
| `MANIFEST.sha256` | SHA-256 of every other file in this bundle. |

## Live results (24A446)

### 1. Wrap accepted, no-wrap control rejected

```
wrap : header=0x40000000 data=0x4000 slices=4 alloc=0x10000 -> (h+d)*s = 0x100010000 -> 0x10000
ctrlw: header=0x4000     data=0x4000 slices=4 alloc=0x10000 -> 0x20000 (must be rejected)

IOSurfaceCreate wrap: OK id=11 allocSize=0x10000
IOSurfaceCreate ctrl: returned NULL
raw sel0 wrap: kr=0x00000000 outSz=0xc68 id=17
  sliceCount=0x4 headerPerSlice=0x40000000 dataPerSlice=0x4000 planeSize=0x40
raw sel0 ctrlw: kr=0xe00002c2 outSz=0xc68 id=0
```

Acceptance is specific to the 32-bit wrap, not to the request shape.

### 2. AGX resource length tracks allocation, not logical geometry

```
AGX sel8(type=0x82, normal sid=16): kr=0x00000000 gpuVA=0x1500000000 span=0x4000
AGX sel8(type=0x82, wrap   sid=17): kr=0x00000000 gpuVA=0x1500008000 span=0x10000
```

`[resource getLength]` walks the type-`0x82` link to the leaf and returns the
IOSurface allocation length (`0x10000`), never `0x100010000`. The PoC's guard
`delta < agx_span` with `agx_span == f1buf.length == 0x10000` therefore admits
only in-bounds writes; the cross-object condition `f1buf.length <= delta <
agx_span` is empty. This is the reason the PoC does not produce a GPU OOB on
24A446.

### 3. Huge logical geometry on a 64 KiB allocation

`f1test geom` keeps `tilesW = W/tileW` and `tilesH = H/tileH` self-consistent
and leaves only `alloc` small:

```
h4k-32m2 : 2048x4096     alloc=0x2000000  accepted  id=11
h8k-64m  : 2048x8192     alloc=0x4000000  accepted  id=16
h512k-64k: 2048x524288   alloc=0x10000    accepted  id=17   logical 4 GiB
h256k-64k: 2048x262144   alloc=0x10000    accepted  id=18   logical 2 GiB
h1m-64k  : 2048x1048576  alloc=0x10000    accepted  id=19   logical 8 GiB
```

Getters echo the logical `w/h/bpe` and `bpr=0x2000` while `alloc=0x10000`:
the overflow is stored and exported, not just tolerated.

### 4. Consumer audit is negative

`plane_region_consumers.py` (run from the repo root:
`/usr/bin/python3 lab/kc/plane_region_consumers.py`) scans the IOSurface kext
`__TEXT_EXEC` for loads of `+0x34` / `+0x38`. Result: 86 loads, exactly one
arithmetic consumer — the validator itself (function `0x9c41888`, arithmetic
load at `0x9c42e68`) that produced the wrapped value. The wrapped geometry is
stored and returned but never used by this kext to address memory.

## Static notes (kernel 24A446)

- Kernel base: `0xfffffff007004000`.
- IOSurface `__TEXT_EXEC`: `0xfffffff009c3b890`, size `0x34f5c`.
- Plane validator: `0x9c41888`; wrap site: `0x9c42e68`
  (`(data + header) * slices` in 32 bits); sibling 32-bit product
  `tilesW * tilesH * bytesPerTileData` at `0x9c42dd4`.
- Plane fields: `+0x34` `DataRegionBytesPerSlice`, `+0x38`
  `HeaderRegionBytesPerSlice`.
- The same unfixed sequence is present in `kernel-24B119.decompressed` (27.2)
  and `kernel-24C5037i.decompressed` (27.3).

## Build and run the PoC

From the directory containing these sources:

```
make ipa
zsign -k cert.p12 -p <pass> -m profile.mobileprovision \
      -o F1OOB-PoC-signed.ipa F1OOB-PoC.ipa
pymobiledevice3 apps install F1OOB-PoC-signed.ipa
pymobiledevice3 developer core-device launch-application app.lake9674.aquila8809
# log: Documents/F1OOB-PoC/latest.log
```

The PoC assumes Theos at `/opt/theos` and `ldid` at `/usr/local/bin/ldid`
(override with `THEOS=` / `LDID=`).

Reproduce the live harness evidence on the lab device:

```
ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    spby@device.local -p 2224 'f1test geom'
```

## Scope and open items

- Proven: validation bypass reachable from uid 501, on 24A446/24B119/24C5037i.
- Not proven: app-reachable kernel write, KASLR leak, ucred patch, `uid=0`.
- Open: characterize consumers outside the IOSurface kext (AGX, M2ScalerCSC,
  JPEG destination surfaces) against the accepted huge-geometry surfaces
  (`h512k-64k`, `h256k-64k`, `h1m-64k`), using a canary to detect a DMA OOB
  write. Until such a consumer is found, F1OOB is an information/validation
  bug, not a privilege-escalation primitive.
- `plane_region_consumers.py` is byte-identical to the committed copy; it
  resolves paths relative to the repo, not to this bundle.
