#!/usr/bin/env python3
"""Global IOExternalMethodDispatch finder.

An IOExternalMethodDispatch entry is 0x18 bytes:
    [0] IOExternalMethodAction fn;      (auth/chained-fixup pointer)
    [1] uint32 checkScalarInputCount;
    [2] uint32 checkStructureInputSize;
    [3] uint32 checkScalarOutputCount;
    [4] uint32 checkStructureOutputSize;
So at qword boundaries the pattern is: ptr, (lo=scalarIn, hi=structIn), (lo=scalarOut, hi=structOut).
A valid table is a run of >=MIN entries where:
  * every entry's qword[0] is a chained-fixup pointer (bit63 set) whose
    low32 decodes into the SAME kext's __text;
  * the four 32-bit count fields are each < MAXC.
We scan every kext's __const / __DATA_CONST / __data.
"""
import sys, struct, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions

B = 0xfffffff007004000
data = open('kernel-24A446.decompressed', 'rb').read()
regs = kext_regions(data)
MAXC = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x10000
MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 6

kexts = collections.defaultdict(list)
for f0, f1, sva, kn, sn in regs:
    kexts[kn].append((f0, f1, sva, sn))

def text_ranges(kn):
    return [(sva, sva + (f1 - f0)) for f0, f1, sva, sn in kexts[kn] if sn == '__text']

global_text = []
for kn in kexts:
    for lo, hi in text_ranges(kn):
        global_text.append((lo, hi, kn))

def text_kext(va):
    for lo, hi, kn in global_text:
        if lo <= va < hi:
            return kn
    return None

out = []
for kn in kexts:
    for f0, f1, sva, sn in kexts[kn]:
        if sn not in ('__const', '__DATA_CONST', '__data'):
            continue
        n = (f1 - f0) // 8
        words = struct.unpack_from(f'<{n}Q', data, f0)
        i = 0
        while i + 3 <= n:
            w = words[i]
            if not (w >> 63):
                i += 1; continue
            tgt = B + (w & 0xffffffff)
            tk = text_kext(tgt)
            if tk != kn:
                i += 1; continue
            run = []
            j = i
            while j + 3 <= n:
                w0 = words[j]
                if not (w0 >> 63): break
                t = B + (w0 & 0xffffffff)
                if text_kext(t) != kn: break
                si = words[j + 1] & 0xffffffff
                ssz = words[j + 1] >> 32
                so = words[j + 2] & 0xffffffff
                ssz2 = words[j + 2] >> 32
                if max(si, ssz, so, ssz2) >= MAXC: break
                run.append((sva + j * 8, t, si, ssz, so, ssz2))
                j += 3
            if len(run) >= MIN:
                out.append((kn, sn, sva + i * 8, run))
                i = j
            else:
                i += 1

print(f'# {len(out)} candidate dispatch tables (MAXC={MAXC:#x} MIN={MIN})')
for kn, sn, va, run in out:
    print(f'== {kn} {sn} @ {va:#x}  entries={len(run)}')
    for k, (a, t, si, ssz, so, ssz2) in enumerate(run[:24]):
        print(f'   [{k:2d}] {a:#x} fn={t:#x}  scalarIn={si} structIn={ssz:#x} scalarOut={so} structOut={ssz2:#x}')
