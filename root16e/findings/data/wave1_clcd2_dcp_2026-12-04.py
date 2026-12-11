#!/usr/bin/env python3
"""Dump the 23E254 AppleCLCD2/IOMobileGraphicsFamily IOExternalMethod dispatch
table and, for every non-default handler, list its direct `bl` call targets and
any store whose base is a caller scalar (none expected).

Table (verified from the in-kext dispatcher 0xfffffff009d53a44, which computes
`x8 = selector * 0x18` with `mov w8,#0x18; umull x8,w21,w8` and indexes the
base `0xfffffff0081359b8`):

    entry stride 0x18:
      +0x00 u64  handler VA   (chained rebase tag 0x8030bcad, low32 = VA-KB)
      +0x08 u32  checkScalarInputCount
      +0x0c u32  checkStructureInputSize
      +0x10 u32  checkScalarOutputCount
      +0x14 u32  checkStructureOutputSize
"""
import sys
sys.path.insert(0, 'lab/kc')
import kext_func_diff as KF
from arm64_sweep import disasm_all

KC = 'lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5'
TBL = 0xfffffff0081359b8
DEFAULT = 0xfffffff009d557d4
STRIDE = 0x18
NSEL = 0x5d                    # dispatcher: cmp w1,#0x5c ; b.ls  => 0..0x5c
KB = 0xFFFF_FFF0_0700_4000

data = open(KC, 'rb').read()
regs = KF._regions(data)


def foff_of(va):
    for f0, f1, b, kn, sn in regs:
        if b <= va < b + (f1 - f0):
            return f0 + (va - b)
    return None


fo = foff_of(TBL)
print(f'table {TBL:#x}  fileoff {fo:#x}  stride {STRIDE:#x}  slots {NSEL}')
entries = []
for i in range(NSEL):
    off = fo + i * STRIDE
    w = int.from_bytes(data[off:off + 8], 'little')
    t = KB + (w & 0xFFFFFFFF)
    si = int.from_bytes(data[off + 8:off + 0xc], 'little')
    st = int.from_bytes(data[off + 0xc:off + 0x10], 'little')
    so = int.from_bytes(data[off + 0x10:off + 0x14], 'little')
    sos = int.from_bytes(data[off + 0x14:off + 0x18], 'little')
    tag = 'DEFAULT' if t == DEFAULT else ('NULL' if t == KB else '')
    entries.append((i, t, si, st, so, sos, tag))
    print(f'  idx {i:2d} {t:#x} si={si:#x} st={st:#x} so={so:#x} sos={sos:#x} {tag}')

print('\n-- handler call targets (non-default) --')
for i, t, si, st, so, sos, tag in entries:
    if tag or t == DEFAULT:
        continue
    f = foff_of(t)
    if f is None:
        continue
    ins = list(disasm_all(KF.MD, data[f:f + 4 * 160], t))
    calls = []
    store_scalar = []
    scal = set()
    for x in ins:
        if x.mnemonic in ('ret', 'retab'):
            break
        if x.mnemonic == 'bl' and x.operands:
            calls.append(x.operands[0].imm & 0xFFFFFFFFFFFFFFFF)
        op = x.operands
        if x.mnemonic == 'ldr' and len(op) == 2 and op[1].type == 3 \
           and op[1].mem.base and x.reg_name(op[1].mem.base) == 'x2' \
           and op[1].mem.disp == 0x20:
            scal.add(x.reg_name(op[0].reg))
        if x.mnemonic in ('str', 'stp') and op and op[0].type == 3 and op[0].mem.base:
            b = x.reg_name(op[0].mem.base)
            if b in scal:
                store_scalar.append(x.address)
    cc = ' '.join(f'{c:#x}' for c in dict.fromkeys(calls))
    print(f'  sel {i:2d} {t:#x}: calls[{cc}]' + (' SCALAR-BASE-STORE!' if store_scalar else ''))
