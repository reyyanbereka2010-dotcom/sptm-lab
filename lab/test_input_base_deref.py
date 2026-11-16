#!/usr/bin/env python3
"""Unit test for lab/kc/input_base_deref.py — the arbitrary-deref sweep.

The sweep's value rests entirely on its taint rules, so each rule is pinned
here with hand-encoded AArch64 on a synthetic image (no kernelcache, no
device):

  1. a 32-bit scalar loaded from the args struct, then dereferenced  -> STRONG
  2. args->ptr -> [ptr] (user data) -> [user data]                   -> STRONG
  3. args->ptr -> [ptr] only (reading user data, not an address)     -> clean
  4. object base + user index, dereferenced                          -> idxbase
  5. w8/x8 alias share one taint slot                               -> caught
  6. a call clobbers x0-x18 (undefined across BL)                   -> no stale hit

Host-only; no device.

  python3 lab/test_input_base_deref.py
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "kc"))

import capstone                                            # noqa: E402
import input_base_deref as M                               # noqa: E402

BTI = 0xD503245F
RET = 0xD65F03C0
FAKE_VA = 0xfffffff009000000


class FakeImage:
    """Minimal stand-in for M.Image over a single synthetic function blob."""

    def __init__(self, words, va=FAKE_VA):
        self.blob = b"".join(struct.pack("<I", w) for w in words)
        self.va = va

    d = b""

    def v2f(self, x):
        return x - self.va

    def kext_of(self, x):
        return "fake.kext" if self.va <= x < self.va + len(self.blob) else None

    def fn_end(self, _kn, _x):
        return self.va + len(self.blob)


def run(words, entry):
    im = FakeImage(words)
    im.d = im.blob
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True
    out = {"flags": [], "weak": [], "idxbase": [], "argpass": []}
    M.scan_function(im, md, "fake.kext", im.va, entry, 0, [100], out, set())
    return out


def flags(out):
    return [(r["va"] - FAKE_VA, r["kind"]) for r in out["flags"]]


def idx(out):
    return [(r["va"] - FAKE_VA, r["kind"]) for r in out["idxbase"]]


def test_scalar_deref():
    # ldr w8,[x2,#0x38]  (32-bit scalar = user data)
    # ldr w9,[x8]        (deref of a user value)
    out = run([BTI, 0xB9403848, 0xB9400109, RET], {"x2": M.L_ARGS})
    assert flags(out) == [(8, "load-deref-input")], flags(out)


def test_pointer_chain_deref():
    # ldr x8,[x2,#0x58] ptr; ldr x9,[x8] user data; ldr x10,[x9] deref
    out = run([BTI, 0xF9402C48, 0xF9400109, 0xF940012A, RET],
              {"x2": M.L_ARGS})
    assert flags(out) == [(12, "load-deref-input")], flags(out)


def test_pointer_read_is_clean():
    # reading the user buffer through args->ptr is normal, not an address
    out = run([BTI, 0xF9402C48, 0xF9400109, RET], {"x2": M.L_ARGS})
    assert flags(out) == [], flags(out)


def test_object_plus_index_is_indexbase():
    # mov x8,x0 (base); ldr w9,[x2,#0x38] (user index); add x10,x8,x9;
    # ldr x11,[x10]
    out = run([BTI, 0xAA0003E8, 0xB9403849, 0x8B09010A, 0xF940014B, RET],
              {"x2": M.L_ARGS})
    assert flags(out) == [], flags(out)
    assert idx(out) == [(16, "load-obj+index")], idx(out)


def test_w_x_alias():
    # the scalar lands in w8; the deref uses x8 -- must share one taint slot
    out = run([BTI, 0xB9403848, 0xB9400109, RET], {"x2": M.L_ARGS})
    assert flags(out), "w8/x8 alias was not tracked"


def test_call_clobbers_caller_saved():
    # x8 = user value; bl (x0-x18 undefined); then ldr [x8] must NOT flag
    # bl +0 is 0x94000000 (target pc+0 = next insn; out of blob ok)
    out = run([BTI, 0xB9403848, 0x94000000, 0xB9400109, RET],
              {"x2": M.L_ARGS})
    assert flags(out) == [], flags(out)


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    bad = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:
            bad += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"\n{len(tests) - bad}/{len(tests)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
