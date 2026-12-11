#!/usr/bin/env python3
"""AppleSEPKeyStore selector-table deep census (24A446).

Decodes the 169-entry relative jump table, per-selector block boundaries from
the address-sorted target set, and extracts per block:
  - reads of IOExternalMethodArguments fields (args kept in x19 by dispatcher)
  - integer comparisons against immediates (shape/count gates)
  - bl targets (helpers / entitlement gates)
  - materialised IOReturn codes
Whole-text: call sites of the generic blob helper and the output helper.
Outputs JSON to results/_aks_deep_table_24A446.json and a text table.
"""
import sys, struct, json, bisect, collections
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
from arm64_sweep import disasm_all
import capstone

PATH = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(PATH)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000

sections = {sn: (addr, sz, fo) for seg, sn, addr, sz, fo in kk.sections}
t0, tsz, tfo = sections['__text']
TEND = t0 + tsz

TBL = 0xfffffff009174d30
TBL_BASE = 0xfffffff00916c868
NSEL = 0xa9  # selectors 1..0xa9 (selector-1 index)


def fo_of(va):
    for seg, sn, addr, sz, fo in kk.sections:
        if addr <= va < addr + sz:
            return fo + (va - addr)
    return None


# --- symbols for naming bl targets
syms = []
raw = json.load(open('/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.json'))
syms = sorted((int(a), n) for a, n in raw.items())
saddrs = [a for a, _ in syms]

def near(a, maxd=0x100000):
    i = bisect.bisect_right(saddrs, a) - 1
    if i < 0:
        return ''
    d = a - syms[i][0]
    return f'{syms[i][1]}+{d:#x}' if d <= maxd else ''

# --- decode jump table
tfo_tbl = fo_of(TBL)
offs = struct.unpack_from('<%di' % NSEL, data, tfo_tbl)
sel_tgt = {i + 1: TBL_BASE + offs[i] for i in range(NSEL)}
sel_tgt[0] = 0xfffffff00916c978  # handled before table

bad = [s for s, t in sel_tgt.items() if not (t0 <= t < TEND)]
print(f'targets outside __text: {[(s, hex(sel_tgt[s])) for s in bad]}')
dups = [s for s, c in collections.Counter(sel_tgt.values()).items() if c > 1]
print('duplicate targets:', sorted((hex(t), [s for s in sel_tgt if sel_tgt[s]==t]) for t,c in collections.Counter(sel_tgt.values()).items() if c>1))

# --- disassemble whole text
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
insns = list(disasm_all(md, data[tfo:tfo + tsz], t0))
print(f'disassembled {len(insns)} insns over {tsz:#x} bytes')

# --- block boundaries: next target in address order (also include dispatcher
#     region end + the pre-table sel-0 code window as its own blocks)
tgts = sorted(set(sel_tgt.values()) | {0xfffffff00917287c, 0xfffffff00916c970, 0xfffffff009174130})
def block_end(a):
    i = bisect.bisect_right(tgts, a)
    return tgts[i] if i < len(tgts) else TEND

by_addr = {}
for ins in insns:
    by_addr[ins.address] = ins

ARG_OFF = {0x20: 'scalarInput', 0x28: 'scalarInputCount', 0x30: 'structureInput',
           0x38: 'structureInputSize', 0x40: 'structureInputDescriptor',
           0x48: 'scalarOutput', 0x50: 'scalarOutputCount', 0x58: 'structureOutput',
           0x60: 'structureOutputSize', 0x68: 'structureOutputDescriptor',
           0x70: 'structureOutputDescriptorSize', 0x74: 'reservedA', 0x78: 'structureVariableOutputData'}

BLOB_HELPER = 0xfffffff00915c5a8   # generic structureInput -> OSData helper
OUT_HELPER = 0xfffffff00915c8b8    # output-size helper (prior report)

def analyze(a, b):
    """Extract interesting facts for instructions in [a,b)."""
    loads, cmps, calls, rets, stores = [], [], [], [], []
    for ins in insns:
        if ins.address < a:
            continue
        if ins.address >= b:
            break
        m, o = ins.mnemonic, ins.op_str
        # args-field access via x19
        if m.startswith('ldr') and '[x19' in o:
            # parse offset
            import re
            mm = re.search(r'#0x([0-9a-f]+)\]', o)
            off = int(mm.group(1), 16) if mm else None
            if off in ARG_OFF and 'x19]' in o.replace(' ', '') or (off in ARG_OFF):
                loads.append((ins.address, m + ' ' + o, ARG_OFF.get(off, hex(off)) if off is not None else o))
        if m.startswith('str') and '[x19' in o:
            stores.append((ins.address, m + ' ' + o))
        if m in ('cmp', 'subs', 'ands', 'sub', 'cmn', 'tst') and '#0x' in o:
            cmps.append((ins.address, m + ' ' + o))
        if m in ('bl', 'b', 'blraa', 'blr') and '#' in o:
            try:
                t = ins.operands[0].imm & 0xffffffffffffffff
            except Exception:
                continue
            calls.append((ins.address, m, t))
        if m in ('mov', 'movz', 'movn', 'movk') and ('#0x2' in o or '#0xe000' in o or '#0x17' in o):
            rets.append((ins.address, m + ' ' + o))
    return loads, cmps, calls, rets, stores

