import re,struct,subprocess,bisect,capstone,os,sys
root='.analysis/glyph_24B156/24B156__iPhone14,6'
cache=root+'/dyld_shared_cache_arm64e'
p='.analysis/exclaves_indicator_24B156_sb_objc/SpringBoard'
# parse cache mappings from ipsw dyld info
info=subprocess.check_output(['ipsw','dyld','info',cache],stderr=subprocess.DEVNULL,text=True)
maps=[]; sub=''; lines=info.splitlines()
for i,l in enumerate(lines):
    m=re.match(r'> Cache \((\.[0-9a-z.]+)\)',l)
    if m: sub=m.group(1); continue
    if l.startswith('> Cache UUID'): sub=''; continue
    if l.strip().startswith('__') and '0x' in l and '|' in l:
        parts=[x.strip() for x in l.split('|')]
        if len(parts)>=6:
            seg=parts[0]
            m=re.match(r'(0x[0-9a-f]+)',parts[3]); a=re.match(r'(0x[0-9a-f]+)',parts[4]); f=re.match(r'(0x[0-9a-f]+)',parts[5])
            if m and a and f:
                maps.append((int(a.group(1),16),int(a.group(1),16)+int(m.group(1),16),sub,seg,int(f.group(1),16)))
# stubs mapping may have different spacing, check
print('maps',len(maps),file=sys.stderr)
import os
_fds={}
def read_va(va,n):
    for a,b,sub,seg,fo in maps:
        if a<=va<b:
            fd=_fds.get(sub)
            if fd is None:
                fd=os.open(f'{root}/dyld_shared_cache_arm64e{sub}',os.O_RDONLY); _fds[sub]=fd
            return os.pread(fd,n,fo+va-a)
    return None
def read_str(va,maxn=256):
    out=b''
    while len(out)<maxn:
        b=read_va(va+len(out),max(16,64))
        if not b: break
        z=b.find(b'\0')
        if z>=0: return (out+b[:z]).decode('utf-8','replace')
        out+=b
    return out.decode('utf-8','replace')
def adrp_target(pc,w):
    if (w & 0x9f000000)!=0x90000000: return None
    rd=w&31; immlo=(w>>29)&3; immhi=(w>>5)&0x7ffff
    imm=(immhi<<2)|immlo
    if imm & (1<<20): imm-=1<<21
    return ((pc & ~0xfff) + (imm<<12)) & ((1<<64)-1), rd
def decode_stub(va):
    b=read_va(va,12)
    if not b or len(b)<12: return None
    w0,w1,w2=struct.unpack('<III',b)
    a=adrp_target(va,w0)
    if not a: return None
    page,rd=a
    if rd!=1: return None
    # add x1, x1, #imm12 (64-bit)
    if (w1 & 0xffc00000)!=0x91000000: return None
    rn=w1&31; rd2=(w1>>0)&31; imm12=(w1>>10)&0xfff
    if rn!=1 or rd2!=1: return None
    # b _objc_msgSend
    if (w2>>26)!=0x05: return None
    imm=w2 & 0x3ffffff
    if imm & 0x2000000: imm-=0x4000000
    if (va+8+imm*4)!=0x228000800: return None
    target=page+imm12
    s=read_str(target)
    if s and len(s)<300: return s,target
    return None
# load SpringBoard __text
# parse segments
data=open(p,'rb').read(); segs=[]; ncmds=struct.unpack_from('<I',data,16)[0]; off=32
for _ in range(ncmds):
    cmd,size=struct.unpack_from('<II',data,off)
    if cmd==0x19:
        name=data[off+8:off+24].rstrip(b'\0').decode(); vm,vs,fo,fs=struct.unpack_from('<QQQQ',data,off+24); segs.append((name,vm,vs,fo,fs))
    off+=size
# text section via otool
ot=subprocess.check_output(['otool','-l',p],text=True,errors='replace')
secs=[]; curseg=cur=None
for l in ot.splitlines():
    if 'segname' in l: curseg=l.split()[1]
    elif 'sectname' in l: cur=l.split()[1]
    elif l.strip().startswith('addr '): addr=int(l.split()[1],16)
    elif l.strip().startswith('size '): secs.append((curseg,cur,addr,int(l.split()[1],16)))
tv,ts=[(a,s) for g,n,a,s in secs if n=='__text'][0]
# segment file off for __TEXT
fo=[f for nm,vm,vs,f,fs in segs if vm<=tv<vm+vs][0]
text=data[fo+tv-[vm for nm,vm,vs,f,fs in segs if vm<=tv<vm+vs][0]:][:ts]
# symbols
out=subprocess.check_output(['nm','-arch','arm64e','-m',p],stderr=subprocess.DEVNULL,text=True,errors='replace')
syms=[]
for line in out.splitlines():
    m=re.match(r'^([0-9a-f]{16}) \(__TEXT,__text\) (?:non-external(?: \(was a private external\))? )?(.+)$',line)
    if m: syms.append((int(m.group(1),16),m.group(2)))
syms=sorted(set(syms)); addrs=[a for a,n in syms]
def symat(a):
    i=bisect.bisect_right(addrs,a)-1
    if i>=0:
        sa,sn=syms[i]; return f'{sn}+{a-sa:#x}' if a!=sa else sn
    return '?'
# resolve external stubs cache
stubcache={}
def resolve(t):
    if t in stubcache: return stubcache[t]
    r=None
    if not (0x226a11000<=t<0x227735000):
        r=decode_stub(t)
    stubcache[t]=r; return r
# scan branches in functions
wanted=set(sys.argv[1:])
hits=[]
for o in range(0,len(text),4):
    w=struct.unpack_from('<I',text,o)[0]
    if (w>>26) in (0x05,0x25):
        imm=w & 0x3ffffff
        if imm & 0x2000000: imm-=0x4000000
        pc=tv+o; tgt=pc+imm*4
        if not (0x226a11000<=tgt<0x227735000):
            r=resolve(tgt)
            if r:
                sel,sa=r
                if not wanted or any(x in sel for x in wanted) or any(x in symat(pc) for x in wanted):
                    hits.append((pc,symat(pc),sel,tgt,sa))
for h in hits:
    print(f'{h[0]:#x} {h[1]} -> {h[2]} (stub {h[3]:#x}, str {h[4]:#x})')
