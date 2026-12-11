#!/usr/bin/env python3
"""
[INPUT]: depends on kext_regions() from lab/kext_callers.py.
[OUTPUT]: prints the sorted list of unique kext bundle ids in a kernelcache.
[POS]: tiny recon helper for the bound-delta sweep; it enumerates which kexts a
       build actually carries so an app-openable class can be mapped to the
       right owning kext name in THIS build (target t8140 vs the A15 census).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kext_callers import kext_regions  # noqa: E402


def main(argv):
    kernel = argv[0]
    data = open(kernel, "rb").read()
    regs = kext_regions(data)
    names = sorted({kn for _f0, _f1, _va, kn, _sn in regs})
    filt = argv[1] if len(argv) > 1 else None
    for n in names:
        if filt and filt.lower() not in n.lower():
            continue
        print(n)
    print(f"# {len(names)} kexts in {kernel}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1:])
