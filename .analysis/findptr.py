import importlib.util, struct
spec = importlib.util.spec_from_file_location("kfd", "lab/kc/kext_func_diff.py")
K = importlib.util.module_from_spec(spec); spec.loader.exec_module(K)
data = open("lab/kc/kernel-24A446.decompressed", "rb").read()
bid, sections, regs = K.kext_sections(data, "com.apple.AppleFSCompression.AppleFSCompressionTypeZlib")
low = 0x088ce000
print("sections:", [(s[0], s[1], s[2], hex(s[3]), hex(s[4]), hex(s[5])) for s in sections])
import re
# chained-fixup 64-bit slots: search for low32 == 0x088ce000 in 8-byte aligned slots across all sections
for kn, seg, sn, f0, f1, va in sections:
    blob = data[f0:f1]
    for o in range(0, len(blob) - 7, 4):
        w = struct.unpack_from("<Q", blob, o)[0]
        if (w & 0xFFFFFFFF) == low:
            print("PTR cand", kn, seg, sn, hex(va + o), hex(w))
