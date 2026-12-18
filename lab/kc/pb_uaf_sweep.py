# pb_uaf_sweep.py — per-kalloc_type-view free discipline for the app-openable kexts.
#
# [INPUT]: the 24A446/iPhone17,5 T8140 fileset, /tmp/zone_map_24A446.json (views),
#          and exact function bounds from funcattr (LC_FUNCTION_STARTS).
# [OUTPUT]: the discipline histogram and the LIVE (free-without-invalidate)
#           candidates; with PB_DUMP, each site's function extent.
# [POS]: the alloc-indexed free-discipline sweep of lab/kc. `func_bounds` now uses
#        the EXACT function starts, not the nearest `pacibsp`: the old scan merged
#        a `bti c`-framed leaf function into its predecessor, so the invalidation
#        and destructor scans could read another function's stores.
import sys,os,json
sys.path.insert(0,os.path.abspath("lab")); sys.path.insert(0,os.path.abspath("lab/kc"))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_OP_REG, CS_OP_MEM, CS_OP_IMM
from kext_callers import kext_regions
from va_disasm import segments
from collections import Counter,defaultdict
import funcattr
P="lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5"
data=open(P,"rb").read(); BASE=0xfffffff007004000
regs=kext_regions(data); segs=segments(P)
MD=Cs(CS_ARCH_ARM64,CS_MODE_ARM); MD.detail=True
_FA=funcattr.FuncAttr(data=data)
text=[(f0,f1,va,kn) for f0,f1,va,kn,sn in regs if sn=="__text"]
secins=[]
for idx,(f0,f1,va,kn) in enumerate(text):
    secins.append(list(MD.disasm(data[f0:f1],va)))
# index adrp+add -> target
tgt2site=defaultdict(list)
for idx,ins in enumerate(secins):
    for i,x in enumerate(ins):
        if x.mnemonic!="adrp": continue
        if not x.operands or x.operands[0].type!=CS_OP_REG: continue
        reg=x.reg_name(x.operands[0].reg)
        if len(x.operands)<2: continue
        pg=x.operands[1].imm & 0xffffffffffffffff
        for j in (1,2,3):
            if i+j>=len(ins): break
            nx=ins[i+j]
            if nx.mnemonic=="add" and nx.operands and nx.operands[0].type==CS_OP_REG and nx.reg_name(nx.operands[0].reg)==reg and len(nx.operands)==3 and nx.operands[2].type==CS_OP_IMM:
                tgt2site[((pg+nx.operands[2].imm)&0xffffffffffffffff)].append((x.address,idx,i)); break
            if nx.mnemonic in ("ldr","str","ldrb","strb"): break
DEF0={"mov","movz","movk","movn","adr","adrp","ldr","ldur","ldrb","ldrh","ldrsb","ldrsw",
      "add","adds","sub","subs","and","ands","orr","eor","lsl","lsr","asr","ubfiz","sbfiz",
      "ubfx","sbfx","csel","csinc","cset","csinv","csneg","mvn","neg","rev","rbit","clz",
      "madd","msub","mul","smull","umull","sxtb","sxth","sxtw","uxtb","uxth","extr","bfi","bfxil","bic","orn"}
def dst_regs(ins):
    if ins.mnemonic in ("stp","stur","str","strb","strh","stnp","st1","st2","st3","st4"): return []
    if ins.mnemonic in ("ldp","ldnp"):
        return [ins.reg_name(ins.operands[j].reg) for j in range(2) if j<len(ins.operands) and ins.operands[j].type==CS_OP_REG]
    if ins.mnemonic in DEF0 and ins.operands and ins.operands[0].type==CS_OP_REG:
        return [ins.reg_name(ins.operands[0].reg)]
    return []
def writer_of(ins,i,find,grp):
    for k in range(i,max(-1,i-9),-1):
        for dr in dst_regs(ins[k]):
            if find(dr)==grp: return (ins[k],k)
    return (None,None)
