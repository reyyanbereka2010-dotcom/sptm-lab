#!/usr/bin/env python3
"""wave2 HID caps probe: disassemble a VA range inside IOHIDFamily on any image.

usage: probe.py <image> <start_va_hex> <n_insns> [kext]
"""
import sys, os
LAB = "/path/to/sptm-lab/lab"
sys.path.insert(0, os.path.join(LAB, "kc"))
sys.path.insert(0, LAB)
import capstone
from kcfileset import load_kernel

def text_of(path, kext="com.apple.iokit.IOHIDFamily"):
    data, ks = load_kernel(path)
    k = ks[kext]
    for seg, sn, addr, sz, fo in k.sections:
        if seg == "__TEXT_EXEC" and sn == "__text":
            return k, addr, data[fo:fo + sz]
    raise SystemExit("no __TEXT_EXEC.__text")

def main():
    path = sys.argv[1]
    va = int(sys.argv[2], 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    kext = sys.argv[4] if len(sys.argv) > 4 else "com.apple.iokit.IOHIDFamily"
    k, base, code = text_of(path, kext)
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    buf = k.read(va, n * 4)
    print(f"# image={os.path.basename(path)} kext={kext} text_va={base:#x}")
    for ins in md.disasm(buf, va):
        print(f"{ins.address:#018x}  {ins.mnemonic:<8} {ins.op_str}")

if __name__ == "__main__":
    main()
