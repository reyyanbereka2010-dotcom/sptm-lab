#!/usr/bin/env python3
"""Same-branch named delta: target 23E254 (xnu-12377.102.10) -> KDK 26.6
(kernel.release.t8140, xnu-12377.161.15).

Both are T8140 and the SAME XNU branch (12377), so the mnemonic-histogram
alignment is the cleanest available and the KDK ships a full .dSYM. Every
function that changed between iOS 26.4 and the 12377.161.15 line is therefore
named here; because 161.15 > 122.4, this window also contains the iOS 26.5 fix
for CVE-2026-28972 (the app-reachable kernel OOB write) if that fix lives in
code shared between iOS and macOS.

Usage:
  samebranch_delta.py [--kdk MACHO] [--syms NM] [--target KC]
                      [--json OUT] [--names OUT] [--min-branch N] [--top N]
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
    "~/sptm-resources/lab/tmp_work/kdk_2672/full/KDK.pkg/Payload/System/"
    "Library/Kernels/kernel.release.t8140")
KDK_SYMS = os.path.expanduser(
    "~/sptm-resources/lab/tmp_work/kdk2672_t8140_syms_raw.txt")
TARGET = os.path.join(HERE, "23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5")

KEY = ["copyin", "copyout", "copyio", "syscall", "mach_msg", "mach_port",
       "msg_send", "msg_recv", "thread_", "task_", "ipc_", "port", "vm_",
       "socket", "sock_", "setsockopt", "getsockopt", "net_", "in_", "proc",
       "vfs", "file", "buf", "audit", "exec", "fork", "exception", "pipe",
       "shm", "sem", "msg", "validate", "bounds", "size", "kalloc", "kfree",
       "userclient", "external", "ioctl", "kmod", "kext", "sanitize"]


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
        out.append({"start": st, "end": end,
                    "key": ";".join("%s=%d" % (m, c) for m, c in sorted(h.items())),
                    "hist": h, "n": len(ins), "name": syms.get(st)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kdk", default=KDK)
    ap.add_argument("--syms", default=KDK_SYMS)
    ap.add_argument("--target", default=TARGET)
    ap.add_argument("--json", default=None)
    ap.add_argument("--names", default=None)
    ap.add_argument("--min-branch", type=int, default=0)
    ap.add_argument("--top", type=int, default=120)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    A = K.load(args.target)
    B = load_kdk(args.kdk, args.syms)
    print("A(target) funcs %d  B(kdk 26.6) funcs %d" % (len(A), len(B)))

    sm = difflib.SequenceMatcher(None, [f["key"] for f in A],
                                 [f["key"] for f in B], autojunk=False)
    ops = sm.get_opcodes()
    eq = sum(i2 - i1 for t, i1, i2, j1, j2 in ops if t == "equal")
    print("equal A-side %d (%.0f%%)" % (eq, 100.0 * eq / len(A)))

    # name transfer (positional within equal-length runs)
    names = {}
    for t, i1, i2, j1, j2 in ops:
        if (i2 - i1) != (j2 - j1):
            continue
        for k in range(i2 - i1):
            nm = B[j1 + k].get("name")
            if nm:
                names[A[i1 + k]["start"]] = nm
    print("target named: %d" % len(names))
    if args.names:
        json.dump({str(k): v for k, v in names.items()}, open(args.names, "w"))

    rows = []
    for t, i1, i2, j1, j2 in ops:
        if t == "equal":
            continue
        for j in range(j1, j2):
            b = B[j]
            if t == "replace" and (i2 - i1) == (j2 - j1):
                a = A[i1 + (j - j1)]
                ad = {}
                for m, c in b["hist"].items():
                    x = c - a["hist"].get(m, 0)
                    if x > 0:
                        ad[m] = x
                if not ad:
                    continue
                kind = "replace"
                a_va = a["start"]
            else:
                ad = dict(b["hist"])
                kind = "insert"
                a_va = None
            bg = sum(n for m, n in ad.items() if m in K.BRANCHISH)
            rows.append({"kind": kind, "a": a_va, "b": b["start"],
                         "name": b.get("name"), "n": b["n"], "bg": bg, "add": ad})
    named = [r for r in rows if r["name"]]
    print("changed/inserted B funcs %d  named %d" % (len(rows), len(named)))
    if args.json:
        json.dump(rows, open(args.json, "w"))

    hit = [r for r in named
           if args.all or any(k in (r["name"] or "").lower() for k in KEY)]
    hit = [r for r in hit if r["bg"] >= args.min_branch]
    hit.sort(key=lambda r: (-r["bg"], r["b"]))
    print("named & keyword-hit bg>=%d : %d" % (args.min_branch, len(hit)))
    for r in hit[:args.top]:
        adds = " ".join("%s+%d" % (m, c) for m, c in
                        sorted(r["add"].items(), key=lambda x: -x[1])[:7])
        print("%-7s A %-12s-> B %#x bg=%-3d n=%-4d %-44s %s"
              % (r["kind"], ("%#x" % r["a"])[10:] if r["a"] else "newB",
                 r["b"], r["bg"], r["n"], (r["name"] or "")[:44], adds[:84]))


if __name__ == "__main__":
    main()
