#!/usr/bin/env python3
"""T-CENSUS-SELMAP: enumerate `getTargetAndMethodForIndex`-style selector maps.

The app-openable census (`kctriage.py`) and even the arbitrary-stride scanner
(`dispatch_any_stride.py`) enumerate *data* runs that look like
IOExternalMethodDispatch tables (handler pointer at entry `+0x00`, stride
`0x18`/`0x28`).  That misses the C++ selector-map family used by
`IOSurfaceAcceleratorClient`, `IOGPUDeviceUserClient`, `IOSurfaceRootUserClient`,
… : the handler pointer sits at entry **`+0x08`** (entry `+0x00` is zero, so a
`+0x00` scan sees "padding" and never starts a run), and strides are `0x18` and
`0x30`.  One member (FairPlay) additionally uses a stride-8 pointer array into a
`0x30`-stride struct pool.

Two modes:

  * `--dispatchers` (complete for the named family): disassemble every symbol
    named `getTargetAndMethodForIndex` / `getTargetAndTrapForIndex` to its
    function end, recover `(base, stride)` for each `add xRet, xBase, xScaled`
    by symbolic evaluation of the selector `w2` (`sym_index_scales`), find the
    handler-field offset by validation, cross-check the count against the
    selector bound (`cmp w2,#N` + branch), and resolve the pointer-array variant
    (`validate_indirect`).

  * idiom mode (default, name-free sweep): scan every kext `__text` for an
    `index*stride` multiply with index `w2` (`umull`/`mul`/`smull`/`umaddl`/
    `smaddl`), walk back for `stride` (from `mov wS,#imm`) / `count` (from
    `cmp w2,#<count-1>`) / `base` (from `adrp`+`add`), then validate.  Low recall
    (it cannot see a base placed after the multiply, an index copied off `w2`, a
    bitmap filter, or a table loaded after an early `ret`) — reported to show the
    gap, not as the enumeration.

Validation decodes chained-fixup words (`target = BASE + (word & 0xFFFFFFFF)`;
this image's single LC_DYLD_CHAINED_FIXUPS blob has imports_count=0, so every GOT
word is a rebase) at candidate handler offsets and keeps the offset that yields a
kext `__text` function for the whole run.

Output: JSON inventory + per-kext summary, and the maps that are NOT in the
`0x18`/`0x28` census (`kctriage_all_24A446_0x18_validated.json`).

Usage:
  selmap_census.py <kernel.decompressed> [--dispatchers] [--json OUT]
                   [--census PATH]
"""
import argparse
import bisect
import capstone
import ctypes
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions                       # noqa: E402

BASE = 0xFFFF_FFF0_0700_4000
M = 0xFFFFFFFFFFFFFFFF
# candidate field offsets inside an entry (handler can be anywhere in the entry)
FIELD_OFFS = (0x00, 0x08, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38)


def _demangler():
    """Best-effort Itanium demangler via libc++abi; None if unavailable."""
    for path in ("/usr/lib/libc++abi.dylib", "libc++abi.dylib"):
        try:
            lib = ctypes.CDLL(path)
            if hasattr(lib, "__cxa_demangle"):
                return lib
        except OSError:
            continue
    return None


_LIBABI = _demangler()


def demangle(mangled):
    """Return a human C++ name for an Itanium-mangled symbol, else the input."""
    if not _LIBABI or not mangled:
        return mangled
    fn = _LIBABI.__cxa_demangle
    fn.restype = ctypes.c_void_p
    fn.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.POINTER(ctypes.c_int)]
    st = ctypes.c_int(0)
    p = fn(mangled.encode(), None, None, ctypes.byref(st))
    if st.value != 0 or not p:
        return mangled
    try:
        return ctypes.string_at(p).decode("utf-8", "replace")
    finally:
        ctypes.CDLL(None).free(ctypes.c_void_p(p))


def imm_of(ins, n=1):
    """Immediate of operand n, masked to 64 bits (capstone sign-extends some)."""
    op = ins.operands[n]
    if op.type == capstone.arm64.ARM64_OP_IMM:
        return op.imm & M
    return None


def reg_of(ins, n):
    op = ins.operands[n]
    if op.type == capstone.arm64.ARM64_OP_REG:
        return ins.reg_name(op.reg)
    return None


