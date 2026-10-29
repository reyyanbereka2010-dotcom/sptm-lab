import json, struct, bisect
BASE = 0xfffffff007004000
symd = json.load(open('kernel-24A446.decompressed.symbols.json'))
syms = [(int(k), v) for k, v in symd.items()]
jv = iv = None
for a, n in syms:
    if n.endswith('vtable for AppleJPEGDriverUserClient'): jv = a
    if n.endswith('vtable for IOUserClient'): iv = a
print('jpeg vt', hex(jv) if jv else None, 'iouc vt', hex(iv) if iv else None)
if not jv or not iv:
    for a, n in sorted(syms):
        if 'AppleJPEGDriverUserClient' in n or n.endswith('vtable for IOUserClient'):
            print(hex(a), n)
    raise SystemExit(1)
img = open('kernel-24A446.decompressed', 'rb').read()

def rd(va):
    off = va - 0xfffffff007bbc000 + 0xbb8000
    w = struct.unpack('<I', img[off:off+4])[0]
    return BASE + (w & 0xFFFFFFFF)

ktext_lo, ktext_hi = 0xfffffff007000000, 0xfffffff00b000000
sorted_syms = sorted((a, n) for a, n in syms if ktext_lo < a < ktext_hi)
addrs = [a for a, _ in sorted_syms]
def nm(t):
    i = bisect.bisect_right(addrs, t) - 1
    if i >= 0:
        a, n = sorted_syms[i]
        return n + ('+0x%x' % (t - a) if t != a else '')
    return '?'

for slot in range(160, 210):
    a = rd(jv + 8*slot); b = rd(iv + 8*slot)
    mark = ' <== OVERRIDE' if a != b else ''
    print('slot %3d  jpeg %-18s %-44s base %-18s %s%s' % (slot, hex(a), nm(a), hex(b), nm(b), mark))
