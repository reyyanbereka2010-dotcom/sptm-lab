#!/usr/bin/env python3
"""Reachable validate-then-re-read window scan (sub_reachable_window, 2026-11-29).

For a set of kexts (ones whose user clients answered on device), find every
call site (direct or through a chained-fixup import stub) to the OSString /
OSUnserialize / OSSymbol / strnlen family, attribute it to its enclosing
function via LC_FUNCTION_STARTS, and BFS reachability from that kext's
user-client dispatch roots over direct bl/b edges.

Stub resolution: a kext's external call goes through a local stub

    adrp xR, page; [add xR,xR,#imm;] ldr x16,[xR,#imm2]; braa x16, xR

with the slot word = BASE + (word & 0xffffffff), BASE = 0xfffffff007004000
(chained fixups).  Mirrors lab/kc/resolve_stub.py.

Usage: ~/pwnenv/bin/python lab/kc/reachwin_scan.py [kext ...]
"""
import bisect
import json
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)

from kext_callers import kext_regions                      # noqa: E402
from funcstarts import decode as fstarts_decode            # noqa: E402
from arm64_sweep import disasm_all                         # noqa: E402

KERNEL = os.environ.get(
    'KC', '/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed')
SYMS = KERNEL.replace('.decompressed', '.decompressed.symbols.json')
BASE = 0xFFFF_FFF0_0700_4000

# parser / string family (verified VAs, sub_read_twice_2026-11-29.md)
PARSERS = {
    0xfffffff00a8f2414: 'OSString::withCString(factory)',
    0xfffffff00a8f1464: 'OSString::init(strnlen 0x3fffe)',
    0xfffffff00a8f13c4: 'OSString NoCopy init',
    0xfffffff00a8f2264: 'OSString::initWithStringOfLength',
    0xfffffff00a8f44f8: 'OSSymbol::withCString',
    0xfffffff00a8f8680: 'OSUnserializeXML(text,1arg)',
    0xfffffff00a8f8968: 'OSUnserializeXML(dispatcher)',
    0xfffffff00a8f9908: 'OSSerializeBinary(parser)',
    0xfffffff00a1f54a0: 'strnlen',
    0xfffffff00a1f5550: 'strlen',
}
# extended watch: copy/compare primitives (need manual review, noisy)
WATCH = {
    0xfffffff00aa9451c: 'strcmp',
    0xfffffff00aa84d30: 'memcpy',
    0xfffffff00a8be478: 'OSData::withBytes',
    0xfffffff00a8be3f0: 'OSData::initWithBytes',
    0xfffffff00a8f0e30: 'string helpers?(0xa8f0e30)',
}
ALL = dict(PARSERS)
ALL.update(WATCH)

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

BL = 0x94000000
B = 0x14000000


