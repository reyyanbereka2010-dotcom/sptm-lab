#!/usr/bin/env python3
"""Quick probe: read sy_call slot 336 raw fields in both kernels."""
import struct

for tag, path in [("A(24A446)", "lab/kc/kernel-24A446.decompressed"),
                  ("B(24B156)", ".analysis/27.2.1_24B156/kernel-24B156.decompressed")]:
    d = open(path, "rb").read()
    va = 0xfffffff007c252d0 + 336 * 24
    fo = va - 0xfffffff007004000
    q = struct.unpack_from("<Q", d, fo)[0]
    q1 = struct.unpack_from("<Q", d, fo + 8)[0]
    pk = struct.unpack_from("<Q", d, fo + 16)[0]
    low = q & 0xffffffff
    call = 0xfffffff007004000 + low
    print("%s len=%#x" % (tag, len(d)))
    print("  slot VA %#x fo %#x" % (va, fo))
    print("  qword=%#018x low32=%#x -> handler=%#x" % (q, low, call))
    print("  munge=%#018x packed=%#018x narg=%d argb=%d flags=%#x"
          % (q1, pk, (pk >> 48) & 0xffff, (pk >> 32) & 0xffff, pk & 0xffffffff))
    # sanity: entry 0 (syscall) and entry 336 neighbors
    for idx in (0, 97, 336, 337):
        so = 0xfffffff007c252d0 - 0xfffffff007004000 + idx * 24
        qq = struct.unpack_from("<Q", d, so)[0]
        pp = struct.unpack_from("<Q", d, so + 16)[0]
        print("  idx %3d: call=%#x narg=%d argb=%d"
              % (idx, 0xfffffff007004000 + (qq & 0xffffffff),
                 (pp >> 48) & 0xffff, (pp >> 32) & 0xffff))
    print()
