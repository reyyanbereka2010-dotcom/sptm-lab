#!/usr/bin/env python3
"""Name iOS kext *virtual methods* by aligning C++ vtables with the macOS twin.

Why this exists. `kdk_kext_names.py` transfers names function-by-function on a
mnemonic key. That works for the many kext functions whose body is identical on
both platforms, but it cannot name a large function that was compiled
differently on macOS (the A/B struct-layout churn is enough). Those functions
*are* still reachable by name, because they sit in a C++ vtable whose slot index
is stable across the two builds.

Method. For a kext present on both sides (paired by CFBundleIdentifier):
  1. name the iOS functions that the mnemonic key *does* resolve (anchors);
  2. resolve the iOS vtable slots (chained-fixup rebases) and the macOS slots
     (`dyld_info -fixups` + `nm`);
  3. find the single byte shift that maximises agreement between the iOS slot
     anchor names and the macOS slot names;
  4. with that shift, give every still-unnamed iOS slot target the macOS name
     of the slot it lines up with.
A shift is accepted only when it agrees on at least `--min-agree` slots.

Usage:
  kdk_kext_vtables.py --ios <kernel.decompressed> --sym <symbols.json>
                      [--kdk-ext DIR] [--kext SUBSTR ...]
                      [--out NEW.json] [--out-funcs ONLY_NEW.json]
                      [--json-stats OUT.json] [--min-agree 5]
"""
import argparse
import collections
import json
import os
import plistlib
import re
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import kdk_kext_names as KN                               # noqa: E402
import kernel_func_match as KF                            # noqa: E402
import funcstarts                                         # noqa: E402
from dart_kext_analyze import find_fileset_entries        # noqa: E402
from kext_callers import kext_regions                     # noqa: E402

IOS_BASE = 0xFFFFFFF007004000
FIX_RE = re.compile(r"^\s*\S+\s+\S+\s+(0x[0-9A-Fa-f]+)\s+(\S+)\s+(\S+)")


def dyld_fixups(thin):
    """addr -> int(target slice addr) for rebases, or ('sym', name) for binds."""
    out = subprocess.run(["dyld_info", "-fixups", thin],
                         capture_output=True, text=True).stdout
    fix = {}
    for line in out.splitlines():
        m = FIX_RE.match(line)
        if not m:
            continue
        a = int(m.group(1), 16)
        t = m.group(3)
        fix[a] = int(t, 16) if t.startswith("0x") else ("sym", t)
    return fix


def demangle(names):
    """Batch demangle with c++filt; returns {mangled: demangled}."""
    if not names:
        return {}
    p = subprocess.run(["c++filt"], input="\n".join(names),
                       capture_output=True, text=True)
    out = p.stdout.splitlines()
    return dict(zip(names, out))


def all_named(thin):
    """Every nlist symbol (any nm type, incl. section symbols like `__ZTV`)."""
    out = subprocess.run(["nm", "-n", thin], capture_output=True,
                         text=True).stdout
    names = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) < 3:
            continue
        try:
            a = int(p[0], 16)
        except ValueError:
            continue
        names.setdefault(a, p[2])
    return names


def mac_vtables(allnames):
    """class description -> vtable VA, from the macOS `__ZTV` symbols."""
    ztv = {a: n for a, n in allnames.items() if n.startswith("__ZTV")
           and not n.startswith("__ZTVN10__cxxabiv1")}
    dem = demangle(list(ztv.values()))
    out = {}
    for a, sym in ztv.items():
        d = dem.get(sym, "")
        if d.startswith("vtable for "):
            out[d[len("vtable for "):]] = a
    return out


def ios_vtables(symmap, lo=None, hi=None):
    out = {}
    for a, n in symmap.items():
        if n.startswith("vtable for "):
            ia = int(a)
            if lo is not None and not (lo <= ia < hi):
                continue
            out[n[len("vtable for "):]] = ia
    return out


