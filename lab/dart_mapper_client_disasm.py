#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (d), phase 3: disassemble each
IODARTMapperClient selector handler.

For every direct-call target found in dart_mapper_client_names.py, dump its
disassembly (annotated with resolved cstring references and symbol names of
its own direct calls), so selector behavior can be named from bytes only.

Usage: dart_mapper_client_disasm.py [kernel.decompressed]
"""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import capstone  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402

KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
SYMPATH = KC + ".symbols.json"
data = open(KC, "rb").read()
syms = {int(k): v for k, v in json.load(open(SYMPATH)).items()}

fo, kvm, nm = next(e for e in find_fileset_entries(data)
                   if "iodartfamily" in e[2].lower())


def vm2off(vm):
    return fo + (vm - kvm)


def cstring_at(vm):
    o = vm2off(vm)
    end = data.find(b"\0", o)
    if end < 0 or end - o > 300:
        return None
    try:
        return data[o:end].decode("ascii")
    except UnicodeDecodeError:
        return None


md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

# adrp+add string references, per disassembled function
HANDLERS = {
    0xfffffff009909158: "externalMethod prologue gate",
    0xfffffff0099019f4: "selector 0xa handler",
    0xfffffff009901b60: "selector 0xc handler",
    0xfffffff009901c3c: "selector 0xe handler",
    0xfffffff009901db4: "selector 0xf handler",
    0xfffffff009901ec0: "selector 0xd handler",
    0xfffffff009906cd0: "input copy helper",
    0xfffffff0099090a8: "sel 0xb path A",
    0xfffffff009909108: "sel 0xb loop A",
    0xfffffff009909118: "sel 0xb loop B",
    0xfffffff0099092d8: "sel 0x10 str helper",
    0xfffffff009909398: "sel 0xb alt log path",
    0xfffffff0099093d8: "sel 0xb path",
}

for addr in sorted(HANDLERS):
    print(f"\n{'=' * 70}\n=== {HANDLERS[addr]} @ {addr:#x}"
          f" ({syms.get(addr, '<unnamed>')})\n{'=' * 70}")
    adrp = {}
    n = 0
    raw = data[vm2off(addr): vm2off(addr) + 4 * 400]
    for insn in disasm_all(md, raw, addr):
        if n > 30 and insn.mnemonic == "bti":
            break
        n += 1
        line = f"  {insn.address:#x}  {insn.mnemonic} {insn.op_str}"
        # track adrp X, #imm -> resolve (adrp, add) string refs
        if insn.mnemonic == "adrp" and len(insn.operands) == 2:
            adrp["x" + str(insn.operands[0].reg)] = insn.operands[1].imm
        elif (insn.mnemonic == "add" and len(insn.operands) == 2
                and insn.operands[1].type == capstone.arm64.ARM64_OP_REG):
            dst = "x" + str(insn.operands[0].reg)
            if dst in adrp and insn.operands[1].imm:
                s = cstring_at(adrp[dst] + insn.operands[1].imm)
                if s and len(s) >= 4:
                    line += f"   ; {s!r}"
        elif (insn.mnemonic == "bl"
              and insn.operands[0].type == capstone.arm64.ARM64_OP_IMM):
            t = insn.operands[0].imm
            if t in syms:
                line += f"   ; {syms[t]}"
        print(line)
