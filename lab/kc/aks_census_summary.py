#!/usr/bin/env python3
"""Summarise the CFG census JSON: consumer lists + gates."""
import json, collections
d = json.load(open('/path/to/sptm-lab/results/_aks_cfg_census_24A446.json'))
blob = sorted(int(k) for k, v in d.items() if v['blob'])
out = sorted(int(k) for k, v in d.items() if v['out'])
both = sorted(set(blob) & set(out))
print('BLOB consumers (%d):' % len(blob), blob)
print('OUT  consumers (%d):' % len(out), out)
print('BOTH (%d):' % len(both), both)
stub = sorted(int(k) for k, v in d.items() if k not in ('0',) and v['nreach'] <= 20 and v['nreach'] >= 13 and not v['tails'] and not v['blob'] and not v['out'])
print('\nNO-OP/reject stubs:', stub)
# gates with branch mnemonic
print('\nPer-selector gates (field load + cmp in entry/own blocks):')
for k in sorted(d, key=int):
    v = d[k]
    if v['gates']:
        gs = '; '.join(f"{txt.split(',')[0]} {mn.split(',')[0]}" for a, txt, mn, _ in v['gates'])
        print(f"  sel {k:>3} tgt={v['tgt']:#x} blob={'Y' if v['blob'] else '-'} out={'Y' if v['out'] else '-'} :: {gs}")
