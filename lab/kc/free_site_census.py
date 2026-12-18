#!/usr/bin/env python3
"""
 * [INPUT]: reads the raw iPhone17,5 24A446 kernelcache fileset (`kext_callers.kext_regions`
 *          for section ranges, `va_disasm.segments` for VA->file-offset), capstone for
 *          AArch64, and exact function starts from LC_FUNCTION_STARTS via `funcattr`
 *          (used by the reused `analyze()`/`func_bounds()`). Needs no target contact and
 *          no zone map.
 * [OUTPUT]: an *index-independent* census of every typed-free call site in a named set of
 *          kexts. Each `bl`/`braa` call is resolved through the `__auth_stubs` ptable to its
 *          final impl, the impl is classified (FREE iff its body reads `[x0,#0x28]` and tests
 *          `#0x8000`, i.e. `kfree_type_impl`), and every FREE site is fed to the register-aware
 *          `pb_uaf_sweep.analyze()` free-discipline classifier. Prints the discipline histogram
 *          and the LIVE (free-without-invalidate) sites.
 * [POS]: complements `pb_uaf_sweep.py`. That tool is *alloc-indexed* (it walks kalloc_type
 *          views and checks the free in the same function), so it is blind to a free that lives
 *          in a different function from its alloc — the factory/destructor split. This tool is
 *          *free-indexed*: it enumerates frees by call target, so it sees those functions and
 *          bounds the earlier negative. It does not re-implement the discipline test; it
 *          `exec`s the analyzer prefix of `pb_uaf_sweep.py` to reuse `analyze()` verbatim.
"""
import sys, os, struct
sys.path.insert(0, os.path.abspath("lab")); sys.path.insert(0, os.path.abspath("lab/kc"))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_OP_IMM
from kext_callers import kext_regions
from va_disasm import segments
from collections import Counter, defaultdict

P = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5"
KEYS = ["AppleH16ANEInterface", "AGXG17P", "AppleM2ScalerCSCDriver", "AppleJPEGDriver",
        "AppleSEPKeyStore", "IOSurface", "IOHIDFamily", "AppleSPU", "AppleMobileDispH17P-DCP",
        "AppleH16CameraInterface", "IOGPUFamily", "AppleLockdownMode", "IOSkywalkFamily"]
data = open(P, "rb").read(); BASE = 0xfffffff007004000
regs = kext_regions(data); segs = segments(P)
def va2fo(va):
    for v, fo, sz, n in segs:
        if v <= va < v + sz: return fo + (va - v)
def q(va):
    fo = va2fo(va)
    return struct.unpack_from("<Q", data, fo)[0] if fo is not None else None
MD = Cs(CS_ARCH_ARM64, CS_MODE_ARM); MD.detail = True
texts = [(f0, f1, va, kn) for f0, f1, va, kn, sn in regs if sn == "__text"]
stubregions = [(f0, f1, va, kn) for f0, f1, va, kn, sn in regs if sn in ("__auth_stubs", "__stubs")]
secins = {t[2]: list(MD.disasm(data[t[0]:t[1]], t[2])) for t in texts}
# __auth_stubs carry `adrp x17; add x17; ldr x16,[x17]; braa x16,x17` -> ptable slot VA
stub = {}
for f0, f1, va, kn in stubregions:
    ins = list(MD.disasm(data[f0:f1], va))
    for i, x in enumerate(ins):
        if x.mnemonic == "braa" and x.op_str.startswith("x16,"):
            w = ins[max(0, i - 3):i + 1]
            if len(w) == 4 and w[0].mnemonic == "adrp" and w[0].op_str.startswith("x17,") \
               and w[1].mnemonic == "add" and w[2].mnemonic == "ldr":
                pg = w[0].operands[1].imm & 0xffffffffffffffff
                off = w[1].operands[2].imm & 0xffffffffffffffff
                stub[x.address] = pg + off; stub[w[0].address] = pg + off
def ptable_tgt(sv):
    v = q(sv); return (BASE + (v & 0xffffffff)) if (v and (v >> 48)) else None
def wrapper_of(ins, i):
    x = ins[i]
    if x.mnemonic == "braa" and x.op_str.startswith("x16,"):
        s = stub.get(x.address); return ptable_tgt(s) if s else None
    if x.mnemonic == "bl":
        t = x.operands[0].imm & 0xffffffffffffffff if x.operands and x.operands[0].type == CS_OP_IMM else None
        if t in stub: return ptable_tgt(stub[t])
        return t
    return None
def resolve_impl(w):
    seen = set(); cur = w
    for _ in range(6):
        if cur is None or cur in seen: return cur
        seen.add(cur)
        fo = va2fo(cur)
        if fo is None: return cur
        ins = list(MD.disasm(data[fo:fo + 0x10], cur)); k = 0
        while k < len(ins) and ins[k].mnemonic in ("bti", "pacibsp", "nop"): k += 1
        if k < len(ins) and ins[k].mnemonic == "b" and ins[k].operands and ins[k].operands[0].type == CS_OP_IMM:
            cur = ins[k].operands[0].imm & 0xffffffffffffffff; continue
        return cur
    return cur
def is_free_impl(a):
    fo = va2fo(a)
    if fo is None: return False
    body = list(MD.disasm(data[fo:fo + 0x60], a))
    txt = " ".join(m.mnemonic + " " + m.op_str for m in body)
    return ("[x0, #0x28]" in txt and "#0x8000" in txt)
def short(k): return k.replace("com.apple.", "").replace("driver.", "").replace("iokit.", "")
free_sites = []
for KEXT in KEYS:
    for f0, f1, va, kn in [t for t in texts if KEXT in t[3]]:
        ins = secins[va]
        for i, x in enumerate(ins):
            if x.mnemonic not in ("bl", "braa"): continue
            w = wrapper_of(ins, i)
            if w is None: continue
            if is_free_impl(resolve_impl(w)): free_sites.append((KEXT, va, i))
src = open("lab/kc/pb_uaf_sweep.py").read().split("views=json.load")[0]
ns = {}; exec(compile(src, "pb_uaf_sweep_prefix", "exec"), ns)
analyze = ns["analyze"]; func_bounds = ns["func_bounds"]
kh = Counter(); live = []; perkext = defaultdict(Counter)
for kext, va, i in free_sites:
    res = analyze(secins[va], i)
    disp = res[0] if res else "NO_CALL"; kh[disp] += 1; perkext[kext][disp] += 1
    if disp == "LIVE": live.append((kext, va, i, res))
print("census typed-free sites (13 kexts):", len(free_sites))
print("discipline histogram:", dict(kh))
for k in KEYS:
    if perkext.get(k): print("   %-28s %s" % (k, dict(perkext[k])))
print("LIVE (free-without-invalidate per analyzer):", len(live))
for k, va, i, res in live:
    print("   %-24s func0x%x src=%s via=%s" % (k, secins[va][func_bounds(secins[va], i)[0]].address, res[1], res[2]))
