#!/usr/bin/env python3
"""Named 23E254(target) <-> KDK-27.0(t8140) core-kernel function delta.

Both sides are T8140, so the mnemonic-histogram alignment is far cleaner than
the earlier T8110-vs-T8140 pass. The B side (KDK kernel.release.t8140, XNU
13432.1.9 / Darwin 27.0.0) ships an almost complete symbol table, so every
changed B function can be named. A changed function that reads/copies a
user-supplied length is the shape of an iOS-27 security fix and, because the
target predates it, a live candidate.

Usage:
  kdk_core_named.py [--kdk MACHO] [--syms NM] [--target KC] [--keyword K ...]
                    [--json OUT] [--min-branch N] [--top N]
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

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False
MD.skipdata = True

KDK = os.path.expanduser(
    "~/sptm-resources/lab/tmp_work/kdk_270/full/KDK.pkg/Payload/System/"
    "Library/Kernels/kernel.release.t8140")
SYMS = os.path.expanduser(
    "~/sptm-resources/lab/tmp_work/kdk270_t8140_syms_raw.txt")
TARGET = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")

BRANCHISH = set(K.BRANCHISH)


def load_kdk(macho, syms_path):
    data = open(macho, "rb").read()
    starts = sorted(MK.funcstarts(data))
    syms = MK.load_syms(syms_path)
    fns = []
    for i, st in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else st + 0x400
        off = MK.va_to_off(data, st)
        if off is None:
            continue
        body = data[off:off + (end - st)]
        insns = [x.mnemonic for x in MD.disasm(body, st)]
        if not insns:
            continue
        hist = collections.Counter(insns)
        key = ";".join("%s=%d" % (m, c) for m, c in sorted(hist.items()))
        fns.append({"start": st, "end": end, "key": key, "hist": hist,
                    "n": len(insns), "name": syms.get(st)})
    return fns


def pairs(A, B):
    sm = difflib.SequenceMatcher(None, [f["key"] for f in A],
                                 [f["key"] for f in B], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                yield "replace", i1 + k, j1 + k
        else:
            for j in range(j1, j2):
                yield "insert", None, j


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kdk", default=KDK)
    ap.add_argument("--syms", default=SYMS)
    ap.add_argument("--target", default=TARGET)
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-branch", type=int, default=0)
    ap.add_argument("--top", type=int, default=120)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--keyword", action="append", default=None)
    args = ap.parse_args(argv)

    A = K.load(args.target)
    B = load_kdk(args.kdk, args.syms)
    print("A(target 23E254) funcs %d   B(KDK 27.0) funcs %d" % (len(A), len(B)))

    KEY = args.keyword or [
        "copyin", "copyout", "copyio", "syscall", "mach_msg", "mach_port",
        "msg_send", "msg_recv", "thread_", "task_", "ipc_", "port", "vm_",
        "socket", "sock_", "setsockopt", "getsockopt", "net_", "in_", "proc",
        "vfs", "file", "buf", "audit", "exec", "fork", "exception", "pipe",
        "shm", "sem", "msg", "sanitize", "validate", "bounds", "size",
        "kalloc", "kfree", "userclient", "external", "ioctl", "kmod", "kext"]

    rows = []
    for kind, ai, bj in pairs(A, B):
        b = B[bj]
        if kind == "replace":
            a = A[ai]
            ad = {}
            for m, c in b["hist"].items():
                x = c - a["hist"].get(m, 0)
                if x > 0:
                    ad[m] = x
            if not ad:
                continue
        else:
            ad = dict(b["hist"])
        bg = sum(n for m, n in ad.items() if m in BRANCHISH)
        rows.append({"kind": kind, "a": A[ai]["start"] if ai is not None else None,
                     "b": b["start"], "name": b["name"], "n": b["n"],
                     "bg": bg, "add": ad})

    named = [r for r in rows if r["name"]]
    print("changed/inserted B funcs: %d   named: %d" % (len(rows), len(named)))
    if args.json:
        json.dump(rows, open(args.json, "w"))
        print("wrote", args.json)

    hit = [r for r in named
           if args.all or any(k in (r["name"] or "").lower() for k in KEY)]
    hit = [r for r in hit if r["bg"] >= args.min_branch]
    hit.sort(key=lambda r: (-r["bg"], r["b"]))
    print("named & keyword-hit (bg>=%d): %d" % (args.min_branch, len(hit)))
    for r in hit[:args.top]:
        adds = " ".join("%s+%d" % (m, c) for m, c in
                        sorted(r["add"].items(), key=lambda x: -x[1])[:7])
        print("%-7s A %-12s-> B %#x bg=%-3d n=%-4d %-46s %s"
              % (r["kind"],
                 ("%#x" % r["a"])[10:] if r["a"] else "newB",
                 r["b"], r["bg"], r["n"], (r["name"] or "")[:46], adds[:84]))


if __name__ == "__main__":
    main()
