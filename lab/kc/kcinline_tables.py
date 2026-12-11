#!/usr/bin/env python3
"""
[INPUT]: depends on kcfileset.load_kernel for the fileset/segment/section map;
         depends on capstone (ARM64) for local decode of a 0x240-byte window
         per hit; depends on numpy for the whole-image 4-byte ADR scan.
[OUTPUT]: exports find_inline_tables(path) -> list of dicts, and a CLI that
          writes the same list as JSON plus a per-kext summary. Each record is
          one switch dispatcher whose jump table lives inline in __text:
          {kext, adr_va, table_va, cmp_imm, n, cases:[va...]}.
[POS]: fills the census hole left by kctriage.py. kctriage scans only *data*
       sections for `{fn, scalarIn, structIn, scalarOut, structOut}` arrays
       (stride 24/40). A class that overrides IOUserClient::externalMethod with
       a switch instead of passing IOExternalMethodDispatch emits a jump table
       in __text and is invisible to it. AppleSEPKeyStore is the proof: 0 tables
       found by kctriage, 169 selectors in reality, recovered here from the
       `adr xB, .` + `add` + `br` idiom at 0xfffffff00916c868.
"""
import argparse
import bisect
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN  # noqa: E402
import kcfileset as KF  # noqa: E402

MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
ADR_SELF_MASK = np.uint32(0xFFFFFFE0)
ADR_SELF_WORD = np.uint32(0x10000000)
BACK = 0x200
FWD = 0x40
MAX_CASES = 1024


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def build_maps(kexts):
    """Return (seg_rows, text_rows, sec_by_va, sec_by_off), all sorted.

    seg_rows   (lo, hi, name)       kext attribution by VA
    text_rows  (lo, hi, name)       __text extent per kext
    sec_by_va  (lo, hi, fileoff)    VA -> file
    sec_by_off (foff, fend, va)     file -> VA
    """
    segs, texts, sva, soff = [], [], [], []
    for name, k in kexts.items():
        t = [(s[2], s[2] + s[3]) for s in k.sections if s[1] == "__text"]
        if t:
            texts.append((min(a for a, _ in t), max(b for _, b in t), name))
        for _seg, _n, a, sz, _f in k.segments:
            if sz:
                segs.append((a, a + sz, name))
        for _seg, _n, a, sz, f in k.sections:
            if sz and f:
                sva.append((a, a + sz, f))
                soff.append((f, f + sz, a))
    segs.sort()
    texts.sort()
    sva.sort()
    soff.sort()
    return segs, texts, sva, soff


def lookup(rows, va):
    i = bisect.bisect_right([r[0] for r in rows], va) - 1
    if i < 0:
        return None
    r = rows[i]
    return r if va < r[1] else None


def regs(op_str):
    return [p.strip() for p in op_str.split(",")]


def parse_table(ins, idx):
    """From the adr index, recover {adr_va, table_va, cmp_imm} or None."""
    if idx + 2 >= len(ins):
        return None
    add, br = ins[idx + 1], ins[idx + 2]
    if add.mnemonic != "add" or br.mnemonic != "br":
        return None
    r = regs(add.op_str)
    if len(r) != 3 or regs(br.op_str)[0] != r[0]:
        return None
    if r[1] != regs(ins[idx].op_str)[0] or r[2] != r[0]:
        return None
    idx_reg = r[0]

    ldr_i = None
    for j in range(idx - 1, max(-1, idx - 8), -1):
        x = ins[j]
        if x.mnemonic == "ldrsw" and idx_reg in x.op_str:
            ldr_i = j
            break
    if ldr_i is None:
        return None
    op = ins[ldr_i].op_str
    if "[" not in op or "]" not in op:
        return None
    inner = op[op.index("[") + 1:op.index("]")]
    tbl_reg = inner.split(",")[0].strip()

    tbl_va = None
    for j in range(ldr_i - 1, max(-1, ldr_i - 12), -1):
        x = ins[j]
        if x.mnemonic == "adrp" and x.op_str.startswith(tbl_reg + ","):
            page = int(x.op_str.split("#")[1], 16)
            for y in ins[j + 1:j + 4]:
                if y.mnemonic == "add" and y.op_str.startswith(tbl_reg + ","):
                    tbl_va = page + int(y.op_str.split("#")[1], 16)
                    break
            break
    if tbl_va is None:
        return None

    cmp_imm = None
    for j in range(ldr_i - 1, max(-1, ldr_i - 96), -1):
        x = ins[j]
        if x.mnemonic == "cmp" and "#" in x.op_str:
            try:
                cmp_imm = int(x.op_str.split("#")[1], 16)
            except ValueError:
                continue
            break
    return {"adr_va": ins[idx].address, "table_va": tbl_va, "cmp_imm": cmp_imm}


