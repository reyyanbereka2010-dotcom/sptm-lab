#!/usr/bin/env python3
"""A<->B CoreGraphics function-level diff using capstone with layout normalization.

Normalized away (proven layout-dependent):
  * adrp/adr page numbers
  * branch targets
  * pc-relative literal loads
  * immediates of `add` (vtable / page offsets)
  * memory displacements based on an adrp-derived register
Everything else must match exactly, so constant-only bounds fixes still show up
(cmp/mov/movk/tst immediates are preserved).
"""
import subprocess, re, bisect, difflib, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from arm64_sweep import disasm_all
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def sections(path):
    out = subprocess.run(['otool', '-l', path], capture_output=True, text=True).stdout
    secs, cur = [], None
    for line in out.splitlines():
        if re.match(r'^\s*Section$', line):
            if cur: secs.append(cur)
            cur = {}
            continue
        if cur is None: continue
        for key, pat in (('sectname', r'^\s*sectname (\S+)'),
                         ('segname', r'^\s*segname (\S+)'),
                         ('addr', r'^\s*addr (0x[0-9a-f]+)'),
                         ('size', r'^\s*size (0x[0-9a-f]+)'),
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

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
BRANCH = re.compile(r'^(b|bl|br|blr|ret|cbz|cbnz|tbz|tbnz|b\.[a-z]+|bc\.[a-z]+)$')
LITMNEM = ('ldr', 'ldrsw', 'ldrb', 'ldrh', 'prfm')
MEM = re.compile(r'^\[(x\d+|w\d+|sp|xzr)(, #(0x[0-9a-f]+|\d+))?\]$')
IMM = re.compile(r'^#(0x[0-9a-f]+|\d+)$')
REG = re.compile(r'^(x|w)\d+$')

def split_ops(s):
    """Split an ARM64 operand string on commas that are not inside [ ] or { }."""
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '[{':
            depth += 1
        elif ch in ']}':
            depth -= 1
        if ch == ',' and depth == 0:
            out.append(cur.strip()); cur = ''
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out

def disas(data, off, size):
    code = data[off:off + size]
    res = []
    pagereg = {}          # reg -> True if it holds an adrp page base
    for i in disasm_all(md, code, 0):
        mnem = i.mnemonic
        ops = split_ops(i.op_str) if i.op_str else []
        nops = []
        if mnem in ('adrp', 'adr'):
            # dest becomes a page register
            if ops:
                pagereg[ops[0]] = True
            nops = ops[:-1] + ['PAGE'] if len(ops) >= 2 else ops
        elif BRANCH.match(mnem):
            nops = ['TGT' if IMM.match(o) or re.match(r'^0x[0-9a-f]+$', o) else o for o in ops]
        elif mnem in LITMNEM and len(ops) == 2 and IMM.match(ops[1]):
            nops = [ops[0], 'LIT']
        elif mnem in ('add', 'sub'):
            # drop numeric imm (page/vtable offset), keep regs
            nops = [o for o in ops if not IMM.match(o)]
            if len(ops) >= 2 and ops[0] in pagereg and mnem == 'add':
                pagereg[ops[0]] = True
        else:
            for o in ops:
                m = MEM.match(o)
                if m:
                    base = m.group(1)
                    if base in pagereg:
                        nops.append('[%s, #PAGE]' % base)
                        continue
                    if m.group(2):
                        v = m.group(3)
                        iv = int(v, 16) if v.startswith('0x') else int(v)
                        nops.append('[%s, #%d]' % (base, iv))
                        continue
                    nops.append(o)
                    continue
                m = IMM.match(o)
                if m:
                    v = m.group(1)
                    iv = int(v, 16) if v.startswith('0x') else int(v)
                    nops.append('#%d' % iv)
                    continue
                nops.append(o)
            # writing a register kills its page-ness (unless it is the same add)
            if ops and REG.match(ops[0]) and mnem not in ('str', 'stp', 'stur', 'strb', 'strh', 'st1', 'st2', 'st3', 'st4'):
                pagereg.pop(ops[0], None)
        res.append((mnem + (' ' + ', '.join(nops) if nops else ''), i.address, i.bytes.hex()))
    return res

def main():
    A_path, B_path = '/tmp/dscx2/CoreGraphics', '/tmp/dscB/CoreGraphics'
    As, Bs = sections(A_path), sections(B_path)
    Ad, Bd = open(A_path, 'rb').read(), open(B_path, 'rb').read()
    A, B = load_nm('/tmp/A_cg.nm'), load_nm('/tmp/B_cg.nm')
    Ac = sorted(a for a, t in A.values() if t in 'tT') + [0x200000000]
    Bc = sorted(a for a, t in B.values() if t in 'tT') + [0x200000000]

    def size_of(sl, a):
        i = bisect.bisect_right(sl, a)
        return sl[i] - a if i < len(sl) else 0

    kw = re.compile(sys.argv[1] if len(sys.argv) > 1 else
                    r'pdf|PDF|JBIG2|jbig2|xref|lexer|scanner|CMap|cmap|[Cc]rypt|[Aa]es|redictor|'
                    r'[Ff]ilter|lzw|LZW|ccitt|CCITT|flate|ascii|ASCII|[Ss]hading|rle_|png_|'
                    r'_get_encryption_key|_decrypt|_lookup_glyphs|charstring|glyph|Glyph')
    names = sorted(n for n in set(A) & set(B) if kw.search(n))
    for extra in ('_cg_shading_type5_draw',):
        if extra in A and extra in B:
            names.append(extra)

    results = []
    for n in names:
        va, ta = A[n]; vb, tb = B[n]
        if ta not in 'tT' or tb not in 'tT':
            continue
        sz = size_of(Ac, va)
        if sz <= 0 or sz > 40000:
            continue
        oa, ob = va2off(As, va), va2off(Bs, vb)
        if oa is None or ob is None:
            continue
        a, b = disas(Ad, oa, sz), disas(Bd, ob, sz)
        na, nb = [x[0] for x in a], [x[0] for x in b]
        if na == nb:
            results.append((n, sz, 0, []))
            continue
        sm = difflib.SequenceMatcher(a=na, b=nb, autojunk=False)
        hunks = [(tag, a[i1:i2], b[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal']
        results.append((n, sz, len(hunks), hunks))

    changed = [r for r in results if r[2] > 0]
    print('=== compared %d, identical %d, differing %d ===' % (len(results), len(results) - len(changed), len(changed)))
    for n, sz, nh, hunks in sorted(changed, key=lambda r: (r[1], r[0])):
        print('\n--- %s  size=%d hunks=%d' % (n, sz, len(hunks)))
        for tag, aa, bb in hunks:
            print('   [%s]' % tag)
            for txt, addr, by in aa[:8]:
                print('     A +0x%-5x %s' % (addr, txt))
            for txt, addr, by in bb[:8]:
                print('     B +0x%-5x %s' % (addr, txt))

if __name__ == '__main__':
    main()
