#!/usr/bin/env python3
"""Byte-idx corpus scan (2026-11-27) — reachability of each hit's enclosing function.

Builds, over the whole 24A446 kernelcache (lab/kc/kernel-24A446.decompressed):
  * an exact function-start map (LC_FUNCTION_STARTS decoded per fileset kext,
    via lab/kc/funcstarts.py — NOT bti scanning);
  * a caller index over every executable section: BL (call) and B (tail call)
    decoded by encoding arithmetic, edges kept only when the target is a known
    function start;
  * the root set:
      (a) BSD syscall handlers from the sysent table at 0xfffffff007c252d0
          (stride 24, sy_call @ +0),
      (b) Mach trap handlers from mach_trap_table at 0xfffffff007bf4018
          (stride 24, fn @ +8),
      (c) IOKit user-client external-method handlers recovered by earlier
          audits: the curated openable-class tables from
          results/openable_uc_audit_2026-11-25.md, every entry in
          results/selmap_blindspot_2026-11-25/inventory.json, and the
          validated whole-image dispatch census in
          results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json
          (restricted to kexts of the 135 hits + kexts backing the 21
          uid-501-openable classes).
  * forward BFS per root class (bsd / mach / iokit) with parent+call-site
    pointers so a concrete VA path can be reconstructed;
  * for hit functions NOT reached: the upward caller closure over the reverse
    index, its dead ends (no callers at all), and — for every dead end —
    data-reference evidence: chained-fixup pointer words / raw pointers to the
    VA in non-exec sections, and adrp+add address computation in exec sections.
    A dead end with any such reference is 'unknown: indirect call possible',
    never 'not reachable'.

Output: JSON consumed by results/byteidx_reachability_2026-11-27.md.
No existing lab file is modified.

Usage (from repo root):  ~/pwnenv/bin/python lab/kc/byteidx_reach_build.py
"""
import argparse
import bisect
import collections
import json
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lab'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, 'lab')
sys.path.insert(0, 'lab/kc')

from kext_callers import kext_regions                      # noqa: E402
import funcstarts                                          # noqa: E402

KC = 'lab/kc/kernel-24A446.decompressed'
BASE = 0xFFFFFFF007004000
BSD_TABLE = 0xFFFFFFF007C252D0
MACH_TABLE = 0xFFFFFFF007BF4018

BL_MASK = 0xFC000000
BL_OPC = 0x94000000
B_OPC = 0x14000000

HITS = 'results/byteidx_corpus_scan_2026-11-27.jsonl'
OUT_DEFAULT = 'results/byteidx_reachability_2026-11-27.build.json'

# ---- IOKit root sources -------------------------------------------------

# Curated tables (class, kext, short VA, stride, fn_off, cap) — from
# results/openable_uc_audit_2026-11-25.md §1. short VA is the low bits as the
# audit prints them (0xfffffff0<<32 | short).
CURATED = [
    ('AppleM2ScalerCSCDriver', 'com.apple.driver.AppleM2ScalerCSCDriver', 0x7e42e70, 0x30, 8, 12),
    ('AppleJPEGDriver', 'com.apple.driver.AppleJPEGDriver', 0x7e2f7f8, 0x28, 0, 10),
    ('AGXAcceleratorG14P', 'com.apple.AGXG14P', 0x7c98850, 0x30, 8, 7),
    ('AGXAcceleratorG14P', 'com.apple.AGXG14P', 0x7c98a00, 0x30, 8, 5),
    ('H1xANELoadBalancer', 'com.apple.driver.AppleH11ANEInterface', 0x7dcf878, 0x28, 0, 11),
    ('H1xANELoadBalancer', 'com.apple.driver.AppleH11ANEInterface', 0x7dcfaf8, 0x28, 0, 11),
    ('H1xANELoadBalancer', 'com.apple.driver.AppleH11ANEInterface', 0x7dd3910, 0x30, 8, 13),
    ('H1xANELoadBalancer', 'com.apple.driver.AppleH11ANEInterface', 0x7dd61e0, 0x28, 0, 4),
    ('IOSurfaceRoot', 'com.apple.iokit.IOSurface', 0x8077620, 0x28, 0, 60),
    ('IOHIDEventDriver/AppleUserHIDEventService', 'com.apple.iokit.IOHIDFamily', 0x80141e0, None, None, 20),
    ('IOHIDEventDriver/AppleUserHIDEventService', 'com.apple.iokit.IOHIDFamily', 0x8015d00, None, None, 20),
    ('IOHIDEventDriver/AppleUserHIDEventService', 'com.apple.iokit.IOHIDFamily', 0x8016788, None, None, 20),
    ('IOHIDEventDriver/AppleUserHIDEventService', 'com.apple.iokit.IOHIDFamily', 0x8020af0, None, None, 20),
    ('IOHIDEventDriver/AppleUserHIDEventService', 'com.apple.iokit.IOHIDFamily', 0x8022190, None, None, 20),
    ('AppleARMPMUPowerSensor/AppleARMPMUTempSensor', 'com.apple.driver.AppleEmbeddedTempSensor', 0x7d9e350, 0x18, 0, 6),
    ('AHSTemperatureReporter', 'com.apple.driver.AppleHapticsSupportLEAP', 0x7e0ea48, 0x28, 0, 4),
    ('AppleEmbeddedNVMeTemperatureSensor', 'com.apple.iokit.IONVMeFamily', 0x803be40, 0x18, 0, 3),
    ('AppleEmbeddedNVMeTemperatureSensor', 'com.apple.iokit.IONVMeFamily', 0x8041108, 0x18, 0, 18),
]

