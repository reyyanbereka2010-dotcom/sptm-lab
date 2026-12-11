import struct
BASE = 0xfffffff007004000
for tag, path, tfo in (("A", "lab/kc/kernel-24A446.decompressed", 0xc212d0),
                       ("B", ".analysis/27.2.1_24B156/kernel-24B156.decompressed", 0xc2d3c8)):
    d = open(path, "rb").read()
    q, mg, pk = struct.unpack_from("<QQQ", d, tfo + 336 * 24)
    low = q & 0xffffffff
    print("%s entry336: q=%#018x low32=%#x munge=%#018x pk=%#018x -> handler=%#x"
          % (tag, q, low, mg, pk, BASE + low))
