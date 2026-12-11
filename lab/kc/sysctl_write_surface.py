#!/usr/bin/env python3
"""sysctl_write_surface.py — enumerate writable sysctl_oid nodes from a fileset.

[INPUT]: depends on dart_kext_analyze.find_fileset_entries, funcstarts.uleb128,
         ioctl_audit.Img/fixup for the chained-fixup pointer decode (VA =
         0xfffffff007004000 + low32(fileoff)), and the 23E254 name chain
         (/private/var/.../namechain/names_chain.json) for handler names.
[OUTPUT]: per kernelcache, every struct sysctl_oid whose oid_kind carries
           CTLFLAG_WR, split into ANYBODY (uid-501-writable) and root-only,
           with dotted path, handler VA, and name; plus a per-handler opcode
           summary (length compares, copyin/copyout, register-indexed stores)
           for the ANYBODY set.
[POS]: this is the fresh, KDK-name-chain pass over the sysctl write surface
       that the device census (results/sysctl_write_census_2026-11-28.md)
       closed by name-list probing. It reads the oid_kind gate directly instead
       of probing, covers kext-registered nodes, and names every handler via
       the name chain so the generic vs custom handler split is visible.

Usage:
  sysctl_write_surface.py <kernelcache> [--names JSON] [--json OUT] [--all]
"""
import argparse
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "lab"))

import capstone  # noqa: E402
from dart_kext_analyze import find_fileset_entries, u32, u64  # noqa: E402
from funcstarts import uleb128  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

BASE = 0xFFFF_FFF0_0700_4000      # VA = BASE + fileoff  (empirically exact)

# struct sysctl_oid (arm64) — see bsd/sys/sysctl.h
O_PARENT, O_LINK, O_NUMBER, O_KIND, O_ARG1, O_ARG2, O_NAME, O_HANDLER = (
    0x00, 0x08, 0x10, 0x14, 0x18, 0x20, 0x28, 0x30)
O_FMT, O_DESCR, O_VERSION, O_REFCNT = 0x38, 0x40, 0x48, 0x4C
O_SIZE = 0x50

# sysctl.h flags
CTLFLAG_RD = 0x80000000
CTLFLAG_WR = 0x40000000
CTLFLAG_NOLOCK = 0x20000000
CTLFLAG_ANYBODY = 0x10000000
CTLFLAG_SECURE = 0x08000000
CTLFLAG_MASKED = 0x04000000
CTLFLAG_NOAUTO = 0x02000000
CTLFLAG_KERN = 0x01000000
CTLFLAG_LOCKED = 0x00800000
CTLTYPE = 0x0f
CTLTYPE_NODE = 1

LANGS = ("__DATA", "__DATA_CONST", "__DATA_SPTM", "__BOOTDATA",
         "__KLDDATA", "__LASTDATA_CONST", "__VECTORS")

COPY = ("_copyin", "_copyout", "_copyinstr", "_copyoutstr", "_bcopy",
        "_memcpy", "_memmove", "_uiomove")


def cstr(data, va, maxlen=200):
    off = va - BASE
    if off < 0 or off + 1 >= len(data):
        return None
    end = data.find(b"\0", off, off + maxlen)
    if end < 0:
        return None
    s = data[off:end]
    if not s or any(b < 0x20 or b > 0x7e for b in s):
        return None
    return s.decode("ascii")


def parse_image(data, koff, kvm):
    """(text_starts, data_sections) for one fileset entry."""
    if u32(data, koff) != 0xFEEDFACF:
        return None, []
    ncmds = u32(data, koff + 16)
    off = koff + 32
    text_base = None
    segs = []
    fs = None
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == 0x19:
            nm = data[off + 8:off + 24].rstrip(b"\0").decode("ascii", "replace")
            vm = u64(data, off + 24)
            fo = u64(data, off + 40)
            fsz = u64(data, off + 48)
            segs.append((nm, vm, fo, fsz))
            if nm == "__TEXT":
                text_base = vm
        elif cmd == 0x26:
            fs = (u32(data, off + 8), u32(data, off + 12))
        off += size
    starts = []
    if fs and text_base is not None:
        dataoff, datasize = fs
        cur, p, end = 0, dataoff, dataoff + datasize
        while p < end:
            d, p = uleb128(data, p)
            if d == 0:
                break
            cur += d
            starts.append(text_base + cur)
    data_sects = [(nm, vm, fo, fo + fsz) for nm, vm, fo, fsz in segs
                  if nm in LANGS and fsz > 0]
    return starts, data_sects


