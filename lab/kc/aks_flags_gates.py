#!/usr/bin/env python3
"""Extract per-selector: shape gates (ldr arg-field + cmp + branch), client-flag
bit tests ([x22,#0xf0]/[x22,#0xf8] + tbz/tbnz), w24 return deltas, and
map every interesting dispatcher block to the selectors that reach it.
Also finds writers of the client flag fields and the functions around the
NotPrivileged/NotPermitted materialisations.
"""
import sys, json, bisect, collections, re, struct
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import arm64_cfg
import capstone
from funcstarts import decode as fs_decode

PATH = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(PATH)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']

nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)
i = bisect.bisect_left(starts, 0xfffffff00916c778)
DISP_START, DISP_END = starts[i], starts[i + 1]

offs = struct.unpack_from('<%di' % 0xa9, data, {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}['__text'][2] + (0xfffffff009174d30 - t0))
sel_tgt = {k + 1: 0xfffffff00916c868 + offs[k] for k in range(0xa9)}
sel_tgt[0] = 0xfffffff00916c978

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
order, blocks = arm64_cfg.build(insns, DISP_START, DISP_END)

def block_of(a):
    return arm64_cfg.block_of(order, a)

# reverse map: block -> set of selectors reaching it
reach = {}
allc = collections.Counter()
for s, t in sel_tgt.items():
    b = block_of(t)
    r = arm64_cfg.reachable_from(order, blocks, b)
    reach[s] = r
    for x in r:
        allc[x] += 1
blocks_to_sels = collections.defaultdict(set)
for s, r in reach.items():
    for x in r:
        blocks_to_sels[x].add(s)

def sels_of_block(a):
    return tuple(sorted(blocks_to_sels.get(block_of(a), ())))

def fn_name(a):
    j = bisect.bisect_right(starts, a) - 1
    return f'fn@{starts[j]:#x}+{a-starts[j]:#x}'

out = []
# ---- scan dispatcher for flag tests and w24 deltas and shape gates
flag_tests = []   # (addr, reg_off, bit, kind, block)
for ins in insns:
    if not (DISP_START <= ins.address < DISP_END):
        continue
    m, o = ins.mnemonic, ins.op_str
    if m == 'ldrh' and ('[x22, #0xf0]' in o or '[x22, #0xf8]' in o or '[x22, #0xf2]' in o or '[x22, #0xfa]' in o):
        flag_tests.append(ins.address)
    if m in ('tbnz', 'tbz'):
        flag_tests.append(ins.address)

# better: pair ldrh [x22,#0xf0/f8] with following tbnz/tbz
pairs = []
for k, ins in enumerate(insns):
    if not (DISP_START <= ins.address < DISP_END):
        continue
    if ins.mnemonic == 'ldrh' and re.search(r'\[x22, #0xf[08]\]', ins.op_str):
        reg = ins.op_str.split(',')[0]
        for nx in insns[k + 1:k + 5]:
            if nx.mnemonic in ('tbnz', 'tbz') and nx.op_str.startswith(reg):
                bit = int(nx.op_str.split(',')[1].strip().lstrip('#'), 0)
                kind = 'set' if nx.mnemonic == 'tbnz' else 'clear'
                pairs.append((ins.address, nx.address, '#0xf0' if '0xf0' in ins.op_str else '#0xf8', bit, kind, sels_of_block(ins.address), fn_name(nx.address)))
                break
            if nx.mnemonic in ('add', 'sub', 'and', 'lsr', 'ubfx', 'mov'):
                pass  # allow shifts/masks between
print('=== client-flag tests (this+0xf0/f8) in dispatcher, block->selectors ===')
for p in sorted(set(pairs)):
    print(f'  {p[0]:#x} -> tst{p[2]} bit {p[3]} ({p[4]}) sels={p[5]}')

# ---- w24 deltas
print('\n=== add w24, w20, #imm sites and block->selectors ===')
seen = set()
for ins in insns:
    if DISP_START <= ins.address < DISP_END and ins.mnemonic == 'add' and ins.op_str.startswith('w24, w20'):
        key = (ins.address, ins.op_str)
        if key in seen:
            continue
        seen.add(key)
        print(f'  {ins.address:#x} {ins.op_str} sels={sels_of_block(ins.address)}')

# ---- shape gates: ldr wX,[x19,#off] then cmp wX,#imm then branch
print('\n=== shape gates (arg-field compare) with branch and selectors ===')
gates = []
for k, ins in enumerate(insns):
    if not (DISP_START <= ins.address < DISP_END):
        continue
    if ins.mnemonic == 'ldr' and '[x19, #0x' in ins.op_str:
        mm = re.search(r'#0x([0-9a-f]+)\]', ins.op_str)
        if not mm:
            continue
        off = int(mm.group(1), 16)
        if off not in (0x28, 0x38, 0x50, 0x60, 0x70):
            continue
        reg = ins.op_str.split(',')[0].strip()
        for nx in insns[k + 1:k + 4]:
            if nx.mnemonic in ('cmp', 'subs') and nx.op_str.startswith(reg):
                val = nx.op_str.split('#')[1]
                br = insns[k + 2] if k + 2 < len(insns) else None
                # find next cond branch within 3
                brn = None
                for b2 in insns[k + 1:k + 4]:
                    if b2.mnemonic.startswith('b.') or b2.mnemonic in ('cbz', 'cbnz'):
                        brn = f'{b2.mnemonic} {b2.op_str}'
                        break
                gates.append((ins.address, hex(off), reg, val, brn, sels_of_block(ins.address)))
                break
for g in sorted(set(gates)):
    print(f'  {g[0]:#x} ldr [{g[1]}] cmp #{g[3]}  {g[4]}  sels={g[5]}')

# ---- writers of client flags
print('\n=== strh/str writers of [x?, #0xf0]/[#0xf8] in whole kext ===')
for ins in insns:
    if ins.mnemonic in ('strh', 'str') and re.search(r'\[x\d+, #0xf[08]\]', ins.op_str):
        print(f'  {ins.address:#x} {ins.mnemonic} {ins.op_str}  {fn_name(ins.address)}')

# ---- enclosing functions of the privilege constants
print('\n=== enclosing function of code materialisations ===')
for va in (0xfffffff009162f00, 0xfffffff00918c29c, 0xfffffff009176098):
    j = bisect.bisect_right(starts, va) - 1
    print(f'  {va:#x} -> {fn_name(va)}')
