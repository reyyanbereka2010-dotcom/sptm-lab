# IODisplayPort index gate recheck — A15 / 24A446 → 24B119

## Verdict

**Classification:** static upper-bound hardening of an internal table index;
the old logic had an out-of-range acceptance window, but reachability on the
iPhone SE 3 is not established.

**Confidence:** high for the changed bound and its intended effect; low for
device reachability.

## Exact delta

The matched function is:

```text
24A446: 0xfffffff009940a50 .. 0xfffffff009940c60  (132 instructions)
24B119: 0xfffffff00997d570 .. 0xfffffff00997d780  (132 instructions)
```

The entry gate changes from:

```asm
ldr     w8, [x0, #0x100f8]
cmp     w8, #0x1000
b.ne    continue
```

to:

```asm
ldr     w8, [x0, #0x100f8]
cmp     w8, #0xfff
b.ls    continue
```

The value is then used to select 16-byte records from a table rooted at
`x0+0xf8`; the largest accepted B119 value, `0xfff`, lands at the end of the
implied 0x1000-entry region before the metadata at `+0x100f8`. In A446,
values above `0x1000` were accepted except for exactly `0x1000`, leaving an
out-of-range acceptance window.

The function also contains internal `IODPPortService`/`setVirtualDPCD`
handling and object-local clears/stores. No copyin/copyout, user pointer, or
arbitrary destination is present in this slice.

## Reachability

The function has no direct `bl` callers in the A446 image; it is referenced by
two encoded constant/vtable locations. A bounded live `ioscensus` on MiPhone
(SE 3, 24A446) scanned 1,075 IOService instances and reported 32 openable
class/type pairs. The returned set did not include `IODisplayPortFamily` or an
IODP class. No selector was exercised.

## Impact boundary

This is consistent with an old-build internal OOB table access if an internal
IODP object field could be made greater than `0x1000`. It does not establish
that a sandboxed app can control that field, and it does not provide kread,
kwrite, a pointer disclosure, or a credential-changing sink.

## Result

Keep as a static hardening note and do not spend device pressure on it unless a
future registry capture shows an active IODP service on this model. The
authoritative state remains `target proof: CLOSED`, `kread backend: NONE`, and
`kwrite backend: NONE`.
