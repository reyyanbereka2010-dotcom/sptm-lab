#!/usr/bin/env python3
"""IOHIDFamily caps-table site ENUMERATOR (v4) — register-precise guard test.

v3 fixed the constant-hoisting blind spot (8 sites, not 6) but its BOUND test
was a text-window heuristic: any `ldr w,[x,#0x40]` + `cmp w` + `b.ge` within
45 instructions counted as a bound. That is exactly the false-positive shape
this pass is meant to exclude, and it produced 4 spurious BOUNDs on A446.

v4 binds the test to the actual index register:

  idx_reg  = the w source of smull/madd that was sxtw'd for the multiply
  BOUND    iff, between the function entry and the multiply, there is
             `ldr wC, [x?, #0x40]`        (count)
           followed by `cmp wIdx, wC` / `cmp wC, wIdx`
           followed by a conditional branch that jumps *past* the multiply
           (target >= multiply address), i.e. the load is skipped, not merely
           followed by an unrelated compare.

  WRAP-ONLY iff no such bound, but the int32-multiply-overflow idiom is
  present (cmp xOff, wIdx, sxtw + csel poison 0x2bad<<48).

  NO-GUARD  otherwise.

Index provenance is resolved by walking back from the multiply to the sxtw of
each candidate w source, then to the instruction that wrote that register
(ldp/ldr/ldrsw/mov), so attacker-control is read off the actual source field.

usage: iohid_caps_enum4.py <kc> [<kc> ...]
"""
import sys, os, bisect, re
from collections import Counter

LAB = "/path/to/sptm-lab/lab"
sys.path.insert(0, os.path.join(LAB, "kc"))
sys.path.insert(0, LAB)

import capstone  # noqa: E402
from kcfileset import load_kernel  # noqa: E402
from funcstarts import decode  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

KEXT = "com.apple.iokit.IOHIDFamily"
WR = re.compile(r"^w(\d+)$")
XR = re.compile(r"^x(\d+)$")


def load(path):
    data, ks = load_kernel(path)
    for seg, sn, addr, sz, fo in ks[KEXT].sections:
        if seg == "__TEXT_EXEC" and sn == "__text":
            return addr, data[fo:fo + sz], decode(data, KEXT)[2]
    raise SystemExit(f"no __TEXT_EXEC.__text in {path}")


def imm_of(op):
    m = re.match(r"^#(-?0x[0-9a-fA-F]+|-?\d+)$", op.strip())
    return (int(m.group(1), 0) & 0xFFFFFFFF) if m else None


def reg_of(op):
    op = op.strip()
    m = WR.match(op)
    if m:
        return int(m.group(1)), "w"
    m = XR.match(op)
    if m:
        return int(m.group(1)), "x"
    return None


def split_ops(ins):
    """Split capstone operands on top-level commas only (memory operands
    contain their own comma: `w9, [x20, #0x40]`)."""
    s = ins.op_str or ""
    out, cur, depth = [], "", 0
    for ch in s:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def branch_target(ins):
    m = re.match(r"^#(0x[0-9a-f]+)$", ins.op_str.strip())
    return int(m.group(1), 16) if m else None


