#!/usr/bin/env python3
"""ad-hoc: dump a full function or string-referencing functions, raw fileset."""
import os
import sys
import capstone

HERE = "/path/to/sptm-lab/lab/kc"
sys.path.insert(0, HERE)
from funcstarts import decode as decode_funcstarts
from kext_func_diff import get_section, kext_sections

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
BUILDS = {
    "23E254": "/path/to/sptm-lab/lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5",
    "23F77": "/path/to/sptm-lab/lab/kc/26.5/23F77__iPhone17,5/kernelcache.release.iPhone17,5",
    "26.6.1": "/path/to/sptm-lab/lab/kc/26.6.1/23G83__iPhone17,5/kernelcache.release.v59",
    "24A446": "/path/to/sptm-lab/lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5",
    "24B156": "/path/to/sptm-lab/lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5",
}


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load(build, kext):
    if kcimage is not None:
        kcimage.guard(BUILDS[build])
    data = open(BUILDS[build], "rb").read()
    name, sections, _r = kext_sections(data, kext)
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    starts = None
    try:
        _n, tb, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    if starts and tb is not None:
        entries = sorted({s for s in starts if va <= s < va + len(text)})
    else:
        entries = [va + i for i in range(0, len(text) - 3, 4)
                   if int.from_bytes(text[i:i+4], "little") == 0xD503237F]
    return va, text, entries


def dump(text, va, entries, entry, limit=None):
    i = entries.index(entry)
    end = entries[i+1] if i+1 < len(entries) else va + len(text)
    n = 0
    for t in MD.disasm(text[entry-va:end-va], entry):
        print("  %#x  %-9s %s" % (t.address, t.mnemonic, t.op_str))
        n += 1
        if limit and n >= limit:
            break


if __name__ == "__main__":
    build, kext, addr = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
    va, text, entries = load(build, kext)
    i = max(k for k in range(len(entries)) if entries[k] <= addr)
    entry = entries[i]
    print("%s %s entry %#x  (requested %#x)" % (build, kext, entry, addr))
    dump(text, va, entries, entry, limit)
