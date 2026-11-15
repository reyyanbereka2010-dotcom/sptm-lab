#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (d): IODARTMapperClient selector surface.

The actual jailbreak attack surface [O]: IODARTMapperClient is the
IOUserClient2022 subclass fronting IODARTFamily. Its selector surface is the
static const IOExternalMethodDispatch2022 dispatchArray[] passed to
IOUserClient2022::dispatchExternalMethod() from
IODARTMapperClient::externalMethod() (xnu-main iokit/IOKit/IOUserClient.h:160):

    struct IOExternalMethodDispatch2022 {          // entry size 0x28 (40)
        IOExternalMethodAction function;           // +0x00 (chained fixup)
        uint32_t checkScalarInputCount;             // +0x08
        uint32_t checkStructureInputSize;           // +0x0C
        uint32_t checkScalarOutputCount;            // +0x10
        uint32_t checkStructureOutputSize;           // +0x14
        uint8_t  allowAsync;                         // +0x18
        // pad +0x19..0x1F (8-byte align for const char *)
        const char *checkEntitlement;               // +0x20 (chained fixup or 0)
    };

Derived from kernelcache bytes only: vtable -> externalMethod -> (adrp+add)
-> dispatchArray in __TEXT __const. No claims about reachability are made
from table shape alone.

