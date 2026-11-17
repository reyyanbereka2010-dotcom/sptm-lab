#!/usr/bin/env python3
"""WS-B: memory-mapping inventory across app-openable IOKit user clients (24A446).

Read-only static analysis of the 24A446 kernelcache.  Produces the evidence
tables behind ``results/wsB_memmap_inventory.md``:

  A. clientMemoryForType sweep -- IOUserClient vtable slot 178 (+0x590) overrides,
     restricted to classes living in kexts that serve an app-openable IOService.
     Classifies each override handler as a real body or an Unsupported/Error stub.
  B. IOSurfaceRootUserClient dispatch table A (60 selectors, VA 0x8077620) with the
     mapping-related handlers and the internal functions they reach.
  C. IOMobileFramebufferUserClient dispatch table (101 selectors, VA 0x8032560),
     cross-referenced with the live-selector sweep results.
  D. The generic IOConnectMapMemory / IOConnectMapMemory64 kernel path
     (`_Xio_connect_map_memory` -> `createMappingInTask`): what uid 501 controls.

Usage:
  /usr/bin/python3 lab/kc/wsB_memmap_inventory.py [--json OUT]
"""
from __future__ import annotations

__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402

import argparse
import bisect
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import capstone  # noqa: E402
from uc_paths import Image  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
KC = os.path.join(ROOT, "lab/kc/kernel-24A446.decompressed")
BASE = 0xFFFF_FFF0_0700_4000

# Kexts that serve an IOService reachable by a sandboxed app (uid 501) per
# lab/kc/openable_audit.py + results/iokit_surface_map_2026-10-28.txt.
APP_OPENABLE_KEXTS = (
    "com.apple.iokit.IOSurface",
    "com.apple.driver.AppleJPEGDriver",
    "com.apple.iokit.IOMobileGraphicsFamily",
    "com.apple.iokit.IOMobileGraphicsFamily-DCP",
    "com.apple.driver.AppleCLCD2",
    "com.apple.AGXAccelerator",
    "com.apple.driver.AppleGPU",
    "com.apple.driver.AppleH11ANEInterface",
    "com.apple.driver.AppleM2ScalerCSCDriver",
    "com.apple.driver.AppleSEPKeyStore",
    "com.apple.driver.AppleMesaShim",
)
APP_OPENABLE_PREFIXES = (
    "IOSurface", "JPEG", "Graphics", "CLCD", "AGX", "AppleGPU", "ANE", "H11",
    "Scaler", "KeyStore", "SEPKeyStore", "Mesa", "Accelerator", "IOGPU",
)

# IOSurfaceRootUserClient table A: handler VA -> human op, from
# results/iosurface_table_a_24A446.json + the IOSurface call-graph string xrefs.
IOSURF_OPS = {
    0: "create_surface (s_create_surface)",
    2: "increment/decrement (handle refcount path)",
    4: "set_surface_handle",
    6: "create_surface_fast_path",
    7: "create_surface_client_mem",
    14: "increment_use_count",
    15: "decrement_use_count",
    29: "rewired",
    34: "set_surface_handle",
    36: "map_client_shared (shared RO/RW)",
    38: "map_client_shared (shared RO/RW)",
    47: "ensure_memory_pool_memory",
    48: "flush_memory_pool",
    49: "gather_memory_pool_data",
    57: "append_transaction",
}


