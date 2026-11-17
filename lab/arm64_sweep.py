#!/usr/bin/env python3
"""Whole-section ARM64 disassembly that does not stop at the first bad word.

capstone's Cs.disasm(code, addr) yields instructions only up to the first word
it cannot decode, then ends. In the 24A446 kernelcache that cut the scan short
in 21 of 257 __text sections (JPEG __text: 1,761 of 46,690 words decoded), so
every caller, xref and reference scan over a whole section silently missed the
rest of the section.

disasm_all(md, code, addr, count) keeps going. An undecodable word is skipped
(4 bytes) and decoding resumes at the next word. On a section with no
undecodable word it yields exactly the instructions Cs.disasm yields.

Use it wherever a scan walks a whole section:
    for ins in disasm_all(md, data[fo:fo + sz], va): ...
"""
import capstone

CHUNK = 4096  # bytes handed to capstone per call; a multiple of 4


def disasm_all(md, code, addr=0, count=0):
    """Yield every decodable instruction in `code`, in address order.

    `md` is a capstone.Cs. `count`, when nonzero, caps the number yielded, as
    Cs.disasm's own count argument does.
    """
    n = len(code)
    off = 0
    emitted = 0
    while off + 4 <= n:
        before = off
        for ins in md.disasm(code[off:off + CHUNK], addr + off):
            off = ins.address - addr + ins.size
            emitted += 1
            yield ins
            if count and emitted >= count:
                return
        if off == before:          # nothing decodable here: skip the word
            off += 4


def _selftest():
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    nop = (0xD503201F).to_bytes(4, "little")       # nop
    ret = (0xD65F03C0).to_bytes(4, "little")       # ret
    bad = (0xFFFFFF1C).to_bytes(4, "little")       # undecodable (seen in JPEG __text)
    code = nop + bad + ret + nop
    got = [(i.address, i.mnemonic) for i in disasm_all(md, code, 0x1000)]
    assert got == [(0x1000, "nop"), (0x1008, "ret"), (0x100C, "nop")], got
    # count cap
    assert [i.address for i in disasm_all(md, code, 0x1000, count=2)] == [0x1000, 0x1008]
    # clean code: identical to Cs.disasm
    clean = nop + ret + nop + ret
    a = [(i.address, i.mnemonic, i.op_str) for i in md.disasm(clean, 0x2000)]
    b = [(i.address, i.mnemonic, i.op_str) for i in disasm_all(md, clean, 0x2000)]
    assert a == b, (a, b)
    # trailing partial word is ignored, not an error
    assert [i.mnemonic for i in disasm_all(md, nop + b"\x01\x02", 0)] == ["nop"]
    print("arm64_sweep self-test: OK")


if __name__ == "__main__":
    _selftest()
