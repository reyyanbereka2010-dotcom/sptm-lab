#!/usr/bin/env python3
"""
[INPUT]: a plain (undecompressed) kernelcache, a kext name, and a target VA.
         Uses `kext_regions` (lab/kext_callers.py) to map file offsets to VAs,
         `decode` (lab/kc/funcstarts.py) for exact LC_FUNCTION_STARTS bounds,
         and capstone for disassembly.
[OUTPUT]: either one function dumped (address, raw word, mnemonic/operands) or
          the list of functions whose normalised opcode sequence matches a
          query sequence (used to relocate a function across builds whose
          __text layout differs).
[POS]: the one-off locator for CVE-2026-112689 in AppleAVD. It exists because
       the 24A446 -> 24B156 pairing is known but the target 23E254 layout is
       not, so the same function must be found by content, not by address.

Usage:
  avd112689_dump.py dump  <kc> <kext> <va-hex> [--lo N] [--hi N]
  avd112689_dump.py hash  <kc> <kext> <va-hex>            # print canon hash
  avd112689_dump.py find  <kc> <kext> <ref-kc> <ref-kext> <ref-va-hex>
  avd112689_dump.py funcs <kc> <kext> [--lo N --hi N]     # list function starts
"""
import os
import re
import sys

import capstone

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

from kext_callers import kext_regions            # noqa: E402
from funcstarts import decode as decode_starts    # noqa: E402

BTI_C = 0xD503245F
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

IMM = re.compile(r"#-?0x[0-9a-f]+")
DISP = re.compile(r", #-?0x[0-9a-f]+\]")


def load(path):
    return open(path, "rb").read()


def text_of(data, kext):
    """(va, bytes, starts) for the kext __text section."""
    regs = kext_regions(data)
    va = body = None
    for f0, f1, base, kn, sn in regs:
        if kn == kext and sn == "__text":
            return base, data[f0:f1], regs
    raise SystemExit(f"{kext}: no __text in region table")


