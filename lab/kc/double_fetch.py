#!/usr/bin/env python3
"""double_fetch.py — census of validate-then-reread windows at user-copy sites.

Write-side analogue of the copyout residual work: a kernel write through `copyin`
goes where the kernel pointer says, so the exploitable shape is a *user* value
that is fetched, validated, then fetched again before use (a double fetch).
This tool finds the structural precondition: inside one function, two or more
calls to `copyin`/`copyinstr` whose user-address argument `x0` resolves to the
same function argument.

  class EXACT   — same (argument, offset) twice: the same user bytes fetched again
  class FIELD   — same argument, different offset: a struct field re-read
                  (classic double fetch: validated copy vs used copy)
  branch_between — number of conditional branches between the two sites; a
                  validation step shows up as >= 1

Provenance is tracked like lab/kc/store_taint.py: `mov`/`add`/`sub` propagate
(arg, offset); loads and calls clear it; callee-saved copies keep it across calls.
Scope: `com.apple.kernel` `__TEXT_EXEC` (direct `bl`) and the 12 app-openable
kexts (stub/GOT sites from lab/tmp_work/indirect_openable_24A446.json).

Function scope is the EXACT LC_FUNCTION_STARTS set (funcattr.py), not the old
`pacibsp`-word scan: the scan merged a `bti c`-framed leaf function into its
predecessor, so a re-fetch in one function could be grouped with another's.

[INPUT]: kernel-24A446.decompressed (indirect_calls.Image), the indirect-openable
         JSON, and per-kext function starts via funcattr.
[OUTPUT]: the EXACT/FIELD re-fetch class and the user-index store class, with
          branch counts; optional JSON.
[POS]: the write-side double-fetch census of lab/kc; from the copyout residual
       work.

    ~/pwnenv/bin/python lab/kc/double_fetch.py [--json OUT] [--top N]
"""
import argparse
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import capstone  # noqa: E402
import funcattr  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False

PACIBSP = 0xD503237F
COPYIN = 0xfffffff00a3acec0        # contract-anchored (STATUS.md §349.1)
COPYINSTR = 0xfffffff00a3ad8b0
TARGETS = {COPYIN: "copyin", COPYINSTR: "copyinstr"}
ARGS = ["x%d" % i for i in range(8)]
INDIRECT = os.path.join(ROOT, "lab", "tmp_work", "indirect_openable_24A446.json")


def exec_segment(img, hdr):
    for _seg, vm, fo, fs, _s in IC.segments(img.data, hdr):
        if _seg == "__TEXT_EXEC":
            return vm, img.data[fo:fo + fs]
    return None, None


def direct_sites(base, blob, kext=None, fa=None):
    """[(site_va, target)] for direct bl into TARGETS, plus the function entries.

    Entries are the EXACT LC_FUNCTION_STARTS set for `kext` when a FuncAttr is
    given (funcattr.py); otherwise they fall back to every `pacibsp` word, the
    old heuristic that misses a `bti c`-framed leaf function. Scoping the
    per-function passes to the real entries stops a re-fetch in one function
    from being merged with another's.
    """
    n = len(blob) // 4
    sites, entries = [], []
    for k, (w,) in enumerate(struct.iter_unpack("<I", blob[:n * 4])):
        if w == PACIBSP:
            entries.append(base + k * 4)
        elif (w >> 26) == 0x25:
            imm = w & 0x3ffffff
            if imm & (1 << 25):
                imm -= 1 << 26
            t = base + k * 4 + (imm << 2)
            if t in TARGETS:
                sites.append((base + k * 4, t))
    if fa is not None and kext is not None:
        starts = fa.starts_for(kext)
        if starts:
            lo, hi = base, base + len(blob)
            entries = sorted(s for s in starts if lo <= s < hi)
    return sites, entries


