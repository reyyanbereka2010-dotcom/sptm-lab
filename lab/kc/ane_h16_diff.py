#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section from lab/kc/kext_func_diff, on
         decode() from lab/kc/funcstarts, on capstone, and reads the raw
         iPhone17,5 kernelcache filesets read-only.
[OUTPUT]: localizes com.apple.driver.AppleH16ANEInterface methods by their
          __func__/__cstring strings (adrp+add xref + function bounding) on two
          builds and prints the guard/lock/store key lines of each.
[POS]: H16 (iPhone17,5) analogue of ane_site_diff.py (which is pinned to the
       H11 kext on iPhone14,6 and the decomposed kernel-*.decompressed files).
"""
import bisect
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from funcstarts import decode as decode_funcstarts  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

KEXT = "AppleH16ANEInterface"


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def adrp_page(w, va):
    if (w & 0x9F000000) != 0x90000000:
        return None
    rd = w & 0x1F
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    return rd, (va & ~0xFFF) + (imm << 12)


def load(path):
    data = open(path, "rb").read()
    name, sections, _rng = kext_sections(data, KEXT)
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    cva, cstr = get_section(data, sections, "__TEXT", "__cstring")
    if not cstr:
        cva, cstr = get_section(data, sections, "__DATA", "__cstring")
    starts = None
    try:
        _nm, tbase, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    if starts and tbase is not None:
        entries = sorted({s for s in starts if va <= s < va + len(text)})
    else:
        entries = [va + i for i in range(0, max(0, len(text) - 3), 4)
                   if int.from_bytes(text[i:i + 4], "little") == 0xD503237F]
    return name, va, text, cva, cstr, entries


def strvas(cva, cstr, names):
    out = {}
    for nm in names:
        b = nm.encode()
        i = 0
        while True:
            i = cstr.find(b, i)
            if i < 0:
                break
            if i == 0 or cstr[i - 1] == 0:
                out.setdefault(nm, cva + i)
            i += 1
    return out


def find_fns(va, text, entries, svmap):
    n = len(text) // 4
    ws = [w for (w,) in struct.iter_unpack("<I", text[: n * 4])]
    hits = {k: [] for k in svmap}
    for k in range(n):
        r = adrp_page(ws[k], va + k * 4)
        if not r:
            continue
        for j in range(k + 1, min(k + 8, n)):
            if (ws[j] & 0xFFC00000) == 0x91000000:
                rn = (ws[j] >> 5) & 0x1F
                imm = (ws[j] >> 10) & 0xFFF
                if rn == r[0]:
                    for name, sva in svmap.items():
                        if r[1] + imm == sva:
                            i = bisect.bisect_right(entries, va + k * 4) - 1
                            hits[name].append(entries[i])
                    break
    return hits


def fn_end(entries, entry, text, va):
    i = entries.index(entry)
    return entries[i + 1] if i + 1 < len(entries) else va + len(text)


def dis(va, text, entry, end):
    off = entry - va
    return list(MD.disasm(text[off: off + (end - entry)], entry))


def key_lines(ins):
    out = []
    for t in ins:
        m, o = t.mnemonic, t.op_str
        keep = False
        if m in ("str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp",
                 "ldr", "ldrb", "ldrh", "ldur", "ldp", "ldaxr", "stlxr",
                 "ldxr", "stxr", "casal", "casa", "cas", "swpal", "ldadd",
                 "ldaddal"):
            keep = True
        if m in ("cmp", "cmn", "tst", "subs", "ccmp", "b.hs", "b.lo", "b.hi",
                 "b.ls", "b.gt", "b.ge", "b.lt", "b.le", "b.eq", "b.ne",
                 "cbz", "cbnz", "tbz", "tbnz", "bl", "retab", "ret"):
            keep = True
        if "lck" in o.lower() or "lock" in o.lower() or "gate" in o.lower():
            keep = True
        if keep:
            out.append((t.address, m, o))
    return out


def main():
    builds = [
        ("23E254", "lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5"),
        ("24A446", "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5"),
        ("24B156", "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5"),
    ]
    names = [
        "ANE_MemoryMapRequest", "ANE_MemoryUnMapRequest",
        "ANE_MemoryMapRequest_locked", "ANE_MemoryUnMapRequest_locked",
        "ANE_ProgramInputsReady", "ANE_ProgramInputsReady_locked",
        "ANE_ProgramInputsReady_gated",
        "ANE_ProgramOutputSetEnqueue", "ANE_ProgramOutputSetEnqueue_locked",
        "ANE_ProgramOutputSetEnqueue_gated",
        "ANE_ProgramCheckandPrewireBuffers",
        "ANE_ProgramCheckAndPrewireBuffers",
        "ANE_ProgramPrepareAndSubmitRequest",
        "ANE_ProgramSendRequestInitialChecksAndLookups",
        "ANE_ProgramChainingPrepare",
        "processInputBufferMappingInfo", "processOutputBufferMappingInfo",
        "cleanupAllChainingMappings", "ANE_PopulateProgramOutput",
        "ANE_GetMutableWeightsBuffer", "ANE_MapMutableWeightsBuffer",
    ]
    only = sys.argv[1] if len(sys.argv) > 1 else None
    if kcimage is not None:
        for _t, _p in builds:
            kcimage.guard(_p)
    for tag, path in builds:
        name, va, text, cva, cstr, entries = load(path)
        sv = strvas(cva, cstr, names)
        hits = find_fns(va, text, entries, sv)
        print("== %s  %s  __text %#x  funcs %d  strings in __cstring: %d"
              % (tag, name, len(text), len(entries), len(sv)))
        for nm in names:
            ents = sorted(set(hits.get(nm, [])))
            if only and only not in nm:
                continue
            if not ents:
                continue
            for e in ents:
                end = fn_end(entries, e, text, va)
                ins = dis(va, text, e, end)
                print("   %-42s entry %#x  %d insns" % (nm, e, len(ins)))
                if only:
                    for a, m, o in key_lines(ins):
                        print("       %#x\t%s\t%s" % (a, m, o))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
