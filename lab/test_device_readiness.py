#!/usr/bin/env python3
"""Unit test for lab/device_readiness.py — the readiness gate itself.

No device: the artifact checks run against a synthetic tree (`--root`) with
valid magic bytes, the corpus checks run for real against the committed
generators, the suites are skipped, and the info checks never fail.  Both
branches of the gate are pinned: GO on a complete tree, NO-GO when any
push-source artifact is missing or malformed.

  python3 lab/test_device_readiness.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import device_readiness as DR                        # noqa: E402


def _build_tree(root):
    """A complete push-source tree with valid magic bytes (no real media)."""
    def put(name, data):
        p = os.path.join(root, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)

    ftyp = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 32
    put("results/push_inputs/sample_h264_320x240.mp4", ftyp)
    put("results/push_inputs/sample_h264_64x64.mp4", ftyp)
    put("results/push_inputs/sample_static_1x1.heic",
        b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\x00" * 32)

    def pdf(n):
        return (b"%PDF-1.7\n" + b"%" + b"0" * n + b"\n"
                + b"trailer<<>>\nstartxref\n0\n%%EOF\n")
    put("results/shading_pdfs/crash_shading_type5.pdf", pdf(900))
    put("results/shading_pdfs/control_shading_type5.pdf", pdf(100))
    put("lab/glyph_grift/fonts/trigger.pdf", pdf(200))
    put("lab/glyph_grift/fonts/trigger.ttf",
        b"\x00\x01\x00\x00" + b"\x00" * 64)


def test_go_on_complete_tree():
    with tempfile.TemporaryDirectory() as td:
        _build_tree(td)
        rc = DR.main(["--skip-suites", "--root", td])
        assert rc == 0, "complete tree must read GO"


def test_no_go_when_artifact_missing():
    with tempfile.TemporaryDirectory() as td:
        _build_tree(td)
        os.remove(os.path.join(td, "results/shading_pdfs/"
                                  "crash_shading_type5.pdf"))
        rc = DR.main(["--skip-suites", "--root", td])
        assert rc == 1, "missing trigger PDF must read NO-GO"


def test_no_go_when_heic_magic_wrong():
    with tempfile.TemporaryDirectory() as td:
        _build_tree(td)
        with open(os.path.join(td, "results/push_inputs/"
                                  "sample_static_1x1.heic"), "wb") as f:
            f.write(b"\x00\x00\x00\x18ftypjpeg" + b"\x00" * 40)   # not heic
        rc = DR.main(["--skip-suites", "--root", td])
        assert rc == 1, "wrong HEIC brand must read NO-GO"


def test_pdf_eof_checked():
    """A truncated PDF (no %%EOF) must fail its artifact row."""
    with tempfile.TemporaryDirectory() as td:
        _build_tree(td)
        with open(os.path.join(td, "results/shading_pdfs/"
                                  "crash_shading_type5.pdf"), "r+b") as f:
            f.seek(-8, os.SEEK_END)
            f.write(b"garbage!")
        rc = DR.main(["--skip-suites", "--root", td])
        assert rc == 1, "PDF without %%EOF must read NO-GO"


def test_artifact_checks_against_the_real_repo():
    """The real tree must pass the artifact group (readiness precondition)."""
    rows = DR.check_artifacts(DR.ROOT)
    bad = [(n, d) for n, s, d in rows if s != DR.PASS]
    assert not bad, f"real-repo artifact failures: {bad}"


def test_corpus_checks_against_the_real_generators():
    rows = DR.check_corpora()
    bad = [(n, d) for n, s, d in rows if s != DR.PASS]
    assert not bad, f"corpus check failures: {bad}"


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:                              # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {e!r}")
    print(f"\n{'all tests passed' if not fails else f'{fails} FAILED'}")
    sys.exit(1 if fails else 0)
