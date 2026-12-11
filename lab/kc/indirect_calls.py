#!/usr/bin/env python3
"""indirect_calls.py — resolve kext -> kernel calls on the prelinked iOS kernelcache.

Why this is needed
------------------
Kext text never branches into `com.apple.kernel`: all 91,684 branch instructions
in the app-openable kext text target that kext's own text. Kernel calls go
through `__TEXT_EXEC,__auth_stubs` (arm64e stubs) which load a
`__DATA_CONST,__auth_got` / `__got` slot. A `bl`-target scan therefore reports
zero kernel calls, which is a property of the scan, not of the code.

What the slots hold (measured, not assumed)
-------------------------------------------
This kernelcache carries **no** `LC_DYLD_CHAINED_FIXUPS`, so the standard fixup
walk has nothing to read. The on-disk slot values are arm64e chained pointers
whose low 32 bits are a **file offset into the kernelcache**; the kernel turns
them into VAs at boot. Verified on `AppleJPEGDriver` (82 of 123 slots) and
`IOSurface` (164 of 174 slots) landing inside `com.apple.kernel.__TEXT_EXEC`;
the remaining slots point at other kexts or data. The decoder is therefore:

    target_va = file_offset_to_va(value & 0xFFFFFFFF)

Public API
----------
    load(path)                       -> (segments, filesets)
    kext_imports(path, kext)         -> {target_va: [slot_vas]}
    kext_call_sites(path, kext)      -> [(site_va, target_va, via)]  via = stub|got

    ~/pwnenv/bin/python lab/kc/indirect_calls.py --openable [--json OUT]
"""
import argparse
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402

KERNEL = os.path.join(HERE, "kernel-24A446.decompressed")
SEGMENT = 0x19
FS_ENTRY = 0x80000035

OPENABLE = ("AGXAccelerator", "AppleARMPMU", "AppleCLCD", "AppleH11ANEInterface",
            "AppleJPEGDriver", "AppleM2ScalerCSCDriver", "AppleM68Buttons",
            "AppleSPU", "AppleTemperatureSensor", "AppleSEPKeyStore", "IOSurface",
            "IOHIDFamily", "AppleMesaShim")

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


def segments(data, hdr):
    """[(segname, vmaddr, fileoff, filesize, [(sect, addr, size)])]."""
    out, off = [], hdr + 32
    for _ in range(u32(data, hdr + 16)):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == SEGMENT:
            nm = data[off + 8:off + 24].split(b"\0")[0].decode()
            vm, _vs, fo, fs = struct.unpack_from("<QQQQ", data, off + 24)
            sects, p = [], off + 72
            for _s in range(u32(data, off + 64)):
                sn = data[p:p + 16].split(b"\0")[0].decode()
                addr, sz = struct.unpack_from("<QQ", data, p + 32)
                sects.append((sn, addr, sz))
                p += 80
            out.append((nm, vm, fo, fs, sects))
        off += size
    return out


def filesets(data):
    out, off = [], 32
    for _ in range(u32(data, 16)):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == FS_ENTRY:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            out.append((nm, u64(data, off + 16)))
        off += size
    return out


def load(path=KERNEL):
    data = open(path, "rb").read()
    return data, filesets(data)


