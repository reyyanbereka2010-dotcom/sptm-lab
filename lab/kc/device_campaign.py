#!/usr/bin/env python3
"""§4 device-campaign runner — stage the runbook so a device session is a single
command, and make the whole thing **dry-run testable offline** (no device, no
SSH).

The runbook (`results/device_test_plan_2026-11-15.md` §4/§4.1, §9) is 13 rows of
device commands with a per-row oracle. Running them by hand is error-prone: the
`svcscan all 30` cap footgun (§10), "detached" long campaigns, and the read/write
oracles each need the right follow-up.  This runner encodes the row table, runs
each row through `lab/spby_remote.py run "<command>"`, captures a per-row receipt,
and applies the row's oracle to decide HIT / PANIC / ERROR / CLEAN.

Two layers:

  * **pure** — `PLAN`, `classify()`, `plan_rows()`, `verdict_summary()`: no
    device, no subprocess.  Unit-tested by `lab/test_device_campaign.py`.
  * **I/O** — `run_row()` / `main()`: drives `spby_remote.py`, writes receipts
    under the output dir.

The only device surface the runbook omits (the whole BSD/syscall plane) is row
13's `ksysfuzz` campaign; it runs detached, so the runner starts it and then
polls `ksysfuzz status` instead of blocking.

Usage:
  device_campaign.py --dry-run                 # print the plan, touch nothing
  device_campaign.py --dry-run --plan-json o.json
  device_campaign.py --wait --outdir results/campaign_YYYYMMDD
  device_campaign.py --only 1,3,9              # subset
  device_campaign.py --seed 0x4142             # for row 13
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = os.path.dirname(HERE)
SPBY = os.path.join(LAB, "spby_remote.py")
LEAK = os.path.join(HERE, "leak_classify.py")

# A row is one line of runbook §4.  `detached=True` rows are long/thread-based:
# start them, then poll status rather than waiting for exit.
#
# `oracle` names the decision procedure applied to the row's captured output:
#   "baseline"   row 1: the app-openable service list (context for later rows)
#   "status"     per-shape status codes; a non-kIOReturn crash/panic is the hit
#   "leak"       row 3: table-A row 10 variable-size in+out (info-leak shape)
#   "pattern"    row 9: exact-size selectors 0..10 respond
#   "race"       row 10/11: crash IS the oracle
#   "fuzz"       row 13: OOB/overrun log non-empty, or a crash
PLAN = [
    dict(n=1, surface="whole plane",
         cmds=["svcscan all"], oracle="baseline", detached=False, timeout=600,
         note="NO numeric arg: 'svcscan all 30' caps at 30 nodes (§10)."),
    dict(n=2, surface="7 exact-shape services",
         cmds=["selsweep secs=90"], oracle="status", detached=False, timeout=300),
    dict(n=3, surface="IOSurfaceRoot table A",
         cmds=["ioscall", "iospin 10 10"], oracle="leak", detached=False,
         timeout=300,
         note="row 10 = si:0,st:-1,so:0,sto:-1 (variable-size struct in AND out)."),
    dict(n=4, surface="IOSurface",
         cmds=["f1test"], oracle="status", detached=False, timeout=240),
    dict(n=5, surface="M2ScalerCSCDriver",
         cmds=["scalerfuzz"], oracle="status", detached=False, timeout=300,
         note="T-M2S-PLANES CLOSED (negative): no dispatcher of setTransformFormat."),
    dict(n=6, surface="AGXAcceleratorG14P",
         cmds=["agxfuzz", "metalfuzz"], oracle="status", detached=False, timeout=300),
    dict(n=7, surface="AppleJPEGDriver",
         cmds=["jpeg", "jrace"], oracle="status", detached=False, timeout=300,
         note="PREREQUISITE: both commands need stage C's JPEG entitlement bypass "
              "patch. Without it `jpeg` reports s8→0xe00002bc (ent gate not "
              "applied) and `jrace` preflight fails 'JPEG session blocked (ent "
              "gate) ... No campaign run' — a CLEAN row-7 verdict is a false "
              "negative, not a negative result."),
    dict(n=8, surface="DiskImages",
         cmds=["probe -didevice", "dirace"], oracle="status", detached=False,
         timeout=300,
         note="sel6 0xc58 output non-zero byte count = F1 leak. PREREQUISITE: "
              "needs an AppleDiskImageDevice instance (mount a disk image first); "
              "with none, both commands report the absent-service case — a CLEAN "
              "verdict here is a false negative, not a negative result."),
    dict(n=9, surface="H1xANELoadBalancer",
         cmds=["anefuzz", "anecall"], oracle="pattern", detached=False, timeout=300),
    dict(n=10, surface="IOMobileFramebuffer",
         cmds=["imfrace5 200"], oracle="race", detached=False, timeout=600,
         note="112459 sel15/20 race -> crash is the oracle."),
    dict(n=11, surface="IPC",
         cmds=["portcount", "ipc1race 30 4"], oracle="race", detached=False,
         timeout=600, note="kernel panic at 0xa214000-0xa216000 is the oracle."),
    dict(n=12, surface="NECP",
         cmds=["necpfuzz"], oracle="status", detached=False, timeout=300),
    dict(n=13, surface="BSD syscall / mach traps / per-fd ioctl",
         cmds=["ksysfuzz fdprobe", "ksysfuzz all 400 0 {seed}"],
         post=["ksysfuzz status", "ksysfuzz hits"], settle=20,
         oracle="fuzz", detached=True, timeout=900,
         note="detached thread; start, settle, then poll status + hits (runbook §4 row 13)."),
    dict(n=14, surface="ApplePPMCPMS (F2/F3 external-method, G19)",
         cmds=["probe ApplePPMCPMS -types"], oracle="status", detached=False,
         timeout=180,
         note="expect NoDevice/NotPrivileged on every open type (the client "
              "requires com.apple.private.ppm.client). A success-open is the "
              "OPEN branch: follow up with IOConnectCallMethod sel[30] and "
              "byte-count the output."),
]

# markers that mean the row's oracle fired.  Matching is PER LINE with word
# boundaries, and lines that assert ABSENCE are never marker lines -- the
# 2026-11-16 campaign (results/campaign_20261116) produced four false
# HIT/PANIC verdicts from banner/help text: "PoC F1OOB" (tool banner),
# "survived (no panic this window)", "note: a hit is a panic/brk", "after a
# panic reboot ...", and "weak_overrun=0".  Receipts stay the source of truth;
# classify() is triage.
HIT_MARKERS = (
    "OOB", "OUT-OF-BOUNDS", "out-of-bounds", "HIT", "LEAK",
    "corrupt", "CORRUPT", "non-zero byte count",
    "overflow", "OVERFLOW", "underflow",
)
# word-boundary regexes for the bare-word markers ("F1OOB" must NOT match
# \bOOB\b; "weak_overrun" must NOT match \boverrun\b)
HIT_PATTERNS = tuple(re.compile(r"\b" + re.escape(m) + r"\b")
                     for m in HIT_MARKERS)
# substring markers that word boundaries would break ("hit:" etc.)
HIT_SUBSTR = ("hit:", "leak:")
# ksysfuzz counters: a hit is a NONZERO count; "=0" states absence
COUNTER_RE = re.compile(r"\b(oob|weak_overrun|userfault)=(\d+)\b")

PANIC_MARKERS = (
    "panic", "kernel trap", "Debugger", "double fault",
    "Attempting to fault",
)
PANIC_PATTERNS = (re.compile(r"\bpanic\b", re.IGNORECASE),) + tuple(
    re.compile(re.escape(m)) for m in PANIC_MARKERS[1:])
# a line that asserts the absence of a panic/abort — or is a tool banner /
# help note that merely DESCRIBES the oracle — is not a marker line.  The
# 2026-11-16 receipts hit both shapes: "ipc1race — … request-table OOB index"
# (banner describing the technique) and "  note: a hit is a panic/brk".
NEGATIVE_LINE = re.compile(
    r"no panic|no kernel abort|survived|after a panic reboot"
    r"|^\s*note:|^\s*[A-Za-z0-9_]+\s*—|oracle:")
# A short/blank reply while the device was up is a strong panic/reboot signal,
# but it is also what a dropped Wi-Fi link looks like, so it is reported as a
# candidate that needs a reconnect, never as a confirmed hit.
DROP_MARKERS = ("Connection to", "closed by remote host", "Broken pipe",
                "Operation timed out", "Host is down")


def plan_rows(only=None):
    """Return the plan rows, optionally filtered to a set of row numbers."""
    if only is None:
        return list(PLAN)
    want = set(only)
    return [r for r in PLAN if r["n"] in want]


def render_command(cmd, seed=None):
    """Substitute {seed}.  Row 13 is `ksysfuzz all 400 0 <seed>`."""
    return cmd.format(seed=seed if seed is not None else "0x53504259")


def classify(output, rc=0, oracle="status"):
    """Turn one row's captured output into a verdict.

    Returns a dict: {"verdict": HIT|PANIC|ERROR|DROP-CANDIDATE|CLEAN,
                     "reasons": [...], "oracle": oracle}.
    HIT beats PANIC beats DROP beats ERROR beats CLEAN (a panic caused by the
    oracle's input is a hit -- but a *pure* panic with no hit marker still means
    the row did something the kernel could not survive).

    Matching is per line: word-boundary patterns for bare-word markers,
    substring for "hit:"/"leak:", nonzero counters for ksysfuzz's
    oob=/weak_overrun=/userfault= readouts, and lines asserting absence
    (NEGATIVE_LINE) are never marker lines.
    """
    reasons = []
    hit_lines, panic_lines = [], []
    note_indent = None          # a `note:` line's block continues while deeper-indented

    for line in (output or "").splitlines():
        if note_indent is not None:
            if not line.strip():
                note_indent = None
                continue
            if len(line) - len(line.lstrip()) > note_indent:
                continue                       # still inside the note block
            note_indent = None                 # dedented: ordinary line again
        if NEGATIVE_LINE.search(line):
            m = re.match(r"(\s*)note:", line)
            if m:
                note_indent = len(m.group(1))
            continue
        if any(p.search(line) for p in HIT_PATTERNS) \
                or any(s in line for s in HIT_SUBSTR):
            hit_lines.append(line.strip())
        else:
            for m in COUNTER_RE.finditer(line):
                if int(m.group(2)) != 0:
                    hit_lines.append(line.strip())
                    break
        if any(p.search(line) for p in PANIC_PATTERNS):
            panic_lines.append(line.strip())

    drops = [m for m in DROP_MARKERS if any(m in l for l
                                            in (output or "").splitlines())]
    if hit_lines:
        reasons.append("hit lines: " + " | ".join(hit_lines[:3]))
    if panic_lines:
        reasons.append("panic lines: " + " | ".join(panic_lines[:3]))
    if drops:
        reasons.append("transport drop: " + ", ".join(sorted(set(drops))))

    if hit_lines:
        v = "HIT"
    elif panic_lines:
        v = "PANIC"
    elif drops:
        v = "DROP-CANDIDATE"
    elif rc != 0:
        v = "ERROR"
        reasons.append(f"exit code {rc}")
    elif not (output or "").strip():
        # rc==0 but empty: for a short probe this is suspicious, not a hit.
        v = "DT-CANDIDATE"
        reasons.append("empty output (device up?)")
    else:
        v = "CLEAN"
        reasons.append("no oracle marker")
    return {"verdict": v, "reasons": reasons, "oracle": oracle, "rc": rc}


def verdict_summary(verdicts):
    """Aggregate a list of classify() results into the campaign's headline."""
    counts = {}
    for v in verdicts:
        counts[v["verdict"]] = counts.get(v["verdict"], 0) + 1
    headline = "CLEAN"
    for level in ("HIT", "PANIC", "DROP-CANDIDATE", "ERROR", "DT-CANDIDATE"):
        if counts.get(level):
            headline = level
            break
    return {"headline": headline, "counts": counts,
            "hit_any": counts.get("HIT", 0) > 0,
            "panic_any": counts.get("PANIC", 0) > 0}


