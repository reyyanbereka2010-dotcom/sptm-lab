#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (c): IODARTFamily class hierarchy from
__mod_init_func stubs.

gMetaClass instances are zero at rest [O] — constructed at boot by
per-class stubs registered in __mod_init_func. Each stub resolves, via
chained-fixup adrp+add argument pairs, the (gMetaClass, name-string,
superClass-gMetaClass) triple passed to the OSMetaClass constructor.
Disassembling the stubs yields the class -> superclass map statically.

Usage: dart_class_hierarchy.py [kernel.decompressed] [kext-name]
"""
import json
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arm64_sweep import disasm_all

import capstone

from kc_rebase import walk_fixups, decode, find_kc_base  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402

_KC_DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "kc", "kernel-24A446.decompressed")
KPATH = sys.argv[1] if len(sys.argv) > 1 else _KC_DEFAULT
KEXT = sys.argv[2] if len(sys.argv) > 2 else "com.apple.driver.IODARTFamily"

data = open(KPATH, "rb").read()
# the *.symbols.json files live in the symlink target dir, not beside the image
syms = {int(k): v for k, v in
        json.load(open(os.path.realpath(KPATH) + ".symbols.json")).items()}
locations, _ = walk_fixups(data)
kc_base = find_kc_base(data)
print(f"{KPATH}: KC_BASE={kc_base:#x}")

ncmds = struct.unpack_from("<I", data, 16)[0]
TOP = []
off = 32
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", data, off)
    if cmd == 0x19:
        segname = data[off + 8: off + 24].rstrip(b"\0").decode()
        vmaddr, vmsize, fileoff = struct.unpack_from("<QQQ", data, off + 24)
        TOP.append((segname, vmaddr, vmsize, fileoff))
    off += size


def vm_to_off(vm):
    for _, v, s, fo in TOP:
        if v <= vm < v + s:
            return fo + (vm - v)


def resolve_fixup(off):
    if off in locations:
        target, _cl, *_ = decode(locations[off])
        return kc_base + target
    return None


def cstr(vm):
    o = vm_to_off(vm)
    return None if o is None else data[o:data.find(b"\0", o)].decode("utf-8", "replace")


md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True

entry = next((f for f in find_fileset_entries(data) if KEXT.lower() in f[2].lower()), None)
if entry is None:
    raise SystemExit(f"no fileset entry matching {KEXT!r}")
kfo, kvm, kname = entry
print(f"{kname}: fileoff={kfo:#x} vmaddr={kvm:#x}")

n = struct.unpack_from("<I", data, kfo + 16)[0]
o = kfo + 32
mod_init = None
for _ in range(n):
    cmd, size = struct.unpack_from("<II", data, o)
    if cmd == 0x19:
        nsects = struct.unpack_from("<I", data, o + 64)[0]
        so = o + 72
        for _ in range(nsects):
            sect = data[so: so + 16].rstrip(b"\0").decode()
            addr, sz = struct.unpack_from("<QQ", data, so + 32)
            if sect == "__mod_init_func":
                mod_init = (addr, sz)
            so += 80
    o += size
mi_addr, mi_size = mod_init
mi_off = vm_to_off(mi_addr)
print(f"__mod_init_func @ {mi_addr:#x} size {mi_size:#x} (fileoff {mi_off:#x})")

for i in range(0, mi_size, 8):
    fo = mi_off + i
    if fo not in locations:
        print(f"[{i//8}] no fixup at {fo:#x}")
        continue
    target, _cl, *_ = decode(locations[fo])
    stub_vm = kc_base + target
    code_off = vm_to_off(stub_vm)
    insns = list(disasm_all(md, data[code_off:code_off + 4 * 24], stub_vm))
    regs = {}
    callreg = None
    for insn in insns:
        if insn.mnemonic == "adrp":
            regs[insn.operands[0].reg] = ("adrp",
                insn.operands[1].imm & 0xFFFFFFFFFFFFFFFF)
        elif insn.mnemonic == "add" and len(insn.operands) == 3 and \
                insn.operands[1].type == capstone.arm64.ARM64_OP_REG and \
                insn.operands[0].type == capstone.arm64.ARM64_OP_REG and \
                insn.operands[2].type == capstone.arm64.ARM64_OP_IMM and \
                insn.operands[1].reg in regs and \
                regs[insn.operands[1].reg][0] == "adrp":
            regs[insn.operands[0].reg] = ("addr",
                regs[insn.operands[1].reg][1] + insn.operands[2].imm)
        elif insn.mnemonic == "ldr" and len(insn.operands) == 2 and \
                insn.operands[0].type == capstone.arm64.ARM64_OP_REG and \
                insn.operands[1].type == capstone.arm64.ARM64_OP_MEM and \
                insn.operands[1].mem.base in regs and \
                regs[insn.operands[1].mem.base][0] == "adrp":
            # GOT-style load: adrp xN, page; ldr xM, [xN, #off]
            got_vm = regs[insn.operands[1].mem.base][1] + insn.operands[1].mem.disp
            regs[insn.operands[0].reg] = ("got", got_vm)
        elif insn.mnemonic == "bl":
            callreg = insn
        if insn.mnemonic == "ret" or (insn.mnemonic == "b" and not insn.mnemonic.startswith("bl")):
            break
    # argument registers x0..x3 (capstone ARM64_REG_X0 = 218)
    args = {}
    for r in (218, 219, 220, 221):  # x0..x3
        if r in regs:
            kind, vm = regs[r]
            if kind == "addr":
                fix = resolve_fixup(vm_to_off(vm))
                args[r] = (vm, fix)
            elif kind == "got":
                fix = resolve_fixup(vm_to_off(vm))
                args[r] = (vm, fix)
                if fix:
                    # the GOT slot points at the superclass gMetaClass
                    args[r] = (vm, fix)
    print(f"\n[{i//8}] stub @ {stub_vm:#x}")
    for r in sorted(args):
        vm, fix = args[r]
        s = syms.get(fix if fix else vm, "")
        if r != 219 and not s:
            s = cstr(fix if fix else vm) or ""
        s = s or ""
        print(f"    x{r - 218}: raw={vm:#x} "
              f"fixup={(fix if fix else 0):#x} {s}")
