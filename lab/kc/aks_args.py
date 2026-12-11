import sys, struct
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
data, ks = load_kernel(path)
kk = [v for n, v in ks.items() if 'AppleSEPKeyStore' in n][0]
BASE = 0xfffffff007004000

tsec = None
cstr = None
for seg, sn, addr, sz, fo in kk.sections:
    if sn == '__text':
        tsec = (addr, sz, fo)
    if sn == '__cstring':
        cstr = (addr, sz, fo)

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

code = data[tsec[2]:tsec[2] + tsec[1]]


def cstr_at(va):
    if cstr[0] <= va < cstr[0] + cstr[1]:
        fo = cstr[2] + (va - cstr[0])
        e = data.index(b'\x00', fo)
        return data[fo:e].decode('latin1')
    return None


# collect adrp targets per pc
hits_arg = []      # functions reading [x2,#0x30]/[x2,#0x38] or [x1,#0x30]...
hits_str = []
for insn in md.disasm(code, tsec[0]):
    op = insn.mnemonic
    ops = insn.op_str
    if op.startswith('ldr') and ('#0x30]' in ops or '#0x38]' in ops) and ('x2,' in ops or 'x1,' in ops or 'x3,' in ops):
        hits_arg.append((insn.address, op, ops))
    if op in ('adrp',):
        # decode target
        try:
            parts = ops.split(', ')
            reg = parts[0]
            imm = parts[1]
            page = None
            if '@PAGE' in imm:
                pass
        except Exception:
            pass

print('=== loads of [#0x30]/[#0x38] off x1/x2/x3 in kext __text ===')
for a, m, o in hits_arg:
    print(f'{a:#x}: {m} {o}')
