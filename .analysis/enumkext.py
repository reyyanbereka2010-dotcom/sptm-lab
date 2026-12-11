import struct, capstone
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
def segs_in(data,koff):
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
def kext_text(path, want="AppleFSCompressionTypeZlib"):
    data=open(path,"rb").read()
    for koff,vm,name in fileset_entries(data):
        if want in name:
            for sname,sva,sfo,ssz in segs_in(data,koff):
                if sname=="__TEXT_EXEC":
                    return data,sva,sfo,ssz
_=capstone
BTI=bytes([0x5f,0x24,0x03,0xd5])
def funcs(path):
    data,va,fo,sz=kext_text(path)
    seg=data[fo:fo+sz]
    starts=[i for i in range(0,sz-3,4) if seg[i:i+4]==BTI]
    out=[]
    for k,s in enumerate(starts):
        e=starts[k+1] if k+1<len(starts) else sz
        out.append((va+s, va+e, seg[s:e]))
    return out, va, sz
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
def wide(body):
    n=0; k=0
    for ins in md.disasm(body,0):
        k+=1
        if ins.mnemonic in ("st2","st3","st4"): n+=1
        elif ins.mnemonic in ("stp","ldp","str","ldr") and any(r in ins.op_str for r in ("q","d")): n+=1
    return n,k
fa,vaA,szA=funcs("lab/kc/kernel-24A446.decompressed")
fb,vaB,szB=funcs("lab/kc/kernel-24B119.decompressed")
print(f"KESt A __TEXT_EXEC va={vaA:#x} sz={szA:#x} funcs={len(fa)}")
print(f"KEXT B __TEXT_EXEC va={vaB:#x} sz={szB:#x} funcs={len(fb)}")
print(f"{'idx':>3} {'A_VA':>20} {'Asz':>6} {'wA':>4} {'B_VA':>20} {'Bsz':>6} {'wB':>4}  bytesdiff")
for i in range(max(len(fa),len(fb))):
    A=fa[i] if i<len(fa) else None
    B=fb[i] if i<len(fb) else None
    if A and B:
        wA=wide(A[2]); wB=wide(B[2])
        n=min(len(A[2]),len(B[2]))
        diff=sum(1 for j in range(n) if A[2][j]!=B[2][j])
        flag=""
        if abs(len(A[2])-len(B[2]))>0 or (n and diff/n>0.10): flag="<== DIFFERS"
        print(f"{i:>3} {A[0]:#018x} {wA[1]:>6} {wA[0]:>4} {B[0]:#018x} {wB[1]:>6} {wB[0]:>4}  {diff}/{n} {flag}")
    else:
        f=A or B; w=wide(f[2]); which="A-only" if A else "B-only"
        print(f"{i:>3} {which} @{f[0]:#018x} sz={w[1]} w={w[0]}")
