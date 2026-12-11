import struct, sys, capstone, difflib
LC_SEGMENT_64=0x19
def fileset_entries(data):
    ncmds=struct.unpack_from("<I",data,16)[0]; off=32; out=[]
    for _ in range(ncmds):
        cmd,size=struct.unpack_from("<II",data,off)
        if cmd==0x80000035:
            vmaddr,fileoff,entry_id=struct.unpack_from("<QQQ",data,off+8)
            out.append((fileoff,vmaddr)); 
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
def resolve(data,lo,hi):
    segl=[]
    for koff,vm in fileset_entries(data):
        for name,sva,sfo,ssz in segs(data,koff):
            segl.append((sva,sva+ssz,sfo,name))
    for sva,eva,sfo,name in segl:
        if sva<=lo<eva: return sfo+(lo-sva)
    return None
def dis(path,lo,hi):
    data=open(path,"rb").read(); fo=resolve(data,lo,hi)
    md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN); md.detail=True
    md.skipdata=True
    out=[]
    for ins in md.disasm(data[fo:fo+(hi-lo)],lo):
        out.append((ins.address,ins.mnemonic,ins.op_str))
    return out
A=dis("lab/kc/kernel-24A446.decompressed",0xfffffff0088c81c8,0xfffffff0088c8ad0)
B=dis("lab/kc/kernel-24B119.decompressed",0xfffffff0088f5588,0xfffffff0088f5f24)
def shape(ins):
    # normalize operands to structural kind sequence, ignoring register identity
    ops=ins[2]
    # split by comma at top level
    parts=[]; depth=0; cur=""
    for ch in ops:
        if ch in "[{":
            depth+=1; cur+=ch
        elif ch in "]}":
            depth-=1; cur+=ch
        elif ch=="," and depth==0:
            parts.append(cur); cur=""
        else:
            cur+=ch
    if cur: parts.append(cur)
    kinds=[]
    for p in parts:
        p=p.strip()
        if not p: continue
        if p.startswith("["): kinds.append("M")
        elif p.startswith("#"): kinds.append("L" if p.startswith("#0xffff") else "I")
        elif p.startswith("{"): kinds.append("V")
        elif p and (p[0]=="x" or p[0]=="w" or p[0]=="q" or p[0]=="d" or p[0]=="s" or p[0]=="v" or p[0]=="b" or p[0]=="h") and len(p)<=4:
            kinds.append("R")
        else: kinds.append("O")
    return ins[1]+" "+"".join(kinds)
sa=[shape(i) for i in A]
sb=[shape(i) for i in B]
print(f"A insns={len(A)}  B insns={len(B)}")
sm=difflib.SequenceMatcher(None,sa,sb)
print("ratio",round(sm.ratio(),3))
for tag,i1,i2,j1,j2 in sm.get_opcodes():
    if tag=="equal": continue
    print(f"--- {tag} A[{i1}:{i2}] B[{j1}:{j2}]")
    for i in range(i1,i2):
        print(f"   A {A[i][0]:#018x}: {A[i][1]:8s} {A[i][2]}")
    for j in range(j1,j2):
        print(f"   B {B[j][0]:#018x}: {B[j][1]:8s} {B[j][2]}")
