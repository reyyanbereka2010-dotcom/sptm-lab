#!/usr/bin/env python3
"""Locate protocol option (ctloutput/getopt) handlers without symbols.

Known from the verified SYS_setsockopt wrapper (0xfffffff00a7d2f04), the stack
`sockopt` struct it builds has:

    +0x00 u32 op                  (1 = set, 0 = get)
    +0x04 (pad)
    +0x08 u32 level               (SOL_SOCKET / IPPROTO_*)
    +0x10 u32 optname
    +0x18 u64 value pointer
    +0x20 u64 value size          <-- the length that matters

so a protocol handler reads [sopt+0x08], [+0x10], [+0x18] and [+0x20]. This scan
flags functions that read at least three of those distinct displacements from a
common base register, then reports them so each can be audited for a missing
bound on the size before a copy.

Why this matters: the socket option path is reachable from any sandboxed app and
reachable *without* any entitlement, and it is exactly the surface our
diff-based sweeps could not see (a bug present in both builds leaves no delta).
"""
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "lab")
from lab.kext_callers import kext_regions
from lab.kc.funcstarts import decode as funcstarts_decode
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM

KC = "lab/kc/kernel-24A446.decompressed"
d = open(KC, "rb").read()
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True

WANT = {0x08: "level", 0x10: "optname", 0x18: "value", 0x20: "size"}
TEXT_SECS = ("__text", "__TEXT_EXEC")

print("scanning for sockopt-consuming handlers ...\n")
hits = []
for fo0, fo1, va, name, sec in kext_regions(d):
    if sec not in TEXT_SECS or fo1 - fo0 < 0x200:
        continue
    insns = list(md.disasm(d[fo0:fo1], va, count=0))
    if not insns:
        continue
    # true function boundaries
    try:
        _n, _tb, starts = funcstarts_decode(d, name)
    except SystemExit:
        starts = []
    if not starts:
        continue
    addrs = {x.address: i for i, x in enumerate(insns)}
    idxs = sorted(addrs[a] for a in starts if a in addrs)
    if not idxs:
        continue
    bounds = [0] + idxs + [len(insns)]
    for a, b in zip(bounds, bounds[1:]):
        chunk = insns[a:b]
        if not chunk:
            continue
        # per-base-register set of displacements read
        seen = {}
        for ins in chunk:
            for op in ins.operands:
                if op.type == ARM64_OP_MEM and op.mem.base and op.mem.disp in WANT:
                    base = md.reg_name(op.mem.base) or ""
                    # normalise base to the 64-bit name
                    if base.startswith("w") and base[1:].isdigit():
                        base = "x" + base[1:]
                    seen.setdefault(base, set()).add(op.mem.disp)
        for base, disps in seen.items():
            if len(disps) >= 3:
                hits.append((chunk[0].address, name, base, sorted(hex(x) for x in disps)))

print(f"candidate handlers: {len(hits)}\n")
for fn, name, base, disps in hits:
    print(f"  {fn:#x}  [{name}]  base={base}  reads={disps}")
