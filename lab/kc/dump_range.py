import os, struct
KC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kernel-24A446.decompressed")
f = open(KC, 'rb').read()
BASE = 0xfffffff007004000
DC_VA, DC_FO = 0xfffffff007bbc000, 0xbb8000
def fo(v): return v - DC_VA + DC_FO
start, end = fo(0xfffffff007e33640), fo(0xfffffff007e33780)
for o in range(start, end, 8):
    w = struct.unpack_from('<Q', f, o)[0]
    lo = w & 0xFFFFFFFF
    hi = (w >> 32) & 0xFFFFFFFF
    d = BASE + lo if lo else 0
    print(hex(DC_VA + (o - DC_FO)), '%016x' % w, 'lo=%08x -> %s  hi=%08x' % (lo, hex(d), hi))
