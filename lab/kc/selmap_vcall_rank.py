#!/usr/bin/env python3
"""KRW-DEEP ranker (companion to selmap_vcall_audit.py).

Reuses selmap_vcall_audit's exact building blocks (Image, resolve_indirect,
trace_reg_value, decode_fixup, stub_slot, closure semantics) to reconstruct the
per-edge indirect dispatch detail that the base tool only emits as counts, then
ranks reachable user-influenced store/load shapes.

Emits: results/krw_deep_2026-11-24/selmap_vcall.json  (ranked list; raw audit
preserved separately as selmap_vcall_raw.json).

Honesty: every field below is derived from what selmap_vcall_audit's logic
emits (closure functions, parent edge kinds, register-indexed mem operands,
indirect site resolution). No taint proof is claimed; confidence reflects
reachability + shape only, not proven user control of the base/index register.
"""
import bisect
import json
import os
import struct
import sys

import capstone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from kext_callers import kext_regions                       # noqa: E402
import selmap_vcall_audit as S                              # noqa: E402

BASE = S.BASE
INDIRECT = S.INDIRECT
LOADS = {"ldr", "ldrb", "ldrh", "ldur", "ldurb", "ldurh", "ldp", "ldnp", "ldpsw"}
STORES = S.STORES

KERNEL = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
MAPS = sys.argv[2] if len(sys.argv) > 2 else \
    "results/selmap_census_24A446_2026-11-15/selmap_dispatchers.json"
OUT = sys.argv[3] if len(sys.argv) > 3 else \
    "results/krw_deep_2026-11-24/selmap_vcall.json"

d = open(KERNEL, "rb").read()

syms = {}
for p in (KERNEL + ".symbols.plus.json", os.path.realpath(KERNEL) + ".symbols.plus.json"):
    if os.path.exists(p):
        syms = {int(k): v for k, v in json.load(open(p)).items()}
        break
sym_addrs = sorted(syms)

def sname(va):
    if va is None:
        return ""
    return syms.get(va, "")

md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
md.detail = True
im = S.Image(d)

maps = json.load(open(MAPS))["maps"]

# ---- roots, with ALL (kext/base, selector) labels per handler -------------
per_kext_roots = {}
root_labels = {}          # handler_va -> list of (map_label, sel_idx, kext, kind)
for m in maps:
    label = f"{m['kext']}/{m['base']}"
    for idx, h in enumerate(m["handlers"]):
        hv = int(h, 16)
        per_kext_roots.setdefault(m["kext"], set()).add(hv)
        root_labels.setdefault(hv, []).append((label, idx, m["kext"], m["kind"]))

all_roots = set()
for s in per_kext_roots.values():
    all_roots |= s

# ---- closure walk (mirror of selmap_vcall_audit.main) --------------------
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

parent = {}
seen = set(all_roots)
frontier = list(all_roots)
for r in all_roots:
    parent[r] = (None, None, "root")

indirect_sites = []          # dict per site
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
                        if im.is_func_start(tv) and tv not in seen:
                            seen.add(tv)
                            parent[tv] = (fn, ins.address, m)
                            nxt.append(tv)
            elif m in INDIRECT:
                tgt, how = S.resolve_indirect(im, insns_of(kext, fn), j, ins, md)
                resolved = tgt is not None            # matches base tool's count
                entered = (resolved and im.in_text(tgt)
                           and im.is_func_start(tgt))
                indirect_sites.append({
                    "at": ins.address, "fn": fn, "fn_name": sname(fn),
                    "kext": kext, "mnem": m, "op": ins.op_str,
                    "target": tgt, "how": how,
                    "resolved": bool(resolved), "entered": bool(entered),
                    "target_in_text": bool(resolved and im.in_text(tgt)),
                    "target_func_start": bool(resolved and im.is_func_start(tgt)),
                    "target_in_stub": bool(resolved and im.in_stub(tgt)),
                })
                if entered and tgt not in seen:
                    seen.add(tgt)
                    parent[tgt] = (fn, ins.address, f"{m}:{how}")
                    nxt.append(tgt)
    frontier = nxt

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

