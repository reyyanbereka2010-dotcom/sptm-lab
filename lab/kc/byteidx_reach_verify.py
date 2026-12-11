#!/usr/bin/env python3
"""Independent re-verification of results/byteidx_reachability_2026-11-27.build.json.

1. Path hops: decode the instruction at each claimed call site; it must be a
   `bl`/`b` whose computed target == the next function in the recorded path.
2. Unreachable closures — expected per class:
   * both classes: no dead end may have any BL/B caller (primary scan:
     per-section-mapped, exec sections);
   * 'unreachable-in-graph (no refs)': no dead end may have pointer or adrp refs;
   * 'unknown (indirect-only)': at least one dead end must have a verified
     pointer/adrp reference;
   * completeness: every caller of every non-capped closure node, mapped to its
     enclosing function, must be inside the closure node set.
3. Every recorded pointer ref (chained-fixup low32 == va - BASE, or raw u64 ==
   va) and every recorded adrp ref (adrp+add computes the dead-end VA) is
   re-read from the image and must check out.
"""
import json
import bisect
import struct
import sys

import numpy as np
import capstone

KC = 'lab/kc/kernel-24A446.decompressed'
BASE = 0xFFFFFFF007004000
BUILD = 'results/byteidx_reachability_2026-11-27.build.json'

sys.path.insert(0, 'lab')
sys.path.insert(0, 'lab/kc')
from kext_callers import kext_regions                      # noqa: E402
import funcstarts                                          # noqa: E402

d = open(KC, 'rb').read()
REG = kext_regions(d)
REG_KEYS = [r[2] for r in REG]
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

kexts, seen = [], set()
for f0, f1, va, kn, sn in REG:
    if kn not in seen:
        seen.add(kn)
        kexts.append(kn)
starts_by_kext = {}
for kn in kexts:
    try:
        _n, _t, st = funcstarts.decode(d, kn)
        starts_by_kext[kn] = sorted(st)
    except SystemExit:
        starts_by_kext[kn] = []


def region_of(va):
    i = bisect.bisect_right(REG_KEYS, va) - 1
    if i < 0:
        return None
    f0, f1, sva, kn, sn = REG[i]
    if sva <= va < sva + (f1 - f0):
        return REG[i]
    return None


def enclosing_of(va):
    r = region_of(va)
    if not r:
        return None
    st = starts_by_kext.get(r[3])
    if not st:
        return None
    i = bisect.bisect_right(st, va) - 1
    return st[i] if i >= 0 else None


def bl_at(va):
    r = region_of(va)
    if not r:
        return None
    fo = r[0] + (va - r[2])
    w = struct.unpack_from('<I', d, fo)[0]
    op = w & 0xFC000000
    if op not in (0x94000000, 0x14000000):
        return None
    off = w & 0x03FFFFFF
    if off & 0x02000000:
        off -= 0x04000000
    return va + off * 4


def exec_scan_callers(targets):
    tset = dict((t, []) for t in targets)
    tnp = np.array(sorted(targets), dtype=np.uint64)
    for f0, f1, rva, kn, sn in REG:
        if '__text' not in sn:
            continue
        n = (f1 - f0) // 4
        if n <= 0:
            continue
        w = np.frombuffer(d, dtype='<u4', offset=f0, count=n)
        op = w & np.uint32(0xFC000000)
        is_br = (op == np.uint32(0x94000000)) | (op == np.uint32(0x14000000))
        idx = np.nonzero(is_br)[0]
        if idx.size == 0:
            continue
        raw = w[idx]
        off = (raw & np.uint32(0x03FFFFFF)).astype(np.int64)
        off = np.where(off & 0x02000000, off - 0x04000000, off)
        pc = np.uint64(rva) + idx.astype(np.uint64) * np.uint64(4)
        tgt = pc + (off * 4).astype(np.uint64)
        pos = np.searchsorted(tnp, tgt)
        posc = np.minimum(pos, len(tnp) - 1)
        m = (pos < len(tnp)) & (tnp[posc] == tgt)
        for j in np.nonzero(m)[0].tolist():
            tset[int(tgt[j])].append(
                hex(int(pc[j])) + ('/bl' if int(raw[j]) & (1 << 26) else '/b'))
    return tset


