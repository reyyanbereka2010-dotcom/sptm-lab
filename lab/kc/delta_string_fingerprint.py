#!/usr/bin/env python3
"""Name 24A446->24B119 changed *core-kernel* functions by the literals they reference.

Why this exists. `com.apple.kernel` is stripped (`LC_SYMTAB nsyms=0`), so a
function-granular diff of the main kernel yields bare addresses with no names,
and the earlier triage had to dismiss the core-kernel CVEs (112576 COW, 112606
type confusion, 65350/112679 UAF, 112474/112507/84495 kernel *write*) as
"unlocalisable in a stripped image". The custom panic/assert strings a function
embeds *do* survive stripping -- they live in `__TEXT.__cstring` / `__os_log` --
so they name the subsystem and, often, the exact invariant. This module maps a
function start to the literals it materialises (adrp+add, adrp+ldr and adr).

The reusable entry point is `KernelStrings(path)`; `main()` drives it over
either the skeleton diff (`--diff`, unreliable alignment) or the reliable
mnemonic-match output (`--kfm /tmp/kfm.json`), so the two can be compared.

Usage: delta_string_fingerprint.py [--kfm OUT.json | --diff /tmp/sk_kernel.txt]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import json
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import funcstarts  # noqa: E402
import isa_mnem  # noqa: E402

_VECTOR_LOADS = ("ld1", "ld2", "ld3", "ld4")


def _scalar_load(m):
    """Scalar refinement of `isa_mnem.is_load` for cstring materialisation.

    A cstring pointer / char array is loaded with a scalar load; the vector
    multiple-structure loads (`ld1..ld4`) are excluded on purpose -- they move
    SIMD data, not a `char*`.
    """
    return isa_mnem.is_load(m) and not m.startswith(_VECTOR_LOADS)


def _written_x(ins):
    """x-registers written by `ins` (a 32-bit `wN` write is normalised to `xN`).

    Used to invalidate a tracked address register on every definition that is
    not the recognised `adrp`/`add #imm`, so a later `[reg, #off]` cannot read
    through a value the register no longer holds.
    """
    try:
        _, w = ins.regs_access()
    except Exception:
        return ()
    out = set()
    for r in w:
        n = ins.reg_name(r)
        if n[:1] == "w" and n[1:].isdigit():
            out.add("x" + n[1:])
        elif n[:1] == "x":
            out.add(n)
    return out

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]


def fileset_entry(data, name):
    n = U32(data, 16)
    off = 32
    for _ in range(n):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x80000035:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size
    return None


def segments(data, koff):
    """[(vmaddr, filesize, fileoff, name)] for every loaded segment."""
    n = U32(data, koff + 16)
    o = koff + 32
    out = []
    for _ in range(n):
        cmd, size = U32(data, o), U32(data, o + 4)
        if cmd == 0x19:
            seg = data[o + 8:o + 24].split(b"\0")[0].decode()
            out.append((U64(data, o + 24), U64(data, o + 48), U64(data, o + 40), seg))
        o += size
    return out


class KernelStrings:
    """Resolve the literals a stripped-kernel function references."""

    _md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    _md.detail = True      # regs_access() for clobber invalidation

    def __init__(self, path, kext="com.apple.kernel"):
        self.data = open(path, "rb").read()
        _, _, starts = funcstarts.decode(self.data, kext)
        self.starts = sorted(starts)
        koff = fileset_entry(self.data, kext)
        self.segs = segments(self.data, koff)
        txt_va, txt_fo, txt_sz = next(
            (v, f, s) for v, s, f, n in self.segs if n == "__TEXT_EXEC")
        self.txt_va, self.txt = txt_va, self.data[txt_fo:txt_fo + txt_sz]

    def func_end(self, va):
        i = bisect.bisect_right(self.starts, va)
        return self.starts[i] if i < len(self.starts) else va + 0x4000

    def func_of(self, va):
        """Function start containing `va`, or None."""
        i = bisect.bisect_right(self.starts, va) - 1
        if i < 0:
            return None
        st = self.starts[i]
        return st if st <= va < self.func_end(st) else None

    def read_str(self, va):
        for vm, fsz, fo, _ in self.segs:
            if vm <= va < vm + fsz:
                off = fo + (va - vm)
                end = self.data.find(b"\0", off)
                if end < 0 or end - off > 300:
                    return None
                b = self.data[off:end]
                if len(b) < 4 or len(b) > 160:
                    return None
                try:
                    s = b.decode("utf-8")
                except UnicodeDecodeError:
                    return None
                if any(ord(c) < 32 and c not in "\t\n" for c in s):
                    return None
                return s
        return None

    def fingerprint(self, fstart):
        """Ordered unique literals materialised by the function at `fstart`.

        Register state is a *value* map, not a page map: `adrp xN, page`
        installs a page and `add xD, xS, #imm` installs `val[xS] + imm` (and may
        write back to `xS`).  A page-only map left `xS` pointing at the page
        after a write-back `add xS, xS, #imm`, so later `[xS, #off]` uses were
        resolved to the wrong address -- measured at 648 mid-string false
        positives and 170 stale-base false positives on com.apple.kernel.

        Any other definition of a tracked register invalidates it (clobber
        invalidation), so a `[reg, #off]` after `mov x0, x21` / `ldr x0, [sp]`
        does not read a stale page.  Without it the pass kept the stale page
        and emitted a coincidental literal (measured: 454 mid-string false
        positives, e.g. `__DATA_CONST` reached through a reloaded x0).
        """
        end = self.func_end(fstart)
        n = min(end - fstart, 0x8000)
        code = self.txt[fstart - self.txt_va: fstart - self.txt_va + n]
        vals = {}          # register -> resolved address (page, or page+offset)
        out = []
        insns = list(disasm_all(self._md, code, fstart))
        for i, ins in enumerate(insns):
            if ins.mnemonic == "adrp":
                rd = ins.op_str.split(", ")[0] if ", " in ins.op_str else None
                try:
                    _, imm = ins.op_str.split(", ")
                    vals[rd] = int(imm.lstrip("#"), 0)
                except ValueError:
                    if rd is not None:
                        vals.pop(rd, None)
                    rd = None
                # adrp+ldr: string loaded through the page offset.  The base is
                # the adrp register; the destination is any register (the old
                # pattern `(%s), \[%s...` required dest == base, so it matched
                # only a nonsensical self-reload).
                if (rd is not None and i + 1 < len(insns)
                        and _scalar_load(insns[i + 1].mnemonic)):
                    nxt = insns[i + 1]
                    m = re.match(r"[wx]\d+, \[%s(?:, #(0x[0-9a-f]+))?\]"
                                 % re.escape(rd), nxt.op_str)
                    if m:
                        off = int(m.group(1), 16) if m.group(1) else 0
                        s = self.read_str(vals[rd] + off)
                        if s:
                            out.append(s)
                for r in _written_x(ins):
                    if r != rd:
                        vals.pop(r, None)
                continue
            if ins.mnemonic == "add" and len(ins.op_str.split(", ")) == 3:
                d, b, c = ins.op_str.split(", ")
                if b in vals and re.match(r"#0x[0-9a-f]+$", c):
                    vals[d] = vals[b] + int(c[1:], 16)
                    s = self.read_str(vals[d])
                    if s:
                        out.append(s)
                else:
                    vals.pop(d, None)
                for r in _written_x(ins):
                    if r != d:
                        vals.pop(r, None)
                continue
            if ins.mnemonic == "adr":
                d = ins.op_str.split(", ")[0] if ", " in ins.op_str else None
                try:
                    _, imm = ins.op_str.split(", ")
                    s = self.read_str(int(imm.lstrip("#"), 0))
                    if s:
                        out.append(s)
                except ValueError:
                    pass
                for r in _written_x(ins):
                    if r != d:
                        vals.pop(r, None)
                continue
            for r in _written_x(ins):
                vals.pop(r, None)
        seen = []
        for s in out:
            if s not in seen:
                seen.append(s)
        return seen


def addr_from_skeleton_diff(path):
    """B119 addresses named by /tmp/sk_kernel.txt (insert headers + B halves)."""
    addrs = set()
    side = "A"
    addr_re = re.compile(r"(0x[0-9a-f]{8,}):")
    hdr_re = re.compile(r"^### insert func@(0x[0-9a-f]+)")
    for line in open(path):
        m = hdr_re.match(line)
        if m:
            addrs.add(int(m.group(1), 16))
            side = "A"
            continue
        if line.startswith("###"):
            side = "A"
            continue
        if line.strip() == "~~~~":
            side = "B" if side == "A" else "A"
            continue
        if side != "B":
            continue
        m = addr_re.search(line)
        if m:
            addrs.add(int(m.group(1), 16))
    return addrs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kc", default=os.path.join(HERE, "kernel-24B119.decompressed"))
    ap.add_argument("--kfm", default=None,
                    help="kernel_func_match.py JSON; use its only_b addrs")
    ap.add_argument("--diff", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    ks = KernelStrings(args.kc)
    if args.kfm:
        addrs = {r["addr"] for r in json.load(open(args.kfm))["only_b"]}
    else:
        addrs = addr_from_skeleton_diff(args.diff or "/tmp/sk_kernel.txt")

    touched = {st for st in (ks.func_of(a) for a in addrs) if st is not None}
    rows = [{"addr": st, "size": ks.func_end(st) - st, "strings": ks.fingerprint(st)}
            for st in sorted(touched)]
    print("B119 changed functions fingerprinted: %d" % len(rows))
    print("functions with >=1 string: %d" % sum(1 for r in rows if r["strings"]))
    for r in rows:
        if not r["strings"]:
            continue
        print("\n0x%x  (%d B)" % (r["addr"], r["size"]))
        for s in r["strings"]:
            print("   | %s" % s)
    if args.json:
        json.dump(rows, open(args.json, "w"), indent=1)
        print("\n[written %s]" % args.json)


if __name__ == "__main__":
    main()
