#!/usr/bin/env python3
"""agx_map.py — map a function VA in a fileset kext into its IOUserClient
selector surface (24A446 kernelcache).

Steps:
  1. Locate the kext owning the target VA (LC_FILESET_ENTRY walk).
  2. Disassemble the kext's __TEXT_EXEC with capstone.
  3. Find BL callers of the target (and of its callers, one level up).
  4. Scan the kext's __DATA_CONST / __DATA for dispatch-table fn refs
     (4-byte kernel-cache fixup encoding: decoded_va = KC_BASE + u32)
     landing on the target or its callers; reconstruct the 40-byte
     IOExternalMethodDispatch2022 entries around every hit.

Usage: agx_map.py <kernel.decompressed> <target-va>
"""
import struct
import sys
import capstone

KC_BASE = 0xFFFFFFF007004000  # top-level __TEXT vmaddr (= fixup base)
IMAGE_BASE = KC_BASE          # §314 encoding used the same constant

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x35 | 0x80000000


def u32(buf, off):
    return struct.unpack_from("<I", buf, off)[0]


def u64(buf, off):
    return struct.unpack_from("<Q", buf, off)[0]


def find_kext(data, va):
    ncmds = u32(data, 16)
    off = 32
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_FILESET_ENTRY:
            fvmaddr, ffileoff, eid = struct.unpack_from("<QQQ", data, off + 8)
            name = data[off + eid:off + size].split(b"\0")[0].decode()
            # inner mach-o header lives at the fileset entry offset
            n2 = u32(data, ffileoff + 16)
            o2 = ffileoff + 32
            segs = {}
            for _2 in range(n2):
                c2, s2 = u32(data, o2), u32(data, o2 + 4)
                if c2 == LC_SEGMENT_64:
                    sname = data[o2 + 8:o2 + 24].split(b"\0")[0].decode()
                    va2, vs2, fo2, fs2 = struct.unpack_from("<QQQQ", data, o2 + 24)
                    segs[sname] = (va2, vs2, fo2, fs2)
                o2 += s2
            tex = segs.get("__TEXT_EXEC")
            if tex and tex[0] <= va < tex[0] + tex[1]:
                return name, segs
        off += size
    return None, None


def disasm_text_exec(data, segs):
    va, vs, fo, _fs = segs["__TEXT_EXEC"]
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    # skipdata: keep decoding past literal pools instead of stopping there.
    md.skipdata = True
    blob = data[fo:fo + vs]
    insns = [i for i in md.disasm(blob, va) if i.mnemonic != ".byte"]
    return insns


def build_call_graph(insns, targets):
    """Return {callee_va: [caller_va, ...]} for BL instructions."""
    calls = {}
    by_addr = {}
    for i in insns:
        by_addr[i.address] = i
    callers = {t: [] for t in targets}
    cur_fn = None
    for i in insns:
        if i.mnemonic == "bl":
            target = i.operands[0].imm if i.operands and i.operands[0].type == capstone.arm64.ARM64_OP_IMM else None
            if target is not None and target in callers:
                callers[target].append(i.address)
        # track current function loosely via 'sub sp, sp, #imm' prologues
    return callers


def fn_starts(insns):
    """arm64e function starts: every `pacibsp` begins a function."""
    starts = []
    for i in insns:
        if i.mnemonic == "pacibsp":
            starts.append(i.address)
    return starts


def scan_dispatch_refs(data, segs, targets, kname):
    """Scan kext __DATA_CONST + __DATA for u32 fixup-encoded fn refs."""
    hits = []
    for segname in ("__DATA_CONST", "__DATA"):
        if segname not in segs:
            continue
        va, vs, fo, _fs = segs[segname]
        blob = data[fo:fo + vs]
        for i in range(0, len(blob) - 3, 4):
            w = struct.unpack_from("<I", blob, i)[0]
            decoded = IMAGE_BASE + w
            if decoded in targets:
                hits.append((segname, va + i, decoded, w))
    return hits


