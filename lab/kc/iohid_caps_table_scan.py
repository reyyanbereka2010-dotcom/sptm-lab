#!/usr/bin/env python3
"""IOHIDFamily caps-table idx*0x14 lookup sites (CVE-2026-112515 class).

Fingerprint from duper-cves 06: smull idx*0x14, add #8, multiply-overflow cmp only.
Fixed 27.2 adds cmp idx,count; b.ge.

Usage:
  python3 lab/kc/iohid_caps_table_scan.py lab/kc/kernel-24A446.decompressed
  python3 lab/kc/iohid_caps_table_scan.py OLD NEW   # A/B count of idx>=count gates
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402
import funcstarts  # noqa: E402

KEXT = "com.apple.iokit.IOHIDFamily"


def kext_text(path: Path) -> tuple[bytes, int]:
    data = path.read_bytes()
    _n, sections, _regs = kext_sections(data, KEXT)
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit(f"no text for {KEXT} in {path}")
    return data, va


def scan_kernel(path: Path) -> dict:
    data, text_va = kext_text(path)
    _n, sections, _regs = kext_sections(data, KEXT)
    _, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        _, text = get_section(data, sections, "__TEXT", "__text")
    _nm, _base, starts = funcstarts.decode(data, KEXT)
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

    caps_lookup = []
    idx_count_gates = 0
    for i, fn_va in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else text_va + len(text)
        off = fn_va - text_va
        blob = text[off : nxt - text_va]
        insns = list(disasm_all(md, blob, fn_va))
        body = " ".join(f"{x.mnemonic} {x.op_str}" for x in insns)
        has_smull14 = "smull" in body and "#0x14" in body
        has_add8 = "add" in body and "#8" in body
        if not (has_smull14 and has_add8):
            continue
        gated = False
        for j, ins in enumerate(insns):
            if ins.mnemonic != "cmp":
                continue
            # cmp idx, count or cmp w*, w* after sxtw/smull pattern
            nxt2 = insns[j + 1] if j + 1 < len(insns) else None
            if nxt2 and nxt2.mnemonic in ("b.ge", "b.hs", "b.hi"):
                gated = True
                idx_count_gates += 1
                break
        caps_lookup.append((fn_va, len(insns), gated))

    return {
        "path": str(path),
        "lookups": caps_lookup,
        "gates": idx_count_gates,
        "ungated": sum(1 for _va, _n, g in caps_lookup if not g),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kernels", nargs="+", type=Path)
    args = ap.parse_args()

    for p in args.kernels:
        r = scan_kernel(p)
        print(f"\n=== {p.name} ===")
        print(f"caps-table-shaped functions: {len(r['lookups'])}")
        print(f"  with idx>=count gate: {r['gates']}")
        print(f"  without gate (suspicious): {r['ungated']}")
        for va, nins, gated in sorted(r["lookups"], key=lambda x: x[0])[:16]:
            tag = "GATED" if gated else "UNGUARDED"
            print(f"    {va:#x}  ins={nins}  {tag}")
        if len(r["lookups"]) > 16:
            print(f"    ... +{len(r['lookups']) - 16} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
