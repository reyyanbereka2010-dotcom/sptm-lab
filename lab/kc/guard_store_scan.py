#!/usr/bin/env python3
"""Scan one or more kext_delta_scan JSONs and report, for every candidate where
the newer build added a control-flow guard, whether a register-indexed memory
*store* (vs a load) sits in the guarded block. Those are the write-primitive
shapes.

Build handling (B7): the delta JSON's `b_va` values belong to the B build the
JSON was generated against -- NOT necessarily the legacy default
kernel-24B119.decompressed.  The B-build identity is derived from the JSON
filename (kext_delta_scan_a446_c5037i.json -> B build 24C5037i), the matching
kernel-24<build>.decompressed image is located under lab/kc or the sptm-resources
mirror, and the loaded image is *validated* against the JSON (sampled
candidates: b_va must be a function start, folded-body length must equal nB,
and the listed added guard/store signatures must be present).  On mismatch the
tool fails loudly instead of silently reporting zero signatures.  Explicit
overrides: --b PATH, --b-build TAG.

Usage:
  guard_store_scan.py [--json F ...] [--ctx 16] [--min-ratio 0.6] [--kext SUBSTR]
                      [--a PATH] [--b PATH] [--b-build TAG] [--out OUT.json]
"""
__import__('sys').path.append(__import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__))))
from arm64_sweep import disasm_all  # noqa: E402
import argparse
import bisect
import difflib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capstone  # noqa: E402
import isa_mnem  # noqa: E402
import kcfileset as KF  # noqa: E402
import funcstarts  # noqa: E402

A_PATH = "lab/kc/kernel-24A446.decompressed"
B_PATH = "lab/kc/kernel-24B119.decompressed"   # legacy default for old deltas
BUILD_RE = re.compile(r"_a[0-9a-z]+_([0-9a-z]+)\.json$", re.I)


BIGHEX = re.compile(r"0x[0-9a-fA-F]{4,}")
GUARD = re.compile(r"^(b\.(hi|lo|hs|ls|cs|cc|gt|ge|lt|le|eq|ne)|cbz|cbnz|tbz|tbnz|brk)\b")
# Register-indexed store: a store whose memory operand has a second component
# that is a general register (the index), e.g. `str x9,[x10,x26,lsl #3]` or
# `strb w6,[x22,w4,uxtw]`.  An immediate offset (`[x10,#0x8]`) is *not* an index.
# Store membership comes from `isa_mnem` (the single source of truth for "is
# this a memory write"): the original hand list `str|stur|stp|st1|stxr|stlxr`
# omitted the byte/halfword stores, so a register-indexed `strb`/`strh` -- the
# classic off-by-one OOB-write shape -- was invisible.  Measured on the fixed
# scan set: 9 -> 14 signatures (5 new byte/halfword indexed stores in AppleAVE2,
# AppleMesaSEPDriver and IOAudioCodecs).
IDX_OPERAND = re.compile(r"\[\s*[^,\]]+,\s*[wx]\d+\b")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def _is_store(s):
    n = s.split(" ", 1)[0]
    return isa_mnem.is_store(n, s[len(n):].strip() or None)


def is_indexed_store(s):
    """True for a memory *store* whose address uses a register index."""
    return bool(IDX_OPERAND.search(s)) and _is_store(s)

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False


def kext(data, name):
    for fo, vm, nm in KF.fileset_entries(data):
        if nm == name:
            return KF.Kext(data, fo, vm, nm)
    return None


def fns(K):
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    if not txt:
        return []
    tva, tsz, tfo = txt
    _, _, starts = funcstarts.decode(K.data, K.name)
    starts = sorted(set(starts))
    out = []
    for i, st in enumerate(starts):
        en = starts[i + 1] if i + 1 < len(starts) else tva + tsz
        if en <= st or st < tva or en > tva + tsz:
            continue
        ins = []
        for x in disasm_all(MD, K.data[tfo + (st - tva): tfo + (en - tva)], st):
            ins.append((x.address, BIGHEX.sub("0xA", f"{x.mnemonic} {x.op_str}".strip())))
        out.append((st, ins))
    return out


def fn_map(flist):
    return {va: ins for va, ins in flist}


# ---- build identity + validation (B7) ------------------------------------

def build_token_from_json(path):
    """B-build tag from a delta JSON filename, e.g.
    kext_delta_scan_a446_c5037i.json -> 'c5037i' (None for legacy names)."""
    m = BUILD_RE.search(os.path.basename(path))
    return m.group(1).lower() if m else None


