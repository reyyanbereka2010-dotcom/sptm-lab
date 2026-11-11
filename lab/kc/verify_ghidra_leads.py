#!/usr/bin/env python3
"""Verify Ghidra listing leads on 24A446 kernel [O-only output].

- IPC Site2 @ 0xa215050 (+ sibling 0xa21475c): csel vs store register wiring
- 19 copyout sites flagged by LookCopyout.java: length/source bounds in window
- NECP TLV walker @ 0xa507dec: b.lo on underflow
"""
from __future__ import annotations

__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import re
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, Cs

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kext_func_diff import get_section, kext_sections  # noqa: E402
import funcstarts  # noqa: E402
from bl_callers import load as bl_load  # noqa: E402
import isa_mnem  # noqa: E402

KERNEL = Path(__file__).resolve().parent / "kernel-24A446.decompressed"
COPYOUT = 0xFFFF_FFF0_0A3A_DA3C
SITE2 = 0xFFFF_FFF0_0A21_5050
SITE2_SIB = 0xFFFF_FFF0_0A21_475C
NECP_WALK = 0xFFFF_FFF0_0A50_7DEC

COPYOUT_FLAGGED = [
    0xFFFF_FFF0_0A20_ED78,
    0xFFFF_FFF0_0A38_B768,
    0xFFFF_FFF0_0A3E_5C0C,
    0xFFFF_FFF0_0A40_265C,
    0xFFFF_FFF0_0A42_6AC0,
    0xFFFF_FFF0_0A46_935C,
    0xFFFF_FFF0_0A46_9768,
    0xFFFF_FFF0_0A48_8F54,
    0xFFFF_FFF0_0A53_04A0,
    0xFFFF_FFF0_0A53_6B5C,
    0xFFFF_FFF0_0A71_4998,
    0xFFFF_FFF0_0A71_4F3C,
    0xFFFF_FFF0_0A72_F414,
    0xFFFF_FFF0_0A72_F5A8,
    0xFFFF_FFF0_0A76_0DE0,
    0xFFFF_FFF0_0A76_4260,
    0xFFFF_FFF0_0A7D_28B8,
    0xFFFF_FFF0_0A7E_F924,
    0xFFFF_FFF0_0A81_F9D0,
]


def load_text() -> tuple[bytes, int]:
    data = KERNEL.read_bytes()
    _n, sections, _ = kext_sections(data, "com.apple.kernel")
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    return text, va


