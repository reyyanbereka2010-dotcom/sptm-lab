#!/usr/bin/env python3
"""Dump core-kernel functions of kernel-24A446 / kernel-24B119 for A/B diffing.

Usage: ./venv/bin/python lab/kc/dump_action_diff.py A_ADDR B_ADDR
Prints two normalized disassembly listings (address-column-free) to stdout,
separated by a sentinel, so the caller can `diff` them.
"""
import sys
from pathlib import Path

KC = Path(__file__).resolve().parent
sys.path.insert(0, str(KC))
sys.path.insert(0, str(KC.parent))

from arm64_sweep import disasm_all
from kext_func_diff import get_section, kext_sections
import funcstarts
import capstone


def func_insns(kernel, addr):
    data = Path(kernel).read_bytes()
    _n, sections, _r = kext_sections(data, "com.apple.kernel")
    tva, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        tva, text = get_section(data, sections, "__TEXT", "__text")
    starts = sorted(funcstarts.decode(data, "com.apple.kernel")[2])
    import bisect
    i = bisect.bisect_left(starts, addr)
    assert starts[i] == addr, f"{addr:#x} is not a function start"
    nxt = starts[i + 1] if i + 1 < len(starts) else tva + len(text)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    return list(disasm_all(md, text[addr - tva:nxt - tva], addr))


def norm(insns, base):
    out = []
    for i, ins in enumerate(insns):
        out.append(f"{i:4d}  {ins.mnemonic:<8}{ins.op_str}")
    return out


if __name__ == "__main__":
    a = int(sys.argv[1], 16)
    b = int(sys.argv[2], 16)
    la = norm(func_insns(KC / "kernel-24A446.decompressed", a), a)
    lb = norm(func_insns(KC / "kernel-24B119.decompressed", b), b)
    print(f"### A 24A446 {a:#x}  ({len(la)} insns)")
    print("\n".join(la))
    print(f"### B 24B119 {b:#x}  ({len(lb)} insns)")
    print("\n".join(lb))
