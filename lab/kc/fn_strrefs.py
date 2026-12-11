#!/usr/bin/env python3
"""
[INPUT]: depends on build_segments/va2fo from lab/kc/dis_va, on kext_sections
         from lab/kc/kext_func_diff, and on capstone.
[OUTPUT]: exports resolve_refs(), main(); prints every adrp+add address a
          function forms, annotated with the C string at that address.
[POS]: identification tool of the version-diff hunt. fn_gap_hunt shows that a
       function changed; this shows WHAT it compares against, so a gate can be
       named (an entitlement string, a property name) instead of guessed.

Usage:
  fn_strrefs.py <kernelcache> <va> [--max-insns N]
"""

import argparse
import os
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dis_va import build_segments, va2fo                # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True


def _cstring(data, segl, va, limit=160):
    fo, _kn, _sn = va2fo(segl, va)
    if fo is None:
        return None
    raw = data[fo:fo + limit].split(b"\x00")[0]
    if len(raw) < 3:
        return None
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not all(32 <= ord(c) < 127 for c in s):
        return None
    return s


def resolve_refs(data, segl, va, max_insns):
    """Yield (insn_index, insn_address, target_va, cstring) for adrp+add pairs."""
    fo, _kn, _sn = va2fo(segl, va)
    if fo is None:
        raise SystemExit(f"VA {va:#x} not in any segment")
    code = data[fo:fo + max_insns * 4]
    page = {}
    for k, ins in enumerate(MD.disasm(code, va)):
        if ins.mnemonic == "adrp":
            page[ins.operands[0].reg] = ins.operands[1].imm
        elif ins.mnemonic in ("add", "ldr") and len(ins.operands) >= 3:
            base = ins.operands[1]
            if (base.type == capstone.arm64.ARM64_OP_REG
                    and base.reg in page
                    and ins.operands[2].type == capstone.arm64.ARM64_OP_IMM):
                target = page[base.reg] + ins.operands[2].imm
                yield k, ins.address, target, _cstring(data, segl, target)
        elif ins.mnemonic == "ret":
            return


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kernel")
    ap.add_argument("va", type=lambda x: int(x, 0))
    ap.add_argument("--max-insns", type=int, default=400)
    a = ap.parse_args(argv)

    data = open(a.kernel, "rb").read()
    segl = build_segments(data)
    seen = set()
    for k, iaddr, target, s in resolve_refs(data, segl, a.va, a.max_insns):
        if target in seen:
            continue
        seen.add(target)
        if s is None:
            continue
        print(f"  ins {k:4}  {iaddr:#x} -> {target:#x}  {s!r}")


if __name__ == "__main__":
    main()
