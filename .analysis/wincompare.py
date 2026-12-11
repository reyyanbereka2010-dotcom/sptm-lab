import struct
LC_SEGMENT_64=0x19
def fileset_entries(data):
    ncmds=struct.unpack_from("<I",data,16)[0]; off=32; out=[]
    for _ in range(ncmds):
        cmd,size=struct.unpack_from("<II",data,off)
        if cmd==0x80000035:
            vmaddr,fileoff,entry_id=struct.unpack_from("<QQQ",data,off+8)
            out.append((fileoff,vmaddr))
        off+=size
    return out
def segs(data,koff):
    ncmds=struct.unpack_from("<I",data,koff+16)[0]; off=koff+32; out=[]
    for _ in range(ncmds):
        cmd,size=struct.unpack_from("<II",data,off)
        if cmd==LC_SEGMENT_64:
            name=data[off+8:off+24].rstrip(b"\x00").decode()
            vmaddr,filesize=struct.unpack_from("<QQ",data,off+24)
            fileoff=struct.unpack_from("<Q",data,off+40)[0]
            if filesize: out.append((name,vmaddr,fileoff,filesize))
        off+=size
    return out
def txt_region(path):
    data=open(path,"rb").read()
    for koff,vm in fileset_entries(data):
        for name,sva,sfo,ssz in segs(data,koff):
            if name=="__TEXT_EXEC":
                return data, sva, sfo, ssz
dataA,vaA,foA,szA=txt_region("lab/kc/kernel-24A446.decompressed")
dataB,vaB,foB,szB=txt_region("lab/kc/kernel-24B119.decompressed")
print(f"A __TEXT_EXEC va={vaA:#x} fo={foA:#x} sz={szA:#x}")
print(f"B __TEXT_EXEC va={vaB:#x} fo={foB:#x} sz={szB:#x}")
# compare known decoder windows in BYTES with fixed VA mapping (functions at same relative position?)
# Instead compare by listing byte-diff runs after aligning B fo to A fo at function starts.
def win(data,fo,va,lo,ln):
    off=fo+(lo-va); return data[off:off+ln]
# known codec fns
pairs=[("LZVN 0x900", 0xfffffff0088c7400, 0xfffffff0088f47c0, 700),
       ("0x702", 0xfffffff0088c81c8, 0xfffffff0088f5588, 600),
       ("0xa18", 0xfffffff0088cdff8, 0xfffffff0088fb460, 600)]
for name,a,bb,ln in pairs:
    wa=win(dataA,foA,vaA,a,ln); wb=win(dataB,foB,vaB,bb,ln)
    n=min(len(wa),len(wb)); diff=sum(1 for i in range(n) if wa[i]!=wb[i])
    print(f"{name:12s} A@{a:#x} B@{bb:#x}: {diff}/{n} bytes differ ({100*diff/n:.0f}%)")
