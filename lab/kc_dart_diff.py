#!/usr/bin/env python3
"""Function-level 24A446 vs 24B5099f diff of the DART-side kernelcache code.

Diffs llvm-objdump disassembly of the two DART components found in each
kernelcache — the AppleT8110DART kext __text and IODARTFamily __text —
between the 24A446 (24A) and 24B5099f (27.2) decompressed kernelcaches.

Method (all change claims are [I]-grade; every changed function prints the
RAW instructions of both builds side by side so nothing rests on the
normalization alone):
- Function boundaries: arm64e kernelcache functions begin with BTI
  ('bti c'); a new function starts at every 'bti' instruction.
- Address normalization: for the 27.2 side every literal >= 0xfffffff000000000
  has the per-section vmaddr delta subtracted and is then page-aligned
  (v & ~0xFFF).  Identical source across a build slide therefore compares
  equal even though adrp/bl immediates move by a non-page-multiple delta.
  Page collisions can hide *constant-only* edits inside page granularity,
  which is why every reported change window shows the RAW lines too.
- Alignment: difflib over function signature tuples (normalized instruction
  lists), then instruction-level difflib inside mismatched function pairs.

Usage:
  kc_dart_diff.py <old_asm> <old_lo> <old_hi> <new_asm> <new_lo> <new_hi> \
      <delta> <label> <report_out>
"""
import difflib
import re
import sys

ABS_RE = re.compile(r"0x[0-9a-fA-F]+")
HEXWORD_RE = re.compile(r"^[0-9a-f]{8}$")
COMMENT_RE = re.compile(r"\s[#;]\s")


def parse_instrs(path, lo, hi):
    """Return list of (va, raw) instruction tuples for va in [lo, hi)."""
    out = []
    started = False
    with open(path) as f:
        for line in f:
            if ":" not in line:
                continue
            addr_s, rest = line.split(":", 1)
            addr_s = addr_s.strip()
            if not addr_s or not re.fullmatch(r"[0-9a-f]{16}", addr_s):
                continue
            va = int(addr_s, 16)
            if va < lo:
                continue
            if va >= hi:
                if started:
                    break
                continue
            started = True
            tokens = rest.split()
            if not tokens:
                continue
            if HEXWORD_RE.match(tokens[0]) and len(tokens) > 1:
                raw = " ".join(tokens[1:])
            else:
                raw = " ".join(tokens)
            m = COMMENT_RE.search(raw)
            if m:
                raw = raw[: m.start()].rstrip()
            out.append((va, raw))
    return out


IMM_RE = re.compile(r"(#?0x[0-9a-fA-F]+)")


def normalize(instr, delta):
    """Page-align kernel absolute addresses after removing a slide delta."""
    def sub(m):
        v = int(m.group(0), 16)
        if v >= 0xfffffff000000000 and v >= delta:
            v -= delta
        return hex(v & ~0xFFF)

    return ABS_RE.sub(sub, instr)


def signature(instr):
    """Fully blinded instruction form used for function-level alignment.

    All literals (register names aside) are replaced with #IMM so that
    pure build-slide shifts of adrp/add pairs or immediates do not look
    like code changes.  Raw lines are always printed in diff windows, so
    immediate-only edits are still visible in the instruction-level diff.
    """
    return IMM_RE.sub("#IMM", instr)


def split_functions(instrs, delta):
    """Split instruction list into functions at BTI boundaries.

    Each function is a tuple of (va, raw, norm, sig) instruction records.
    """
    funcs = []
    cur = []
    for va, raw in instrs:
        if raw.startswith("bti") and cur:
            funcs.append(cur)
            cur = []
        cur.append((va, raw))
    if cur:
        funcs.append(cur)
    return [tuple((va, raw, normalize(raw, delta), signature(raw))
                  for va, raw in fn)
            for fn in funcs]


class _Sink:
    def __init__(self):
        self.data = []

    def write(self, s):
        self.data.append(s)


def instr_diff(old_fn, new_fn, out):
    """Print instruction-level diff of one changed function pair."""
    old_lines = [f"{va:#016x}: {raw}" for va, raw, _, _ in old_fn]
    new_lines = [f"{va:#016x}: {raw}" for va, raw, _, _ in new_fn]
    old_n = [norm for _, _, norm, _ in old_fn]
    new_n = [norm for _, _, norm, _ in new_fn]
    sm = difflib.SequenceMatcher(None, old_n, new_n, autojunk=False)
    ops = [op for op in sm.get_opcodes() if op[0] != "equal"]
    if not ops:
        return 0
    buf = _Sink()
    print(f"\n--- changed function: 24A {old_fn[0][0]:#x} ({len(old_fn)} instrs)"
          f" -> 27.2 {new_fn[0][0]:#x} ({len(new_fn)} instrs) ---",
          file=buf)
    for tag, i1, i2, j1, j2 in ops:
        for k in range(max(0, i1 - 2), i1):
            print(f"    ctx OLD {old_lines[k]}", file=buf)
        for k in range(i1, i2):
            print(f"  - OLD {old_lines[k]}", file=buf)
        for k in range(j1, j2):
            print(f"  + NEW {new_lines[k]}", file=buf)
    out.extend(buf.data)
    return 1


def main() -> int:
    (old_asm, old_lo, old_hi, new_asm, new_lo, new_hi,
     delta, label, out_path) = sys.argv[1:10]
    old_lo, old_hi = int(old_lo, 0), int(old_hi, 0)
    new_lo, new_hi = int(new_lo, 0), int(new_hi, 0)
    delta = int(delta, 0)

    old_fns = split_functions(
        parse_instrs(old_asm, old_lo, old_hi), 0)
    new_fns = split_functions(
        parse_instrs(new_asm, new_lo, new_hi), delta)
    print(f"== {label} ==")
    print(f"functions: 24A={len(old_fns)}  27.2={len(new_fns)}")

    old_sigs = [tuple(s for _, _, _, s in fn) for fn in old_fns]
    new_sigs = [tuple(s for _, _, _, s in fn) for fn in new_fns]
    sm = difflib.SequenceMatcher(None, old_sigs, new_sigs, autojunk=False)

    lines = []
    sink = _Sink()
    n_ident = n_change = n_ins = n_del = 0

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            n_ident += i2 - i1
        elif tag == "replace":
            for k in range(min(i2 - i1, j2 - j1)):
                n_change += instr_diff(old_fns[i1 + k], new_fns[j1 + k],
                                       lines)
            if i2 - i1 != j2 - j1:
                print(f"\n!!! unpaired replace block "
                      f"OLD[{i1}:{i2}] NEW[{j1}:{j2}]", file=sink)
                lines.extend(sink.data)
        elif tag == "insert":
            n_ins += j2 - j1
            for k in range(j1, j2):
                print(f"\n+++ 27.2-only function at {new_fns[k][0][0]:#x} "
                      f"({len(new_fns[k])} instrs)", file=sink)
                lines.extend(sink.data)
                sink = _Sink()
        elif tag == "delete":
            n_del += i2 - i1
            for k in range(i1, i2):
                print(f"\n--- 24A-only function at {old_fns[k][0][0]:#x} "
                      f"({len(old_fns[k])} instrs)", file=sink)
                lines.extend(sink.data)
                sink = _Sink()

    print(f"identical={n_ident} changed={n_change} "
          f"inserted={n_ins} deleted={n_del}")
    with open(out_path, "w") as f:
        f.write("".join(lines))
    print(f"full diff written: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

