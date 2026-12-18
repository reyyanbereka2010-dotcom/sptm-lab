#!/usr/bin/env python3
"""indirect_store_scan.py — whole-image census of *indirect* store sites.

The copy-length sweeps (store_sites, store_taint, ioctl_audit, handler_scan,
bounddelta, constdelta, regonly, branchdir) answer "is a caller-supplied
LENGTH/INDEX fed to an access?".  They are all clean negatives on 23E254.

This tool answers the one shape those passes cannot see:

    ldr  <reg>, [<base>, #imm]        ; a POINTER loaded out of a struct
    str  <val>, [<reg>, #off]         ; store THROUGH that pointer
    str  <val>, [<reg>, <idx>, lsl #3]; ... or through an array of pointers

Here the caller influence, if any, is a *pointer value* held in a struct field,
not a length.  A kernel write primitive of this shape exists when the pointer
loaded at the first instruction is written by user input.

[INPUT]: one kernelcache fileset (default the 23E254/iPhone17,5 T8140
         kernelcache.release.iPhone17,5) and its exact function starts from
         LC_FUNCTION_STARTS via funcattr.
[OUTPUT]: the ranked indirect-store candidate census (text or JSON), with each
          hit's provenance root, tier, and the in-function ARG writers.
[POS]: the indirect-store census of lab/kc. Provenance resets at each EXACT
       function start (funcattr / LC_FUNCTION_STARTS), not at a `pacibsp` OR
       in-body `bti c` word: the old reset also fired on a `bti c` branch-target
       landing pad inside a function and cleared provenance mid-function. When
       the starts are unavailable the old prologue reset is kept unchanged.

Method — one linear pass per kext __text, provenance reset at each EXACT
function start (`funcattr`; fallback `pacibsp`/`bti c`):

  * x0  -> SELF  (the user-client object / `this`)
  * x1..x7 -> ARGn
  * a load `ldr d, [b, #imm]`  with a known base label stores
        d := FLD(b_label, imm)         (a pointer/value read at +imm)
  * the store we hunt is `str/stur/stp Xv, [Xr, ...]` where Xr == FLD(...):
        the destination base is a pointer read from a struct, i.e. indirect.

Each hit is ranked by the ROOT of the loaded pointer's provenance chain:

  ARG*   pointer read out of an incoming-pointer argument struct -> the loaded
         word is caller bytes; the store writes through an attacker pointer.
         Tier 0 (highest).
  SELF   pointer read out of the client object. Caller-set only if the field at
         (SELF, imm) is written from an ARG-derived value elsewhere. We record
         every in-function writer to (SELF, imm) from an ARG and upgrade to
         Tier 1 when one exists; otherwise Tier 2.
  OTHER  pointer read out of some other object (a lower-tier surface).
  STK/SP the "pointer" is a local; not a primitive (recorded as noise).

Output is a ranked candidate list; every row still needs a human read.

    ~/pwnenv/bin/python lab/kc/indirect_store_scan.py [--image PATH] [--json OUT]
        [--win N] [--all-kexts] [--min-tier N]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
# NB: import KF BEFORE funcattr. funcattr inserts `lab/` at the front of
# sys.path, and a different `lab/kext_func_diff.py` would then shadow the
# intended `lab/kc/kext_func_diff.py` (which owns `_regions`).
import kext_func_diff as KF  # noqa: E402
import funcattr  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

TARGET = "lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5"

# App-openable user-client classes on 23E254, from
# findings/data/dev_svcscan_all.txt (uid-501 open census), 18 classes.
OPENABLE = [
    "AGXAcceleratorG17P", "AHSTemperatureReporter", "AOPTouchHIDDriver",
    "AppleARMPMUPowerSensor", "AppleARMPMUTempSensor", "AppleCLCD2",
    "AppleEmbeddedNVMeTemperatureSensor", "AppleJPEGDriver", "AppleKeyStore",
    "AppleM2ScalerCSCDriver", "AppleM68Buttons", "AppleProxHIDEventDriver",
    "AppleSPUHIDDriver", "AppleSPUVD6287", "H11ANEIn", "H1xANELoadBalancer",
    "IOHIDEventDriver", "IOSurfaceRoot",
]

# Class -> owning kext is resolved from __cstring; these are the bundles that
# actually own at least one openable class (verified against dev_svcscan_all).
OPENABLE_KEXTS = {
    "com.apple.AGXG17P", "com.apple.driver.AppleHapticsSupportLEAP",
    "com.apple.driver.AOPTouchKext", "com.apple.driver.AppleEmbeddedTempSensor",
    "com.apple.driver.AppleMobileDispH17P-DCP", "com.apple.iokit.IONVMeFamily",
    "com.apple.driver.AppleJPEGDriver", "com.apple.driver.AppleSEPKeyStore",
    "com.apple.driver.AppleM2ScalerCSCDriver",
    "com.apple.driver.AppleM68Buttons", "com.apple.driver.AppleProxDriver",
    "com.apple.driver.AppleSPU", "com.apple.driver.AppleALSColorSensor",
    "com.apple.driver.AppleH16ANEInterface", "com.apple.driver.AppleH16CameraInterface",
    "com.apple.iokit.IOHIDFamily", "com.apple.iokit.IOSurface",
}

STORES = ("str", "stur", "stp", "stnp", "strb", "sturb", "strh", "sturh")
LOADS = ("ldr", "ldur", "ldrb", "ldrh", "ldrsw", "ldrsb", "ldrsh")
CALLS = ("bl", "blr", "blraa", "blraaz", "b", "br", "ret", "braa")
PROLOGUE = ("pacibsp", "bti")
ARGS = ["x%d" % i for i in range(8)]


def _chain(label):
    """Yield every node of a FLD/FIDX/FLDSTK chain."""
    seen = 0
    while label is not None and seen < 16:
        yield label
        if label[0] in ("FLD", "FLDSTK"):
            label = label[1]
        elif label[0] == "FIDX":
            yield label[2]
            label = label[1]
        else:
            return
        seen += 1


def imm_of(parts):
    """The immediate displacement in a bracketed operand's part list, or None."""
    for p in parts[1:]:
        if p.startswith("#"):
            try:
                return int(p[1:], 0)
            except ValueError:
                return None
    return None