def indirect_edge_in_chain(fn):
    """First indirect (resolved) edge on the path from root to fn, or None."""
    cur = fn
    g = 0
    while cur is not None and g < 64:
        p = parent.get(cur)
        if p and p[2] not in ("root", "bl", "b") and ":" in str(p[2]):
            return {"child": cur, "from": p[0], "at": p[1], "kind": p[2]}
        cur = p[0] if p else None
        g += 1
    return None

# ---- scan closure for register-indexed stores AND loads ------------------
def idx_mem(op_str):
    """Index register + extend for a register-indexed mem operand (delegates
    to the audit's parser; w-indexed `uxtw`/`sxtw` forms included)."""
    return S.parse_idx_mem(op_str)

entries = []
for fn in sorted(seen):
    kext = im.kext_of(fn)
    if kext is None:
        continue
    chain = path_of(fn)
    root = chain[-1] if chain else None
    labels = root_labels.get(root, []) if root is not None else []
    iedge = indirect_edge_in_chain(fn)
    for ins in insns_of(kext, fn):
        if ins.mnemonic not in STORES and ins.mnemonic not in LOADS:
            continue
        ix, iext = idx_mem(ins.op_str)
        if ix is None:
            continue
        shape = "store" if ins.mnemonic in STORES else "load"
        entries.append({
            "insn_va": ins.address,
            "fn": fn, "fn_name": sname(fn), "kext": kext,
            "mnem": ins.mnemonic, "op": ins.op_str, "index_reg": ix,
            "index_extend": iext,
            "root": root, "root_name": sname(root) if root else "",
            "labels": labels, "hops": len(chain) - 1,
            "via_indirect": iedge, "shape": shape,
        })

n_stores = sum(1 for e in entries if e["shape"] == "store")
n_loads = sum(1 for e in entries if e["shape"] == "load")

# ---- rank ----------------------------------------------------------------
def rank_entry(e):
    if e["shape"] == "store":
        if e["via_indirect"]:
            reason = ("user-influenced store (register-indexed mem operand) reached "
                      "via a RESOLVED indirect (vtable/auth-stub) edge")
            conf = 0.62
        elif e["hops"] <= 1:
            reason = ("user-influenced store reached directly from the selector "
                      "handler (direct bl, hops<=1)")
            conf = 0.42
        else:
            reason = ("user-influenced store reached via direct bl chain in closure")
            conf = 0.30
    else:  # load
        if e["via_indirect"]:
            reason = ("user-influenced load (register-indexed mem operand) reached "
                      "via a RESOLVED indirect (vtable/auth-stub) edge")
            conf = 0.50
        elif e["hops"] <= 1:
            reason = ("user-influenced load reached directly from the selector handler")
            conf = 0.30
        else:
            reason = ("user-influenced load reached via direct bl chain in closure")
            conf = 0.22
    return reason, conf

def mk(e):
    reason, conf = rank_entry(e)
    labels = e["labels"] or [(None, None, e["kext"], None)]
    # primary label (first) for the flat fields
    mp, sel, _k, _kind = labels[0]
    via = e["via_indirect"]
    edge = None
    if via:
        c = via["child"]
        edge = (f"{via['kind']} @ {S.hx(via['at'])} in {S.hx(via['from'])} "
                f"-> {S.hx(c)} {sname(c)}".strip())
    return {
        "map": mp,
        "selector": sel,
        "all_labels": [f"{m}/sel {s}" for m, s, _a, _b in labels],
        "handler": S.hx(e["root"]) if e["root"] else None,
        "handler_name": e["root_name"],
        "edge_kind": "resolved_indirect" if via else "direct",
        "indirect_call_target": S.hx(via["child"]) if via else None,
        "indirect_call_target_name": sname(via["child"]) if via else "",
        "indirect_edge_at": S.hx(via["at"]) if via else None,
        "callee": e["fn_name"] or S.hx(e["fn"]),
        "callee_va": S.hx(e["fn"]),
        "shape": e["shape"],
        "insn": f"{e['mnem']} {e['op']}",
        "insn_va": S.hx(e["insn_va"]),
        "index_reg": e["index_reg"],
        "index_extend": e.get("index_extend"),
        "indirect_edge": edge,
        "hops": e["hops"],
        "rank_reason": reason,
        "confidence": conf,
    }