def fixup(w):
    return BASE + (w & 0xFFFFFFFF)


FLAG_NAMES = (
    (CTLFLAG_RD, "RD"), (CTLFLAG_WR, "WR"), (CTLFLAG_NOLOCK, "NOLOCK"),
    (CTLFLAG_ANYBODY, "ANYBODY"), (CTLFLAG_SECURE, "SECURE"),
    (CTLFLAG_MASKED, "MASKED"), (CTLFLAG_NOAUTO, "NOAUTO"),
    (CTLFLAG_KERN, "KERN"), (CTLFLAG_LOCKED, "LOCKED"),
    (0x00400000, "OID2"), (0x00200000, "PERMANENT"),
    (0x00100000, "EXPERIMENT"), (0x00080000, "LEGACY_EXPERIMENT"),
    (0x00040000, "OID_AUTO"))


def decode_flags(kind):
    return "|".join(n for bit, n in FLAG_NAMES if kind & bit)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("--names", default=os.path.join(
        "/private/var/folders/pk/svbtr4r914q3cry634c3p_v80000gn/T/opencode",
        "namechain", "names_chain.json"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--all", action="store_true",
                    help="dump every WR node, not just ANYBODY")
    ap.add_argument("--handlers", action="store_true",
                    help="per-handler opcode audit for the WR|ANYBODY set")
    args = ap.parse_args(argv)

    data = open(args.kernel, "rb").read()
    names = {}
    if os.path.exists(args.names):
        names = {int(k, 0) if k.startswith("0x") else int(k): v
                 for k, v in json.load(open(args.names)).items()}

    entries = find_fileset_entries(data)
    starts = set()
    oids = {}
    for koff, kvm, kn in entries:
        st, ds = parse_image(data, koff, kvm)
        if st:
            starts.update(st)
        for nm, vm, fo, fe in ds:
            blob = data[fo:fe]
            for o in range(0, len(blob) - O_SIZE, 8):
                num = struct.unpack_from("<i", blob, o + O_NUMBER)[0]
                # num == -1 (OID_AUTO, the common case) and INT_MIN (mutable
                # anchor) are real static nodes; everything else must look like
                # a conventional oid number.
                if not (num == -1 or num == -(1 << 31) or 0 <= num <= 0x8000):
                    continue
                kind = struct.unpack_from("<I", blob, o + O_KIND)[0]
                ctltype = kind & CTLTYPE
                if ctltype not in (1, 2, 3, 4, 5):
                    continue
                if not (kind & (0x00200000 | 0x00400000 | CTLFLAG_RD | CTLFLAG_WR)):
                    continue
                name_va = fixup(struct.unpack_from("<Q", blob, o + O_NAME)[0])
                nmv = cstr(data, name_va)
                if not nmv:
                    continue
                hw = struct.unpack_from("<Q", blob, o + O_HANDLER)[0]
                h_va = fixup(hw) if hw else None
                if h_va is not None and h_va not in starts:
                    continue
                # oid_version (0x48) is SYSCTL_OID_VERSION==1 for every OID2
                # node; requiring it kills data that merely looks oid-shaped.
                # (oid_fmt at 0x38 is NOT required non-empty: OPAQUE nodes carry
                # an empty format string, cstr() reports that as None.)
                version = struct.unpack_from("<i", blob, o + O_VERSION)[0]
                if version != 1:
                    continue
                arg1 = fixup(struct.unpack_from("<Q", blob, o + O_ARG1)[0]) \
                    if struct.unpack_from("<Q", blob, o + O_ARG1)[0] else None
                parent = fixup(struct.unpack_from("<Q", blob, o + O_PARENT)[0]) \
                    if struct.unpack_from("<Q", blob, o + O_PARENT)[0] else None
                tva = vm + o
                oids[tva] = dict(va=tva, kext=kn, sect=nm, name=nmv,
                                 number=num, kind=kind, ctltype=ctltype,
                                 handler=h_va, arg1=arg1, parent=parent)

    # child-list -> node that owns it (a NODE whose oid_arg1 is that list)
    listhead_node = {}
    for v in oids.values():
        if v["ctltype"] == CTLTYPE_NODE and v["arg1"]:
            listhead_node.setdefault(v["arg1"], v["va"])

    def path_of(v, depth=0):
        parts = [v["name"]]
        cur = v
        seen = set()
        while cur["parent"] in listhead_node and depth < 24:
            pid = listhead_node[cur["parent"]]
            if pid in seen:
                break
            seen.add(pid)
            cur = oids[pid]
            parts.append(cur["name"])
            depth += 1
        return ".".join(reversed(parts))

    wr = [v for v in oids.values() if v["kind"] & CTLFLAG_WR]
    anyb = [v for v in wr if v["kind"] & CTLFLAG_ANYBODY]
    sec = [v for v in wr if v["kind"] & CTLFLAG_SECURE]
    print("fileset entries      : %d" % len(entries))
    print("function starts (all): %d" % len(starts))
    print("sysctl_oid structs   : %d" % len(oids))
    print("  WR nodes           : %d" % len(wr))
    print("  WR|ANYBODY         : %d   (uid-501 writable candidates)" % len(anyb))
    print("  WR|SECURE          : %d   (need securelevel<=0)" % len(sec))

    def nname(h):
        return names.get(h, "") if h else ""

    rows = []
    for v in sorted(anyb, key=lambda x: path_of(x)):
        rows.append(dict(va=hex(v["va"]), kext=v["kext"], path=path_of(v),
                         ctltype=v["ctltype"], kind=hex(v["kind"]),
                         flags=decode_flags(v["kind"]),
                         handler=hex(v["handler"]) if v["handler"] else None,
                         handler_name=nname(v["handler"])))
    print("\n== WR|ANYBODY leaves ==")
    for r in rows:
        print("  %-34s type=%d %-22s %s"
              % (r["path"], r["ctltype"], r["handler_name"] or "-", r["handler"]))

    if args.all:
        print("\n== all WR nodes ==")
        for v in sorted(wr, key=lambda x: path_of(x)):
            print("  %-40s kind=%#010x h=%s %s"
                  % (path_of(v), v["kind"], nname(v["handler"]) or "-",
                     hex(v["handler"]) if v["handler"] else "NULL"))

    if args.handlers:
        # function starts for the whole fileset (already collected) -> VA->end
        srt = sorted(starts)
        import bisect
        def end_of(va):
            i = bisect.bisect_right(srt, va)
            return srt[i] if i < len(srt) else va + 0x400
        dup = collections.defaultdict(list)
        for v in anyb:
            if v["handler"]:
                dup[v["handler"]].append(path_of(v))
        print("\n== handler audit (WR|ANYBODY, %d unique) ==" % len(dup))
        for h in sorted(dup):
            off = h - BASE
            body = data[off:end_of(h) - BASE]
            print("\n%s  %s" % (hex(h), nname(h) or "(unnamed)"))
            print("   paths[%d]: %s" % (len(dup[h]), ", ".join(sorted(dup[h])[:6])))
            insns = list(MD.disasm(body, h))
            n_copy = 0
            idx_stores = []
            cmp_imm = []
            callees = collections.Counter()
            for ins in insns:
                m = ins.mnemonic
                if m in ("bl", "b") and ins.operands and \
                        ins.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                    t = ins.operands[0].imm & ((1 << 64) - 1)
                    callees[nname(t) or hex(t)] += 1
                if m in ("cmp", "subs", "cmpn") and len(ins.operands) == 2 and \
                        ins.operands[1].type == capstone.arm64.ARM64_OP_IMM:
                    cmp_imm.append((hex(ins.address), ins.op_str))
                if m in ("str", "strb", "strh", "stur", "stp", "stnp"):
                    for op in ins.operands:
                        if op.type == capstone.arm64.ARM64_OP_MEM and op.mem.index:
                            idx_stores.append((hex(ins.address), ins.op_str))
            print("   insns=%d  indexed_stores=%d  cmp_imm=%d"
                  % (len(insns), len(idx_stores), len(cmp_imm)))
            interesting = {k: c for k, c in callees.items()
                           if any(s in k for s in COPY) or "sysctl_io" in k
                           or "sysctl_handle" in k or "memcpy" in k
                           or "memmove" in k or "copy" in k.lower()}
            if interesting:
                print("   calls: %s" % ", ".join("%s x%d" % (k, c)
                                                  for k, c in sorted(interesting.items())))
            if idx_stores:
                print("   indexed stores: %s" % idx_stores[:8])
            if cmp_imm:
                print("   cmp-imm: %s" % [c[1] for c in cmp_imm[:8]])

    # per-handler opcode summary for the ANYBODY set
    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump(dict(anybody=rows,
                       all_wr=[dict(path=path_of(v), kind=hex(v["kind"]),
                                    handler=hex(v["handler"]) if v["handler"] else None,
                                    handler_name=nname(v["handler"]))
                               for v in sorted(wr, key=lambda x: path_of(x))]),
                  open(args.json, "w"), indent=1)
        print("\n[wrote %s]" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
