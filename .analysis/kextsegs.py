import struct
LC_SEGMENT_64=0x19
def fileset_entries(data):
    ncmds=struct.unpack_from("<I",data,16)[0]; off=32; out=[]
    for _ in range(ncmds):
        cmd,size=struct.unpack_from("<II",data,off)
        if cmd==0x80000035:
            vmaddr,fileoff,entry_id=struct.unpack_from("<QQQ",data,off+8)
            name=data[off+entry_id:off+size].split(b"\x00")[0].decode()
            out.append((fileoff,vmaddr,name))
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
            out.append((name,vmaddr,fileoff,filesize))
        off+=size
    return out
for nm,path in [("A","lab/kc/kernel-24A446.decompressed"),("B","lab/kc/kernel-24B119.decompressed")]:
    data=open(path,"rb").read()
    for koff,kvm,kname in fileset_entries(data):
        if "AppleFSCompressionTypeZlib" in kname:
            print(f"=== {nm} kext {kname} fileset vmbase {kvm:#x} fileoff {koff:#x} ===")
            for name,sva,sfo,ssz in segs(data,koff):
                print(f"  seg {name:16s} vm {sva:#018x} fo {sfo:#x} sz {ssz:#x}")