def final_target(img, va):
    """Resolve an __auth_stubs entry (adrp x16,page; add x16,x16,#lo; braa x16) to its target."""
    for _seg, vm, fo, fs, _s in IC.segments(img.data, img.ks):
        if vm <= va < vm + fs:
            code = img.data[fo + (va - vm):fo + (va - vm) + 16]
            page = lo = None
            for ins in MD.disasm(code, va):
                if ins.mnemonic == "adrp" and ins.op_str.startswith("x16, #"):
                    page = int(ins.op_str.split("#")[1], 16)
                elif ins.mnemonic == "add" and ins.op_str.startswith("x16, x16, #") and page is not None:
                    lo = int(ins.op_str.split("#")[1].split(",")[0], 0)
                elif ins.mnemonic in ("braa", "braaz", "brab", "brabz", "b"):
                    if page is not None and lo is not None:
                        return page + lo
                    return None
            return None
    return None


def analyse(base, blob, entries, sites):
    """Return [{site, name, key, arg, off}] with x0 provenance at each site."""
    import bisect
    out = []
    by_func = collections.defaultdict(list)
    for site, t in sites:
        i = bisect.bisect_right(entries, site) - 1
        if i >= 0:
            by_func[entries[i]].append((site, t))
    for entry, ss in by_func.items():
        end_entry = entries[bisect.bisect_right(entries, entry)]
        end = min(end_entry, max(s for s, _ in ss) + 4)
        code = blob[entry - base:end - base]
        prov = {a: (i, 0) for i, a in enumerate(ARGS)}
        wanted = dict(ss)
        for ins in MD.disasm(code, entry):
            m, ops = ins.mnemonic, ins.op_str
            if ins.address in wanted:
                k = prov.get("x0")
                out.append({"site": hex(ins.address), "entry": hex(entry),
                            "name": TARGETS[wanted[ins.address]],
                            "key": None if k is None else "arg%d%+#x" % k,
                            "arg": None if k is None else k[0],
                            "off": None if k is None else k[1]})
            if m == "pacibsp" or (m == "bti" and ops.startswith("c")):
                # Conservative re-seed at a prologue OR an in-body landing pad.
                # The group window now starts at the EXACT entry, which can sit
                # before a `b.hs`/branch that jumps over a short error path into
                # a `pacibsp` body; without this re-seed the linear pass would
                # clear the argument registers on the not-taken path and lose a
                # real site (0xfffffff00a6ff670 on T8110). Re-seeding treats an
                # unknown-incoming register as an argument, never as absent.
                prov = {a: (i, 0) for i, a in enumerate(ARGS)}
                continue
            parts = [p.strip() for p in ops.split(",")]
            d = parts[0] if parts else ""
            if m in ("bl", "blr", "blraa", "br", "braa", "braaz", "ret"):
                for a in ARGS:
                    prov.pop(a, None)
                continue
            if m == "mov" and len(parts) == 2 and not parts[1].startswith("#"):
                if parts[1] in prov:
                    prov[d] = prov[parts[1]]
                else:
                    prov.pop(d, None)
            elif m in ("add", "sub") and len(parts) == 3 and parts[2].startswith("#"):
                try:
                    imm = int(parts[2][1:], 0)
                except ValueError:
                    prov.pop(d, None)
                    continue
                if parts[1] in prov and not any(x in ops for x in ("sxt", "uxt", "lsl")):
                    a, o = prov[parts[1]]
                    prov[d] = (a, o + imm if m == "add" else o - imm)
                else:
                    prov.pop(d, None)
            elif d in prov and d.startswith(("x", "w")) and m not in ("cmp", "tst", "str", "stp", "strb", "strh"):
                # any other write to a tracked register (ldr, ldp, movz, orr, csel, ...)
                prov.pop(d, None)
    return out


def norm(r):
    """wN -> xN: the length register is set as w2 and read as x2."""
    r = r.strip()
    return "x" + r[1:] if r.startswith("w") and r[1:].isdigit() else r