def insns_at(md: Cs, text: bytes, text_va: int, start: int, count: int):
    off = start - text_va
    blob = text[max(0, off - count * 4) : off + 4]
    base = start - min(count, max(0, off // 4)) * 4
    return list(disasm_all(md, blob, base))


def insns_forward(md: Cs, text: bytes, text_va: int, start: int, count: int):
    """Disassemble a bounded forward window starting at ``start``.

    ``insns_at`` is intentionally a backward context helper.  Site-2
    verification needs the opposite direction because the csel and raw
    x12 stores occur after the function entry.
    """
    off = start - text_va
    if off < 0 or off >= len(text):
        return []
    blob = text[off : min(len(text), off + count * 4)]
    return list(disasm_all(md, blob, start))


def fn_window(md: Cs, text: bytes, text_va: int, data: bytes, va: int, before: int = 55):
    _nm, _base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    import bisect

    i = bisect.bisect_right(starts, va) - 1
    fn = starts[i] if i >= 0 else text_va
    return insns_at(md, text, text_va, va, before)


def verify_site2(md: Cs, text: bytes, text_va: int, data: bytes, target: int, label: str) -> dict:
    # The old implementation used the backward-only context helper here and
    # therefore inspected only the entry instruction when target was a
    # function start.  That produced a silent false negative for the exact
    # csel -> raw x12 store shape this verifier is meant to test.
    insns = insns_forward(md, text, text_va, target, 80)
    body = "\n".join(f"{i.address:#x}\t{i.mnemonic}\t{i.op_str}" for i in insns)
    csel_reg = None
    store_uses_unchecked = False
    bound_cmp = False
    for i, ins in enumerate(insns):
        if ins.mnemonic == "cmp":
            bound_cmp = True
        if ins.mnemonic == "csel":
            csel_reg = ins.op_str.split(",")[0].strip()
        if isa_mnem.is_store(ins.mnemonic) and "x12" in ins.op_str:
            # store through x12 (unchecked base in Site2 pattern)
            if csel_reg and csel_reg not in ins.op_str:
                store_uses_unchecked = True
    return {
        "label": label,
        "va": target,
        "bound_cmp": bound_cmp,
        "csel": csel_reg,
        "store_x12_not_csel": store_uses_unchecked,
        "tail": body,
    }


def window_before_call(md: Cs, text: bytes, text_va: int, call_va: int, n: int = 32):
    return [i for i in insns_at(md, text, text_va, call_va, n) if i.address < call_va]


def verify_copyout_site(md: Cs, text: bytes, text_va: int, call_va: int) -> dict:
    insns = window_before_call(md, text, text_va, call_va, 40)
    text_join = " ".join(f"{i.mnemonic} {i.op_str}" for i in insns)
    verdict = "UNCLEAR"
    notes: list[str] = []

    # explicit min/clamp patterns
    if re.search(r"\bcmp\b.*\bx2\b", text_join) or re.search(r"\bcmp\b.*\bw2\b", text_join):
        notes.append("cmp_vs_len_reg")
    if "b.lo" in text_join or "b.hi" in text_join or "b.ls" in text_join:
        notes.append("branch_on_compare")
    if re.search(r"\b(csel|cmin|cmax)\b", text_join):
        notes.append("csel_minmax")
    if re.search(r"\bbl\b", text_join):
        notes.append("helper_bl")

    if "cmp_vs_len_reg" in notes and "branch_on_compare" in notes:
        verdict = "BOUNDED"
    elif re.search(r"mov\s+[wx]2,\s+#0x", text_join) or re.search(r"movk\s+[wx]2", text_join):
        verdict = "CONST_OR_MOVK_LEN"
    elif "csel_minmax" in notes or "helper_bl" in notes:
        verdict = "LIKELY_OK"
    elif re.search(r"add\s+[wx]2,\s+[wx]2,\s+#", text_join) and "cmp_vs_len_reg" in notes:
        verdict = "LIKELY_OK"

    # stack source with struct field len often safe
    if call_va in (0xFFFF_FFF0_0A46_935C, 0xFFFF_FFF0_0A46_9768):
        verdict = "STRUCT_FIELD_LEN"
        notes.append("stack_src")

    return {"call": call_va, "verdict": verdict, "notes": notes, "window": text_join[-400:]}


def verify_necp(md: Cs, text: bytes, text_va: int) -> dict:
    # scan forward from walker for cmp + b.lo within 80 insns
    insns = insns_at(md, text, text_va, NECP_WALK + 0x500, 200)
    insns = [i for i in insns if NECP_WALK <= i.address <= NECP_WALK + 0x500]
    hit = None
    for i, ins in enumerate(insns):
        if ins.mnemonic != "cmp":
            continue
        nxt = insns[i + 1] if i + 1 < len(insns) else None
        if nxt and nxt.mnemonic == "b.lo":
            hit = (ins.address, nxt.address)
            break
    return {"walker": NECP_WALK, "cmp_b_lo": hit}


def verify_site2_callers() -> list[tuple[int, str]]:
    idx = bl_load()
    out = []
    for cva in idx[SITE2]:
        insns = []  # filled below in main
        out.append((cva, ""))
    return out


def main() -> int:
    data = KERNEL.read_bytes()
    text, text_va = load_text()
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

    print("=== IPC Site2 verification ===")
    for va, lab in ((SITE2, "Site2"), (SITE2_SIB, "sibling_475c")):
        r = verify_site2(md, text, text_va, data, va, lab)
        bug_shape = r["store_x12_not_csel"] and r["bound_cmp"]
        print(f"{lab} {va:#x}: bound_cmp={r['bound_cmp']} csel_dst={r['csel']} "
              f"store_via_x12_not_csel={r['store_x12_not_csel']} => bug_shape={bug_shape}")

    idx = bl_load()
    callers = idx[SITE2]
    print(f"\nSite2 callers: {len(callers)}")
    import bisect
    _nm, _base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    for cva in callers:
        win = window_before_call(md, text, text_va, cva, 12)
        w2_src = "?"
        skip = False
        for ins in reversed(win):
            if ins.mnemonic == "cbz" and "w2" in ins.op_str:
                skip = True
            if ins.mnemonic == "ldr" and "w2" in ins.op_str.split(",")[0]:
                w2_src = ins.op_str
                break
        i = bisect.bisect_right(starts, cva) - 1
        fn = starts[i] if i >= 0 else 0
        print(f"  bl {cva:#x} fn={fn:#x} w2={w2_src} cbz_w2_skip={skip}")

    print("\n=== copyout flagged sites (19) ===")
    counts = {}
    for cva in COPYOUT_FLAGGED:
        r = verify_copyout_site(md, text, text_va, cva)
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
        print(f"  {cva:#x}  {r['verdict']}  {','.join(r['notes']) or '-'}")
    print(f"verdict histogram: {counts}")

    print("\n=== NECP TLV walker ===")
    necp = verify_necp(md, text, text_va)
    print(f"  cmp+b.lo pair: {necp['cmp_b_lo']}")

    print("\n=== copyout target symbol ===")
    n_copyout = len(idx.get(COPYOUT, []))
    print(f"  total bl copyout: {n_copyout}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