def pointer_refs(targets):
    out = dict((t, []) for t in targets)
    lo2va = {}
    for t in targets:
        lo2va.setdefault((t - BASE) & 0xffffffff, t)
    lows = np.array(sorted(lo2va), dtype=np.uint64)
    tnp = np.array(sorted(targets), dtype=np.uint64)
    for f0, f1, va, kn, sn in REG:
        if '__text' in sn or f1 - f0 < 8:
            continue
        cnt = (f1 - f0) // 8
        w = np.frombuffer(d, dtype='<u8', offset=f0, count=cnt)
        low = w & np.uint64(0xffffffff)
        pos = np.searchsorted(lows, low)
        posc = np.minimum(pos, len(lows) - 1)
        m = (pos < len(lows)) & (lows[posc] == low)
        for j in np.nonzero(m)[0].tolist():
            out[lo2va[int(low[j])]].append(hex(va + j * 8))
        rm = np.isin(w, tnp)
        for j in np.nonzero(rm)[0].tolist():
            out[int(w[j])].append(hex(va + j * 8))
    return out


def adrp_ref_ok(at, want):
    """Re-decode: `at` should be add reg, reg, #imm[, lsl #12]; the add's source
    register must have been set by an adrp whose page + imm == want."""
    r = region_of(at)
    if not r:
        return False
    fo = r[0] + (at - r[2])
    start_fo = max(0, fo - 64)
    start_addr = at - (fo - start_fo)
    code = d[start_fo: fo + 4]
    insns = list(MD.disasm(code, start_addr))
    if not insns or insns[-1].address != at or insns[-1].mnemonic != 'add':
        return False
    op = insns[-1].op_str
    if '#' not in op:
        return False
    parts = [p.strip() for p in op.split(',')]
    if len(parts) < 3:
        return False
    src = parts[1]
    try:
        imm = int(parts[2].split('#')[1].split()[0], 0)
    except Exception:
        return False
    if 'lsl' in op and '#12' in op:
        imm <<= 12
    for prev in reversed(insns[:-1]):
        if prev.mnemonic == 'adrp':
            pp = [p.strip() for p in prev.op_str.split(',')]
            if len(pp) >= 2 and pp[0] == src:
                try:
                    page = int(pp[1].split('#')[1], 0)
                except Exception:
                    return False
                return page + imm == want
    return False


def adrp_scan(targets):
    """Fresh adrp+add scan over executable sections, filtered to targets."""
    tset = dict((t, []) for t in targets)
    if not targets:
        return tset
    tset_np = set(targets)
    for f0, f1, rva, kn, sn in REG:
        if '__text' not in sn:
            continue
        last = {}
        for ins in MD.disasm(d[f0:f1], rva):
            mn = ins.mnemonic
            if mn == 'adrp':
                pp = ins.op_str.split(',')
                try:
                    last[pp[0].strip()] = int(pp[1].split('#')[1], 0)
                except Exception:
                    last = {}
            elif mn == 'add' and '#' in ins.op_str:
                parts = [p.strip() for p in ins.op_str.split(',')]
                if len(parts) >= 3 and parts[1] in last and parts[2].startswith('#'):
                    try:
                        imm = int(parts[2].split('#')[1].split()[0], 0)
                    except Exception:
                        continue
                    if 'lsl' in ins.op_str and '#12' in ins.op_str:
                        imm <<= 12
                    t = last[parts[1]] + imm
                    if t in tset_np:
                        tset[t].append(hex(ins.address))
            if mn in ('b', 'bl', 'ret', 'br', 'blr', 'blraa', 'blraaz', 'blrab',
                      'blrabz', 'braa', 'braaz', 'brab', 'brabz'):
                last = {}
    return tset