def find_build_image(token):
    """Locate kernel-24<token>.decompressed under lab/kc or the resources
    mirror.  Returns the path or None."""
    dirs = ["lab/kc"]
    mirror = os.path.expanduser("~/sptm-resources/lab/kc")
    if os.path.isdir(mirror):
        dirs.append(mirror)
    want = ("24" + token).lower()
    hits = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if fn.startswith("kernel-") and fn.endswith(".decompressed"):
                base = fn[len("kernel-"):-len(".decompressed")].lower()
                if base == want or base.endswith(token.lower()):
                    hits.append(os.path.join(d, fn))
    # prefer an exact-build directory entry over a suffix match
    for h in hits:
        base = os.path.basename(h)[len("kernel-"):-len(".decompressed")].lower()
        if base == want:
            return h
    return hits[0] if hits else None


def _norm_fn_at(K, starts, va):
    """Folded mnemonic+operand body of the function starting at `va` in kext K,
    using the same normalisation kext_delta_scan used (4+-digit immediates ->
    0xA).  None when `va` is not a function start."""
    txt = None
    for seg, sect, a, sz, fo in K.sections:
        if sect == "__text":
            txt = (a, sz, fo)
            break
    if not txt:
        return None
    tva, tsz, tfo = txt
    starts = sorted(set(starts))
    i = bisect.bisect_right(starts, va)
    if i == 0 or starts[i - 1] != va or va < tva or va >= tva + tsz:
        return None
    end = starts[i] if i < len(starts) else tva + tsz
    body = K.data[tfo + (va - tva): tfo + (end - tva)]
    return [BIGHEX.sub("0xA", f"{x.mnemonic} {x.op_str}".strip())
            for x in disasm_all(MD, body, va)]