def slots(img: Image, va: int, n: int = 260):
    fo = img.fo_of_va(va)
    if fo is None:
        return None
    n = min(n, (len(img.data) - fo) // 8)
    return [BASE + (struct.unpack_from("<Q", img.data, fo + i * 8)[0] & 0xFFFFFFFF) for i in range(n)]


def region(img: Image, va: int) -> str:
    try:
        return img.region_of_va(va)[0] or "??"
    except Exception:
        return "??"


def make_md():
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    return md


def classify_handler(img: Image, md, va: int, span: int = 12) -> str:
    """Return 'stub:<ret>' when the handler is a pure kIOReturn* stub, else 'body'.

    A stub is a straight-line sequence ending in ``ret`` with no conditional
    branches — ``bti c ; mov w0,#imm ; movk w0,#0xe000,lsl#16 ; ret``.
    If any conditional branch (cbz/cbnz/tbz/tbnz/b.cond) precedes the first
    ``ret``, the ``ret`` may be an early-return guard and the function has a
    real body.
    """
    fo = img.fo_of_va(va)
    if fo is None:
        return "unknown"
    insns = list(disasm_all(md, img.data[fo:fo + 4 * span], va))
    if len(insns) < 3:
        return "unknown"
    COND_BRANCH = {"cbz", "cbnz", "tbz", "tbnz"}
    for i, ins in enumerate(insns):
        if ins.mnemonic == "ret" and i <= 6:
            has_cond = any(
                insns[j].mnemonic in COND_BRANCH or insns[j].mnemonic.startswith("b.")
                for j in range(i))
            if has_cond:
                return "body"
            imm_hi = None
            for j in range(1, i):
                if insns[j].mnemonic == "movk":
                    try:
                        imm_hi = insns[j].operands[1].imm
                    except Exception:
                        pass
            first_mov = None
            for j in range(1, i):
                if insns[j].mnemonic == "mov" and insns[j].operands and insns[j].operands[0].reg == capstone.arm64.ARM64_REG_W0:
                    try:
                        first_mov = insns[j].operands[1].imm
                    except Exception:
                        pass
            if first_mov is not None and imm_hi == 0xE000:
                return f"stub:kIOReturn(0x{0xE0000000 | first_mov:x})"
            return f"stub:ret@{i}"
    return "body"


def part_a_client_memory(img, md):
    base = slots(img, img.find("vtable for IOUserClient"))
    b178 = base[178]
    rows = []
    for a, n in img.syms:
        if not n.startswith("vtable for ") or "MetaClass" in n:
            continue
        cls = n[len("vtable for "):]
        if "Client" not in cls:
            continue
        sl = slots(img, a)
        if not sl or len(sl) <= 178:
            continue
        if sl[178] == b178:
            continue
        kn = region(img, sl[178])
        if not any(p in kn for p in APP_OPENABLE_PREFIXES):
            continue
        rows.append({
            "class": cls,
            "vtable": a,
            "handler": sl[178],
            "kext": kn,
            "kind": classify_handler(img, md, sl[178]),
        })
    return {"base_slot178": b178, "overrides": sorted(rows, key=lambda r: r["class"])}


def part_b_iosurface(img):
    TABLE_VA = 0xFFFF_FFF0_0807_7620
    fo = TABLE_VA - BASE
    rows = []
    for sel in range(60):
        o = fo + sel * 0x28
        w = struct.unpack_from("<Q", img.data, o)[0]
        fn = (w & 0xFFFFFFFF) + BASE
        si, st, so, sto = struct.unpack_from("<IIII", img.data, o + 8)
        rows.append({
            "sel": sel,
            "fn": fn,
            "si": si,
            "st": -1 if st == 0xFFFFFFFF else st,
            "so": so,
            "sto": -1 if sto == 0xFFFFFFFF else sto,
            "op": IOSURF_OPS.get(sel, ""),
        })
    return {"va": TABLE_VA, "stride": 0x28, "n": 60, "entries": rows}


def part_c_imf(img):
    TABLE = 0xFFFF_FFF0_0803_2560
    fo = TABLE - BASE
    rows = []
    for sel in range(101):
        o = fo + sel * 0x28
        fn = BASE + (struct.unpack_from("<I", img.data, o)[0] & 0xFFFFFFFF)
        if fn == BASE:
            continue
        si, st, so, sto = struct.unpack_from("<IIII", img.data, o + 8)
        rows.append({"sel": sel, "fn": fn, "si": si, "st": st, "so": so, "sto": sto})
    live = {}
    sweep = os.path.join(ROOT, "results/imf_selsweep_2026-11-06.txt")
    if os.path.exists(sweep):
        import re
        cur = None
        for line in open(sweep, errors="ignore"):
            m = re.match(r"\s+sel (\d+)", line)
            if m:
                cur = int(m.group(1))
                continue
            m = re.match(r"\s+\*?\s*si=.*->\s*(0x[0-9a-f]+)", line)
            if m and cur is not None:
                live.setdefault(cur, m.group(1))
    return {"va": TABLE, "entries": rows, "live": live}


PART_D = [
    ("_Xio_connect_map_memory", 0xFFFF_FFF0_0A37_5DC8,
     "MIG syscall entry; validates is_64/msgid, resolves task+client, tail-calls helper 0xa9cda88."),
    ("_Xio_connect_map_memory_into_task", 0xFFFF_FFF0_0A37_25A0,
     "variant that maps into a caller-named task (IOConnectMapMemoryIntoTask)."),
    ("map helper", 0xFFFF_FFF0_0A9C_DA88,
     "calls clientMemoryForType(self,type,&options,&memory) via vtable+0x590; rejects descriptor if "
     "flag bit0 @[desc+0x36] set; merges user options low 12 bits with `bfxil w3,w26,#0,#0xc`; "
     "createMappingInTask(task,*addr,options,offset=0,length=0)."),
    ("createMappingInTask", 0xFFFF_FFF0_0A99_0A70,
     "IOMemoryDescriptor::createMappingInTask(inferred); off/len fixed to 0 => whole descriptor."),
]


def part_d(img, md):
    out = []
    for name, va, note in PART_D:
        fo = img.fo_of_va(va)
        first = []
        if fo is not None:
            for i in list(disasm_all(md, img.data[fo:fo + 4 * 8], va))[:6]:
                first.append(f"{i.mnemonic} {i.op_str}".strip())
        out.append({"name": name, "va": va, "note": note, "head": first})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    img = Image(KC)
    md = make_md()

    a = part_a_client_memory(img, md)
    b = part_b_iosurface(img)
    c = part_c_imf(img)
    d = part_d(img, md)
    result = {"kernel": KC, "part_a_client_memory": a, "part_b_iosurface_table_a": b,
              "part_c_imf_table": c, "part_d_map_memory_path": d}

    print("== A: clientMemoryForType (slot 178) overrides in app-openable kexts ==")
    print(f"   base IOUserClient slot178 = {a['base_slot178']:#x} (kIOReturnUnsupported stub)")
    for r in a["overrides"]:
        print(f"   {r['class']:42s} {r['handler']:#018x}  {r['kind']:24s} [{r['kext']}]")
    print()
    print("== B: IOSurfaceRoot table A mapping-related selectors ==")
    for r in b["entries"]:
        if r["op"]:
            print(f"   sel {r['sel']:2d} fn={r['fn']:#018x} si={r['si']} st={r['st']} "
                  f"so={r['so']} sto={r['sto']}  {r['op']}")
    print()
    print(f"== C: IMF table non-null selectors = {len(c['entries'])}; live from sweep = {len(c['live'])} ==")
    print()
    print("== D: generic map path ==")
    for r in d:
        print(f"   {r['name']:34s} {r['va']:#018x}  {' | '.join(r['head'])}")

    if args.json:
        with open(args.json, "w") as f:
            json.dump(result, f, indent=2)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