def analyse_lengths(base, blob, entries, sites):
    """Length-field dependencies at copy sites.

    A `copyin` destination (x1 = sp/x29/xN + off, x2 = immediate size) becomes a
    user-tainted region. A register loaded from that region is a user length.
    A later copyin/copyout/copyinstr whose length (x2) derives from such a
    register is a dependency, tagged with:
      validated — a conditional branch tested the loaded register after the load
      refetched — another copy site hit the same region (or the same user
                 address) between the load and the use
    """
    import bisect
    out = []
    by_func = collections.defaultdict(list)
    for site, t in sites:
        i = bisect.bisect_right(entries, site) - 1
        if i >= 0:
            by_func[entries[i]].append((site, t))
    for entry, ss in by_func.items():
        end = entries[bisect.bisect_right(entries, entry)]
        code = blob[entry - base:end - base]
        wanted = dict(ss)
        expr = {"sp": ("sp", 0), "x29": ("x29", 0)}   # reg -> (base, off) address expression
        val = {}       # reg -> ('imm', n) | ('load', dest_idx[, transform]) | ('unknown')
        dests = []     # {base, off, size, site, validated, refetched}
        for ins in MD.disasm(code, entry):
            m, ops = ins.mnemonic, ins.op_str
            parts = [norm(p) for p in ops.split(",")]
            d = parts[0] if parts else ""
            if ins.address in wanted:
                name = TARGETS[wanted[ins.address]]
                key = expr.get("x1")
                size = val.get("x2")
                size = size[1] if size and size[0] == "imm" else 0x40
                if key is not None and name == "copyin":
                    for dd in dests:            # same region fetched again?
                        if dd["base"] == key[0] and not (key[1] + size <= dd["off"] or dd["off"] + dd["size"] <= key[1]):
                            dd["refetched"] = True
                    dests.append({"base": key[0], "off": key[1], "size": size, "site": ins.address,
                                  "validated": False, "refetched": False})
                v2 = val.get("x2")
                if v2 and v2[0] == "load":
                    dd = dests[v2[1]]
                    out.append({"entry": hex(entry), "fetch_site": hex(dd["site"]), "use_site": hex(ins.address),
                                "use": name, "validated": dd["validated"], "refetched": dd["refetched"],
                                "transform": v2[2] if len(v2) > 2 else None})
            if m in ("bl", "blr", "blraa", "br", "braa", "braaz", "ret"):
                for a in ARGS:
                    expr.pop(a, None)
                    val.pop(a, None)
                continue
            if m == "mov" and len(parts) == 2 and not parts[1].startswith("#"):
                expr[d] = expr[parts[1]] if parts[1] in expr else None
                if expr[d] is None:
                    expr.pop(d, None)
                if parts[1] in val:
                    val[d] = val[parts[1]]
                else:
                    val.pop(d, None)
            elif m == "mov" and len(parts) == 2 and parts[1].startswith("#"):
                try:
                    val[d] = ("imm", int(parts[1][1:], 0))
                except ValueError:
                    val.pop(d, None)
                expr.pop(d, None)
            elif m in ("add", "sub") and len(parts) == 3 and parts[2].startswith("#"):
                try:
                    imm = int(parts[2][1:], 0)
                except ValueError:
                    continue
                if parts[1] in expr:
                    b, o = expr[parts[1]]
                    expr[d] = (b, o + imm if m == "add" else o - imm)
                if parts[1] in val and val[parts[1]][0] == "load":
                    val[d] = val[parts[1]] + ("add" if m == "add" else "sub",)
            elif m in ("ldr", "ldp", "ldurb", "ldrh", "ldrsb", "ldrsw") and "[" in ops:
                mem = [norm(x) for x in ops[ops.find("[") + 1:ops.find("]")].split(",")]
                b = mem[0].strip()
                off = int(mem[1].strip()[1:], 0) if len(mem) > 1 and mem[1].strip().startswith("#") else 0
                hit = None
                for i, dd in enumerate(dests):
                    if dd["base"] == b and dd["off"] <= off < dd["off"] + dd["size"]:
                        hit = i
                v = ("load", hit) if hit is not None else ("unknown",)
                val[d] = v
                expr.pop(d, None)
                if m == "ldp" and len(parts) >= 2:      # second destination register of a pair
                    d2 = parts[1]
                    if v[0] == "load" and hit is not None:
                        dd2 = dests[hit]
                        off2 = off + (4 if d.startswith("w") else 8)
                        val[d2] = ("load", hit) if dd2["off"] <= off2 < dd2["off"] + dd2["size"] else ("unknown",)
                    else:
                        val[d2] = ("unknown",)
                    expr.pop(d2, None)
            elif m in ("uxtw", "and", "orr", "lsl", "lsr", "asr", "cinz") and len(parts) >= 2:
                src = parts[1] if len(parts) > 1 else ""
                val[d] = val[src] + (m,) if src in val and val[src][0] == "load" else ("unknown",)
                expr.pop(d, None)
            elif m in ("cmp", "tst", "cmn", "subs", "adds"):
                for i, dd in enumerate(dests):
                    if any(p in val and val[p][0] == "load" and val[p][1] == i for p in parts[1:]):
                        dd["validated"] = True
            elif m in ("cbz", "cbnz", "tbz", "tbnz") and len(parts) >= 1:
                r = d
                if r in val and val[r][0] == "load":
                    dests[val[r][1]]["validated"] = True
            elif d in expr or d in val:
                expr.pop(d, None)
                val.pop(d, None)
    return out


