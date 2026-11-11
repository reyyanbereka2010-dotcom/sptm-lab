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

__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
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
    return list(disasm_all(md, blob, fn_va))


def fn_has_b9dc_table(insns) -> bool:
    for ins in insns:
        if ins.mnemonic != "movk":
            continue
        if "0xb9dc" in ins.op_str.lower():
            return True
    return False


def fn_rt_fingerprint(insns) -> bool:
    """True iff the function loads the request-table pointer itself:

        ldr  xN, [xM, #0x68]!     ; ipc_port.ip_requests (authenticated)
        movk xK, #0xb9dc, lsl #48
        autda xN, xK

    A bare `movk #0xb9dc` is NOT unique to this code (kalloc-zone helpers and
    other PAC-diverse functions carry it), so the writeback load is the real
    marker; requiring it removes the false positives the bare-movk test let in.
    """
    for i, ins in enumerate(insns):
        if ins.mnemonic != "ldr" or "#0x68]!" not in ins.op_str:
            continue
        win = insns[i + 1 : i + 9]
        if (any(y.mnemonic == "movk" and "0xb9dc" in y.op_str.lower() for y in win)
                and any(y.mnemonic == "autda" for y in win)):
            return True
    return False


def fn_stride16_index(insns):
    """Return the scale-by-16 encoding(s) present, or None.

    `ubfiz Xd, Xn, #4, #0x20`, `add Xd, Xn, Wm, uxtw #4` and
    `add Xd, Xn, Xm, lsl #4` are equal-semantics index scalings; the original
    test accepted only the first, so it missed the strongest sites
    (`..._sparm` uses `uxtw #4`; the free/read paths use `lsl #4`).
    """
    encs = set()
    for ins in insns:
        o = ins.op_str.replace(" ", "")
        if ins.mnemonic == "ubfiz" and ("#4,#0x20" in o or "#4,#32" in o):
            encs.add("ubfiz")
        elif ins.mnemonic == "add" and "uxtw#4" in o:
            encs.add("add-uxtw")
        elif ins.mnemonic == "add" and "lsl#4" in o:
            encs.add("add-lsl")
    return encs or None


def fn_site2_discarded_bounds(insns) -> bool:
    """cmp … csel … then ldr/str with reg that appeared in add x12, x8, x10, lsl #4."""
    text = " ".join(f"{i.mnemonic} {i.op_str}" for i in insns)
    if not fn_stride16_index(insns) or "csel" not in text:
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
        fp = fn_rt_fingerprint(insns)        # true request-table function
        b9 = fn_has_b9dc_table(insns)        # weak movk marker (FP-prone)
        st = fn_stride16_index(insns)        # set of scale-16 encodings, or None
        s2 = fn_site2_discarded_bounds(insns)
        score = (4 if fp else 0) + (2 if st else 0) + (1 if b9 else 0) + (1 if s2 else 0)
        # A request-table consumer MUST carry the table-pointer writeback load;
        # the bare movk #0xb9dc marker alone is not unique (kalloc-zone helpers
        # carry it) and admitting those was the scanner's false-positive class.
        if fp:
            scored.append((score, fn_va, len(insns), fp, b9, st, s2))

    scored.sort(key=lambda x: (-x[0], x[1]))
    print(f"kernel: {args.kernel}")
    print(f"__TEXT_EXEC base {text_va:#x} size {len(text)}")
    print(f"request-table functions (fingerprint-gated): {len(scored)}\n")
    for score, va, nins, fp, b9, st, s2 in scored[: args.top]:
        flags = []
        if fp:
            flags.append("rt-load-fingerprint")
        if b9:
            flags.append("movk-0xb9dc")
        if st:
            flags.append("stride16{," + ",".join(sorted(st)) + "}")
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