class Image:
    def __init__(self, path=KERNEL):
        self.data, self.fs = load(path)
        self.ks = dict(self.fs)["com.apple.kernel"]
        self.ksegs = segments(self.data, self.ks)
        self.text = [(vm, fo, fs2) for n, vm, fo, fs2, _s in self.ksegs
                     if n in ("__TEXT_EXEC", "__TEXT")]

    def off_to_va(self, off):
        for vm, fo, fs2 in self.text:
            if fo <= off < fo + fs2:
                return vm + (off - fo)
        for n, vm, fo, fs2, _s in self.ksegs:
            if fo <= off < fo + fs2:
                return vm + (off - fo)
        return None

    def kext(self, name):
        return dict(self.fs)[name]

    def slots(self, name):
        """{slot_va: target_va} for every got/auth_got slot that decodes."""
        hdr = self.kext(name)
        out = {}
        for seg, vm, fo, _fs, sects in segments(self.data, hdr):
            if "DATA" not in seg:
                continue
            for sn, addr, sz in sects:
                if "got" not in sn:
                    continue
                base = fo + (addr - vm)
                for k in range(sz // 8):
                    val = u64(self.data, base + k * 8)
                    va = self.off_to_va(val & 0xFFFFFFFF)
                    if va is not None:
                        out[addr + k * 8] = va
        return out

    def read_kext(self, name, va, n=8):
        hdr = self.kext(name)
        for _seg, vm, fo, fs, _s in segments(self.data, hdr):
            if vm <= va < vm + fs:
                return self.data[fo + (va - vm):fo + (va - vm) + n]
        return b""

    def stub_map(self, name, slots):
        """{stub_va: target_va} from the 16-byte arm64e stub pattern.

        adrp xN, page ; add xN, xN, #imm ; ldr xM, [xN] ; braa xM, xN
        Decoded arithmetically: capstone is not needed for four fixed words, and
        the arithmetic form is easier to audit.
        """
        hdr = self.kext(name)
        out = {}
        for seg, vm, fo, fs, sects in segments(self.data, hdr):
            for sn, addr, sz in sects:
                if "stub" not in sn:
                    continue
                base = fo + (addr - vm)
                for i in range(0, sz - 16 + 1, 16):
                    w0 = struct.unpack_from("<I", self.data, base + i)[0]
                    w1 = struct.unpack_from("<I", self.data, base + i + 4)[0]
                    if (w0 & 0x9F000000) != 0x90000000:
                        continue
                    if (w1 & 0xFFC00000) != 0x91000000:
                        continue
                    pc = addr + i
                    immlo = (w0 >> 29) & 3
                    immhi = (w0 >> 5) & 0x7FFFF
                    imm = (immhi << 2) | immlo
                    if imm & (1 << 20):
                        imm -= 1 << 21
                    page = (pc & ~0xFFF) + (imm << 12)
                    slot = page + ((w1 >> 10) & 0xFFF)
                    if slot in slots:
                        out[pc] = slots[slot]
        return out

    def call_sites(self, name, slots, stubs):
        """[(site_va, target_va, via)] for calls through a stub or a got slot."""
        hdr = self.kext(name)
        seg = next((s for s in segments(self.data, hdr) if s[0] == "__TEXT_EXEC"), None)
        if not seg:
            return []
        _n, vm, fo, fs, _sects = seg
        body = self.data[fo:fo + fs]
        out = []
        reg = {}
        for ins in MD.disasm(body, vm):
            m, ops = ins.mnemonic, ins.op_str
            if m == "bl":
                try:
                    tgt = int(ops.lstrip("#"), 16)
                except ValueError:
                    continue
                if tgt in stubs:
                    out.append((ins.address, stubs[tgt], "stub"))
            elif m == "adrp":
                try:
                    r, page = [t.strip() for t in ops.split(",")]
                    reg[r] = int(page, 16)
                except ValueError:
                    reg.clear()
            elif m in ("ldr", "ldur") and "[" in ops:
                r = ops.split(",")[0].strip()
                base = ops[ops.find("[") + 1:ops.find("]")].split(",")[0].strip()
                if base in reg:
                    try:
                        disp = int(ops.split("#")[1].rstrip("]"), 0)
                    except (IndexError, ValueError):
                        disp = 0
                    slot = reg[base] + disp
                    if slot in slots:
                        reg[r] = slots[slot]
                    else:
                        reg.pop(r, None)
            elif m in ("blr", "braa", "blraa"):
                r = ops.split(",")[0].strip()
                if isinstance(reg.get(r), int):
                    out.append((ins.address, reg[r], "got"))
                    reg.pop(r, None)
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default=KERNEL)
    ap.add_argument("--openable", action="store_true")
    ap.add_argument("--kext", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    img = Image(args.kernel)
    names = {}
    mp = os.path.join(ROOT, "lab/tmp_work/sym_union_24A446.json")
    if os.path.exists(mp):
        names = {int(k): v["name"] for k, v in json.load(open(mp))["names"].items()}

    targets = ([args.kext] if args.kext else
               [n for n, _h in img.fs if any(k in n for k in OPENABLE)] if args.openable
               else ["com.apple.kernel"])
    report = {}
    for name in targets:
        slots = img.slots(name)
        stubs = img.stub_map(name, slots)
        sites = img.call_sites(name, slots, stubs)
        by_tgt = collections.Counter(t for _a, t, _v in sites)
        named = {t: names.get(t) for t in by_tgt}
        report[name] = {
            "slots": len(slots), "stubs": len(stubs), "calls": len(sites),
            "distinct_targets": len(by_tgt),
            "targets": {hex(t): {"name": named[t], "calls": c}
                        for t, c in by_tgt.most_common()},
            "sites": [[hex(a), hex(t), v] for a, t, v in sites],
        }
        top = by_tgt.most_common(3)
        print("%-44s slots=%-4d stubs=%-4d calls=%-4d targets=%-3d e.g. %s"
              % (name, len(slots), len(stubs), len(sites), len(by_tgt),
                 ["%s%s" % (names.get(t, ""), "" if names.get(t) else hex(t))
                  for t, _c in top]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump(report, f, indent=1)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