MULT = {"umull", "mul", "smull", "umaddl", "smaddl"}


def decode_idiom(win, hit_idx):
    """From a window of instructions ending at `hit_idx` (the index*stride
    multiply), recover (count, stride, table_base).  Returns None if the idiom
    is incomplete."""
    umull = win[hit_idx]
    if umull.mnemonic not in MULT or len(umull.operands) < 3:
        return None
    stride_reg = reg_of(umull, 2)
    if reg_of(umull, 1) != "w2" or stride_reg is None:
        return None

    stride = None
    base = None
    count = None
    for j in range(hit_idx - 1, max(-1, hit_idx - 26), -1):
        ins = win[j]
        m = ins.mnemonic
        if stride is None and m in ("mov", "movz") and len(ins.operands) == 2 \
                and reg_of(ins, 0) == stride_reg:
            v = imm_of(ins, 1)
            if v is not None:
                stride = v
        elif base is None and m == "add" and len(ins.operands) == 3 \
                and reg_of(ins, 0) == reg_of(ins, 1):
            v = imm_of(ins, 2)
            if v is not None:
                br = reg_of(ins, 0)
                # find the adrp that wrote this register (absolute base only;
                # a register-fed base is a runtime/object table, not a map)
                for k in range(j - 1, max(-1, j - 6), -1):
                    if win[k].mnemonic == "adrp" and reg_of(win[k], 0) == br:
                        pv = imm_of(win[k], 1)
                        if pv is not None:
                            base = pv + v
                        break
        elif count is None and m == "cmp" and len(ins.operands) == 2 \
                and reg_of(ins, 0) == "w2":
            v = imm_of(ins, 1)
            if v is not None:
                count = v + 1
        if stride is not None and base is not None and count is not None:
            break

    if stride is None or base is None or count is None:
        return None
    if not (1 < count <= 4096) or not (0 < stride <= 0x200):
        return None
    return count, stride, base


def image_v2f(d):
    """Full-image VA -> file offset map from the top-level Mach-O segments.

    Table bases live in the top-level __DATA_CONST, not inside a kext's own
    sections, so kext_regions() is not enough to read them.
    """
    ncmds = struct.unpack_from("<I", d, 16)[0]
    off = 32
    segs = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == 0x19:
            va, vs, fo, fs = struct.unpack_from("<QQQQ", d, off + 24)
            segs.append((va, vs, fo, fs))
        off += size

    def v2f(va):
        for va0, vs, fo, fs in segs:
            if fs > 0 and va0 <= va < va0 + fs:
                return fo + (va - va0)
        return None
    return v2f


SEL_STRIDES = (0x08, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x50)
SEL_HANDLER_OFFS = (0x00, 0x08, 0x10)


def _norm(ins, n):
    if n >= len(ins.operands):
        return None
    r = reg_of(ins, n)
    if r is None:
        return None
    return "x" + r[1:] if r.startswith("w") else r


LOADS = ("ldr", "ldrb", "ldrh", "ldrsb", "ldrsh", "ldrsw", "ldur", "ldurb",
         "ldurh", "ldp", "ldpsw")


