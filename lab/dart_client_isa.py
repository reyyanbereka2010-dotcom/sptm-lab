#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (b): IODARTClient ISA evidence.

DartClientSurface (step 4a) proved the `IODARTClient` string exists; this
script resolves what it IS, [O], from kernelcache bytes only:

  1. IODARTClient::gMetaClass — dump + decode the OSMetaClass struct:
     class_name and super_class pointers resolve (chained-fixup decoded)
     against the symbolicated kernelcache. The super_class pointer
     identifies the parent class (IOUserClient vs IODART vs IOService).
  2. vtable for IODARTClient — decode every function-pointer slot and
     symbolicate; overrides visible as IODARTClient-method symbols.

No claim here is hardware-derived; reachability (entitlements, matching
restrictions) is NOT established by vtable shape alone.

Usage: dart_client_isa.py [kernel.decompressed]
"""
import json
import struct
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from kc_rebase import walk_fixups, decode, find_kc_base  # noqa: E402
from dart_kext_analyze import find_fileset_entries  # noqa: E402

KPATH = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
SYMPATH = KPATH + ".symbols.json"

# From kernel-24A446.decompressed.symbols.json [O]
IODART_CLIENT = {
    "vtable": 0xFFFFFFF007FE23C0,
    "vtable_meta": 0xFFFFFFF007FE29A8,
    "gMetaClass": 0xFFFFFFF00AF492D0,
    "ctor": 0xFFFFFFF0098F8CAC,
}


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


def load_symbols():
    syms = {int(k): v for k, v in json.load(open(SYMPATH)).items()}
    return syms


class Mapper:
    """vmaddr -> fileoff using the top-level segment table."""

    def __init__(self, data):
        self.segs = []
        ncmds = struct.unpack_from("<I", data, 16)[0]
        off = 32
        for _ in range(ncmds):
            cmd, size = struct.unpack_from("<II", data, off)
            if cmd == 0x19:  # LC_SEGMENT_64
                vmaddr = struct.unpack_from("<Q", data, off + 24)[0]
                vmsize = struct.unpack_from("<Q", data, off + 32)[0]
                fileoff = struct.unpack_from("<Q", data, off + 40)[0]
                segname = data[off + 8: off + 24].rstrip(b"\0").decode()
                self.segs.append((vmaddr, vmsize, fileoff, segname))
            off += size

    def off(self, vmaddr):
        for vm, vms, fo, _ in self.segs:
            if vm <= vmaddr < vm + vms:
                return fo + (vmaddr - vm)
        raise KeyError(hex(vmaddr))


def main() -> int:
    data = open(KPATH, "rb").read()
    syms = load_symbols()
    print(f"{KPATH}: {len(syms)} symbols")
    m = Mapper(data)

    locations, n_entries = walk_fixups(data)
    kc_base = find_kc_base(data)
    print(f"fixup chains: {n_entries} entries, KC_BASE={kc_base:#x}\n")

    def resolve(v):
        t, clevel, d, ad, k, _n, a = decode(v)
        return kc_base + t, clevel

    print(f"=== IODARTClient::gMetaClass @ {IODART_CLIENT['gMetaClass']:#x} ===")
    gm_off = m.off(IODART_CLIENT["gMetaClass"])
    for i in range(6):
        fo = gm_off + i * 8
        v = u64(data, fo)
        if fo in locations:
            vm, clevel = resolve(v)
            sym = syms.get(vm, "?")
            name_s = f" {sym}" if sym != "?" else ""
            print(f"  +{i*8:#05x} raw={v:#018x} -> {vm:#x}{name_s}"
                  f" (fixup, level={clevel})")
        else:
            print(f"  +{i*8:#05x} raw={v:#018x} (no fixup)")

    print(f"\n=== vtable for IODARTClient @ {IODART_CLIENT['vtable']:#x} ===")
    print(f"(class vtable spans up to MetaClass vtable @ {IODART_CLIENT['vtable_meta']:#x})")
    vt_off = m.off(IODART_CLIENT["vtable"])
    vt_end = m.off(IODART_CLIENT["vtable_meta"])
    n_slots = (vt_end - vt_off) // 8
    print(f"max slots: {n_slots}\n")
    cur = vt_off
    i = 0
    while cur < vt_end:
        v = u64(data, cur)
        if cur in locations:
            vm, clevel = resolve(v)
            sym = syms.get(vm, "")
            print(f"  [{i:3}] {vm:#018x}  {sym or '(unknown)'}")
            cur += 8
            i += 1
        else:
            _t, _cl, _d, _ad, _k, nxt, _a = decode(v)
            print(f"  [{i:3}] raw={v:#018x} (not in chain, next={nxt})")
            cur += 8
            i += 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
