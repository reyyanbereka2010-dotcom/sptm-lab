#!/usr/bin/env python3
"""Static sysctl_oid handler store audit.

Function-pointer surface the A<->B delta cannot see: the `sysctl()` syscall
walks `struct sysctl_oid` trees and dispatches `oid_handler` through a data
pointer, so a same-version 0-day here is invisible to §152's delta and was only
*partially* covered by its no-reachability own-body-changed scan.

This tool enumerates every `struct sysctl_oid` in the kernel data segments,
takes each `oid_handler`, and reports register-indexed kernel stores reachable
by direct calls (the shape that becomes an OOB write if the index is
attacker-sized).  Reuses the ioctl_audit graph/indexed-store engine.

struct sysctl_oid (arm64, from bsd/sys/sysctl.h):
  +0x00 oid_parent  (signed ptr)      +0x28 oid_name   (const char*)
  +0x08 oid_link    (SLIST next)      +0x30 oid_handler(int(*)(...))
  +0x10 oid_number  (int)             +0x38 oid_fmt    (const char*)
  +0x14 oid_kind    (int)             +0x40 oid_descr  (const char*)
  +0x18 oid_arg1    (void*)           +0x48 oid_version(int)
  +0x20 oid_arg2    (int)             +0x4c oid_refcnt (int)
  size 0x50

Usage:
  sysctl_audit.py [--image PATH] [--json OUT] [--max-depth N]
                  [--show-roots] [--show-stores] [--paths]
"""
import argparse
import collections
import json
import struct
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
import ioctl_audit as IA
from ioctl_audit import Img, fixup, valid_ptr, build_graph, reach, indexed_stores
from arm64_sweep import disasm_all  # noqa: E402

# CTLTYPE / CTLFLAG (bsd/sys/sysctl.h)
CTLTYPE = 0x0f
CTLFLAG_PERMANENT = 0x00200000
CTLFLAG_OID2 = 0x00400000
KNOWN_TYPE = {1, 2, 3, 4, 5}          # NODE INT STRING QUAD OPAQUE


def _cstr(img, va, maxlen=256):
    fo = img.fo(va)
    if fo is None:
        return None
    end = img.data.find(b"\0", fo, fo + maxlen)
    if end < 0:
        return None
    s = img.data[fo:end]
    if not s or any(b < 0x20 or b > 0x7e for b in s):
        return None
    return s.decode("ascii")


def scan_sysctl_oid(img):
    """Every struct sysctl_oid with a valid name string and oid_handler."""
    out = {}
    for name, vm, vsz, fo, fsz in img.data_segs:
        blob = img.data[fo:fo + fsz]
        for o in range(0, len(blob) - 0x50, 8):
            num = struct.unpack_from("<i", blob, o + 0x10)[0]
            kind = struct.unpack_from("<i", blob, o + 0x14)[0]
            if num < 0 or num > 0x8000:
                continue
            ctltype = kind & CTLTYPE
            if ctltype not in KNOWN_TYPE:
                continue
            if not (kind & (CTLFLAG_PERMANENT | CTLFLAG_OID2 |
                            0x80000000 | 0x40000000)):
                continue
            name_va = fixup(img, struct.unpack_from("<Q", blob, o + 0x28)[0])
            nm = _cstr(img, name_va) if name_va else None
            if not nm:
                continue
            hw = struct.unpack_from("<Q", blob, o + 0x30)[0]
            h_va = fixup(img, hw) if hw else None       # 0 == NULL handler
            if h_va is not None and h_va not in img.sset:
                continue                                 # keep NULL (node) oids
            fmt_va = fixup(img, struct.unpack_from("<Q", blob, o + 0x38)[0])
            fmt = _cstr(img, fmt_va) if fmt_va else None
            tva = vm + o
            out[tva] = dict(va=tva, section=name, name=nm,
                            number=num, kind=kind, ctltype=ctltype,
                            oid_handler=h_va, fmt=fmt)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=IA.IMAGE)
    ap.add_argument("--json", default=None)
    ap.add_argument("--max-depth", type=int, default=None)
    ap.add_argument("--show-roots", action="store_true")
    ap.add_argument("--show-stores", action="store_true")
    ap.add_argument("--paths", action="store_true")
    args = ap.parse_args()

    img = Img(args.image)
    print("functions: %d  (%#x..%#x)"
          % (len(img.starts), img.starts[0], img.starts[-1]))

    oids = scan_sysctl_oid(img)
    n_node = sum(1 for v in oids.values() if v["oid_handler"] is None)
    print("sysctl_oid nodes: %d  (%d with NULL handler = parent nodes)"
          % (len(oids), n_node))
    by_handler = collections.Counter(v["oid_handler"] for v in oids.values()
                                    if v["oid_handler"] is not None)
    print("distinct oid_handler values: %d" % len(by_handler))
    print("  top handlers:")
    for h, c in by_handler.most_common(12):
        print("    %#x  x%d" % (h, c))

    roots = sorted(set(by_handler))
    callees = build_graph(img)
    seen, parent = reach(roots, callees, args.max_depth)
    print("roots: %d   reachable funcs: %d" % (len(roots), len(seen)))
    if args.show_roots:
        for r in roots:
            print("  root %#x" % r)

    stores = indexed_stores(img, sorted(seen))
    u = collections.OrderedDict()
    for s, a, m, t in stores:
        u.setdefault(s, []).append((a, m, t))
    print("reachable funcs with indexed stores: %d   (total %d stores)"
          % (len(u), len(stores)))

    indirect = 0
    for s in seen:
        for ins in disasm_all(IA.MD, img.rd(s, img.end_of(s) - s), s):
            if ins.mnemonic in ("blr", "braa", "blraa", "braaz", "blraaz", "br"):
                indirect += 1
    print("indirect (unfollowed) sites: %d" % indirect)

    rows = []
    for s, a, m, t in stores:
        p = IA.path_to(s, parent, roots) if args.paths else None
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
        json.dump(dict(oids=[{k: (hex(v) if isinstance(v, int) else v)
                              for k, v in d.items()} for d in oids.values()],
                       roots=[hex(r) for r in roots],
                       reachable={hex(k): v for k, v in seen.items()},
                       stores=rows), open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)


if __name__ == "__main__":
    main()
