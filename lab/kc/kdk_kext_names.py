#!/usr/bin/env python3
"""Name the stripped iOS kext functions of a kernelcache by transferring names
from the matching macOS Kernel Debug Kit *Extension* kexts.

Why this exists. `kernel-24A446.decompressed.symbols.json` was built from the
macOS kernel.release, which contains the XNU core and no kexts, so it names the
core and a handful of kext vtables but leaves every kext *function* unnamed.
The KDK also ships `System/Library/Extensions/<Name>.kext`, and each bundle's
CFBundleIdentifier is the exact iOS fileset entry name (e.g. the macOS
`AppleM2ScalerCSC.kext` is `com.apple.driver.AppleM2ScalerCSCDriver`). So the
kexts can be paired by identifier with no guessing.

Method. Same source compiled with the same toolchain yields the same
instruction-*mnemonic* multiset on both platforms, so the per-function key in
`kernel_func_match.mnem_key` transfers a name whenever it is unique. A name is
taken only when its key has exactly one candidate on the macOS side.

Usage:
  kdk_kext_names.py --ios <kernel.decompressed>
                    [--kdk-ext <System/Library/Extensions>]
                    [--kext SUBSTR ...] [--merge EXISTING.symbols.json]
                    [--out NEW.symbols.json] [--min-insns 8] [--limit N]
                    [--json-stats OUT.json]
"""
import argparse
import collections
import json
import os
import plistlib
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import funcstarts                                          # noqa: E402
import kernel_func_match as KF                             # noqa: E402
from dart_kext_analyze import find_fileset_entries         # noqa: E402
from kext_callers import kext_regions                      # noqa: E402

EXT_SUFFIX = ("lab/tmp_work/kdk_270/full/KDK.pkg/Payload/"
              "System/Library/Extensions")


def _has_bundles(d):
    try:
        return any(n.endswith(".kext") and
                   os.path.exists(os.path.join(d, n, "Contents", "Info.plist"))
                   for n in os.listdir(d))
    except OSError:
        return False


def default_ext():
    """First Extensions dir that actually carries kext Info.plists.

    The repo checkout and the sibling `sptm-resources` tree both hold a
    `lab/tmp_work/kdk_270/...`; one of them may be a partial extraction (binaries
    without Info.plist), so probe both instead of pinning one.
    """
    root = os.path.dirname(os.path.dirname(HERE))
    cands = [os.environ.get("KDK_EXT_DIR"),
             os.path.join(root, EXT_SUFFIX),
             os.path.join(os.path.dirname(root), "sptm-resources", EXT_SUFFIX)]
    for c in cands:
        if c and _has_bundles(c):
            return c
    return cands[1]


def thin_slice(path, dest):
    """Write the first (arm64e) slice of a Mach-O to `dest`; return `dest`."""
    raw = open(path, "rb").read()
    magic = struct.unpack_from(">I", raw, 0)[0]
    if magic in (0xCAFEBABE, 0xCAFEBABF):
        narch = struct.unpack_from(">I", raw, 4)[0]
        for i in range(narch):
            cputype, cpusub, off, size, _al = struct.unpack_from(
                ">IIIII", raw, 8 + i * 20)
            if cputype == 0x0100000C and (cpusub & 0xFF) == 0x02:
                break
        else:
            cputype, cpusub, off, size, _al = struct.unpack_from(
                ">IIIII", raw, 8)
        open(dest, "wb").write(raw[off:off + size])
    else:
        open(dest, "wb").write(raw)
    return dest


def macho_segments(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    segs = {}
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            segs[nm] = struct.unpack_from("<QQQQ", data, off + 24)
        off += size
    return segs


def text_symbols(thin):
    out = subprocess.run(["nm", "-n", thin], capture_output=True, text=True).stdout
    names = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) < 3:
            continue
        try:
            a = int(p[0], 16)
        except ValueError:
            continue
        if p[1] in ("t", "T"):
            names.setdefault(a, p[2])
    return names