def sym_index_scales(insns):
    """Symbolic evaluation of a `getTargetAnd*ForIndex` body.

    Tracks each register as a linear form `(coef, const)` in the selector
    `w2` (seeded `w2 -> (1,0)`), constructs table base VAs from `adrp`+`add`,
    and returns `{base_va: {stride, ...}}` for every `add xRet, xBase, xScaled`
    where `xScaled` is `index * stride`.

    This reads the *actual* stride out of the code (e.g. IOSurfaceRoot's
    `add x9,x9,x9,lsl#1 ; lsl x9,#3` = `0x18`), so no brute-force stride list
    and no mid-entry false matches."""
    forms = {"x2": (1, 0)}
    pending = {}
    bases = {}
    out = {}

    def put(r, f):
        if r is not None:
            forms[r] = f

    for ins in insns:
        m = ins.mnemonic
        ops = ins.operands
        d = _norm(ins, 0)
        if m == "adrp":
            v = imm_of(ins, 1)
            if d is not None:
                pending[d] = v
                bases.pop(d, None)
                forms[d] = None
            continue
        if m in LOADS:
            put(d, None)
            continue
        if m == "mov" and len(ops) == 2:
            if imm_of(ins, 1) is not None:
                put(d, (0, imm_of(ins, 1)))
            else:
                put(d, forms.get(_norm(ins, 1)))
            continue
        if m in ("movz", "movk") and len(ops) == 2:
            put(d, (0, imm_of(ins, 1) or 0))
            continue
        if m in ("sub", "subs") and len(ops) == 3 and imm_of(ins, 2) is not None:
            f = forms.get(_norm(ins, 1))
            put(d, (f[0], f[1] - imm_of(ins, 2)) if f else None)
            continue
        if m in ("lsl", "asr", "lsr") and len(ops) == 3 and imm_of(ins, 2) is not None:
            f = forms.get(_norm(ins, 1))
            sh = imm_of(ins, 2)
            put(d, ((f[0] << sh), (f[1] << sh)) if f and m == "lsl" else None)
            continue
        if m in ("ubfiz", "sbfiz") and len(ops) >= 3 and imm_of(ins, 2) is not None:
            f = forms.get(_norm(ins, 1))
            sh = imm_of(ins, 2)
            put(d, ((f[0] << sh), (f[1] << sh)) if f else None)
            continue
        if m in ("umull", "smull", "mul") and len(ops) == 3:
            f1, f2 = forms.get(_norm(ins, 1)), forms.get(_norm(ins, 2))
            if f1 and f2:
                if f1[0] == 0 and f1[1]:
                    put(d, (f2[0] * f1[1], f2[1] * f1[1]))
                elif f2[0] == 0 and f2[1]:
                    put(d, (f1[0] * f2[1], f1[1] * f2[1]))
                else:
                    put(d, None)
            else:
                put(d, None)
            continue
        if m in ("add", "adds") and len(ops) >= 3:
            o1, o2 = _norm(ins, 1), _norm(ins, 2)
            sh = 0
            op2 = ops[2]
            if op2.type == capstone.arm64.ARM64_OP_REG \
                    and getattr(op2, "shift", None) is not None \
                    and op2.shift.type != 0:
                sh = op2.shift.value
            if o1 == d and imm_of(ins, 2) is not None:
                if d in pending:
                    bases[d] = (pending[d] + imm_of(ins, 2)) & M
                put(d, None)
                continue
            if o1 in bases:
                fi = forms.get(o2)
                if fi and fi[0] > 0:
                    out.setdefault(bases[o1], set()).add(fi[0] << sh)
                put(d, None)
                continue
            if o2 in bases:
                fi = forms.get(o1)
                if fi and fi[0] > 0:
                    out.setdefault(bases[o2], set()).add(fi[0] << sh)
                put(d, None)
                continue
            f1, f2 = forms.get(o1), forms.get(o2)
            if f1 and f2:
                put(d, (f1[0] + (f2[0] << sh), f1[1] + (f2[1] << sh)))
            else:
                put(d, None)
            continue
        # catch-all: anything else that writes operand0 invalidates the form
        if d is not None and m not in ("str", "stp", "stur", "strb", "strh",
                                       "cmp", "tst", "csel", "cset", "bti",
                                       "b", "bl", "ret", "retab", "cbnz", "cbz",
                                       "b.hi", "b.lo", "b.ne", "b.eq", "tbz",
                                       "tbnz", "pacibsp", "nop"):
            forms[d] = None
    return out


def validate_table(d, v2f, kext_at, base, stride):
    """Return (handler_off, handlers) for the offset that validates all
    entries, or (None, None)."""
    for ho in SEL_HANDLER_OFFS:
        fns = []
        i = 0
        while i <= 256:
            ea = base + i * stride + ho
            efo = v2f(ea)
            if efo is None or efo + 8 > len(d):
                break
            w = struct.unpack_from("<Q", d, efo)[0]
            tgt = BASE + (w & 0xFFFFFFFF)
            if w == 0 or kext_at(tgt) is None:
                break
            fns.append(tgt)
            i += 1
        if len(fns) >= 2:
            return ho, fns
    return None, None


