#!/usr/bin/env python3
"""Decode a kext's IOExternalMethodDispatch table (selector -> handler).

Why this matters for primitive hunting: a patched function being *near* app
code is not reachability. What decides it is the user client's dispatch table —
the array that maps `IOConnectCallMethod(selector)` onto a handler. If a patched
function is reachable from a handler in that table, an app can drive it; if it
is only reachable from kernel-internal callers, it cannot.

Two entry layouts exist. `IOExternalMethodDispatch` is 24 bytes:
    { fn*(8), scalarIn(4), structIn(4), scalarOut(4), structOut(4) }
(The old 32-byte figure here was wrong. 8 + 4*4 = 24 with 8-byte alignment and
no tail padding, so an array of them has stride 0x18. Decoding at 0x20 desyncs
on the second entry and reports zero tables; IOGPUDeviceUserClient's 112-entry
table at 0xfffffff007ff8ca0 is only visible at 0x18.)
`IOExternalMethodDispatch2022` is 40 bytes, adding the async flag and an
entitlement string pointer:
    { fn*(8), scalarIn(4), structIn(4), scalarOut(4), structOut(4),
      allowAsync(4), pad(4), checkEntitlement(char*)(8) }

Pointers are dyld chained fixups: target = base + (word & 0xFFFFFFFF).

Usage:
  method_table.py <kernel.decompressed> <kext> [--style 2022|classic|both]
"""
import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from arm64_sweep import disasm_all                        # noqa: E402
from kext_callers import kext_regions                     # noqa: E402
from kext_func_diff import get_section, kext_sections     # noqa: E402
from kext_names import KextNameError, resolve_kext_name   # noqa: E402

DEFAULT_BASE = 0xFFFF_FFF0_0700_4000


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def cstr(data, fo, limit=256):
    end = data.find(b"\x00", fo, fo + limit)
    if end < 0:
        return None
    s = data[fo:end]
    return s.decode("utf-8", "replace") if s else None


