#!/usr/bin/env python3
"""Syscall-surface audit: enumerate bsd_syscall_table (and mach_trap_table),
build the call graph from every entry point, and intersect the transitive
reachable set with the A<->B changed functions.

Entry layout in both kernelsets (24-byte struct):
    +0x00  sy_call        chained ptr (arm64e auth rebase, target = low32)
    +0x08  sy_arg_munge   chained ptr or 0
    +0x10  packed: (arg_bytes<<32) | (narg<<48) | flags

Changed-function detection is done two ways, because the mnemonic-multiset key
is blind to a fix that only redirects a `bl` to a new validated helper:
  (1) mnemonic multiset (kernel_func_match.mnem_key);
  (2) mnemonic multiset + sorted multiset of direct-callee mnemonic keys.

The interesting output is `changed AND reachable`, and per candidate the
`fn_band_diff` shape (a newly inserted guard dominating a register-indexed
store == a write primitive; a new guard gating a call == a validation fix).

Usage:
  syscall_surface.py [--json OUT] [--mach]
"""
import argparse
import bisect
import collections
import json
import struct
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_REPO, 'lab'))
import capstone
import funcstarts
import kernel_func_match as KFM
from arm64_sweep import disasm_all  # noqa: E402

HERE = _HERE
A_PATH = HERE + "/kernel-24A446.decompressed"
B_PATH = HERE + "/kernel-24B119.decompressed"
IMAGE_BASE = 0xfffffff007004000

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# bsd_syscall_table / mach_trap_table VAs come from the stripped-image symbol
# table for 24A446 (kernel-24A446.decompressed.symbols.json).
BSD_TABLE = 0xfffffff007c252d0
MACH_TABLE = 0xfffffff007bf4018


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

class MachO:
    """Top-level container of the (kext-collection) decompressed kernel."""

    def __init__(self, path):
        self.data = open(path, "rb").read()
        f = self.data
        ncmds = struct.unpack_from("<I", f, 16)[0]
        off = 32
        self.segs = []
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", f, off)
            if cmd == 0x19:
                name = f[off + 8:off + 24].split(b"\0")[0].decode()
                vm, vsz, fo, fsz = struct.unpack_from("<QQQQ", f, off + 24)
                self.segs.append((name, vm, vsz, fo, fsz))
            off += size

    def fo(self, va):
        for _, vm, vsz, fo, _ in self.segs:
            if vm <= va < vm + vsz:
                return fo + (va - vm)
        return None

    def q(self, va):
        o = self.fo(va)
        return struct.unpack_from("<Q", self.data, o)[0] if o is not None else None


def fixup(w):
    """arm64e chained pointer -> VA (or None for a bind ordinal)."""
    if w is None:
        return None
    if (w >> 63) & 1:                       # auth rebase
        return IMAGE_BASE + (w & 0xffffffff)
    return IMAGE_BASE + (w & 0xffffffff)


def parse_bsd(path=A_PATH):
    if kcimage is not None:
        kcimage.guard(path)
    m = MachO(path)
    _, _, starts = funcstarts.decode(m.data, "com.apple.kernel")
    sset = set(starts)
    out, i = [], 0
    while True:
        base = BSD_TABLE + i * 24
        call = fixup(m.q(base))
        if call is None or call not in sset:
            break
        pk = m.q(base + 16)
        out.append(dict(idx=i, call=call, munge=fixup(m.q(base + 8)),
                        arg_bytes=(pk >> 32) & 0xffff,
                        narg=(pk >> 48) & 0xffff, flags=pk & 0xffffffff))
        i += 1
    return out


def parse_mach(path=A_PATH):
    if kcimage is not None:
        kcimage.guard(path)
    m = MachO(path)
    _, _, starts = funcstarts.decode(m.data, "com.apple.kernel")
    sset = set(starts)
    out, i = [], 0
    while True:
        base = MACH_TABLE + i * 24
        fn = fixup(m.q(base + 8))
        if fn is None or fn not in sset:
            break
        out.append(dict(idx=i, call=fn))
        i += 1
    return out


def analyze(path):
    data = open(path, "rb").read()
    _, _, st = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(st)
    sset = set(starts)
    k = KFM.fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in KFM.segments(data, k)
                            if s[0] == "__TEXT_EXEC")
    text = data[fo:fo + fsz]
    mkey, callees = {}, {}
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else s + 0x400
        mkey[s] = KFM.mnem_key(text[s - vm:end - vm], s)[0]
        outs = []
        for ins in disasm_all(MD, text[s - vm:end - vm], s):
            if ins.mnemonic in ("bl", "b") and ins.operands:
                op = ins.operands[0]
                if op.type == capstone.arm64.ARM64_OP_IMM:
                    t = op.imm & ((1 << 64) - 1)
                    if t in sset and not (s <= t < end):
                        outs.append(t)
        callees[s] = outs
    sig = {}
    for s in starts:
        cc = collections.Counter(mkey.get(t, "EXT") for t in callees[s])
        sig[s] = mkey[s] + "|" + ";".join("%s=%d" % (k2, v)
                                          for k2, v in sorted(cc.items()))
    return dict(starts=starts, mkey=mkey, callees=callees, sig=sig)


def changed(A, B, by_sig=False):
    ka = A["sig" if by_sig else "mkey"]
    kb = B["sig" if by_sig else "mkey"]
    ca = collections.Counter(ka.values())
    cb = collections.Counter(kb.values())
    only_a = set(s for s, h in ka.items() if cb.get(h, 0) < ca[h])
    return only_a


def reach(roots, callees):
    seen = {}
    dq = collections.deque()
    for r in roots:
        if r in callees:
            seen[r] = 0
            dq.append(r)
    while dq:
        u = dq.popleft()
        for v in callees.get(u, ()):
            if v not in seen:
                seen[v] = seen[u] + 1
                dq.append(v)
    return seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--mach", action="store_true")
    args = ap.parse_args()

    sysents = parse_bsd()
    traps = parse_mach()
    print("bsd_syscall_table entries: %d (idx 0..%d)" % (len(sysents), len(sysents) - 1))
    print("mach_trap_table entries : %d" % len(traps))

    A = analyze(A_PATH)
    B = analyze(B_PATH)
    print("A funcs %d  B funcs %d" % (len(A["starts"]), len(B["starts"])))

    ca_m = changed(A, B, False)
    ca_s = changed(A, B, True)
    print("changed-A (mnemonic): %d   (+callee-sig): %d"
          % (len(ca_m), len(ca_s)))

    roots_bsd = [e["call"] for e in sysents]
    roots = roots_bsd + ([e["call"] for e in traps] if args.mach else [])
    seen = reach(roots, A["callees"])
    print("reachable from %d entry points: %d"
          % (len(roots), len(seen)))
    inter = sorted((seen[a], a) for a in (set(seen) & ca_s))
    print("changed AND reachable: %d" % len(inter))

    # syscall-index attribution for direct hits
    idx_of = {e["call"]: e["idx"] for e in sysents}
    rows = []
    for d, a in inter:
        rows.append(dict(a=hex(a), d=d, syscall_idx=idx_of.get(a)))
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)
    for r in rows:
        if r["d"] <= 2:
            print("  d=%d %s  syscall_idx=%s"
                  % (r["d"], r["a"], r["syscall_idx"]))


if __name__ == "__main__":
    main()
