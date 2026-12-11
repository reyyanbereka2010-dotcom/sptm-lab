#!/usr/bin/env python3
"""copy_sink_scan.py — every direct call into a copy endpoint from app-openable
kext text, with a provenance class for the source pointer.

Question it answers: does any kext that exposes an app-openable user client hand
a *caller-derived* value to `copyout`/`copyin`/`uiomove`/`vm_map_copyout` as the
kernel address operand? That is the only shape that would yield an
address-select backend, so it is worth measuring directly instead of inferring
from audit prose.

Method
------
1. Resolve the endpoint VAs by name from the exact-key symbol map
   (`lab/tmp_work/sym_map_24A446.json`).
2. Walk every fileset in the kernelcache, take `__TEXT_EXEC` of the filesets
   whose bundle id matches an app-openable kext family.
3. Linear scan for `bl` (opcode 0x94000000) whose target is an endpoint. This is
   a word scan, not a disassembly of the whole image.
4. For each hit, disassemble the enclosing function from its start, replay up to
   the call, and classify the endpoint's address argument:
       const        - adrp/add or mov-immediate
       arg-derived  - ldr from a register that carries an incoming argument
       unknown      - anything else (indirect, computed, spilled)

    ~/pwnenv/bin/python lab/kc/copy_sink_scan.py [--json OUT]
"""
import argparse
import bisect
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
import mac_kernel_diff as M  # noqa: E402

KDATA = os.path.join(HERE, "kernel-24A446.decompressed")
MAP = os.path.join(ROOT, "lab/tmp_work/sym_map_24A446.json")

ENDPOINTS = ("copyout", "copyin", "copyoutstr", "copyinstr", "uiomove",
             "vm_map_copyout")

# Kexts that own the 21 classes proved openable from uid 501
# (results/svcscan_openable_24A446.txt). Matched as substrings of the fileset id.
OPENABLE_KEXTS = (
    "AGXAccelerator", "AppleARMPMU", "AppleCLCD", "AppleH11ANEInterface",
    "AppleJPEGDriver", "AppleM2ScalerCSCDriver", "AppleM68Buttons", "AppleSPU",
    "AppleTemperatureSensor", "AppleSEPKeyStore", "IOSurface", "IOHIDFamily",
    "AppleMesaShim", "AppleA7IOP", "AppleANS",
)

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True


def filesets(data):
    """[(bundle_id, offset, size)] from the kernelcache fileset entries."""
    out = []
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x80000035:  # LC_FILESET_ENTRY
            fileoff = struct.unpack_from("<Q", data, off + 16)[0]
            entry_id = data[off + 32:off + 96].split(b"\0")[0].decode()
            out.append((entry_id, fileoff, 0))
        off += size
    return out


def text_segment(data, entry_off):
    ncmds = struct.unpack_from("<I", data, entry_off + 16)[0]
    off = entry_off + 32
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            if nm == "__TEXT_EXEC":
                vm, vs, fo, fs = struct.unpack_from("<QQQQ", data, off + 24)
                return vm, fo, fs
        off += size
    return None


