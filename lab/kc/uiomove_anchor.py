#!/usr/bin/env python3
"""uiomove_anchor.py — find uiomove on 24A446 from the anchored copy wrappers.

Signature (XNU `bsd/kern/subr_uio.c`): `_uiomove` is a one-instruction `b` into
`_uiomove64`, which calls BOTH `copyin` and `copyout` (direction chosen by
`uio_rw`), and it is exported to kexts. On the stripped iOS image neither name
exists, so the anchor test is three properties at once:

  1. the target is a one-instruction `b` thunk,
  2. its tail target is a kernel function that `bl`s both the contract-anchored
     `copyin` (0xfffffff00a3acec0) and `copyout` (0xfffffff00a3ada3c),
  3. the thunk is imported by at least one kext through a GOT slot.

A candidate is quoted only if all three hold; otherwise the script prints the
measured counts and says so.

    ~/pwnenv/bin/python lab/kc/uiomove_anchor.py
"""
import collections
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import indirect_calls as IC  # noqa: E402

COPYIN = 0xfffffff00a3acec0      # contract-anchored (STATUS.md §349.1), re-verified 2026-11-28
COPYOUT = 0xfffffff00a3ada3c
PACIBSP = 0xD503237F


def kernel_exec(img):
    for _seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if _seg == "__TEXT_EXEC":
            return vm, img.data[fo:fo + fs]
    raise SystemExit("kernel __TEXT_EXEC not found")


def both_callers(base, blob):
    """Functions (entries at pacibsp) that bl both COPYIN and COPYOUT."""
    n = len(blob) // 4
    calls = collections.defaultdict(set)
    cur = None
    for k, (w,) in enumerate(struct.iter_unpack("<I", blob[:n * 4])):
        if w == PACIBSP:
            cur = base + k * 4
        elif (w >> 26) == 0x25 and cur is not None:
            imm = w & 0x3ffffff
            if imm & (1 << 25):
                imm -= 1 << 26
            t = base + k * 4 + (imm << 2)
            if t in (COPYIN, COPYOUT):
                calls[cur].add(t)
    return {f for f, t in calls.items() if t == {COPYIN, COPYOUT}}


def first_insn_target(base, blob, va):
    off = va - base
    if not 0 <= off < len(blob) - 4:
        return None
    w = struct.unpack("<I", blob[off:off + 4])[0]
    if (w >> 26) != 0x05:          # not a bare `b`
        return None
    imm = w & 0x3ffffff
    if imm & (1 << 25):
        imm -= 1 << 26
    return va + (imm << 2)


def main():
    img = IC.Image()
    base, blob = kernel_exec(img)
    both = both_callers(base, blob)

    importers = collections.defaultdict(set)
    for name, _h in img.fs:
        try:
            slots = img.slots(name)
        except Exception:
            continue
        for _s, t in slots.items():
            importers[t].add(name)

    print("functions calling both copyin and copyout: %d" % len(both))
    print("kext-imported targets: %d" % len(importers))

    hits = []
    for t in sorted(importers):
        tail = first_insn_target(base, blob, t)
        if tail in both:
            hits.append((t, tail, len(importers[t])))
    if not hits:
        print("uiomove: NO CANDIDATE — no exported one-instruction thunk enters a both-calling body")
        return 2
    for t, tail, n in hits:
        print("uiomove candidate: thunk 0x%x -> body 0x%x, imported by %d kext(s) %s"
              % (t, tail, n, sorted(importers[t])[:4]))
    return 0 if len(hits) == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
