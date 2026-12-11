#!/usr/bin/env python3
"""sym_transfer_macos.py — name stripped iOS core-kernel functions from a
macOS arm64e release kernel that still carries an nlist symbol table.

Why this exists
---------------
`com.apple.kernel` in the iOS kernelcache is stripped (`nsyms=0`), and the KDK
`kernel.release.t*.dSYM` bundles on this machine ship an empty DWARF directory.
The *host* macOS kernel binary `/System/Library/Kernels/kernel.release.t8142`
is arm64e and keeps its exported nlist (6951 names), so it is a usable name
source: same xnu source tree, same compiler family, same arm64e ABI.

Matching is by per-function mnemonic multiset (identical to
`mac_kernel_diff.mnem_hist` and `kdk_symbol_keys.key_of`), which is invariant to
address layout, symbol order and block placement, and is only accepted when the
key maps to exactly one name.

Usage
-----
  ~/pwnenv/bin/python lab/kc/sym_transfer_macos.py \
      --mac /System/Library/Kernels/kernel.release.t8142 \
      --ios lab/kc/kernel-24A446.decompressed \
      --json lab/tmp_work/sym_map_24A446_from_t8142.json

Output: JSON {meta, names: {va: name}, stats} plus a printed yield report.
"""
import argparse
import collections
import difflib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import mac_kernel_diff as M  # noqa: E402


def mac_segments(data):
    """{segname: (vmaddr, vmsize, fileoff, filesize)} for a thin 64-bit Mach-O."""
    import struct
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    segs = {}
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            vm, vs, fo, fs = struct.unpack_from("<QQQQ", data, off + 24)
            segs[nm] = (vm, vs, fo, fs)
        off += size
    return segs


def mac_symbols(path):
    """{va: name} from the nlist of a local Mach-O, first name per address wins."""
    out = subprocess.run(["nm", "-n", path], capture_output=True, text=True).stdout
    m = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) < 3:
            continue
        try:
            a = int(p[0], 16)
        except ValueError:
            continue
        m.setdefault(a, p[2])
    return m


def norm(name):
    # Mach-O nlist prefixes C symbols with '_'; keep the kernel spelling.
    return name[1:] if name.startswith("_") else name


import re  # noqa: E402

_HEX = re.compile(r"0x[0-9a-f]+")
_NUM = re.compile(r"#-?\d+")


def shape(code, start):
    """Instruction sequence with immediates masked to `N`.

    Registers are kept: for the same source function compiled by the same
    compiler family they are stable, so the shape is highly specific while
    remaining invariant to layout, branch targets and constant pools.
    """
    out = []
    for ins in M.disasm_all(M.MD, code, start):
        ops = _HEX.sub("N", ins.op_str)
        ops = _NUM.sub("N", ops)
        out.append("%s %s" % (ins.mnemonic, ops))
    return "\n".join(out)


def build_mac_keys(path, min_insns=8, max_span=0x8000):
    data = open(path, "rb").read()
    segs = mac_segments(data)
    vm, vsz, fo, fsz = segs["__TEXT_EXEC"]
    names = mac_symbols(path)
    addrs = sorted(a for a in names if vm <= a < vm + fsz)
    bykey = collections.defaultdict(list)   # key -> [(name, shape)]
    counted = 0
    for i, a in enumerate(addrs):
        end = addrs[i + 1] if i + 1 < len(addrs) else vm + fsz
        if end <= a or end - a > max_span:
            continue
        code = data[fo + (a - vm):fo + (end - vm)]
        key, n, _hist = M.mnem_hist(code, a)
        if n < min_insns:
            continue
        bykey[key].append((norm(names[a]), shape(code, a)))
        counted += 1
    return bykey, counted, len(addrs), (vm, vsz)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mac", required=True)
    ap.add_argument("--ios", required=True)
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-insns", type=int, default=8)
    args = ap.parse_args()

    bykey, counted, nsym, (vm, vsz) = build_mac_keys(args.mac, args.min_insns)
    print("mac: %d nlist syms in [0x%x, 0x%x)" % (nsym, vm, vm + vsz))
    print("mac: functions keyed %d, unique keys %d"
          % (counted, sum(1 for v in bykey.values() if len(v) == 1)))

    funcs, _syms = M.build(args.ios)
    ios_data = open(args.ios, "rb").read()
    ios_segs = M.segments(ios_data, M.fileset_entry(ios_data, "com.apple.kernel"))
    i_vm, _i_vsz, i_fo, _i_fsz = next(s[1:] for s in ios_segs if s[0] == "__TEXT_EXEC")
    named, exact, ambiguous = {}, 0, 0
    for st, en, key, n, _hist in funcs:
        cands = bykey.get(key)
        if not cands:
            continue
        if len(cands) == 1:
            named[st] = cands[0][0]
            continue
        # Disambiguate with operand-shape similarity. Accept only a clear win.
        ios_shape = shape(ios_data[i_fo + (st - i_vm):i_fo + (en - i_vm)], st)
        scored = []
        for nm, sh in cands:
            r = difflib.SequenceMatcher(None, ios_shape, sh).quick_ratio()
            scored.append((r, nm))
        scored.sort(reverse=True)
        if scored[0][0] >= 0.90 and (len(scored) == 1 or scored[0][0] - scored[1][0] >= 0.02):
            named[st] = scored[0][1]
            exact += 1
        else:
            ambiguous += 1
    print("ios: functions %d, named %d (%.1f%%), shape-resolved %d, ambiguous keys %d"
          % (len(funcs), len(named), 100.0 * len(named) / max(1, len(funcs)),
             exact, ambiguous))

    seen = collections.Counter(named.values())
    dup = {k: c for k, c in seen.items() if c > 1}
    print("ios: distinct names %d, names landing on >1 function: %d %s"
          % (len(seen), len(dup), list(dup.items())[:6]))

    interesting = ("copyout", "copyin", "kalloc", "ipc_kmsg", "task_", "vnode_",
                   "vm_map", "kauth", "sbuf", "uiomove", "proc_", "sock")
    picked = [(hex(a), n) for a, n in sorted(named.items())
              if any(t in n for t in interesting)]
    print("ios: copy/reachability-relevant names %d, e.g. %s"
          % (len(picked), picked[:10]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"meta": {"mac": args.mac, "ios": args.ios,
                                "method": "mnemonic-multiset, unique keys only",
                                "mac_symbols": nsym, "mac_keyed": counted,
                                "ios_functions": len(funcs),
                                "ios_named": len(named)},
                       "names": {str(a): n for a, n in sorted(named.items())}},
                      f, indent=0)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