def ios_word(data, va):
    return IOS_BASE + (struct.unpack_from("<Q", data, va - IOS_BASE)[0]
                       & 0xFFFFFFFF)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ios", required=True)
    ap.add_argument("--sym", required=True, help="existing symbols.json")
    ap.add_argument("--kdk-ext", default=None)
    ap.add_argument("--kext", action="append", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--out-funcs", default=None,
                    help="write only the newly derived method names")
    ap.add_argument("--json-stats", default=None)
    ap.add_argument("--min-agree", type=int, default=5)
    ap.add_argument("--range", type=lambda s: int(s, 0), default=0x400,
                    help="max vtable byte extent to scan (default 0x400)")
    args = ap.parse_args(argv)

    ios_data = open(args.ios, "rb").read()
    symmap = dict(json.load(open(args.sym)))
    regions = kext_regions(ios_data)
    ios_kexts = {nm for _fo, _vm, nm in find_fileset_entries(ios_data)}

    exts = args.kdk_ext or KN.default_ext()
    bundles = {}
    for name in sorted(os.listdir(exts)):
        if not name.endswith(".kext"):
            continue
        pl = os.path.join(exts, name, "Contents", "Info.plist")
        if not os.path.exists(pl):
            continue
        try:
            with open(pl, "rb") as f:
                cid = plistlib.load(f).get("CFBundleIdentifier")
        except Exception:                                        # noqa: BLE001
            continue
        binp = os.path.join(exts, name, "Contents", "MacOS", name[:-5])
        if cid and os.path.exists(binp):
            bundles[cid] = binp
    pairs = sorted((c, bundles[c]) for c in bundles if c in ios_kexts)
    if args.kext:
        pairs = [(c, b) for c, b in pairs
                 if any(s in c for s in args.kext)]

    tmp = tempfile.mkdtemp(prefix="kdkvt_")
    stats = []
    derived = {}
    total_new = 0
    # all iOS vtables once; per-kext we just filter by address range
    all_ivt = ios_vtables(symmap)
    for cid, binp in pairs:
        try:
            thin = KN.thin_slice(binp, os.path.join(tmp, cid.replace("/", "_")))
            bykey = KN.mac_keys(thin, 8)
            mname = all_named(thin)
            fix = dyld_fixups(thin)
            _nm, _tb, starts = funcstarts.decode(ios_data, cid)
        except Exception as e:                                    # noqa: BLE001
            print(f"  ! {cid}: {e}")
            continue
        rngs = KN.ios_text_ranges(regions, cid)

        # macOS slices are independent of iOS regions; only need dyld_info+nm
        if not fix or not mname:
            continue

        def ioff(va):
            for lo, hi, fo, _f1 in rngs:
                if lo <= va < hi:
                    return fo + (va - lo)
            return None

        # 1. mnemonic anchors
        ios_name = {}
        for i, a in enumerate(starts):
            end = starts[i + 1] if i + 1 < len(starts) else a + 0x400
            if end - a > 0x10000:
                continue
            o = ioff(a)
            if o is None:
                continue
            k, n = KF.mnem_key(ios_data[o:o + (end - a)], a)
            if n < 8:
                continue
            cand = bykey.get(k)
            if cand and len(cand) == 1:
                ios_name[a] = cand[0]

        def mtarget(va):
            t = fix.get(va)
            if isinstance(t, int):
                return mname.get(t)
            if isinstance(t, tuple):
                return t[1].split("/")[-1]
            return None

        mvt = mac_vtables(mname)
        ivt = {c: all_ivt[c] for c in mvt if c in all_ivt}
        mvt_addrs = sorted(set(mvt.values()))
        # a vtable slot is only usable when its chained-fixup word really is a
        # rebase to code of this kext; pure-virtual markers and bind/index
        # encodings decode to garbage otherwise.
        text_lo = min((r[0] for r in rngs), default=0)
        text_hi = max((r[1] for r in rngs), default=0)

        def iword(va):
            t = ios_word(ios_data, va)
            return t if text_lo <= t < text_hi else None

        def mac_end(va):
            import bisect as _b
            i = _b.bisect_right(mvt_addrs, va)
            return mvt_addrs[i] if i < len(mvt_addrs) else va + args.range

        hit = 0
        for cls, iva in ivt.items():
            mva = mvt.get(cls)
            if mva is None:
                continue
            extent = min(args.range, mac_end(mva) - mva)
            # 3. best shift
            best = None
            for shift in range(-0x200, 0x201, 8):
                ok = tot = 0
                for off in range(0, extent, 8):
                    a = ios_name.get(iword(iva + off) or 0)
                    b = mtarget(mva + off + shift) if off + shift >= 0 else None
                    if a and b:
                        tot += 1
                        if a == b:
                            ok += 1
                if best is None or ok > best[1]:
                    best = (shift, ok, tot)
            if not best or best[1] < args.min_agree:
                continue
            shift = best[0]
            for off in range(0, extent, 8):
                if off + shift < 0:
                    continue
                tgt = iword(iva + off)
                if tgt is None or tgt in ios_name:
                    continue
                mn = mtarget(mva + off + shift)
                if not mn:
                    continue
                key = str(tgt)
                if key not in symmap:
                    symmap[key] = mn
                    derived[key] = mn
                    total_new += 1
                    hit += 1
        stats.append({"kext": cid, "classes": len(ivt), "new_methods": hit})
        print(f"  {cid:52s} classes={len(ivt):5d} new_methods={hit:5d}")

    print(f"\nkexts: {len(pairs)}   new method names: {total_new}"
          f"   map size: {len(symmap)}")
    if args.out:
        json.dump(symmap, open(args.out, "w"), indent=1, sort_keys=True)
        print(f"wrote {args.out}")
    if args.out_funcs:
        json.dump(derived, open(args.out_funcs, "w"), indent=1, sort_keys=True)
    if args.json_stats:
        json.dump(stats, open(args.json_stats, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
