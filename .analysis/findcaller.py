import importlib.util, struct
spec = importlib.util.spec_from_file_location("dis_va", "lab/kc/dis_va.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
MASK = 0xFC000000
for name in ("lab/kc/kernel-24A446.decompressed", "lab/kc/kernel-24B119.decompressed"):
    data = open(name, "rb").read(); segl = m.build_segments(data)
    tgts = {0xfffffff0088ce000: "A:lzvn0x88ce000",
            0xfffffff0088fb460: "B:lzvn0x88fb460",
            0xfffffff0088c7c80: "A:0x88c7c80",
            0xfffffff0088ca928: "A:0x88ca928(x101)"}
    hits = []
    for sva, eva, sfo, kn, sn in segl:
        if sn not in ("__TEXT_EXEC",):
            continue
        blob = data[sfo:sfo + (eva - sva)]
        for o in range(0, len(blob) - 3, 4):
            w = struct.unpack_from("<I", blob, o)[0]
            if (w & MASK) not in (0x94000000, 0x14000000):
                continue
            imm = w & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            pc = sva + o; tgt = (pc + (imm << 2)) & 0xFFFFFFFFFFFFFFFF
            if tgt in tgts:
                hits.append((hex(pc), tgts[tgt], kn))
    print("===", name, len(hits))
    for h in hits[:40]:
        print("   ", h)
