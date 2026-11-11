#!/usr/bin/env python3
"""Dump stores + length checks in 24A446 NECP resolver TLV parser.

Pinned: 0xfffffff00a51f4f4 (248 ins) — 27.2 rewrite target for 112507.
"""
from __future__ import annotations

__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kcfileset import load_kernel  # noqa: E402
import isa_mnem  # noqa: E402

KERNEL = Path(__file__).resolve().parent / "kernel-24A446.decompressed"
START = 0xFFFF_FFF0_0A51_F4F4
END = START + 248 * 4  # triage: 248 insns


def main() -> int:
    data, ks = load_kernel(str(KERNEL))
    k = ks["com.apple.kernel"]
    sect = k.section("__TEXT_EXEC", "__text")
    _, _, va, sz, fo = sect
    off = START - va
    blob = data[fo + off : fo + (END - va)]
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    print(f"NECP parser {START:#x} .. {END:#x} ({len(blob)//4} ins)\n")
    interesting = ("str", "stur", "stp", "strb", "strh", "cmp", "cmn", "tbz", "tbnz", "b.hi", "b.hs", "b.ls", "b.lo")
    for ins in disasm_all(md, blob, START):
        is_st = isa_mnem.is_store(ins.mnemonic)
        keep = is_st or ins.mnemonic in interesting or ins.mnemonic.startswith("b.")
        if keep or ins.mnemonic in ("ldr", "ldrb", "add", "mov"):
            mark = "  <-- STORE" if is_st else ""
            print(f"  {ins.address:#x}  {ins.mnemonic:<8} {ins.op_str}{mark}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
