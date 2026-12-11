#!/usr/bin/env python3
"""Linear disassembler from an exact VA in a flattened kernelcache.

[INPUT]: argv: build label, kext name, start VA (hex), instruction count,
         optional kernelcache path. Uses lab.kext_callers.kext_regions.
[OUTPUT]: prints N instructions from the exact VA, plus the owning kext section.
[POS]: host-only ad-hoc tool for `/tmp` receipts; no device interaction.
"""
import sys
from pathlib import Path

sys.path[:0] = [
    "/path/to/sptm-lab",
    "/path/to/sptm-lab/lab",
    "/path/to/sptm-lab/lab/kc",
]
import capstone
from lab.kext_callers import kext_regions

BUILD_DIRS = {
    "23E254": "lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
    "24A446": "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5",
    "24B156": "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5",
}


def resolve(build, va):
    p = Path("/path/to/sptm-lab") / BUILD_DIRS[build]
    d = p.read_bytes()
    for f0, f1, rva, kn, sn in sorted(kext_regions(d)):
        if rva <= va < rva + (f1 - f0):
            return d, f0 + (va - rva), kn, sn
    raise SystemExit(f"VA {va:#x} not inside any kext section")


def main():
    build, kext, start_s, count_s = sys.argv[1:5]
    start = int(start_s, 0)
    count = int(count_s, 0)
    d, off, kn, sn = resolve(build, start)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    print(f"{build} owner={kn} section={sn} start={start:#x}")
    for i in md.disasm(d[off:off + count * 4], start):
        print(f"  {i.address:#x}  {i.mnemonic:8s} {i.op_str}")


if __name__ == "__main__":
    main()
