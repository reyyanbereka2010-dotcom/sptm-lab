import struct
img = open('kernel-24A446.decompressed', 'rb').read()
# find 'mov wN, #0x2cc' encodings in jpeg code range, then check following movk #0xe000
for wreg in range(32):
    enc = 0x52800000 | (0x2cc << 5) | wreg
    b = struct.pack('<I', enc)
    idx = 0
    while True:
        i = img.find(b, idx)
        if i < 0:
            break
        idx = i + 1
        if not (0x8c6b000 <= i <= 0x8d00000):
            continue
        nxt = struct.unpack('<I', img[i+4:i+8])[0] if i+8 <= len(img) else 0
        # movk wN, #0xe000, lsl #16 : 0x72a00000 | (0xe000<<5) | wreg (hw=1)
        if nxt == 0x72A00000 | (0xe000 << 5) | wreg:
            print('CannotLoad-const at', hex(0xfffffff007004000 + i), 'w%d' % wreg)
