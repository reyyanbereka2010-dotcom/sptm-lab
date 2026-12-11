#!/usr/bin/env python3
"""Find shipped handlers that consume an IOExternalMethodArguments
structureInputDescriptor (args+0x40) by calling readBytes() (vtable slot
0xc8) or map() (vtable slot 0xe8) -- the kernel-context read paths.

Method: per function over every kext __TEXT_EXEC section,
  1. track the register loaded by `ldr xN, [xR, #0x40]` (descriptor) and
     `mov` copies of it,
  2. an indirect call `... ldr x8, [x16, #SLOT]! ... blraa` whose receiver
     chain goes back to that register, with SLOT in {0xc8, 0xe8},
  is a reported hit (function, slot, and the site).
Offsets verified against the 24A446 vtables: IOMemoryDescriptor slot 0xc8 =
readBytes (0xa9919f8), slot 0xe8 = map() (0xa991724 -> tail
createMappingInTask(kernel_task,...)).

Usage: desc_read_scan.py <kernel.decompressed> [--slots 0xc8,0xe8]
"""
import argparse
import struct
import sys

import capstone

sys.path.insert(0, "/path/to/sptm-lab/lab")
sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from arm64_sweep import disasm_all  # noqa: E402
from dis_va import build_segments  # noqa: E402

ARGS_DESC_OFF = 0x40
ARGS_SI_OFF = 0x30
ARGS_SISZ_OFF = 0x38


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--slots", default="0xc8,0xe8")
    args = ap.parse_args()
    want_slots = {int(x, 0) for x in args.slots.split(",")}

    data = open(args.kernel, "rb").read()
    segl = build_segments(data)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    # crude function split: start new function at bti c / pacibsp preceded by
    # ret/bti boundary. We instead keep per-section sliding windows keyed by
    # the last function-start marker we saw.
    total = 0
    for sva, eva, sfo, kname, secname in segl:
        if secname not in ("__TEXT_EXEC", "__TEXT", "__text"):
            continue
        code = data[sfo:sfo + (eva - sva)]
        args_regs = set()
        desc_regs = set()
        insns = []
        fn_start = sva
        for ins in disasm_all(md, code, sva):
            if ins.address - fn_start > 0x4000:
                args_regs = set()
                desc_regs = set()
                insns = []
                fn_start = ins.address
            if ins.mnemonic in ("bti", "pacibsp", "hint") and (not insns or
                    insns[-1].mnemonic in ("ret", "retab", "b", "br", "brk", "utrap")):
                if ins.mnemonic == "pacibsp" or (ins.mnemonic == "bti" and
                        (not insns or insns[-1].mnemonic in ("ret", "retab", "br", "b"))):
                    args_regs = {"x2"}   # IOExternalMethodAction: args in x2
                    desc_regs = set()
                    insns = []
                    fn_start = ins.address
            ops = ins.operands
            # mov copies (args and descriptor registers)
            if ins.mnemonic == "mov" and len(ops) == 2 and \
                    ops[0].type == capstone.arm64.ARM64_OP_REG and \
                    ops[1].type == capstone.arm64.ARM64_OP_REG:
                d = ins.reg_name(ops[0].reg)
                s = ins.reg_name(ops[1].reg)
                if s in args_regs:
                    args_regs.add(d)
                if s in desc_regs:
                    desc_regs.add(d)
                if d in args_regs and s in ("x0", "x1"):
                    pass
            # ldr xN, [xAR, #0x40]  with xAR an args register -> descriptor
            if ins.mnemonic == "ldr" and len(ops) == 2 and \
                    ops[0].type == capstone.arm64.ARM64_OP_REG and \
                    ops[1].type == capstone.arm64.ARM64_OP_MEM and \
                    ops[1].mem.disp == ARGS_DESC_OFF:
                base = ins.reg_name(ops[1].mem.base)
                if base in args_regs:
                    desc_regs.add(ins.reg_name(ops[0].reg))
            # indirect call via vtable slot on a descriptor register
            if ins.mnemonic == "ldr" and len(ops) == 2 and \
                    ops[1].type == capstone.arm64.ARM64_OP_MEM and \
                    ops[1].mem.disp in want_slots and ops[1].mem.base != 0:
                slot = ops[1].mem.disp
                recv = None
                for p in reversed(insns[-10:]):
                    if not p.operands:
                        continue
                    # form A: mov x16, descriptor_reg
                    if p.mnemonic == "mov" and len(p.operands) == 2 and \
                            p.reg_name(p.operands[0].reg) == "x16" and \
                            p.operands[1].type == capstone.arm64.ARM64_OP_REG and \
                            p.reg_name(p.operands[1].reg) in desc_regs:
                        recv = p.reg_name(p.operands[1].reg)
                        break
                    # form B: ldr x16, [descriptor_reg]  (vtable load)
                    if p.mnemonic == "ldr" and len(p.operands) == 2 and \
                            p.reg_name(p.operands[0].reg) == "x16" and \
                            p.operands[1].type == capstone.arm64.ARM64_OP_MEM and \
                            p.operands[1].mem.disp == 0 and \
                            p.reg_name(p.operands[1].mem.base) in desc_regs:
                        recv = p.reg_name(p.operands[1].mem.base)
                        break
                if recv:
                    total += 1
                    print(f"HIT {ins.address:#x} slot {slot:#x} recv {recv} "
                          f"[{kname}/{secname}] fn_start~{fn_start:#x}")
            insns.append(ins)
            if len(insns) > 80:
                insns.pop(0)
                # keep args_regs/desc_regs as is
    print("total hits", total)


if __name__ == "__main__":
    main()
