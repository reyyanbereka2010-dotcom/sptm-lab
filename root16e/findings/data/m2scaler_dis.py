import sys, struct
sys.path.insert(0,'lab'); sys.path.insert(0,'lab/kc')
import kext_func_diff as KF
import capstone
KC=sys.argv[1]; va=int(sys.argv[2],16); n=int(sys.argv[3]) if len(sys.argv)>3 else 120
d=open(KC,'rb').read()
def image_v2f(d):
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
    return v2f
v2f=image_v2f(d)
MD=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN);MD.detail=True
fo=v2f(va)
for ins in MD.disasm(d[fo:fo+n*4],va):
    print(f"0x{ins.address:x}: {ins.mnemonic}\t{ins.op_str}")