def main():
    kexts = sys.argv[1:] or [
        'com.apple.iokit.IOSurface',
        'com.apple.iokit.IOMobileGraphicsFamily',
        'com.apple.iokit.IOMobileGraphicsFamily-DCP',
        'com.apple.driver.AppleSEPKeyStore',
        'com.apple.driver.AppleJPEGDriver',
        'com.apple.driver.AppleH11ANEInterface',
        'com.apple.driver.AppleMobileDispH14P-DCP',
    ]
    data = open(KERNEL, 'rb').read()
    regions = kext_regions(data)
    symj = json.load(open(SYMS))
    saddrs = sorted(int(a) for a in symj)
    stimes = sorted(int(a) for a in symj)

    def near(va):
        i = bisect.bisect_right(saddrs, va) - 1
        return symj[str(saddrs[i])] + (f'+{va-saddrs[i]:#x}' if i >= 0 and va != saddrs[i] else '')

    for kname in kexts:
        print('=' * 100)
        print('KEXT', kname)
        kr = [(f0, f1, va, sn) for f0, f1, va, kn, sn in regions if kn == kname]
        if not kr:
            print('  (no regions)')
            continue
        try:
            _nm, tbase, starts = fstarts_decode(data, kname)
        except SystemExit:
            starts = []
        sset = set(starts)
        sa = sorted(sset)

        def fn_of(va):
            i = bisect.bisect_right(sa, va) - 1
            return sa[i] if i >= 0 else None

        # ---- stub map -----------------------------------------------------
        stubmap = {}
        for f0, f1, va0, sn in kr:
            if not (sn.startswith('__text') or 'stub' in sn):
                continue
            code = data[f0:f1]
            ins = list(disasm_all(MD, code, va0))
            for i, x in enumerate(ins):
                if x.mnemonic == 'braa':
                    ops = [o.strip() for o in x.op_str.split(',')]
                    if len(ops) != 2 or ops[0] != 'x16':
                        continue
                    R = ops[1]
                    if i < 2:
                        continue
                    ldr, prev = ins[i - 1], ins[i - 2]
                    if not (ldr.mnemonic == 'ldr' and ldr.op_str.startswith('x16, [')):
                        continue
                    mm = ldr.op_str[ldr.op_str.index('[') + 1:]
                    R = mm.split(']')[0].split(',')[0].strip()
                    imm = 0
                    mm2 = re.search(r'#(0x[0-9a-fA-F]+)', ldr.op_str)
                    if mm2:
                        imm = int(mm2.group(1), 16)
                    slot = None
                    entry = None
                    if prev.mnemonic == 'adrp' and prev.op_str.startswith(R + ','):
                        slot = int(prev.op_str.split('#')[1], 16) + imm
                        entry = prev.address
                    elif prev.mnemonic == 'add' and prev.op_str.startswith(R + ',') and i >= 3 and ins[i - 3].mnemonic == 'adrp' and ins[i - 3].op_str.startswith(R + ','):
                        page = int(ins[i - 3].op_str.split('#')[1], 16)
                        mm3 = re.search(r'#(0x[0-9a-fA-F]+)', prev.op_str)
                        slot = page + (int(mm3.group(1), 16) if mm3 else 0) + imm
                        entry = ins[i - 3].address
                    if slot is None:
                        continue
                    # slot -> file offset
                    for g0, g1, gva, gsn in kr:
                        if gva <= slot < gva + (g1 - g0):
                            w = struct.unpack_from('<Q', data, g0 + (slot - gva))[0]
                            t = BASE + (w & 0xFFFFFFFF) if w else 0
                            if t:
                                stubmap[entry] = t
                            break
        # ---- call sites ----------------------------------------------------
        calls = []   # (pc, kind, target)
        for f0, f1, va0, sn in kr:
            if '__text' not in sn:
                continue
            n = (f1 - f0) // 4
            words = struct.unpack_from(f'<{n}I', data, f0)
            for i, w in enumerate(words):
                op = w & 0xFC000000
                if op not in (BL, B):
                    continue
                off = w & 0x03FFFFFF
                if off & 0x02000000:
                    off -= 0x04000000
                pc = va0 + i * 4
                tgt = pc + (off << 2)
                calls.append((pc, 'bl' if op == BL else 'b', tgt))
        # annotate calls whose (stub-resolved) target is in ALL
        hits = []
        for pc, kind, tgt in calls:
            real = stubmap.get(tgt, tgt)
            if real in ALL:
                hits.append((pc, kind, tgt, real, fn_of(pc)))
        nhits = {}
        for pc, kind, tgt, real, f in hits:
            nhits.setdefault(f, []).append((pc, real))
        print(f'  stubs resolved: {len(stubmap)}; bl/b: {len(calls)}; parser-family hit sites: {len(hits)}')
        for f in sorted(nhits, key=lambda z: (z is None, z)):
            print(f'    fn {hex(f) if f is not None else f}:')
            for pc, real in nhits[f]:
                print(f'      {pc:#x} -> {real:#x} {ALL[real]}')

        # ---- BFS from roots ----------------------------------------------
        roots = set()
        cens = os.path.join(HERE, '..', '..', 'results',
                            'kctriage_0x18_2026-11-15',
                            'kctriage_all_24A446_0x18_validated.json')
        if os.path.exists(cens):
            cj = json.load(open(cens))
            for t in cj['tables']:
                if t['kext'] == kname:
                    for e in t['entries']:
                        roots.add(e['fn'])
        if kname == 'com.apple.driver.AppleSEPKeyStore':
            # decode dispatcher jump table 0x9174d30 (base 0x916c868)
            for sel in range(1, 0xAA):
                fo = off_of(data, regions, 0xfffffff009174d30 + (sel - 1) * 4)
                if fo is None:
                    continue
                v = struct.unpack_from('<i', data, fo)[0]
                roots.add((0xfffffff00916c868 + v) & 0xFFFFFFFFFFFFFFFF)
            roots.add(0xfffffff00916c978)      # sel 0 pre-table
            roots.add(0xfffffff00916c778)      # gate action
            roots.add(0xfffffff00917619c)      # externalMethod
        if kname == 'com.apple.iokit.IOSurface':
            roots.add(0xfffffff009c62e90)      # sel10 worker (self-check)
        if os.environ.get('REACHWIN_ROOTS'):
            roots = {int(x, 16) for x in os.environ['REACHWIN_ROOTS'].split(',')}
        roots = {r for r in roots if r in sset}
        # internal edge index
        adj = {}
        for pc, kind, tgt in calls:
            if tgt in stubmap:
                continue
            f = fn_of(pc)
            if f is None or tgt not in sset:
                continue
            adj.setdefault(f, set()).add(tgt)
        seen = set()
        stack = list(roots)
        while stack:
            f = stack.pop()
            if f in seen:
                continue
            seen.add(f)
            for g in adj.get(f, ()):
                if g not in seen:
                    stack.append(g)
        print(f'  roots={len(roots)} reachable fns={len(seen)}')
        if os.environ.get('REACHWIN_DUMP'):
            print('  REACHABLE-SET: ' + ' '.join(hex(x) for x in sorted(seen)))
        for f in sorted(nhits, key=lambda z: (z is None, z)):
            if f in seen:
                print(f'  *** REACHABLE hit fn {hex(f) if f else f}: ' +
                      ', '.join(f'{pc:#x}->{r:#x}' for pc, r in nhits[f]))
            elif f is not None:
                print(f'  (hit fn {f:#x} NOT reached from roots)')

    return 0


def off_of(data, regions, va):
    for f0, f1, rva, kn, sn in regions:
        if rva <= va < rva + (f1 - f0):
            return f0 + (va - rva)
    return None


if __name__ == '__main__':
    sys.exit(main())
