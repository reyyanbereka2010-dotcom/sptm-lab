import capstone
B=0xfffffff007004000
data=open('kernel-24A446.decompressed','rb').read()
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
lo,hi=0xfffffff008175300,0xfffffff00822555c
print('=== AGX insns touching #0x100] ===')
for ins in md.disasm(data[lo-B:hi-B],lo):
    if '#0x100]' in ins.op_str:
        print('  %#x  %s %s'%(ins.address,ins.mnemonic,ins.op_str))
