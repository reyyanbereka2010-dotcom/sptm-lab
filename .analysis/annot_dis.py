import sys,re,subprocess,struct,bisect,capstone
_args=sys.argv[1:]
sys.argv=['x']
ns={}
exec(open('.analysis/trace_sb_sel.py').read().split('# scan branches')[0],ns)
globals().update({k:v for k,v in ns.items() if not k.startswith('__')})
import capstone
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_LITTLE_ENDIAN)
def show(va,limit=0x600,skip_boiler=True):
    print(f'\n===== {va:#x} {symat(va)} =====')
    b=read_va(va,limit)
    if b is None: print('NO READ'); return
    for ins in md.disasm(b,va):
        extra=''
        m=re.search(r'#(0x[0-9a-f]+)',ins.op_str)
        tgt=None
        if ins.mnemonic in ('bl','b') and m:
            tgt=int(m.group(1),16)
            if not (tv<=tgt<tv+ts):
                r=resolve(tgt)
                if r: extra=' ; SEL '+r[0]
                else:
                    s=symat(tgt)
                    if s!='?': extra=' ; '+s
            else:
                s=symat(tgt)
                if s!='?': extra=' ; '+s
        if skip_boiler and (ins.mnemonic in ('pacibsp','autibsp','ret','retab','brk') or (ins.mnemonic=='b' and ins.op_str.startswith('#0x22813'))):
            pass
        print(f'{ins.address:#x}: {ins.mnemonic:8s} {ins.op_str}{extra}')
if __name__=='__main__':
    va=int(_args[0],16); lim=int(_args[1],16) if len(_args)>1 else 0x200
    show(va,lim)
