#!/usr/bin/env python3
"""
[INPUT]: depends on kcfileset.load_kernel for section file offsets; depends on
         capstone for ARM64 decode; depends on the JSON written by
         kcinline_tables.py for the case list of one switch dispatcher.
[OUTPUT]: exports case_strings(path, kext, cases) -> list of per-case dicts
          {va, insns, strings, calls}, and a CLI that writes per-selector rows
          {sel, case, strings, calls}. Direct string references are resolved
          from adrp+add/ldr pairs; a case block ends at the next case start or
          at the first unconditional transfer out of it.
[POS]: turns a recovered selector table into readable per-selector semantics
       (entitlement names, log strings) without a decompiler. Used to explain
       why a fuzzed selector returned kIOReturnNotPrivileged: the case block
       names the entitlement it tests.
"""
import argparse
import bisect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN  # noqa: E402
import kcfileset as KF  # noqa: E402

MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
TERMINATORS = {"ret", "retab", "br", "braa", "braaz", "brab", "brabz", "b"}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def build_sections(k):
    return [(s[2], s[2] + s[3], s[4]) for s in k.sections if s[3] and s[4]]


def va2off(secs, va, size=0):
    for a, b, f in secs:
        if a <= va < b and (not size or va + size <= b):
            return f + (va - a)
    return None


def cstring(data, secs, va):
    o = va2off(secs, va)
    if o is None:
        return None
    e = data.find(b"\x00", o, o + 240)
    if e < 0:
        return None
    b = data[o:e]
    if len(b) < 4 or any(c < 0x20 or c > 0x7e for c in b):
        return None
    return b.decode()


def case_strings(data, secs, case, stop, limit=400):
    o = va2off(secs, case)
    if o is None:
        return {"va": case, "insns": 0, "strings": [], "calls": []}
    ins = list(MD.disasm(data[o:o + min(4 * limit, stop - case)], case))
    strs, calls = [], []
    for i, x in enumerate(ins):
        if i and ins[i - 1].mnemonic in TERMINATORS:
            ins = ins[:i]
            break
        if x.mnemonic == "adrp":
            reg = x.op_str.split(",")[0]
            try:
                page = int(x.op_str.split("#")[1], 16)
            except (IndexError, ValueError):
                continue
            for y in ins[i + 1:i + 4]:
                if y.mnemonic in ("add", "ldr", "ldrb", "ldrh") and \
                        y.op_str.startswith(reg + ",") and "#" in y.op_str:
                    try:
                        s = cstring(data, secs, page + int(y.op_str.split("#")[-1], 16))
                    except ValueError:
                        break
                    if s:
                        strs.append(s)
                    break
        elif x.mnemonic in ("bl", "b") and "#" in x.op_str and \
                x.op_str.split("#")[-1].startswith("0x"):
            calls.append(int(x.op_str.split("#")[-1], 16))
    return {"va": case, "insns": len(ins),
            "strings": sorted(set(strs)), "calls": calls}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("tables_json")
    ap.add_argument("--kext", required=True)
    ap.add_argument("--n", type=int, default=0, help="pick the table with n cases")
    ap.add_argument("--sel0", action="store_true",
                    help="selector 1 maps to case[0] (default); use --sel0 for "
                         "tables indexed by the selector itself")
    ap.add_argument("--json")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard(args.kernel)

    data, kexts = KF.load_kernel(args.kernel)
    k = kexts[args.kext]
    secs = build_sections(k)
    tabs = [t for t in json.load(open(args.tables_json))["tables"]
            if t["kext"] == args.kext]
    if args.n:
        tabs = [t for t in tabs if t["n"] == args.n]
    if not tabs:
        sys.exit("no table matched")
    t = max(tabs, key=lambda x: x["n"])
    cases = t["cases"]
    starts = sorted(set(cases))

    rows = []
    for sel, c in enumerate(cases, start=0 if args.sel0 else 1):
        j = bisect.bisect_right(starts, c)
        stop = starts[j] if j < len(starts) else c + 4 * 400
        info = case_strings(data, secs, c, stop)
        rows.append({"sel": sel, "case": c, **{kk: info[kk] for kk in
                                               ("insns", "strings", "calls")}})

    if args.json:
        json.dump({"kext": args.kext, "adr_va": t["adr_va"],
                   "table_va": t["table_va"], "n": t["n"], "rows": rows},
                  open(args.json, "w"), indent=1)
        print(f"wrote {args.json} ({len(rows)} selectors)")

    for r in rows:
        if r["strings"]:
            print(f"sel {r['sel']:3d} 0x{r['case']:x} {r['insns']:4d}  " +
                  ", ".join(r["strings"][:5]))


if __name__ == "__main__":
    sys.exit(main())
