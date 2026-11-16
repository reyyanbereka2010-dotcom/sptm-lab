#!/usr/bin/env python3
"""device_readiness.py — one command that answers "are the device-side tests
ready to run?", offline, before any device time is spent.

This is a readiness gate, not a result: a GO here makes no device claim and no
primitive claim (standing gate: no static primitive, kread NONE, kwrite NONE,
uid 501).  It verifies that everything the runbook's pushed-input sequence
(§2.3) and campaign (§4) will consume is present, structurally valid, and
regenerable from committed code:

  hard checks (a FAIL makes readiness NO-GO):
    artifacts   push_inputs mp4/heic magic, shading PDFs (%PDF + %%EOF),
                glyph_grift font inputs (committed paths)
    corpora     avc AVCF rebuild -> parse -> 34 entries, NAL types [7,8,5];
                astc/dds/ktx rebuild -> 24 flat files + host-side manifest
    suites      the six offline test suites (test_avc_corpus_gen,
                test_astc_corpus_gen, test_spby_pull, test_device_campaign,
                test_leak_classify, test_gen_svc_sweep)
  info checks (reported, never fail readiness):
    device      `spby_remote.py discover` — offline is an expected state
    git         dirty-path count (681 expected) + HEAD

Usage:
  python3 lab/device_readiness.py                 # full gate
  python3 lab/device_readiness.py --skip-suites   # artifacts + corpora only
  python3 lab/device_readiness.py --root OTHER    # check a different tree
"""
import argparse
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"
SUITES = ["test_avc_corpus_gen", "test_astc_corpus_gen", "test_spby_pull",
          "test_device_campaign", "test_leak_classify", "test_gen_svc_sweep"]


def _magic_ok(path, predicates):
    """True if `path` exists and satisfies any of `predicates` (bytes -> bool)."""
    if not os.path.isfile(path):
        return False
    with open(path, "rb") as f:
        head = f.read(512)
    return any(p(head) for p in predicates)


def _is_mp4(head):
    return len(head) >= 12 and head[4:8] == b"ftyp"


def _is_heic(head):
    return len(head) >= 12 and head[4:8] == b"ftyp" and \
        any(b in head[:64] for b in (b"heic", b"mif1", b"heix"))


def _is_pdf(head):
    return head[:4] == b"%PDF"


def _is_ttf(head):
    return head[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")


def _pdf_eof(path):
    try:
        with open(path, "rb") as f:
            f.seek(-32, os.SEEK_END)
            return b"%%EOF" in f.read()
    except OSError:
        return False


def check_artifacts(root):
    """Push-source files the runbook (§2.3/§9.1) will read from, on disk."""
    out = []

    def add(name, ok, detail):
        out.append((name, PASS if ok else FAIL, detail))

    def file(name, *preds, eof=False):
        p = os.path.join(root, name)
        ok = _magic_ok(p, preds) and (not eof or _pdf_eof(p))
        size = os.path.getsize(p) if os.path.isfile(p) else 0
        add(name, ok, f"{size} B")
        return ok

    file("results/push_inputs/sample_h264_320x240.mp4", _is_mp4)
    file("results/push_inputs/sample_h264_64x64.mp4", _is_mp4)
    file("results/push_inputs/sample_static_1x1.heic", _is_heic)
    file("results/shading_pdfs/crash_shading_type5.pdf", _is_pdf, eof=True)
    file("results/shading_pdfs/control_shading_type5.pdf", _is_pdf, eof=True)
    file("lab/glyph_grift/fonts/trigger.pdf", _is_pdf, eof=True)
    file("lab/glyph_grift/fonts/trigger.ttf", _is_ttf)
    return out


def check_corpora():
    """Rebuild both corpora from the committed generators and validate them —
    the same discipline the device consumers will apply."""
    out = []
    import avc_corpus_gen as A
    import astc_corpus_gen as B

    entries = A.parse_avcf(A.emit_avcf(A.build_entries()))
    types_ok = True
    for _name, data in entries:
        units = [u for u in A.split_nals(data) if u]
        if [u[0] & 0x1F for u in units] != [7, 8, 5]:
            types_ok = False
            break
    blob = A.emit_avcf(A.build_entries())
    ok = len(entries) == 34 and types_ok
    out.append(("avc AVCF rebuild", PASS if ok else FAIL,
                f"{len(entries)} entries, {len(blob)} B, "
                f"NAL[7,8,5] {'ok' if types_ok else 'BAD'}"))

    files = B.build_files()
    png_ok = _magic_ok_files(files)
    ok = len(files) == 24 and png_ok
    out.append(("astc corpus rebuild", PASS if ok else FAIL,
                f"{len(files)} files, PNG control "
                f"{'ok' if png_ok else 'BAD'}"))
    return out


def _magic_ok_files(files):
    d = dict((f[0], f[3]) for f in files)
    png = d.get("control-png-1x1.png", b"")
    return png[:8] == b"\x89PNG\r\n\x1a\n"


def check_suites():
    """Run the six offline suites; a FAIL here is a hard NO-GO."""
    out = []
    for name in SUITES:
        p = os.path.join(HERE, f"{name}.py")
        if not os.path.isfile(p):
            out.append((name, FAIL, "suite script missing"))
            continue
        r = subprocess.run([sys.executable, p], capture_output=True,
                           text=True, timeout=300, cwd=ROOT)
        last = (r.stdout or "").strip().splitlines()[-1:] or [""]
        state = PASS if r.returncode == 0 else FAIL
        out.append((name, state, last[0][:60]))
    return out


def check_device():
    """Info-only: is a helper endpoint on the LAN right now?"""
    r = subprocess.run([sys.executable, os.path.join(HERE, "spby_remote.py"),
                        "discover", "--timeout", "5"],
                       capture_output=True, text=True, timeout=60, cwd=ROOT)
    txt = ((r.stdout or "") + (r.stderr or "")).strip()
    if r.returncode == 0 and txt:
        return ("device discover", SKIP, f"ONLINE: {txt.splitlines()[0]}")
    return ("device discover", SKIP, "offline (expected until a unit is up)")


def check_git():
    """Info-only: repo bookkeeping state."""
    r = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                       text=True, cwd=ROOT)
    n = len(r.stdout.splitlines())
    head = subprocess.run(["git", "log", "--oneline", "-1"],
                          capture_output=True, text=True, cwd=ROOT).stdout.strip()
    note = "as expected" if n == 681 else f"EXPECTED 681 -- look before committing"
    return (f"git dirty ({note})", SKIP, f"{n} paths; HEAD {head[:12]}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-suites", action="store_true",
                    help="skip the six test suites (artifacts + corpora only)")
    ap.add_argument("--root", default=ROOT,
                    help="repo root for the artifact checks (default: this repo)")
    a = ap.parse_args(argv)

    groups = [("artifacts", check_artifacts(a.root)),
              ("corpora", check_corpora())]
    if a.skip_suites:
        groups.append(("suites", [(s, SKIP, "skipped (--skip-suites)")
                                  for s in SUITES]))
    else:
        groups.append(("suites", check_suites()))
    groups.append(("info", [check_device(), check_git()]))

    go = True
    for label, rows in groups:
        print(f"[{label}]")
        for name, state, detail in rows:
            print(f"  {state:4s} {name:44s} {detail}")
            if state == FAIL:
                go = False
    print(f"\nREADY: {'GO — device-side tests ready (no device claim)' if go else 'NO-GO — fix the FAIL rows above'}")
    return 0 if go else 1


if __name__ == "__main__":
    sys.exit(main())
