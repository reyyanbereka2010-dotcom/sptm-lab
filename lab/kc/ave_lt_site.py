#!/usr/bin/env python3
"""
[INPUT]: a Mach-O arm64e kext bundle (AppleAVE2, fixed or unfixed side); capstone.
[OUTPUT]: for each requested assertion substring, the string VA, the adrp+add
          reference, and the containing function's instruction window so the
          added bounds compare is visible.
[POS]: one-shot localizer for the AVE2 long-term-reference / HEVC-SPS bounds
       checks that 27.2 (24B119/24B156) added and 24A446/23E254 lack. It exists
       because the fix is a *sequence* delta, so the assert string is the most
       stable handle on the changed function.

Usage:
  ave_lt_site.py KEXT [SUBSTR ...]
"""
import struct
import sys

import capstone

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = True

DEFAULT_NEEDLES = [
    b"num_long_term_ref_pics_sps",
    b"num_long_term_sps",
    b"num_long_term_pics",
    b"sps_max_sub_layers_minus1",
    b"num_ref_frame",
]


def load_segments(data):
    if struct.unpack_from("<I", data, 0)[0] not in (0xFEEDFACF,):
        raise SystemExit("not a 64-bit Mach-O")
    ncmds = struct.unpack_from("<I", data, 16)[0]
    off, segs, funcstarts = 32, [], None
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, off)
        if cmd == 0x19:  # LC_SEGMENT_64
            name = data[off + 8:off + 24].rstrip(b"\0").decode()
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", data, off + 24)
            segs.append((name, vmaddr, fileoff, filesize))
        elif cmd == 0x26:  # LC_FUNCTION_STARTS
            fileoff, size = struct.unpack_from("<II", data, off + 8)
            funcstarts = data[fileoff:fileoff + size]
        off += cmdsize
    return segs, funcstarts


def va_to_off(segs, va):
    for _, vmaddr, fileoff, filesize in segs:
        if vmaddr <= va < vmaddr + filesize:
            return fileoff + (va - vmaddr)
    return None


def off_to_va(segs, off):
    for _, vmaddr, fileoff, filesize in segs:
        if fileoff <= off < fileoff + filesize:
            return vmaddr + (off - fileoff)
    return None


def decode_funcstarts(blob, base):
    """ULEB128 deltas from the image base -> sorted function start VAs."""
    out, addr, i = [], base, 0
    while i < len(blob):
        delta = shift = 0
        while True:
            b = blob[i]
            i += 1
            delta |= (b & 0x7F) << shift
            shift += 7
            if not (b & 0x80):
                break
        if delta == 0:
            break
        addr += delta
        out.append(addr)
    return out


def text_window(segs, data, funcstarts, base):
    starts = decode_funcstarts(funcstarts, base) if funcstarts else []
    return starts


def find_needles(data, segs, needles):
    """-> {needle: va} for the first occurrence inside any segment."""
    hits = {}
    for needle in needles:
        best = None
        for _, vmaddr, fileoff, filesize in segs:
            i = data.find(needle, fileoff, fileoff + filesize)
            if i >= 0 and (best is None or i < best):
                best = i
        if best is not None:
            hits[needle] = off_to_va(segs, best)
    return hits


def adrp_page(insn):
    w = insn.value if False else int.from_bytes(insn.bytes, "little")
    if (w & 0x9F000000) != 0x90000000:
        return None
    rd = w & 0x1F
    imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (insn.address & ~0xFFF) + (imm << 12)


def find_xrefs(data, segs, target_va):
    """-> [(va_of_adrp, va_of_add)] for adrp+add pairs materialising target_va."""
    refs = []
    for name, vmaddr, fileoff, filesize in segs:
        if name not in ("__TEXT_EXEC", "__TEXT", "__TEXT_BOOT_EXEC"):
            continue
        blob = data[fileoff:fileoff + filesize]
        insns = list(MD.disasm(blob, vmaddr))
        for idx, insn in enumerate(insns):
            page = adrp_page(insn)
            if not page:
                continue
            rd, pg = page
            for j in range(idx + 1, min(idx + 3, len(insns))):
                nx = insns[j]
                if nx.mnemonic == "add" and nx.operands and nx.operands[0].type == capstone.arm64.ARM64_OP_REG \
                        and nx.operands[0].reg == rd and nx.operands[1].type == capstone.arm64.ARM64_OP_REG \
                        and nx.operands[1].reg == rd and nx.operands[2].type == capstone.arm64.ARM64_OP_IMM:
                    if pg + nx.operands[2].imm == target_va:
                        refs.append((insn.address, nx.address))
                    break
    return refs


def main():
    path = sys.argv[1]
    needles = [a.encode() for a in sys.argv[2:]] or DEFAULT_NEEDLES
    data = open(path, "rb").read()
    segs, funcstarts = load_segments(data)
    print(f"== {path} ==")
    print("segments: " + ", ".join(f"{n}@{vm:x}" for n, vm, _, _ in segs))
    base = min(vm for _, vm, _, _ in segs if vm > 0xFFFFFF0000000000) if any(
        vm > 0xFFFFFF0000000000 for _, vm, _, _ in segs) else min(vm for _, vm, _, _ in segs)
    hits = find_needles(data, segs, needles)
    if not hits:
        print("  (none of the requested strings present)")
    for needle, va in hits.items():
        print(f"\n[needle] {needle.decode()} @ {va:#x}")
        refs = find_xrefs(data, segs, va)
        if not refs:
            print("  no adrp+add xref found")
        for a, b in refs:
            print(f"  xref adrp@{a:#x} add@{b:#x}")
            # dump the window around the reference, resolved into instructions
            win = 0x180
            for name, vmaddr, fileoff, filesize in segs:
                if vmaddr <= a < vmaddr + filesize:
                    s = fileoff + (a - vmaddr) - win
                    blob = data[s:s + 2 * win]
                    for insn in MD.disasm(blob, a - win):
                        mark = ">>" if insn.address == b else "  "
                        print(f"   {mark} {insn.address:#x}: {insn.mnemonic}\t{insn.op_str}")
                    break
    print()


if __name__ == "__main__":
    main()
