#!/usr/bin/env python3
"""Generalized A<->B dyld-cache dylib function diff (layout-normalized).

usage: dd2.py <libname> [keyword-regex]
expects /tmp/dscx2/<lib> (A) and /tmp/dscB/<lib> (B), plus /tmp/A_<tag>.nm /tmp/B_<tag>.nm
"""
import subprocess, re, bisect, difflib, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
BRANCH = re.compile(r'^(b|bl|br|blr|ret|cbz|cbnz|tbz|tbnz|b\.[a-z]+|bc\.[a-z]+)$')
LITMNEM = ('ldr', 'ldrsw', 'ldrb', 'ldrh', 'prfm')
MEM = re.compile(r'^\[(x\d+|w\d+|sp|xzr)(, #(0x[0-9a-f]+|\d+))?\]$')
IMM = re.compile(r'^#(0x[0-9a-f]+|\d+)$')
REG = re.compile(r'^(x|w)\d+$')

def sections(path):
    out = subprocess.run(['otool', '-l', path], capture_output=True, text=True).stdout
    secs, cur = [], None
    for line in out.splitlines():
        if re.match(r'^\s*Section$', line):
            if cur: secs.append(cur)
            cur = {}
            continue
        if cur is None: continue
        for key, pat in (('sectname', r'^\s*sectname (\S+)'), ('segname', r'^\s*segname (\S+)'),
                         ('addr', r'^\s*addr (0x[0-9a-f]+)'), ('size', r'^\s*size (0x[0-9a-f]+)'),
                         ('offset', r'^\s*offset (\d+)')):
            m = re.match(pat, line)
            if m:
                cur[key] = int(m.group(1), 16) if key in ('addr', 'size') else (
                    int(m.group(1)) if key == 'offset' else m.group(1))
    if cur: secs.append(cur)
    return [s for s in secs if all(k in s for k in ('sectname', 'segname', 'addr', 'size', 'offset'))]

def va2off(secs, va):
    for s in secs:
        if s['addr'] <= va < s['addr'] + s['size']:
            return s['offset'] + (va - s['addr'])
    return None

def load_nm(p):
    d = {}
    for line in open(p):
        m = re.match(r'^([0-9a-f]{16}) ([0-9a-f]{16}) ([tTsS]) (.*)$', line.rstrip('\n'))
        if m:
            d[m.group(4)] = (int(m.group(1), 16), m.group(3))
    return d

def split_ops(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '[{': depth += 1
        elif ch in ']}': depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip()); cur = ''
        else:
            cur += ch
    if cur.strip(): out.append(cur.strip())
    return out

def disas(data, off, size):
    res, pagereg = [], {}
    for i in disasm_all(md, data[off:off + size], 0):
        mnem, ops = i.mnemonic, (split_ops(i.op_str) if i.op_str else [])
        nops = []
        if mnem in ('adrp', 'adr'):
            if ops: pagereg[ops[0]] = True
            nops = ops[:-1] + ['PAGE'] if len(ops) >= 2 else ops
        elif BRANCH.match(mnem):
            nops = ['TGT' if IMM.match(o) or re.match(r'^0x[0-9a-f]+$', o) else o for o in ops]
        elif mnem in LITMNEM and len(ops) == 2 and IMM.match(ops[1]):
            nops = [ops[0], 'LIT']
        elif mnem in ('add', 'sub'):
            nops = [o for o in ops if not IMM.match(o)]
            if len(ops) >= 2 and ops[0] in pagereg and mnem == 'add': pagereg[ops[0]] = True
        else:
            for o in ops:
                m = MEM.match(o)
                if m:
                    base = m.group(1)
                    if base in pagereg:
                        nops.append('[%s, #PAGE]' % base); continue
                    if m.group(2):
                        v = m.group(3)
                        nops.append('[%s, #%d]' % (base, int(v, 16) if v.startswith('0x') else int(v))); continue
                    nops.append(o); continue
                m = IMM.match(o)
                if m:
                    v = m.group(1)
                    nops.append('#%d' % (int(v, 16) if v.startswith('0x') else int(v))); continue
                nops.append(o)
            if ops and REG.match(ops[0]) and mnem not in ('str','stp','stur','strb','strh','st1','st2','st3','st4'):
                pagereg.pop(ops[0], None)
        res.append((mnem + (' ' + ', '.join(nops) if nops else ''), i.address))
    return res

def main():
    lib = sys.argv[1]
    kw = re.compile(sys.argv[2]) if len(sys.argv) > 2 else re.compile(r'.')
    pa, pb = '/tmp/dscx2/' + lib, '/tmp/dscB/' + lib
    na, nb = '/tmp/A_%s.nm' % lib, '/tmp/B_%s.nm' % lib
    for p in (pa, pb, na, nb):
        if not os.path.exists(p):
            print('missing', p); return
    As, Bs = sections(pa), sections(pb)
    Ad, Bd = open(pa, 'rb').read(), open(pb, 'rb').read()
    A, B = load_nm(na), load_nm(nb)
    Ac = sorted(a for a, t in A.values() if t in 'tT') + [0x200000000]
    Bc = sorted(a for a, t in B.values() if t in 'tT') + [0x200000000]
    def size_of(sl, a):
        i = bisect.bisect_right(sl, a)
        return sl[i] - a if i < len(sl) else 0
    names = sorted(n for n in set(A) & set(B) if kw.search(n))
    res = []
    for n in names:
        va, ta = A[n]; vb, tb = B[n]
        if ta not in 'tT' or tb not in 'tT': continue
        sa, sb = size_of(Ac, va), size_of(Bc, vb)
        if sa <= 0 or sa > 60000 or sb <= 0 or sb > 60000: continue
        oa, ob = va2off(As, va), va2off(Bs, vb)
        if oa is None or ob is None: continue
        a, b = disas(Ad, oa, sa), disas(Bd, ob, sb)
        na_, nb_ = [x[0] for x in a], [x[0] for x in b]
        if na_ == nb_: continue
        sm = difflib.SequenceMatcher(a=na_, b=nb_, autojunk=False)
        h = sum(1 for t,i1,i2,j1,j2 in sm.get_opcodes() if t != 'equal')
        res.append((n, sa, sb, h))
    print('=== %s: %d symbols compared, %d differ ===' % (lib, len(names), len(res)))
    for n, sa, sb, h in sorted(res, key=lambda r: -(r[2]-r[1])):
        d = sb - sa
        flag = '  <== size change' if abs(d) > 8 else ''
        print(f'  {d:+6d}B  hunks={h:4d}  {n}{flag}')

if __name__ == '__main__':
    main()
