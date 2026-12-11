#!/usr/bin/env python3
"""Kext lifetime-fix-shape scan: find changed functions where B added
(1) an atomic/refcount op (ldadd/ldadda/ldaddb/casa/casl/cas/swp/ldxr/ldaxr/stlxr)
(2) a byte/half state / teardown store (strb/strh/sturb/sturh), or
(3) an stlr (release store).

Reuses kext_delta_scan's kext_map/load_fns/align.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kext_delta_scan as KDS

ATOM = ('ldadd', 'ldadda', 'ldaddb', 'ldaddab', 'ldaddal', 'ldaddl',
        'casa', 'casal', 'casb', 'casab', 'cas', 'casl', 'swp', 'swpa',
        'ldxr', 'ldaxr', 'stlxr', 'stxr', 'ldar', 'stlr', 'ldapr')
STATEST = ('strb', 'strh', 'sturb', 'sturh', 'sttrb', 'sttrh', 'stlrb', 'stlrh')

def main():
    A = KDS.kext_map(KDS.A_PATH)
    B = KDS.kext_map(KDS.B_PATH)
    import funcstarts
    outf = sys.argv[1] if len(sys.argv) > 1 else '/tmp/kext_lifetime.json'
    only = None
    if len(sys.argv) > 2:
        only = sys.argv[2]
    res = {}
    for name in sorted(set(A) & set(B)):
        if only and only.lower() not in name.lower():
            continue
        (da, ta), (db, tb) = A[name], B[name]
        if not ta or not tb:
            continue
        sa = funcstarts.decode(da, name)[2]
        sb = funcstarts.decode(db, name)[2]
        fa = KDS.load_fns(da, ta, sa)
        fb = KDS.load_fns(db, tb, sb)
        pairs = KDS.align(fa, fb)
        rows = []
        for ia, ib in pairs:
            a, b = fa[ia], fb[ib]
            if a['norm'] == b['norm']:
                continue
            import difflib
            sm = difflib.SequenceMatcher(None, a['norm'], b['norm'], autojunk=False)
            adds = []
            for tag, i1, i2, j1, j2 in sm.get_opcodes():
                if tag in ('insert', 'replace'):
                    adds += b['norm'][j1:j2]
            added_atom = [s for s in adds if s.split()[0] in ATOM]
            added_state = [s for s in adds if s.split()[0] in STATEST]
            if not (added_atom or added_state):
                continue
            rows.append({
                'a_va': hex(a['va']), 'b_va': hex(b['va']),
                'nA': len(a['norm']), 'nB': len(b['norm']),
                'ratio': round(sm.ratio(), 3),
                'added_atom': added_atom, 'added_state': added_state,
                'n_adds': len(adds),
            })
        if rows:
            res[name] = rows
    json.dump(res, open(outf, 'w'), indent=1)
    print('kexts with lifetime-shaped cands:', len(res))
    tot = sum(len(v) for v in res.values())
    print('total rows:', tot)
    for k, v in res.items():
        print('\n==', k, '==', len(v))
        for r in v:
            print('  ', 'ATOM' if r['added_atom'] else '    ', 'ST' if r['added_state'] else '  ',
                  r['a_va'], '->', r['b_va'], f"nA{r['nA']} nB{r['nB']} r{r['ratio']}",
                  'atom=', r['added_atom'], 'state=', r['added_state'])

if __name__ == '__main__':
    main()
