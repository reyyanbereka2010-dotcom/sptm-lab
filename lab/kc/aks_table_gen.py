#!/usr/bin/env python3
"""Generate the full AppleSEPKeyStore selector table (24A446) as markdown.

Sources (all recomputed here):
  - jump table decode (sel -> entry VA + handler VA)
  - shape gates (ldr [x19,#0x28/#0x50] + cmp + branch) with selectors
  - client-entitlement-bit tests ([x22,#0xf0] + tbz/tbnz)
  - entitlement-string checks (bl 0x167f90) with resolved string
  - op-policy calls (bl 0x916bca8, w1=op)
  - blob/out helper consumption (CFG reach) - from census JSON if present
Output: results/_aks_selector_table_24A446.md
"""
import sys, json, bisect, collections, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import arm64_cfg
import capstone
from funcstarts import decode as fs_decode

data, ks = load_kernel('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed')
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)
i = bisect.bisect_left(starts, 0xfffffff00916c778)
DISP_START, DISP_END = starts[i], starts[i + 1]

offs = struct.unpack_from('<%di' % 0xa9, data, tfo + (0xfffffff009174d30 - t0))
sel_tgt = {k + 1: 0xfffffff00916c868 + offs[k] for k in range(0xa9)}
sel_tgt[0] = 0xfffffff00916c978

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
order, blocks = arm64_cfg.build(insns, DISP_START, DISP_END)

reach = {}
btos = collections.defaultdict(set)
for s, t in sel_tgt.items():
    r = arm64_cfg.reachable_from(order, blocks, arm64_cfg.block_of(order, t))
    reach[s] = r
    for x in r:
        btos[x].add(s)

def sels_at(a):
    return set(btos.get(arm64_cfg.block_of(order, a), ()))

cr = [(a, sz, fo) for seg, sn, a, sz, fo in kk.sections if sn == '__cstring'][0]

def cstr(va):
    a, sz, fo = cr
    if not (a <= va < a + sz):
        return None
    o = fo + (va - a)
    e = data.index(b'\x00', o)
    return data[o:e].decode('latin1')

def imm(ins):
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_IMM:
            return op.imm & 0xffffffffffffffff
    return None

# --- collect facts per selector
shape = collections.defaultdict(list)     # sel -> ['si==3','so==0']
flagbits = collections.defaultdict(list)  # sel -> ['f0.bit10(set)']
ents = collections.defaultdict(set)       # sel -> {string}
ops = collections.defaultdict(set)        # sel -> {op}
tails = collections.defaultdict(set)      # sel -> {handler VA}

for k, ins in enumerate(insns):
    a = ins.address
    if not (DISP_START <= a < DISP_END):
        continue
    sels = sels_at(a)
    if not sels:
        continue
    if ins.mnemonic == 'ldr' and '[x19, #0x' in ins.op_str:
        m = re.search(r'#0x([0-9a-f]+)\]', ins.op_str)
        off = int(m.group(1), 16)
        if off in (0x28, 0x50, 0x60):
            reg = ins.op_str.split(',')[0].strip()
            nxt = insns[k + 1] if k + 1 < len(insns) else None
            nxt2 = insns[k + 2] if k + 2 < len(insns) else None
            if nxt and nxt.mnemonic == 'cmp' and nxt.op_str.startswith(reg):
                val = nxt.op_str.split('#')[-1]
                # find following branch among nxt2 or nxt3
                for cand in (nxt2, insns[k + 3] if k + 3 < len(insns) else None):
                    if cand is None:
                        continue
                    if cand.mnemonic.startswith('b.') or cand.mnemonic in ('cbz', 'cbnz'):
                        tgtv = imm(cand)
                        kind = 'req' if ('ne' in cand.mnemonic or 'hi' in cand.mnemonic or 'eq' not in cand.mnemonic) else 'req'
                        field = {0x28: 'si', 0x50: 'so', 0x60: 'sto'}[off]
                        shape_ok = True
                        # predicate: b.eq -> "requires =="; b.ne -> "requires !="
                        if cand.mnemonic == 'b.eq':
                            txt = f'{field}=={val}'
                        elif cand.mnemonic == 'b.ne':
                            txt = f'{field}=={val}'
                        elif cand.mnemonic.startswith('b.'):
                            txt = f'{field}{cand.mnemonic[1:]}{val}'
                        elif cand.mnemonic == 'cbnz':
                            txt = f'{field}=={val}'
                        else:
                            txt = f'{field}?{val}'
                        for s in sels:
                            if txt not in shape[s]:
                                shape[s].append(txt)
                        break
    if ins.mnemonic == 'ldrh' and '[x22, #0xf0]' in ins.op_str:
        reg = ins.op_str.split(',')[0]
        for nx in insns[k + 1:k + 5]:
            if nx.mnemonic in ('tbnz', 'tbz') and nx.op_str.startswith(reg):
                bit = int(nx.op_str.split(',')[1].strip().lstrip('#'), 0)
                for s in sels:
                    t = f'f0.{bit}'
                    if t not in flagbits[s]:
                        flagbits[s].append(t)
                break
    if ins.mnemonic == 'bl' and imm(ins) == 0xfffffff009167f90:
        s_va = None
        for j in range(k - 6, k):
            if insns[j].mnemonic == 'add' and insns[j].op_str.startswith('x0, x0'):
                try:
                    o2 = int(insns[j].op_str.split('#')[1], 0)
                except Exception:
                    o2 = 0
                for mm in range(j - 4, j):
                    if insns[mm].mnemonic == 'adrp' and insns[mm].op_str.startswith('x0'):
                        s_va = (insns[mm].operands[1].imm & 0xffffffffffffffff) + o2
                        break
                break
        st = cstr(s_va) if s_va else None
        if st:
            for s in sels:
                ents[s].add(st)
    if ins.mnemonic == 'bl' and imm(ins) == 0xfffffff00916bca8:
        op = None
        for j in range(k - 1, k - 8, -1):
            if insns[j].mnemonic == 'mov' and insns[j].op_str.startswith('w1'):
                op = insns[j].op_str.split('#')[-1]
                break
        for s in sels:
            ops[s].add(op)

