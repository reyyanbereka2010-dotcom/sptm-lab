#!/usr/bin/env python3
"""Render results/byteidx_reachability_2026-11-27.md from the build JSON.

New script (2026-11-27). Reads the machine output of lab/kc/byteidx_reach_build.py
(verified by lab/kc/byteidx_reach_verify.py, 0 failures) and renders the
per-hit reachability table, the reachable call paths, and the two
non-reachable classes. No lab file is modified.
"""
import json
import collections
import os
import sys

BUILD = 'results/byteidx_reachability_2026-11-27.build.json'
SYMS = 'lab/kc/kernel-24A446.decompressed.symbols.json'
OUT = 'results/byteidx_reachability_2026-11-27.md'

d = json.load(open(BUILD))
syms = json.load(open(SYMS)) if os.path.exists(SYMS) else {}
hits = d['hits']
roothits = [r for r in hits if r['verdict'].startswith('reachable')]
unk = [r for r in hits if r['verdict'].startswith('unknown')]
noref = [r for r in hits if r['verdict'].startswith('unreachable')]

# ---- group closures by fn
closures = {}
for r in hits:
    if 'closure' not in r:
        continue
    e = closures.setdefault(r['fn'], dict(rec=r, hits=[]))
    e['hits'].append(r)


def name(va):
    return syms.get(str(int(va, 16)), '') if isinstance(va, str) else syms.get(str(va), '')


def short_root(root):
    k = root['kind']
    if k == 'bsd':
        nm = name(root['va'])
        return 'BSD #%d %s%s' % (root['idx'], nm or 'handler', ' @' + root['va'] if not nm else '')
    if k == 'mach':
        nm = name(root['va'])
        return 'mach trap #%d %s' % (root['idx'], nm or '@' + root['va'])
    if k == 'iokit':
        src = 'openable-21' if root.get('openable') else 'census (openability unproven)'
        return 'IOKit %s sel %s (table %s; %s)' % (
            root.get('cls'), root.get('sel'), root.get('table'), src)
    return k


def cell_for(r):
    v = r['verdict']
    if v.startswith('reachable'):
        parts = []
        for k in ('bsd', 'mach', 'iokit'):
            if k in r.get('reach_map', {}):
                parts.append(short_root(r['reach_map'][k]['root']))
        return 'reachable — ' + '; '.join(parts) + '; path §3'
    if v.startswith('unknown'):
        c = r['closure']
        ra = c.get('refs_any') or []
        if ra:
            node = ra[0]['va']
            refs = []
            for x in ra[0]['refs'][:2]:
                refs.append('%s (%s/%s)' % (x['at'], x['kext'].split('.')[-1], x['sec']))
            for x in ra[0]['adrp'][:2]:
                refs.append('%s (adrp+add, %s/%s)' % (x['at'], x['kext'].split('.')[-1], x['sec']))
        else:
            node = c['dead'][0]['va']
            refs = ['(none)']
        n_dead = len(c['dead'])
        return ('unknown (indirect-only): no BL/B caller; closure node %s%s'
                ' ref %s' % (node, '' if n_dead == 1 else ' (dead ends: %d)' % n_dead,
                             ', '.join(refs)))
    if v.startswith('unreachable'):
        c = r['closure']
        return ('not reachable (static): no caller; no reference of any kind'
                ' (ptr/adrp/low32/movk) on any closure node — fn %s' % c['dead'][0]['va'])
    return v


