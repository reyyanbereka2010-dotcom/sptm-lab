import struct, json, sys
B=0xfffffff007004000
data=open('kernel-24A446.decompressed','rb').read()
SYM={int(k):v for k,v in json.load(open('kernel-24A446.decompressed.symbols.json')).items()}
def q(va):
    o=va-B
    if o<0 or o+8>len(data): return None
    return struct.unpack_from('<Q',data,o)[0]
def sym(va):
    if va in SYM: return SYM[va]
    return ''
def dump(base, n):
    print('=== vtable',hex(base),'->',sym(base),'===')
    for i in range(n):
        w=q(base+i*8)
        if w is None: print(' [%2d] OOB'%i); break
        if w>>63:
            t=B+(w&0xffffffff)
            print(' [%2d] off=%#5x %#018x div=%#06x key=%d %s'%(i,i*8,t,(w>>32)&0xffff,(w>>49)&3,sym(t)))
        else:
            print(' [%2d] off=%#5x %#018x (raw) %s'%(i,i*8,w,sym(w)))
if __name__=='__main__':
    base=int(sys.argv[1],16); n=int(sys.argv[2]) if len(sys.argv)>2 else 40
    dump(base,n)