def _root(label):
    """Walk a FLD/FIDX/FLDSTK chain to the first non-struct-field label kind."""
    kind = label[0]
    if kind in ("FLD", "FIDX", "FLDSTK"):
        return _root(label[1])
    if kind == "STK":
        return label
    return label


def _label_str(label):
    kind = label[0]
    if kind == "SELF":
        return "SELF"
    if kind == "ARG":
        return "ARG%d" % label[1]
    if kind == "FLD":
        return "%s+%#x" % (_label_str(label[1]), label[2])
    if kind == "FIDX":
        return "%s[%s]" % (_label_str(label[1]), _label_str(label[2]))
    if kind == "STK":
        return "sp+%#x" % (label[1] & 0xFFFFFFFF)
    if kind == "FLDSTK":
        return _label_str(label[1])
    if kind in ("ADRP", "ADDR", "GLOBAL"):
        return "GLOBAL"
    return "OTHER"


def analyse(body, vm, win, starts=None):
    """Linear pass over one __text blob. Return list of hit dicts.

    Provenance resets at each EXACT function start (`starts`, an LC_FUNCTION_STARTS
    VA set from funcattr) when given. The old reset was at every `pacibsp`/`bti c`
    word, which also fires on an in-body `bti c` branch-target landing pad and
    clears state mid-function; the exact set removes that false reset. When
    `starts` is None the old prologue reset is kept unchanged.
    """
    prov = {}          # reg -> label tuple
    ldidx = {}         # reg -> instruction index that produced its label
    writers = set()    # "SELF+off" written from an ARG-derived value
    writers2 = set()   # subset fed from the args struct (ARG2)
    hist = []          # parallel instruction list for backtracking
    hits = []
    for idx, ins in enumerate(MD.disasm(body, vm)):
        m, ops = ins.mnemonic, ins.op_str
        hist.append(ins)
        reset = (ins.address in starts) if starts is not None else (
            m == "pacibsp" or (m == "bti" and ops.startswith("c")))
        if reset:
            prov = {}
            for i, a in enumerate(ARGS):
                prov[a] = ("SELF",) if i == 0 else ("ARG", i)
                ldidx[a] = idx
            continue
        # ---- address setup: adrp/add/ldr-literal do not change provenance to
        # something we care about; treat adrp/add dest as OTHER so a later store
        # base is not mistaken for a struct-field pointer.
        if m == "adrp":
            d = ops.split(",")[0].strip()
            prov[d] = ("ADRP",)
            ldidx[d] = idx
            continue
        if m in ("add", "sub") and ops.count(",") in (1, 2):
            toks = [t.strip() for t in ops.split(",")]
            d, s = toks[0], toks[1]
            # only a pure register copy keeps the label; add/sub with an imm or
            # a third register makes it an address, not the pointer itself
            if len(toks) == 2:
                if s in prov:
                    prov[d] = prov[s]
                    ldidx[d] = ldidx.get(s, idx)
                else:
                    prov.pop(d, None)
            else:
                prov[d] = ("ADDR",)
                ldidx[d] = idx
            continue
        if m in ("mov", "orr", "csel", "csinc", "csinv", "csneg", "cset", "csetm", "mvn", "neg"):
            toks = [t.strip() for t in ops.split(",")]
            d, s = toks[0], toks[1]
            if s in prov:
                prov[d] = prov[s]
                ldidx[d] = ldidx.get(s, idx)
            else:
                prov.pop(d, None)
            continue
        # ---- loads
        if m in LOADS and "[" in ops:
            d = ops.split(",")[0].strip()
            inside = ops[ops.find("[") + 1:ops.find("]")]
            parts = [p.strip() for p in inside.split(",")]
            base = parts[0]
            b = prov.get(base)
            # displacement: a plain `#imm` operand, if present
            imm = 0
            for p in parts[1:]:
                if p.startswith("#"):
                    try:
                        imm = int(p[1:], 0)
                    except ValueError:
                        imm = 0
            # indexed load [base, index, lsl #k]
            if len(parts) >= 2 and parts[1] and not parts[1].startswith("#"):
                ix = parts[1]
                if b is None:
                    prov.pop(d, None)
                elif base in ("sp", "x29", "w29"):
                    prov[d] = ("STK", imm)
                else:
                    prov[d] = ("FIDX", b, prov.get(ix, ("OTHER",)))
                ldidx[d] = idx
                continue
            if b is None:
                prov.pop(d, None)
            elif base in ("sp", "x29", "w29"):
                prov[d] = ("STK", imm)
            elif b[0] in ("ADRP", "ADDR"):
                prov[d] = ("GLOBAL",)
            elif b[0] == "STK":
                prov[d] = ("FLDSTK", b, imm)
            else:
                # a value/pointer read out of the object `b` at +imm
                prov[d] = ("FLD", b, imm)
            ldidx[d] = idx
            continue
        # ---- stores: the hunted shape
        if m in STORES and "[" in ops:
            val = ops.split(",")[0].strip()
            inside = ops[ops.find("[") + 1:ops.find("]")]
            parts = [p.strip() for p in inside.split(",")]
            base = parts[0]
            b = prov.get(base)
            indexed = len(parts) >= 2 and parts[1] and not parts[1].startswith("#")
            # the "caller can set the field" signal: an in-function store into a
            # SELF field from an ARG-derived value.  Track the args-struct (ARG2)
            # fed case separately: in an externalMethod, x2 is the
            # IOExternalMethodArguments pointer, so a +imm field of x0 written
            # from x2-derived data is the canonical caller-set pointer field.
            if b is not None and b[0] == "SELF" and imm_of(parts) is not None:
                vl = prov.get(val)
                if vl is not None:
                    rk = _root(vl)[0]
                    if rk == "ARG":
                        writers.add("SELF+%#x" % imm_of(parts))
                        if _root(vl) == ("ARG", 2) or any(
                                t[0] == "ARG" and t[1] == 2 for t in _chain(vl)):
                            writers2.add("SELF+%#x" % imm_of(parts))
            if b is not None and b[0] in ("FLD", "FIDX", "FLDSTK"):
                root = _root(b)
                vl = prov.get(val)
                dist = idx - ldidx.get(base, idx)
                if vl is None:
                    pass
                if 0 <= dist <= win:
                    lv = None
                    li = ldidx.get(base)
                    if li is not None and 0 <= li < len(hist):
                        lv = hist[li].address
                        lops = "%s %s" % (hist[li].mnemonic, hist[li].op_str)
                    else:
                        lops = "?"
                    hits.append({
                        "va": ins.address,
                        "load_va": lv,
                        "load_ops": lops,
                        "mnem": m,
                        "base_label": _label_str(b),
                        "base_root": _label_str(root),
                        "root_kind": root[0],
                        "load_dist": dist,
                        "indexed": indexed,
                        "value_label": _label_str(vl) if vl else "?",
                        "value_root": _label_str(_root(vl)) if vl else "?",
                        "ops": ops,
                    })
            continue
        # ---- calls / branches invalidate pointer labels in caller-saved regs
        if m in ("bl", "blr", "blraa", "blraaz", "braa"):
            for r in ("x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8",
                      "x9", "x10", "x11", "x12", "x13", "x14", "x15", "x16", "x17"):
                prov.pop(r, None)
            continue
        if m.startswith("b.") or m in ("cbz", "cbnz", "tbz", "tbnz"):
            continue
        if m == "ret":
            prov = {}
            continue
    for h in hits:
        h["w_written"] = h["base_label"] in writers
        h["w2_written"] = h["base_label"] in writers2
    return hits, writers, writers2


