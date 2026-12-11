#!/usr/bin/env python3
"""aa_locate.py — build-independent locator for the CVE-2026-86950 rasterizer.

No addresses, no symbol names, no fixed offsets are hardcoded. Candidate sites
are found by scanning instruction encodings, then each site is decoded in a
window and classified from instruction *semantics*. The same tool therefore
works across dyld shared cache builds ("boot hashes") without edits.

Finds:
  1. aa_double_to_fixed conversion sites, classified VULNERABLE (bare convert)
     or PATCHED (clamp between the 4096*x+0.5 math and the convert), and split
     into the moveto (32-bit saturating) / lineto (64->32 wrapping) pair whose
     disagreement corrupts the bbox;
  2. the coverage-buffer allocation, via the `cmp wN, #1015` malloc/alloca gate;
  3. the stack frame map: distance from the alloca'd coverage buffer end to
     every saved callee-saved register, the saved frame pointer, and the signed
     return address — computed from the function's own prologue/epilogue.

Usage: aa_locate.py <CoreGraphics macho>
Exit status: 0 vulnerable, 1 patched / not found.
"""
import json
import re
import struct
import sys
from collections import OrderedDict

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

GATE = 1015          # width_px > 1015 -> malloc, else alloca

MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
MD.detail = False

# instruction encodings, masked to ignore register operands
PAT_CONV_W = (0x1E780000, 0xFFFFFC00)   # fcvtzs wN, dM      (saturate to int32)
PAT_CONV_V = (0x4EE1B800, 0xFFFFFC00)   # fcvtzs vN.2d, vM.2d (64-bit lanes)
PAT_XTN = (0x0EA12800, 0xFFFFFC00)      # xtn    vN.2s, vM.2d
PAT_CMP_GATE = (0x71000000 | (GATE << 10), 0xFFFFFC00)  # cmp wN, #1015


def load_macho(path):
    d = open(path, 'rb').read()
    magic, cputype, cpusub, ftype, ncmds, sizeofcmds, flags, res = \
        struct.unpack_from('<IiiIIIII', d, 0)
    if magic != 0xfeedfacf:
        raise SystemExit(f"{path}: not a 64-bit Mach-O (magic {magic:#x})")
    segs = []
    off = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', d, off)
        if cmd == 0x19:
            name = d[off + 8:off + 24].rstrip(b'\0').decode()
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<QQQQ', d, off + 24)
            segs.append((name, vmaddr, vmsize, fileoff, filesize))
        off += cmdsize
    return d, segs


def scan_words(code, base, pattern):
    """Return vmaddrs of words matching (value, mask)."""
    want, mask = pattern
    out = []
    n = len(code) - 3
    unpack = struct.unpack_from
    for off in range(0, n, 4):
        if (unpack('<I', code, off)[0] & mask) == want:
            out.append(base + off)
    return out


def decode_at(code, base, vmaddr, before=0x180, after=0x40):
    """Decode a window around vmaddr; returns (insns, index_of_target)."""
    start = max(base, vmaddr - before)
    off = start - base
    chunk = code[off: off + (vmaddr - start) + after]
    insns = list(MD.disasm(chunk, start))
    idx = next((i for i, x in enumerate(insns) if x.address == vmaddr), None)
    return insns, idx


def imm(op):
    """Parse the first immediate operand in an op_str, ignoring #[...] noise."""
    m = re.search(r'#?\s*(-?(?:0x[0-9a-fA-F]+|\d+))', op)
    if not m:
        return None
    tok = m.group(1)
    try:
        return int(tok, 16) if '0x' in tok else int(tok)
    except ValueError:
        return None


def regs_of(op_str):
    """Registers from the store-list part of an stp/ldp operand string."""
    head = op_str.split('[')[0]
    return [r.strip() for r in head.split(',') if r.strip()]


def reg_base(op):
    """Normalise an operand to its register base: 'v0.2d' -> 'v0', 'd3' -> 'd3'."""
    r = op.strip().split(',')[0].strip()
    if r.startswith('v') and '.' in r:
        return r.split('.')[0]
    return r


def writes(ins, base):
    """Does this instruction write register `base`?"""
    if not ins.op_str:
        return False
    return reg_base(ins.op_str) == base


def classify(insns, idx):
    """VULNERABLE vs PATCHED by dataflow, not by proximity.

    The converted value must be produced by the 4096*x+0.5 fmadd/fmla (that is
    aa_double_to_fixed). If anything rewrites the register in between — the
    26.7.1 clamp is an fcmp/fcsel pair, but fmin/fmax or a branch work too —
    the site is PATCHED.
    """
    conv = insns[idx]
    src = reg_base(conv.op_str.split(',')[-1])
    producer = None
    for j in range(idx - 1, max(-1, idx - 5), -1):
        if writes(insns[j], src):
            producer = insns[j]
            break
    if producer is None or producer.mnemonic not in ('fmadd', 'fmla', 'fcsel',
                                                     'fmin', 'fmax', 'fminnm', 'fmaxnm'):
        return None
    if conv.op_str.startswith('v'):
        kind = 'lineto (64->32 wrap)'
        nxt = insns[idx + 1] if idx + 1 < len(insns) else None
        if not (nxt and nxt.mnemonic == 'xtn'):
            return None
    else:
        kind = 'moveto (32-bit saturate)'

    if producer.mnemonic in ('fmadd', 'fmla'):
        # an explicit fcmp on the same register between math and convert is the
        # clamp test (the fcsel may sit after the compare)
        clamped = any(w.mnemonic == 'fcmp' and src in w.op_str
                      for w in insns[max(0, idx - 4):idx])
        state = 'PATCHED' if clamped else 'VULNERABLE'
    else:
        state = 'PATCHED'
    return {
        'addr': hex(conv.address),
        'kind': kind,
        'state': state,
        'producer': f'{producer.mnemonic} {producer.op_str}',
        'convert': f'{conv.mnemonic} {conv.op_str}',
    }


