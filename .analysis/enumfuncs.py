import struct, capstone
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
def textsec(path):
    data=open(path,"rb").read()
    for koff,vm in fileset_entries(data):
        for name,sva,sfo,ssz in segs(data,koff):
            if name=="__TEXT_EXEC":
                return data,sva,sfo,ssz
BTI=bytes([0x5f,0x24,0x03,0xd5])
def funcs(path):
    data,va,fo,sz=textsec(path)
    seg=data[fo:fo+sz]
    starts=[i for i in range(0,sz-3,4) if seg[i:i+4]==BTI]
    out=[]
    for k,s in enumerate(starts):
        e=starts[k+1] if k+1<len(starts) else sz
        body=seg[s:e]
        out.append((va+s, va+e, body))
    return out, data, va, fo
def wide(body):
    md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
    n=0
    for ins in md.disasm(body,0):
        if ins.mnemonic in ("st2","st3","st4"): n+=1
        elif ins.mnemonic in ("stp","ldp","str","ldr") and any(r in ins.op_str for r in ("q","d")): n+=1
    return n
fa,_,_,_=funcs("lab/kc/kernel-24A446.decompressed")
fb,_,_,_=funcs("lab/kc/kernel-24B119.decompressed")
print(f"A funcs={len(fa)}  B funcs={len(fb)}")
# pair by index
for i in range(max(len(fa),len(fb))):
    A=fa[i] if i<len(fa) else None
    B=fb[i] if i<len(fb) else None
    if A and B:
        n=min(len(A[2]),len(B[2]))
        diff=sum(1 for j in range(n) if A[2][j]!=B[2][j])
        frac=diff/n if n else 1
        if frac>0.02:
            print(f"idx{i:3d} A@{A[0]:#018x} sz{len(A[2]):5d}(w{wide(A[2])})  B@{B[0]:#018x} sz{len(B[2]):5d}(w{wide(B[2])})  diff={diff}/{n} ({100*frac:.0f}%)")
    else:
        which="A only" if A else "B only"
        f=A or B
        print(f"idx{i:3d} {which} @{f[0]:#018x} sz{len(f[2]):5d}(w{wide(f[2])})")
