import struct
targets=[0x088c81c8,0x088f5588,0x088ca5ec,0x088c7940,0x088c7946]
for name,path in [("A","lab/kc/kernel-24A446.decompressed"),("B","lab/kc/kernel-24B119.decompressed")]:
    data=open(path,"rb").read()
    for t in targets:
        b=struct.pack("<I", t % 0x100000000)
        i=0; hits=[]
        while True:
            j=data.find(b,i)
            if j<0: break
            hits.append(j); i=j+1
        print(name, hex(t), "4-byte hits:", [hex(h) for h in hits][:20], "count", len(hits))