def analyse_indices(base, blob, entries, sites):
    """User-fetched index used as a scaled store index into a kernel array.

    The shape of the closed ARMPMU lead: a value loaded from a `copyin`
    destination later drives `[xKernelBase, xIdx, lsl #k]` / `sxtw` addressing
    of a store, with a bounds check (or only an overflow check) in between.
    Scope: the kernel functions that call copyin/copyinstr directly.
    """
    import bisect
    out = []
    by_func = collections.defaultdict(list)
    for site, t in sites:
        i = bisect.bisect_right(entries, site) - 1
        if i >= 0:
            by_func[entries[i]].append((site, t))
    for entry, ss in by_func.items():
        end = entries[bisect.bisect_right(entries, entry)]
        code = blob[entry - base:end - base]
        wanted = dict(ss)
        expr = {"sp": ("sp", 0), "x29": ("x29", 0)}
        val, addr, dests = {}, {}, []
        for ins in MD.disasm(code, entry):
            m, ops = ins.mnemonic, ins.op_str
            parts = [norm(p) for p in ops.split(",")]
            d = parts[0] if parts else ""
            if ins.address in wanted:
                name = TARGETS[wanted[ins.address]]
                key = expr.get("x1")
                size = val.get("x2")
                size = size[1] if size and size[0] == "imm" else 0x40
                if key is not None and name == "copyin":
                    dests.append({"base": key[0], "off": key[1], "size": size, "site": ins.address,
                                  "validated": False})
            if m in ("bl", "blr", "blraa", "br", "braa", "braaz", "ret"):
                for a in ARGS:
                    expr.pop(a, None)
                    val.pop(a, None)
                    addr.pop(a, None)
                continue
            if m == "mov" and len(parts) == 2 and not parts[1].startswith("#"):
                for tab in (expr, val, addr):
                    if parts[1] in tab:
                        tab[d] = tab[parts[1]]
                    else:
                        tab.pop(d, None)
            elif m == "mov" and len(parts) == 2 and parts[1].startswith("#"):
                try:
                    val[d] = ("imm", int(parts[1][1:], 0))
                except ValueError:
                    val.pop(d, None)
                expr.pop(d, None)
                addr.pop(d, None)
            elif m in ("add", "sub") and len(parts) >= 3:
                src = parts[1]
                idx = parts[2]
                if any(x in ops for x in ("sxt", "uxt", "lsl")) and src in addr.get("__kernel__", ()):
                    pass
                if any(x in ops for x in ("sxt", "uxt", "lsl")) and idx in val and val[idx][0] == "load":
                    addr[d] = val[idx]                      # kernel base + user index
                elif parts[2].startswith("#"):
                    try:
                        imm = int(parts[2][1:], 0)
                    except ValueError:
                        continue
                    if src in expr:
                        b, o = expr[src]
                        expr[d] = (b, o + imm if m == "add" else o - imm)
                    if src in addr:
                        addr[d] = addr[src]
            elif m in ("ldr", "ldp", "ldurb", "ldrh", "ldrsb", "ldrsw") and "[" in ops:
                mem = [norm(x) for x in ops[ops.find("[") + 1:ops.find("]")].split(",")]
                b = mem[0]
                off = int(mem[1][1:], 0) if len(mem) > 1 and mem[1].startswith("#") else 0
                hit = next((i for i, dd in enumerate(dests) if dd["base"] == b and dd["off"] <= off < dd["off"] + dd["size"]), None)
                val[d] = ("load", hit) if hit is not None else ("unknown",)
                expr.pop(d, None)
                addr.pop(d, None)
            elif m in ("uxtw", "and", "orr", "lsl", "lsr", "asr", "cinz") and len(parts) >= 2:
                src = parts[1]
                val[d] = val[src] + (m,) if src in val and val[src][0] == "load" else ("unknown",)
                expr.pop(d, None)
                addr.pop(d, None)
            elif m in ("cmp", "tst", "cmn", "subs", "adds"):
                for i, dd in enumerate(dests):
                    if any(p in val and val[p][0] == "load" and val[p][1] == i for p in parts[1:]):
                        dd["validated"] = True
            elif m in ("cbz", "cbnz", "tbz", "tbnz"):
                if d in val and val[d][0] == "load":
                    dests[val[d][1]]["validated"] = True
            elif m in ("csel", "csinc", "csinv") and len(parts) >= 2:
                # conditional select keeps the tracked value when the first source is selected
                for tab in (val, addr):
                    if parts[1] in tab:
                        tab[d] = tab[parts[1]]
                    else:
                        tab.pop(d, None)
                expr.pop(d, None)
            elif m in ("str", "stur", "strb", "sturb", "strh", "sturh", "stp") and "[" in ops:
                mem = [norm(x) for x in ops[ops.find("[") + 1:ops.find("]")].split(",")]
                hit = None
                if len(mem) >= 2 and mem[1] in val and val[mem[1]][0] == "load":
                    hit = val[mem[1]]                        # [xBase, xIdx, ...]
                elif mem[0] in addr and addr[mem[0]][0] == "load":
                    hit = addr[mem[0]]                       # add xA, base, idx ; str xV, [xA]
                if hit is not None:
                    dd = dests[hit[1]]
                    out.append({"entry": hex(entry), "fetch_site": hex(dd["site"]), "store": hex(ins.address),
                                "store_ins": "%s %s" % (m, ops), "validated": dd["validated"]})
            elif d in expr or d in val or d in addr:
                expr.pop(d, None)
                val.pop(d, None)
                addr.pop(d, None)
    return out