AUDIT = 'results/openable_uc_audit_2026-11-25.md'
BLINDSPOT = 'results/selmap_blindspot_2026-11-25/inventory.json'
KCTRIAGE = 'results/kctriage_0x18_2026-11-15/kctriage_all_24A446_0x18_validated.json'

# kexts backing the 21 uid-501-openable classes (svcscan_openable_24A446.txt)
OPENABLE_KEXTS = [
    'com.apple.AGXG14P', 'com.apple.driver.AppleHapticsSupportLEAP',
    'com.apple.driver.AppleEmbeddedTempSensor',
    'com.apple.driver.AppleMobileDispH14P-DCP',
    'com.apple.iokit.IONVMeFamily', 'com.apple.driver.AppleTemperatureSensor',
    'com.apple.driver.AppleJPEGDriver', 'com.apple.driver.AppleSEPKeyStore',
    'com.apple.driver.AppleM2ScalerCSCDriver', 'com.apple.driver.AppleM68Buttons',
    'com.apple.driver.AppleBiometricSensor', 'com.apple.driver.AppleProxDriver',
    'com.apple.driver.AppleSPU', 'com.apple.driver.AppleSPURose',
    'com.apple.iokit.IOHIDFamily', 'com.apple.driver.AppleH11ANEInterface',
    'com.apple.iokit.IOSurface',
]


def log(msg):
    print(msg, flush=True)


def load_data():
    d = open(KC, 'rb').read()
    regions = kext_regions(d)
    return d, regions


def exec_regions(regions):
    return [(f0, f1, va, kn, sn) for f0, f1, va, kn, sn in regions
            if ('__text' in sn or sn == '__TEXT_EXEC') and f1 - f0 >= 4]


def build_starts(d, regions):
    """Global function-start map keyed by kext (LC_FUNCTION_STARTS)."""
    kexts = []
    seen = set()
    for f0, f1, va, kn, sn in regions:
        if kn not in seen:
            seen.add(kn)
            kexts.append(kn)
    starts_by_kext = {}
    for kn in kexts:
        try:
            _nm, tb, starts = funcstarts.decode(d, kn)
        except SystemExit as e:
            log(f'  !! {kn}: {e}')
            starts = []
        starts_by_kext[kn] = sorted(starts)
    all_starts = sorted(s for v in starts_by_kext.values() for s in v)
    return starts_by_kext, all_starts


