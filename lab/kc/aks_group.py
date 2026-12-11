#!/usr/bin/env python3
"""Group the 169 selectors by identical gate signature for the report body."""
import json, hashlib, collections

h = hashlib.sha256(open('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed', 'rb').read()).hexdigest()
print('SHA256', h)

census = json.load(open('/path/to/sptm-lab/results/_aks_cfg_census_24A446.json'))
d = json.load(open('/path/to/sptm-lab/results/_aks_deep_table_24A446.json'))
sel_tgt = {int(k): v for k, v in d['sel_tgt'].items()}

# reuse the generated per-selector table file: parse it
rows = {}
for line in open('/path/to/sptm-lab/results/_aks_selector_table_24A446.md'):
    if not line.startswith('| ') or line.startswith('| sel') or line.startswith('|----'):
        continue
    parts = [p.strip() for p in line.strip('|\n').split('|')]
    if len(parts) < 9:
        continue
    try:
        sel = int(parts[0])
    except ValueError:
        continue
    rows[sel] = parts

groups = collections.OrderedDict()
for sel in sorted(rows):
    p = rows[sel]
    ent = p[5]
    # short ent token
    ent_short = ent.replace('com.apple.keystore.', 'ent:') if ent != '-' else '-'
    key = (p[2], p[3], p[4], ent_short, p[6], p[7])
    groups.setdefault(key, []).append(sel)

def rng(lst):
    out = []
    for s in lst:
        if out and s == out[-1][1] + 1:
            out[-1][1] = s
        else:
            out.append([s, s])
    return ','.join(str(a) if a == b else f'{a}-{b}' for a, b in out)

print(f'{len(groups)} distinct gate signatures')
for key, sels in groups.items():
    tgt, sh, fb, es, op, io = key
    print(f'sels {rng(sels):<28} tgt={tgt} | {sh} | {fb} | {es} | op={op} | {io}')