def control_va(img, va, seed_args=True):
    """Positive control: analyse the function containing `va` with arguments
    seeded as user-fetched, so the pass must flag a known user-index store."""
    for name, h in img.fs:
        for _seg, vm, fo, fs, _s in IC.segments(img.data, h):
            if _seg == "__TEXT_EXEC" and vm <= va < vm + fs:
                base, blob = vm, img.data[fo:fo + fs]
                break
        else:
            continue
        break
    else:
        raise SystemExit("va 0x%x not in any __TEXT_EXEC" % va)
    # function entry and end from EXACT LC_FUNCTION_STARTS (funcattr); the old
    # backward `pacibsp` scan missed a `bti c`-framed leaf function.
    fa = funcattr.FuncAttr(data=img.data)
    entry, end, _kext = fa.fn_bounds(va)
    if entry is None:
        raise SystemExit("control: %s" % (fa.fn_containing(va).reason
                                          or "unresolved"))
    if end is None:
        end = entry + 0x4000
    off, nxt = entry - base, end - base
    code = blob[off:nxt]
    hits = []
    val, addr = {}, {}
    if seed_args:
        for i, a in enumerate(ARGS):
            val[a] = ("load", i)
    dests = [{"validated": False, "site": entry} for _ in range(8)]
    for ins in MD.disasm(code, entry):
        m, ops = ins.mnemonic, ins.op_str
        parts = [norm(p) for p in ops.split(",")]
        d = parts[0] if parts else ""
        if m in ("bl", "blr", "blraa", "br", "braa", "braaz", "ret"):
            for a in ARGS:
                val.pop(a, None)
                addr.pop(a, None)
            continue
        if m == "mov" and len(parts) == 2 and not parts[1].startswith("#"):
            for tab in (val, addr):
                if parts[1] in tab:
                    tab[d] = tab[parts[1]]
                else:
                    tab.pop(d, None)
        elif m == "mov" and len(parts) == 2 and parts[1].startswith("#"):
            val.pop(d, None)
            addr.pop(d, None)
        elif m in ("add", "sub") and len(parts) >= 3:
            idx = parts[2]
            if any(x in ops for x in ("sxt", "uxt", "lsl")) and idx in val and val[idx][0] == "load":
                addr[d] = val[idx]
            elif parts[2].startswith("#") and parts[1] in addr:
                addr[d] = addr[parts[1]]
        elif m in ("uxtw", "and", "orr", "lsl", "lsr", "asr", "cinz") and len(parts) >= 2:
            src = parts[1]
            val[d] = val[src] + (m,) if src in val and val[src][0] == "load" else ("unknown",)
            addr.pop(d, None)
        elif m in ("cmp", "tst", "cmn", "subs", "adds"):
            for i, dd in enumerate(dests):
                if any(p in val and val[p][0] == "load" and val[p][1] == i for p in parts[1:]):
                    dd["validated"] = True
        elif m in ("cbz", "cbnz", "tbz", "tbnz") and d in val and val[d][0] == "load":
            dests[val[d][1]]["validated"] = True
        elif m in ("csel", "csinc", "csinv") and len(parts) >= 2:
            for tab in (val, addr):
                if parts[1] in tab:
                    tab[d] = tab[parts[1]]
                else:
                    tab.pop(d, None)
        elif m in ("str", "stur", "strb", "sturb", "strh", "sturh", "stp") and "[" in ops:
            mem = [norm(x) for x in ops[ops.find("[") + 1:ops.find("]")].split(",")]
            hit = None
            if len(mem) >= 2 and mem[1] in val and val[mem[1]][0] == "load":
                hit = val[mem[1]]
            elif mem[0] in addr and addr[mem[0]][0] == "load":
                hit = addr[mem[0]]
            if hit is not None:
                hits.append((hex(ins.address), m, ops, dests[hit[1]]["validated"]))
        elif d in val or d in addr:
            val.pop(d, None)
            addr.pop(d, None)
    return entry, hits


