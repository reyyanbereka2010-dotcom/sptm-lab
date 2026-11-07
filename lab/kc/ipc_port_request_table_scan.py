#!/usr/bin/env python3
"""Hunt ipc_port request-table index consumers (duper-cves 09 / CVE-112507 class).

Scans com.apple.kernel __TEXT_EXEC for:
  - PAC diversity movk #0xb9dc (space +0x68 table load fingerprint)
  - ubfiz #4,#0x20 stride-16 index math
  - Site-2 shape: cmp/csel then ldr/str via unchecked x12 (bounds discarded)

Usage:
  python3 lab/kc/ipc_port_request_table_scan.py lab/kc/kernel-24A446.decompressed
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kext_func_diff import get_section, kext_sections  # noqa: E402
import funcstarts  # noqa: E402

IMAGE_BASE = 0xFFFF_FFF0_0700_4000


def load_kernel_text(path: Path) -> tuple[bytes, int]:
    data = path.read_bytes()
    _n, sections, _regs = kext_sections(data, "com.apple.kernel")
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit("no kernel __text")
    return data, va


def disasm_fn(md: Cs, text: bytes, base_va: int, fn_va: int, next_va: int | None):
    off = fn_va - base_va
    end = (next_va - base_va) if next_va else len(text)
    if off < 0 or off >= len(text):
        return []
    blob = text[off:end]
    return list(md.disasm(blob, fn_va))


def fn_has_b9dc_table(insns) -> bool:
    for ins in insns:
        if ins.mnemonic != "movk":
            continue
        if "0xb9dc" in ins.op_str.lower():
            return True
    return False


def fn_stride16_index(insns) -> bool:
    for ins in insns:
        if ins.mnemonic == "ubfiz" and "#4" in ins.op_str and "#0x20" in ins.op_str:
            return True
    return False


def fn_site2_discarded_bounds(insns) -> bool:
    """cmp … csel … then ldr/str with reg that appeared in add x12, x8, x10, lsl #4."""
    text = " ".join(f"{i.mnemonic} {i.op_str}" for i in insns)
    if "ubfiz" not in text or "csel" not in text:
        return False
    for i, ins in enumerate(insns):
        if ins.mnemonic != "csel":
            continue
        # look ahead for ldr/str using x12 within 8 insns (duper receipt pattern)
        tail = insns[i + 1 : i + 10]
        loads = [t for t in tail if t.mnemonic in ("ldr", "str") and "x12" in t.op_str]
        if loads:
            return True
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kernel", type=Path)
    ap.add_argument("--top", type=int, default=12)
    args = ap.parse_args()

    data, text_va = load_kernel_text(args.kernel)
    _n, sections, _regs = kext_sections(data, "com.apple.kernel")
    text_off = sections  # noqa — get raw text blob again
    _, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        _, text = get_section(data, sections, "__TEXT", "__text")

    _nm, _base, starts = funcstarts.decode(data, "com.apple.kernel")
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    scored = []
    for i, fn_va in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else text_va + len(text)
        insns = disasm_fn(md, text, text_va, fn_va, nxt)
        if len(insns) < 8:
            continue
        b9 = fn_has_b9dc_table(insns)
        st = fn_stride16_index(insns)
        s2 = fn_site2_discarded_bounds(insns)
        score = (4 if s2 else 0) + (2 if b9 else 0) + (1 if st else 0)
        if score >= 3:
            scored.append((score, fn_va, len(insns), b9, st, s2))

    scored.sort(key=lambda x: (-x[0], x[1]))
    print(f"kernel: {args.kernel}")
    print(f"__TEXT_EXEC base {text_va:#x} size {len(text)}")
    print(f"candidates (score>=3): {len(scored)}\n")
    for score, va, nins, b9, st, s2 in scored[: args.top]:
        flags = []
        if b9:
            flags.append("movk-0xb9dc")
        if st:
            flags.append("ubfiz-16")
        if s2:
            flags.append("site2-csel+ldr/x12")
        print(f"  {va:#x}  ins={nins}  score={score}  [{', '.join(flags)}]")

    # ipr assert strings (27.2-only markers per duper-cves)
    blob = data
    for needle in (b"ipr != ((void*)0)", b"table != ((void*)0)"):
        hit = needle in blob
        print(f"\nstring {needle.decode()!r}: {'present' if hit else 'ABSENT (expected on 24A446)'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
