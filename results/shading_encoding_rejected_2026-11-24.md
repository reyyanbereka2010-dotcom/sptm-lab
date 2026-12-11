# 112611 — encoding hypothesis tested and rejected (host math)

Date: 2026-11-24 · Host-only arithmetic check + one device probe. No new primitive claimed.

## What was checked

`ShadingSelftest` builds the Type-5 payload with the N-power construction:
`out = C0 + t^134·(C1 − C0)`, `t = 1/255`, `C0 = 0`, `C1 = target / P`, where
`P = Double(bitPattern: 7)` — the subnormal `3.5e-323` — and `fmtNum` emits
`%.17f` (fixed point, no exponent).

The open question in STATUS §829 is why pointer-shaped plants arrive on device
as `0` / `1.0`. One candidate was token loss: `%.17f` of a huge `C1` producing a
token too long for the PDF real parser (the 2026-11-02 note records that 1000+
char tokens parse as 0).

## Result: the encoding is not the problem

Pointer targets are **subnormal doubles**, so `target / P` is a *moderate*
number, not a huge one:

| target bits | value as double | C1 = target/P | finite | `%.17f` length |
|---|---|---|---|---|
| `0x1900701a4` (CG qword) | 3.316e-314 | 9.588e+08 | yes | **27** |
| `0x100000000000` | 8.692e-311 | 2.513e+12 | yes | **31** |
| `0x14d00c040` (heap ptr) | 2.760e-314 | 7.981e+08 | yes | **27** |

27–31 characters, exact, no exponent. That is far below any plausible parser
limit, and it round-trips (the 2026-11-24 host check of the same formula already
showed `Double(bitPattern:) / P` recovering the original bit pattern).

So "the parser eats the token" is **not** the explanation, and neither is
`fmtNum`. The loss has to be downstream: the frame-slot aliasing already named in
STATUS item 82 (the fake mesh planted at `out[70..82]` sits inside the 72-byte
vertex-output path, so a small bound clobbers it to `1.0`/`0`) or the mesh
placement itself.

## Device state that agrees

The reinstalled app's read channel does not fire:

```
$ cgbias
cgsym runtime 0x18ff3ff34 unslid 0x183c43f34 -> slide 0xc2fc000
$ shading rd 0x1900701a4        # 0x183d741a4 + slide
leak=0x16d1466a0 predicted=0x16d145ad0
stage1 rc=0 fp=0 sp=0 far=0
  no draw frame captured
```

`predicted = leak − 0xbd0` is the calibrated value, so the offset is right; the
draw simply returned without faulting, i.e. the planted construction did not
produce the OOB. Consistent with the mesh being clobbered before phase 2.

## Consequence for the next attempt

Changing `N`, `P`, `fmtNum`, or the token format will not help. The change has to
be to **where the fake mesh lives** — outside the 72-byte vertex-write window
(heap-backed, or a slot above the store range) — with `bound ≥ 0x101` so the
alloca path stays correct. That is a generator + app-command change and a
rebuild, not a parameter sweep.
