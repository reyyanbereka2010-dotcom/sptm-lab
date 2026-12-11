#!/usr/bin/env python3
"""CFG-based per-selector census of AppleSEPKeyStore's external-method dispatcher.

Loads LC_FUNCTION_STARTS to get exact function extent of the dispatcher
(0x916c778), builds the CFG (arm64_cfg), then for each of the 169 selectors:
  - reachable blocks from its jump-table target
  - exclusive blocks (only this selector reaches them) = its own stub body
  - blob-helper / out-helper consumption (reachable)
  - tail-call targets (b/bl outside the dispatcher fn) = real handler
  - arg-field loads + cmp gates found in entry+exclusive blocks
Prints one JSON artifact + a compact table.
"""
import sys, json, bisect, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import arm64_cfg
import capstone

PATH = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(PATH)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
sec = {sn: (a, s, fo) for seg, sn, a, s, fo in kk.sections}
t0, tsz, tfo = sec['__text']
BASE = 0xfffffff007004000

from funcstarts import decode as fs_decode
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)
i = bisect.bisect_left(starts, 0xfffffff00916c778)
print('dispatcher func start:', hex(starts[i]), 'next start:', hex(starts[i+1]) if i+1 < len(starts) else None)
print('total func starts:', len(starts))
DISP_START = starts[i]
# find end as the next start that is > DISP_START; but the dispatcher may be several
# functions?? verify by checking starts INSIDE the dispatcher region (targets).
tgts_all = []
for k in range(i+1, len(starts)):
    if starts[k] < 0xfffffff009174200:
        tgts_all.append(starts[k])
    else:
        break
print('starts within 0x916c778..0x9174200:', [hex(x) for x in tgts_all[:20]])

# jump table
def fo_of(va):
    for seg, sn, a, s, fo in kk.sections:
        if a <= va < a + s:
            return fo + (va - a)
offs = __import__('struct').unpack_from('<%di' % 0xa9, data, fo_of(0xfffffff009174d30))
sel_tgt = {k + 1: 0xfffffff00916c868 + offs[k] for k in range(0xa9)}
sel_tgt[0] = 0xfffffff00916c978

DISP_END = starts[i + 1]
print('dispatcher extent [%#x, %#x) size %#x' % (DISP_START, DISP_END, DISP_END - DISP_START))

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
order, blocks = arm64_cfg.build(insns, DISP_START, DISP_END)
print('cfg blocks in dispatcher:', len(order))
by_addr = {ins.address: ins for ins in insns}

# symbols
syms = sorted((int(a), n) for a, n in json.load(
    open('/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.json')).items())
saddrs = [a for a, _ in syms]

def near(a):
    j = bisect.bisect_right(saddrs, a) - 1
    if j < 0:
        return ''
    d = a - syms[j][0]
    return f'{syms[j][1]}+{d:#x}' if d <= 0x100000 else ''

BLOB = 0xfffffff00915c5a8
OUTH = 0xfffffff00915c8b8

def bl_calls_in(addrset):
    out = []
    for a in sorted(addrset):
        for ins in blocks[a].insns:
            if ins.mnemonic in ('bl', 'b') and ins.operands:
                t = ins.operands[-1].imm & 0xffffffffffffffff
                if ins.mnemonic == 'bl':
                    out.append((ins.address, t))
                elif not (DISP_START <= t < DISP_END):
                    out.append((ins.address, t))  # tail call
    return out

reach = {}
for s, t in sel_tgt.items():
    b = arm64_cfg.block_of(order, t)
    reach[s] = arm64_cfg.reachable_from(order, blocks, b)
    if s == 0 and t == 0xfffffff00916c978:
        pass

# union of all
allunion = collections.Counter()
for s in reach:
    for a in reach[s]:
        allunion[a] += 1

summary = {}
for s in sorted(reach):
    excl = {a for a in reach[s] if allunion[a] == 1}
    own = set()
    b0 = arm64_cfg.block_of(order, sel_tgt[s])
    own.add(b0)
    own |= excl
    # calls: blob/out in whole reach; tail-calls in own
    calls_own = bl_calls_in(own)
    has_blob = any(t == BLOB for _, t in bl_calls_in(reach[s]))
    has_out = any(t == OUTH for _, t in bl_calls_in(reach[s]))
    tails = sorted({(a, t, near(t)) for a, t in calls_own if not (DISP_START <= t < DISP_END)})
    blobsites = sorted({a for a, t in bl_calls_in(reach[s]) if t == BLOB})
    outsites = sorted({a for a, t in bl_calls_in(reach[s]) if t == OUTH})
    # gates: ldr w?, [x19, #off] then cmp in same block, over own blocks
    gates = []
    for a in sorted(own):
        insns_b = blocks[a].insns
        for k, ins in enumerate(insns_b):
            if ins.mnemonic == 'ldr' and '[x19' in ins.op_str:
                import re
                mm = re.search(r'#0x([0-9a-f]+)\]', ins.op_str)
                off = int(mm.group(1), 16) if mm else None
                reg = ins.op_str.split(',')[0].strip()
                if off in (0x20, 0x28, 0x30, 0x38, 0x40, 0x48, 0x50, 0x58, 0x60, 0x68, 0x70):
                    # look ahead within block for cmp on this reg
                    for nx in insns_b[k + 1:k + 5]:
                        if nx.mnemonic in ('cmp', 'subs', 'mov') and nx.op_str.startswith(reg):
                            gates.append((ins.address, f'ldr {ins.op_str}', nx.mnemonic + ' ' + nx.op_str, nx.address))
                            break
                        if nx.mnemonic in ('ldr', 'str', 'bl', 'b', 'cbz', 'cbnz'):
                            break
    # tail-call vs bl-real-handler
    summary[s] = dict(tgt=sel_tgt[s], nreach=len(reach[s]), nown=len(own),
                      blob=has_blob, blob_sites=blobsites, out=has_out, out_sites=outsites,
                      tails=tails, gates=gates)

json.dump({str(k): v for k, v in summary.items()},
          open('/path/to/sptm-lab/results/_aks_cfg_census_24A446.json', 'w'), indent=1)

print('\nsel | tgt | nreach nown | blob out | own-tailcalls/excl-bl | gates')
for s in sorted(summary):
    r = summary[s]
    if s > 0 and not (r['blob'] or r['out'] or r['tails'] or r['gates']):
        flags = []
    tc = '; '.join(f'{a:#x}->{t:#x} ({n})' for a, t, n in r['tails'][:4])
    gt = '; '.join(f'{a:#x}: {txt} {op} ({nm_})' if False else f'{txt} {mn}' for a, txt, mn, _ in r['gates'][:4])
    print(f"{s:3d} | {r['tgt']:#x} | {r['nreach']:4d} {r['nown']:4d} | {'B' if r['blob'] else '-'}{'O' if r['out'] else '-'} | {tc} | {gt}")
print('wrote results/_aks_cfg_census_24A446.json')
