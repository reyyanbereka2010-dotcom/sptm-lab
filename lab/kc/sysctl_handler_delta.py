#!/usr/bin/env python3
"""sysctl_handler_delta.py — bound delta for the WR|ANYBODY handler set.

[INPUT]: depends on sysctl_write_surface.parse_image (per-fileset function
         starts and data sections) and the two sysctl_write_surface JSONs
         (23E254 and 23F77) that name each writable node and its handler VA.
[OUTPUT]: pairs the WR|ANYBODY nodes by dotted path across the two builds,
          disassembles each distinct handler function body (bounded by the
          next known function start), and reports the per-handler mnemonic
          delta B-A with the boundary-shaped ops (cmp/tst/ccmp/cbz/cbnz/tbz/
          tbnz/b.*) that the newer build added before a store.
[POS]: this is the 23E254->23F77 bound pass over exactly the uid-501-writable
       sysctl handlers, done by handler VA from the oid struct rather than by
       name, so unnamed kext handlers (Image4, MCC, kperf) are covered too.

Usage:
  sysctl_handler_delta.py <kc23E254> <kc23F77> [--json OUT]
"""
import argparse
import collections
import json
import os
import sys
import bisect

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone                                    # noqa: E402
import sysctl_write_surface as S                   # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False
MD.skipdata = True

BRANCHISH = ("cmp", "tst", "ccmp", "cbz", "cbnz", "tbz", "tbnz")
BRANCHISH += tuple("b." + c for c in (
    "eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls",
    "ge", "lt", "gt", "le", "al"))


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def starts_of(data):
    st = set()
    for koff, kvm, kn in find_fileset_entries(data):
        s, _ = S.parse_image(data, koff, kvm)
        if s:
            st.update(s)
    return sorted(st)


def body(data, srt, va, cap=0x1000):
    off = va - S.BASE
    i = bisect.bisect_right(srt, va)
    end = srt[i] if i < len(srt) else va + cap
    end = min(end, va + cap)
    return data[off:off + (end - va)]


def hist(blob, va):
    c = collections.Counter()
    for ins in MD.disasm(blob, va):
        c[ins.mnemonic] += 1
    return c


def run(kc_a, kc_b, json_out):
    da = open(kc_a, "rb").read()
    db = open(kc_b, "rb").read()
    sa, sb = starts_of(da), starts_of(db)
    ja = json.load(open(os.path.join(HERE, "..", "..", "root16e", "findings",
                                     "data", "sysctl_write_surface_23E254.json")))
    jb = json.load(open(os.path.join(HERE, "..", "..", "root16e", "findings",
                                     "data", "sysctl_write_surface_23F77.json")))
    # pair by (kext, path): the same dotted path can exist in two kexts
    # (debug.mcc_clampwaycount lives in both AppleARMPlatform and AppleT8140MCC).
    pa = collections.defaultdict(set)
    pb = collections.defaultdict(set)
    for r in ja["anybody"]:
        if r["handler"]:
            pa[(r["kext"], r["path"])].add(int(r["handler"], 16))
    for r in jb["anybody"]:
        if r["handler"]:
            pb[(r["kext"], r["path"])].add(int(r["handler"], 16))

    rows = []
    for key in sorted(set(pa) | set(pb)):
        kext, path = key
        ha, hb = sorted(pa.get(key, ())), sorted(pb.get(key, ()))
        if not ha or not hb:
            rows.append(dict(kext=kext, path=path, status="missing-side",
                             a=[hex(x) for x in ha], b=[hex(x) for x in hb]))
            continue
        for xa, xb in zip(ha, hb):
            ba = body(da, sa, xa)
            bb = body(db, sb, xb)
            haa, hbb = hist(ba, xa), hist(bb, xb)
            added = {m: hbb[m] - haa.get(m, 0) for m in hbb
                     if hbb[m] - haa.get(m, 0) > 0}
            gain = sum(added.get(m, 0) for m in BRANCHISH)
            rows.append(dict(kext=kext, path=path, a=hex(xa), b=hex(xb),
                             a_n=sum(haa.values()), b_n=sum(hbb.values()),
                             bound_gain=gain,
                             added_branchish={m: added[m] for m in BRANCHISH
                                              if m in added},
                             changed=(haa != hbb)))
    rows.sort(key=lambda r: -r.get("bound_gain", 0))
    print("=== WR|ANYBODY handler delta 23E254 -> 23F77 ===")
    print("paired nodes: %d" % len(rows))
    changed = [r for r in rows if r.get("changed")]
    print("changed handler bodies: %d" % len(changed))
    for r in rows:
        if r.get("bound_gain"):
            print("  +%d branchish  %-46s %s -> %s  added=%s"
                  % (r["bound_gain"], r["path"], r["a"], r["b"],
                     r["added_branchish"]))
    for r in changed:
        if not r.get("bound_gain"):
            print("  CHANGED (no branch gain) %-36s %s -> %s  (%d->%d insns)"
                  % (r["path"], r["a"], r["b"], r["a_n"], r["b_n"]))
    if json_out:
        os.makedirs(os.path.dirname(json_out), exist_ok=True)
        json.dump(rows, open(json_out, "w"), indent=1)
        print("\n[wrote %s]" % json_out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("kc_a", nargs="?", default=os.path.join(
        here, "23E254", "23E254__iPhone17,5", "kernelcache.release.iPhone17,5"))
    ap.add_argument("kc_b", nargs="?", default=os.path.join(
        here, "26.5", "23F77__iPhone17,5", "kernelcache.release.iPhone17,5"))
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard_pair(args.kc_a, args.kc_b)
    return run(args.kc_a, args.kc_b, args.json)


if __name__ == "__main__":
    raise SystemExit(main())