def validate_indirect(d, v2f, kext_at, base, stride, max_slots=512):
    """FairPlay variant: `base`/`stride` is a table of 8-byte pointers into a
    *struct pool* (the dispatch structs themselves), not inline structs.  Read
    every non-null entry (up to `max_slots`), infer the pool stride as the gcd
    of the referenced addresses' gaps, validate the pool, and return
    (pool_base, pool_stride, handler_off, handlers, ptr_slots)."""
    import math
    addrs = []
    slots = 0
    i = 0
    while i <= max_slots:
        ea = base + i * stride
        efo = v2f(ea)
        if efo is None or efo + 8 > len(d):
            break
        slots += 1
        w = struct.unpack_from("<Q", d, efo)[0]
        if w:
            a = BASE + (w & 0xFFFFFFFF)
            if v2f(a) is not None and kext_at(a) is None:
                addrs.append(a)
        i += 1
    addrs = sorted(set(addrs))
    if len(addrs) < 2:
        return None
    g = 0
    for a, b in zip(addrs, addrs[1:]):
        g = math.gcd(g, b - a)
    if g <= 0 or g > 0x400:
        return None
    pool = addrs[0]
    ho, fns = validate_table(d, v2f, kext_at, pool, g)
    if ho is None:
        return None
    return pool, g, ho, fns, slots


def dispatcher_bound(insns):
    """Recover the selector-count bound `N` (valid selectors `0..N-1`) from a
    getTargetAnd*ForIndex body.  Idioms:
        cmp  w2, #<N-1>      ; b.hi/.ls   -> N = imm+1   (b.lo/.hs -> N = imm)
        cmp  w2, #<N>        ; csel ...lo  -> N = imm
        sub  wX, w2, #1 ; cmp wX, #<N-1> ; b.hi -> N = imm+1
    Returns the bound or None."""
    for j, ins in enumerate(insns):
        v = None
        if ins.mnemonic == "cmp" and len(ins.operands) == 2 \
                and reg_of(ins, 0) == "w2":
            v = imm_of(ins, 1)
        elif ins.mnemonic == "sub" and len(ins.operands) == 3 \
                and reg_of(ins, 1) == "w2" and imm_of(ins, 2) == 1:
            dst = reg_of(ins, 0)
            for k in range(j + 1, min(len(insns), j + 4)):
                if insns[k].mnemonic == "cmp" and reg_of(insns[k], 0) == dst:
                    v = imm_of(insns[k], 1)
                    break
        if v is None:
            continue
        nxt = insns[j + 1] if j + 1 < len(insns) else None
        m = nxt.mnemonic if nxt else ""
        if m in ("b.ls", "b.hi"):
            return v + 1
        if m in ("b.lo", "b.hs"):
            return v
        if m == "csel" and ("lo" in nxt.op_str or "ls" in nxt.op_str):
            return v
        return v + 1
    return None


