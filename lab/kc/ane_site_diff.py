#!/usr/bin/env python3
"""ane_site_diff.py — the ANE symbolIndex kernel-write site on MY images.

Localizes `processInputBufferMappingInfo` / `processOutputBufferMappingInfo`
(com.apple.driver.AppleH11ANEInterface) on the pinned iPhone14,6 builds by their
`__func__` strings (adrp+add xrefs), then dumps both builds' functions and
compares the guard structure around the symbolIndex table accesses.

Usage:
    ~/pwnenv/bin/python lab/kc/ane_site_diff.py [--out DIR]
"""
import argparse
import bisect
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
KEXT = "com.apple.driver.AppleH11ANEInterface"
NAMES = [b"processInputBufferMappingInfo", b"processOutputBufferMappingInfo",
         b"makeKernelCopyOfProgramInfo", b"programLoadFromMachoFile",
         b"createInputBuffers", b"createOutputBuffers",
         b"processProgramProcedureInfo", b"processProgramInfos",
         b"ANEProgramLoad", b"ProgramLoad"]
BUILDS = [("24A446", "lab/kc/kernel-24A446.decompressed"),
          ("24B119", "lab/kc/kernel-24B119.decompressed")]


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def adrp_page(w, va):
    if (w & 0x9F000000) != 0x90000000:
        return None
    rd = w & 0x1f
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (va & ~0xfff) + (imm << 12)


def string_vas(img, hdr):
    """{name: va} for the __func__ strings inside the kext's __TEXT."""
    out = {}
    for seg, vm, fo, fs, _s in IC.segments(img.data, hdr):
        if seg != "__TEXT":
            continue
        blob = img.data[fo:fo + fs]
        for nm in NAMES:
            i = blob.find(nm)
            if i >= 0 and (i == 0 or blob[i - 1] == 0):
                out[nm.decode()] = vm + i
    return out


def exec_blob(img, hdr):
    for seg, vm, fo, fs, _s in IC.segments(img.data, hdr):
        if seg == "__TEXT_EXEC":
            return vm, img.data[fo:fo + fs]
    raise SystemExit("no __TEXT_EXEC")


def find_fns(img, hdr, strvas):
    """{fname: (entry, [xref sites])} by adrp+add to each __func__ string."""
    vm, blob = exec_blob(img, hdr)
    n = len(blob) // 4
    ws = [w for (w,) in struct.iter_unpack("<I", blob[:n * 4])]
    entries = [vm + k * 4 for k, (w,) in enumerate(struct.iter_unpack("<I", blob[:n * 4])) if w == 0xD503237F]
    hits = {k: [] for k in strvas}
    for k, w in enumerate(ws):
        r = adrp_page(w, vm + k * 4)
        if not r:
            continue
        for j in range(k + 1, min(k + 8, n)):
            if (ws[j] & 0xFFC00000) == 0x91000000:
                rn = (ws[j] >> 5) & 0x1f
                imm = (ws[j] >> 10) & 0xfff
                if rn == r[0]:
                    for name, sv in strvas.items():
                        if r[1] + imm == sv:
                            i = bisect.bisect_right(entries, vm + k * 4) - 1
                            hits[name].append((entries[i], vm + k * 4))
                    break
    out = {}
    for name, sv in strvas.items():
        if hits[name]:
            out[name] = (hits[name][0][0], [s for _e, s in hits[name]])
    return out, entries, vm, blob


def disasm_fn(entries, vm, blob, entry):
    i = entries.index(entry)
    end = entries[i + 1] if i + 1 < len(entries) else entry + 0x800
    return list(MD.disasm(blob[entry - vm:end - vm], entry))


def key_lines(ins):
    out = []
    for t in ins:
        o = t.op_str
        keep = False
        if t.mnemonic in ("ldr", "str", "stp", "ldp") and o.split(",")[0].strip().startswith("w"):
            keep = True
        if t.mnemonic in ("cmp", "cmn", "tst", "subs", "b.hs", "b.lo", "b.hi", "b.gt", "b.ge",
                          "cbz", "cbnz", "tbz", "tbnz"):
            keep = True
        if "sxtw" in o or "umaddl" in o or "uxtw" in o:
            keep = True
        if t.mnemonic in ("lsl", "lsr") and ("#9" in o or "#4" in o or "#2" in o):
            keep = True
        if keep:
            out.append((t.address, t.mnemonic, o))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="lab/tmp_work")
    args = ap.parse_args()
    if kcimage is not None:
        kcimage.guard_pair(BUILDS[0][1], BUILDS[1][1])
    os.makedirs(args.out, exist_ok=True)
    report = {}
    dumps = {}
    for build, path in BUILDS:
        img = IC.Image(path=path)
        hdr = img.kext(KEXT)
        strvas = string_vas(img, hdr)
        fns, entries, vm, blob = find_fns(img, hdr, strvas)
        print("== %s  strings=%s" % (build, {k: hex(v) for k, v in strvas.items()}))
        report[build] = {}
        for name in sorted(fns):
            entry, sites = fns[name]
            ins = disasm_fn(entries, vm, blob, entry)
            print("   %-34s entry 0x%x  %d insns  xrefs %s"
                  % (name, entry, len(ins), [hex(s) for s in sites]))
            kl = key_lines(ins)
            dumps["%s_%s.asm" % (build, name)] = "\n".join(
                "0x%x\t%s\t%s" % (a, m, o) for a, m, o in kl)
            report[build][name] = {"entry": hex(entry), "insns": len(ins),
                                   "xrefs": [hex(s) for s in sites],
                                   "key_lines": [[hex(a), m, o] for a, m, o in kl]}
    for fn, txt in dumps.items():
        with open(os.path.join(args.out, fn), "w") as f:
            f.write(txt + "\n")
        print("wrote %s" % os.path.join(args.out, fn))
    with open(os.path.join(args.out, "ane_site_diff.json"), "w") as f:
        import json
        json.dump(report, f, indent=1)
    print("wrote %s" % os.path.join(args.out, "ane_site_diff.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
