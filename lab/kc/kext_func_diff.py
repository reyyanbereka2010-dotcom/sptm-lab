#!/usr/bin/env python3
"""Shared primitives for function-granular kernelcache diffs.

semdiff.py and patch_hunt.py both build on this module. It answers three
questions against a decompressed kernelcache (as produced by the SPTM/KC lab
tooling):

  kext_sections(data, name)          -- the segments/sections of one kext
  get_section(data, sections, s, t)  -- (section VA, bytes) for one section
  split_functions(text)              -- split a __text blob at ARM64e prologues
  canon_insns(body, base, sections)  -- instruction strings with absolute VAs
                                        folded to (section, offset), so the same
                                        code hashes identically at a new address

Everything is derived from `uc_paths.kext_regions`, which already locates every
segment of every kext in the flight-build kernelcache. Parsing that file is
expensive, so the derived region list is cached per (length, head bytes).
"""
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uc_paths  # noqa: E402
from kext_names import KextNameError, resolve_kext_name  # noqa: E402
from arm64_sweep import disasm_all  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

# ARM64e prologue marker: `bti c`.
BTI_C = 0xD503245F

_REGION_CACHE = {}


class KextNotFound(SystemExit):
    pass


def _regions(data):
    key = (len(data), bytes(data[:64]))
    hit = _REGION_CACHE.get(key)
    if hit is None:
        hit = uc_paths.kext_regions(data)
        _REGION_CACHE[key] = hit
    return hit


def kext_sections(data, name):
    """(resolved_bundle_id, sections, all_regions) for kext `name`.

    `name` may be a short unique component (e.g. AppleJPEGDriver). Resolution
    is shared via lab/kext_names.py so a short name never silently scans the
    wrong id and report zero tables/handlers.

    `sections` is a list of (kext, segname, sectname, file_off, file_end, va)
    tuples. Raises KextNotFound (a SystemExit subclass, matching what callers
    already guard for) when the kext is absent or the name is ambiguous.
    """
    regs = _regions(data)
    known = {kn for _f0, _f1, _va, kn, _sn in regs}
    try:
        resolved = resolve_kext_name(name, known)
    except KextNameError as exc:
        raise KextNotFound(str(exc)) from exc
    secs = []
    for f0, f1, va, kn, sn in regs:
        if kn == resolved:
            # uc_paths does not expose the segment name separately; the
            # __text/__cstring/... strings it returns ARE section names, and the
            # callers only ever key on the section. Keep segname None so
            # get_section can match either way.
            secs.append((kn, None, sn, f0, f1, va))
    if not secs:
        raise KextNotFound(f"kext not found: {name}")
    return resolved, secs, regs


def get_section(data, sections, segname, sectname):
    """(va, bytes) for the first section named `sectname`.

    `segname` is accepted for API compatibility and ignored: the region table
    keys on the section name, and every caller prefers __TEXT_EXEC.__text then
    falls back to __TEXT.__text, which resolve to the same single __text blob.
    Returns (0, b"") when the section is absent, so callers can test truthiness.
    """
    for _kn, _seg, sn, f0, f1, va in sections:
        if sn == sectname:
            return va, data[f0:f1]
    return 0, b""


def split_functions(text):
    """Yield (offset_in_text, function_bytes) split at every `bti c`.

    A leading fragment before the first `bti c` (alignment padding, a jump
    table, or a hand-written stub) is skipped by starting at the first marker.
    """
    starts = [i for i in range(0, max(0, len(text) - 3), 4)
              if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    for k, i in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(text)
        yield i, text[i:end]


def _fold(va, sections):
    """Map an absolute VA to 'sectionname+offset' when it lands in a section."""
    if va is None or va < 0:
        return None
    for _kn, _seg, sn, f0, f1, base in sections:
        size = f1 - f0
        if base <= va < base + size:
            return f"{sn}+{va - base:#x}"
    return None


def canon_insns(body, base, sections):
    """Canonical, hashable instruction strings for one function.

    Absolute immediates (branch targets, adrp-fed addresses, pointers loaded out
    of a table) are folded to (section, offset); everything else is preserved.
    This is the coarser normalisation patch_hunt.py uses for its global ranking;
    semdiff.py applies a stricter, address-blind normalisation of its own.
    """
    out = []
    for ins in disasm_all(MD, body, base):
        parts = []
        for o in ins.operands:
            if o.type == capstone.arm64.ARM64_OP_REG:
                parts.append(ins.reg_name(o.reg))
            elif o.type == capstone.arm64.ARM64_OP_IMM:
                folded = _fold(o.imm, sections)
                parts.append(folded if folded else f"{o.imm:#x}")
            elif o.type == capstone.arm64.ARM64_OP_MEM:
                b = ins.reg_name(o.mem.base)
                if o.mem.index:
                    idx = ins.reg_name(o.mem.index)
                    s = f"[{b}+{idx}*{o.mem.scale}"
                else:
                    s = f"[{b}"
                if o.mem.disp:
                    s += f"+{o.mem.disp:#x}"
                parts.append(s + "]")
            else:
                parts.append("?")
        out.append(ins.mnemonic + " " + ", ".join(parts))
    return out
