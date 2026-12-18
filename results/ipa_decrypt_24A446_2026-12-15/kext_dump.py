#!/usr/bin/env python3
"""
[INPUT]: the 24A446 fileset kernelcache via lab/kc/kcfileset.load_kernel, a kext
         name, and one or more VAs on the command line; raw struct parsing only.
[OUTPUT]: for each VA, the containing LC_FUNCTION_STARTS function disassembled
          to its next function boundary, with branch targets and ADRP+ADD/LDR
          string references annotated. Stops at the first `ret` unless --full.
[POS]: the disassembly reader for the IPA-decryption lane. iotext_inspect.py
       locates the sites; this tool renders them. Operand parsing uses the
       printed op_str, so it does not depend on Capstone's Python enum names,
       which differ between the 4.x and 5.x wheels.
"""
import re
import struct
import sys

sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')

import capstone                            # noqa: E402
from kcfileset import load_kernel          # noqa: E402
from funcstarts import decode as fs_decode  # noqa: E402

KC = '/path/to/sptm-lab/lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'
ADRP_RE = re.compile(r'^(x\d+), #(0x[0-9a-f]+)$')
ADD_RE = re.compile(r'^(x\d+), (x\d+), #(0x[0-9a-f]+)$')
LDR_RE = re.compile(r'^(x\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]$')
BR_RE = re.compile(r'^#(0x[0-9a-f]+)$')


def cstrings(k, data):
    out = {}
    sec = k.section('__TEXT', '__cstring')
    if not sec:
        return out
    va, sz, fo = sec[2], sec[3], sec[4]
    blob = data[fo:fo + sz]
    p = 0
    while p < len(blob):
        q = blob.find(b'\0', p)
        if q < 0:
            break
        if q > p:
            out[va + p] = blob[p:q].decode('utf-8', 'replace')
        p = q + 1
    return out


def main():
    kext = sys.argv[1]
    vaddrs = [int(a, 0) for a in sys.argv[2:] if not a.startswith('--')]
    full = '--full' in sys.argv
    allfns = '--all' in sys.argv

    data, ks = load_kernel(KC)
    k = ks[kext]
    text = None
    for seg, sn, addr, sz, fo in k.sections:
        if sn == '__text':
            text = (addr, sz, fo)
    tva, tsz, tfo = text
    _nm, _tb, starts = fs_decode(data, kext)
    starts = sorted(starts)
    strs = cstrings(k, data)

    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

    def containing(a):
        lo = None
        for s in starts:
            if s <= a:
                lo = s
            else:
                return lo
        return lo

    if allfns:
        vaddrs = list(starts)
    for target in vaddrs:
        fstart = containing(target)
        nxt = next((s for s in starts if s > fstart), fstart + 0x400)
        print(f'\n===== va {target:#x} in function {fstart:#x} (next {nxt:#x}) =====')
        off = k.va_to_off(fstart)
        code = data[off:off + (nxt - fstart)]
        adrp = {}
        for ins in md.disasm(code, fstart):
            note = ''
            ops = ins.op_str
            m = ADRP_RE.match(ops)
            if ins.mnemonic == 'adrp' and m:
                adrp[m.group(1)] = int(m.group(2), 16)
            elif ins.mnemonic in ('add', 'sub') and ADD_RE.match(ops):
                g = ADD_RE.match(ops)
                base = adrp.get(g.group(2))
                if base is not None:
                    imm = int(g.group(3), 16)
                    va = base + imm if ins.mnemonic == 'add' else base - imm
                    if va in strs:
                        note = f'   ; "{strs[va]}"'
                    else:
                        note = f'   ; {va:#x}'
                        adrp.setdefault(g.group(1), va)
            elif ins.mnemonic == 'ldr' and LDR_RE.match(ops):
                g = LDR_RE.match(ops)
                base = adrp.get(g.group(2))
                if base is not None:
                    imm = int(g.group(3), 16) if g.group(3) else 0
                    va = base + imm
                    if va in strs:
                        note = f'   ; "{strs[va]}"'
                    else:
                        note = f'   ; {va:#x}'
            elif ins.mnemonic in ('bl', 'b', 'b.eq', 'b.ne', 'b.lo', 'b.hi',
                                  'b.ls', 'b.gt', 'b.le', 'cbz', 'cbnz',
                                  'tbz', 'tbnz'):
                m2 = BR_RE.search(ops)
                if m2:
                    t = int(m2.group(1), 16)
                    tgt = containing(t)
                    if tgt is not None and tgt <= t < tgt + 0x1000:
                        note = f'   ; fn+{t - tgt:#x}' if t != tgt else '   ; fn'
                    else:
                        note = f'   ; {t:#x}'
            print(f'{ins.address:#018x}  {ins.mnemonic:9s} {ops}{note}')
            if not full and ins.mnemonic in ('ret', 'retab', 'retaa'):
                break


if __name__ == '__main__':
    main()
