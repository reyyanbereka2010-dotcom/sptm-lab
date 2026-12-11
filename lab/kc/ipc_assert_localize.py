#!/usr/bin/env python3
"""ipc_assert_localize.py — localize the new 27.2 ipc asserts on my images.

For each assert string that is new in 24B119:
  1. find the string VA,
  2. xref it from code (adrp+add) -> the asserting function,
  3. find the 24A446 counterpart by mnemonic-sequence similarity,
  4. print the A/B windows around the assert so the missing check can be read.

    ~/pwnenv/bin/python lab/kc/ipc_assert_localize.py
"""
import bisect
import collections
import difflib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
A = "lab/kc/kernel-24A446.decompressed"
B = "lab/kc/kernel-24B119.decompressed"
TARGETS = [
    b"ipc_object_copyout_dest: strange rights",
    b"ipc_right_terminate: strange type",
    b"pol->pol_movability == IPC_MOVE_POLICY_NEVER",
    b"ipc_importance.c",
    b"ipc_notify.c",
]


def adrp_page(w, va):
    if (w & 0x9F000000) != 0x90000000:
        return None
    rd = w & 0x1f
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (va & ~0xFFF) + (imm << 12)


def kernel_exec(img):
    for seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if seg == "__TEXT_EXEC":
            return vm, img.data[fo:fo + fs]
    raise SystemExit("no __TEXT_EXEC")


def entries_of(blob, vm):
    return [vm + k * 4 for k, (w,) in enumerate(struct.iter_unpack("<I", blob)) if w == 0xD503237F]


def fns_of(img):
    vm, blob = kernel_exec(img)
    ents = entries_of(blob, vm)
    out = {}
    for i, e in enumerate(ents):
        end = ents[i + 1] if i + 1 < len(ents) else e + 0x400
        ins = list(MD.disasm(blob[e - vm:end - vm], e))
        out[e] = [t.mnemonic for t in ins]
    return vm, blob, ents, out


def find_str(img, needle):
    for name, h in img.fs:
        for seg, vm, fo, fs, _s in IC.segments(img.data, h):
            if seg != "__TEXT":
                continue
            blob = img.data[fo:fo + fs]
            i = blob.find(needle)
            if i >= 0 and (i == 0 or blob[i - 1] == 0):
                return vm + i, (vm, fo, fs)
    return None, None


def xref(img, va):
    """adrp+add sites producing va, with the containing function."""
    out = []
    for name, h in img.fs:
        for seg, vm, fo, fs, _s in IC.segments(img.data, h):
            if seg != "__TEXT_EXEC":
                continue
            blob = img.data[fo:fo + fs]
            n = len(blob) // 4
            ws = [w for (w,) in struct.iter_unpack("<I", blob[:n * 4])]
            for k, w in enumerate(ws):
                r = adrp_page(w, vm + k * 4)
                if not r:
                    continue
                for j in range(k + 1, min(k + 8, n)):
                    if (ws[j] & 0xFFC00000) == 0x91000000:
                        rn = (ws[j] >> 5) & 0x1f
                        imm = (ws[j] >> 10) & 0xFFF
                        if rn == r[0] and r[1] + imm == va:
                            ent = [e for e in entries_of(blob, vm) if e <= vm + k * 4]
                            out.append((name, vm + k * 4, ent[-1] if ent else None))
                        break
    return out


def main():
    ia, ib = IC.Image(path=A), IC.Image(path=B)
    vma, bloba, entsa, fnsa = fns_of(ia)
    vmb, blobb, entsb, fnsb = fns_of(ib)
    print("A functions %d, B functions %d" % (len(fnsa), len(fnsb)))
    for needle in TARGETS:
        va, seg = find_str(ib, needle)
        print("\n=== %r  string va=%s" % (needle.decode(), hex(va) if va else "ABSENT"))
        if not va:
            continue
        sites = xref(ib, va)
        fn_b = sorted({f for _n, _s, f in sites if f})
        print("   xref sites: %s" % [(hex(s), hex(f) if f else "-") for _n, s, f in sites][:6])
        for f in fn_b[:2]:
            mb = fnsb[f]
            print("   B fn 0x%x  %d insns" % (f, len(mb)))
            # counterpart search in A
            best = []
            for fa, ma in fnsa.items():
                if abs(len(ma) - len(mb)) > max(8, int(0.25 * len(mb))):
                    continue
                r = difflib.SequenceMatcher(None, mb, ma, autojunk=False).ratio()
                best.append((r, fa, len(ma)))
            best.sort(reverse=True)
            for r, fa, na in best[:3]:
                print("      A candidate 0x%x  %d insns  ratio=%.3f" % (fa, na, r))
            if best and best[0][0] > 0.5:
                print("      -> counterpart 0x%x" % best[0][1])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