def starts_of(data, kext, va, text):
    """Sorted function-start offsets (into text) from LC_FUNCTION_STARTS,
    clipped to the __text window; falls back to `bti c` scan."""
    try:
        _nm, _base, starts = decode_starts(data, kext)
    except SystemExit:
        starts = None
    offs = None
    if starts:
        offs = sorted({s - va for s in starts if va <= s < va + len(text)})
    if not offs:
        offs = [i for i in range(0, max(0, len(text) - 3), 4)
                if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    if offs and offs[0] != 0:
        offs.insert(0, 0)
    return offs


def func_body(text, offs, va, tva):
    """(start_off, body) for the function whose entry VA == va, else the one
    containing va. `offs` are section-relative; `va` is absolute."""
    target = va - tva
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        if i == target:
            return i, text[i:end]
    prev = None
    for k, i in enumerate(offs):
        if i <= target:
            prev = k
        else:
            break
    if prev is None:
        raise SystemExit(f"{va:#x} before first function")
    i = offs[prev]
    end = offs[prev + 1] if prev + 1 < len(offs) else len(text)
    return i, text[i:end]


def norm(mnem, ops):
    """Address-blind opcode sequence: fold immediates and displacements."""
    o = IMM.sub("#N", ops)
    o = DISP.sub(", #N]", o)
    o = re.sub(r"uxtw #\d", "uxtw #N", o)
    o = re.sub(r"sxtw #\d", "sxtw #N", o)
    return f"{mnem} {o}".strip()


def seq(body, base):
    return [norm(x.mnemonic, x.op_str) for x in MD.disasm(body, base)]


def dump(body, base, lo=0, hi=None):
    insns = list(MD.disasm(body, base))
    if hi is None:
        hi = len(insns)
    for k in range(lo, min(len(insns), hi)):
        x = insns[k]
        raw = int.from_bytes(body[k * 4:k * 4 + 4], "little")
        print(f"  {k:4d}  {x.address:#014x}  {raw:08x}  {x.mnemonic:8s} {x.op_str}")
    return insns


def cmd_dump(argv):
    kc, kext, va = argv[0], argv[1], int(argv[2], 16)
    lo = int(argv[argv.index("--lo") + 1]) if "--lo" in argv else 0
    hi = int(argv[argv.index("--hi") + 1]) if "--hi" in argv else None
    data = load(kc)
    tva, text, _regs = text_of(data, kext)
    offs = starts_of(data, kext, tva, text)
    off, body = func_body(text, offs, va, tva)
    print(f"# {kc}")
    print(f"# kext={kext} __text_va={tva:#x} len={len(text):#x} "
          f"funcs={len(offs)}")
    print(f"# function_entry_va={tva + off:#x} body_len={len(body):#x} "
          f"({len(body) // 4} insns)")
    dump(body, tva + off, lo, hi)
    return 0


def cmd_hash(argv):
    kc, kext, va = argv[0], argv[1], int(argv[2], 16)
    data = load(kc)
    tva, text, _regs = text_of(data, kext)
    offs = starts_of(data, kext, tva, text)
    off, body = func_body(text, offs, va, tva)
    print(f"{tva + off:#x}  {len(body) // 4} insns  "
          f"hash={hash(tuple(seq(body, tva + off)))}")
    return 0


def cmd_funcs(argv):
    kc, kext = argv[0], argv[1]
    lo = int(argv[argv.index("--lo") + 1], 16) if "--lo" in argv else 0
    hi = int(argv[argv.index("--hi") + 1], 16) if "--hi" in argv else None
    data = load(kc)
    tva, text, _regs = text_of(data, kext)
    offs = starts_of(data, kext, tva, text)
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        va = tva + i
        if lo and va < lo:
            continue
        if hi and va >= hi:
            break
        print(f"{va:#x}  len={end - i:#x} ({ (end - i)//4 } insns)")
    return 0


def cmd_find(argv):
    kc, kext, rkc, rkext, rva = argv[0], argv[1], argv[2], argv[3], int(argv[4], 16)
    rdata = load(rkc)
    rtva, rtext, _r = text_of(rdata, rkext)
    roffs = starts_of(rdata, rkext, rtva, rtext)
    roff, rbody = func_body(rtext, roffs, rva, rtva)
    ref = seq(rbody, rtva + roff)
    want = hash(tuple(ref))
    print(f"# reference {rkc} {rkext} {rtva + roff:#x}: "
          f"{len(ref)} insns hash={want}")

    data = load(kc)
    tva, text, _regs = text_of(data, kext)
    offs = starts_of(data, kext, tva, text)
    hits = []
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        body = text[i:end]
        s = seq(body, tva + i)
        if hash(tuple(s)) == want:
            hits.append((tva + i, len(s)))
    print(f"# {len(hits)} exact-sequence match(es) in {kc} {kext}")
    for va, n in hits:
        print(f"  MATCH {va:#x}  {n} insns")
    if not hits:
        # relaxed: longest common prefix / similarity by subsequence
        print("# no exact match; similarity ranking (difflib ratio on sequence)")
        import difflib
        ranked = []
        for k, i in enumerate(offs):
            end = offs[k + 1] if k + 1 < len(offs) else len(text)
            s = seq(text[i:end], tva + i)
            if abs(len(s) - len(ref)) > max(12, len(ref) // 4):
                continue
            r = difflib.SequenceMatcher(a=ref, b=s, autojunk=False).ratio()
            ranked.append((r, tva + i, len(s)))
        ranked.sort(reverse=True)
        for r, va, n in ranked[:12]:
            print(f"  {r:.4f}  {va:#x}  {n} insns")
    return 0


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    cmd = argv[0]
    rest = argv[1:]
    if cmd == "dump":
        return cmd_dump(rest)
    if cmd == "hash":
        return cmd_hash(rest)
    if cmd == "funcs":
        return cmd_funcs(rest)
    if cmd == "find":
        return cmd_find(rest)
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
