#!/usr/bin/env python3
"""List every site in one kext's code sections that calls vtable slot 0xe8
(map()) with w1=0x1000 (kIOMapReadOnly) -- the IOSurface descriptor-reading
idiom -- with the enclosing function start (nearest preceding pacibsp/bti).

Usage: ioseq_map_sites.py <kernel> <kext_substr>
"""
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from arm64_sweep import disasm_all  # noqa: E402
from dis_va import build_segments  # noqa: E402


def main():
    kern, sub = sys.argv[1], sys.argv[2]
    data = open(kern, "rb").read()
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    for sva, eva, sfo, kname, secname in build_segments(data):
        if sub not in kname or secname not in ("__TEXT_EXEC", "__TEXT", "__text"):
            continue
        code = data[sfo:sfo + (eva - sva)]
        fn_start = sva
        recent = []
        for ins in disasm_all(md, code, sva):
            if ins.mnemonic == "bti" and ins.op_str == "c":
                # candidate function start; only if previous insn ended a fn
                if not recent or recent[-1].mnemonic in ("ret", "retab", "b", "br"):
                    fn_start = ins.address
            hits_slot = (ins.mnemonic == "ldr" and len(ins.operands) == 2 and
                         ins.operands[1].type == capstone.arm64.ARM64_OP_MEM and
                         ins.operands[1].mem.disp == 0xE8)
            if hits_slot:
                # look back for mov w1, #0x1000 (two-instr movz/movk or orr)
                w1_1000 = False
                for p in reversed(recent[-12:]):
                    if p.mnemonic in ("mov", "movz") and p.op_str.replace(" ", "") in ("w1,#0x1000",):
                        w1_1000 = True
                        break
                    if p.mnemonic == "orr" and p.op_str.replace(" ", "").endswith("#0x1000"):
                        w1_1000 = True
                        break
                if w1_1000:
                    print(f"{ins.address:#x}  fn_start={fn_start:#x}  [{kname}/{secname}]")
            recent.append(ins)
            if len(recent) > 24:
                recent.pop(0)


if __name__ == "__main__":
    main()
