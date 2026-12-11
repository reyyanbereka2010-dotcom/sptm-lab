#!/usr/bin/env python3
"""Reverse callers of VAs inside one kext, with stub resolution + fn attribution.

Usage: reachwin_callers.py <kext> <va> [<va> ...]
"""
import bisect
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
from kext_callers import kext_regions          # noqa: E402
from funcstarts import decode as fstarts_decode  # noqa: E402
from arm64_sweep import disasm_all             # noqa: E402

KERNEL = '/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed'
BASE = 0xFFFF_FFF0_0700_4000
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def main():
    kname = sys.argv[1]
    targets = {int(x, 16) for x in sys.argv[2:]}
    data = open(KERNEL, 'rb').read()
    regions = kext_regions(data)
    kr = [(f0, f1, va, sn) for f0, f1, va, n, sn in regions if n == kname]
    try:
        _nm, tb, starts = fstarts_decode(data, kname)
    except SystemExit:
        starts = []
    sa = sorted(set(starts))

    def fn_of(va):
        i = bisect.bisect_right(sa, va) - 1
        return sa[i] if i >= 0 else None

    # stub map
    stubmap = {}
    for f0, f1, va0, sn in kr:
        if not (sn.startswith('__text') or 'stub' in sn):
            continue
        ins = list(disasm_all(MD, data[f0:f1], va0))
        for i, x in enumerate(ins):
            if x.mnemonic != 'braa':
                continue
            ops = [o.strip() for o in x.op_str.split(',')]
            if len(ops) != 2 or ops[0] != 'x16' or i < 2:
                continue
            ldr, prev = ins[i - 1], ins[i - 2]
            if not (ldr.mnemonic == 'ldr' and ldr.op_str.startswith('x16, [')):
                continue
            mm = ldr.op_str[ldr.op_str.index('[') + 1:]
            R = mm.split(']')[0].split(',')[0].strip()
            imm = 0
            m2 = re.search(r'#(0x[0-9a-fA-F]+)', ldr.op_str)
            if m2:
                imm = int(m2.group(1), 16)
            slot = entry = None
            if prev.mnemonic == 'adrp' and prev.op_str.startswith(R + ','):
                slot = int(prev.op_str.split('#')[1], 16) + imm
                entry = prev.address
            elif prev.mnemonic == 'add' and prev.op_str.startswith(R + ',') and i >= 3 and ins[i - 3].mnemonic == 'adrp' and ins[i - 3].op_str.startswith(R + ','):
                page = int(ins[i - 3].op_str.split('#')[1], 16)
                m3 = re.search(r'#(0x[0-9a-fA-F]+)', prev.op_str)
                slot = page + (int(m3.group(1), 16) if m3 else 0) + imm
                entry = ins[i - 3].address
            if slot is None:
                continue
            for g0, g1, gva, gsn in kr:
                if gva <= slot < gva + (g1 - g0):
                    w = struct.unpack_from('<Q', data, g0 + (slot - gva))[0]
                    t = BASE + (w & 0xFFFFFFFF) if w else 0
                    if t:
                        stubmap[entry] = t
                    break

    # calls
    for f0, f1, va0, sn in kr:
        if not (sn.startswith('__text') or 'stub' in sn):
            continue
        n = (f1 - f0) // 4
        words = struct.unpack_from(f'<{n}I', data, f0)
        for i, w in enumerate(words):
            op = w & 0xFC000000
            if op not in (0x94000000, 0x14000000):
                continue
            off = w & 0x03FFFFFF
            if off & 0x02000000:
                off -= 0x04000000
            pc = va0 + i * 4
            tgt = pc + (off << 2)
            real = stubmap.get(tgt, tgt)
            if real in targets or tgt in targets:
                print(f'  {pc:#x} ({sn}) -> {tgt:#x}' +
                      (f' [stub->{real:#x}]' if real != tgt else '') +
                      f'  in fn {hex(fn_of(pc)) if fn_of(pc) else "?"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
