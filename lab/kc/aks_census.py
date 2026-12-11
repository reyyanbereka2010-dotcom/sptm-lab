import sys, struct, json, bisect
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kext_callers import kext_regions, va_of
import capstone

path = sys.argv[1] if len(sys.argv) > 1 else '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
lo = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0xfffffff00916c778
hi = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0xfffffff009174d30
data = open(path, 'rb').read()
regs = kext_regions(data)
BASE = 0xfffffff007004000

syms = {}
try:
    raw = json.load(open(path.replace('.decompressed', '') + '.symbols.json'))
    syms = sorted((int(a), n) for a, n in raw.items())
    addrs = [a for a, _ in syms]
except Exception as e:
    print('no syms', e)
    addrs = []


def near(a):
    if not addrs:
        return ''
    i = bisect.bisect_right(addrs, a) - 1
    if i < 0:
        return ''
    d = a - syms[i][0]
    return f'{syms[i][1]}+{d:#x}' if d <= 0x8000 else ''


# map lo..hi to file
f0 = None
for a, b, va, kn, sn in regs:
    if va <= lo < va + (b - a):
        f0 = a + (lo - va)
        break
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
code = data[f0:f0 + (hi - lo)]

print(f'=== census {lo:#x}..{hi:#x} ===')
for insn in md.disasm(code, lo):
    m = insn.mnemonic
    o = insn.op_str
    # args pointer x19 causes [x19, #..]  (structureInput etc)
    if m in ('ldr', 'ldrb', 'ldrh', 'ldrsw', 'ldur', 'str', 'strb', 'stur') and '[x19' in o:
        print(f'  ARG {insn.address:#x}: {m} {o}')
    if m in ('bl', 'blraa', 'blr', 'b') and ('#' in o):
        tgt = None
        try:
            tgt = insn.operands[0].imm if insn.operands else None
        except Exception:
            pass
        if tgt:
            print(f'  CALL {insn.address:#x}: {m} {o}   {near(tgt)}')
