#!/usr/bin/env python3
"""Cache and name-chain the three core kernels.

Chain:  KDK 27.0 (full .dSYM names)  ->  24A446 core  ->  target 23E254 core.

Both hops are T8140 core-kernel alignments by mnemonic-histogram, so the hop is
positional inside equal-length difflib runs. This yields a name for every target
function whose slot is stable across the two builds, which is what a security
triage needs: "is this changed target function in a parser / syscall / ioctl?"

Artifacts written under CACHE (default the opencode temp dir):
  funcs_<tag>.json   cached {start,end,key,n} for a kernel
  names_<tag>.json   {va: name} after transfer

Usage:
  name_chain.py [--rebuild] [--json OUT]
"""
import argparse
import collections
import difflib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import kernel_func_align as K  # noqa: E402
import macho_kernel as MK  # noqa: E402

TMP = ("/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode")
CACHE = os.path.join(TMP, "namechain")
os.makedirs(CACHE, exist_ok=True)

KDK = os.path.expanduser(
    "~/sptm-resources/lab/tmp_work/kdk_270/full/KDK.pkg/Payload/System/"
    "Library/Kernels/kernel.release.t8140")
KDK_SYMS = os.path.expanduser(
    "~/sptm-resources/lab/tmp_work/kdk270_t8140_syms_raw.txt")
TARGET = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")
A446 = os.path.join(HERE, "kernel-24A446.decompressed")
A446_SYMS = os.path.join(HERE, "kernel-24A446.decompressed.symbols.json")
KDK_A446_SYMS = os.path.join(HERE, "..", "tmp_work", "kdk_names_24A446.json")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False
MD.skipdata = True


def _key(hist):
    return ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))


def load_fileset(path):
    path = os.path.abspath(path)
    fs = [f for f in K.load(path)]
    return [{"start": f["start"], "end": f["end"], "key": f["key"],
             "n": f["n"]} for f in fs]


def load_kdk(path, syms_path):
    d = open(path, "rb").read()
    starts = sorted(MK.funcstarts(d))
    syms = MK.load_syms(syms_path)
    out = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        off = MK.va_to_off(d, st)
        if off is None:
            continue
        ins = [x.mnemonic for x in MD.disasm(d[off:off + (end - st)], st)]
        if not ins:
            continue
        h = collections.Counter(ins)
        out.append({"start": st, "end": end, "key": _key(h), "n": len(ins),
                    "name": syms.get(st)})
    return out


def cached_funcs(tag, loader):
    p = os.path.join(CACHE, "funcs_%s.json" % tag)
    if not args.rebuild and os.path.exists(p):
        return json.load(open(p))
    f = loader()
    json.dump(f, open(p, "w"))
    return f


def load_names_json(*paths):
    out = {}
    for p in paths:
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        for k, v in d.items():
            try:
                a = int(k, 0)
            except ValueError:
                try:
                    a = int(k)
                except ValueError:
                    continue
            if isinstance(v, str) and a not in out:
                out[a] = v
    return out


def transfer(a_funcs, b_funcs, b_names):
    """{a_start: name} by positional agreement inside difflib runs."""
    sm = difflib.SequenceMatcher(None, [f["key"] for f in a_funcs],
                                 [f["key"] for f in b_funcs], autojunk=False)
    out = {}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if (i2 - i1) != (j2 - j1):
            continue
        for k in range(i2 - i1):
            nm = b_names.get(b_funcs[j1 + k]["start"])
            if nm:
                out[a_funcs[i1 + k]["start"]] = nm
    return out


def main():
    global args
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--json", default=os.path.join(CACHE, "names_chain.json"))
    args = ap.parse_args()

    kdk = cached_funcs("kdk270", lambda: load_kdk(KDK, KDK_SYMS))
    a446 = cached_funcs("a446", lambda: load_fileset(A446))
    tgt = cached_funcs("23E254", lambda: load_fileset(TARGET))
    print("loaded kdk %d  a446 %d  target %d" % (len(kdk), len(a446), len(tgt)))

    kdk_names = {f["start"]: f["name"] for f in kdk if f.get("name")}
    print("kdk names:", len(kdk_names))

    # hop 1: KDK -> 24A446
    a446_names = dict(load_names_json(A446_SYMS, KDK_A446_SYMS))
    hop1 = transfer(a446, kdk, kdk_names)
    for va, nm in hop1.items():
        a446_names.setdefault(va, nm)
    print("a446 names after hop1:", len(a446_names),
          "(own json %d, hop1 added %d)"
          % (len(load_names_json(A446_SYMS)), len(hop1)))

    # hop 2: 24A446 -> target
    tgt_names = transfer(tgt, a446, a446_names)
    print("target names:", len(tgt_names), "of", len(tgt))

    json.dump({str(k): v for k, v in tgt_names.items()}, open(args.json, "w"))
    json.dump({str(k): v for k, v in a446_names.items()},
              open(os.path.join(CACHE, "names_a446_full.json"), "w"))
    print("wrote", args.json)


if __name__ == "__main__":
    main()