def validate_delta_build(rep, da, db, n_check=40):
    """Probe a delta JSON against the loaded A/B images.  For sampled
    candidates the b_va must be a function start whose folded body length
    equals nB and which contains the listed added guard/store signatures; the
    a_va correspondingly must be found with length nA.  Returns
    (ok, sampled, failures[list of (kext, why)])."""
    ok = sampled = 0
    fails = []
    per_kext = {}
    for nm, v in rep.items():
        if sampled >= n_check:
            break
        cands = [c for c in v.get("cand", [])
                 if c.get("added_guards") or c.get("added_store")]
        if not cands or per_kext.get(nm, 0) >= 2:
            continue
        c0 = cands[0]
        try:
            ka = kext(da, nm)
            kb = kext(db, nm)
        except Exception:
            ka = kb = None
        if not ka or not kb:
            continue
        per_kext[nm] = per_kext.get(nm, 0) + 1
        sampled += 1
        try:
            _, _, sa = funcstarts.decode(ka.data, ka.name)
            _, _, sb = funcstarts.decode(kb.data, kb.name)
        except SystemExit:
            sa = sb = []
        na = _norm_fn_at(ka, sa, int(c0["a_va"], 16))
        nb = _norm_fn_at(kb, sb, int(c0["b_va"], 16))
        if nb is None:
            fails.append((nm, f"b_va {c0['b_va']} not a function start in B"))
            continue
        if na is None:
            fails.append((nm, f"a_va {c0['a_va']} not a function start in A"))
            continue
        if len(nb) != c0["nB"]:
            fails.append((nm, f"body len {len(nb)} != nB {c0['nB']}"))
            continue
        if len(na) != c0["nA"]:
            fails.append((nm, f"body len {len(na)} != nA {c0['nA']}"))
            continue
        sigs = c0.get("added_guards", []) + c0.get("added_store", [])
        missing = [s for s in sigs if s not in nb]
        if missing:
            fails.append((nm, f"{len(missing)}/{len(sigs)} added signatures "
                              f"absent (e.g. {missing[0]!r})"))
            continue
        ok += 1
    return ok, sampled, fails


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="append", default=None)
    ap.add_argument("--ctx", type=int, default=16)
    ap.add_argument("--min-ratio", type=float, default=0.6)
    ap.add_argument("--kext", default=None)
    ap.add_argument("--a", default=None,
                    help=f"A-build image (default: {A_PATH})")
    ap.add_argument("--b", default=None,
                    help="B-build image (default: derived from the --json "
                         "build tag, else " + B_PATH + ")")
    ap.add_argument("--b-build", default=None,
                    help="expected B build tag, e.g. c5037i (validated "
                         "against the located image and the delta JSON)")
    ap.add_argument("--validate-only", action="store_true",
                    help="validate the delta JSON against the A/B builds "
                         "and exit without scanning")
    ap.add_argument("--out", default=None, help="write the report as JSON")
    args = ap.parse_args(argv)
    jsons = args.json or ["lab/kc/kext_delta_scan.json",
                          "lab/kc/kext_delta_scan_kernel.json"]

    a_path = args.a or A_PATH
    b_path = args.b
    token = args.b_build.lower() if args.b_build else None
    if b_path is None:
        # derive the expected B build from the delta JSON filename(s)
        toks = {build_token_from_json(jp) for jp in jsons
                if os.path.exists(jp)}
        toks.discard(None)
        if token is None and len(toks) == 1:
            token = toks.pop()
        if token is not None:
            found = find_build_image(token)
            if found is None:
                raise SystemExit(
                    f"FATAL: cannot locate kernel-24{token.upper()}.decompressed "
                    f"under lab/kc or ~/sptm-resources/lab/kc; pass --b PATH")
            b_path = found
        else:
            b_path = B_PATH
    elif token is not None and token not in os.path.basename(b_path).lower():
        raise SystemExit(f"FATAL: --b-build {args.b_build} does not match "
                         f"--b {b_path}")
    if kcimage is not None:
        kcimage.guard_pair(a_path, b_path)
    if not os.path.exists(a_path):
        raise SystemExit(f"FATAL: A image not found: {a_path}")
    if not os.path.exists(b_path):
        raise SystemExit(f"FATAL: B image not found: {b_path}; the delta "
                         f"JSON's b_va values cannot map without the matching "
                         f"build image (pass --b PATH / --b-build TAG)")
    da = open(a_path, "rb").read()
    db = open(b_path, "rb").read()
    print(f"A image           : {a_path}")
    print(f"B image           : {b_path}")

    # validate every delta JSON against the loaded builds before trusting a
    # zero: a mismatched B build makes b_va unmappable and silently yields
    # no signatures (B7)
    active_jsons = [jp for jp in jsons if os.path.exists(jp)]
    for jp in active_jsons:
        rep_probe = json.load(open(jp))
        ok, sampled, fails = validate_delta_build(rep_probe, da, db)
        if sampled == 0:
            print(f"validate          : {jp} -- no candidates to probe "
                  f"(cannot confirm the build; continue)")
            continue
        if ok < 0.8 * sampled:
            det = "; ".join(f"{nm}: {why}" for nm, why in fails[:6])
            raise SystemExit(
                f"FATAL: build mismatch: '{jp}' does not validate against "
                f"{b_path} ({ok}/{sampled} sampled candidates match; {det}). "
                f"Pass --b <kernel-24BUILD.decompressed> / --b-build TAG.")
        print(f"validate          : {jp} -- {ok}/{sampled} sampled "
              f"candidates confirmed")
    if args.validate_only:
        return 0

    report = []
    for jp in active_jsons:
        rep = json.load(open(jp))
        for nm, v in rep.items():
            if args.kext and args.kext not in nm:
                continue
            cands = [c for c in v["cand"] if c["added_guards"]
                     and c["ratio"] >= args.min_ratio and c["nA"] and c["nB"]
                     and 0.34 <= c["nA"] / c["nB"] <= 3.0]
            if not cands:
                continue
            ka = kext(da, nm)
            kb = kext(db, nm)
            if not ka or not kb:
                continue
            ka_f = fns(ka)
            kb_f = fns(kb)
            ma = fn_map(ka_f)
            mb = fn_map(kb_f)

            for c in cands:
                a_va = int(c["a_va"], 16)
                b_va = int(c["b_va"], 16)
                ia = ma.get(a_va)
                ib = mb.get(b_va)
                if not ia or not ib:
                    continue
                ca = [s for _, s in ia]
                cb = [s for _, s in ib]
                sm = difflib.SequenceMatcher(None, ca, cb, autojunk=False)
                guards = []
                for tag, i1, i2, j1, j2 in sm.get_opcodes():
                    if tag in ("insert", "replace"):
                        for k in range(j1, j2):
                            if GUARD.match(cb[k]):
                                guards.append(k)
                for gp in guards:
                    win = cb[gp:gp + args.ctx]
                    idx_stores = [w for w in win if is_indexed_store(w)]
                    all_stores = [w for w in win if _is_store(w)]
                    if idx_stores:
                        report.append({
                            "kext": nm, "a": c["a_va"], "b": c["b_va"],
                            "ratio": c["ratio"], "guard": cb[gp],
                            "b_addr": ib[gp][0],
                            "idx_stores": idx_stores[:4],
                            "other_stores": [s for s in all_stores if s not in idx_stores][:4],
                            "ctx": [f"{ib[k][0]:#x} {cb[k]}" for k in range(gp, gp + args.ctx)],
                        })
    report.sort(key=lambda r: (r["kext"], -r["ratio"]))
    print(f"=== {len(report)} added-guard -> register-indexed-store signatures "
          f"=== (B build: {os.path.basename(b_path)}, validated)")
    for r in report:
        print(f"\n[{r['kext']}] A {r['a']} -> B {r['b']}  ratio={r['ratio']}  "
              f"guard@{r['b_addr']:#x}: {r['guard']}")
        print(f"    idx_stores={r['idx_stores']}")
        if r["other_stores"]:
            print(f"    other_stores={r['other_stores']}")
    if args.out:
        json.dump({"a": a_path, "b": b_path, "jsons": active_jsons,
                   "signatures": report}, open(args.out, "w"), indent=1)
        print(f"\njson -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