def func_bounds(ins,i):
    """(start_index,end_index) in `ins` of the function containing ins[i].

    Bounds are the EXACT LC_FUNCTION_STARTS entries (funcattr.py), mapped to
    indices in `ins`, a section disassembly with contiguous 4-byte addresses. The
    old scan walked back to the nearest `pacibsp` and forward to the next
    ret/br/brk: it merged a `bti c`-framed leaf function into its predecessor, so
    the invalidation/destructor scans could read another function's stores. The
    `pacibsp` scan is kept only when the decoder cannot place the VA.
    """
    entry,end,_k=_FA.fn_bounds(ins[i].address)
    if entry is not None:
        base=ins[0].address
        s=max(0,min((entry-base)//4,len(ins)-1))
        if end is None: return s,len(ins)-1
        e=max(s,min((end-base)//4-1,len(ins)-1))
        return s,e
    s=i
    while s>0:
        if ins[s].mnemonic=="pacibsp": break
        s-=1
    e=i
    while e<len(ins)-1 and ins[e].mnemonic not in ("retab","ret","br","brk"): e+=1
    return s,e
def build_aliases(ins,s,e):
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x: parent[x]=parent[parent[x]]; x=parent[x]
        return x
    def union(a,b):
        ra,rb=find(a),find(b)
        if ra!=rb: parent[ra]=rb
    for k in range(s,e+1):
        x=ins[k]
        if x.mnemonic in ("mov","orr") and len(x.operands)==2:
            d,src=x.operands
            if d.type==CS_OP_REG and src.type==CS_OP_REG:
                dn=x.reg_name(d.reg); sn=x.reg_name(src.reg)
                if dn!="sp" and sn!="sp": union(dn,sn)
    return find
def src_field(ins,i,find,grp):
    """Return (base_grp, disp) if grp's reaching def is a plain load from [base,#disp],
       following up to 3 mov hops. Else None."""
    idx= i
    for _ in range(4):
        w,wi=writer_of(ins,idx,find,grp)
        if w is None: return None
        if w.mnemonic in ("ldr","ldur") and len(w.operands)==2 and w.operands[1].type==CS_OP_MEM:
            m=w.operands[1]; return (find(w.reg_name(m.mem.base)), m.mem.disp)
        if w.mnemonic in ("ldp","ldnp") and len(w.operands)==3 and w.operands[2].type==CS_OP_MEM:
            m=w.operands[2]; return (find(w.reg_name(m.mem.base)), m.mem.disp)
        if w.mnemonic=="mov" and len(w.operands)==2 and w.operands[1].type==CS_OP_REG:
            grp=find(w.reg_name(w.operands[1].reg)); idx=wi-1; continue
        return None
    return None
CALLM={"bl","braa","blraa","blr"}
def analyze(ins,i):
    s,e=func_bounds(ins,i)
    find=build_aliases(ins,s,e)
    call=None; callidx=None
    for k in range(i,min(i+6,len(ins))):
        if ins[k].mnemonic in CALLM: call=ins[k]; callidx=k; break
    if call is None: return None
    call_tgt = call.op_str.lstrip("#").strip() if call.mnemonic in ("bl",) else None
    src=None; via=None
    for regn in ("x1","x0","x2"):
        f=src_field(ins,callidx-1,find,find(regn))
        if f: src=f; via=regn; break
    if src is None: return ("NO_PTR_SRC",None,None,None)
    basegrp,off=src
    invalidated=any(
        any(o.type==CS_OP_MEM and find(ins[k].reg_name(o.mem.base))==basegrp and off-8<=o.mem.disp<=off
            for o in ins[k].operands)
        for k in range(s,e+1) if ins[k].mnemonic.startswith("st"))
    if invalidated: return ("INVALIDATED",src,call.mnemonic,(s,e))
    # destructor prologue: a pacda-signed pointer is stored at [this] (disp 0) near entry
    reg_pacda=set(); is_dtor=False
    top=ins[s:min(e+1,s+16)]
    for x in top:
        if x.mnemonic in ("pacda","pacdb") and x.operands and x.operands[0].type==CS_OP_REG:
            reg_pacda.add(x.reg_name(x.operands[0].reg))
    for x in top:
        if x.mnemonic in ("str","stp") and len(x.operands)>=2 and x.operands[1].type==CS_OP_MEM and x.operands[1].mem.disp==0:
            if any(o.type==CS_OP_REG and x.reg_name(o.reg) in reg_pacda for o in x.operands[:2]):
                is_dtor=True; break
    if is_dtor: return ("DESTRUCTOR_PROLOGUE",src,call.mnemonic,(s,e))
    base_freed=False
    for k in range(s,e+1):
        if ins[k].mnemonic not in CALLM or k==callidx: continue
        if call_tgt is not None and ins[k].mnemonic=="bl" and ins[k].op_str.lstrip("#").strip()!=call_tgt: continue
        for regn in ("x1","x0"):
            fld=src_field(ins,k-1,find,find(regn))
            w,wi=writer_of(ins,k-1,find,find(regn))
            if w is not None and w.mnemonic=="mov" and w.operands[1].type==CS_OP_REG and find(w.reg_name(w.operands[1].reg))==basegrp:
                base_freed=True; break
            if fld is not None and fld[0]==basegrp and fld[1]<=off:
                base_freed=True; break
        if base_freed: break
    if base_freed: return ("BASE_FREED(destructor)",src,call.mnemonic,(s,e))
    has_pacda=any(x.mnemonic in ("pacda","pacdb") for x in ins[s:e+1])
    vt=False
    if has_pacda:
        for k in range(s,e+1):
            x=ins[k]
            if x.mnemonic in ("str","stp") and x.operands and len(x.operands)==2 and x.operands[1].type==CS_OP_MEM:
                if find(x.reg_name(x.operands[1].mem.base))==basegrp and x.operands[1].mem.disp==0: vt=True; break
    if vt: return ("DESTRUCTOR_VTABLE",src,call.mnemonic,(s,e))
    return ("LIVE",src,call.mnemonic,(s,e))
views=json.load(open("/tmp/zone_map_24A446.json"))
def short(k): return k.replace("com.apple.","").replace("driver.","").replace("iokit.","")
KEYS={"AppleH16ANEInterface","AGXG17P","AppleM2ScalerCSCDriver","AppleJPEGDriver","AppleSEPKeyStore",
      "IOSurface","IOHIDFamily","AppleSPU","AppleMobileDispH17P-DCP",
      "AppleH16CameraInterface","IOGPUFamily","AppleLockdownMode","IOSkywalkFamily"}
OPEN=set(KEYS) if len(sys.argv)>1 else KEYS
if len(sys.argv)>1 and sys.argv[1]=="all":
    pb=[e for e in views if not (e["flags"]&8) and e["size"]>0]
else:
    pb=[e for e in views if not (e["flags"]&8) and short(e["kext"]) in KEYS and e["size"]>0]
kh=Counter(); cand=[]; nref=0; nsite=0
for e in pb:
    r=tgt2site.get(e["va"],[])
    if not r: nref+=1; continue
    for site,idx,i in r:
        res=analyze(secins[idx],i)
        if res is None: continue
        nsite+=1; disp,src,mn,bnd=res; kh[disp]+=1
        if os.environ.get("PB_DUMP"):
            fs,fe=func_bounds(secins[idx],i)
            print("PBANAL %s %d %d"%(short(e["kext"]),secins[idx][fs].address,secins[idx][fe].address))
        if disp=="LIVE":
            cand.append((short(e["kext"]),e["sig"].replace("site.",""),e["size"],site,src,mn,bnd))
print("views (size>0):",len(pb),"| no-ref:",nref)
print("classified sites:",nsite,"| discipline:",dict(kh))
print("LIVE candidates:",len(cand))
by=Counter(c[0] for c in cand)
print("LIVE by kext (★ = app-openable service kext):")
for k,n in sorted(by.items(), key=lambda kv:(-kv[1],kv[0])):
    print("   %s %-30s %d"%(("★" if k in OPEN else " "),k,n))
for c in cand:
    print("   %s %-24s %-40s size=0x%-6x site=0x%x src=%s via=%s func=%d-%d"%(("★" if c[0] in OPEN else " "),c[0],c[1],c[2],c[3],c[4],c[5],c[6][0],c[6][1]))
