import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel

path = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]


def fo_of(va):
    for seg, sn, addr, sz, fo in kk.sections:
        if addr <= va < addr + sz:
            return fo + (va - addr)
    return None


tbl_va = 0xfffffff009174d30
base_pc = 0xfffffff00916c868
tfo = fo_of(tbl_va)
offs = struct.unpack_from('<%di' % 0xa9, data, tfo)
sel_tgt = {idx + 1: base_pc + offs[idx] for idx in range(0xa9)}
sel_tgt[0] = 0xfffffff00916c978  # sel 0 special path

# call sites of structureInput helper and other bl targets of interest
calls = []
# parse from census file
for line in open('/tmp/aks_census.txt'):
    line = line.strip()
    if line.startswith('CALL') and 'bl #' in line:
        parts = line.split()
        site = int(parts[1].rstrip(':'), 16)
        tgt = int(parts[3].lstrip('#'), 16)
        calls.append((site, tgt))

# function start for a site: nearest sel_tgt <= site
tgts = sorted((v, k) for k, v in sel_tgt.items())


def sel_of(site):
    best = None
    for t, s in tgts:
        if t <= site:
            best = s
        else:
            break
    return best


interest = {0xfffffff00915c5a8: 'structureInput->OSData::withBytes',
            0xfffffff00916bca8: 'helper A',
            0xfffffff00915c7a4: 'helper B',
            0xfffffff00915c8b8: 'helper C',
            0xfffffff00915c6b8: 'helper D',
            0xfffffff009189900: 'helper E',
            0xfffffff00916ad30: 'helper F'}
from collections import defaultdict
bysel = defaultdict(set)
for site, tgt in calls:
    if tgt in interest:
        bysel[sel_of(site)].add(interest[tgt])

for s in sorted(bysel, key=lambda x: (x is None, x)):
    print(f'sel {s}: {sorted(bysel[s])}')