def is_ret_candidate(ins):
    return ins.mnemonic in ('mov', 'movz', 'movn', 'movk')

# --- per-selector analysis
table = {}
for sel in sorted(sel_tgt):
    a = sel_tgt[sel]
    b = block_end(a)
    loads, cmps, calls, rets, stores = analyze(a, b)
    n = sum(1 for ins in insns if a <= ins.address < b)
    bls = [(x, t, near(t)) for x, m, t in calls if m == 'bl']
    table[sel] = dict(entry=TBL + (sel - 1) * 4 if sel else None,
                      handler=a, ninsn=n, loads=loads, cmps=cmps,
                      calls=[(x, m, t, near(t)) for x, m, t in calls if m in ('bl', 'blraa')],
                      rets=rets, stores=stores)

# sanity: does any block directly read structureInput/SIZE/descriptor via x19?
direct = {s: [l for l in table[s]['loads'] if l[2] in ('structureInput', 'structureInputSize', 'structureInputDescriptor')] for s in table}
print('--- selectors with DIRECT x19 reads of +0x30/+0x38/+0x40 ---')
for s in sorted(direct):
    if direct[s]:
        print(f'sel {s}: ' + '; '.join(f'{hex(a)} {txt} [{name}]' for a, txt, name in direct[s]))

# --- whole-text blob-helper callers
def bl_scan(target):
    hits = []
    for ins in insns:
        if ins.mnemonic in ('bl', 'b'):
            try:
                t = ins.operands[0].imm & 0xffffffffffffffff
            except Exception:
                continue
            if t == target:
                hits.append((ins.address, ins.mnemonic))
    return hits

blob_calls = bl_scan(BLOB_HELPER)
out_calls = bl_scan(OUT_HELPER)
print(f'\nblob helper callsites: {len(blob_calls)}')
print(f'out helper callsites: {len(out_calls)}')

# map callsite -> selector via block containment
def sel_of(addr):
    for sel, row in table.items():
        if row['handler'] <= addr < block_end(row['handler']):
            return sel
    return None

blob_by_sel = collections.defaultdict(list)
for c, mm in blob_calls:
    blob_by_sel[sel_of(c)].append((c, mm))
print('\nblob helper calls by selector:')
for s in sorted(blob_by_sel, key=lambda x: (x is None, x)):
    print(f'  sel {s}: {[(hex(c), mm) for c, mm in blob_by_sel[s]]}')

out_by_sel = collections.defaultdict(list)
for c, mm in out_calls:
    out_by_sel[sel_of(c)].append((c, mm))
print('\nout helper calls by selector:')
for s in sorted(out_by_sel, key=lambda x: (x is None, x)):
    print(f'  sel {s}: {[(hex(c), mm) for c, mm in out_by_sel[s]]}')

# --- materialisations of specific IOReturn codes anywhere in text
codes = {}
for i, ins in enumerate(insns):
    if ins.mnemonic == 'mov' and ins.op_str.startswith('w') and '#0x2' in ins.op_str:
        # look ahead a few for movk wX,#0xe000,lsl#16
        reg = ins.op_str.split(',')[0]
        try:
            val = ins.operands[1].imm
        except Exception:
            continue
        for j in range(i + 1, min(i + 4, len(insns))):
            nx = insns[j]
            if nx.mnemonic == 'movk' and nx.op_str.startswith(reg) and '#0xe000' in nx.op_str:
                codes.setdefault(0xe0000000 + val, []).append(ins.address)
                break
print('\nIOReturn code materialisations in kext text:')
for c in sorted(codes):
    print(f'  {c:#010x} at {[hex(x) for x in codes[c][:12]]}{" ..." if len(codes[c])>12 else ""} (n={len(codes[c])})')

json.dump({'sel_tgt': {str(k): v for k, v in sel_tgt.items()},
           'blob_calls': blob_calls, 'out_calls': out_calls,
           'blob_by_sel': {str(k): v for k, v in blob_by_sel.items()},
           'codes': {str(k): v for k, v in codes.items()},
           'table': {str(k): v for k, v in table.items()}},
          open('/path/to/sptm-lab/results/_aks_deep_table_24A446.json', 'w'), indent=1)
print('\nwrote results/_aks_deep_table_24A446.json')
