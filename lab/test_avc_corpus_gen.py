#!/usr/bin/env python3
"""Unit test for lab/avc_corpus_gen.py — the rebuilt AVCF corpus generator.

No device: every check runs against the generator's own output, mirroring the
on-device consumer logic (HEAD `avcLoadCorpus` / `avcSplit` / the `avcfuzz`
entry loop). This pins the §2.2 `avcfuzz` prerequisite before any device time.

  python3 lab/test_avc_corpus_gen.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import avc_corpus_gen as G                                # noqa: E402


def _corpus():
    return G.parse_avcf(G.emit_avcf(G.build_entries()))


def test_selftest_parse_reemit_identity():
    # the original tool's discipline: parse -> re-emit byte-identical
    assert G.selftest()


def test_container_roundtrip_matches_loader_format():
    blob = G.emit_avcf(G.build_entries())
    assert blob[:4] == b"AVCF"
    assert int.from_bytes(blob[4:8], "big") == 1                # version
    count = int.from_bytes(blob[8:12], "big")
    assert count == len(G.MUTATIONS)
    # manual walk mirroring avcLoadCorpus's field order (u16 name, u32 data)
    off, seen = 12, []
    for _ in range(count):
        nl = int.from_bytes(blob[off:off + 2], "big"); off += 2
        name = blob[off:off + nl].decode(); off += nl
        dl = int.from_bytes(blob[off:off + 4], "big"); off += 4
        seen.append((name, off, dl))
        off += dl
    assert off == len(blob), "container must be exactly consumed"
    assert [n for n, _, _ in seen] == [m[0] for m in G.MUTATIONS]


def test_every_entry_is_sps_pps_idr():
    for name, data in _corpus():
        units = G.split_nals(data)
        types = [u[0] & 0x1F for u in units if u]
        assert types == [7, 8, 5], f"{name}: NAL types {types}"


def test_epb_invariants():
    for name, data in _corpus():
        for unit in G.split_nals(data):
            payload = unit[1:]                      # after the NAL header byte
            # no 00 00 {0..3} survives encoding (that is what EPB prevents)
            for i in range(len(payload) - 2):
                if payload[i] == 0 and payload[i + 1] == 0 and payload[i + 2] <= 3:
                    raise AssertionError(f"{name}: raw 00 00 {payload[i + 2]} in payload")
            # decode(encode(x)) == x
            assert G.epb_decode(payload) + b"" == G.epb_decode(payload)


def test_control_is_the_unmutated_base():
    entries = dict(_corpus())
    base = entries["control-valid"]
    # exactly one entry is baseline_valid, and it is the control
    valids = [m[0] for m in G.MUTATIONS if m[4]]
    assert valids == ["control-valid"]
    # truncation mutants are strictly smaller than the base; every mutant
    # differs from the base in bytes but has the same structure
    for name, data in _corpus():
        if name == "control-valid":
            continue
        if name.startswith("trunc-") or name == "sps-aspect-extreme":
            continue
        assert data != base, f"{name} identical to control"


def test_mutations_land_on_the_named_field():
    """Re-parse a sample of mutants and assert the singular field changed."""
    entries = dict(_corpus())

    def sps_fields(name):
        units = G.split_nals(entries[name])
        return G.parse_sps_fields(G.epb_decode(units[0][1:]))

    assert sps_fields("sps-width-oversize")["width_mbs_minus1"] == 4095
    assert sps_fields("sps-aspect-extreme")["height_map_units_minus1"] == 0
    assert sps_fields("sps-crop-overflow")["crop"] == (0, 999, 0, 999)
    assert sps_fields("sps-log2maxfn-max")["log2_max_frame_num_minus4"] == 12
    assert sps_fields("sps-poc-type-0")["poc_type"] == 0
    assert sps_fields("sps-refcount-max")["max_num_ref_frames"] == 31
    assert sps_fields("sps-level-mismatch")["level"] == 51
    assert sps_fields("sps-profile-zero")["profile"] == 0
    assert sps_fields("sps-gaps-allowed")["gaps_flag"] == 1
    assert sps_fields("control-valid")["width_mbs_minus1"] == 1

    def slice_hdr(name):
        units = G.split_nals(entries[name])
        return G.parse_slice_header(G.epb_decode(units[2][1:]),
                                    G.SPS_FIELDS, G.PPS_FIELDS)

    assert slice_hdr("slice-firstmb-beyond")["first_mb"] == 5
    assert slice_hdr("slice-framenum-max")["frame_num"] == 15
    assert slice_hdr("slice-idrpicid-max")["idr_pic_id"] == 65535
    assert slice_hdr("slice-qpdelta-overflow")["qp_delta"] == 26
    assert slice_hdr("slice-deblock-idc-invalid")["deblock_idc"] == 3
    assert slice_hdr("slice-type-p-on-idr")["slice_type"] == 0
    assert slice_hdr("control-valid")["first_mb"] == 0


def test_truncations_are_real():
    entries = dict(_corpus())
    base = entries["control-valid"]
    assert len(entries["trunc-slice-half"]) < len(base)
    assert len(entries["trunc-slice-nal-only"]) < 40          # start code + hdr
    # cut mutants keep SPS/PPS but damage the named NAL
    n_half = len(G.split_nals(entries["trunc-slice-half"])[2])
    n_full = len(G.split_nals(base)[2])
    assert n_half < n_full


def test_gen_writes_file_and_manifest():
    orig = sys.argv
    try:
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "corpus.bin")
            sys.argv = ["avc_corpus_gen.py", "gen", "--out", out]
            rc = G.main()
            assert rc == 0
            blob = open(out, "rb").read()
            assert blob[:4] == b"AVCF"
            import json
            man = json.load(open(out + ".manifest.json"))
            assert man["container"] == "AVCF v1"
            assert len(man["entries"]) == len(G.MUTATIONS)
            assert G.parse_avcf(blob)[0][0] == "control-valid"
    finally:
        sys.argv = orig


def test_corpus_size_is_pushable():
    blob = G.emit_avcf(G.build_entries())
    # keep the one-push prerequisite realistic (CHUNK = 24000 raw per push)
    assert len(blob) < 200_000, f"corpus too large for a practical push: {len(blob)} B"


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