Usage: dart_mapper_client_surface.py [kernel.decompressed]
"""
import json
import os
import struct
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from arm64_sweep import disasm_all  # noqa: E402
from kc_rebase import walk_fixups, decode, find_kc_base  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402
import capstone  # noqa: E40

KPATH = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
SYMPATH = KPATH + ".symbols.json"

KEXT = sys.argv[3] if len(sys.argv) > 3 else "com.apple.driver.IODARTFamily"
# From kernel-24A446.decompressed.symbols.json [O], looked up by name so no
# hex digit can be mistyped. (Class vtable precedes its ::MetaClass vtable,
# cf. IODARTClient: vtable 0xFE23C0 < MetaClass 0xFE29A8.)
SYMS = {int(k): v for k, v in json.load(open(SYMPATH)).items()}


def sym_addr(name):
    hits = [a for a, n in SYMS.items() if n == name]
    if len(hits) != 1:
        raise SystemExit(f"symbol {name!r}: {len(hits)} hits")
    return hits[0]


CLASS = sys.argv[2] if len(sys.argv) > 2 else "IODARTMapperClient"
VTABLE = sym_addr(f"vtable for {CLASS}")
VTABLE_META = sym_addr(f"vtable for {CLASS}::MetaClass")
VTABLE_BASE = sym_addr("vtable for IOUserClient")
G_METACLASS = sym_addr(f"{CLASS}::gMetaClass")


def main() -> int:
    data = open(KPATH, "rb").read()
    syms = {int(k): v for k, v in json.load(open(SYMPATH)).items()}
    locations, n_entries = walk_fixups(data)
    kc_base = find_kc_base(data)
    print(f"{KPATH}: {len(syms)} symbols, fixup chains: {n_entries} entries,"
          f" KC_BASE={kc_base:#x}\n")

    entry = next((f for f in find_fileset_entries(data) if KEXT.lower() in f[2].lower()), None)
    if entry is None:
        raise SystemExit(f"no fileset entry matching {KEXT!r}")
    kfo, kvm, kname = entry
    print(f"{kname}: fileoff={kfo:#x} vmaddr={kvm:#x}")

    # sections of the kext: collect (__TEXT,__const) and __TEXT_EXEC ranges
    n = struct.unpack_from("<I", data, kfo + 16)[0]
    o = kfo + 32
    sects = {}
    for _ in range(n):
        cmd, size = struct.unpack_from("<II", data, o)
        if cmd == 0x19:
            segname = data[o + 8: o + 24].rstrip(b"\0").decode()
            nsects = struct.unpack_from("<I", data, o + 64)[0]
            so = o + 72
            for _s in range(nsects):
                sect = data[so: so + 16].rstrip(b"\0").decode()
                addr, sz = struct.unpack_from("<QQ", data, so + 32)
                sects[(segname, sect)] = (addr, sz)
                so += 80
        o += size
    code_sects = [s for s in sects if s[1] in ("__text", "__TEXT_EXEC")]
    if not code_sects:
        raise SystemExit("no code section found in kext")
    te_addr, te_sz = sects[code_sects[0]]
    const_sects = [s for s in sects if s[1] == "__const"]
    print(f"  code  = {code_sects[0][0]}/{code_sects[0][1]} = [{te_addr:#x}, {te_addr + te_sz:#x})")
    print(f"  const = {[(s[0], s[1], hex(sects[s][0]), hex(sects[s][1])) for s in const_sects]}")

    def vm_to_off(vm):
        return kfo + (vm - kvm)

    def resolve_at(vm):
        """Chained-fixup resolve the 8-byte slot at vm; None if not a fixup."""
        off = vm_to_off(vm)
        if off in locations:
            t, clevel, d, ad, k, nxt, a = decode(locations[off])
            return kc_base + t, clevel
        return None, None

    # --- 1. decode the vtable: find IODARTMapperClient::externalMethod ------
    # kernelcache symbols carry no per-method names (only vtables,
    # constructors and gMetaClass objects), so externalMethod cannot be
    # looked up by name.  Instead scan every vtable slot and look for the
    # structural signature of the externalMethod(this, uint32_t selector,
    # IOExternalMethodArguments *arguments) override: the selector register
    # x1 is moved into a callee-saved register which is then compared
    # 32-bit ("cmp wR, #imm") once per handled selector.  >= 2 such compares
    # is unambiguous among the other overrides (constructors, refcounting).
    print(f"\n=== vtable for {CLASS} @ {VTABLE:#x} ===")
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    def disasm(vm, n):
        """Disassemble at most n instructions, stopping at the next bti c."""
        raw = data[vm_to_off(vm): vm_to_off(vm) + 4 * n]
        out = []
        for k, insn in enumerate(disasm_all(md, raw, vm)):
            if k > 20 and insn.mnemonic == "bti":
                break
            out.append(insn)
        return out

    def regs(insn):
        return [md.reg_name(o.reg) for o in insn.operands
                if o.type == capstone.arm64.ARM64_OP_REG]

    def selector_switch(insns):
        """Return #imm values from 'cmp wR, #imm' where wR tracks x1."""
        m = {}
        sels = []
        for insn in insns:
            if insn.mnemonic == "mov" and len(insn.operands) == 2:
                r = regs(insn)
                if len(r) == 2:
                    if r[1] in ("x1", "x2"):
                        m[r[0]] = r[1]
                    else:
                        m.pop(r[0], None)
            elif (insn.mnemonic == "cmp" and len(insn.operands) == 2
                    and insn.operands[1].type == capstone.arm64.ARM64_OP_IMM):
                r = regs(insn)
                if r and m.get("x" + r[0][1:]) == "x1":
                    sels.append(insn.operands[1].imm)
        return sels

    vt_off = vm_to_off(VTABLE)
    n_slots = (min(VTABLE_META, VTABLE + 400 * 8) - VTABLE) // 8
    parent = [resolve_at(VTABLE_BASE + k * 8)[0] for k in range(n_slots)]
    candidates = []
    i = 0
    while i < n_slots:
        vm = VTABLE + i * 8
        tgt, clevel = resolve_at(vm)
        if tgt is not None and te_addr <= tgt < te_addr + te_sz:
            sym = syms.get(tgt, "")
            if parent[i] is None or parent[i] != tgt:
                print(f"  [{i:3}] {tgt:#x}  {sym}  <== override")
            sels = selector_switch(disasm(tgt, 64))
            if sels:
                print(f"        -> selector switch {sels} (slot [{i}])")
                candidates.append((i, tgt, sym, sels))
        i += 1
    if not candidates:
        raise SystemExit("did not find externalMethod override in vtable")
    if len(candidates) > 1:
        raise SystemExit(f"ambiguous externalMethod override:"
                         f" {[(i, hex(t)) for i, t, s, a in candidates]}")
    ext_method = candidates[0]
    sel_values = ext_method[3]
    print(f"\nexternalMethod @ {ext_method[1]:#x}"
          f" (vtable slot [{ext_method[0]}]), selectors {sel_values}")
    # --- 2. disassemble externalMethod, annotate selector compares -----------
    insns = disasm(ext_method[1], 600)
    sel_reg = None      # callee-saved register tracking x1 (selector)
    arg_reg = None      # callee-saved register tracking x2 (arguments)
    ldr_fields = {}     # reg name w/o x/w prefix -> (base reg, field offset)
    arg_checks = []     # (field offset, compared value)
    ARGS_FIELDS = {
        0x08: "asyncWakePort",
        0x10: "asyncReference",
        0x18: "asyncReferenceCount",
        0x20: "scalarInput",
        0x28: "scalarInputCount",
        0x30: "structureInput",
        0x38: "structureInputSize",
        0x48: "scalarOutput",
        0x50: "scalarOutputCount",
        0x58: "structureOutput",
        0x60: "structureOutputSize",
        0x70: "structureOutputDescriptorSize",
    }
    print(f"\n=== externalMethod @ {ext_method[1]:#x} ===")
    for insn in insns:
        line = f"  {insn.address:#x}  {insn.mnemonic} {insn.op_str}"
        note = ""
        if insn.mnemonic == "mov" and len(insn.operands) == 2:
            r = regs(insn)
            if len(r) == 2:
                if r[1] == "x1":
                    sel_reg = r[0]
                elif r[1] == "x2":
                    arg_reg = r[0]
        elif (insn.mnemonic == "ldr" and len(insn.operands) == 2
                and insn.operands[0].type == capstone.arm64.ARM64_OP_REG
                and insn.operands[1].type == capstone.arm64.ARM64_OP_MEM):
            r = regs(insn)
            if r:
                if (arg_reg is not None
                        and insn.operands[1].mem.base
                        and md.reg_name(insn.operands[1].mem.base) == arg_reg):
                    ldr_fields[r[0][1:]] = insn.operands[1].mem.disp
                else:
                    ldr_fields.pop(r[0][1:], None)
        elif (insn.mnemonic == "cmp" and len(insn.operands) == 2
                and insn.operands[1].type == capstone.arm64.ARM64_OP_IMM):
            r = regs(insn)
            if (r and r[0].startswith("w") and sel_reg
                    and r[0] == "w" + sel_reg[1:]):
                note = f" ; selector {insn.operands[1].imm:#x}"
            elif (r and r[0].startswith("w")
                    and r[0][1:] in ldr_fields):
                off = ldr_fields[r[0][1:]]
                note = f" ; {ARGS_FIELDS.get(off, f'+{off:#x}')} == " \
                       f"{insn.operands[1].imm:#x}"
                arg_checks.append((off, insn.operands[1].imm))
        if insn.mnemonic in ("bl", "b"):
            tgt = insn.operands[0].imm
            callname = syms.get(tgt, "")
            if callname:
                note = f" ; {callname}"
        print(f"{line}{note}" if note else line)

    # --- 3. selector surface --------------------------------------------------
    sel_values = sorted(set(sel_values) | set(selector_switch(insns)))
    print(f"\n=== IODARTMapperClient selector surface ===")
    print(f"externalMethod @ {ext_method[1]:#x} (vtable slot"
          f" {ext_method[0]})")
    print(f"selectors ({len(sel_values)}):"
          f" {', '.join(hex(s) for s in sel_values)}")
    if arg_checks:
        print("argument checks (IOExternalMethodArguments field == const):")
        for off, val in arg_checks:
            field = ARGS_FIELDS.get(off, f"+{off:#x}")
            print(f"  {field:<28} == {val:#x}")
    print("\nNOTE: argument checks above are a global scan over the whole"
        "\nfunction body; attribute them to individual selectors via the"
        "\nannotated disassembly (each case begins at its branch target).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