def main():
    out = []
    w = out.append
    w('<!--')
    w('[INPUT]: results/byteidx_corpus_scan_2026-11-27.jsonl (135 hits);')
    w('        lab/kc/byteidx_reach_build.py (new: caller index + roots + BFS),')
    w('        lab/kc/byteidx_reach_verify.py (new: independent re-check);')
    w('        sysent 0xfffffff007c252d0, mach_trap_table 0xfffffff007bf4018;')
    w('        recovered IOKit tables (openable_uc_audit_2026-11-25, selmap_blindspot,')
    w('        kctriage census 0x18 validated); symbols.json for names.')
    w('[OUTPUT]: per-hit reachability table, reachable call paths, the unknown/no-ref')
    w('          classes with their evidence; machine data in the .build.json.')
    w('[POS]: reachability leg of the 135-hit byteidx corpus scan; complements')
    w('       vmcomp_wkdm_offset_2026-11-27.md (kernel WKDM) and apfs_purgeable_* (apfs).')
    w('-->')
    w('')
    w('# Byte-idx corpus scan — enclosing-function reachability (A=24A446, iOS 27.0.1) — 2026-11-27')
    w('')
    w('Scope: for every one of the 135 hits in `results/byteidx_corpus_scan_2026-11-27.jsonl`')
    w('(unvalidated byte-load used as an array index, found by `lab/kc/byteidx_corpus_scan.py`),')
    w('decide whether the **enclosing function** is reachable from an app-reachable kernel entry')
    w('point: a BSD syscall handler (sysent), a Mach trap handler (mach_trap_table), or an IOKit')
    w('user-client external method (recovered dispatch tables). Boundaries are LC_FUNCTION_STARTS')
    w('(`lab/kc/funcstarts.py`), never bti scanning.')
    w('')
    w('Tooling: `lab/kc/byteidx_reach_build.py` builds a whole-image caller index over every')
    w('executable section — BL (call) and B (tail-call), target = known function start — and runs')
    w('a forward BFS from every root (per root class). For hit functions not reached it walks the')
    w('upward caller closure and annotates every dead end (no callers) with data-reference')
    w('evidence: chained-fixup pointer words / raw pointers in non-exec sections and adrp+add')
    w('address-taken sites in code. `lab/kc/byteidx_reach_verify.py` re-derives every claim')
    w('independently: 7/7 call paths re-decoded hop-by-hop, 55/55 closures checked for')
    w('completeness and class-consistent evidence, 350 pointer refs + 23 adrp refs re-read —')
    w('**0 failures**.')
    w('')
    w('**"Reachable"** below means: control can flow from the root to the function over direct')
    w('BL/B edges (tail calls included) — each hop hand-verified by decoding the call site.')
    w('**"Unknown (indirect-only)"** means: no direct caller chain exists, but the dead end is')
    w('pointer-referenced (dispatch table / vtable / PAC callback / adrp-computed address), so an')
    w('indirect inbound call cannot be excluded — this is *not* "not reachable".')
    w('**"Not reachable (static)"** is reserved for functions with no inbound reference of any')
    w('kind at all (see §5 for the six checks run).')
    w('')
    w('## 1. Bottom line')
    w('')
    n_r_bsd = len([r for r in roothits if 'bsd' in r['reach_map']])
    n_r_mach = len([r for r in roothits if 'mach' in r['reach_map']])
    n_r_iok = len([r for r in roothits if 'iokit' in r['reach_map']])
    n_r_iok_open = len([r for r in roothits if 'iokit' in r['reach_map']
                        and r['reach_map']['iokit']['root'].get('openable')])
    w('| class | hits | note |')
    w('|---|---:|---|')
    w('| **reachable** | **7** | 5 via BSD syscall roots (4 of them also via Mach trap #11); '
      '1 via a recovered IOKit table of a uid-501-openable class; 1 via a census IOKit table '
      '(openability unproven) |')
    w('| — via BSD syscall handler | %d | #405 msync_nocancel (4 hits), #435 pid_hibernate (1 hit) |' % n_r_bsd)
    w('| — via Mach trap handler | %d | trap #11 mach_vm_purgable_control_trap (same 4 kernel hits) |' % n_r_mach)
    w('| — via IOKit external method | %d | AppleEmbeddedNVMeTemperatureSensor sel 6 '
      '(openable class); apfs census table sel 12 (unproven openability) |' % n_r_iok)
    n_unk = len(unk)
    n_noref = len(noref)
    unk_closures = len(set(r['fn'] for r in unk))
    noref_closures = len(set(r['fn'] for r in noref))
    w('| **unknown — indirect-only** | **%d** | no BL/B caller chain; closure '
      'node(s) pointer/adrp-referenced → indirect inbound call possible, cannot '
      'be excluded |' % n_unk)
    w('| **not reachable (static)** | **%d** | enclosing closures have no caller, '
      'pointer, adrp, literal-32 or movz/movk reference to any node |' % n_noref)
    w('| total | 135 | |')
    w('')
    w('All 7 reachable paths end in functions that were already on the triage board, not in new')
    w('leads: the kernel WKDM decompressor (`0xfffffff00a1f1000`, analyse by')
    w('`vmcomp_wkdm_offset_2026-11-27.md` — reachable but fed by kernel-produced compressed')
    w('pages), a hibernate-path kernel function (`0xfffffff00a1f12c0`), and an IONVMe')
    w('temperature-sensor selector with fixed-size dispatch. The remaining 128 hits cannot be')
    w('shown reachable: 110 sit behind indirect-only references and 18 sit in functions with no')
    w('static inbound reference at all.')
    w('')
    w('## 2. The 135 hits, one row each')
    w('')
    w('`fn` = enclosing function (LC_FUNCTION_STARTS). Class: R = reachable, U = unknown')
    w('(indirect-only), N = not reachable (static). Full paths for R rows are in §3; the U/N')
    w('groups are broken out in §4/§5.')
    w('')
    w('| hit VA | fn VA | kext | cls | reachable-from / why not |')
    w('|---|---|---|---|---|')
    for r in sorted(hits, key=lambda r: (r['kext'], r['use'])):
        v = r['verdict']
        cls = 'R' if v.startswith('reachable') else ('U' if v.startswith('unknown') else 'N')
        w('| `%s` | `%s` | %s | %s | %s |' % (
            r['hit']['use'], hex(r['fn']) if r.get('fn') else '-',
            r['kext'].replace('com.apple.', ''), cls, cell_for(r)))
    w('')
    w('## 3. Reachable paths (7 hits → 5 distinct paths; depth = BL hops from the root)')
    w('')
    seen_paths = set()
    for r in roothits:
        for kls in ('bsd', 'mach', 'iokit'):
            rm = r.get('reach_map', {}).get(kls)
            if not rm:
                continue
            key = (kls, tuple(rm['fns']))
            if key in seen_paths:
                continue
            seen_paths.add(key)
            root = rm['root']
            w('### %s' % short_root(root))
            w('')
            w('reaches `%s` (depth %d), delivering hits: %s' % (
                hex(r['fn']), rm['depth'],
                ', '.join(sorted(h['hit']['use'] for h in roothits
                                 if h.get('reach_map', {}).get(kls, {}).get('fns') == rm['fns']))))
            w('')
            w('```')
            fns, sites = rm['fns'], rm['call_sites']
            for i, f in enumerate(fns):
                nm = name(f)
                prefix = '  ' if i == 0 else '    '
                if i:
                    w('%sbl@%s' % (prefix, sites[i - 1]))
                w('%s%s%s' % (prefix, f, ('  <%s>' % nm) if nm else ''))
            w('```')
            w('')
    w('Notes. The kernel paths are rooted in the sysent handlers `msync_nocancel` (#405,')
    w('narg=12) and `pid_hibernate` (#435, narg=4); every hop was re-decoded from the call-site')
    w('instruction. The IONVMe handler `0xfffffff009afc6e0` is selector 6 of the')
    w('`AppleEmbeddedNVMeTemperatureSensor` table at `0xfffffff008041108` (openable class,')
    w('uid-501-proven). The apfs handler `0xfffffff00a01e6b0` is selector 12 of the census table')
    w('`0xfffffff0080f0108`; apfs is not one of the 21 uid-501-openable services, so that root is')
    w('secondary evidence (see §7).')
    w('')
    w('## 4. Unknown — indirect-only (%d hits, %d closures)' % (n_unk, unk_closures))
    w('')
    w('For each closure: the hit function cannot be reached by any BL/B chain from any root; its')
    w('upward chain dead-ends at the function(s) listed, which are address-taken (pointer table,')
    w('PAC callback, or adrp+add computed) — an indirect inbound edge is possible but invisible')
    w('to a direct-branch graph. This is the "unknown: indirect call at <VA>" bucket.')
    w('')
    w('| closure fn | kext | hits | dead end(s) | first reference(s) |')
    w('|---|---|---:|---|---|')
    for fn in sorted(closures):
        e = closures[fn]
        if not e['rec']['verdict'].startswith('unknown'):
            continue
        c = e['rec']['closure']
        deads = [dd['va'] for dd in c['dead']]
        refs = []
        for ra in c.get('refs_any', []):
            for x in ra['refs'][:1]:
                refs.append('%s (ptr @node %s)' % (
                    x['at'], ra['va']))
            if not ra['refs']:
                for x in ra['adrp'][:1]:
                    refs.append('%s (adrp+add @node %s)' % (x['at'], ra['va']))
        w('| `%s` | %s | %d | %s | %s |' % (
            hex(fn), e['rec']['kext'].replace('com.apple.', ''), len(e['hits']),
            ', '.join('`%s`' % x for x in deads[:3]) + (' …' if len(deads) > 3 else ''),
            '; '.join(refs[:3]) + (' …' if len(refs) > 3 else '')))
    w('')
    w('Shape of the evidence (spot examples):')
    w('')
    w('* The apfs validation-site function `0xfffffff009ff2c2c` (the known purgeable-OOB')
    w('  consumer, hits `0x9ff315c`/`0x9ff3164`) has no BL/B caller: it is computed and')
    w("  PAC-signed at `0x9ff114c` (adrp x16,#0x9ff2000; add x16,x16,#0xc2c; pacia x16,x17)")
    w('  and invoked with `blraa` by the purgeable-record iterator — an indirect PAC callback,')
    w('  gated upstream by the APFS ioctl per `apfs_purgeable_reachability_2026-11-25.md`.')
    w('* PMGR `0x8f6da8c` and Multitouch `0x8f07b6c` (and siblings) are referenced from 8-byte')
    w('  chained-pointer arrays in their kext `__const` (e.g. `0x7e983e0`, `0x7e86c20`) mixed')
    w('  with `com.apple.kernel` targets — driver ops/callback tables; an indirect caller is')
    w('  possible, so these stay unknown.')
    w('* Of the 110 unknown hits, 78 have their first referenced node referenced from')
    w('  8-byte chained-pointer tables in that node\'s own kext `__const` (e.g.')
    w('  AppleFSCompression, DiskImages), 16 from adrp+add-computed addresses, 16 from')
    w('  tables in sibling kexts or a pointer+adrp mix. For')
    w('  AppleFSCompression and DiskImages this matches the prior triage (compiler switch')
    w('  dispatch: ldr from table + `braa` with PAC diversifier), i.e. table-relative, not')
    w('  user-indexed, control flow.')
    w('')
    w('## 5. Not reachable (static) — %d hits, %d functions' % (n_noref, noref_closures))
    w('')
    w('These hit functions live in closures with **no inbound reference of any kind**')
    w('(checked on every closure node, dead ends included):')
    w('')
    w('| fn | kext | hits | what it is / why there is no edge |')
    w('|---|---|---:|---|')
    note = {
        0xfffffff008dc935c: 'M2Scaler permutation-builder (taint scan says locally built); '
                            'no static reference at all',
        0xfffffff008fa9a44: 'PMGR helper (hardware kext, not app-openable)',
        0xfffffff00933fa68: 'CLPC helper; its caller-chain dead-ends one level up at '
                            '0xfffffff00933fbac — no static reference to either',
        0xfffffff0094c5560: 'AudioDMA helper (hardware kext)',
        0xfffffff00a1f1680: 'kernel fn next to the WKDM decompressor — no caller/ref',
        0xfffffff00a1f1940: 'kernel fn next to the WKDM decompressor — no caller/ref',
    }
    for fn in sorted(closures):
        e = closures[fn]
        if not e['rec']['verdict'].startswith('unreachable'):
            continue
        w('| `%s` | %s | %d | %s |' % (
            hex(fn), e['rec']['kext'].replace('com.apple.', ''), len(e['hits']),
            note.get(fn, 'no static inbound edge')))
    w('')
    w('Negative checks executed for each of these functions (all re-verified):')
    w('')
    w('1. BL/B scan of every executable section (per-section PC mapping) — 0 callers.')
    w('2. Whole-file BL/B scan with the constant-delta mapping (find_callers_bl style) — 0 callers.')
    w('3. 8-byte chained-fixup low32 / raw-pointer scan of every non-exec section — 0 refs.')
    w('4. adrp+add address-taken scan of all code — 0 refs.')
    w('5. Any 4-byte-aligned u32 == (VA − 0xfffffff007004000) anywhere in the image — 0 hits')
    w('   (catches 32-bit pointer tables and literal pools).')
    w('6. movz/movk construction tracker over all 7.3M executable instructions — 0 constructions.')
    w('')
    w('The honest statement: **no static control-transfer or data reference to any')
    w('function in these closures exists in the image**. Runtime registration via a')
    w('mechanism that leaves no static trace')
    w('(e.g. an address synthesized by arithmetic the scan cannot follow, or patched in by the')
    w('loader) can never be excluded from statics alone, but there is no evidence for one.')
    w('')
    w('## 6. Known-noise cross-check (per the standing triage notes)')
    w('')
    w('* **kernel 0xa1f106c / WKDM** — reached (see §3): BSD #405 `msync_nocancel` and Mach #11')
    w('  `mach_vm_purgable_control_trap` both reach `0xfffffff00a1f1000`, the WKDM page')
    w('  decompressor; input invariant is the compressor\'s, per `vmcomp_wkdm_offset_2026-11-27.md`.')
    w('  Its neighbours `0xa1f1680`/`0xa1f1940` (5 hits) are the two functions with no static')
    w('  reference at all.')
    w('* **AppleM2ScalerCSCDriver** — 14 hits: 10 in `0x8dc935c` (no static inbound reference)')
    w('  and 4 in `0x8dc96d0` (indirect-only, refs in M2Scaler `__const`). This is consistent')
    w('  with the taint pass verdict (locally-built permutation table, index not derived from')
    w('  arguments) — reachability adds no new concern.')
    w('* **AppleFSCompression / DiskImages** — indirect-only (U): consistent with the prior')
    w('  compiler-switch-dispatch triage; their references are table entries, not a call path')
    w('  from any root.')
    w('* **Hardware kexts** (PMGR, SPMI, CLPC, InterruptControllerV2, BasebandPCIMAVPDP, MCA2,')
    w('  PhoneBTM, PPMCPMS, ALSColorSensor, DockChannel, ARMPMU, ARMPlatform, AppleMatch,')
    w('  AudioDMAController) — every hit U or N; none reached from any syscall/mach/trap/IOKit')
    w('  root; no uid-501-openable class is known for them.')
    w('* **apfs purgeable consumer** — unknown (indirect PAC callback; §4 exemplar).')
    w('')
    w('## 7. IOKit root set — provenance and caveats (secondary surface)')
    w('')
    w('Roots were seeded from three recovered sources, all tagged in the machine JSON:')
    w('')
    w('* the curated openable-class tables of `openable_uc_audit_2026-11-25.md` (200 roots;')
    w('  classes from the uid-501-proven 21),')
    w('* every entry of `results/selmap_blindspot_2026-11-25/inventory.json` (142 roots; M2Scaler,')
    w('  IOSurface, Multitouch, DiskImages, SMC, IOGPUFamily, FairPlayIOKit, …),')
    w('* the validated stride-corrected census `kctriage_all_24A446_0x18_validated.json`')
    w('  (734 roots, restricted to kexts of the 135 hits + the openable-class kexts).')
    w('')
    w('Caveats, stated plainly: (a) **no table was recovered for AppleKeyStore, AppleCLCD2,')
    w('AppleICA60, AppleM68Buttons, AppleMesaShim, AppleProxHIDEventDriver** (prior passes')
    w('found none); hits in their kexts would default to unknown — none of the 135 hits is in')
    w('those kexts. (b) 35 census "tables" inside `com.apple.kernel` were **excluded on purpose**:')
    w('inspection showed init-entry-set and ioctl-dispatch-like arrays that are not user-client')
    w('dispatches (one sits 8 bytes from `mach_trap_table`); including them would have fabricated')
    w('roots for kernel functions. (c) Only one hit (`0xa0d23b0`, apfs) actually depends on a')
    w('non-openable census root; it is reported as reachable-with-caveat, not as an app path.')
    w('')
    w('## 8. Limits')
    w('')
    w('* The graph is a **direct-branch** graph: BL/B to known function starts. Indirect calls,')
    w('  PAC-signed pointers, vtable dispatch and runtime-registered callbacks are invisible by')
    w('  construction — by policy any function whose closure dead-ends at a referenced function')
    w('  is labelled unknown, never unreachable.')
    w('* Tail `b` edges are included (over-approximates reachability slightly, never a false')
    w('  negative for "can be called").')
    w('* Closure walk caps: depth 10 / 4000 nodes — none of the 55 closures hit a cap')
    w('  (`capped` is empty for all).')
    w('* Scan domain: the 257 executable sections (all named `__text`). Targets must be')
    w('  LC_FUNCTION_STARTS entries (177,282).')
    w('* Caller index size: 328,713 edges; roots: 441 unique BSD handlers / 63 Mach / 727 IOKit.')
    w('')
    w('## 9. Artifacts')
    w('')
    w('* this report; machine data `results/byteidx_reachability_2026-11-27.build.json`')
    w('  (per-hit records incl. closure nodes, refs, paths, roots)')
    w('* `lab/kc/byteidx_reach_build.py` (new), `lab/kc/byteidx_reach_verify.py` (new; 0 failures)')
    w('')
    w('## 10. Verdict')
    w('')
    w('Of the 135 byte-index hits, **7 are reachable from app-drivable kernel entry points** —')
    w('all 7 land in already-triaged code (WKDM decompressor via `msync_nocancel`/purgable-control,')
    w('a hibernate-path kernel function via `pid_hibernate`, one IONVMe openable-class external')
    w('method, one apfs chain from an unproven-openability census table) and none is a new lead.')
    w('**110 hits are unknown, not unreachable**: their functions have no direct caller chain from')
    w('any root, but every one of them is pointer-referenced (dispatch/vtable/PAC-callback/table)')
    w('at a concrete site, so an indirect inbound edge is possible and statics cannot close it.')
    w('**18 hits sit in 6 functions with no inbound reference of any kind** (six independent scans:')
    w('BL/B, chained-fixup pointers, adrp+add, any-aligned 32-bit literals, movz/movk) — not')
    w('reachable in the static graph, which is the strongest negative statics can give. No hit in')
    w('this corpus sits on an app-reachable path that is not already accounted for.')
    w('')
    sys.stdout.write('\n'.join(out) + '\n')
    with open(OUT, 'w') as f:
        f.write('\n'.join(out) + '\n')
    print('[written %s]' % OUT, file=sys.stderr)


if __name__ == '__main__':
    main()