def main():
    b = json.load(open(BUILD))
    hits = b['hits']
    bad = 0
    n_ref = 0
    n_adrp = 0

    print('== 1. path hop verification ==')
    n_path = 0
    for r in hits:
        if 'path' not in r:
            continue
        n_path += 1
        fns = [int(x, 16) for x in r['path']['fns']]
        sites = [int(x, 16) for x in r['path']['call_sites']]
        root_va = int(r['path']['root']['va'], 16)
        tag = f"{r['hit']['use']} fn={fns[-1]:#x}"
        ok = (root_va == fns[0])
        for i, s in enumerate(sites):
            if bl_at(s) != fns[i + 1]:
                ok = False
        if not ok:
            print(f'  FAIL {tag}')
            bad += 1
        else:
            print(f'  OK {tag}  hops={len(sites)}  root={r["path"]["root"]["kind"]}')

    print('== 2. unreachable closures ==')
    by_fn = {}
    for r in hits:
        if 'closure' not in r:
            continue
        c = r['closure']
        e = by_fn.setdefault(r['fn'], dict(nodes=set(), dead=set(),
                                           capped=set(), hits=[],
                                           cls=set()))
        e['nodes'].update(int(x, 16) for x in c['nodes'])
        e['dead'].update(int(d2['va'], 16) for d2 in c['dead'])
        e['capped'].update(int(x, 16) for x in c['capped'])
        e['hits'].append(r['hit']['use'])
        e['cls'].add('unknown' if r['verdict'].startswith('unknown') else
                     ('noref' if r['verdict'].startswith('unreachable') else '?'))

    all_targets = set()
    for e in by_fn.values():
        all_targets |= e['nodes']
    prim = exec_scan_callers(all_targets)
    ptrrefs = pointer_refs(all_targets)
    adrefs = adrp_scan(all_targets)

    # JSON refs_any for the class-consistency check and the re-read
    json_any = {}
    for r in hits:
        if 'closure' not in r:
            continue
        for e in r['closure'].get('refs_any', []):
            v = int(e['va'], 16)
            json_any.setdefault(v, []).extend(e.get('refs', []))
            json_any.setdefault(v, []).extend(e.get('adrp', []))

    for fn, e in sorted(by_fn.items()):
        nodes, dead, capped = e['nodes'], e['dead'], e['capped']
        cls = e['cls']
        problems = []
        for dv in sorted(dead):
            if prim.get(dv):
                problems.append(f'dead {dv:#x} HAS callers {prim[dv][:3]}')
        n_ptr = sum(len(ptrrefs.get(nd, [])) for nd in nodes)
        n_ad = sum(len(adrefs.get(nd, [])) for nd in nodes)
        if 'noref' in cls:
            if n_ptr or n_ad:
                problems.append(f'no-refs class but refs found on closure nodes '
                                f'(ptr={n_ptr} adrp={n_ad})')
        if 'unknown' in cls:
            if not n_ptr and not n_ad:
                problems.append('unknown class but no refs found on any closure node')
            if not json_any:
                problems.append('unknown class but JSON refs_any is empty')
        for nd in sorted(nodes):
            if nd in capped:
                continue
            for c in prim.get(nd, []):
                site = int(c.split('/')[0], 16)
                enc = enclosing_of(site)
                if enc not in nodes:
                    problems.append(
                        f'node {nd:#x} caller site {site:#x} '
                        f'(fn {enc if enc is None else hex(enc)}) outside closure')
        status = 'OK' if not problems else 'FAIL'
        if problems:
            bad += 1
        print(f"  {status} fn={fn:#x} cls={'+'.join(sorted(cls))} "
              f"nodes={len(nodes)} dead={len(dead)} capped={len(capped)} "
              f"ptr_refs={n_ptr} adrp_refs={n_ad}")
        for p in problems[:8]:
            print('     ', p)

    print('== 3. ref re-read (pointer + adrp, all closure nodes) ==')
    for r in hits:
        if 'closure' not in r:
            continue
        for de in r['closure'].get('refs_any', []):
            va = int(de['va'], 16)
            for rf in de['refs']:
                n_ref += 1
                at = int(rf['at'], 16)
                rr = region_of(at)
                if not rr:
                    print(f'  FAIL ptr ref {at:#x} unmapped')
                    bad += 1
                    continue
                fo = rr[0] + (at - rr[2])
                w = struct.unpack_from('<Q', d, fo)[0]
                ok = (w == va) if rf['kind'] == 'raw-ptr' else \
                     ((w & 0xffffffff) == ((va - BASE) & 0xffffffff))
                if not ok:
                    print(f'  FAIL ptr ref {at:#x} kind={rf["kind"]} '
                          f'w={w:#x} node={va:#x}')
                    bad += 1
            for af in de.get('adrp', []):
                n_adrp += 1
                at = int(af['at'], 16)
                if not adrp_ref_ok(at, va):
                    print(f'  FAIL adrp ref {at:#x} does not compute {va:#x}')
                    bad += 1
    print(f'paths={n_path}  closures={len(by_fn)}  ptr_refs_verified={n_ref}  '
          f'adrp_refs_verified={n_adrp}  failures={bad}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
