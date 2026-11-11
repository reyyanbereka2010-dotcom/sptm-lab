#!/usr/bin/env python3
"""Adjudicate the on-device battery log produced by lab/watch_unlock_oracle.sh.

The battery's oracle is usually *not* a return code: several arms only fail by
panicking the kernel, and the standing verdict is "no kernel read, no kernel
write, no uid 0". That makes a noisy log easy to over-read. This tool splits the
log into its `--- <arm> ---` sections and reduces each to one label:

    HIT        a line that would overturn the standing verdict
               (uid 0, code execution, a kernel panic)
    NOTABLE    a new capability or a surprise, not itself a primitive
               (IOSKMapper map succeeded, both closes took one client,
                the 27.x not-ready guard is present on 24A446)
    NEGATIVE   the arm's own clean marker
    INFO       id/uname/portcount fact dumps (still scanned for HIT lines)
    NO-VERDICT nothing recognizable — read the section by hand

Exit status is 1 if any HIT is present, else 0. Only a HIT may be cited as a
primitive; a NOTABLE is a question, not an answer.

It also reports arms that the watcher is supposed to run but whose section is
absent from the log (a panic or a dead SSH link truncates the battery).

Usage:
    battery_verdict.py [LOG] [--watcher PATH] [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_LOG = REPO / "results" / "krw_probe_2026-11-10e" / "unlock_oracle.log"
DEFAULT_WATCHER = REPO / "lab" / "watch_unlock_oracle.sh"

SECTION_RE = re.compile(r"^---\s*(.+?)\s*---\s*$")
RUN_RE = re.compile(r"^\s*run_cmd\s+\"([^\"]+)\"", re.M)

# Ordered: first match wins. Each is (regex, description).
HIT_RULES = [
    (re.compile(r"\buid\s*=\s*0\b(?!\d)"), "uid=0 observed"),
    (re.compile(r"uid\s+\d+\s*→\s*0"), "ucred patched to 0"),
    (re.compile(r"ROOT ACHIEVED|★★★ ROOT|\*\*\* uid 0 observed \*\*\*"), "root claim"),
    (re.compile(r"CODE EXECUTION CONFIRMED"), "control-flow hijack"),
    (re.compile(r"Kernel panic|panicString|\bpanic\(0x"), "kernel panic"),
    (re.compile(r"stable-same-offset=(?!0\b)\d+"), "stable kernel-shaped qword (kread candidate)"),
    # `race` is the repo's only designed kernel-write path (DART/GPU stale-mapping
    # TOCTOU, §4C/§4D/§4E). Its milestone is a *structural* page: the device wrote
    # PTE bytes into a page we still map. The per-page line is
    # `§4D pages: canary=N structured=M other=K of P`; M>0 overturns the standing
    # verdict for both the read (leak) and write direction. `pte_structured=true`
    # is the per-trial form. `pte_structured=false`/`structured=0` are clean.
    (re.compile(r"\bpte_structured=true\b"),
     "§4D/§4E pte-structured trial hit (kern RW milestone)"),
    (re.compile(r"\bstructured=(?!0\b)\d+"),
     "structural PTE bytes in readback (kernel read/write hit)"),
    # The per-page `§4D pages: … structured=M` line is emitted for only the LAST
    # trial (`mtl.pageTrialLog.last`), so a structured page found in an EARLIER
    # trial survives *only* in these two aggregate lines -- exactly the
    # "one recycled PT page among canary pages" case the wide-readback scan
    # exists to catch. Without these rules such an arm prints the last trial's
    # `structured=0` (a NEGATIVE marker) and reads as a clean "standing verdict
    # stands" while the campaign actually saw a structured page. Both lines are
    # produced only from structured pages, so either implies the milestone.
    (re.compile(r"§4D wide readback:\s*(?!0\b)\d+\s+structured"),
     "wide-readback structured page(s) (kernel read/write hit)"),
    (re.compile(r"\bPA leak sample:\s*0x"),
     "physical-address leak sample from structured readback"),
]

NOTABLE_RULES = [
    (re.compile(r"map ok=(?!0\b)(\d+)"), "IOSKMapper map succeeded (H2 reachable)"),
    (re.compile(r"\[!!\]\s*0xe00002d8"), "27.x not-ready guard present on 24A446"),
    (re.compile(r"entry-table grows completed=(?!0\b)(\d+)"),
     "IPC entry-table grew (rescan window open)"),
    # §4E fired a hostile DMA write but the target ucred was not in the retyped
    # page yet: a real write happened, no elevation — a question, not a root.
    (re.compile(r"§4E:.*?[1-9]\d*\s+write\(s\) fired"),
     "§4E DMA write fired (no elevation yet)"),
    (re.compile(r"\bdistinct PAs observed\b"),
     "physical-address leak from structured readback"),
    # 112611 (`cmdShading112611`) prints `bytes=N first=+0x…` only when
    # `oob_confirmed`, i.e. CoreGraphics modified the app's own anonymous fake
    # page. Two reasons this is NOTABLE, not a HIT:
    #   1. It is a *userspace* signal. The page is the helper app's own mmap;
    #      the write is made by in-process CoreGraphics (the same process that
    #      calls CGContextDrawPDFPage). It is not a kernel read/write and does
    #      not overturn "no kernel read, no kernel write, no uid 0" -- the repo
    #      itself classifies 112611 as "Confirmed userspace OOB-write/DoS path
    #      on 24A446; not kernel R/W" (Status §10465).
    #   2. It fires on *every* run. The chain reaches and writes the fake page
    #      deterministically in practice (8/8 on-device runs, 2026-11-11:
    #      bytes=1,2,3,1,1,5,1,2): if it stayed a HIT the battery would report
    #      "PRIMITIVE CLAIMED" every time and the word would carry no signal.
    # Only the arm's *endgame* -- `CODE EXECUTION CONFIRMED` (callback fired) or
    # `uid=0` -- overturns the verdict and stays a HIT. The kernel-write path is
    # the `race` §4D/§4E rules above, which remain HITs.
    (re.compile(r"\bbytes=(?!0\b)\d+\s+first="),
     "112611 CoreGraphics wrote our fake page (userspace OOB-write signal)"),
]

DOUBLE_CLOSE_RE = re.compile(
    r"racing double-close cycles:\s*(\d+),\s*successful closes:\s*(\d+)")

# A section whose body is a transport failure did not run at all; it must never
# be read as a fact dump or a negative.
TRANSPORT_RE = re.compile(
    r"kex_exchange|Connection reset by peer|Connection closed|Connection refused|"
    r"timed out|Operation timed out|no route to host|Host is down", re.I)

# The helper answers an unrecognized command word with `builtin: unknown
# command '<word>' (try 'help')`. That is not a negative and not a fact dump: the
# arm never ran, so a renamed/removed battery command would otherwise read as
# NO-VERDICT and the run would be reported as a clean "standing verdict stands".
UNKNOWN_CMD_RE = re.compile(r"unknown command '", re.I)

# An arm can refuse to run: a DMA preflight failure returns
# `REFUSED: real DMA preflight failed — …` (or `preflight failed: …`), and a
# mid-campaign throw prints `core failed: …`. Either way the arm never exercised
# its path, so it is NOT a clean negative. Without this rule such a section reads
# NO-VERDICT (which does not affect the verdict) and the run is reported as a
# clean "standing verdict stands" -- i.e. the `race` kern-write arm could fail
# preflight and the battery would still imply the write path was tested clean.
# Treated like a transport failure: the battery did not run to completion.
ARM_REFUSED_RE = re.compile(
    r"REFUSED:\s*real DMA preflight failed|preflight failed:|core failed:",
    re.I)

NEGATIVE_RULES = [
    re.compile(r"survived=yes"),
    re.compile(r"survived:\s*no panic"),
    re.compile(r"did not fire"),
    re.compile(r"still uid\s+\d+"),
    re.compile(r"map ok=0\b"),
    re.compile(r"kread gate remains CLOSED"),
    re.compile(r"grows completed=0\b"),
    # `race` clean markers: no structural page and no §4E write attempt.
    re.compile(r"§4E: no hits yet"),
    re.compile(r"\bstructured=0\b"),
]

INFO_PREFIXES = ("id", "uname", "portcount")

# The watcher appends each run (and its verdict) to one accumulating log, so the
# newest run is the one that starts after the last `==== oracle run ...` banner.
RUN_MARKER_RE = re.compile(r"^====\s*oracle run\b.*$", re.M)


def latest_run(text):
    """Return the newest battery run's slice of an accumulating log.

    After a watcher restart the log holds every prior run's `--- arm ---`
    sections and their verdicts. Adjudicating the whole file would re-report a
    HIT that only an earlier run produced, so scope to the text after the last
    `==== oracle run ...` marker. Markerless input (unit tests, ad-hoc logs) is
    returned unchanged.
    """
    marks = list(RUN_MARKER_RE.finditer(text))
    return text[marks[-1].start():] if marks else text


def split_sections(text):
    """Return [(label, body_text)] for every `--- label ---` block."""
    sections = []
    label = None
    body = []
    for line in text.splitlines():
        m = SECTION_RE.match(line)
        if m:
            if label is not None:
                sections.append((label, "\n".join(body)))
            label = m.group(1)
            body = []
        elif label is not None:
            body.append(line)
    if label is not None:
        sections.append((label, "\n".join(body)))
    return sections


def classify(body, label=""):
    """Return (status, detail, evidence) for one section body.

    HIT rules run *before* the transport / unknown-command checks. A primitive
    marker is evidence the moment it is received, so a link that drops mid-arm
    (leaving `structured=3` and `Connection reset by peer` in the same section)
    must not be reduced to a bare `ERROR` that the verdict reports as "battery
    did not run to completion" -- that would silently discard the hit. A body
    with no HIT marker is still read as ERROR when it carries a transport
    failure or an unknown-command reply, so a dead link cannot masquerade as a
    fact dump (no transport string matches a HIT rule).
    """
    for rx, desc in HIT_RULES:
        m = rx.search(body)
        if m:
            return "HIT", desc, m.group(0)[:160]

    m = TRANSPORT_RE.search(body)
    if m:
        return "ERROR", "transport failure; arm did not run", m.group(0)[:160]

    m = UNKNOWN_CMD_RE.search(body)
    if m:
        return ("ERROR", "helper does not implement this command; arm did not run",
                m.group(0)[:160])

    m = ARM_REFUSED_RE.search(body)
    if m:
        return ("ERROR", "arm refused to run; path not exercised",
                m.group(0)[:160])

    m = DOUBLE_CLOSE_RE.search(body)
    if m:
        cycles, closes = int(m.group(1)), int(m.group(2))
        if closes > cycles:
            return ("NOTABLE", "both closes took the same client",
                    m.group(0)[:160])

    for rx, desc in NOTABLE_RULES:
        m = rx.search(body)
        if m:
            return "NOTABLE", desc, m.group(0)[:160]

    for rx in NEGATIVE_RULES:
        m = rx.search(body)
        if m:
            return "NEGATIVE", m.group(0)[:160], m.group(0)[:160]

    if label.lower().startswith(INFO_PREFIXES):
        first = next((l.strip() for l in body.splitlines() if l.strip()), "")
        return "INFO", first[:160], first[:160]

    return "NO-VERDICT", "", ""


def expected_arms(watcher_path):
    """Arm command strings the watcher is supposed to run, in order."""
    try:
        text = Path(watcher_path).read_text()
    except OSError:
        return []
    return [m.group(1) for m in RUN_RE.finditer(text)]


def adjudicate(text, expected=None):
    expected = expected or []
    text = latest_run(text)
    rows = []
    for label, body in split_sections(text):
        status, detail, evidence = classify(body, label)
        rows.append({"label": label, "status": status,
                     "detail": detail, "evidence": evidence})

    missing = []
    for arm in expected:
        if not any(r["label"].startswith(arm) for r in rows):
            missing.append(arm)

    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return {
        "sections": rows,
        "missing": missing,
        "counts": counts,
        "hits": counts.get("HIT", 0),
    }


def render(report):
    lines = ["battery_verdict — %d section(s)" % len(report["sections"])]
    width = max([len(r["label"]) for r in report["sections"]] + [3]) + 2
    for r in report["sections"]:
        lines.append("  %-*s %-10s %s" % (width, r["label"][:width],
                                          r["status"], r["detail"]))
    if report["missing"]:
        lines.append("  MISSING arms (battery truncated?): "
                     + ", ".join(report["missing"]))
    counts = report["counts"]
    lines.append("summary: HIT=%d NOTABLE=%d NEGATIVE=%d INFO=%d ERROR=%d NO-VERDICT=%d missing=%d"
                 % (report["hits"], counts.get("NOTABLE", 0),
                    counts.get("NEGATIVE", 0), counts.get("INFO", 0),
                    counts.get("ERROR", 0),
                    counts.get("NO-VERDICT", 0), len(report["missing"])))
    if report["hits"]:
        lines.append("verdict: PRIMITIVE CLAIMED — inspect every HIT before believing it")
    elif counts.get("ERROR", 0) or len(report["missing"]) > 0:
        lines.append("verdict: battery did not run to completion; no evidence either way")
    else:
        lines.append("verdict: no primitive marker; standing verdict stands")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", nargs="?", default=str(DEFAULT_LOG))
    ap.add_argument("--watcher", default=str(DEFAULT_WATCHER))
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        text = Path(args.log).read_text(errors="replace")
    except OSError as e:
        print("battery_verdict: cannot read %s: %s" % (args.log, e),
              file=sys.stderr)
        return 2

    report = adjudicate(text, expected_arms(args.watcher))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2) + "\n")
    if not args.quiet:
        print(render(report))
    return 1 if report["hits"] else 0


if __name__ == "__main__":
    sys.exit(main())
