#!/usr/bin/env python3
"""T-ACCEL-VCALL: audit the app-reachable selector-map surface, following
indirect (vtable / auth-stub GOT) dispatch edges.

`T-ACCEL-TABLE` (lab/kc/accel_table_audit.py) audited only the 12
`IOSurfaceAcceleratorClient` selectors and followed **direct** `bl`/`b` only.
`T-CENSUS-SELMAP` then showed the census blind spot is the `+0x08` handler
field, which hides **14 selector maps across 10 kexts** (142 handler slots,
114 distinct handlers) from the app-openable census.  This tool closes the
completeness gap named by `T-ACCEL-TABLE` (G11 residual, `T-ACCEL-VCALL`):

  * roots = every handler of every `getTargetAnd*ForIndex` map
    (`results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json`);
  * the closure follows direct `bl`/`b` **and** the indirect edges:
      - `blraa xN, xM` / `braa xN, xM` / `blr xN` / `br xN` where `xN` is a
        register loaded (via `adrp`+`add`/`ldr`) from an `__auth_stubs`/GOT
        slot  ->  decoded with the chained-fixup rule
        `target = BASE + (word & 0xFFFFFFFF)` (imports_count==0, so every GOT
        word is a rebase, never a bind);
      - `ldr xN, [xBase, #off]` where `xBase` traces to a table/vtable address
        and `xN` is then `blr`/`br`-called  ->  same chained-fixup decode of the
        slot at `table + off`.
    Each resolved target that lands in a kext `__text` is entered; the rest are
    recorded as named out-of-closure imports.

For the resulting closure it reports every register-indexed store
(`[xBase, xIdx(, lsl #n)]`), every out-of-kext call, and every unresolved
indirect site -- the raw material for asking the G11 question of every map:
"is there a store indexed/lengthed by structureInput without a dominating
bound?".

Usage:
  selmap_vcall_audit.py <kernel.decompressed> \
      [--maps results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json] \
      [--json OUT] [--max-unresolved N]
"""
import argparse
import bisect
import json
import os
import re
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from kext_callers import kext_regions                          # noqa: E402

BASE = 0xfffffff007004000
BTI_C = 0xD503245F

STORES = {"str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stgp"}
INDIRECT = {"blr", "br", "braa", "blraa", "braaz", "blraaz", "brab", "blrab"}
# memory-copy / copyin-copyout import name fragments worth flagging
COPY_HINTS = ("copyin", "copyout", "memcpy", "memmove", "bcopy", "copy_",
              "ml_", "IODispatchCalloutFromTable")

IDX_STORE_RE = re.compile(r"^\[x\d+, x\d+(, lsl #\d+)?\]")


def hx(v):
    return f"0x{v:x}"


def image_v2f(d):
    ncmds = struct.unpack_from("<I", d, 16)[0]
    off = 32
    segs = []
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == 0x19:
            va, vs, fo, fs = struct.unpack_from("<QQQQ", d, off + 24)
            segs.append((va, vs, fo, fs))
        off += size

    def v2f(va):
        for va0, vs, fo, fs in segs:
            if fs > 0 and va0 <= va < va0 + fs:
                return fo + (va - va0)
        return None

    return v2f


def stub_slot(md, d, v2f, stub):
    """Decode an arm64e `__auth_stubs` entry to its GOT slot VA.

    Idiom: `adrp x17, page ; add x17, x17, #off ; ldr x16, [x17] ; braa x16,x17`.
    """
    fo = v2f(stub)
    if fo is None:
        return None
    page = None
    for i in md.disasm(d[fo:fo + 16], stub):
        if i.mnemonic == "adrp":
            page = i.operands[1].imm & 0xFFFFFFFFFFFFFFFF
        elif page is not None and i.mnemonic == "add":
            return page + (i.operands[2].imm & 0xFFFFFFFFFFFFFFFF)
        elif page is not None and i.mnemonic == "ldr":
            if len(i.operands) >= 2 and i.operands[1].type == capstone.arm64.ARM64_OP_MEM:
                return page + (i.operands[1].mem.disp & 0xFFFFFFFFFFFFFFFF)
    return None


