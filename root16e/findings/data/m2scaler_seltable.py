import sys, struct
sys.path.insert(0,'lab'); sys.path.insert(0,'lab/kc')
import kext_func_diff as KF
import capstone
KC=sys.argv[1]
d=open(KC,'rb').read()
B=0xfffffff007004000
regs=KF._regions(d)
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
MD=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN);MD.detail=True
insns=list(MD.disasm(d[tf0:tf1],tva))
# find getTargetAndMethodForIndex: cmp w2,#0xb then mov w8,#0x30 / umull
tbl=None
for i,ins in enumerate(insns):
    if ins.mnemonic=='cmp' and ins.op_str=='w2, #0xb':
        for k in range(i,i+10):
            if insns[k].mnemonic=='umull':
                # find adrp/add base
                for j in range(k-1,i,-1):
                    if insns[j].mnemonic=='add' and insns[j].op_str.startswith('x9, x9,'):
                        imm=int(insns[j].op_str.split('#')[1],16)
                        for jj in range(j-1,i,-1):
                            if insns[jj].mnemonic=='adrp':
                                base=int(insns[jj].op_str.split('#')[1],16)+imm
                                tbl=base
                        break
                break
        break
if tbl is None:
    print("no table"); sys.exit()
tfo=v2f(tbl)
def dec(fo):
    w=struct.unpack_from('<Q',d,fo)[0]
    return (B+(w&0xffffffff)) if (w>>63) else None
print(f"table {tbl:#x}")
for i in range(12):
    fn=dec(tfo+i*0x30+8)
    q2,q3,q4,q5=struct.unpack_from('<4Q',d,tfo+i*0x30+0x10)
    print(f"sel {i:2d} fn={fn:#x} f=({q2:#x},{q3:#x},{q4:#x},{q5:#x})")