def classify(insns, call_idx, argregs):
    """Classify the address argument (x0 for copyout/copyin/uiomove)."""
    mnem, ops = insns[call_idx][1], insns[call_idx][2]
    addr_reg = "x0" if "copy" in mnem or "uiomove" in mnem else "x0"
    # walk backwards for the last writer of addr_reg
    src = None
    for i in range(call_idx - 1, max(-1, call_idx - 40), -1):
        m, o = insns[i][1], insns[i][2]
        if not o.startswith(addr_reg + ",") and o != addr_reg:
            continue
        if m in ("mov", "orr") and "," in o:
            src = ("reg", o.split(",")[1].strip())
        elif m == "ldr":
            base = o[o.find("[") + 1:o.find("]")].split(",")[0].strip()
            src = ("load", base)
        elif m in ("adrp", "add", "movz", "movk"):
            src = ("const", o)
        elif m == "ldur":
            base = o[o.find("[") + 1:o.find("]")].split(",")[0].strip()
            src = ("load", base)
        break
    if src is None:
        return "unknown"
    if src[0] == "const":
        return "const"
    if src[0] == "reg":
        return "arg-derived" if src[1] in argregs else "unknown"
    if src[0] == "load":
        return "arg-derived" if src[1] in argregs else "unknown"
    return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--anchors", default=None,
                    help="endpoint_anchor_probe JSON; adds endpoints it anchored "
                         "(verdict anchored and >=10 instructions)")
    args = ap.parse_args()

    with open(MAP) as f:
        names = {int(k): v for k, v in json.load(f)["names"].items()}
    by_name = {}
    for va, nm in names.items():
        by_name.setdefault(nm, []).append(va)
    endpoints = {nm: by_name[nm] for nm in ENDPOINTS if nm in by_name}
    if args.anchors:
        with open(args.anchors) as f:
            probe = json.load(f)
        for r in probe.get("rows", []):
            if r.get("verdict") == "anchored" and r.get("mac_insns", 0) >= 10 \
                    and r.get("va"):
                endpoints.setdefault(r["endpoint"], []).append(int(r["va"], 16))
    print("endpoints resolved: %s"
          % {k: [hex(x) for x in v] for k, v in endpoints.items()})
    targets = {va: nm for nm, vas in endpoints.items() for va in vas}

    data = open(KDATA, "rb").read()
    fs = filesets(data)
    openable = [e for e in fs if any(k.lower() in e[0].lower() for k in OPENABLE_KEXTS)]
    print("openable kext filesets matched: %d of %d" % (len(openable), len(fs)))

    funcs, _s = M.build(KDATA)
    starts = [f[0] for f in funcs]
    hits = []
    for entry_id, eoff, _vm in openable:
        seg = text_segment(data, eoff)
        if not seg:
            continue
        vm, fo, fsz = seg
        for off in range(0, fsz - 4, 4):
            w = struct.unpack_from("<I", data, fo + off)[0]
            if (w & 0xFC000000) != 0x94000000:
                continue
            imm = w & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            tgt = vm + off + imm * 4
            if tgt in targets:
                hits.append((entry_id, vm + off, targets[tgt]))
    print("direct calls into a copy endpoint from openable kexts: %d" % len(hits))

    rows = []
    for entry_id, site, nm in hits:
        i = bisect.bisect_right(starts, site) - 1
        f_st = starts[i]
        f_en = funcs[i][1]
        seg = text_segment(data, dict((e[0], e[1]) for e in fs)[entry_id])
        _vm, fo, _fsz = seg
        body = data[fo + (f_st - _vm):fo + (min(f_en, site + 4) - _vm)]
        insns = [(x.address, x.mnemonic, x.op_str) for x in MD.disasm(body, f_st)]
        idx = next((k for k, ins in enumerate(insns) if ins[0] == site), None)
        if idx is None:
            continue
        argregs = set()
        for j in range(min(12, len(insns))):
            m, o = insns[j][1], insns[j][2]
            if m == "mov" and "," in o:
                dst, s = [t.strip() for t in o.split(",")[:2]]
                if s in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"):
                    argregs.add(dst)
        argregs |= {"x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"}
        cls = classify(insns, idx, argregs)
        rows.append({"kext": entry_id, "site": hex(site), "endpoint": nm,
                     "func": hex(f_st), "class": cls,
                     "caller_name": names.get(f_st)})

    import collections
    print("provenance: %s" % dict(collections.Counter(r["class"] for r in rows)))
    argd = [r for r in rows if r["class"] == "arg-derived"]
    print("arg-derived (the only interesting shape): %d" % len(argd))
    for r in argd[:20]:
        print("  %-40s %s %s in %s" % (r["kext"], r["site"], r["endpoint"], r["func"]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump({"endpoints": {k: [hex(x) for x in v] for k, v in endpoints.items()},
                       "openable_filesets": [e[0] for e in openable],
                       "hits": rows}, f, indent=1)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
