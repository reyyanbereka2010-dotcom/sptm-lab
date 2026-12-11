#!/usr/bin/env python3
"""
[INPUT]: depends on load_kext from lab/kc/kext_semdiff and capstone (arm64).
[OUTPUT]: per build, the set of `bl` targets reached from com.apple.driver.
          AppleSEPKeyStore that fall OUTSIDE the kext's own __text, grouped by
          function, plus the in-kext callee graph summary.
[POS]: external-call extractor used to find lifecycle calls (kfree/IOFree/
       release/retain/lock) a build newly makes, for the CVE-2026-84593
       AppleKeyStore UAF localization.
"""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kext_semdiff as SD
import capstone
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

def ext_calls(path, kext):
    va, text, offs = SD.load_kext(path, kext)
    lo, hi = va, va + len(text)
    fns = []
    for i, o in enumerate(offs):
        end = offs[i+1] if i+1 < len(offs) else len(text)
        fns.append((va+o, text[o:end]))
    per_fn = []
    for fva, body in fns:
        exts = collections.Counter()
        for ins in MD.disasm(body, fva):
            if ins.mnemonic in ('bl','b') and ins.operands and ins.operands[0].type == capstone.arm64.ARM64_OP_IMM:
                t = ins.operands[0].imm
                if not (lo <= t < hi):
                    exts[(ins.mnemonic, t)] += 1
        per_fn.append((fva, exts))
    return va, per_fn

if __name__ == '__main__':
    path, kext = sys.argv[1], sys.argv[2]
    va, per_fn = ext_calls(path, kext)
    callers = collections.defaultdict(list)
    for fva, exts in per_fn:
        for (mn, t), c in exts.items():
            callers[t].append((fva, mn, c))
    print('text', hex(va), 'distinct external targets', len(callers))
    for t in sorted(callers):
        cs = callers[t]
        print(f'  {t:#x}  called from {len(cs)} fns: ' +
              ', '.join(f'{a:#x}' for a,_,_ in cs[:8]))
