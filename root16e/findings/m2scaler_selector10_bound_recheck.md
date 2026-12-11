<!--
[INPUT]: depends on the same-model `23E254` kernelcache, the `23F77`
        comparison kernelcache, and the legacy M2Scaler selector-map bytes.
[OUTPUT]: records the selector mapping and fixed-destination access review for
          the `0xfffffff008db04f8` bound delta.
[POS]: host-only negative finding for one app-openable sweep candidate. It does
       not test an exploit, alter the device, or claim kernel R/W.
-->

# M2Scaler selector 10 bound recheck — 2026-12-01

## Result

The `AppleM2ScalerCSCDriver` function
`0xfffffff008db04f8` is selector **10** in the legacy 12-entry selector map
on `23E254`. Its declared structure input is `0x18` bytes. The missing
`23E254` check accepts an unrestricted first input word, but the function uses
that word as a value written to fixed fields of the receiver. It does not use
the word as a kernel address, array index, or copy length.

This is a fixed-object state write, not an arbitrary kernel-write primitive.
The candidate is closed as a path to kernel R/W. No device input was sent.

## Evidence

### Selector map

`getTargetAndMethodForIndex` at `0xfffffff008daf06c` checks
`index <= 0xb`, uses a `0x30`-byte stride, and computes the table base as
`0xfffffff007f0de98`.

The table decode on `23E254` maps selector 10 to the candidate:

```text
table = 0xfffffff007f0de98
sel=10 handler=0xfffffff008db04f8 fields=(0x3, 0x0, 0x18, 0x0, 0x0, 0x0)
```

The dispatcher supplies the receiver in `x0`, the structure input in `x1`,
and the structure size in `x2`. The handler first checks `x2 == 0x18`.

### A/B instruction delta

The host-only comparison command was:

```text
python3 lab/kc/bounddelta_show.py \
  lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5 \
  lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5 \
  com.apple.driver.AppleM2ScalerCSCDriver 0xfffffff008db04f8 8
```

The relevant `23E254` instructions are:

```text
cmp  x2, #0x18
ldr  w8, [x1]
str  w8, [x0, #0x158]
ldur q0, [x1, #8]
str  q0, [x0, #0x160]
```

The `23F77` function adds:

```text
cmp  w8, #4
b.lo <error>
```

and returns `0xe00002c2` through the new error path when the field is
outside the accepted range. The destination remains `[x0 + fixed offset]` on
both sides.

## Disposition

| Question | Result |
| --- | --- |
| App-openable selector | **Yes**, selector 10 |
| User-controlled address | **Not observed** |
| User-controlled index | **Not observed** |
| User-controlled copy length | **Not observed** |
| Fixed-destination state write | **Observed** |
| Arbitrary kernel write | **Not demonstrated** |
| Device test justified | **No** |

Standing verdict remains:

```text
kread backend: NONE
kwrite backend: NONE
target proof: CLOSED
```