def enclosing(kext, starts_by_kext, va):
    st = starts_by_kext.get(kext)
    if not st:
        return None
    i = bisect.bisect_right(st, va) - 1
    if i < 0:
        return None
    return st[i]


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=OUT_DEFAULT)
    args = ap.parse_args()

    d, regions = load_data()
    log(f'image {KC}: {len(d)} bytes, {len(regions)} sections')

    # ---- function starts
    starts_by_kext, all_starts = build_starts(d, regions)
    starts_set = set(all_starts)
    log(f'function starts: {len(all_starts)} across {len(starts_by_kext)} kexts '
        f'({time.time()-t0:.0f}s)')

    execr = exec_regions(regions)
    sec_names = sorted(set(sn for *_x, sn in execr))
    log(f'executable sections: {len(execr)} ({sec_names})')

    # ownership: start VA -> kext (first wins; VAs are unique per range)
    owner = {}
    for kn, st in starts_by_kext.items():
        for s in st:
            owner.setdefault(s, kn)

    # ---- BL / B caller index restricted to known starts
    fwd = collections.defaultdict(list)   # caller_fn -> [(target, site, kind)]
    rev = collections.defaultdict(list)   # target    -> [(caller_fn, site, kind)]
    sorted_starts = np.array(all_starts, dtype=np.uint64)
    n_starts = len(sorted_starts)
    n_edges = 0
    n_orphan_sites = 0
    n_no_fn = 0

    for ri, (f0, f1, rva, kn, sn) in enumerate(execr):
        n = (f1 - f0) // 4
        w = np.frombuffer(d, dtype='<u4', offset=f0, count=n)
        op = w & np.uint32(BL_MASK)
        is_br = (op == np.uint32(BL_OPC)) | (op == np.uint32(B_OPC))
        idx = np.nonzero(is_br)[0]
        if idx.size == 0:
            continue
        raw = w[idx]
        off = (raw & np.uint32(0x03FFFFFF)).astype(np.int64)
        off = np.where(off & 0x02000000, off - 0x04000000, off)
        delta = idx.astype(np.int64) * 4 + off * 4
        sva = np.uint64(rva)
        tgt = (sva.astype(np.int64) + delta).astype(np.uint64)
        pos = np.searchsorted(sorted_starts, tgt)
        pos_c = np.minimum(pos, n_starts - 1)
        valid = (pos < n_starts) & (sorted_starts[pos_c] == tgt)
        if not valid.any():
            continue
        idx_v = idx[valid]
        tgt_v = tgt[valid]
        site_v = (sva.astype(np.int64) +
                  idx_v.astype(np.int64) * 4).astype(np.uint64)
        kind_v = (raw[valid] & np.uint32(BL_MASK)) == np.uint32(BL_OPC)
        # enclosing function of each site: bisect within this kext's starts
        st_kext = starts_by_kext.get(kn, [])
        if st_kext:
            arr = np.array(st_kext, dtype=np.uint64)
            p2 = np.searchsorted(arr, site_v.astype(np.uint64), side='right') - 1
            ok2 = p2 >= 0
            enc = np.where(ok2, arr[np.maximum(p2, 0)], np.uint64(0))
            ok2 &= (arr[np.maximum(p2, 0)] <= site_v.astype(np.uint64)) & \
                   (np.array([owner.get(int(x), '') == kn for x in enc]))
            fn_of_site = np.where(ok2, enc, np.uint64(0)).tolist()
        else:
            fn_of_site = [0] * len(tgt_v)
        for t, s, k, f in zip(tgt_v.tolist(), site_v.tolist(),
                              kind_v.tolist(), fn_of_site):
            if f == 0:
                n_no_fn += 1
                continue
            f = int(f)
            rev[t].append((f, int(s), 1 if k else 0))
            fwd[f].append((t, int(s), 1 if k else 0))
            n_edges += 1
        # count sites that matched no function start at all
        n_orphan_sites += idx.size - idx_v.size
        if (ri + 1) % 1000 == 0:
            log(f'  edges {n_edges}  regions {ri+1}/{len(execr)}  '
                f'({time.time()-t0:.0f}s)')
    log(f'caller index: {n_edges} edges (BL+B, target = known function start) '
        f'from {len(fwd)} caller functions into {len(rev)} targets; '
        f'orphan branch sites (target not a start): {n_orphan_sites}; '
        f'edges dropped (no enclosing fn): {n_no_fn} ({time.time()-t0:.0f}s)')

    # ---- roots
    roots = []   # dicts
    kstarts = set(starts_by_kext.get('com.apple.kernel', []))

    def fixup(w):
        return BASE + (w & 0xffffffff)

    def qva(va):
        for f0, f1, v, kn, sn in regions:
            if v <= va < v + (f1 - f0):
                return struct.unpack_from('<Q', d, f0 + (va - v))[0]
        return None

    # (a) BSD sysent
    i = 0
    while i < 2000:
        base = BSD_TABLE + i * 24
        w = qva(base)
        if w is None:
            break
        call = fixup(w)
        if call not in kstarts:
            break
        pk = qva(base + 16)
        roots.append(dict(kind='bsd', idx=i, va=call,
                          arg_bytes=(pk >> 32) & 0xffff,
                          narg=(pk >> 48) & 0xffff, flags=pk & 0xffffffff))
        i += 1
    log(f'roots: BSD sysent handlers {i}')

    # (b) mach traps
    j = 0
    while j < 1000:
        w = qva(MACH_TABLE + j * 24 + 8)
        if w is None:
            break
        fn = fixup(w)
        if fn not in kstarts:
            break
        roots.append(dict(kind='mach', idx=j, va=fn))
        j += 1
    log(f'roots: mach trap handlers {j}')

    # (c) IOKit
    def add_iokit(va, kext, cls, table, sel, openable, source):
        if va in starts_set:
            roots.append(dict(kind='iokit', va=va, kext=kext, cls=cls,
                              table=table, sel=sel, openable=bool(openable),
                              source=source))
            return True
        return False

    n_iok = 0
    # curated
    for cls, kn, short, stride, fn_off, cap in CURATED:
        tva = 0xfffffff000000000 | short
        if stride is None:   # auto-pick 0x28 (fns @0) vs 0x30 (fns @8)
            best = None
            for st, fo in ((0x28, 0), (0x30, 8)):
                cnt = 0
                for k in range(cap):
                    fn = fixup(qva(tva + k * st + fo))
                    if fn in starts_set and owner.get(fn) == kn:
                        cnt += 1
                    elif k > 0:
                        break
                if best is None or cnt > best[2]:
                    best = (st, fo, cnt)
            stride, fn_off = best[0], best[1]
        for k in range(cap):
            fn = fixup(qva(tva + k * stride + fn_off))
            if fn not in starts_set or owner.get(fn) != kn:
                break
            if add_iokit(fn, kn, cls, hex(tva), k, True, 'audit-curated'):
                n_iok += 1
    log(f'roots: iokit curated {n_iok}')

    # blindspot inventory (all entries; openable flag as recorded)
    n_bs = 0
    if os.path.exists(BLINDSPOT):
        b = json.load(open(BLINDSPOT))
        osvc = b.get('openable_service', {})
        for e in b['entries']:
            va = int(e['handler_va'], 16)
            kn = e['kext']
            cls = osvc.get(kn, kn)
            if add_iokit(va, kn, cls, e['map_base'], e['selector'],
                         e.get('kext_openable', False), 'selmap-blindspot'):
                n_bs += 1
    log(f'roots: iokit blindspot {n_bs}')

    # kctriage validated tables for kexts of hits + openable kexts
    hit_kexts = set(json.loads(l)['kext']
                    for l in open(HITS))
    want_kexts = hit_kexts | set(OPENABLE_KEXTS)
    n_kc = 0
    if os.path.exists(KCTRIAGE):
        c = json.load(open(KCTRIAGE))
        for t in c['tables']:
            kn = t['kext']
            if kn not in want_kexts or kn == 'com.apple.kernel':
                continue
            tva = t['va']
            openable = kn in OPENABLE_KEXTS
            for e in t['entries']:
                fn = e['fn']
                if add_iokit(fn, kn, kn, hex(tva), e['sel'], openable, 'kctriage'):
                    n_kc += 1
    log(f'roots: iokit kctriage {n_kc}')

    # dedupe roots by (kind, va): merge provenance
    root_by = {}
    for r in roots:
        key = (r['kind'], r['va'])
        if key in root_by:
            root_by[key]['provenance'].append(r)
        else:
            r['provenance'] = [r]
            root_by[key] = r
    roots = sorted(root_by.values(), key=lambda r: (r['kind'], r['va']))
    log(f'roots total (deduped): {len(roots)}')

    # ---- BFS per class
    def bfs(seed_roots):
        seen = {}
        dq = collections.deque()
        for k, r in enumerate(seed_roots):
            va = r['va']
            if va not in seen:
                seen[va] = (None, None, k, 0)
                dq.append(va)
        while dq:
            u = dq.popleft()
            _p, _s, _rk, dep = seen[u]
            for (v, site, kind) in fwd.get(u, ()):
                if v not in seen:
                    seen[v] = (u, site, _rk, dep + 1)
                    dq.append(v)
        return seen

    reach = {}
    for kls in ('bsd', 'mach', 'iokit'):
        seeds = [r for r in roots if r['kind'] == kls]
        reach[kls] = bfs(seeds)
        log(f'reach[{kls}]: {len(reach[kls])} functions from {len(seeds)} roots '
            f'({time.time()-t0:.0f}s)')

    # ---- hits
    hits = [json.loads(l) for l in open(HITS)]
    log(f'hits: {len(hits)}')

    # pass 1: attribute enclosing function, classify reachability
    recs = []
    uniq_unreached_fn = {}
    for h in hits:
        use = int(h['use'], 16)
        kn = h['kext']
        fn = enclosing(kn, starts_by_kext, use)
        rec = dict(hit=h, use=use, kext=kn, fn=None, fn_kext=None)
        if fn is None:
            rec['verdict'] = 'unattributed (no enclosing function start)'
            recs.append(rec)
            continue
        rec['fn'] = fn
        rec['fn_kext'] = owner.get(fn, kn)
        got = {}
        for kls in ('bsd', 'mach', 'iokit'):
            if fn in reach[kls]:
                got[kls] = True
        rec['reach_classes'] = sorted(got)
        if got:
            rec['verdict'] = 'reachable:' + '+'.join(rec['reach_classes'])
        recs.append(rec)
        if not got:
            uniq_unreached_fn.setdefault(fn, []).append(len(recs) - 1)

    log(f'unique unreached functions: {len(uniq_unreached_fn)}')

    # ---- upward closures for unreached functions
    def upward(fn, cap=4000, maxdepth=10):
        seen = {fn: 0}
        dq = collections.deque([fn])
        dead, capped = [], []
        while dq:
            u = dq.popleft()
            dp = seen[u]
            cs = rev.get(u, ())
            if not cs:
                dead.append(u)
                continue
            if dp >= maxdepth:
                capped.append(u)
                continue
            for (cf, _s, _k) in cs:
                if cf not in seen:
                    seen[cf] = dp + 1
                    dq.append(cf)
                    if len(seen) > cap:
                        return seen, dead, capped + [u]
        return seen, dead, capped

    closures = {}
    for fn in uniq_unreached_fn:
        seen, dead, capped = upward(fn)
        closures[fn] = dict(size=len(seen), maxdepth=max(seen.values()),
                            dead=sorted(dead), capped=sorted(capped),
                            nodes=sorted(seen))

    # ---- reference evidence for every closure node
    # (a reference on ANY node of the closure is an indirect entry point into it,
    #  so classification looks at all nodes; dead ends are reported separately)
    dead_all = set()
    nodes_all = set()
    for c in closures.values():
        dead_all.update(c['dead'])
        nodes_all.update(c['nodes'])
    log(f'dead-end functions: {len(dead_all)}; closure nodes to resolve: {len(nodes_all)}')

    refs = collections.defaultdict(list)   # va -> [(ref_va, kext, section, kind)]
    adrp_refs = collections.defaultdict(list)
    if nodes_all:
        lo2va = {}
        for va in nodes_all:
            lo2va[(va - BASE) & 0xffffffff] = va
        lows = np.array(sorted(lo2va), dtype=np.uint64)
        dead_np = np.array(sorted(nodes_all), dtype=np.uint64)
        for f0, f1, va, kn, sn in regions:
            if '__text' in sn or sn == '__TEXT_EXEC':
                continue
            cnt = (f1 - f0) // 8
            if cnt <= 0:
                continue
            w = np.frombuffer(d, dtype='<u8', offset=f0, count=cnt)
            low = (w & np.uint64(0xFFFFFFFF))
            pos = np.searchsorted(lows, low)
            posc = np.minimum(pos, len(lows) - 1)
            m = (pos < len(lows)) & (lows[posc] == low)
            if m.any():
                ii = np.nonzero(m)[0]
                for x in ii.tolist():
                    tgt = lo2va[int(low[x])]
                    refs[tgt].append((va + x * 8, kn, sn, 'fixup-low32'))
            # raw absolute pointer (whole 8-byte word == VA)
            rm = np.isin(w, dead_np)
            if rm.any():
                for x in np.nonzero(rm)[0].tolist():
                    refs[int(w[x])].append((va + x * 8, kn, sn, 'raw-ptr'))
        log(f'ref scan done ({time.time()-t0:.0f}s)')

    # adrp+add address-taken scan, filtered to closure nodes
    target_set = set(nodes_all)
    adrp_refs = collections.defaultdict(list)
    try:
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        md.detail = False
        for f0, f1, va, kn, sn in execr:
            blob = d[f0:f1]
            last_adrp = {}
            for ins in md.disasm(blob, va, count=0):
                mn = ins.mnemonic
                if mn == 'adrp':
                    try:
                        dst = ins.op_str.split(',')[0].strip()
                        imm = int(ins.op_str.split('#')[-1], 0)
                    except Exception:
                        last_adrp.clear()
                        continue
                    last_adrp[dst] = (imm, ins.address)
                elif mn == 'add' and '#' in ins.op_str:
                    parts = [p.strip() for p in ins.op_str.split(',')]
                    if len(parts) >= 3:
                        dst, src = parts[0], parts[1]
                        if src in last_adrp and parts[2].startswith('#'):
                            try:
                                imm = int(parts[2][1:].split()[0], 0)
                            except Exception:
                                continue
                            if 'lsl #12' in ins.op_str.replace(' ', ' #') or \
                               'lsl#12' in ins.op_str.replace(' ', ''):
                                imm <<= 12
                            base_imm, _site = last_adrp[src]
                            tgt = base_imm + imm
                            if tgt in target_set:
                                adrp_refs[tgt].append((ins.address, kn, sn))
                if mn in ('b', 'bl', 'ret', 'br', 'blr', 'blraa', 'blraaz',
                          'blrab', 'blrabz', 'braa', 'braaz', 'brab', 'brabz'):
                    last_adrp.clear()
        log(f'adrp+add scan done ({time.time()-t0:.0f}s)')
    except Exception as e:
        log(f'adrp scan failed: {e!r}')

    # ---- per-hit final verdicts
    for rec in recs:
        fn = rec.get('fn')
        if fn is None:
            continue
        got = rec['reach_classes']
        if got:
            rec['reach_map'] = {}
            for k in ('bsd', 'mach', 'iokit'):
                if k not in got:
                    continue
                seenk = reach[k]
                cur = fn
                nodes, sites2 = [], []
                while True:
                    p, s, rk, dep = seenk[cur]
                    nodes.append(cur)
                    if p is None:
                        rootk = [r for r in roots if r['kind'] == k][rk]
                        break
                    sites2.append(s)
                    cur = p
                nodes.reverse()
                sites2.reverse()
                rec['reach_map'][k] = dict(
                    root={kk: (hex(vv) if kk == 'va' else vv)
                          for kk, vv in rootk.items() if kk != 'provenance'},
                    depth=seenk[fn][3],
                    fns=[hex(x) for x in nodes],
                    call_sites=[hex(x) for x in sites2],
                )
            # reconstruct path from the highest-priority class
            for k in ('bsd', 'mach', 'iokit'):
                if k in got:
                    kls = k
                    break
            pm = rec['reach_map'][kls]
            rec['path'] = dict(root_class=kls, root=pm['root'],
                               fns=pm['fns'], call_sites=pm['call_sites'])
            # do other classes also reach it?
            rec['also_reached_by'] = [k for k in ('bsd', 'mach', 'iokit')
                                      if k in got and k != kls]
        else:
            c = closures[fn]
            dead = c['dead']
            refs_any = []
            for dv in sorted(c['nodes']):
                rr = refs.get(dv, [])
                ar = adrp_refs.get(dv, [])
                if rr or ar:
                    refs_any.append(dict(
                        va=hex(dv), kext=owner.get(dv),
                        refs=[dict(at=hex(a), kext=k, sec=s, kind=kd)
                              for a, k, s, kd in rr[:6]],
                        n_refs=len(rr),
                        adrp=[dict(at=hex(a), kext=k, sec=s) for a, k, s in ar[:6]],
                        n_adrp=len(ar)))
            dd = []
            for dv in dead:
                rr = refs.get(dv, [])
                ar = adrp_refs.get(dv, [])
                dd.append(dict(
                    va=hex(dv), kext=owner.get(dv),
                    refs=[dict(at=hex(a), kext=k, sec=s, kind=kd) for a, k, s, kd in rr[:6]],
                    n_refs=len(rr),
                    adrp=[dict(at=hex(a), kext=k, sec=s) for a, k, s in ar[:6]],
                    n_adrp=len(ar),
                ))
            if refs_any:
                rec['verdict'] = ('unknown: no BL/B caller chain; indirect-only '
                                  'reference(s) on closure node(s)')
            else:
                rec['verdict'] = ('unreachable-in-graph: no callers and no reference '
                                  'found (closure fully statically unreferenced)')
            rec['closure'] = dict(size=c['size'], maxdepth=c['maxdepth'],
                                  capped=[hex(x) for x in c['capped']],
                                  nodes=[hex(x) for x in c['nodes']],
                                  dead=dd, refs_any=refs_any)
            if c['capped']:
                rec['verdict'] += f" (closure truncated at depth cap: {len(c['capped'])} boundary node(s))"

    # ---- summary + save
    cnt = collections.Counter()
    for rec in recs:
        v = rec['verdict']
        if v.startswith('reachable'):
            for k in rec['reach_classes']:
                cnt['reach_' + k] += 1
            cnt['reachable_any'] += 1
            # strongest root quality for iokit cases
            if 'iokit' in rec['reach_classes'] and 'bsd' not in rec['reach_classes'] \
               and 'mach' not in rec['reach_classes']:
                prov = rec['path']['root']
                cnt['reach_iokit_openable' if prov.get('openable') else
                    'reach_iokit_secondary'] += 1
        elif v.startswith('unknown'):
            cnt['unknown_indirect'] += 1
        elif v.startswith('unreachable'):
            cnt['unreachable_no_refs'] += 1
        else:
            cnt['other'] += 1
    log('summary: ' + ', '.join(f'{k}={v}' for k, v in sorted(cnt.items())))

    # compact per-hit lines for eyeballing
    for rec in recs:
        h = rec['hit']
        fn = rec.get('fn')
        fns = hex(fn) if fn else '?'
        extra = ''
        if 'path' in rec:
            extra = 'root=' + rec['path']['root'].get('kind', '?') + ':' + \
                    str(rec['path']['root'].get('idx', rec['path']['root'].get('cls', '')))
        elif 'closure' in rec:
            dn = len(rec['closure']['dead'])
            nd = sum(1 for d in rec['closure']['dead']
                     if d['n_refs'] or d['n_adrp'])
            extra = f'dead={dn} with_refs={nd}'
        log(f"  {h['use']}  fn={fns}  {h['kext']:52s} {rec['verdict']}  {extra}")

    # strip the circular provenance before dump
    for r in roots:
        r['provenance'] = [dict(kind=p.get('kind'), va=hex(p.get('va', 0)),
                                source=p.get('source'), cls=p.get('cls'),
                                openable=p.get('openable'))
                           for p in r['provenance']]

    out = dict(image=KC, n_hits=len(hits), n_roots=len(roots),
               n_edges=n_edges, summary=dict(cnt),
               roots=roots, hits=recs)
    with open(args.out, 'w') as f:
        json.dump(out, f, indent=1, default=str)
    log(f'[written {args.out}] ({time.time()-t0:.0f}s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
