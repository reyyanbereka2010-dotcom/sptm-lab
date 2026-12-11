import struct, sys, capstone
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
def resolve(data,name):
    for koff,kvm in fileset_entries(data):
        for nm,sva,sfo,ssz in segs(data,koff):
            if nm==name: return sva,sfo,ssz
    return None
data=open(sys.argv[1],"rb").read()
targets=[int(x,0) for x in sys.argv[2:]]
sva,sfo,ssz=resolve(data,"__TEXT_EXEC")
# find __text specifically
# __text is a section; here just scan whole __TEXT_EXEC
text=data[sfo:sfo+ssz]
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN); md.detail=True
print("targets:", [hex(t) for t in targets])
for off in range(0,len(text),4):
    word=text[off:off+4]
    if len(word)<4: break
    insns=list(md.disasm(word, sva+off))
    if not insns: continue
    ins=insns[0]
    if ins.mnemonic in ("b","bl") and ins.operands and ins.operands[0].type==capstone.arm64.ARM64_OP_IMM:
        tgt=ins.operands[0].imm
        for t in targets:
            if tgt==t:
                print(f"{ins.mnemonic} to {t:#x} from {ins.address:#018x}")
