import sys, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
IMM = re.compile(r'#?-?0x[0-9a-f]+')
_reg = {}


def kext(path):
    if path not in _reg:
        data, ks = load_kernel(path)
        kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
        _reg[path] = (data, kk)
    return _reg[path]


def skel(path, va, count):
    data, kk = kext(path)
    fo = None
    for seg, sn, addr, sz, f in kk.sections:
        if addr <= va < addr + sz:
            fo = f + (va - addr)
    blob = data[fo:fo + count * 4]
    out = []
    for i in MD.disasm(blob, va):
        s = IMM.sub('#I', f'{i.mnemonic} {i.op_str}')
        out.append(s)
    return out


PA = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
PB = '/path/to/sptm-lab/lab/kc/kernel-24B119.decompressed'

# selector>=1 preamble + bound + jump table
A = skel(PA, 0xfffffff00916c7f8, 30)
B = skel(PB, 0xfffffff0091a59ec, 30)
print('=== A 0x916c7f8 (sel>=1 preamble) vs B 0x91a59ec ===')
for i in range(max(len(A), len(B))):
    a = A[i] if i < len(A) else '<none>'
    b = B[i] if i < len(B) else '<none>'
    mark = '' if a == b else '   <<<'
    print(f'  [{i:2d}] A {a:44s} | B {b}{mark}')

# the selector-1 dispatcher block (cmp #3) both sides
print()
print('=== A 0x916c874 (post-table blk) vs B 0x91a5a68 ===')
A2 = skel(PA, 0xfffffff00916c874, 22)
B2 = skel(PB, 0xfffffff0091a5a68, 22)
for i in range(max(len(A2), len(B2))):
    a = A2[i] if i < len(A2) else '<none>'
    b = B2[i] if i < len(B2) else '<none>'
    mark = '' if a == b else '   <<<'
    print(f'  [{i:2d}] A {a:44s} | B {b}{mark}')

# helper skeleton diff (aligned by offset)
print()
print('=== helper A 0x915c5a8 vs B 0x9195798 ===')
A3 = skel(PA, 0xfffffff00915c5a8, 46)
B3 = skel(PB, 0xfffffff009195798, 46)
for i in range(max(len(A3), len(B3))):
    a = A3[i] if i < len(A3) else '<none>'
    b = B3[i] if i < len(B3) else '<none>'
    mark = '' if a == b else '   <<<'
    print(f'  [{i:2d}] A {a:44s} | B {b}{mark}')
