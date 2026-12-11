#!/usr/bin/env python3
"""AppleSEPKeyStore (AKS) user-client external-method audit on 23E254.

Reproduces every static claim in
`root16e/findings/wave1_aks_userclient_2026-12-04.md`:

  * the `AppleKeyStoreUserClient` externalMethod override and its sole vtable
    chained-fixup pointer;
  * the per-action gate wrapper and the 163-entry selector dispatcher;
  * the full selector -> handler map and shared-handler groups;
  * the IOExternalMethodArguments field map used by AKS;
  * a per-selector census of arg-field touches, calls, memmove, and
    args-derived indexed stores;
  * the structureInput / structureOutput copy-path verdict.

Run:  cd /path/to/sptm-lab && python3 root16e/findings/data/wave1_aks_userclient.py
"""
import sys, struct, bisect, re
from collections import Counter, defaultdict

sys.path.insert(0, 'lab/kc')
import kext_func_diff as KF
import capstone

P = 'lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5'
KB = 0xfffffff007004000
data = open(P, 'rb').read()
regs = KF._regions(data)
TR = [r for r in regs if r[3] == 'com.apple.driver.AppleSEPKeyStore' and r[4] == '__text'][0]
f0, f1, va = TR[0], TR[1], TR[2]


def foff(x):
    return f0 + (x - va)


def w32(o):
    return struct.unpack_from('<I', data, o)[0]


md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

# --- entry anchors -------------------------------------------------------
EXTMETHOD = 0xfffffff0091c9870   # AppleKeyStoreUserClient::externalMethod
WRAPPER = 0xfffffff0091c00cc     # per-action gate callback (pacia key 0xbd41)
DISPATCH = 0xfffffff0091c0134    # selector dispatcher
TABLE = 0xfffffff0091c8508       # relative int32 table, 163 entries
TBASE = 0xfffffff0091c0224       # handler VA = TBASE + entry
ARGOFF = {0x20: 'scalarInput', 0x28: 'scalarInputCount', 0x30: 'structureInput',
          0x38: 'structureInputSize', 0x40: 'structureInputDescriptor',
          0x48: 'scalarOutput', 0x50: 'scalarOutputCount', 0x58: 'structureOutput',
          0x60: 'structureOutputSize', 0x68: 'structureOutputDescriptor',
          0x70: 'structureOutputDescriptorSize', 0x78: 'structureVariableOutputData'}
CALL_DESC = 0xfffffff0091b1420   # structureInputDescriptor -> 0x1000-capped OSData
CALL_INTERNAL = 0xfffffff0091bf680  # AppleKeyStore internal method dispatch
CALL_CTXFREE = 0xfffffff0091dc6f8
MEM = 0xfffffff00a658af0         # canonical memmove

starts = sorted({va + i for i in range(0, (f1 - f0) - 3, 4)
                 if w32(f0 + i) in (0xD503237F, 0xD503245F, 0xD503249F)})


def extent(h):
    i = bisect.bisect_right(starts, h) - 1
    s = starts[i] if i >= 0 else va
    n = starts[i + 1] if i + 1 < len(starts) else va + (f1 - f0)
    return s, min(n, h + 0x1000)


def main():
    print('AKS __text %#x size %#x' % (va, f1 - f0))
    # externalMethod: sole chained-fixup pointer (rebase low32 = target-KB)
    n8 = len(data) // 8
    import numpy as np
    q = np.frombuffer(data[:n8 * 8], dtype='<u8')
    lo32 = (q & np.uint64(0xffffffff)).astype(np.uint64)
    for tv, lbl in ((EXTMETHOD, 'externalMethod'), (WRAPPER, 'wrapper')):
        idx = np.nonzero(lo32 == np.uint64(tv - KB))[0]
        print('%-15s %#x fixup lo32 at %s' % (lbl, tv, [hex(int(i) * 8) for i in idx]))

    entries = [struct.unpack_from('<i', data, foff(TABLE) + 4 * i)[0] for i in range(163)]
    handlers = [TBASE + e for e in entries]
    cnt = Counter(handlers)
    print('selector table %#x base %#x  distinct handlers %d/163' % (TABLE, TBASE, len(cnt)))
    for h, c in cnt.most_common():
        if c > 1:
            print('  shared %#x <- %r' % (h, [i + 1 for i, hh in enumerate(handlers) if hh == h]))

    ins = [i for i in md.disasm(data[f0:f1], va) if i.id != 0]
    rx = re.compile(r'\[x19(?:, #(0x[0-9a-f]+))?\]')
    idx_stores = 0
    mem_in_handler = 0
    desc_sels, int_sels = set(), set()
    for i, h in enumerate(handlers):
        s, e = extent(h)
        fields = defaultdict(int)
        for k in ins:
            if not (s <= k.address < e):
                continue
            m = rx.search(k.op_str)
            if m and k.mnemonic.startswith(('ldr', 'str', 'ldur', 'stur', 'ldrb', 'strb', 'ldrsb', 'ldrh', 'strh', 'ldrsw')):
                off = int(m.group(1), 16) if m.group(1) else 0
                if off in ARGOFF:
                    fields[off] += 1
            if k.mnemonic == 'bl':
                if k.op_str == '#%#x' % MEM:
                    mem_in_handler += 1
                if k.op_str == '#%#x' % CALL_DESC:
                    desc_sels.add(i + 1)
                if k.op_str == '#%#x' % CALL_INTERNAL:
                    int_sels.add(i + 1)
            if (k.mnemonic.startswith('str') or k.mnemonic.startswith('stur')) and re.search(r'\[x\d+, x\d+', k.op_str):
                idx_stores += 1
        fs = ' '.join('%sx%d' % (ARGOFF[o], fields[o]) for o in sorted(fields))
        print('sel %3d %#x fields[%s]' % (i + 1, h, fs))
    print('selectors using structureInputDescriptor helper   : %d %s' % (len(desc_sels), sorted(desc_sels)))
    print('selectors calling internal dispatch 0x91bf680    : %d' % len(int_sels))
    print('args-derived indexed stores (str [xN,xM])        : %d' % idx_stores)
    print('memmove inside a handler extent                  : %d' % mem_in_handler)
    # all memmove sites
    mm = [k.address for k in ins if k.mnemonic == 'bl' and k.op_str == '#%#x' % MEM]
    print('memmove sites in __text (%d): %s' % (len(mm), [hex(a) for a in mm]))


if __name__ == '__main__':
    main()
