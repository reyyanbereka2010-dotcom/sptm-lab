#!/usr/bin/env python3
"""Print function extents (LC_FUNCTION_STARTS) around given VAs and disassemble."""
import sys, bisect
sys.path.insert(0, '/path/to/sptm-lab/lab')
sys.path.insert(0, '/path/to/sptm-lab/lab/kc')
from kcfileset import load_kernel
import capstone
from funcstarts import decode as fs_decode

data = open('/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed', 'rb').read()
nm, text_base, starts = fs_decode(data, 'com.apple.driver.AppleSEPKeyStore')
starts = sorted(starts)

def extent(va):
    i = bisect.bisect_right(starts, va) - 1
    a = starts[i]
    b = starts[i + 1]
    return a, b

for va in [int(x, 0) for x in sys.argv[1:]]:
    a, b = extent(va)
    print(f'{va:#x} in fn [{a:#x}, {b:#x}) size {b-a:#x}')
