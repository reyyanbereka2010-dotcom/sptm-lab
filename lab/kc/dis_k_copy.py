import sys, os
LAB = os.path.expanduser("~/sptm-lab/lab")
sys.path.insert(0, LAB); sys.path.insert(0, LAB+"/kc")
from kext_callers import kext_regions
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from arm64_sweep import disasm_all
path, va = sys.argv[1], int(sys.argv[2],0)
before, after = int(sys.argv[3],0), int(sys.argv[4],0)
data = open(path,'rb').read()
regions = kext_regions(data)
def voff(v):
    for f0,f1,va0,kn,sn in regions:
        if va0 <= v < va0 + (f1-f0): return f0 + (v - va0), kn, sn
    return None,None,None
start = va - before
fo, kn, sn = voff(start)
print(f"# {os.path.basename(path)} :: {kn} {sn} :: window {start:#x}")
cs = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
for ins in disasm_all(cs, data[fo:fo+before+after], start):
    mark = "   <=== ANCHOR" if ins.address == va else ""
    print(f"{ins.address:#012x}: {ins.mnemonic:<8}{ins.op_str}{mark}")