# handler tail targets (bl/b outside dispatcher that are not known helpers)
HELPERS = {0xfffffff00915c5a8, 0xfffffff00915c6b8, 0xfffffff00915c7a4,
           0xfffffff00915c8b8, 0xfffffff00916bca8, 0xfffffff009167f90,
           0xfffffff00916ad30, 0xfffffff00916bca8, 0xfffffff00915c6b8}
for k, ins in enumerate(insns):
    a = ins.address
    if not (DISP_START <= a < DISP_END):
        continue
    if ins.mnemonic in ('bl', 'b'):
        t = imm(ins)
        if t is None or (DISP_START <= t < DISP_END):
            continue
        for s in sels_at(a):
            tails[s].add(t)

census = {}
try:
    census = json.load(open('/path/to/sptm-lab/results/_aks_cfg_census_24A446.json'))
except Exception:
    pass

# --- emit markdown
lines = []
lines.append('| sel | entry VA | handler VA | shape gate | ent bit | ent string | op | I/O | first tails (handlers) |')
lines.append('|----:|----------|-----------|-----------|---------|-----------|----|-----|------------------------|')
for s in range(0, 0xaa):
    t = sel_tgt.get(s)
    entry = f'{0xfffffff009174d30 + (s-1)*4:#x}' if s >= 1 else 'pre-table'
    if t is None:
        lines.append(f'| {s} | {entry} | - | - | - | - | - | - | - |')
        continue
    sh = ', '.join(sorted(set(shape[s]))) or '-'
    fb = ','.join(sorted(set(flagbits[s]), key=lambda x: int(x.split('.')[1]))) or '-'
    es = '; '.join(sorted(ents[s])) or '-'
    op = ','.join(sorted(o for o in ops[s] if o)) or '-'
    io = []
    if census.get(str(s), {}).get('blob'):
        io.append('BLOB')
    if census.get(str(s), {}).get('out'):
        io.append('OUT')
    # hard reject stub?
    if t == 0xfffffff00917287c:
        io.append('REJECT-stub')
    if s in (26, 27, 100, 101):
        io.append('shared->0x192e80')
    tl = sorted(x for x in tails[s] if x not in HELPERS)
    tl_s = ' '.join(f'{x:#x}' for x in tl[:3]) or '-'
    lines.append(f'| {s} | {entry} | {t:#x} | {sh} | {fb} | {es} | {op} | {"/".join(io) or "-"} | {tl_s} |')

out = '\n'.join(lines)
open('/path/to/sptm-lab/results/_aks_selector_table_24A446.md', 'w').write(out + '\n')
print(out[:6000])
print('...')
print('rows:', len(lines) - 2)
