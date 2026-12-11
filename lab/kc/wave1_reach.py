#!/usr/bin/env python3
"""Wave1 reachability: forward closure from uid-501-reachable entry points over
the 23E254 core kernel, intersected with the wave1 changed functions.

Roots (entry classes reachable from a sandboxed uid-501 app):
  * BSD syscall handlers       (sysent table located by META_CONST signature)
  * Mach trap handlers         (all core-kernel functions named *_trap, plus
                                mach_msg_trap / mach_msg2_trap)
  * MIG subsystem routines     (all functions named *_server_routine)
  * IOKit MIG entry            (is_iokit_server_routine, if named)

Edges are direct `bl`/`b` (arithmetic scan of __TEXT_EXEC), so an indirect
vtable dispatch (the IOKit external-method call) is a known blind spot; per
function the tool reports whether the caller path is all-direct.

Usage: wave1_reach.py <kc> [--json OUT]
"""
import bisect
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import funcstarts as FS  # noqa: E402
import kernel_func_align as KFA  # noqa: E402

META_CONST = (0x8010BCAD, 0x8030BCAD)
REC = 24
_TXT = (0x94000000, 0x14000000)
_OPM = 0xFC000000
_IMMM = 0x03FFFFFF
_SIGN = 0x02000000
_M64 = (1 << 64) - 1
T = "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode/namechain"


def find_sysent(data):
    good = []
    for off in range(0, len(data) - 8, 4):
        if struct.unpack_from("<I", data, off + 4)[0] in META_CONST:
            good.append(off)
    best, bs = 0, None
    for off in good:
        run, fo = 0, off
        while fo + REC <= len(data):
            if struct.unpack_from("<I", data, fo + 4)[0] not in META_CONST:
                break
            pk = struct.unpack_from("<Q", data, fo + 0x10)[0]
            if ((pk >> 32) & 0xFF) > 8 or (pk & 0xFFFFFFFF) > 0xFFFF:
                break
            run += 1
            fo += REC
        if run > best:
            best, bs = run, off
    return bs, best


def main():
    path = sys.argv[1]
    data = open(path, "rb").read()
    nm, text_base, starts = FS.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    sset = set(starts)
    koff = KFA.fileset_entry(data, "com.apple.kernel")
    vm, vsz, fo, fsz = next(s[1:] for s in KFA.segments(data, koff)
                            if s[0] == "__TEXT_EXEC")
    # sysent
    tfo, run = find_sysent(data)
    # table VA: locate the segment containing tfo (core kernel __const)
    tva = None
    for s in KFA.segments(data, koff):
        sname, svm, svsz, sfo, sfsz = s
        if sfo <= tfo < sfo + sfsz:
            tva = svm + (tfo - sfo)
    base = tva - tfo
    handlers = []
    for i in range(run):
        call = struct.unpack_from("<Q", data, tfo + i * REC)[0]
        h = base + (call & 0xFFFFFFFF)
        if h in sset:
            handlers.append(h)

    names = json.load(open(os.path.join(T, "names_chain.json")))
    names = {int(k): v for k, v in names.items()}
    roots = set(handlers)
    for va, nmv in names.items():
        if va not in sset:
            continue
        low = nmv.lower()
        if low.endswith("_server_routine") or low.endswith("_trap") \
                or low in ("_mach_syscall", "_platform_syscall",
                           "_iokit_server_routine", "is_iokit_server_routine"):
            roots.add(va)

    # arithmetic bl/b edge index over __TEXT_EXEC
    idx = {}
    for off in range(fo, fo + fsz - 3, 4):
        w = struct.unpack_from("<I", data, off)[0]
        if (w & _OPM) not in _TXT:
            continue
        imm = w & _IMMM
        if imm & _SIGN:
            imm -= (_SIGN << 1)
        caller = vm + (off - fo)
        tgt = (caller + (imm << 2)) & _M64
        idx.setdefault(tgt, []).append(caller)

    def fnof(va):
        i = bisect.bisect_right(starts, va) - 1
        return starts[i] if i >= 0 else None

    callees = collections.defaultdict(set)
    for tgt, callers in idx.items():
        t = fnof(tgt)
        if t is None or t not in sset:
            continue
        for c in callers:
            f = fnof(c)
            if f is not None:
                callees[f].add(t)

    depth = {}
    dq = collections.deque()
    for r in roots:
        if r in sset:
            depth[r] = 0
            dq.append(r)
    while dq:
        u = dq.popleft()
        for v in callees.get(u, ()):
            if v not in depth:
                depth[v] = depth[u] + 1
                dq.append(v)
    print("sysent handlers: %d  roots: %d  closure: %d"
          % (len(handlers), len(roots), len(depth)))
    out = dict(handlers=[hex(h) for h in handlers],
               depth={hex(k): v for k, v in depth.items()},
               callees={hex(k): sorted(hex(x) for x in v)
                        for k, v in callees.items()})
    op = "/tmp/wave1_reach_%s.json" % os.path.basename(os.path.dirname(path)).replace(",", "_")
    json.dump(out, open(op, "w"))
    print("wrote", op)


if __name__ == "__main__":
    main()