def build_refset(data, regions, sections, tlo, thi, kext):
    """VAs that something actually points at.

    A real IOExternalMethodDispatch table is referenced by the class's dispatch
    method (adrp+add) or by a pointer in data. Without this check the scanner
    reports false positives: seven consecutive 40-byte entries whose first word
    happens to decode into __text with plausible sizes is enough to look like a
    table, and `0x8077800` was exactly that — nothing in the image references it,
    which is why the selector shapes taken from it produced only bad-argument
    errors. Requiring a reference is the difference between a table and a
    coincidence.
    """
    import capstone as _cs
    md = _cs.Cs(_cs.CS_ARCH_ARM64, _cs.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    refs = set()
    insns = list(disasm_all(md, get_section(data, sections, "__TEXT_EXEC", "__text")[1]
                           or get_section(data, sections, "__TEXT", "__text")[1],
                           get_section(data, sections, "__TEXT_EXEC", "__text")[0]
                           or get_section(data, sections, "__TEXT", "__text")[0]))
    for i, ins in enumerate(insns):
        if ins.mnemonic != "adrp":
            continue
        try:
            page = ins.operands[1].imm
            dst = ins.reg_name(ins.operands[0].reg)
        except Exception:
            continue
        for j in range(i + 1, min(i + 7, len(insns))):
            nxt = insns[j]
            if nxt.mnemonic in ("adrp", "b", "bl", "ret", "br", "blr"):
                break
            if nxt.mnemonic != "add" or len(nxt.operands) != 3:
                continue
            try:
                if nxt.reg_name(nxt.operands[1].reg) == dst:
                    refs.add(page + nxt.operands[2].imm)
            except Exception:
                pass
    # chained-fixup pointers living in this kext's data sections.
    # NOTE: do NOT filter these to the text range. A dispatch table lives in
    # __const, so a pointer *to* it is a pointer to a data address outside
    # [tlo, thi). Filtering by text range here made the reference set reject the
    # JPEG client's known-good table at 0x7e2f7f8 and report zero tables —
    # which is how this bug was found.
    import numpy as np
    mask = np.uint64(0xFFFFFFFF)
    IMG_LO, IMG_HI = 0xFFFF_FFF0_0000_0000, 0xFFFF_FFF1_0000_0000
    for f0, f1, rva, kn, sn in regions:
        if kn != kext or sn.endswith("__text") or f1 - f0 < 8:
            continue
        w = np.frombuffer(data, dtype="<u8", offset=f0, count=(f1 - f0) // 8)
        for v in ((w & mask).astype(np.uint64) + np.uint64(DEFAULT_BASE)).tolist():
            if IMG_LO <= v < IMG_HI:
                refs.add(v)
    return refs


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("kext")
    ap.add_argument("--style", default="both", choices=("2022", "classic", "both"))
    ap.add_argument("--base", type=lambda x: int(x, 0), default=DEFAULT_BASE)
    ap.add_argument("--min-entries", type=int, default=3)
    ap.add_argument("--require-ref", action="store_true",
                    help="reject candidates nothing references. UNSOUND on this "
                         "kernel: cross-kext pointers are chained-import bind "
                         "entries that are ZERO on disk, so a real table can have "
                         "no visible reference (the JPEG client's known-good "
                         "table at 0x7e2f7f8 has none). Off by default.")
    args = ap.parse_args(argv)
    if kcimage is not None:
        kcimage.guard(args.kernel)

    data = open(args.kernel, "rb").read()
    regions = kext_regions(data)
    known = {kn for _f0, _f1, _va, kn, _sn in regions}
    try:
        kext = resolve_kext_name(args.kext, known)
    except KextNameError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    # Always resolve through kext_sections too (same rules); ignore count/name
    # shape differences between the lab/ and lab/kc/ copies.
    _resolved, sections, _r = kext_sections(data, kext)
    taddr, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        taddr, text = get_section(data, sections, "__TEXT", "__text")
    tlo, thi = taddr, taddr + len(text)

    def fo_of(va):
        for f0, f1, v, _k, _s in regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    def dec(fo):
        return args.base + (u64(data, fo) & 0xFFFFFFFF)

    print(f"kernel : {args.kernel}")
    print(f"kext   : {kext}   __text {tlo:#x}..{thi:#x}")
    if args.kext != kext:
        print(f"resolved from short name: {args.kext!r}")

    # Always build the refset for labeling. Filtering on it remains opt-in:
    # --require-ref is unsound when cross-kext binds are zero on disk.
    refset = build_refset(data, regions, sections, tlo, thi, kext)
    print(f"refset : {len(refset)} referenced VAs (adrp+add and data pointers)")

    styles = [("2022", 40)] if args.style == "2022" else \
             [("classic", 24)] if args.style == "classic" else \
             [("2022", 40), ("classic", 24)]

    found = 0
    shape_only = 0
    for style, ent in styles:
        for f0, f1, va, kn, sn in regions:
            if kn != kext or sn.endswith("__text") or f1 - f0 < ent * 2:
                continue
            off = f0
            while off + ent * args.min_entries <= f1:
                ok = 0
                while off + ent * (ok + 1) <= f1:
                    fn = dec(off + ent * ok)
                    if not (tlo <= fn < thi):
                        break
                    si = u32(data, off + ent * ok + 8)
                    si_sz = u32(data, off + ent * ok + 12)
                    so = u32(data, off + ent * ok + 16)
                    so_sz = u32(data, off + ent * ok + 20)
                    if si > 0x40 or si_sz > 0x4000 or so > 0x40 or so_sz > 0x4000:
                        break
                    ok += 1
                tva = va + (off - f0)
                referenced = tva in refset
                if ok >= args.min_entries and (not args.require_ref or referenced):
                    found += 1
                    if referenced:
                        tag = "[referenced]"
                    else:
                        tag = "[SHAPE-ONLY: no in-image pointer/adrp+add to this VA]"
                        shape_only += 1
                    print(f"\ntable ({style}) @ {tva:#x}  in {sn}"
                          f"  entries={ok}  {tag}")
                    for k in range(ok):
                        e = off + ent * k
                        fn = dec(e)
                        si, si_sz = u32(data, e + 8), u32(data, e + 12)
                        so, so_sz = u32(data, e + 16), u32(data, e + 20)
                        extra = ""
                        if style == "2022":
                            aflag = u32(data, e + 24)
                            ep = dec(e + 32) if e + 40 <= f1 else 0
                            efo = fo_of(ep) if ep else None
                            es = cstr(data, efo) if efo else None
                            extra = f" async={aflag}" + (f' ent="{es}"' if es else "")
                        print(f"  sel {k:3d}  fn {fn:#x}  "
                              f"scalarIn={si} structIn={si_sz} "
                              f"scalarOut={so} structOut={so_sz}{extra}")
                    off += ent * ok
                else:
                    off += 8
    print(f"\ntables found: {found}  (shape-only: {shape_only})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
