import struct
BASE = 0xfffffff007004000
img = open('kernel-24A446.decompressed', 'rb').read()
FOFF = 0xfffffff007bbc000 - 0xbb8000  # va - FOFF = fileoff for __DATA_CONST

def rd32(va):
    return struct.unpack('<I', img[va - FOFF: va - FOFF + 4])[0]

def ptr(va):
    return BASE + (rd32(va) & 0xFFFFFFFF)

MLO, MHI = 0xfffffff007e00000, 0xfffffff007f00000
JLO, JHI = 0xfffffff008c6b000, 0xfffffff008d00000
found = []
for va in range(MLO, MHI, 8):
    ok = 0
    for k in range(12):
        e = va + 40 * k
        fn = ptr(e)
        if not (JLO <= fn < JHI):
            break
        si, st, so, so2 = rd32(e+8), rd32(e+12), rd32(e+16), rd32(e+20)
        if si > 0xfff or st > 0x2000 or so > 0xfff or so2 > 0x2000:
            break
        ok += 1
    if ok >= 3:
        found.append((va, ok))
for va, ok in found[:40]:
    print('table?', hex(va), 'entries', ok)
    for k in range(min(ok, 12)):
        e = va + 40 * k
        ent = rd32(e + 32)
        estr = ''
        if ent:
            p = ptr(e + 32)
            try:
                o = p - BASE
                estr = img[o:img.index(b'\0', o)].decode('utf8', 'replace')
            except Exception:
                estr = '?' + hex(p)
        print('   sel%d fn=%s si=%d st=%d so=%d so2=%d async=%d ent=%r' % (
            k, hex(ptr(e)), rd32(e+8), rd32(e+12), rd32(e+16), rd32(e+20),
            img[e - FOFF + 24], estr))