# explicit ordering: resolved-indirect stores > direct stores > resolved loads >
# direct loads > (unresolved handled separately)
def tier(e):
    if e["shape"] == "store":
        return 0 if e["via_indirect"] else 1
    return 2 if e["via_indirect"] else 3

entries.sort(key=lambda e: (tier(e), e["hops"], e["insn_va"]))
ranked = [mk(e) for e in entries]

# ---- unresolved indirect edges (could hide store or load) ----------------
unresolved = [s for s in indirect_sites if not s["resolved"]]
unres_rows = []
for s in sorted(unresolved, key=lambda s: s["at"])[:60]:
    chain = path_of(s["fn"])
    root = chain[-1] if chain else None
    labels = root_labels.get(root, []) if root is not None else []
    mp, sel = (labels[0][0], labels[0][1]) if labels else (None, None)
    unres_rows.append({
        "map": mp, "selector": sel,
        "handler": S.hx(root) if root else None,
        "edge_kind": "unresolved_indirect",
        "callee": None,
        "shape": None,
        "insn": f"{s['mnem']} {s['op']}",
        "insn_va": S.hx(s["at"]),
        "from_fn": S.hx(s["fn"]), "from_fn_name": s["fn_name"],
        "how": s["how"],
        "rank_reason": ("indirect dispatch with no resolvable target (register not "
                        "traced to a vtable/auth-stub slot) -- could hide a "
                        "user-influenced store or load"),
        "confidence": 0.15,
    })

resolved_sites = [s for s in indirect_sites if s["resolved"]]
entered_sites = [s for s in resolved_sites if s["entered"]]
resolved_outtext = [s for s in resolved_sites if not s["target_in_text"]]
resolved_intext_nostart = [s for s in resolved_sites
                           if s["target_in_text"] and not s["target_func_start"]]

from collections import Counter as _C
per_map = _C()
for r in ranked:
    per_map[f"{r['map']}/sel {r['selector']}"] += 1

out = {
    "kernel": KERNEL,
    "maps": len(maps),
    "kexts": sorted(per_kext_roots),
    "root_handlers": len(all_roots),
    "closure_functions": len(seen),
    "indexed_stores_total": n_stores,
    "indexed_loads_total": n_loads,
    "indirect_sites": len(indirect_sites),
    "indirect_resolved": len(resolved_sites),
    "indirect_unresolved": len(unresolved),
    "indirect_resolved_breakdown": {
        "entered_closure": len(entered_sites),
        "target_out_of_text": len(resolved_outtext),
        "target_in_text_not_func_start": len(resolved_intext_nostart),
    },
    "ranked_shape_counts": {f"{k[0]}|{k[1]}": v for k, v in
                            _C((r["edge_kind"], r["shape"]) for r in ranked).items()},
    "per_map_selector_ranked": dict(sorted(per_map.items())),
    "ranked": ranked,
    "unresolved_indirect": unres_rows,
    "unresolved_indirect_total": len(unresolved),
}
json.dump(out, open(OUT, "w"), indent=1)
print(f"maps={len(maps)} roots={len(all_roots)} closure={len(seen)}")
print(f"indexed stores={n_stores} loads={n_loads} "
      f"indirect={len(indirect_sites)} resolved={len(resolved_sites)} "
      f"unresolved={len(unresolved)}")
print(f"  resolved-> entered={len(entered_sites)} out_text={len(resolved_outtext)} "
      f"in_text_nonstart={len(resolved_intext_nostart)}")
print(f"wrote {OUT}")