def function_start(insns, idx):
    for i in range(idx, max(-1, idx - 1200), -1):
        if insns[i].mnemonic in ('pacibsp', 'paciasp'):
            nxt = insns[i + 1] if i + 1 < len(insns) else None
            if nxt is not None and nxt.mnemonic in ('pacibsp', 'stp', 'sub', 'paciasp'):
                return i
    return max(0, idx - 400)


def frame_map(insns, start, gate_ins):
    """Derive the frame layout from the prologue; distance measured from the
    end of the dynamically-sized coverage buffer (which is carved below the
    static locals region)."""
    frame_size = None
    saves = []
    locals_size = None
    for ins in insns[start:start + 16]:
        if ins.mnemonic == 'stp' and ins.op_str.endswith('!') and '[sp' in ins.op_str:
            frame_size = abs(imm(ins.op_str.split('[')[1]))
            saves.append((0, regs_of(ins.op_str)))
        elif ins.mnemonic == 'stp' and '[sp' in ins.op_str and saves:
            o = imm(ins.op_str.split('[')[1])
            saves.append((abs(o) if o is not None else 0, regs_of(ins.op_str)))
    for ins in insns[start:start + 26]:
        if ins.mnemonic == 'sub' and ins.op_str.startswith('sp, sp,'):
            locals_size = abs(imm(ins.op_str))
            break
    if frame_size is None or locals_size is None:
        return None
    alloca = None
    for ins in insns[start:start + 420]:
        if ins.mnemonic == 'mov' and ins.op_str.startswith('sp, x'):
            alloca = {'addr': hex(ins.address), 'source_reg': ins.op_str.split(',')[1].strip()}
            break
    rows = []
    for off, regs in sorted(saves):
        rows.append({
            'offset_from_buffer_end': hex(locals_size + off),
            'regs': regs,
            'pac_signed': any(r in ('x30', 'lr') for r in regs),
            'note': 'return address (PAC) — corruption faults at retab'
                    if any(r in ('x30', 'lr') for r in regs)
                    else 'callee-saved data register (unsigned)',
        })
    return {
        'function_start': hex(insns[start].address),
        'gate': hex(gate_ins.address),
        'frame_size': hex(frame_size),
        'locals_size': hex(locals_size),
        'alloca': alloca,
        'saves': rows,
    }


def main():
    path = sys.argv[1]
    d, segs = load_macho(path)
    name, vmaddr, vmsize, fileoff, filesize = next(s for s in segs if s[0] == '__TEXT')
    code = d[fileoff:fileoff + filesize]

    conv_sites = []
    for pat in (PAT_CONV_W, PAT_CONV_V):
        for site in scan_words(code, vmaddr, pat):
            insns, idx = decode_at(code, vmaddr, site)
            if idx is None:
                continue
            c = classify(insns, idx)
            if c:
                conv_sites.append(c)

    # The wrapping lineto conversion is the rare signature; the vulnerable pair
    # is a saturating moveto in the same function cluster. Anchor on the wrap.
    wraps = [c for c in conv_sites if c['kind'].startswith('lineto')]
    pairs = []
    for w in wraps:
        wv = int(w['addr'], 16)
        near = [c for c in conv_sites
                if c['kind'].startswith('moveto') and 0 < wv - int(c['addr'], 16) <= 0x600]
        partner = max(near, key=lambda c: int(c['addr'], 16)) if near else None
        pairs.append({'wrap': w, 'saturating_partner': partner})

    gates = scan_words(code, vmaddr, PAT_CMP_GATE)
    frames = []
    for g in gates:
        insns, idx = decode_at(code, vmaddr, g, before=0x1800, after=0x40)
        if idx is None:
            continue
        s = function_start(insns, idx)
        fm = frame_map(insns, s, insns[idx])
        if fm:
            frames.append(fm)

    vuln = [p for p in pairs
            if p['wrap']['state'] == 'VULNERABLE'
            and p['saturating_partner'] is not None
            and p['saturating_partner']['state'] == 'VULNERABLE']
    out = OrderedDict()
    out['image'] = path
    out['text'] = {'vmaddr': hex(vmaddr), 'size': hex(filesize)}
    out['verdict'] = 'VULNERABLE' if vuln else 'PATCHED'
    out['pairs'] = pairs
    out['alloca_gates'] = [hex(g) for g in gates]
    out['frames'] = frames
    print(json.dumps(out, indent=2))
    return 0 if vuln else 1


if __name__ == '__main__':
    sys.exit(main())