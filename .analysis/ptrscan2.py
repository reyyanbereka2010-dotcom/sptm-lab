import struct
bases={"A":0xfffffff007435750,"B":0xfffffff007438e80}
paths={"A":"lab/kc/kernel-24A446.decompressed","B":"lab/kc/kernel-24B119.decompressed"}
# funcs to locate as fixup offsets
funcs_A=[0xfffffff0088c81c8,0xfffffff0088c7400,0xfffffff0088c7940,0xfffffff0088ca5ec,
         0xfffffff0088c8ad0,0xfffffff0088caf68,0xfffffff0088caa0c,0xfffffff0088cdff8]
funcs_B=[0xfffffff0088f5588,0xfffffff0088f47c0,0xfffffff0088f5588,0xfffffff0088fb460]
for build in ("A","B"):
    data=open(paths[build],"rb").read()
    base=bases[build]
    funcs=funcs_A if build=="A" else funcs_B
    for t in funcs:
        off=(t-base) % (1<<64)
        for width,val in [("u32",off%(1<<32)),("u64",off)]:
            b=struct.pack("<I" if width=="u32" else "<Q", val)
            i=0; hits=[]
            while True:
                j=data.find(b,i)
                if j<0: break
                hits.append(j); i=j+1
            if hits:
                print(build, hex(t), width, "off",hex(off),"hits:", [hex(h) for h in hits][:8])
