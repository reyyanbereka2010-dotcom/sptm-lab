#!/usr/bin/env python3
"""Scan 24A446 (and any kernelcache) for the exact immediate 0x20002 =
kIODirectionOut(2) | kIOMemoryMapCopyOnWrite(0x20000): the options word
IOUserClient passes to IOMemoryDescriptor::withAddressRange when wrapping a
client's large OOL structure input (IOUserClient.cpp:5073/5188/5304).
"""
import struct
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
from arm64_sweep import disasm_all  # noqa: E402


def fileset_entries(data):
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x80000035:
            vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
            name = data[off + entry_id: off + size].split(b"\x00")[0].decode()
            out.append((fileoff, vmaddr, name))
        off += size
    return out


def segs(data, koff):
    ncmds = struct.unpack_from("<I", data, koff + 16)[0]
    off = koff + 32
    out = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", data, off)
        if cmd == 0x19:
            name = data[off + 8:off + 24].rstrip(b"\x00").decode()
            vmaddr, size2 = struct.unpack_from("<QQ", data, off + 24)
            fileoff = struct.unpack_from("<Q", data, off + 40)[0]
            filesize = struct.unpack_from("<Q", data, off + 48)[0]
            if filesize:
                out.append((name, vmaddr, fileoff, filesize))
        off += size
    return out


def main():
    path = sys.argv[1]
    imm = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x20002
    want = imm & 0xffffffffffffffff
    data = open(path, "rb").read()
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    hits = 0
    for foff, vmaddr, name in fileset_entries(data):
        try:
            segs_ = segs(data, foff)
        except Exception:
            continue
        for sname, sva, sfo, ssize in segs_:
            if sname not in ("__TEXT_EXEC", "__TEXT"):
                continue
            code = data[sfo:sfo + ssize]
            recent = []
            for ins in disasm_all(md, code, sva):
                recent.append(ins)
                if len(recent) > 12:
                    recent.pop(0)
                hit = False
                for op in ins.operands:
                    if op.type == capstone.arm64.ARM64_OP_IMM and (op.imm & 0xffffffffffffffff) == want:
                        hit = True
                if hit:
                    hits += 1
                    print(f"--- [{name}] {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
                    for r in recent[:-1][-5:]:
                        print(f"      {r.address:#x}: {r.mnemonic} {r.op_str}")
    print("total", hits)


if __name__ == "__main__":
    main()
