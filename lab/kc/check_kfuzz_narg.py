#!/usr/bin/env python3
"""Cross-check generated KFuzzSyscalls.h table kinds/narg against the 24A446
bsd_syscall_table packed narg word. Prints mismatches only."""
import re
import struct
import sys

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _HERE)
from syscall_surface import MachO, BSD_TABLE

KC = os.path.join(_HERE, 'kernel-24A446.decompressed')
m = MachO(KC)

# parse generated header
hdr = open(os.path.join(_REPO, 'JBApp', 'KFuzzSyscalls.h')).read()
rows = {}
for mm in re.finditer(r'\{\s*"([^"]+)",\s*(\d+),\s*\{([^}]*)\},\s*(\d+)\s*\}', hdr):
    name, narg, ks, fl = mm.group(1), int(mm.group(2)), mm.group(3), int(mm.group(4))
    rows[len(rows)] = (name, narg, fl)   # order preserved == index

bad = 0
for i in range(len(rows)):
    w = m.q(BSD_TABLE + i * 24 + 0x10) or 0
    k_narg = (w >> 32) & 0xffff
    name, narg, fl = rows[i]
    if k_narg != narg:
        bad += 1
        if bad <= 40:
            print("idx %3d %-28s master_narg=%d kern_narg=%d" % (i, name, narg, k_narg))
print("total narg mismatches: %d / %d" % (bad, len(rows)))
