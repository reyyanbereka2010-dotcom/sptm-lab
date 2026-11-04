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
    _md.detail = False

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
        """Ordered unique literals materialised by the function at `fstart`."""
        end = self.func_end(fstart)
        n = min(end - fstart, 0x8000)
        code = self.txt[fstart - self.txt_va: fstart - self.txt_va + n]
        pages = {}
        out = []
        insns = list(self._md.disasm(code, fstart))
        for i, ins in enumerate(insns):
            if ins.mnemonic == "adrp":
                try:
                    rd, imm = ins.op_str.split(", ")
                except ValueError:
                    continue
                page = int(imm.lstrip("#"), 0)
                pages[rd] = page
                # adrp+ldr: pointer through a page offset
                if i + 1 < len(insns) and insns[i + 1].mnemonic in ("ldr", "ldrb", "ldrh"):
                    nxt = insns[i + 1]
                    m = re.match(r"(%s), \[%s(?:, #(0x[0-9a-f]+))?\]"
                                 % (re.escape(rd), re.escape(rd)), nxt.op_str)
                    if m:
                        off = int(m.group(2), 16) if m.group(2) else 0
                        s = self.read_str(page + off)
                        if s:
                            out.append(s)
            elif ins.mnemonic == "add" and len(ins.op_str.split(", ")) == 3:
                _, b, c = ins.op_str.split(", ")
                if b in pages and re.match(r"#0x[0-9a-f]+$", c):
                    s = self.read_str(pages[b] + int(c[1:], 16))
                    if s:
                        out.append(s)
            elif ins.mnemonic == "adr":
                try:
                    _, imm = ins.op_str.split(", ")
                    s = self.read_str(int(imm.lstrip("#"), 0))
                    if s:
                        out.append(s)
                except ValueError:
                    pass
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