def tier(hit, ws, ws2):
    """Rank a hit. Lower is stronger.

    0  pointer read out of the client object (SELF, x0) at a field the kext also
       writes from the *external-method args struct* (ARG2) -> a caller-settable
       pointer field, canonical user-client shape.
    1  pointer read out of the client object at a field written from some other
       argument-derived value.
    2  pointer read out of the client object; no in-kext writer found.
    3  pointer read out of the args struct itself (ARG2) -- the raw
       IOExternalMethodArguments / structureInput surface.
    4  pointer read out of another incoming pointer argument.
    5  anything else."""
    if hit["root_kind"] == "SELF":
        if hit["base_label"] in ws2:
            return 0
        if hit["base_label"] in ws:
            return 1
        return 2
    if hit["root_kind"] == "ARG" and hit.get("base_root") == "ARG2":
        return 3
    if hit["root_kind"] == "ARG":
        return 4
    return 5


def scan_kext(data, regs, kext, win, fa=None):
    out = []
    writers = set()
    writers2 = set()
    for f0, f1, va, kn, sn in regs:
        if kn != kext or not sn.endswith("__text"):
            continue
        body = data[f0:f1]
        starts = None
        if fa is not None:
            s = fa.starts_for(kext)
            if s:
                starts = set(x for x in s if va <= x < va + (f1 - f0))
        hs, ws, ws2 = analyse(body, va, win, starts)
        writers |= ws
        writers2 |= ws2
        for h in hs:
            h["kext"] = kext
            h["section"] = sn
            out.append(h)
    return out, writers, writers2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=TARGET)
    ap.add_argument("--json", default=None)
    ap.add_argument("--win", type=int, default=24)
    ap.add_argument("--all-kexts", action="store_true",
                    help="scan every kext, not just app-openable ones")
    ap.add_argument("--min-tier", type=int, default=0)
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--dump", type=lambda s: int(s, 0), default=None,
                    help="disassemble context around this VA and show the "
                         "provenance chain of the store's base register")
    ap.add_argument("--ctx", type=int, default=14)
    args = ap.parse_args()

    if args.dump is not None:
        return dump(args)

    data = open(args.image, "rb").read()
    regs = KF._regions(data)
    fa = funcattr.FuncAttr(data=data)
    kexts = sorted({kn for _a, _b, _c, kn, _s in regs})
    targets = kexts if args.all_kexts else sorted(OPENABLE_KEXTS)
    print("sections=%d kexts=%d scanning=%d (win=%d)"
          % (len(regs), len(kexts), len(targets), args.win))

    allhits = []
    per_kext = {}
    settable_all = set()
    settable_by_kext = {}
    for k in targets:
        hs, ws, ws2 = scan_kext(data, regs, k, args.win, fa)
        hs = [h for h in hs if h["root_kind"] in ("ARG", "SELF")]
        if hs:
            per_kext[k] = len(hs)
        settable_by_kext[k] = (ws, ws2)
        allhits.extend(hs)
        settable_all |= ws2

    # group stores by their originating struct-field load (one site, many stores)
    groups = {}
    for h in allhits:
        key = (h["kext"], h.get("load_va"), h["base_label"])
        g = groups.setdefault(key, {
            "kext": h["kext"], "load_va": h.get("load_va"),
            "load_ops": h.get("load_ops"), "base_label": h["base_label"],
            "root_kind": h["root_kind"], "load_dist_min": h["load_dist"],
            "stores": [], "indexed": 0, "value_roots": set(),
        })
        g["stores"].append({"va": h["va"], "mnem": h["mnem"],
                            "value_label": h["value_label"],
                            "value_root": h["value_root"], "ops": h["ops"]})
        g["load_dist_min"] = min(g["load_dist_min"], h["load_dist"])
        g["indexed"] += int(h["indexed"])
        g["value_roots"].add(h["value_root"])

    ranked = []
    for g in groups.values():
        ws, ws2 = settable_by_kext.get(g["kext"], (set(), set()))
        t = tier({"root_kind": g["root_kind"], "base_root": _rootstr(g),
                  "base_label": g["base_label"]}, ws, ws2)
        g["tier"] = t
        g["n_stores"] = len(g["stores"])
        g["value_roots"] = sorted(g["value_roots"])
        g["value_user"] = any(v.startswith("ARG") for v in g["value_roots"])
        ranked.append(g)
    ranked.sort(key=lambda g: (g["tier"], 0 if g["value_user"] else 1,
                               g["kext"], g["load_va"] or 0))

    from collections import Counter
    tc = Counter(g["tier"] for g in ranked)
    print("raw hits=%d sites=%d (ARG=%d SELF=%d) ARG2_settable_fields=%d tiers=%s"
          % (len(allhits), len(ranked),
             sum(1 for h in allhits if h["root_kind"] == "ARG"),
             sum(1 for h in allhits if h["root_kind"] == "SELF"),
             len(settable_all), dict(sorted(tc.items()))))
    for g in ranked[:args.top if args.top else 60]:
        print("  T%d %s  %#x  %-22s  <- %-24s n=%d idx=%d vu=%d vals=%s"
              % (g["tier"], g["kext"][:32], g["load_va"] or 0,
                 g["base_label"], g["load_ops"], g["n_stores"], g["indexed"],
                 int(g["value_user"]), ",".join(g["value_roots"])[:16]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump({"image": args.image, "win": args.win, "per_kext": per_kext,
                   "settable_fields": sorted(settable_all), "sites": ranked},
                  open(args.json, "w"), indent=1)
        print("wrote %s" % args.json)
    return 0


def _rootstr(g):
    # recover the root kind from the label text
    lab = g["base_label"]
    if lab.startswith("SELF"):
        return "SELF"
    if lab.startswith("ARG"):
        return lab.split("+")[0].split("[")[0]
    return "OTHER"


def dump(args):
    """Print disassembly context around VA and a backward slice of the store's
    base register within the enclosing function (from the nearest prologue)."""
    data = open(args.image, "rb").read()
    regs = KF._regions(data)
    va = args.dump
    sec = None
    for f0, f1, v, kn, sn in regs:
        if v <= va < v + (f1 - f0) and sn.endswith("__text"):
            sec = (f0, f1, v, kn, sn)
            break
    if sec is None:
        print("no __text section contains %#x" % va)
        return 1
    f0, f1, v, kn, sn = sec
    body = data[f0:f1]
    insns = list(MD.disasm(body, v))
    ti = None
    for i, ins in enumerate(insns):
        if ins.address == va:
            ti = i
            break
    if ti is None:
        print("VA %#x not on an instruction boundary in %s" % (va, sn))
        return 1
    # exact function entry (funcattr / LC_FUNCTION_STARTS). The old scan took the
    # nearest prologue word, which can be an in-body `bti c` landing pad, not the
    # entry.
    h = funcattr.FuncAttr(data=data).fn_containing(va)
    entry = h.entry if h.entry is not None else insns[0].address
    pi = 0
    for i, ins in enumerate(insns):
        if ins.address == entry:
            pi = i
            break
    print("%s  %s  (function %#x)" % (kn, sn, entry))
    for i in range(max(pi, ti - args.ctx), min(len(insns), ti + args.ctx)):
        mark = ">>" if i == ti else "  "
        print("%s %#x  %-8s %s" % (mark, insns[i].address,
                                   insns[i].mnemonic, insns[i].op_str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
