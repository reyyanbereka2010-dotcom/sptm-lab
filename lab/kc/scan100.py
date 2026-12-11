import capstone
B=0xfffffff007004000
data=open('kernel-24A446.decompressed','rb').read()
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
RANGES=[(0xfffffff0099667f0,0xfffffff00999afb0,'IOGPU'),
        (0xfffffff008175300,0xfffffff00822555c,'AGX')]
for lo,hi,nm in RANGES:
    print('===',nm,'insns touching #0x100] ===')
    code=data[lo-B:hi-B]
    for ins in md.disasm(code,lo):
        if '#0x100]' in ins.op_str:
            print('  %#x  %s %s'%(ins.address,ins.mnemonic,ins.op_str))
