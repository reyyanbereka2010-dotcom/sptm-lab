"""
[INPUT]: the fileset kernelcache at lab/kc/27.0.1/24A446__iPhone17,5 (via lab/kc/kcfileset),
         and the vendored Capstone disassembler.
[OUTPUT]: locates FairPlayIOKit's OSMetaClass vtables in __DATA_CONST/__TEXT const data by
          masking PAC-signed function pointers (low 32 bits are the link-time offset from
          0xfffffff007004000), reports each run's VA and length, and disassembles a chosen
          vtable slot (default +0x598) with string/import annotation.
[POS]: static companion to iotext_inspect.py: iotext_inspect found the caller
       (AppleFairplayTextCrypterSession::fairplayOpen -> FPIOKit vtable +0x598); this file
       resolves what that slot points at, which is where the cross-app authorization lives.
"""
import sys, struct, bisect
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

KERNEL_BASE = 0xfffffff007004000
KC = '/path/to/sptm-lab/lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'

def slots(name):
    data, ks = load_kernel(KC)
    k = ks[name]
    text = None
    for seg, sn, addr, sz, fo in k.sections:
        if sn == '__text':
            text = (addr, addr + sz, fo)
    lo, hi, tfo = text
    out = []
    for seg, sn, addr, sz, fo in k.sections:
        if sn not in ('__const', '__data', '__data_const'):
            continue
        blob = data[fo:fo + sz]
        vals = [struct.unpack_from('<Q', blob, o)[0] for o in range(0, sz & ~7, 8)]
        run = []
        runs = []
        for i, v in enumerate(vals):
            va = KERNEL_BASE + (v & 0xffffffff)
            if lo <= va < hi:
                run.append((i, va))
            else:
                if len(run) >= 16: runs.append(run)
                run = []
        if len(run) >= 16: runs.append(run)
        for r in runs:
            out.append((seg, sn, addr + r[0][0] * 8, len(r)))
    return data, ks, k, text, out

if __name__ == '__main__':
    name = sys.argv[1] if len(sys.argv) > 1 else 'com.apple.driver.FairPlayIOKit'
    slot = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x598
    data, ks, k, text, runs = slots(name)
    lo, hi, tfo = text
    print(f"{name} text {lo:#x}-{hi:#x}")
    for seg, sn, va, n in runs:
        mark = "  <== slot fits" if n * 8 > slot else ""
        print(f"  vtable? {seg}.{sn} va={va:#x} entries={n} ({n*8:#x} B){mark}")
