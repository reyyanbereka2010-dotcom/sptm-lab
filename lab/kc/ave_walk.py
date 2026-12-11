'''AppleAVE2 call-graph walker for the 24A446 / 24B156 pair.

[INPUT]: kernelcache files under lab/kc/; kext_semdiff for kext loading and body split
[OUTPUT]: func_of(va), callers_of(va), ctx(va) printers used by the AVE PSInfo lead
[POS]: ad-hoc analysis helper for the root16e AVE campaign; not part of the shipping toolchain
'''
import sys, bisect, struct, capstone, re
from pathlib import Path
sys.path.insert(0, 'lab'); sys.path.insert(0, 'lab/kc')
from lab.kext_callers import kext_regions
import kext_semdiff as S

OLD = 'lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5'
NEW = 'lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5'
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)

class K:
    def __init__(self, path):
        self.path = path
        self.d = Path(path).read_bytes()
        self.regs = [r for r in kext_regions(self.d) if r[3] == 'com.apple.driver.AppleAVE2']
        f0, f1, rva, kn, sn = [r for r in self.regs if r[4] == '__text'][0]
        self.f0, self.f1, self.rva = f0, f1, rva
        self.base, self.textoff, self.off = S.load_kext(path, 'com.apple.driver.AppleAVE2')
        self.bodies = S.bodies(self.textoff, self.off)
        self.idx = {self.base + o: (o, b) for o, b in self.bodies}
        self.starts = sorted(self.idx)
        self.ins = {}
        self.order = []
        for va in self.starts:
            o, b = self.idx[va]
            ls = list(MD.disasm(b, va))
            self.ins[va] = ls
            self.order.extend(x.address for x in ls)
        self.order.sort()
        self._callers = None
        self._funcmap = None

    def func_of(self, va):
        i = bisect.bisect_right(self.starts, va) - 1
        return self.starts[i]

    def body(self, va):
        f = self.func_of(va)
        return f, self.idx[f][1]

    def callers_of(self, target):
        if self._callers is None:
            code = self.d[self.f0:self.f1]
            cm = {}
            for off in range(0, len(code) - 4, 4):
                w = struct.unpack_from('<I', code, off)[0]
                if (w & 0xFC000000) == 0x94000000:
                    imm = w & 0x03FFFFFF
                    if imm & 0x02000000: imm -= 0x04000000
                    cm.setdefault(self.rva + off + imm * 4, []).append(self.rva + off)
            self._callers = cm
        return self._callers.get(target, [])

    def ctx(self, call, before=0x40, after=0x8):
        f, b = self.body(call)
        s = max(0, call - f - before); e = min(len(b), call - f + after)
        out = [f"### {call:#x} in func {f:#x} size {len(b):#x}"]
        for x in MD.disasm(b[s:e], f + s):
            mark = '>>' if x.address == call else '  '
            out.append(f" {mark} {x.address:#x} {x.mnemonic:8s} {x.op_str}")
        return "\n".join(out)

    def show(self, va, n=24):
        f, b = self.body(va)
        s = max(0, va - f - n * 4); e = min(len(b), va - f + 4)
        out = [f"### {va:#x} in func {f:#x} size {len(b):#x}"]
        for x in MD.disasm(b[s:e], f + s):
            mark = '>>' if x.address == va else '  '
            out.append(f" {mark} {x.address:#x} {x.mnemonic:8s} {x.op_str}")
        return "\n".join(out)

    def str_at(self, va, n=180):
        for f0, f1, rva, kn, sn in self.regs:
            if rva <= va < rva + (f1 - f0):
                return self.d[f0 + (va - rva):f0 + (va - rva) + n].split(b'\0')[0].decode('utf-8', 'replace')
        return None

    def xrefs(self, strva, win=10):
        M = (1 << 64) - 1
        hits = []
        for a in self.order:
            x = self.ins[self.func_of(a)]
        # linear scan with detail
        MD.detail = True
        hits = []
        for va in self.starts:
            ls = list(MD.disasm(self.idx[va][1], va))
            for i, ins in enumerate(ls):
                if ins.mnemonic != 'add' or len(ins.operands) != 3: continue
                if ins.operands[2].type != capstone.arm64.ARM64_OP_IMM: continue
                rd = ins.operands[1].reg
                for j in range(i - 1, max(-1, i - win), -1):
                    p = ls[j]
                    if p.mnemonic == 'adrp' and len(p.operands) >= 2 and p.operands[0].reg == rd:
                        tva = ((p.operands[1].imm & M) + ins.operands[2].imm) & M
                        if tva == strva: hits.append((ins.address, va))
                        break
        MD.detail = False
        return hits
