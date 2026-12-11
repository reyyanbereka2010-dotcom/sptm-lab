import struct, sys, capstone
MH=0xFEEDFACF; LC_SEGMENT_64=0x19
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
def build_segments(data):
    segl=[]
    for koff,vm in fileset_entries(data):
        for name,sva,sfo,ssz in segs(data,koff):
            segl.append((sva,sva+ssz,sfo,name))
    segl.sort(); return segl
def va2fo(segl,va):
    for sva,eva,sfo,name in segl:
        if sva<=va<eva: return sfo+(va-sva),name
    return None,None
path=sys.argv[1]; lo=int(sys.argv[2],0); hi=int(sys.argv[3],0)
data=open(path,"rb").read(); segl=build_segments(data)
fo,nm=va2fo(segl,lo)
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN); md.detail=True
code=data[fo:fo+(hi-lo)]
# find bti c boundaries
print(f"# range {lo:#x}..{hi:#x} in {nm}")
prev=None
insns=list(md.disasm(code,lo))
print(f"# total insns {len(insns)}")
for insn in insns:
    if insn.mnemonic=="bti" and insn.op_str=="c":
        print(f"FUNCSTART {insn.address:#018x}")
