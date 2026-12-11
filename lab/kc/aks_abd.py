import sys, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
BTI_C = 0xd503245f

_cache = {}


def load(path, kext):
    key = (path, kext)
    if key not in _cache:
        data, ks = load_kernel(path)
        kk = [v for n, v in ks.items() if kext in n][0]
        tsec = None
        for seg, sn, addr, sz, fo in kk.sections:
            if sn == '__text':
                tsec = (addr, sz, fo)
        _cache[key] = (data, kk, tsec)
    return _cache[key]


def fstart(data, tsec, va):
    t0, tsz, tfo = tsec
    fo = tfo + (va - t0)
    f = fo & ~3
    while f > fo - 0x4000:
        if struct.unpack_from('<I', data, f)[0] == BTI_C:
            return t0 + (f - tfo)
        f -= 4
    return va


IMM = re.compile(r'#?-?0x[0-9a-f]+')


def skeleton(code_va, blob):
    out = []
    for insn in MD.disasm(blob, code_va):
        s = f'{insn.mnemonic} {insn.op_str}'
        # mask immediates and branch targets
        s = IMM.sub('#I', s)
        if insn.mnemonic in ('bl', 'b', 'adr', 'adrp') or '#' in insn.op_str:
            pass
        out.append(s)
    return out


def getfn(path, kext, va, count=4000):
    data, kk, tsec = load(path, kext)
    t0, tsz, tfo = tsec
    st = fstart(data, tsec, va)
    fo = tfo + (st - t0)
    blob = data[fo:fo + count * 4]
    return st, skeleton(st, blob)


def diff(pa, pb, va, vb, name):
    sa, A = getfn(pa, 'AppleSEPKeyStore', va)
    sb, B = getfn(pb, 'AppleSEPKeyStore', vb)
    # trim to same length
    n = max(len(A), len(B))
    print(f'== {name}: A@{sa:#x} ({len(A)} i) vs B@{sb:#x} ({len(B)} i) ==')
    diffs = 0
    for i in range(min(len(A), len(B))):
        if A[i] != B[i]:
            print(f'   [{i}] A: {A[i]:48s}  B: {B[i]}')
            diffs += 1
            if diffs > 40:
                print('   ...')
                break
    print(f'   total len diff {len(A) - len(B)}; first {min(len(A),len(B))} instr mismatch count >= {diffs}')


PA = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
PB = '/path/to/sptm-lab/lab/kc/kernel-24B119.decompressed'

# find B dispatcher start from jump dispatch
dataB, kkB, tsecB = load(PB, 'AppleSEPKeyStore')
dBst = fstart(dataB, tsecB, 0xfffffff0091a5a5c)
print(f'B dispatcher fn start = {dBst:#x}')
# A dispatcher
dataA, kkA, tsecA = load(PA, 'AppleSEPKeyStore')
dAst = fstart(dataA, tsecA, 0xfffffff00916c778)
print(f'A dispatcher fn start = {dAst:#x}')
