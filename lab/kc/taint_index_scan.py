#!/usr/bin/env python3
"""Taint-guided shape scan: is the index of an indexed access derived from a
function ARGUMENT (i.e. externally supplied), rather than a locally built table?

The first corpus scan could only see shape, so it flagged self-generated
permutation tables (AppleM2ScalerCSC) and compiler switch dispatch
(AppleFSCompressionTypeZlib) as loudly as the real APFS bug. This version adds
a small intra-procedural taint pass:

    at function entry      x0..x7 are TAINTED (externally supplied)
    load  from tainted     -> destination tainted
    arithmetic of tainted  -> destination tainted
    store/load INDEXED by tainted -> FLAG
    compare / mask on tainted reg  -> untaint it (a real bounds check)
    call (bl)              -> clobber x0..x18 (conservative)

This is an approximation, not a proof: it is meant to rank candidates, and
every flag still has to be read by eye and have its callers resolved.

capstone 5.x traps honoured here:
  * regs_access() == (READ, WRITTEN) -- never take element 0 as written
  * wN and xN are distinct ids -> normalize
  * a zero/bit test is NOT a bounds check
"""
import json, sys, time
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG, ARM64_OP_IMM

sys.path.insert(0, ".")
sys.path.insert(0, "lab")
from lab.kext_callers import kext_regions  # noqa: E402
from lab.kc.funcstarts import decode as funcstarts_decode  # noqa: E402

_starts_cache = {}


def starts_for(name):
    """Exact function starts from LC_FUNCTION_STARTS.

    Splitting on `bti c` is WRONG: bti marks indirect-branch targets (including
    case labels inside switches), so it cuts functions into fragments and resets
    the taint state mid-function. Use the real boundaries when available.
    """
    if name not in _starts_cache:
        try:
            _n, _tb, st = funcstarts_decode(d, name)
            _starts_cache[name] = set(st)
        except SystemExit:
            _starts_cache[name] = set()
    return _starts_cache[name]


KC = "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
OUT = "results/taint_index_scan_2026-11-27.jsonl"
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
md.detail = True
d = open(KC, "rb").read()

ARG_REGS = {f"x{i}" for i in range(8)}
SCRATCH = {f"x{i}" for i in range(19, 31)}
UNTAINT_MNEM = ("cmp", "cmn", "subs", "ands", "and", "tst", "bic", "ubfx", "ubfm")
CALL_CLOBBER = {f"x{i}" for i in range(0, 19)}


def norm(r):
    n = md.reg_name(r) or ""
    if n.startswith("w") and n[1:].isdigit():
        return "x" + n[1:]
    return n


def regs(ins, idx):
    got = ins.regs_access()
    return {norm(r) for r in got[idx]} if got else set()


regions = [(fo0, fo1, va, name, sec) for fo0, fo1, va, name, sec in kext_regions(d)
           if sec in ("__text", "__TEXT_EXEC") and fo1 - fo0 > 0x800]
print(f"regions: {len(regions)}", flush=True)
out = open(OUT, "a")
hits = 0
t0 = time.time()

# rebuilt from results/byteidx_corpus_scan_2026-11-27.jsonl:
#   com.apple.filesystems.apfs 0xfffffff009ff314c / 0xfffffff009ff3164
MUST_FIND = 0xFFFFFFF009FF3164
found_must = False

for fo0, fo1, va, name, sec in regions:
    insns = list(md.disasm(d[fo0:fo1], va, count=0))
    if not insns:
        continue
    addrs = {x.address: i for i, x in enumerate(insns)}
    st = starts_for(name)
    idxs = sorted(addrs[a] for a in st if a in addrs) if st else []
    if not idxs:
        # fallback only when the kext has no LC_FUNCTION_STARTS
        idxs = [i for i, x in enumerate(insns) if x.mnemonic in ("bti", "pacibsp")]
    bounds = [0] + idxs + [len(insns)]
    for a, b in zip(bounds, bounds[1:]):
        chunk = insns[a:b]
        if not chunk:
            continue
        taint = set(ARG_REGS)
        fstart = chunk[0].address
        for ins in chunk:
            m = ins.mnemonic
            if m.startswith(("ret", "eret")):
                break
            if m == "bl":
                taint -= CALL_CLOBBER
                continue
            if m in UNTAINT_MNEM:
                for r in regs(ins, 0) | regs(ins, 1):
                    taint.discard(r)
                continue
            # flag: indexed access whose index is tainted
            if m.startswith(("ldr", "ldur", "str", "stur", "ldrb", "strb", "ldrh", "strh")):
                for op in ins.operands:
                    if op.type == ARM64_OP_MEM and op.mem.index:
                        if norm(op.mem.index) in taint:
                            rec = {"kext": name, "section": sec,
                                   "func": hex(fstart), "use": hex(ins.address),
                                   "mnem": m, "op": ins.op_str,
                                   "index": norm(op.mem.index)}
                            out.write(json.dumps(rec) + "\n")
                            hits += 1
                            if ins.address == MUST_FIND:
                                found_must = True
            wr = regs(ins, 1)
            rd = regs(ins, 0)
            # taint propagation: a load is tainted if its base is tainted
            if m.startswith(("ldr", "ldur", "ldrb", "ldrh", "ldrsw", "ldrsb")):
                # a load is externally-derived iff its base pointer is tainted
                base_tainted = any(op.type == ARM64_OP_MEM and norm(op.mem.base) in taint
                                   for op in ins.operands)
                if base_tainted:
                    taint |= wr
                else:
                    taint -= wr
            else:
                src = rd | {norm(o.reg) for o in ins.operands if o.type == ARM64_OP_REG}
                if src & taint:
                    taint |= wr
                else:
                    taint -= wr
            # keep taint on every general register; an earlier version masked the
            # set down to x0..x7|x19..x30, which silently discarded taint on
            # x8..x18 -- including x8, the index register of the known APFS bug.
            taint &= {f"x{i}" for i in range(31)} | {"sp"}
    if hits and hits % 100 < 3:
        out.flush()
    print(f"  {name:44} hits={hits:>5} ({time.time()-t0:.0f}s)", flush=True)

out.close()
print(f"\nDONE hits={hits}  apfs_validation_site_found={found_must}", flush=True)
