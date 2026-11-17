"""ax.py - small arm64e kernelcache analysis helpers for 24A446.

Self-contained: builds its own VA->file map from the decompressed kernelcache
segments, so it does not depend on vamap/kext_callers quirks.
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import struct, json, os
import capstone

KERN = 0xfffffff007004000
HERE = os.path.dirname(os.path.abspath(__file__))
KC = os.path.join(HERE, "kernel-24A446.decompressed")
SYMS = os.path.join(HERE, "kernel-24A446.decompressed.symbols.json")

# (name, vmaddr, vmsize, fileoff, filesize) -- vm offset == file off in this build
SEGS = [
    ("__TEXT",           KERN + 0x0,       0x8000,   0x0,       0x8000),
    ("__PRELINK_TEXT",   KERN + 0x8000,    0xbb0000, 0x8000,    0xbb0000),
    ("__DATA_CONST",     KERN + 0xbb8000,  0x554000, 0xbb8000,  0x554000),
    ("__DATA_SPTM",      KERN + 0x110c000, 0x4c000,  0x110c000, 0x4c000),
    ("__TEXT_EXEC",      KERN + 0x1158000, 0x2934000,0x1158000, 0x2934000),
    ("__TEXT_BOOT_EXEC", KERN + 0x3a8c000, 0x8000,   0x3a8c000, 0x8000),
    ("__PRELINK_INFO",   KERN + 0x3a94000, 0x244000, 0x3a94000, 0x244000),
    ("__DATA",           KERN + 0x3cd8000, 0x2b8000, 0x3cd8000, 0x2b8000),
    ("__LINKEDIT",       KERN + 0x3f90000, 0xb8000,  0x3f90000, 0xb8000),
]

with open(KC, "rb") as _f:
    DATA = _f.read()

_md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
_md.detail = True

_sym = None


def syms():
    global _sym
    if _sym is None:
        with open(SYMS) as f:
            _sym = {int(k): v for k, v in json.load(f).items()}
    return _sym


_rev = None


def rev():
    global _rev
    if _rev is None:
        _rev = {}
        for a, n in syms().items():
            _rev.setdefault(n, []).append(a)
    return _rev


def fo(va):
    for _n, vm, vs, off, fs in SEGS:
        if vm <= va < vm + vs:
            return off + (va - vm)
    return None


def rd(va):
    o = fo(va)
    if o is None:
        return None
    return struct.unpack_from("<Q", DATA, o)[0]


def rd32(va):
    o = fo(va)
    if o is None:
        return None
    return struct.unpack_from("<I", DATA, o)[0]


def ptr(va):
    """Decode a chained-fixup pointer word at va (KERN + low32)."""
    w = rd(va)
    if w is None:
        return None
    return KERN + (w & 0xFFFFFFFF)


def segof(va):
    for n, vm, vs, off, fs in SEGS:
        if vm <= va < vm + vs:
            return n
    return None


def name(va):
    r = rev()
    return r.get(va, [None])[0]


def dis(va, n, label=None):
    o = fo(va)
    if o is None:
        return ["<%#x not mapped>" % va]
    out = [] if label is None else ["===== %s %#x" % (label, va)]
    for ins in disasm_all(_md, DATA[o:o + n * 4], va):
        out.append("  %#x  %-9s %s" % (ins.address, ins.mnemonic, ins.op_str))
    return out


def dop(va, n):
    """Disassemble string on one line."""
    o = fo(va)
    return " | ".join("%s %s" % (i.mnemonic, i.op_str)
                      for i in disasm_all(_md, DATA[o:o + n * 4], va))


def find_refs(target, lo=None, hi=None, maxn=40):
    """Find on-disk 8-byte slots that decode to `target`."""
    low = struct.pack("<I", (target - KERN) & 0xFFFFFFFF)
    out = []
    st = 0
    while True:
        i = DATA.find(low, st)
        if i < 0:
            break
        if i % 8 == 0:
            w = struct.unpack_from("<Q", DATA, i)[0]
            if KERN + (w & 0xFFFFFFFF) == target:
                for n, vm, vs, off, fs in SEGS:
                    if off <= i < off + fs:
                        va = vm + (i - off)
                        if (lo is None or va >= lo) and (hi is None or va < hi):
                            out.append(va)
                        break
        st = i + 1
        if len(out) >= maxn:
            break
    return out


def near_sym(va, sorted_items=None):
    items = sorted_items if sorted_items is not None else sorted(syms().items())
    import bisect
    ks = [a for a, _ in items]
    i = bisect.bisect_left(ks, va)
    best = None
    for j in (i - 1, i, i + 1):
        if 0 <= j < len(items):
            a, n = items[j]
            d = abs(a - va)
            if best is None or d < best[0]:
                best = (d, a, n)
    return best[1:] if best else None