# ------------------------------------------------------------------ I/O

def spby_run_argv(command, timeout, host=None, extra=()):
    """The argv run_via_spby executes.  `timeout` MUST be forwarded: without it
    spby_remote's own ssh cap is max(--timeout,120) and every row whose device
    command runs longer than 120 s loses its output to a transport timeout
    (row 2 of campaign_20261116: selsweep secs=90 died at 120 s while the row
    budget was 300 s)."""
    argv = [sys.executable, SPBY, "run", command, "--timeout", str(timeout)]
    if host:
        argv += ["--host", host]
    argv += list(extra)
    return argv


def run_via_spby(command, timeout, host=None, extra=()):
    """Run one device command through lab/spby_remote.py run. Returns (rc, out)."""
    argv = spby_run_argv(command, timeout, host=host, extra=extra)
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or "") + (e.stderr or "") if isinstance(e.stdout, str) else ""
        return 124, out + f"\n[runner: timeout after {timeout}s]\n"


def wait_for_device(host=None, timeout=120.0):
    argv = [sys.executable, SPBY, "wait"]
    if host:
        argv += ["--host", host]
    argv += ["--timeout", str(timeout)]
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout * 30 + 30)
    return p.returncode == 0, (p.stdout or "") + (p.stderr or "")


def run_row(row, host=None, seed=None, outdir=None):
    """Execute a row's commands and return its receipt dict.

    Detached rows (`ksysfuzz`) are started, then — after `settle` seconds — the
    row's `post` commands are polled (`ksysfuzz status` / `ksysfuzz hits`); the
    hit log is what the `fuzz` oracle reads, not the start-of-thread reply.
    """
    receipts = []

    def _one(cmd):
        rendered = render_command(cmd, seed)
        rc, out = run_via_spby(rendered, row["timeout"], host=host)
        receipts.append({"cmd": rendered, "rc": rc, "bytes": len(out),
                         "verdict": classify(out, rc, row["oracle"])})
        if outdir:
            tag = f"row{row['n']:02d}_" + re.sub(r"[^A-Za-z0-9]+", "_",
                                                 rendered).strip("_")[:40]
            with open(os.path.join(outdir, tag + ".txt"), "w") as fh:
                fh.write(out)

    for cmd in row["cmds"]:
        _one(cmd)
    if row.get("post"):
        if row.get("settle") and not os.environ.get("DEVICE_CAMPAIGN_NOSLEEP"):
            time.sleep(row["settle"])
        for cmd in row["post"]:
            _one(cmd)
    return {"row": row["n"], "surface": row["surface"],
            "oracle": row["oracle"], "receipts": receipts}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan and exit (no device, no SSH)")
    ap.add_argument("--only", help="comma-separated row numbers")
    ap.add_argument("--wait", action="store_true",
                    help="block until the helper answers before running")
    ap.add_argument("--host", help="device IP (skips discovery)")
    ap.add_argument("--seed", default=None, help="row-13 fuzz seed")
    ap.add_argument("--outdir", default=None, help="write receipts here")
    ap.add_argument("--plan-json", default=None, help="dump the plan as JSON")
    a = ap.parse_args()

    only = [int(x) for x in a.only.split(",")] if a.only else None
    rows = plan_rows(only)

    if a.plan_json:
        with open(a.plan_json, "w") as fh:
            json.dump([{**r} for r in rows], fh, indent=1)
        print(f"plan -> {a.plan_json}")

    if a.dry_run:
        print(f"§4 campaign plan — {len(rows)} rows"
              + (f" (filtered: {only})" if only else ""))
        for r in rows:
            det = "  [detached]" if r["detached"] else ""
            print(f"\n{r['n']:2d}. {r['surface']}  (oracle={r['oracle']}, "
                  f"timeout={r['timeout']}s){det}")
            for c in r["cmds"]:
                print(f"      $ spby_remote.py run \"{render_command(c, a.seed)}\"")
            if r.get("post"):
                wait = f" (after {r.get('settle', 0)}s)" if r.get("settle") else ""
                for c in r["post"]:
                    print(f"      $ spby_remote.py run \"{render_command(c, a.seed)}\"{wait}")
            if r.get("note"):
                print(f"      note: {r['note']}")
        print("\n(dry-run: no device contacted)")
        return

    # A plan dump is a pure host-side artifact: never fall through into the
    # on-device campaign (that would launch fuzzing off a "dump the plan" call).
    if a.plan_json:
        return

    if a.wait:
        ok, out = wait_for_device(a.host)
        print(out.strip())
        if not ok:
            raise SystemExit("device never answered")

    if a.outdir:
        os.makedirs(a.outdir, exist_ok=True)

    results = []
    for r in rows:
        print(f"== row {r['n']}: {r['surface']} ({r['oracle']}) ==")
        rec = run_row(r, host=a.host, seed=a.seed, outdir=a.outdir)
        results.append(rec)
        for it in rec["receipts"]:
            v = it["verdict"]
            print(f"   {it['cmd']!r}: {v['verdict']} ({'; '.join(v['reasons'])})")

    summary = verdict_summary([it["verdict"] for rec in results
                               for it in rec["receipts"]])
    print("\n=== campaign summary ===")
    print(json.dumps(summary, indent=1))
    if a.outdir:
        with open(os.path.join(a.outdir, "campaign_summary.json"), "w") as fh:
            json.dump({"summary": summary, "rows": results}, fh, indent=1)
        print(f"receipts -> {a.outdir}")


if __name__ == "__main__":
    main()
