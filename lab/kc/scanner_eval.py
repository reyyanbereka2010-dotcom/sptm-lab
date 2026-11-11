#!/usr/bin/env python3
"""Score the A/B delta scanner family against the hand-labelled corpus.

Reads `results/scanner_eval_2026-11-10/corpus.json` (independently labelled
vulnerable/patched and control functions) plus captured runner output from each
scanner, and reports four measurements per scanner:

  1. fix localization     -- did the scanner put the changed function in its
                             candidate/localized set at all?
  2. mechanism class      -- did it name the security-relevant change type?
  3. false positives      -- did it flag a control (identical or non-fix) as a
                             changed/fix-shaped function?
  4. false negatives      -- did it miss a documented fix?

The corpus is tiny (12 functions), so results are reported per function, not as
a detection rate.

Usage:
  scanner_eval.py [--dir results/scanner_eval_2026-11-10]
                  [--corpus CORPUS.json] [--json OUT.json]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                           "results/scanner_eval_2026-11-10")

# --- line parsers for stdout-only scanners ------------------------------------
RE_BLINDED = re.compile(r"^### \[(?P<kext>[^\]]+)\]\s+A (?P<a>0x[0-9a-fA-F]+) "
                        r"-> B (?P<b>0x[0-9a-fA-F]+)")
RE_GUARD = re.compile(r"^\[(?P<kext>[^\]]+)\]\s+A (?P<a>0x[0-9a-fA-F]+) "
                      r"-> B (?P<b>0x[0-9a-fA-F]+)")
RE_CRISP = re.compile(r"^##### \[(?P<kext>[^\]]+)\]\s+A (?P<a>0x[0-9a-fA-F]+) "
                      r"-> B (?P<b>0x[0-9a-fA-F]+)")


def read_line_vAs(paths, rx):
    """Return {a_va:int -> (kext, b_va:int, rawline)} from stdout captures."""
    out = {}
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        with open(p, "r", errors="replace") as fh:
            for ln in fh:
                m = rx.match(ln)
                if not m:
                    continue
                out[int(m.group("a"), 16)] = (m.group("kext"),
                                              int(m.group("b"), 16), ln.strip())
    return out


def load_json(path):
    if not path or not os.path.exists(path):
        return None
    return json.load(open(path))


def flatten_kext_scan(*paths):
    """Merge kext_delta_scan JSON(s) into {a_va:int -> cand record}."""
    out = {}
    for p in paths:
        rep = load_json(p)
        if not rep:
            continue
        for nm, v in rep.items():
            for c in v.get("cand", []):
                out[int(c["a_va"], 16)] = dict(c, kext=nm)
    return out


def index_matrix(path):
    rows = load_json(path) or []
    return {r["ios_a"]: r for r in rows}


class Tool:
    """A scanner under evaluation."""

    def __init__(self, key, kind, label, scope, localized, klass=None,
                 fixflag=None, note=""):
        self.key = key
        self.kind = kind
        self.label = label
        self.scope = scope          # which corpus entries it can see
        self._localized = localized  # set of a_va that are localized
        self._klass = klass          # {a_va -> class string} or None
        self._fixflag = fixflag      # set of a_va flagged fix-shaped
        self.note = note

    def localized(self, ava):
        return ava in self._localized

    def klass(self, ava):
        return self._klass.get(ava) if self._klass else None

    def fix_shaped(self, ava):
        return ava in self._fixflag

    def applies(self, entry):
        return self.scope == "all" or entry["image"] == self.scope


def build_tools(d):
    tools = []

    # --- kext_delta_scan (guard-shape delta) ---------------------------------
    kscan = flatten_kext_scan(os.path.join(d, "kext_delta_scan.json"),
                              os.path.join(d, "kext_delta_scan_kernel.json"))
    kscan_fix = {va for va, c in kscan.items() if c.get("added_ub")}
    tools.append(Tool(
        "kext_delta_scan", "delta", "kext_delta_scan.py",
        scope="all", localized=set(kscan),
        klass={va: ("unsigned-bound" if c.get("added_ub")
                    else c.get("signal", "guard"))
               for va, c in kscan.items()},
        fixflag=kscan_fix,
        note="candidate = changed function that gained >=1 control-flow guard "
             "(incl. tbz/tbnz/cbz/cbnz/brk) or a small near-identical change "
             "that adds a state-flag store (byte/halfword to a non-stack "
             "field); fix-signal = an added unsigned bound branch "
             "(b.hi/lo/hs/ls/cs/cc)."))

    # --- blinded_scan --------------------------------------------------------
    blind = read_line_vAs([os.path.join(d, "blinded_IOSurface.txt"),
                           os.path.join(d, "blinded_kernel.txt")], RE_BLINDED)
    tools.append(Tool(
        "blinded_scan", "delta", "blinded_scan.py",
        scope="all", localized=set(blind),
        klass={va: "check-triple" for va in blind},
        fixflag=set(blind),
        note="candidate = added `ldr R,[R,#imm]` + cmp + branch; register-blind."))

    # --- guard_store_scan ----------------------------------------------------
    guard = read_line_vAs([os.path.join(d, "guard_IOSurface.txt"),
                           os.path.join(d, "guard_kernel.txt")], RE_GUARD)
    tools.append(Tool(
        "guard_store_scan", "delta", "guard_store_scan.py",
        scope="all", localized=set(guard),
        klass={va: "guard+idx-store" for va in guard},
        fixflag=set(guard),
        note="candidate = added guard with a register-indexed *store* in the "
             "guarded window (write-primitive shape)."))

    # --- crisp_fixes ---------------------------------------------------------
    crisp = read_line_vAs([os.path.join(d, "crisp_IOSurface.txt"),
                           os.path.join(d, "crisp_kernel.txt")], RE_CRISP)
    tools.append(Tool(
        "crisp_fixes", "delta", "crisp_fixes.py",
        scope="all", localized=set(crisp),
        klass={va: "near-identical" for va in crisp},
        fixflag=set(crisp),
        note="candidate = near-identical changed pair (ratio>=0.88, <=14 changed "
             "insns). Localization tool; makes no mechanism claim."))

    # --- candidate_matrix ----------------------------------------------------
    mat = index_matrix(os.path.join(d, "candidate_matrix.json"))
    tools.append(Tool(
        "candidate_matrix", "delta", "candidate_matrix.py",
        scope="kernel", localized=set(mat),
        klass={va: (r.get("klass") or "?") for va, r in mat.items()},
        fixflag={va for va, r in mat.items()
                 if r.get("klass") in ("bounds", "lifetime")},
        note="candidate = every changed core-kernel pair; class in "
             "{lifetime, behavioral, bounds, codegen, unknown}. core-kernel "
             "(com.apple.kernel) only."))

    # --- candidate_triage ----------------------------------------------------
    tri = index_matrix(os.path.join(d, "candidate_triage.json"))
    tools.append(Tool(
        "candidate_triage", "delta", "candidate_triage.py",
        scope="kernel", localized=set(tri),
        klass={va: (r.get("verdict") or "?") for va, r in tri.items()},
        fixflag={va for va, r in tri.items() if r.get("verdict") == "plausible"},
        note="adds verdict + CVE attribution over candidate_matrix. 'plausible' "
             "= cannot be excluded as a UAF fix."))

    # --- patch_hunt (kext-level) --------------------------------------------
    ph = load_json(os.path.join(d, "patch_hunt.json")) or {"rows": []}
    ph_rows = {r["kext"]: r for r in ph.get("rows", [])}
    # kext-level: the "localized" question is whether the fix's kext is ranked
    # surgical. Represent it as a synthetic per-kext lookup at evaluation time.
    tools.append(Tool(
        "patch_hunt", "kext-delta", "patch_hunt.py",
        scope="all", localized=set(), klass={}, fixflag=set(),
        note="kext-level: ranks whole kexts by how few functions changed "
             "(canon_insns hashing). Cannot localize a function; evaluated on "
             "the fix kext's rank/similarity."))
    # stash rows on the tool object
    tools[-1]._kext_rows = ph_rows
    return tools


def ph_rank(rows, kext, min_funcs=20):
    """Rank of a kext among the 'surgical' worklist (1 = most surgical)."""
    ok = [r for r in rows.values()
          if r.get("status") == "ok"
          and max(r["funcs_old"], r["funcs_new"]) >= min_funcs]
    ok.sort(key=lambda r: (r["changed_total"], -r["similarity"]))
    for i, r in enumerate(ok, 1):
        if r["kext"] == kext:
            return i, len(ok), r
    return None, len(ok), rows.get(kext)


def mech_verdict(tool, entry, ava):
    """Return a short mechanism verdict for a localized positive."""
    got = tool.klass(ava)
    exp = entry["expected_mechanism"]
    if tool.key == "kext_delta_scan":
        return "ok(bounds)" if got == "unsigned-bound" and exp == "bounds" \
            else "miss(%s)" % got
    if tool.key == "candidate_matrix":
        return "ok(%s)" % got if got == exp else "miss(%s vs %s)" % (got, exp)
    if tool.key == "candidate_triage":
        r = tri_row_for(tool, ava)
        attr = (r or {}).get("attribution") or "-"
        return "klass=%s/v=%s/attr=%s" % (got, (r or {}).get("verdict"), attr)
    return "n/a(%s)" % got


_TRI_ROWS = {}


def tri_row_for(tool, ava):
    return _TRI_ROWS.get(ava)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=DEFAULT_DIR)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)

    corpus = json.load(open(args.corpus or os.path.join(args.dir, "corpus.json")))
    entries = corpus["entries"]
    _TRI_ROWS.update(index_matrix(os.path.join(args.dir, "candidate_triage.json")))
    tools = build_tools(args.dir)

    pos = [e for e in entries if e["label"] == "fix"]
    neg_id = [e for e in entries if e["label"] == "negative-identical"]
    neg_uc = [e for e in entries if e["label"] == "negative-unrelated-changed"]
    negs = neg_id + neg_uc

    lines = []
    W = lines.append
    W("# Scanner evaluation — per-function results")
    W("")
    W("Corpus: %d positives (documented fixes) + %d negatives "
      "(%d identical, %d changed-non-fix)." %
      (len(pos), len(negs), len(neg_id), len(neg_uc)))
    W("")

    # ---- per-tool summary --------------------------------------------------
    W("## Per-scanner summary")
    W("")
    W("| scanner | scope | positives localized | mechanism correct | "
      "identical neg FP | changed-non-fix FP | changed-non-fix localized |")
    W("|---|---|---|---|---|---|---|")
    scorecard = {}
    for t in tools:
        if t.key == "patch_hunt":
            continue
        p_hit = [e for e in pos if t.applies(e) and t.localized(int(e["a_va"], 16))]
        p_seen = [e for e in pos if t.applies(e)]
        mech_ok = 0
        for e in p_hit:
            mv = mech_verdict(t, e, int(e["a_va"], 16))
            if mv.startswith("ok"):
                mech_ok += 1
        fp_i = [e for e in neg_id if t.applies(e) and t.fix_shaped(int(e["a_va"], 16))]
        fp_u = [e for e in neg_uc if t.applies(e) and t.fix_shaped(int(e["a_va"], 16))]
        loc_i = [e for e in neg_id if t.applies(e) and t.localized(int(e["a_va"], 16))]
        loc_u = [e for e in neg_uc if t.applies(e) and t.localized(int(e["a_va"], 16))]
        W("| %s | %s | %d/%d | %d/%d | %d | %d | %d/%d |" %
          (t.label, t.scope, len(p_hit), len(p_seen), mech_ok, len(p_hit),
           len(fp_i), len(fp_u), len(loc_u), len(neg_uc)))
        scorecard[t.key] = {
            "scope": t.scope,
            "positives_applicable": len(p_seen),
            "positives_localized": [e["id"] for e in p_hit],
            "positives_missed": [e["id"] for e in p_seen if e not in p_hit],
            "mechanism_correct": mech_ok,
            "fp_identical_flagged_fix": [e["id"] for e in fp_i],
            "fp_identical_localized": [e["id"] for e in loc_i],
            "fp_changed_nonfix_flagged_fix": [e["id"] for e in fp_u],
            "changed_nonfix_localized": [e["id"] for e in loc_u],
        }
    W("")

    # ---- per-function detail ----------------------------------------------
    W("## Per-function detail")
    W("")
    hdr = ["function", "label", "expected"]
    for t in tools:
        hdr.append(t.key)
    W("| " + " | ".join(hdr) + " |")
    W("|" + "---|" * len(hdr))
    detail = []
    for e in entries:
        ava = int(e["a_va"], 16)
        row = [e["id"], e["label"].replace("negative-", "neg-"),
               e["expected_mechanism"] or "-"]
        rec = {"id": e["id"], "label": e["label"],
               "expected_mechanism": e["expected_mechanism"], "tools": {}}
        for t in tools:
            if not t.applies(e):
                cell = "·"
            elif t.key == "patch_hunt":
                rk, tot, r = ph_rank(t._kext_rows, e["kext"])
                if r is None:
                    cell = "missing"
                else:
                    cell = "rank%d/%d chg%d sim%.2f" % (
                        rk, tot, r["changed_total"], r["similarity"])
            else:
                loc = t.localized(ava)
                if not loc:
                    cell = "—"
                else:
                    fx = "F" if t.fix_shaped(ava) else "c"
                    cell = "LOC(%s)" % fx
                    if e["label"] == "fix":
                        cell += " " + mech_verdict(t, e, ava)
            row.append(cell)
            rec["tools"][t.key] = cell
        W("| " + " | ".join(row) + " |")
        detail.append(rec)
    W("")

    # ---- false negatives / positives --------------------------------------
    W("## False negatives (documented fixes missed)")
    W("")
    for t in tools:
        if t.key == "patch_hunt":
            continue
        miss = [e["id"] for e in pos if t.applies(e)
                and not t.localized(int(e["a_va"], 16))]
        W("- **%s**: %s" % (t.label, ", ".join(miss) if miss else "none"))
    W("")

    W("## False positives (controls flagged)")
    W("")
    for t in tools:
        if t.key == "patch_hunt":
            continue
        fpi = [e["id"] for e in negs if t.applies(e)
               and t.fix_shaped(int(e["a_va"], 16))]
        W("- **%s** flagged-fix: %s" % (t.label,
                                        ", ".join(fpi) if fpi else "none"))
    W("")

    # ---- patch_hunt kext-level --------------------------------------------
    W("## patch_hunt (kext-level)")
    W("")
    pht = tools[-1]
    for kext in ("com.apple.iokit.IOSurface", "com.apple.kernel"):
        rk, tot, r = ph_rank(pht._kext_rows, kext)
        if r is None:
            W("- %s: not in output" % kext)
        else:
            W("- **%s**: rank %s/%d, changed_total=%d, similarity=%.4f "
              "(fixes are not surgical at kext granularity because the relink "
              "churns most functions)." %
              (kext, rk, tot, r["changed_total"], r["similarity"]))
    W("")

    # ---- notes -------------------------------------------------------------
    W("## Scanner notes")
    W("")
    for t in tools:
        W("- **%s** — %s" % (t.label, t.note))

    text = "\n".join(lines) + "\n"
    sys.stdout.write(text)
    if args.json:
        json.dump({
            "corpus": os.path.join(args.dir, "corpus.json"),
            "positives": [e["id"] for e in pos],
            "negatives_identical": [e["id"] for e in neg_id],
            "negatives_changed_nonfix": [e["id"] for e in neg_uc],
            "scorecard": scorecard,
            "detail": detail,
        }, open(args.json, "w"), indent=1)
        sys.stderr.write("[written %s]\n" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