def mac_keys(thin, min_insns):
    data = open(thin, "rb").read()
    segs = macho_segments(data)
    moff_cache = list(segs.values())

    def foff(va):
        for vm, vs, fo, fs in moff_cache:
            if vm <= va < vm + vs and 0 <= va - vm < fs:
                return fo + (va - vm)
        return None

    names = text_symbols(thin)
    addrs = sorted(names)
    tx = segs.get("__TEXT_EXEC") or segs.get("__TEXT")
    bykey = collections.defaultdict(list)
    for i, a in enumerate(addrs):
        if not (tx[0] <= a < tx[0] + tx[1]):
            continue
        end = addrs[i + 1] if i + 1 < len(addrs) else tx[0] + tx[1]
        if end <= a or end - a > 0x10000:
            continue
        o = foff(a)
        if o is None:
            continue
        k, n = KF.mnem_key(data[o:o + (end - a)], a)
        if n >= min_insns:
            bykey[k].append(names[a])
    return bykey


def ios_text_ranges(regions, kext):
    rs = []
    for f0, f1, va, kn, sn in regions:
        if kn == kext and sn.endswith("__text"):
            rs.append((va, va + (f1 - f0), f0, f1))
    return rs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ios", required=True)
    ap.add_argument("--kdk-ext", default=None,
                    help="System/Library/Extensions of an unpacked KDK; "
                         "auto-detected when omitted")
    ap.add_argument("--kext", action="append", default=None,
                    help="only kexts whose bundle id contains SUBSTR (repeatable)")
    ap.add_argument("--merge", default=None, help="existing symbols.json to keep")
    ap.add_argument("--out", default=None)
    ap.add_argument("--min-insns", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="stop after N kexts")
    ap.add_argument("--json-stats", default=None)
    args = ap.parse_args(argv)

    exts = args.kdk_ext
    if exts is None:
        exts = default_ext()
    elif not os.path.isabs(exts):
        exts = os.path.join(os.path.dirname(os.path.dirname(HERE)), exts)
    ios_data = open(args.ios, "rb").read()
    regions = kext_regions(ios_data)
    ios_kexts = {nm for _fo, _vm, nm in find_fileset_entries(ios_data)}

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
        except Exception:
            continue
        binp = os.path.join(exts, name, "Contents", "MacOS", name[:-5])
        if cid and os.path.exists(binp):
            bundles[cid] = binp

    pairs = [(cid, bundles[cid]) for cid in bundles if cid in ios_kexts]
    if args.kext:
        pairs = [(c, b) for c, b in pairs
                 if any(s in c for s in args.kext)]
    pairs.sort()
    if args.limit:
        pairs = pairs[:args.limit]

    merged = {}
    if args.merge and os.path.exists(args.merge):
        merged = dict(json.load(open(args.merge)))

    tmp = tempfile.mkdtemp(prefix="kdkkx_")
    stats = []
    total_new = 0
    for cid, binp in pairs:
        try:
            thin = thin_slice(binp, os.path.join(tmp, cid.replace("/", "_")))
            bykey = mac_keys(thin, args.min_insns)
            nm, _tb, starts = funcstarts.decode(ios_data, cid)
        except Exception as e:                                  # noqa: BLE001
            print(f"  ! {cid}: {e}")
            continue
        rngs = ios_text_ranges(regions, cid)

        def ioff(va):
            for lo, hi, fo, _f1 in rngs:
                if lo <= va < hi:
                    return fo + (va - lo)
            return None

        named = 0
        new = 0
        for i, a in enumerate(starts):
            end = starts[i + 1] if i + 1 < len(starts) else a + 0x400
            if end - a > 0x10000:
                continue
            o = ioff(a)
            if o is None:
                continue
            k, n = KF.mnem_key(ios_data[o:o + (end - a)], a)
            if n < args.min_insns:
                continue
            cand = bykey.get(k)
            if cand and len(cand) == 1:
                named += 1
                key = str(a)
                if key not in merged:
                    merged[key] = cand[0]
                    new += 1
        total_new += new
        stats.append({"kext": cid, "ios_funcs": len(starts),
                      "ios_named": named, "new_added": new})
        print(f"  {cid:52s} funcs={len(starts):6d} named={named:6d} new={new:6d}")

    print(f"\nkexts paired: {len(pairs)}   new names added: {total_new}"
          f"   map size: {len(merged)}")
    if args.out:
        json.dump(merged, open(args.out, "w"), indent=1, sort_keys=True)
        print(f"wrote {args.out}")
    if args.json_stats:
        json.dump(stats, open(args.json_stats, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
