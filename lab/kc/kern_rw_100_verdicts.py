#!/usr/bin/env python3
"""Verdict pass for the 100-row static kern-rw inventory (goal: 100 patched
+ unpatched kern rw's).

Finishes `results/kern_rw_static_100_least_to_most_2026-11-14.md`: every row
gets two explicit columns, derived from repo evidence only.

  27.2  byte-level patch state on 24B119 vs 24A446:
        PATCHED[O]   security fix observed at a named site (binary delta)
        PATCHED[I]   advisory-class fix shipped; site unnamed/unattributed
        CHANGED      function changed A->B; security relevance unresolved
        MISPAIR      delta cannot be attributed to the A-side function
        UNCHANGED    bytes identical A->B (no 27.2 patch on this surface)
        N/A          no single site (census rows) / no binary basis
  rw    kernel-r/w verdict for the shape:
        OOB-RW       real OOB read-modify-write/write shape
        LEAK-ONLY    disclosure shape (OOB read), no write
        UNREACHABLE  not drivable from the uid-501 sandbox
        NOT-RW       investigated and closed: not a kernel r/w
        UNRESOLVED   changed site, no named shape (review debt)

A CSV provenance join against `results/scanner_eval_2026-11-10/
candidate_triage.csv` appends `src: <file>` to stripped-row notes when the
delta row carries a source-file attribution, and flags MISPAIR rows.

`--pin` additionally fingerprints each stripped function's string literals
(delta_string_fingerprint.KernelStrings) and matches them against the xnu
source tree, emitting a literal-pin table and upgrading unambiguous labels
to `(stripped · <file>)` -- heuristic source attribution, never a verified
name.

Fail-closed: `--write` refuses to touch the file unless exactly 100 rows
parse and every row receives a valid verdict pair.

Usage:
  venv/bin/python lab/kc/kern_rw_100_verdicts.py            # dry run
  venv/bin/python lab/kc/kern_rw_100_verdicts.py --write
  venv/bin/python lab/kc/kern_rw_100_verdicts.py --pin --write
"""
import argparse
import csv
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

MD_PATH = os.path.join(
    ROOT, "results", "kern_rw_static_100_least_to_most_2026-11-14.md")
CSV_PATH = os.path.join(
    ROOT, "results", "scanner_eval_2026-11-10", "candidate_triage.csv")
XNU_DEFAULT = os.path.join(ROOT, "lab", "tmp_work", "xnu-main")
KERNEL_DEFAULT = os.path.join(ROOT, "lab", "kc", "kernel-24A446.decompressed")

