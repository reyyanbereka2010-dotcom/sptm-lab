#!/usr/bin/env python3
"""Normalized, readable diff of two ExportSPTMFunctions functions.json exports.

Usage:
    python3 lab/diff_ghidra_exports.py OLD.json NEW.json --output OUT.diff

The normalizer removes:
  - absolute and image-relative addresses (large 0x... tokens, and
    Ghidra address-derived symbols like FUN_1234abcd / DAT_00081234),
  - source line artifacts (// file:line comments, line markers),
  - whitespace that does not affect the displayed control flow.
It preserves function names, small constants, calls, and ordering.  The result
is a unified text diff, not a byte-count diff.

If a function exists in both images it is compared directly.  A
renamed-function report is also emitted using similarity heuristics, but
those links are labeled CANDIDATE and require manual confirmation.
"""
import argparse
import difflib
import json
import re
import sys


def normalize(text):
    """Remove addresses, source line artifacts, and insignificant
    whitespace.  Preserves names, constants, calls, and ordering."""
    out = []
    for line in text.splitlines():
        line = re.sub(r"//.*", "", line)          # comments / line markers
        line = re.sub(r"/\*.*?\*/", "", line, flags=re.S)
        # absolute / image-relative addresses: large 0x... tokens
        # (>= 6 hex digits).  Small hex constants (0x4, 0x3f) are
        # preserved as constants.
        line = re.sub(r"\b0[xX][0-9a-fA-F]{6,}\b", "<addr>", line)
        # image-relative address syntax: Ghidra default symbol names
        # derived from entry addresses (FUN_1234abcd, DAT_00081234, ...)
        line = re.sub(
            r"\b(FUN|DAT|LAB|SUB|PTR|OFF|UNK|BYTE|WORD|DWORD|QWORD)"
            r"_[0-9a-fA-F]{4,16}\b",
            r"\1_<addr>", line)
        line = re.sub(r"<[A-Za-z0-9_$+]+>", "<sym>", line)
        if line.strip():
            out.append(line.rstrip())
    return "\n".join(out)


def _score(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def renamed_candidates(old_norm, new_norm, threshold=0.75):
    """Similar functions with different names: CANDIDATES only."""
    names_old = set(old_norm) - set(new_norm)
    names_new = set(new_norm) - set(old_norm)
    pairs = []
    for no in sorted(names_old):
        for nn in sorted(names_new):
            a = old_norm[no]
            b = new_norm[nn]
            # Empty bodies (thunks, failed decompiles) would otherwise
            # score a meaningless 1.0 similarity; never propose them.
            if not a.strip() or not b.strip():
                continue
            s = _score(a, b)
            if s >= threshold:
                pairs.append((s, no, nn))
    return sorted(pairs, reverse=True)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="normalized, readable function diff of Ghidra exports")
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    with open(args.old) as f:
        old = json.load(f)
    with open(args.new) as f:
        new = json.load(f)

    old_norm = {f["name"]: normalize(f.get("decompiled", ""))
                for f in old.get("functions", [])}
    new_norm = {f["name"]: normalize(f.get("decompiled", ""))
                for f in new.get("functions", [])}

    out_lines = []
    out_lines.append(f"# diff {args.old} -> {args.new}")
    out_lines.append(f"old: {len(old_norm)} functions; "
                     f"new: {len(new_norm)} functions")

    for name in sorted(set(old_norm) | set(new_norm)):
        o = old_norm.get(name)
        n = new_norm.get(name)
        if o is None:
            out_lines.append(f"\n=== {name}: only in NEW ===")
            out_lines.extend("    " + ln for ln in n.splitlines())
        elif n is None:
            out_lines.append(f"\n=== {name}: only in OLD ===")
            out_lines.extend("    " + ln for ln in o.splitlines())
        elif o != n:
            out_lines.append(f"\n=== {name}: changed ===")
            out_lines.extend(difflib.unified_diff(
                o.splitlines(), n.splitlines(),
                fromfile=f"old:{name}", tofile=f"new:{name}", lineterm=""))

    cands = renamed_candidates(old_norm, new_norm)
    if cands:
        out_lines.append("\n# renamed-function CANDIDATES "
                         "(similarity heuristics, require manual "
                         "confirmation)")
        for s, no, nn in cands:
            out_lines.append(f"# CANDIDATE {no} -> {nn} (similarity "
                             f"{s:.3f})")

    text = "\n".join(out_lines) + "\n"
    with open(args.output, "w") as f:
        f.write(text)
    print(f"[+] wrote {args.output} ({len(old_norm)} old, "
          f"{len(new_norm)} new, {len(cands)} renamed candidates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
