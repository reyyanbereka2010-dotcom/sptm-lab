#!/usr/bin/env python3
"""Find the functions that reference given literal strings in a stripped kernel.

The kernel's `__TEXT.__cstring` / `__os_log` strings survive stripping. A
security fix that adds a check usually adds or reuses a literal, so locating the
referencing function (adrp+add / adrp+ldr page-offset materialisation) names the
fix site even though `LC_SYMTAB` has no symbols.

Usage: strrefs.py <kernel.decompressed> <substr> [<substr> ...]
       strrefs.py <kernel.decompressed> --new-vs <other.decompressed> [--min 6]
"""
import bisect
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import funcstarts  # noqa: E402

U32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
U64 = lambda b, o: struct.unpack_from("<Q", b, o)[0]
KEXT = "com.apple.kernel"


def entry(data, name):
    off = 32
    for _ in range(U32(data, 16)):
        cmd, size = U32(data, off), U32(data, off + 4)
        if cmd == 0x80000035:
            nm = data[off + 32:off + 96].split(b"\0")[0].decode()
            if nm == name:
                return U64(data, off + 16)
        off += size


def segs(data, koff):
    o = koff + 32
    out = {}
    for _ in range(U32(data, koff + 16)):
        cmd, size = U32(data, o), U32(data, o + 4)
        if cmd == 0x19:
            nm = data[o + 8:o + 24].split(b"\0")[0].decode()
            out[nm] = (U64(data, o + 24), U64(data, o + 32),
                       U64(data, o + 40), U64(data, o + 48))
        o += size
    return out


def strings_with_va(path):
    """[(string, va)] for every printable NUL-terminated run in __cstring/__os_log."""
    d = open(path, "rb").read()
    koff = entry(d, KEXT)
    s = segs(d, koff)
    out = []
    for name in ("__TEXT",):
        vm, vsz, fo, fsz = s[name]
        blob = d[fo:fo + fsz]
        # walk __cstring / __os_log sections inside __TEXT
        o = koff + 32
        for _ in range(U32(d, koff + 16)):
            cmd, size = U32(d, o), U32(d, o + 4)
            if cmd == 0x19 and d[o + 8:o + 24].split(b"\0")[0].decode() == "__TEXT":
                so = o + 72
                for _ in range(U32(d, o + 64)):
                    sn = d[so:so + 16].split(b"\0")[0].decode()
                    sva, ssz, sfo = U64(d, so + 32), U64(d, so + 40), U32(d, so + 48)
                    if sn in ("__cstring", "__os_log"):
                        sec = d[sfo:sfo + ssz]
                        p = 0
                        while True:
                            e = sec.find(b"\0", p)
                            if e < 0:
                                break
                            if e - p >= 4:
                                out.append((sec[p:e].decode("latin-1"),
                                            sva + p))
                            p = e + 1
                    so += 80
            o += size
    return out


def ref_functions(path, targets):
    """targets: {va: label}; return {func_start: [labels]} for adrp+add/ldr refs."""
    d = open(path, "rb").read()
    koff = entry(d, KEXT)
    s = segs(d, koff)
    vm, vsz, fo, fsz = s["__TEXT_EXEC"]
    code = d[fo:fo + fsz]
    _, _, starts = funcstarts.decode(d, KEXT)
    starts = sorted(starts)

    def fstart(va):
        i = bisect.bisect_right(starts, va) - 1
        return starts[i] if i >= 0 else None

    tset = dict(targets)
    pages = {}
    res = {}
    for off in range(0, len(code) - 8, 4):
        w = U32(code, off)
        cur = vm + off
        if (w & 0x9F000000) == 0x90000000:                 # adrp
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= 1 << 21
            pages[w & 0x1F] = (cur & ~0xFFF) + (imm << 12)
        elif (w & 0xFF800000) == 0x91000000:               # add xd, xn, #imm
            rn = (w >> 5) & 0x1F
            if rn in pages:
                imm = ((w >> 10) & 0xFFF) << ((w >> 22) & 3)
                t = pages[rn] + imm
                if t in tset:
                    res.setdefault(fstart(cur), []).append(tset[t])
        elif (w & 0xFFC00000) in (0xF9400000, 0xF9000000):  # ldr/str x, [xn,#imm]
            rn = (w >> 5) & 0x1F
            if rn in pages:
                t = pages[rn] + (((w >> 10) & 0xFFF) << 3)
                if t in tset:
                    res.setdefault(fstart(cur), []).append(tset[t] + "*")
    return res


def main():
    path = sys.argv[1]
    if "--new-vs" in sys.argv:
        other = sys.argv[sys.argv.index("--new-vs") + 1]
        mn = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else 6
        old = set(s for s, _ in strings_with_va(other))
        new = [t for t in strings_with_va(path) if t[0] not in old and len(t[0]) >= mn]
        new = [t for t in new if "TemporaryDirectory" not in t[0]
               and "/Sources/" not in t[0] and "/Binaries/" not in t[0]]
        targets = {va: s for s, va in new}
        print("new strings: %d" % len(targets))
    else:
        subs = sys.argv[2:]
        targets = {}
        for s, va in strings_with_va(path):
            for sub in subs:
                if sub in s:
                    targets[va] = s
                    break
    res = ref_functions(path, targets)
    for st in sorted(res):
        print("\n0x%x" % st)
        for lab in dict.fromkeys(res[st]):
            print("   <- %s" % lab[:120])


if __name__ == "__main__":
    main()