class Image:
    def __init__(self, d):
        self.d = d
        self.v2f = image_v2f(d)
        self.regions = kext_regions(d)          # (fo0,fo1,va,kext,secname)
        self.text = []                          # (lo, hi, fo, kext)
        self.stub = []                          # (lo, hi, kext)
        for fo0, fo1, va, kext, sn in self.regions:
            if sn.endswith("__text"):
                self.text.append((va, va + (fo1 - fo0), fo0, kext))
            elif sn in ("__auth_stubs", "__stubs"):
                self.stub.append((va, va + (fo1 - fo0), kext))
        self.text.sort()
        self._starts = {}

    def kext_of(self, va):
        for lo, hi, _fo, kext in self.text:
            if lo <= va < hi:
                return kext
        return None

    def text_range(self, kext):
        for lo, hi, _fo, k in self.text:
            if k == kext:
                return lo, hi
        return None

    def in_text(self, va):
        for lo, hi, _fo, _k in self.text:
            if lo <= va < hi:
                return True
        return False

    def in_stub(self, va):
        for lo, hi, _k in self.stub:
            if lo <= va < hi:
                return True
        return False

    def starts_of(self, kext):
        """Sorted function-start VAs in a kext's __text (bti c scan)."""
        if kext in self._starts:
            return self._starts[kext]
        lo, hi = self.text_range(kext)
        s = []
        fo = self.v2f(lo)
        n = (hi - lo) // 4
        for i in range(n):
            w = struct.unpack_from("<I", self.d, fo + i * 4)[0]
            if w == BTI_C:
                s.append(lo + i * 4)
        s = sorted(set(s))
        self._starts[kext] = s
        return s

    def fn_end(self, kext, va):
        S = self.starts_of(kext)
        i = bisect.bisect_right(S, va)
        lo, hi = self.text_range(kext)
        return S[i] if i < len(S) else hi

    def is_func_start(self, va):
        kext = self.kext_of(va)
        if kext is None:
            return False
        return va in self.starts_of(kext)


def decode_fixup(im, slot_va):
    """Chained-fixup decode: target = BASE + (word & 0xFFFFFFFF)."""
    fo = im.v2f(slot_va)
    if fo is None or fo + 8 > len(im.d):
        return None
    w = struct.unpack_from("<Q", im.d, fo)[0]
    if w == 0:
        return None
    return BASE + (w & 0xFFFFFFFF)


def trace_reg_value(insns, j, reg, md):
    """Backward-trace `reg` at instruction index `j` to a fixed VA, when it is
    produced by `adrp`(+`add`) or by `ldr`/`mov` from such a chain.

    Returns a dict {'kind':'addr'|'slot'|'unknown', 'va':..} -- 'addr' when the
    value is the VA of a data slot, 'slot' when the value is a pointer loaded
    from a data slot at that VA (so a subsequent `ldr xR,[xT]` is the real
    dereference).
    """
    for k in range(j - 1, max(-1, j - 40), -1):
        ins = insns[k]
        if ins.mnemonic == "adrp":
            dst = ins.operands[0].reg
            if dst == reg:
                page = ins.operands[1].imm & 0xFFFFFFFFFFFFFFFF
                # look for a following add on the same reg
                for m in range(k + 1, min(len(insns), k + 4)):
                    n2 = insns[m]
                    if n2.mnemonic == "add" and len(n2.operands) == 3 \
                            and n2.operands[0].reg == dst and n2.operands[1].reg == dst:
                        off = n2.operands[2].imm & 0xFFFFFFFFFFFFFFFF
                        return {"kind": "addr", "va": page + off}
                return {"kind": "addr", "va": page}
        if ins.mnemonic in ("ldr", "ldurb", "ldurh") and len(ins.operands) >= 2 \
                and ins.operands[0].type == capstone.arm64.ARM64_OP_REG \
                and ins.operands[0].reg == reg:
            mem = ins.operands[1]
            if mem.type == capstone.arm64.ARM64_OP_MEM:
                base = mem.mem.base
                sub = trace_reg_value(insns, k, base, md)
                if sub and sub.get("kind") == "addr":
                    return {"kind": "slot",
                            "va": sub["va"] + (mem.mem.disp & 0xFFFFFFFFFFFFFFFF)}
        if ins.mnemonic == "mov" and len(ins.operands) == 2 \
                and ins.operands[0].type == capstone.arm64.ARM64_OP_REG \
                and ins.operands[0].reg == reg:
            src = ins.operands[1]
            if src.type == capstone.arm64.ARM64_OP_REG:
                return trace_reg_value(insns, k, src.reg, md)
    return {"kind": "unknown"}