def find_inline_tables(path):
    data, kexts = KF.load_kernel(path)
    _segs, texts, sva, soff = build_maps(kexts)
    text_starts = [t[0] for t in texts]
    off_starts = [s[0] for s in soff]

    n = len(data) // 4
    w = np.frombuffer(data[:n * 4], dtype="<u4")
    hits = np.nonzero((w & ADR_SELF_MASK) == ADR_SELF_WORD)[0]

    out = []
    for h in hits.tolist():
        foff = h * 4
        i = bisect.bisect_right(off_starts, foff) - 1
        if i < 0:
            continue
        f, fend, a = soff[i]
        if not (f <= foff < fend):
            continue
        adr_va = a + (foff - f)

        ti = bisect.bisect_right(text_starts, adr_va) - 1
        if ti < 0:
            continue
        tlo, thi, name = texts[ti]
        if not (tlo <= adr_va < thi):
            continue

        lo_va = max(a, adr_va - BACK)
        hi_va = min(fend - f + a, adr_va + FWD)
        ins = list(MD.disasm(data[f + (lo_va - a):f + (hi_va - a)], lo_va))
        idx = next((k for k, x in enumerate(ins) if x.address == adr_va), None)
        if idx is None:
            continue
        info = parse_table(ins, idx)
        if not info or not (tlo <= info["table_va"] < thi):
            continue

        row = lookup(sva, info["table_va"])
        if row is None:
            continue
        toff = row[2] + (info["table_va"] - row[0])

        cases = []
        cap = min((info["cmp_imm"] + 1) if info["cmp_imm"] is not None else MAX_CASES,
                  MAX_CASES)
        for k in range(cap):
            if toff + 4 * k + 4 > len(data):
                break
            d = struct.unpack_from("<i", data, toff + 4 * k)[0]
            tgt = (info["adr_va"] + d) & 0xFFFFFFFFFFFFFFFF
            if not (tlo <= tgt < thi) or (tgt & 3):
                break
            cases.append(int(tgt))
        if len(cases) < 2:
            continue
        out.append({"kext": name, "adr_va": int(info["adr_va"]),
                    "table_va": int(info["table_va"]), "cmp_imm": info["cmp_imm"],
                    "n": len(cases), "cases": cases})
    out.sort(key=lambda r: (r["kext"], -r["n"]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--json")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard(args.kernel)
    res = find_inline_tables(args.kernel)
    print(f"kernel: {args.kernel}")
    print(f"inline jump-table dispatchers: {len(res)}")
    per = {}
    for r in res:
        per.setdefault(r["kext"], []).append(r)
    print(f"kexts with a dispatcher     : {len(per)}")
    for kn in sorted(per, key=lambda k: -max(x["n"] for x in per[k])):
        rs = sorted(per[kn], key=lambda x: -x["n"])
        best = rs[0]
        more = f" (+{len(rs)-1} more)" if len(rs) > 1 else ""
        print(f"  {kn:56s} sel={best['n']:4d}  cmp={best['cmp_imm']}  "
              f"@0x{best['adr_va']:x}{more}")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"kernel": args.kernel, "tables": res}, f, indent=1)
        print(f"wrote {args.json}")


if __name__ == "__main__":
    sys.exit(main())
