#!/usr/bin/env python3
"""Static ioctl-handler store audit (absolute, not a delta).

The per-fd ioctl sweep already ruled out copy-length (user-buffer overrun)
bugs.  This tool answers the *other* question: does any ioctl handler
reachable from the open fd set contain a register-indexed kernel store whose
index is sourced from the ioctl data buffer -- a kernel copy of
IOCPARM_LEN(com) attacker bytes (see bsd/kern/sys_generic.c ioctl())?

Pipeline:
  1. Scan the image for every `struct fileops` table (fo_type 1..11) and every
     `struct cdevsw`-shaped table; take each table's concrete `fo_ioctl` /
     `d_ioctl`.
  2. Build the direct-call graph (bl / unconditional b) over LC_FUNCTION_STARTS.
  3. BFS the transitive reachable set from those ioctl roots.
  4. Disassemble each reachable function and report register-indexed stores
     (`str/stur/stp Xt,[Xn,Xm{,LSL #k}]`) -- the shape that becomes an OOB
     kernel write if Xm is attacker-sized.  Indirect (register) calls are not
     followed, so the reachable set is a lower bound.

Usage:
  ioctl_audit.py [--image PATH] [--json OUT] [--max-depth N]
                 [--show-roots] [--show-stores]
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
import capstone
import funcstarts
import kernel_func_match as KFM
from arm64_sweep import disasm_all  # noqa: E402

HERE = _HERE
IMAGE = HERE + "/kernel-24A446.decompressed"
IMAGE_BASE = 0xfffffff007004000

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

EXEC = ("__TEXT_EXEC", "__TEXT", "__TEXT_BOOT_EXEC")
DATA = ("__DATA_CONST", "__DATA", "__DATA_SPTM", "__KLDDATA", "__BOOTDATA")


class Img:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        self.k = KFM.fileset_entry(d, "com.apple.kernel")
        self.segs = KFM.segments(d, self.k)
        _, _, st = funcstarts.decode(d, "com.apple.kernel")
        self.starts = sorted(st)
        self.sset = set(st)
        self.exec_segs = [s for s in self.segs if s[0] in EXEC]
        self.data_segs = [s for s in self.segs
                          if s[0] in DATA and s[2] > 0]

    def fo(self, va):
        for name, vm, vsz, fo, fsz in self.segs:
            if vm <= va < vm + vsz:
                return fo + (va - vm)
        return None

    def q(self, va):
        o = self.fo(va)
        if o is None or o + 8 > len(self.data):
            return None
        return struct.unpack_from("<Q", self.data, o)[0]

    def rd(self, va, n=None):
        for name, vm, vsz, fo, fsz in self.exec_segs:
            if vm <= va < vm + vsz:
                o = fo + (va - vm)
                end = fo + fsz
                return self.data[o:end] if n is None else self.data[o:o + n]
        return b""

    def end_of(self, s):
        i = bisect.bisect_right(self.starts, s)
        return self.starts[i] if i < len(self.starts) else s + 0x400


def fixup(img, w):
    """arm64e chained pointer -> VA (None for a bind ordinal)."""
    if w is None:
        return None
    if (w >> 63) & 1:                       # authenticate/rebase
        return IMAGE_BASE + (w & 0xffffffff)
    return IMAGE_BASE + (w & 0xffffffff)


def valid_ptr(img, w):
    """(va, ok) -- ok means the fixed-up target is a known function start."""
    va = fixup(img, w)
    return va, (va in img.sset)


def scan_fileops(img):
    """Every struct fileops-shaped table: fo_type 1..11, mandatory ops valid."""
    seen = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 64, 8):
            typ = struct.unpack_from("<I", blob, o)[0]
            if typ < 1 or typ > 11:
                continue
            ptrs = {}
            good = 0
            for slot, off in (("read", 8), ("write", 16), ("ioctl", 24),
                              ("select", 32), ("close", 40), ("kqfilter", 48),
                              ("drain", 56)):
                w = struct.unpack_from("<Q", blob, o + off)[0]
                va, ok = valid_ptr(img, w)
                ptrs[slot] = va
                if ok:
                    good += 1
            if not (ptrs["read"] in img.sset and ptrs["write"] in img.sset
                    and ptrs["ioctl"] in img.sset):
                continue
            if good < 5:
                continue
            tva = vm + o
            if tva in seen:
                continue
            seen[tva] = dict(va=tva, section=name, fo_type=typ, ops=ptrs)
    return list(seen.values())


def scan_cdevsw(img):
    """cdevsw-shaped tables: valid d_ioctl at +0x20, small d_type at +0x68."""
    out = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 0x70, 8):
            dw = struct.unpack_from("<Q", blob, o + 0x20)[0]
            diva, diok = valid_ptr(img, dw)
            if not diok or diva is None:
                continue
            dt = struct.unpack_from("<i", blob, o + 0x68)[0]
            if dt < 0 or dt > 64:
                continue
            fn = 0
            for off in (0, 8, 0x10, 0x18):     # open/close/read/write
                w = struct.unpack_from("<Q", blob, o + off)[0]
                _, ok = valid_ptr(img, w)
                fn += ok
            if fn < 1:
                continue
            tva = vm + o
            out.setdefault(tva, dict(va=tva, section=name,
                                     d_ioctl=diva, d_type=dt, nfcn=fn))
    return list(out.values())


def scan_protosw(img):
    """Resolve concrete pru_control handlers via struct protosw.

    struct protosw (kernel-private): pr_usrreqs at +0x48.  struct pr_usrreqs:
    pru_flags at +0, pru_control at +0x40 (8th fn ptr).  pr_type stays in a
    small range, which is the discriminator that a bare pr_usrreqs scan lacks
    (dense 23-pointer tables are otherwise indistinguishable from vnops).
    """
    out = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 0xb0, 8):
            typ = struct.unpack_from("<H", blob, o + 0x20)[0]
            if typ < 1 or typ > 20:
                continue
            ur = fixup(img, struct.unpack_from("<Q", blob, o + 0x48)[0])
            if ur is None:
                continue
            uo = img.fo(ur)
            if uo is None:
                continue
            pc = fixup(img, struct.unpack_from("<Q", img.data, uo + 0x40)[0])
            if pc in img.sset:
                proto = struct.unpack_from("<H", blob, o + 0x22)[0]
                tva = vm + o
                out.setdefault((ur, pc), []).append((tva, typ, proto))
    return out


def build_graph(img):
    callees = {}
    for s in img.starts:
        e = img.end_of(s)
        outs = set()
        for ins in disasm_all(MD, img.rd(s, e - s), s):
            if ins.mnemonic in ("bl", "b") and ins.operands:
                op = ins.operands[0]
                if op.type == capstone.arm64.ARM64_OP_IMM:
                    t = op.imm & ((1 << 64) - 1)
                    if t in img.sset and not (s <= t < e):
                        outs.add(t)
        callees[s] = sorted(outs)
    return callees


def reach(roots, callees, max_depth=None):
    seen = {}
    parent = {}
    dq = collections.deque()
    for r in roots:
        if r in callees and r not in seen:
            seen[r] = 0
            dq.append(r)
    while dq:
        u = dq.popleft()
        if max_depth is not None and seen[u] >= max_depth:
            continue
        for v in callees.get(u, ()):
            if v not in seen:
                seen[v] = seen[u] + 1
                parent[v] = u
                dq.append(v)
    return seen, parent


def path_to(func, parent, roots):
    rset = set(roots)
    chain = [func]
    while chain[-1] not in rset:
        p = parent.get(chain[-1])
        if p is None:
            break
        chain.append(p)
    chain.reverse()
    return chain


STORE_OPS = {"str", "strb", "strh", "stur", "sturb", "sturh",
             "stp", "stnp", "st1"}


def indexed_stores(img, funcs):
    """(func, addr, mnemonic, text) for every register-indexed store."""
    out = []
    for s in funcs:
        e = img.end_of(s)
        for ins in disasm_all(MD, img.rd(s, e - s), s):
            if ins.mnemonic not in STORE_OPS:
                continue
            for op in ins.operands:
                if op.type != capstone.arm64.ARM64_OP_MEM:
                    continue
                if op.mem.base != 0 and op.mem.index != 0:
                    out.append((s, ins.address, ins.mnemonic, ins.op_str))
                    break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=IMAGE)
    ap.add_argument("--json", default=None)
    ap.add_argument("--max-depth", type=int, default=None)
    ap.add_argument("--show-roots", action="store_true")
    ap.add_argument("--show-stores", action="store_true")
    ap.add_argument("--paths", action="store_true")
    ap.add_argument("--seeds", default=None,
                    help="comma-separated hex roots; overrides table scan")
    args = ap.parse_args()

    img = Img(args.image)
    print("functions: %d  (%#x..%#x)"
          % (len(img.starts), img.starts[0], img.starts[-1]))

    fos = scan_fileops(img)
    cds = scan_cdevsw(img)
    print("fileops tables: %d   cdevsw tables: %d" % (len(fos), len(cds)))
    print("  fileops by fo_type:",
          dict(sorted(collections.Counter(t["fo_type"] for t in fos).items())))

    SOO = 0xfffffff00a79672c
    for t in fos:
        if t["ops"]["ioctl"] == SOO:
            print("  socketops @ %#x (%s) ioctl=%#x"
                  % (t["va"], t["section"], t["ops"]["ioctl"]))

    protosw = scan_protosw(img)
    print("protosw tables: %d   distinct pru_control: %d"
          % (sum(len(v) for v in protosw.values()), len(protosw)))
    for (ur, pc), tbls in sorted(protosw.items(), key=lambda kv: -len(kv[1])):
        print("  pru_control=%#x  (usrreqs=%#x, %d protosw)"
              % (pc, ur, len(tbls)))

    roots = sorted({t["ops"]["ioctl"] for t in fos if t["ops"]["ioctl"]}
                   | {t["d_ioctl"] for t in cds}
                   | {pc for _, pc in protosw})
    if args.seeds:
        roots = sorted(int(x, 16) for x in args.seeds.split(",") if x)
    graph = build_graph(img)
    seen, parent = reach(roots, graph, args.max_depth)
    print("ioctl roots: %d   reachable funcs: %d" % (len(roots), len(seen)))

    if args.show_roots:
        for r in roots:
            print("  root %#x" % r)

    stores = indexed_stores(img, sorted(seen))
    print("reachable funcs with indexed stores: %d   (total %d stores)"
          % (len({s for s, _, _, _ in stores}), len(stores)))

    # graph boundary: indirect (register) calls/blocks are not followed, so the
    # reachable set is a lower bound.  Count them so the boundary is explicit.
    indirect = []
    for s in seen:
        for ins in disasm_all(MD, img.rd(s, img.end_of(s) - s), s):
            if ins.mnemonic in ("blr", "braa", "blraa", "braaz", "blraaz",
                                "br"):
                indirect.append((s, ins.address, ins.mnemonic))
    print("indirect (unfollowed) call/branch sites in reachable set: %d"
          % len(indirect))

    rows = []
    for s, a, m, t in stores:
        p = path_to(s, parent, roots) if args.paths else None
        rows.append(dict(func=hex(s), depth=seen.get(s), addr=hex(a),
                         mnem=m, text=t,
                         path=[hex(x) for x in p] if p else None))
    if args.show_stores:
        for r in rows:
            print("  d=%-2s %-14s %#010x  %-6s %s"
                  % (r["depth"], r["func"], int(r["addr"], 16),
                     r["mnem"], r["text"]))
            if r["path"]:
                print("       path: %s" % " -> ".join(r["path"]))
    if args.json:
        json.dump(dict(fileops=fos, cdevsw=cds,
                       protosw=[dict(usrreqs=hex(ur), pru_control=hex(pc),
                                     tables=[hex(a) for a, _, _ in tbls])
                                for (ur, pc), tbls in protosw.items()],
                       roots=[hex(r) for r in roots],
                       reachable={hex(k): v for k, v in seen.items()},
                       indirect_sites=[dict(func=hex(f), addr=hex(a), mnem=m)
                                       for f, a, m in indirect],
                       stores=rows), open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
