#!/usr/bin/env python3
"""Trace str/ldr to ipc object +0xc in Site2 caller functions [O].

Helps answer whether index is ever user-sourced vs kernel-only.
"""
from __future__ import annotations

import bisect
import os
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
from bl_callers import load as bl_load
from kext_func_diff import get_section, kext_sections
import funcstarts

KERNEL = Path(__file__).resolve().parent / "kernel-24A446.decompressed"
SITE2 = 0xFFFF_FFF0_0A21_5050


def load_text():
    data = KERNEL.read_bytes()
    _, sec, _ = kext_sections(data, "com.apple.kernel")
    va, text = get_section(data, sec, "__TEXT_EXEC", "__text")
    return data, text, va


def fn_insns(text, text_va, starts, va):
    i = bisect.bisect_right(starts, va) - 1
    fn = starts[i]
    nxt = starts[i + 1] if i + 1 < len(starts) else text_va + len(text)
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    return fn, list(disasm_all(md, text[fn - text_va : nxt - text_va], fn))


def main() -> int:
    data, text, text_va = load_text()
    starts = sorted(funcstarts.decode(data, "com.apple.kernel")[2])
    callers = bl_load()[SITE2]
    fns = sorted(set(bisect.bisect_right(starts, c) - 1 for c in callers))
    print(f"Site2 callers={len(callers)} unique_fns={len(fns)}\n")
    for fi in fns:
        fn = starts[fi]
        insns = fn_insns(text, text_va, starts, fn)[1]
        print(f"=== fn {fn:#x} ===")
        for ins in insns:
            op = ins.op_str.replace(" ", "")
            if "#0xc]" not in op:
                continue
            if ins.mnemonic.startswith("str"):
                print(f"  STORE {ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}")
            if ins.mnemonic.startswith("ldr") and "w2" in ins.op_str.split(",")[0]:
                print(f"  LOAD_w2 {ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
