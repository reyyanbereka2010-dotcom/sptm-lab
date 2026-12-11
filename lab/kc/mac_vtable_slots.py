#!/usr/bin/env python3
"""Find vtable slot offsets for target method VAs in the macOS KDK twin."""
import struct
import sys

sys.path.insert(0, "/path/to/sptm-lab/lab/kc")
from vtable_pair import segs, va_of  # noqa: E402

MAC = "/path/to/sptm-resources/lab/tmp_work/kdk_270/full/KDK.pkg/Payload/System/Library/Kernels/kernel.release.t8122"
TARGETS = {
    0xfffffe0007b952a4: "readBytes",
    0xfffffe0007b94ffc: "map(options)",
    0xfffffe0007b944f0: "createMappingInTask",
    0xfffffe0007b9e654: "withAddressRange",
    0xfffffe0007b95070: "writeBytes",
    0xfffffe0007b9a03c: "IOGMD::getPhysicalSegment",
    0xfffffe0007b99f14: "IOGMD::getPreparationID",
    0xfffffe0007b9a320: "IOGMD::dmaCommandOperation",
    0xfffffe0007b9b440: "IOGMD::initWithOptions",
    0xfffffe0007b9c0b4: "IOGMD::serialize",
    0xfffffe0007b9bd64: "IOGMD::free",
    0xfffffe0007b9ca10: "IOGMD::~IOGMD D1",
}


def main():
    d = open(MAC, "rb").read()
    segs_ = segs(d)
    base = min(s[1] for s in segs_)
    for vt_name, vt_va in [("IOMemoryDescriptor", 0xFFFFFE000723F640),
                           ("IOGeneralMemoryDescriptor", 0xFFFFFE000723FC70),
                           ("IOMemoryMap", 0xFFFFFE000723E6C8)]:
        fo = va_of(segs_, vt_va)
        print("##", vt_name, hex(vt_va))
        for i in range(150):
            w = struct.unpack_from("<Q", d, fo + 8 * i)[0]
            t = base + (w % 0x100000000)
            if t in TARGETS:
                print(f"  slot {i} (offset {i * 8:#x}) -> {t:#x} {TARGETS[t]}")


if __name__ == "__main__":
    main()