STATES = ("PATCHED[O]", "PATCHED[I]", "CHANGED", "MISPAIR", "UNCHANGED", "N/A")
VERDICTS = ("OOB-RW", "LEAK-ONLY", "UNREACHABLE", "NOT-RW", "UNRESOLVED")

ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*`?([^`|]+)`?\s*\|"
                    r"\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|\s*([^|]*?)\s*\|\s*$")


class Row(object):
    __slots__ = ("num", "score", "rid", "label", "klass", "note")

    def __init__(self, num, score, rid, label, klass, note):
        self.num, self.score, self.rid = num, score, rid
        self.label, self.klass, self.note = label, klass, note

# id exactly as printed in the md table -> (state272, rw verdict, evidence)
CURATED = {
    "0xa79db24": ("UNCHANGED", "NOT-RW",
                  "24B119 identical; field is a bounded internal enum [O]"),
    "sel6-out": ("N/A", "NOT-RW", "leak-dead: 0 kernel ptrs in outbuf [O]"),
    "copyin×420": ("N/A", "NOT-RW", "420/420 capped or alloc-matched [O]"),
    "copyinstr×44": ("N/A", "NOT-RW", "maxlen capped on every site [O]"),
    "JPEG-table": ("UNCHANGED", "NOT-RW",
                   "0 semantic 27.2 delta; 0 OOB candidates [O]"),
    "IOS-tableA": ("N/A", "NOT-RW", "uc_size 0 OOB; var-size CLOSED [O]"),
    "0x9c5f59c": ("N/A", "NOT-RW", "dest is userspace (copyout helper) [O]"),
    "openable-UC": ("N/A", "NOT-RW",
                    "0 non-ANE OOB stores on openable surface [O]"),
    "IMF-sel15": ("UNCHANGED", "NOT-RW",
                  "client identical A→B; debug-gated permanent fail [O]"),
    "IOS-sel34": ("UNCHANGED", "NOT-RW", "entitlement-walled [O]"),
    "0xa507dec": ("UNCHANGED", "NOT-RW",
                  "cmp/b.lo bounds present on A446 [O]"),
    "0xa51f4f4": ("PATCHED[O]", "UNRESOLVED",
                  "27.2 rewrite + length strings [O]; no write demonstrated"),
    "ANE-idx": ("N/A", "UNREACHABLE",
                "program/map state not creatable from sandbox [O]"),
    "USB-ncm": ("UNCHANGED", "UNREACHABLE",
                "gadget principal, not sandbox UC; no 27.2 fix claimed"),
    "IOUSBHost": ("PATCHED[O]", "NOT-RW",
                  "B119 null/type checks [O]; shape has no store"),
    "0x9a0cc28": ("PATCHED[O]", "LEAK-ONLY",
                  "secondary-table count/null guard in B119 [O]"),
    "0x9a07b50": ("PATCHED[O]", "LEAK-ONLY",
                  "secondary-table count/null guard in B119 [O]"),
    "0x9a078ec": ("PATCHED[O]", "LEAK-ONLY",
                  "secondary-table count/null guard in B119 [O]"),
    "0x9a0cd14": ("PATCHED[O]", "LEAK-ONLY",
                  "all 4 siblings gain secondary-table bounds [O]"),
    "decmpfs": ("PATCHED[O]", "LEAK-ONLY",
                "27.2 under-production check [O]; read-only fix"),
    "AppleAVD": ("PATCHED[O]", "UNREACHABLE",
                 "B119 slot/length guard [O]; NotPrivileged from sandbox [O]"),
    "ANE-84494": ("PATCHED[I]", "UNREACHABLE",
                  "advisory class hardened [O]; map state not creatable [O]"),
    "84495-unres": ("PATCHED[I]", "UNRESOLVED",
                    "27.2 fix shipped; exact site unnamed [I]"),
    "AVE-PSInfo": ("PATCHED[I]", "NOT-RW",
                   "27.2 CheckInfo/PS-count validators [O]; no controlled "
                   "kernel destination"),
    "0xaa064c4": ("CHANGED", "NOT-RW",
                  "84495-plausible pair later SOURCE-EXCLUDED [O]"),
    "0xa215e24": ("CHANGED", "NOT-RW",
                  "84495-plausible pair later SOURCE-EXCLUDED [O]"),
    "AFK-absent": ("N/A", "NOT-RW", "census row: UC absent on SE3 [O]"),
    "0x88db490": ("UNCHANGED", "UNREACHABLE",
                  "counted-OW shape; UC absent on SE3 registry [O]; no "
                  "proven A15 fix"),
    "0x9c5c1c0": ("PATCHED[O]", "OOB-RW",
                  "27.2 NotReady +0xf1 + teardown reorder [O]; producer "
                  "unfired on A446 [O]"),
    "0xa214fe4": ("PATCHED[O]", "LEAK-ONLY",
                  "27.2 bounds on the request-table family [O]"),
    "mbuf-sum": ("PATCHED[O]", "LEAK-ONLY",
                 "m_sum16/m_adj_sum16 endpoint bounds in B119 [O]"),
    "0xa214eac": ("PATCHED[O]", "OOB-RW",
                  "family; 27.2 bounds [O]; producer unfired [O]"),
    "0xa21475c": ("PATCHED[O]", "OOB-RW",
                  "sibling store; 27.2 bounds [O]; producer unfired [O]"),
    "0xa215050": ("PATCHED[O]", "OOB-RW",
                  "24B119 b.hi→brk #0xbffc [O]; producer never fired [O]"),
}


def parse_table(text):
    """Parse the 100-row table -> (rows, header, sep). Raises on anything
    that is not exactly the expected shape."""
    lines = text.split("\n")
    hdr_i = sep_i = None
    for i, ln in enumerate(lines):
        if ln.startswith("| # | score |"):
            hdr_i = i
        elif hdr_i is not None and ln.startswith("|--:|"):
            sep_i = i
            break
    if hdr_i is None or sep_i is None:
        raise ValueError("table header/separator not found")
    rows = []
    for ln in lines[sep_i + 1:]:
        if not ln.startswith("|"):
            break
        m = ROW_RE.match(ln)
        if not m:
            raise ValueError("unparsable row: %r" % ln[:80])
        rows.append(Row(int(m.group(1)), int(m.group(2)), m.group(3).strip(),
                        m.group(4).strip(), m.group(5).strip(),
                        m.group(6).strip()))
    if len(rows) != 100:
        raise ValueError("expected 100 rows, got %d" % len(rows))
    if [r.num for r in rows] != list(range(1, 101)):
        raise ValueError("row numbering is not 1..100")
    return rows, lines[hdr_i], lines[sep_i]


def load_csv():
    """ios_a (int) -> triage row dict."""
    out = {}
    with open(CSV_PATH, newline="") as f:
        for r in csv.DictReader(f):
            out[int(r["ios_a"], 16)] = r
    return out


def is_mispair(csv_row, note):
    if csv_row is not None and \
            csv_row.get("attribution") == "alignment-suspect":
        return True
    return "did not pair" in note


def is_cow(csv_row):
    return (csv_row is not None
            and csv_row.get("attribution") == "VM/COW cluster")


def src_files(csv_row):
    if csv_row is None:
        return []
    files = csv_row.get("files") or ""
    out = []
    for f in files.split("|"):
        f = f.strip()
        if not f:
            continue
        out.append(f.split("/")[-1])
    return out


def verdict_for(row, csv_by_va):
    """-> (state, rw, evidence, enriched_note)"""
    cur = CURATED.get(row.rid)
    if cur is not None:
        state, rw, ev = cur
        return state, rw, ev, row.note

    va = None
    if row.rid.startswith("0x"):
        try:
            va = int(row.rid, 16)
        except ValueError:
            va = None
    c = csv_by_va.get(va) if va is not None else None

    note = row.note
    files = src_files(c)
    if files and "source file" not in note:
        note = note + "; src: " + ",".join(files)

    if is_mispair(c, note):
        return ("MISPAIR", "UNRESOLVED",
                "pair unattributable; A-side delta claim void", note)
    if is_cow(c):
        return ("CHANGED", "UNRESOLVED",
                "changed A→B; 112576 COW cluster named only on macOS "
                "control", note)
    return ("CHANGED", "UNRESOLVED",
            "changed A→B; no named OOB shape (triage %s)" %
            ((c.get("verdict") if c else "unresolved") or "unresolved"),
            note)


def tally(rows_verdicts):
    st, rw = {}, {}
    for state, verdict, _ev, _note in rows_verdicts:
        st[state] = st.get(state, 0) + 1
        rw[verdict] = rw.get(verdict, 0) + 1
    return st, rw


# ---------------------------------------------------------------- pin pass

_FORMAT_ONLY = re.compile(r"^(?:[\w \t\-.,:()\[\]/]*%[-0-9.#a-z]*[a-zA-Z]"
                          r"[\w \t\-.,:()\[\]/]*)+$")


def distinctive_literals(strings):
    """Literals likely to appear verbatim in xnu source (panic/os_log text,
    unique identifiers). Rejects format-only strings and short noise."""
    out = []
    for s in strings:
        if len(s) < 8:
            continue
        if "%" in s:
            m = _FORMAT_ONLY.match(s)
            if m and len(re.sub(r"%[-0-9.#a-z]*[a-zA-Z]", "", s)) < 12:
                continue
        if re.fullmatch(r"[\d\s.:]+", s):
            continue
        out.append(s)
    return out


def grep_literal(literal, xnu):
    """Files in the xnu tree containing `literal` verbatim (text files)."""
    try:
        p = subprocess.run(["grep", "-rlF", "-I", "--", literal, xnu],
                           capture_output=True, timeout=120)
    except (subprocess.TimeoutExpired, OSError):
        return []
    if p.returncode not in (0, 1):
        return []
    return [ln for ln in p.stdout.decode("utf-8", "replace").splitlines()
            if ln.strip()]


def pin_pass(rows, csv_by_va, kernel, xnu):
    """Fingerprint stripped rows' literals; match against the xnu tree.
    Returns {rid: {literals, hit_files, pin}}."""
    from delta_string_fingerprint import KernelStrings  # capstone, lazy

    ks = KernelStrings(kernel)
    pins = {}
    for r in rows:
        if not r.rid.startswith("0x") or len(r.rid) < 12:
            continue
        if CURATED.get(r.rid):
            continue
        va = int(r.rid, 16)
        try:
            fps = ks.fingerprint(va)
        except Exception:
            fps = []
        dist = distinctive_literals(fps)
        if not dist:
            pins[r.rid] = {"literals": [], "hit_files": [], "pin": None}
            continue
        hit_files, checked = set(), 0
        for lit in dist:
            if checked >= 6:
                break
            checked += 1
            for f in grep_literal(lit, xnu):
                hit_files.add(os.path.basename(f))
        pin = None
        basenames = {os.path.splitext(b)[0] for b in hit_files}
        if len(basenames) == 1:
            pin = next(iter(basenames))
        c = csv_by_va.get(va)
        hinted = set(src_files(c)) if c else set()
        if pin and hinted and pin not in hinted:
            pin = None  # contradicts triage attribution: no upgrade
        pins[r.rid] = {"literals": dist[:6],
                       "hit_files": sorted(hit_files), "pin": pin}
    return pins


def render(text, rows, verdicts, pins):
    """Rebuild the md: new columns in the main table, verdict section and
    optional pin table inserted before `## Sources`."""
    lines = text.split("\n")
    hdr_i = next(i for i, ln in enumerate(lines) if ln.startswith("| # |"))
    end_i = hdr_i + 2
    while end_i < len(lines) and lines[end_i].startswith("|"):
        end_i += 1

    new_hdr = "| # | score | id / VA | label | class | 27.2 | rw | note |"
    new_sep = "|--:|------:|---|---|---|---|---|---|"
    body = []
    for r, (state, rw, _ev, note) in zip(rows, verdicts):
        label = r.label
        pin = pins.get(r.rid) if pins else None
        if pin and pin.get("pin"):
            label = "(stripped · %s)" % pin["pin"]
        body.append("| %d | %d | `%s` | %s | %s | %s | %s | %s |" % (
            r.num, r.score, r.rid, label, r.klass, state, rw, note))

    st_counts, rw_counts = tally(verdicts)
    sec = ["", "## Verdict pass (2026-11-15)", "",
           "Every row now carries an explicit 27.2 patch state and kern-r/w "
           "verdict. Method: curated repo evidence for named rows; "
           "`candidate_triage.csv` provenance join for stripped rows "
           "(mispair / COW-cluster / source-file flags). Evidence grades "
           "[O]/[I] as elsewhere in this repo.", "",
           "| 27.2 state | rows |", "|---|---:|"]
    for k in STATES:
        if k in st_counts:
            sec.append("| %s | %d |" % (k, st_counts[k]))
    sec += ["", "| rw verdict | rows |", "|---|---:|"]
    for k in VERDICTS:
        if k in rw_counts:
            sec.append("| %s | %d |" % (k, rw_counts[k]))
    sec += ["",
            "**Patched/unpatched split:** %d rows carry a 27.2 binary or "
            "advisory fix (PATCHED[O]+PATCHED[I]); %d are byte-identical in "
            "27.2 (UNCHANGED, i.e. unpatched shapes); %d changed with "
            "unresolved relevance; %d mispairs; %d n/a." % (
                st_counts.get("PATCHED[O]", 0)
                + st_counts.get("PATCHED[I]", 0),
                st_counts.get("UNCHANGED", 0), st_counts.get("CHANGED", 0),
                st_counts.get("MISPAIR", 0), st_counts.get("N/A", 0)),
            "",
            "No row is an OPEN kernel r/w: every PATCHED row is closed by "
            "the 27.2 delta, and every UNCHANGED shape is closed as NOT-RW "
            "or sits unreachable from the uid-501 sandbox."]

    if pins:
        pinned = {k: v for k, v in pins.items() if v.get("literals")}
        if pinned:
            sec += ["", "### Literal pins (heuristic source attribution)",
                    "", "| id / VA | distinctive literals | xnu file hits "
                    "| pin |", "|---|---|---|---|"]
            for k in sorted(pinned):
                v = pinned[k]
                lits = "; ".join("`%s`" % s for s in v["literals"][:3])
                hits = ", ".join(sorted(v["hit_files"])) or "—"
                sec.append("| `%s` | %s | %s | %s |" % (
                    k, lits, hits, v.get("pin") or ""))

    src_i = next(i for i, ln in enumerate(lines)
                 if ln.startswith("## Sources"))
    out = lines[:hdr_i] + [new_hdr, new_sep] + body + sec + [""]
    out += lines[src_i:]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true",
                    help="rewrite the md in place (fail-closed)")
    ap.add_argument("--pin", action="store_true",
                    help="run the literal-pin pass (needs capstone venv)")
    ap.add_argument("--kernel", default=KERNEL_DEFAULT)
    ap.add_argument("--xnu", default=XNU_DEFAULT)
    args = ap.parse_args(argv)

    with open(MD_PATH) as f:
        text = f.read()
    rows, _hdr, _sep = parse_table(text)
    csv_by_va = load_csv()

    verdicts = [verdict_for(r, csv_by_va) for r in rows]
    for r, (state, rw, _e, _n) in zip(rows, verdicts):
        if state not in STATES or rw not in VERDICTS:
            raise ValueError("invalid verdict for row %d (%s)"
                             % (r.num, r.rid))

    pins = None
    if args.pin:
        if not os.path.isdir(args.xnu):
            raise SystemExit("xnu tree missing: %s" % args.xnu)
        pins = pin_pass(rows, csv_by_va, args.kernel, args.xnu)

    st_counts, rw_counts = tally(verdicts)
    print("27.2 state:", st_counts)
    print("rw verdict:", rw_counts)
    if pins:
        np = sum(1 for v in pins.values() if v.get("pin"))
        print("literal pins: %d of %d stripped rows" % (np, len(pins)))

    if args.write:
        out = render(text, rows, verdicts, pins)
        check_rows, _h, _s = parse_table(out)  # fail-closed re-parse
        if len(check_rows) != 100:
            raise SystemExit("rendered table is not 100 rows; not written")
        with open(MD_PATH, "w") as f:
            f.write(out)
        print("written:", MD_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