def decode_dispatchers(d, syms, md, v2f, kext_at):
    """Dispatcher-driven: for every symbol named `getTargetAndMethodForIndex` /
    `getTargetAndTrapForIndex`, recover `(base, stride)` pairs from the body's
    own arithmetic (`sym_index_scales`), validate the handler field offset, and
    cross-check the entry count against the selector bound when one is present.
    No index-idiom recall limit and no brute-force stride list."""
    import re
    pat = re.compile(r"getTargetAnd(Method|Trap)ForIndex")
    sym_addrs = sorted(syms)
    out = []
    for va, name in sorted(syms.items()):
        if not pat.search(name):
            continue
        nxt = sym_addrs[bisect.bisect_right(sym_addrs, va)] \
            if bisect.bisect_right(sym_addrs, va) < len(sym_addrs) else va + 0x400
        # scan the whole body (do NOT stop at the first `ret`: these dispatchers
        # have an early-return path before the table-loading code)
        end = min(nxt, va + 0x400)
        insns = list(md.disasm(d[va - BASE: end - BASE], va))
        bound = dispatcher_bound(insns)
        scales = sym_index_scales(insns)
        for base, strides in sorted(scales.items()):
            if v2f(base) is None:
                continue
            picked = []
            for stride in sorted(strides):
                if not (0 < stride <= 0x400):
                    continue
                ho, fns = validate_table(d, v2f, kext_at, base, stride)
                if ho is not None:
                    if bound is not None and len(fns) > bound:
                        fns = fns[:bound]
                    picked.append({"idva": va, "count": len(fns), "stride": stride,
                                   "base": base, "handler_off": ho, "handlers": fns,
                                   "bound": bound, "dispatcher": name,
                                   "indirect": False,
                                   "kind": ("getTargetAndMethodForIndex"
                                            if "getTargetAndMethodForIndex" in name
                                            else "getTargetAndTrapForIndex")})
                    continue
                # two-level variant: pointer array -> struct pool
                r = validate_indirect(d, v2f, kext_at, base, stride,
                                      max_slots=(bound - 1) if bound else 512)
                if r is None:
                    continue
                pool, ps, pho, pfns, slots = r
                picked.append({"idva": va, "count": len(pfns), "stride": ps,
                               "base": pool, "handler_off": pho, "handlers": pfns,
                               "bound": bound, "dispatcher": name, "indirect": True,
                               "ptr_array": base, "ptr_slots": slots,
                               "kind": ("getTargetAndMethodForIndex"
                                        if "getTargetAndMethodForIndex" in name
                                        else "getTargetAndTrapForIndex")})
            if not picked:
                continue
            # bound disambiguates if the symbolic stride yields several runs
            if bound is not None:
                exact = [c for c in picked if c["count"] == bound]
                if exact:
                    picked = exact
            for c in picked:
                hk = {}
                for h in c["handlers"]:
                    k = kext_at(h)
                    hk[k] = hk.get(k, 0) + 1
                c["kext"] = max(hk, key=hk.get) if hk else ""
                out.append(c)
    # dedup: keep the longest run per (base, stride, handler_off)
    best = {}
    for c in out:
        k = (c["base"], c["stride"], c["handler_off"])
        if k not in best or c["count"] > best[k]["count"]:
            best[k] = c
    return list(best.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--json", default=None)
    ap.add_argument("--census", default=None,
                    help="census JSON to diff against (mark tables already known)")
    ap.add_argument("--dispatchers", action="store_true",
                    help="dispatcher-driven mode: decode the table of every "
                         "function named getTargetAndMethodForIndex/"
                         "getTargetAndTrapForIndex (no idiom recall limit)")
    ap.add_argument("--symbols", default=None,
                    help="a {va:name} JSON to name handlers with (overrides the "
                         "auto-loaded <kernel>.symbols.plus.json)")
    a = ap.parse_args()

    d = open(a.kernel, "rb").read()
    syms = {}
    if a.symbols and os.path.exists(a.symbols):
        syms = {int(k): v for k, v in json.load(open(a.symbols)).items()}
    else:
        for p in (a.kernel + ".symbols.plus.json",
                  os.path.realpath(a.kernel) + ".symbols.plus.json"):
            if os.path.exists(p):
                syms = {int(k): v for k, v in json.load(open(p)).items()}
                break
    sym_addrs = sorted(syms)

    def near_name(va):
        i = bisect.bisect_right(sym_addrs, va) - 1
        return f"{syms[sym_addrs[i]]}+0x{va - sym_addrs[i]:x}" if i >= 0 else ""

    regions = kext_regions(d)
    text_ranges = [(va, va + (f1 - f0), kn) for f0, f1, va, kn, sn in regions
                   if sn.endswith("__text")]

    def kext_at(va):
        for lo, hi, kn in text_ranges:
            if lo <= va < hi:
                return kn
        return None

    v2f = image_v2f(d)

    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    md.skipdata = True

    # scan every kext `__text` section (selector maps live in kext code; the
    # main-exec __TEXT_EXEC segment is reached through com.apple.kernel's __text)
    text_regions = [r for r in regions if r[4].endswith("__text")]
    hits = []
    cands = []
    if a.dispatchers:
        cands = decode_dispatchers(d, syms, md, v2f, kext_at)
        for c in cands:
            c["dispatcher"] = near_name(c["idva"]) if not c["dispatcher"] else c["dispatcher"]
    else:
        for f0r, f1r, rva, kn, sn in text_regions:
            for ins in md.disasm(d[f0r:f1r], rva):
                if ins.mnemonic in MULT and len(ins.operands) >= 3 \
                        and reg_of(ins, 1) == "w2":
                    hits.append(ins.address)

    for hva in hits:
        win_lo = hva - 0x80
        win = list(md.disasm(d[win_lo - BASE: hva - BASE + 4], win_lo))
        if not win:
            continue
        idx = len(win) - 1
        got = decode_idiom(win, idx)
        if got is None:
            continue
        count, stride, base = got
        # validate: find the field offset that decodes to a kext __text fn
        best_fo = None
        best_fns = None
        for fo in FIELD_OFFS:
            if fo >= stride:
                continue
            fns = []
            ok = True
            for i in range(count):
                ea = base + i * stride + fo
                efo = v2f(ea)
                if efo is None or efo + 8 > len(d):
                    ok = False
                    break
                w = struct.unpack_from("<Q", d, efo)[0]
                tgt = BASE + (w & 0xFFFFFFFF)
                if w == 0 or kext_at(tgt) is None:
                    ok = False
                    break
                fns.append(tgt)
            if ok:
                best_fo, best_fns = fo, fns
                break
        if best_fo is None:
            continue
        # label the map by the kext that owns most of its handlers
        hk = {}
        for h in best_fns:
            k = kext_at(h)
            hk[k] = hk.get(k, 0) + 1
        owner = max(hk, key=hk.get) if hk else (kext_at(hva) or "")
        disp = near_name(hva)
        kind = ("getTargetAndMethodForIndex" if "getTargetAndMethodForIndex" in disp
                else "getTargetAndTrapForIndex" if "getTargetAndTrapForIndex" in disp
                else "other")
        cands.append({"idva": hva, "count": count, "stride": stride,
                      "base": base, "handler_off": best_fo,
                      "kext": owner, "handlers": best_fns,
                      "dispatcher": disp, "kind": kind})

    # diff against the census inventory
    known = set()
    if a.census and os.path.exists(a.census):
        cj = json.load(open(a.census))
        for t in cj.get("tables", []):
            known.add(int(t["va"], 16) if isinstance(t["va"], str) else t["va"])

    real = [c for c in cands if c["kind"] != "other"]
    other = [c for c in cands if c["kind"] == "other"]

    print(f"kernel        : {a.kernel}")
    print(f"index*stride sites: {len(hits)}")
    print(f"decoded maps  : {len(cands)}  (real selector maps {len(real)}, "
          f"coincidental {len(other)})")
    print()
    per = {}
    for c in real:
        per.setdefault(c["kext"], []).append(c)
    for kn in sorted(per, key=lambda k: (-len(per[k]), k)):
        cs = per[kn]
        print(f"{kn:58s} maps={len(cs):3d}")
    print()
    novel = [c for c in real if c["base"] not in known]
    print(f"real maps not in census inventory: {len(novel)}"
          + ("" if known else "  (no census given)"))
    for c in sorted(novel, key=lambda c: c["base"]):
        bd = c.get("bound")
        extra = f"  [ptr-array {c['ptr_array']:#x} x{c['ptr_slots']}]" \
            if c.get("indirect") else ""
        print(f"  base {c['base']:#x} stride {c['stride']:#x} n={c['count']:3d} "
              f"handler+{c['handler_off']:#x}  bound={bd}  {c['kext']}{extra}")
        print(f"      disp {c['idva']:#x}  {c['dispatcher']}")
    if other:
        print()
        for c in sorted(other, key=lambda c: c["base"]):
            print(f"  (coincidental) base {c['base']:#x} stride {c['stride']:#x} "
                  f"n={c['count']} {c['dispatcher']}")

    if a.json:
        json.dump({"kernel": a.kernel, "index_stride_sites": len(hits),
                   "maps": [{"idva": f"{c['idva']:#x}", "count": c["count"],
                             "stride": f"{c['stride']:#x}", "base": f"{c['base']:#x}",
                             "handler_off": f"{c['handler_off']:#x}",
                             "bound": c.get("bound"),
                             "indirect": c.get("indirect", False),
                             "ptr_array": (f"{c['ptr_array']:#x}"
                                           if c.get("ptr_array") else None),
                             "ptr_slots": c.get("ptr_slots"),
                             "kext": c["kext"], "kind": c["kind"],
                             "dispatcher": c["dispatcher"],
                             "handlers": [f"{h:#x}" for h in c["handlers"]],
                             "handler_names": [demangle(syms[h]) if h in syms
                                               else None for h in c["handlers"]]}
                            for c in cands],
                   "per_kext": {k: len(v) for k, v in per.items()},
                   "novel": [f"{c['base']:#x}" for c in novel]},
                  open(a.json, "w"), indent=1)
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
