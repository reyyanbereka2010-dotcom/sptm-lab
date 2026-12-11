import sys, struct, re, difflib
sys.path.insert(0,'lab'); sys.path.insert(0,'lab/kc')
import kext_func_diff as KF
import capstone
MD=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN);MD.detail=True

def load(path):
    d=open(path,'rb').read(); regs=KF._regions(d)
    kn='com.apple.driver.AppleM2ScalerCSCDriver'
    txt=[r for r in regs if r[3]==kn and r[4]=='__text'][0]
    tva,tf0,tf1=txt[2],txt[0],txt[1]
    ncmds=struct.unpack_from('<I',d,16)[0]; off=32; segs=[]
    for _ in range(ncmds):
        cmd,size=struct.unpack_from('<II',d,off)
        if cmd==0x19:
            v,vs,fo,fs=struct.unpack_from('<QQQQ',d,off+24); segs.append((v,vs,fo,fs))
        off+=size
    def v2f(va):
        for v0,vs,fo,fs in segs:
            if fs>0 and v0<=va<v0+fs: return fo+(va-v0)
        return None
    insns=list(MD.disasm(d[tf0:tf1],tva)); tbl=None
    for i,ins in enumerate(insns):
        if ins.mnemonic=='cmp' and ins.op_str=='w2, #0xb':
            for k in range(i,i+10):
                if insns[k].mnemonic=='umull':
                    for j in range(k-1,i,-1):
                        if insns[j].mnemonic=='add' and insns[j].op_str.startswith('x9, x9,'):
                            imm=int(insns[j].op_str.split('#')[1],16)
                            for jj in range(j-1,i,-1):
                                if insns[jj].mnemonic=='adrp':
                                    tbl=int(insns[jj].op_str.split('#')[1],16)+imm
                            break
                    break
            break
    tfo=v2f(tbl); B=0xfffffff007004000
    dec=lambda fo:(B+(struct.unpack_from('<Q',d,fo)[0]&0xffffffff))
    sels=[dec(tfo+i*0x30+8) for i in range(12)]
    # function starts to bound bodies
    fs_va=set()
    for r in regs:
        if r[3]==kn and r[4] in ('__text',):
            pass
    def body(va):
        fo=v2f(va)
        out=[]
        for x in MD.disasm(d[fo:fo+0x600],va):
            out.append(f"{x.mnemonic}\t{x.op_str}")
            if x.mnemonic in ('ret','retab'): break
        return out
    return sels, body

def run(A,B):
    sa,ba=load(A); sb,bb=load(B)
    for i in range(12):
        la=ba(sa[i]); lb=bb(sb[i])
        same = la==lb
        print(f"sel {i:2d} {'SAME' if same else 'DIFF'} [{len(la)} vs {len(lb)}]  A={sa[i]:#x} B={sb[i]:#x}")
        if not same:
            for op,a1,a2,b1,b2 in difflib.SequenceMatcher(a=la,b=lb,autojunk=False).get_opcodes():
                if op=='equal': continue
                print("    A:",la[a1:a2])
                print("    B:",lb[b1:b2])
A,B=sys.argv[1],sys.argv[2]
run(A,B)