def classify(rows):
    funcs = collections.defaultdict(list)
    for r in rows:
        funcs[r["entry"]].append(r)
    exact, field = [], []
    for entry, rs in funcs.items():
        known = [r for r in rs if r["key"]]
        keys = collections.Counter(r["key"] for r in known)
        for key, c in keys.items():
            if c >= 2:
                exact.append((entry, key, [r["site"] for r in known if r["key"] == key]))
        args = collections.Counter(r["arg"] for r in known)
        for arg, c in args.items():
            sites = [r for r in known if r["arg"] == arg]
            if c >= 2 and len(set(r["key"] for r in sites)) >= 2:
                field.append((entry, arg, [(r["site"], r["key"], r["name"]) for r in sites]))
    return exact, field


def branches_between(base, blob, a, b):
    n = 0
    for ins in MD.disasm(blob[a - base:b - base], a):
        if ins.mnemonic.startswith("b.") or ins.mnemonic in ("cbz", "cbnz", "tbz", "tbnz"):
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--length", action="store_true", help="also run the length-dependency pass")
    ap.add_argument("--index", action="store_true", help="also run the user-index store pass")
    ap.add_argument("--control", type=lambda s: int(s, 0), default=None,
                    help="positive control: function containing VA, arguments seeded as user-fetched")
    args = ap.parse_args()

    if args.control is not None:
        entry, hits = control_va(IC.Image(), args.control)
        print("control: function 0x%x, argument-seeded user-index stores: %d" % (entry, len(hits)))
        for h in hits:
            print("   store 0x%s  %s %s  validated_by_cmp=%s" % (h[0][2:] if h[0].startswith("0x") else h[0], h[1], h[2], h[3]))
        return 0 if hits else 1

    img = IC.Image()
    fa = funcattr.FuncAttr(data=img.data)

    def full(nm):
        for n, _h in img.fs:
            if nm == n:
                return n
        for n, _h in img.fs:
            if nm in n:
                return n
        return nm

    rows = []
    base, blob = exec_segment(img, img.ks)
    sites, entries = direct_sites(base, blob, "com.apple.kernel", fa)
    rows += analyse(base, blob, entries, sites)
    print("kernel: %d copyin/copyinstr sites in %d functions"
          % (len(sites), len(set(r["entry"] for r in rows))))

    if os.path.exists(INDIRECT):
        ind = json.load(open(INDIRECT))
        for kext, v in ind.items():
            ks = []
            for a, t, _via in v["sites"]:
                t = int(t, 16)
                if t not in TARGETS:
                    t = final_target(img, t)
                if t in TARGETS:
                    ks.append((int(a, 16), t))
            if not ks:
                continue
            kbase, kblob = exec_segment(img, img.kext(kext))
            if kbase is None:
                continue
            _s, kentries = direct_sites(kbase, kblob, full(kext), fa)
            krows = analyse(kbase, kblob, kentries, ks)
            for r in krows:
                r["kext"] = kext
            rows += krows
            print("%-46s %d sites" % (kext, len(ks)))

    exact, field = classify(rows)
    print("\nEXACT re-fetch (same arg+offset >= 2 times): %d functions" % len(exact))
    for entry, key, ss in exact[:args.top]:
        print("  entry 0x%x  key %s  sites %s" % (int(entry, 16), key, ss))
    print("\nFIELD re-read (same arg, >= 2 offsets): %d functions" % len(field))
    shown = 0
    for entry, arg, ss in field:
        if shown < args.top:
            print("  entry 0x%x arg%s  %s" % (int(entry, 16), arg, ss[:4]))
        shown += 1
    print("\nEXACT sites with a conditional branch between the two fetches:")
    for entry, key, ss in exact:
        a, b = int(ss[0], 16), int(ss[-1], 16)
        if base <= a < base + len(blob):
            n = branches_between(base, blob, a, b)
        else:
            n = -1
        print("  entry 0x%x  key %-12s  branches_between=%d" % (int(entry, 16), key, n))

    deps = []
    if args.length:
        deps = analyse_lengths(base, blob, entries, sites)
        unval = [r for r in deps if not r["validated"]]
        ref = [r for r in deps if r["refetched"]]
        print("\nLENGTH dependencies (copyin-fetched value used as a later copy length): %d" % len(deps))
        print("  validated by a branch on the loaded value: %d" % sum(1 for r in deps if r["validated"]))
        print("  UNVALIDATED: %d   region re-fetched before use: %d" % (len(unval), len(ref)))
        for r in unval[:args.top]:
            print("   UNVALIDATED entry %s fetch %s use %s (%s) refetched=%s transform=%s"
                  % (r["entry"], r["fetch_site"], r["use_site"], r["use"], r["refetched"], r["transform"]))
        for r in ref[:args.top]:
            print("   REFETCHED   entry %s fetch %s use %s (%s) validated=%s"
                  % (r["entry"], r["fetch_site"], r["use_site"], r["use"], r["validated"]))

    idx_hits = []
    if args.index:
        idx_hits = analyse_indices(base, blob, entries, sites)
        unval = [r for r in idx_hits if not r["validated"]]
        print("\nUSER-INDEX stores (copyin-fetched index drives a store address): %d  UNVALIDATED: %d"
              % (len(idx_hits), len(unval)))
        for r in unval[:args.top]:
            print("   UNVALIDATED entry %s fetch %s store %s  %s"
                  % (r["entry"], r["fetch_site"], r["store"], r["store_ins"]))
        for r in [x for x in idx_hits if x["validated"]][:args.top]:
            print("   validated   entry %s fetch %s store %s  %s"
                  % (r["entry"], r["fetch_site"], r["store"], r["store_ins"]))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        json.dump({"rows": rows, "length_deps": deps, "index_stores": idx_hits,
                   "exact": [[e, k, s] for e, k, s in exact],
                   "field": [[e, a, s] for e, a, s in field]},
                  open(args.json, "w"), indent=1)
        print("\nwrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