def dump_dispatch_entry(data, segs, table_addr_decoded_va, hit_addr):
    """Given a hit inside a table, reconstruct the 40-byte entry and selector idx.

    IOExternalMethodDispatch2022 (40B): fn u64 (fixup-encoded low 4B),
    checkArgumentSize u32, checkStructureSize u32, checkScalarInputCount u32,
    checkStructureOutputSize u32, checkScalarOutputSize u32.
    Entries are 8-byte aligned; fn field is at entry start.
    """
    for segname in ("__DATA_CONST", "__DATA"):
        va, vs, fo, _fs = segs[segname]
        if va <= hit_addr < va + vs:
            foff = fo + (hit_addr - va)
            break
    else:
        return None
    # walk back to 8-byte aligned entry start where u32 decodes into text
    entry_start = None
    a = hit_addr & ~7
    while a >= va:
        f2 = fo + (a - va)
        w = struct.unpack_from("<I", data, f2)[0]
        d = IMAGE_BASE + w
        if 0xFFFFFFF00815C000 <= d < 0xFFFFFFF00AA90000:
            entry_start = a
        else:
            break
        a -= 8
    if entry_start is None:
        return None
    f2 = fo + (entry_start - va)
    fields = struct.unpack_from("<IIIII", data, f2 + 4)
    # selector index: count entries backwards while valid fn+shape pattern
    idx = 0
    b = entry_start - 40
    while b >= va:
        fb = fo + (b - va)
        w0 = struct.unpack_from("<I", data, fb)[0]
        d0 = IMAGE_BASE + w0
        sizes = struct.unpack_from("<IIIII", data, fb + 4)
        sane = all(s < 0x4000 for s in sizes)
        if sane and 0xFFFFFFF00815C000 <= d0 < 0xFFFFFFF00AA90000:
            idx += 1
            b -= 40
        else:
            break
    return {
        "entry_va": entry_start,
        "selector_guess": idx,
        "fn_decoded": IMAGE_BASE + struct.unpack_from("<I", data, f2)[0],
        "checkArgumentSize": fields[0],
        "checkStructureSize": fields[1],
        "checkScalarInputCount": fields[2],
        "checkStructureOutputSize": fields[3],
        "checkScalarOutputSize": fields[4],
    }


def main():
    data = open(sys.argv[1], "rb").read()
    target = int(sys.argv[2], 0)
    kname, segs = find_kext(data, target)
    if not kname:
        print(f"VA 0x{target:x} not in any kext __TEXT_EXEC")
        return 1
    print(f"kext: {kname}")
    for s, (va, vs, fo, fs) in sorted(segs.items()):
        print(f"  {s:14s} va=0x{va:x} size=0x{vs:x}")
    print(f"target: 0x{target:x}")

    insns = disasm_text_exec(data, segs)
    print(f"disassembled {len(insns)} insns of __TEXT_EXEC")

    # callers of target
    callers = build_call_graph(insns, {target})[target]
    print(f"\nBL callers of 0x{target:x}: {[hex(a) for a in callers]}")

    starts = fn_starts(insns)
    containing = None
    for s in starts:
        if s <= target:
            containing = s
        else:
            break
    print(f"containing function start: {hex(containing) if containing else 'unknown'}")

    # one level up: callers of the callers
    lvl2 = {}
    caller_fns = set()
    if callers:
        for c in callers:
            cand = [s for s in starts if s <= c]
            if cand:
                caller_fns.add(max(cand))
        print(f"caller function starts: {[hex(a) for a in sorted(caller_fns)]}")
        lvl2 = build_call_graph(insns, caller_fns)
        for t, cs in lvl2.items():
            if cs:
                print(f"  BL callers of fn 0x{t:x}: {[hex(a) for a in cs]}")

    # dispatch-table refs to target and caller fns
    targets = {target} | set(caller_fns) | {t for t, cs in lvl2.items() if cs}
    hits = scan_dispatch_refs(data, segs, targets, kname)
    print(f"\ndispatch fn-field hits ({len(hits)}):")
    for seg, addr, dec, w in hits:
        print(f"  {seg} 0x{addr:x} -> fn 0x{dec:x} (word 0x{w:x})")
        e = dump_dispatch_entry(data, segs, dec, addr)
        if e:
            print(f"    entry 0x{e['entry_va']:x} sel~{e['selector_guess']} "
                  f"fn=0x{e['fn_decoded']:x} argSz={e['checkArgumentSize']} "
                  f"structSz={e['checkStructureSize']} si={e['checkScalarInputCount']} "
                  f"so={e['checkStructureOutputSize']} so2={e['checkScalarOutputSize']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
