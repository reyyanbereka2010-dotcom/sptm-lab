#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext/loose from lab/kc/kext_semdiff and capstone.
[OUTPUT]: prints, for com.apple.driver.AppleSEPKeyStore between two
          kernelcaches, the hash-aligned functions whose *loose* instruction
          sequence changed, annotated with the instructions the new build
          added; a lifetime/refcount/atomic/state-store subset is highlighted,
          plus the added and removed Python-summary of the whole kext.
[POS]: targeted object-lifetime localization pass for the CVE-2026-84593
       AppleKeyStore UAF on the target build 23E254.
"""
import sys, os, difflib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kext_semdiff as SD

ATOM = ('ldadd','ldadda','ldaddb','ldaddab','ldaddal','ldaddl','casa','casal',
        'casb','casab','cas','casl','swp','swpa','ldxr','ldaxr','stlxr','stxr',
        'ldar','stlr','ldapr')
STATEST = ('strb','strh','sturb','sturh','sttrb','sttrh','stlrb','stlrh')
LIFE = ('retain','release','OSSafeReleaseNULL')

def run(A, B, kext, show=0, want_atom=True, want_st=True):
    va_o, to, oo = SD.load_kext(A, kext)
    va_n, tn, on = SD.load_kext(B, kext)
    bo = SD.bodies(to, oo)
    bn = SD.bodies(tn, on)
    ro = [(o, SD.loose(b, va_o + o)) for o, b in bo]
    rn = [(o, SD.loose(b, va_n + o)) for o, b in bn]
    ho = [hash(tuple(l)) for _o, l in ro]
    hn = [hash(tuple(l)) for _o, l in rn]
    pairs = list(SD._iter_alignment(ho, hn))
    nchanged = nadd = ndel = 0
    rows = []
    for kind, i, j in pairs:
        if kind == 'ins':
            nadd += 1
            continue
        if kind == 'del':
            ndel += 1
            continue
        a_l = ro[i][1]; b_l = rn[j][1]
        if a_l == b_l:
            continue
        nchanged += 1
        sm = difflib.SequenceMatcher(None, a_l, b_l, autojunk=False)
        adds = []
        dels = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ('insert','replace'):
                adds += b_l[j1:j2]
            if tag in ('delete','replace'):
                dels += a_l[i1:i2]
        a_va = va_o + bo[i][0]
        b_va = va_n + bn[j][0]
        add_atom = [s for s in adds if s.split()[0] in ATOM]
        add_st = [s for s in adds if s.split()[0] in STATEST]
        rows.append((sm.ratio(), a_va, b_va, len(a_l), len(b_l), add_atom,
                     add_st, adds, dels))
    print(f"{kext}")
    print(f"  funcs {len(bo)} -> {len(bn)}  paired-changed {nchanged}  "
          f"added {nadd}  removed {ndel}")
    shape = [r for r in rows if (r[5] or r[6])]
    print(f"  lifetime-shaped (added atom/state): {len(shape)}")
    # closest-delta rows first (small edits are the fix-shaped ones)
    shape.sort(key=lambda r: -r[0])
    for ratio, a_va, b_va, na, nb, add_atom, add_st, adds, dels in shape:
        print(f"   {a_va:#x} -> {b_va:#x}  nA{na} nB{nb} r{ratio:.3f} "
              f"atom={add_atom} state={add_st}")
        if show:
            for s in adds:
                print(f"        + {s}")
            for s in dels:
                print(f"        - {s}")
    return rows, pairs, bo, bn, va_o, va_n

def newonly(A, B, kext):
    va_o, to, oo = SD.load_kext(A, kext)
    va_n, tn, on = SD.load_kext(B, kext)
    bo = SD.bodies(to, oo); bn = SD.bodies(tn, on)
    ho = [hash(tuple(SD.loose(b, va_o+o))) for o, b in bo]
    hn = [hash(tuple(SD.loose(b, va_n+o))) for o, b in bn]
    added = []
    for kind, i, j in SD._iter_alignment(ho, hn):
        if kind == 'ins':
            added.append((va_n + bn[j][0], bn[j][1]))
    print(f"  ADDED funcs in new: {len(added)}")
    return added

if __name__ == '__main__':
    A = sys.argv[1]; B = sys.argv[2]; kext = sys.argv[3]
    show = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    run(A, B, kext, show=show)