def analyze(path, tag, verbose=True):
    text_va, code, starts = load(path)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    insns = list(disasm_all(md, code, text_va))
    txt = [f"{i.mnemonic} {i.op_str}" for i in insns]
    addrs = [i.address for i in insns]
    print(f"===== {tag}: {len(insns)} insns, {len(starts)} funcs =====")

    def fn_of(va):
        i = bisect.bisect_right(starts, va) - 1
        return starts[i] if i >= 0 else 0

    # ---- pass 1: constant propagation, find 0x14 multiplies -------------
    sites = []
    cur_fn, consts = None, {}
    for idx, ins in enumerate(insns):
        f = fn_of(ins.address)
        if f != cur_fn:
            cur_fn, consts = f, {}
        m, parts = ins.mnemonic, split_ops(ins)
        if m in ("mov", "movz") and len(parts) == 2:
            d, v = reg_of(parts[0]), imm_of(parts[1])
            if d and d[1] == "w" and v is not None:
                consts[d[0]] = v
            elif d and d[1] == "w":
                consts.pop(d[0], None)
        elif m == "orr" and len(parts) == 3 and parts[1] == "wzr":
            d, v = reg_of(parts[0]), imm_of(parts[2])
            if d and d[1] == "w" and v is not None:
                consts[d[0]] = v
        elif m in ("smull", "madd", "mul", "umull"):
            srcs = parts[1:3] if m in ("smull", "mul") else parts[1:4]
            hit = [reg_of(s) for s in srcs
                   if reg_of(s) and reg_of(s)[1] == "w" and consts.get(reg_of(s)[0]) == 0x14]
            if hit:
                # the *other* w source is the index register
                others = [reg_of(s) for s in srcs
                          if reg_of(s) and reg_of(s)[1] == "w" and consts.get(reg_of(s)[0]) != 0x14]
                sites.append((f, idx, m, others))
            for s in srcs:
                r = reg_of(s)
                if r and r[1] == "w":
                    consts.pop(r[0], None)
        elif parts and reg_of(parts[0]) and reg_of(parts[0])[1] == "w":
            consts.pop(reg_of(parts[0])[0], None)

    print(f"0x14 multiply sites: {len(sites)} in {len(set(s[0] for s in sites))} funcs")

    # ---- pass 2: classify each site -------------------------------------
    out = []
    for f, idx, mn, others in sites:
        va = insns[idx].address
        lo = bisect.bisect_left(starts, f)
        fstart = starts[lo]
        fend_i = bisect.bisect_right(starts, va)
        fend = starts[fend_i] if fend_i < len(starts) else text_va + len(code)

        # index register set (candidate w sources of the multiply)
        idx_regs = {r[0] for r in others}
        # map sxtw dest -> source w reg (nearest preceding sxtw of a multiply source)
        sxtw_map = {}
        j = idx - 1
        floor = max(0, idx - 80)
        while j >= floor and insns[j].address >= fstart:
            ins = insns[j]
            if ins.mnemonic == "sxtw":
                ps = split_ops(ins)
                if len(ps) == 2:
                    d, s = reg_of(ps[0]), reg_of(ps[1])
                    if d and s and d[1] == "x" and s[1] == "w" and s[0] in idx_regs:
                        sxtw_map[d[0]] = (s[0], insns[j].address)
            j -= 1

        # precise bound: count load -> cmp on index reg -> branch past multiply
        bound_hits = []
        for j in range(bisect.bisect_left(addrs, fstart), idx):
            ins = insns[j]
            if ins.mnemonic != "ldr":
                continue
            ps = split_ops(ins)
            if len(ps) != 2:
                continue
            d, mem = reg_of(ps[0]), ps[1]
            mb = re.match(r"^\[x(\d+), #0x40\]$", mem)
            if not (d and d[1] == "w" and mb):
                continue
            cnt_reg = d[0]
            # scan forward for cmp involving cnt_reg and an idx reg, then branch.
            # The count may be hoisted out of the loop preheader, so this is not
            # an 8-instruction window; stop at a backward branch (loop end).
            for k in range(j + 1, min(j + 48, len(insns))):
                ik = insns[k]
                if ik.mnemonic in ("b", "ret", "br") and k != j:
                    tgt = branch_target(ik)
                    if tgt is None or tgt <= ik.address:
                        break
                if ik.mnemonic != "cmp":
                    continue
                kp = split_ops(ik)
                if len(kp) != 2:
                    continue
                ka, kb = reg_of(kp[0]), reg_of(kp[1])
                if not (ka and kb and ka[1] == "w" and kb[1] == "w"):
                    continue
                pair = {ka[0], kb[0]}
                if cnt_reg not in pair:
                    continue
                if not (pair & idx_regs or pair & set(sxtw_map)):
                    continue
                # conditional branch that skips the multiply
                for l in range(k + 1, min(k + 4, len(insns))):
                    b = insns[l]
                    if b.mnemonic.startswith("b."):
                        tgt = branch_target(b)
                        if tgt is not None and tgt > va:
                            bound_hits.append((ik.address, txt[k], b.address, b.mnemonic, tgt))
                        break
                    if b.mnemonic in ("b", "ret", "br", "blr"):
                        break
        # wrap idiom
        win = txt[max(0, idx - 45):idx + 12]
        poison = any("0x2bad" in t for t in win)
        ovf = any(re.match(r"^cmp x\d+, w\d+, sxtw$", t) for t in win)

        if bound_hits:
            g = "BOUND"
        elif poison and ovf:
            g = "WRAP-ONLY"
        elif poison:
            g = "WRAP-POISON-NO-CMP"
        else:
            g = "NO-GUARD"

        # provenance of the index register: nearest preceding write to the w
        # source of the sxtw (covers ldp's second destination as well as mov/ldr)
        prov = "?"
        prov_regs = {wr for wr, _ in sxtw_map.values()} or idx_regs
        for j in range(bisect.bisect_left(addrs, fstart), idx):
            ins = insns[j]
            ps = split_ops(ins)
            if not ps:
                continue
            dests = []
            if ins.mnemonic in ("ldp", "ldnp"):
                for p in ps[:2]:
                    r = reg_of(p)
                    if r:
                        dests.append(r[0])
            else:
                r = reg_of(ps[0])
                if r:
                    dests.append(r[0])
            if any(d in prov_regs for d in dests):
                prov = f"{ins.address:#x}: {txt[j]}"

        out.append(dict(fn=f, va=va, g=g, prov=prov, bound=bound_hits))
        print(f"\n  fn {f:#x}  site {va:#x}  [{mn}]  -> {g}")
        print(f"    idx provenance: {prov}")
        for h in bound_hits:
            print(f"    bound: cmp@{h[0]:#x} '{h[1]}' -> {h[3]} {h[4]:#x}")
        for i2 in range(idx - 10, min(len(insns), idx + 8)):
            mark = " >>" if i2 == idx else "   "
            print(f"    {mark} {insns[i2].address:#x} {txt[i2]}")

    print(f"\nSUMMARY {tag}: {dict(Counter(o['g'] for o in out))} sites={len(out)} "
          f"funcs={len(set(o['fn'] for o in out))}")
    return out


if __name__ == "__main__":
    for p in (sys.argv[1:] or ["lab/kc/kernel-24A446.decompressed"]):
        analyze(p, os.path.basename(p))