def resolve_indirect(im, insns, j, ins, md):
    """Resolve an indirect dispatch at index `j`.  Returns (target_va or None,
    how)."""
    op = ins.operands[0]
    if op.type != capstone.arm64.ARM64_OP_REG:
        return None, "no-reg"
    reg = op.reg
    tv = trace_reg_value(insns, j, reg, md)
    if tv.get("kind") == "addr":
        # edgeless: plain `br xN` to a computed address we could not ld from
        tgt = decode_fixup(im, tv["va"])
        return tgt, f"addr-slot {hx(tv['va'])}"
    if tv.get("kind") == "slot":
        tgt = decode_fixup(im, tv["va"])
        return tgt, f"ldr-slot {hx(tv['va'])}"
    return None, "unresolved"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kernel")
    ap.add_argument("--maps", default=os.path.join(
        os.path.dirname(HERE), "..", "results",
        "selmap_census_24A446_2026-11-15", "selmap_dispatchers.json"))
    ap.add_argument("--symbols", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--max-unresolved", type=int, default=40)
    a = ap.parse_args()

    d = open(a.kernel, "rb").read()
    syms = {}
    cands = [a.symbols] if a.symbols else []
    for k in (a.kernel, os.path.realpath(a.kernel)):
        cands.append(k + ".symbols.plus.json")
    for p in cands:
        if p and os.path.exists(p):
            syms = {int(k): v for k, v in json.load(open(p)).items()}
            break
    sym_addrs = sorted(syms)

    def near(va):
        i = bisect.bisect_right(sym_addrs, va) - 1
        if i < 0:
            return ""
        return f"{syms[sym_addrs[i]]}+0x{va - sym_addrs[i]:x}"

    maps = json.load(open(a.maps))["maps"]
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    im = Image(d)

    # roots grouped by kext
    per_kext_roots = {}
    for m in maps:
        for h in m["handlers"]:
            per_kext_roots.setdefault(m["kext"], set()).add(int(h, 16))

    # ---- closure per kext (roots may live in a different kext than the map;
    # the map's `kext` field is the handler owner, so they coincide) ----------
    cache = {}

    def insns_of(kext, va):
        if va in cache:
            return cache[va]
        end = im.fn_end(kext, va)
        code = d[va - BASE:end - BASE]
        try:
            ins = list(md.disasm(code, va))
        except Exception:
            ins = []
        cache[va] = ins
        return ins

    all_roots = set()
    for s in per_kext_roots.values():
        all_roots |= s

    seen = set(all_roots)
    frontier = list(all_roots)
    indirect_sites = []      # (at, fn, ins, target, how)
    out_calls = {}           # fn -> [(at, target_va)]
    parent = {}              # child_va -> (from_fn_va, at_va, kind)
    for r in all_roots:
        parent[r] = (None, None, "root")
    while frontier:
        nxt = []
        for fn in frontier:
            kext = im.kext_of(fn)
            if kext is None:
                continue
            for j, ins in enumerate(insns_of(kext, fn)):
                m = ins.mnemonic
                if m in ("bl", "b"):
                    t = ins.operands[0]
                    if t.type == capstone.arm64.ARM64_OP_IMM:
                        tv = t.imm & 0xFFFFFFFFFFFFFFFF
                        if im.in_text(tv):
                            # only enter real function entries; an in-text `b`
                            # to an interior address is intra-function control
                            # flow (already covered by linear disassembly)
                            if im.is_func_start(tv) and tv not in seen:
                                seen.add(tv)
                                parent[tv] = (fn, ins.address, m)
                                nxt.append(tv)
                        else:
                            out_calls.setdefault(fn, []).append((ins.address, tv))
                elif m in INDIRECT:
                    tgt, how = resolve_indirect(im, insns_of(kext, fn), j, ins, md)
                    indirect_sites.append((ins.address, fn, m, ins.op_str, tgt, how))
                    if tgt is not None and im.in_text(tgt) \
                            and im.is_func_start(tgt) and tgt not in seen:
                        seen.add(tgt)
                        parent[tgt] = (fn, ins.address, f"{m}:{how}")
                        nxt.append(tgt)
        frontier = nxt

    # root handler -> (map id, selector index, kext)
    root_id = {}
    for m in maps:
        for idx, h in enumerate(m["handlers"]):
            root_id[int(h, 16)] = (f"{m['kext']}/{m['base']}",
                                   idx, m["kext"], m["kind"])

    def path_of(fn):
        chain = []
        cur = fn
        guard = 0
        while cur is not None and guard < 64:
            chain.append(cur)
            p = parent.get(cur)
            cur = p[0] if p else None
            guard += 1
        return chain

    # ---- scan the closure -------------------------------------------------
    idx_stores = {}
    all_stores = set()
    for fn in sorted(seen):
        kext = im.kext_of(fn)
        if kext is None:
            continue
        for ins in insns_of(kext, fn):
            if ins.mnemonic in STORES:
                all_stores.add(ins.address)
                inner = ins.op_str[ins.op_str.find("[") + 1:ins.op_str.rfind("]")]
                parts = [p.strip() for p in inner.split(",")]
                if len(parts) >= 2 and parts[1].startswith("x"):
                    ch = path_of(fn)
                    root = ch[-1] if ch else None
                    rid = root_id.get(root)
                    idx_stores[ins.address] = {
                        "addr": hx(ins.address), "fn": hx(fn),
                        "fn_name": syms.get(fn, ""), "kext": kext,
                        "mnem": ins.mnemonic, "op": ins.op_str,
                        "root": hx(root) if root else None,
                        "root_name": syms.get(root, "") if root else "",
                        "selector": (f"{rid[0]} sel {rid[1]}" if rid else None),
                        "hops": len(ch) - 1}
    idx_stores = list(idx_stores.values())
    all_stores = len(all_stores)

    # ---- classify out-of-closure calls -----------------------------------
    imported = {}
    for fn, v in out_calls.items():
        for at, tv in v:
            if tv in imported:
                continue
            rec = {"name": syms.get(tv, ""), "near": near(tv), "at": hx(at),
                   "from": hx(fn)}
            if im.in_stub(tv):
                slot = stub_slot(md, d, im.v2f, tv)
                if slot is not None:
                    tgt = decode_fixup(im, slot)
                    rec.update({"kind": "auth_stub", "slot": hx(slot),
                                "target": hx(tgt) if tgt else None,
                                "target_name": syms.get(tgt, "") if tgt else "",
                                "target_near": near(tgt) if tgt else ""})
                else:
                    rec.update({"kind": "auth_stub", "slot": None})
            else:
                rec.update({"kind": "direct"})
            imported[tv] = rec

    copy_sites = [r for r in imported.values()
                  if any(h in (r.get("name") or "") or h in (r.get("target_name") or "")
                         or h in (r.get("target_near") or "")
                         for h in COPY_HINTS)]
    resolved_indirect = [s for s in indirect_sites if s[4] is not None]
    unresolved_indirect = [s for s in indirect_sites if s[4] is None]

    # ---- report -----------------------------------------------------------
    print(f"kernel            : {a.kernel}")
    print(f"maps              : {len(maps)}  kexts: {len(per_kext_roots)}")
    print(f"root handlers     : {len(all_roots)}")
    print(f"closure functions : {len(seen)}")
    print(f"stores            : {all_stores}")
    print(f"register-indexed  : {len(idx_stores)}")
    print(f"indirect sites    : {len(indirect_sites)}  "
          f"resolved {len(resolved_indirect)} / unresolved {len(unresolved_indirect)}")
    print(f"out-of-closure calls: {len(out_calls)} sites, {len(imported)} targets")
    print(f"copy-shaped imports : {len(copy_sites)}")
    print()
    print("=== closure per kext ===")
    for kext in sorted(per_kext_roots):
        n = sum(1 for fn in seen if im.kext_of(fn) == kext)
        print(f"  {kext:46s} roots={len(per_kext_roots[kext]):3d} closure={n:4d}")
    print()
    print("=== register-indexed stores in closure ===")
    for s in sorted(idx_stores, key=lambda s: s["addr"]):
        print(f"  {s['addr']} sel={s['selector'] or '-':34s} {s['mnem']:5s} {s['op']}")
        print(f"       fn {s['fn']} {s['fn_name'][:70]}  (hops {s['hops']})")
    print()
    print(f"=== copy-shaped imports ({len(copy_sites)}) ===")
    for r in sorted(copy_sites, key=lambda r: r["at"]):
        nm = r.get("name") or r.get("target_name") or r.get("target_near") or "?"
        print(f"  {r['at']} from {r['from']} -> {nm}  [{r['kind']}]")

    if a.json:
        json.dump({
            "kernel": a.kernel,
            "maps": len(maps),
            "kexts": sorted(per_kext_roots),
            "root_handlers": len(all_roots),
            "closure_functions": len(seen),
            "all_stores": all_stores,
            "indexed_stores": idx_stores,
            "indirect_sites": len(indirect_sites),
            "indirect_resolved": len(resolved_indirect),
            "indirect_unresolved": len(unresolved_indirect),
            "imports": imported,
            "copy_sites": copy_sites,
        }, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
