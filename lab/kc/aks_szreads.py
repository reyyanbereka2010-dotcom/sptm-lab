import sys, struct, re
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
kext = sys.argv[2] if len(sys.argv) > 2 else 'AppleSEPKeyStore'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if kext in n][0]
tsec = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        tsec = (addr, sz, fo)
t0, tsz, tfo = tsec
BTI_C = 0xd503245f
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
code = data[tfo:tfo + tsz]
pat = re.compile(r'\[(x\d+), #0x(30|38|40)\]')


def u32(o):
    return struct.unpack_from('<I', data, o)[0]


def fstart(fo):
    f = fo & ~3
    while f > fo - 0x3000:
        if u32(f) == BTI_C:
            return t0 + (f - tfo)
        f -= 4
    return None


hits = []
for insn in md.disasm(code, t0):
    if insn.mnemonic.startswith('ldr') or insn.mnemonic.startswith('str'):
        m = pat.search(insn.op_str)
        if m:
            fo = tfo + (insn.address - t0)
            hits.append((insn.address, insn.mnemonic, insn.op_str, fstart(fo)))
from collections import Counter
c = Counter(h[3] for h in hits)
print(f'{len(hits)} reads/writes of [base,#0x30/0x38/0x40]; functions:')
for f, n in sorted(c.items(), key=lambda x: -x[1]):
    print(f'  fn {f and hex(f)}  {n}')
print('--- detail ---')
for a, m, o, f in sorted(hits):
    print(f'  {a:#x} {m} {o}   fn {f and hex(f)}')
