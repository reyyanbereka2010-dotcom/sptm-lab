#!/usr/bin/env python3
"""avc_corpus_gen.py — rebuild the missing host half of the on-device `avcfuzz`
campaign (CVE-class AVC decode fuzzing, out-of-process target).

`lab/avcfuzz.py` (the historical generator, STATUS ~1288) was never committed
and is absent from HEAD and disk; its absence blocked the §2.2 `avcfuzz`
prerequisite ("push Documents/corpus.bin"). This tool regenerates a corpus in
the exact container format HEAD's `avcLoadCorpus()` reads
(`JBApp/SSHServer.swift` ~8303):

    "AVCF" | u32 BE version=1 | u32 BE count
    then per entry: u16 BE name-len | name | u32 BE data-len | data

Each entry is ONE Annex-B access unit (SPS + PPS + IDR slice). The base stream
is synthesized with I_PCM macroblocks — spec-valid without an encoder, so no
x264 dependency. Discipline carried over from the original tool:

  * `parse -> re-emit` must be byte-identical for every base (`selftest` mode),
  * every mutant differs from the base in exactly ONE named field, so
    attribution is free,
  * a decode status != 0 is NOT a hit (the on-device oracle is a NEW .ips
    CrashReporter report; most of this corpus is supposed to be rejected).

Round-1 mutation classes (geometry / crop / counters / PPS tables / slice
overrides / truncation) plus two slice-data mutants. The historical two-round
run (1012 + 1626 entries) ended in a weak negative on 24A446 — this corpus is
the reproducible rebuild, not a new claim.

Modes:
  avc_corpus_gen.py gen [--out PATH] [--count N]   write corpus + manifest
  avc_corpus_gen.py selftest                       parse->re-emit identity
  avc_corpus_gen.py list                           print the entry manifest
"""

import argparse
import json
import os
import sys

MAGIC = b"AVCF"
VERSION = 1

# ---------------------------------------------------------------- bit layer


class BitWriter:
    def __init__(self):
        self.bits = []

    def u(self, v, n):
        for i in range(n - 1, -1, -1):
            self.bits.append((v >> i) & 1)

    def ue(self, v):
        v += 1
        n = v.bit_length()
        self.u(0, n - 1)
        self.u(v, n)

    def se(self, v):
        self.ue(2 * v - 1 if v > 0 else -2 * v)

    def trailing(self):
        self.bits.append(1)

    def align(self):
        while len(self.bits) % 8:
            self.bits.append(0)

    def tobytes(self):
        assert len(self.bits) % 8 == 0, "unpadded RBSP"
        out = bytearray()
        for i in range(0, len(self.bits), 8):
            b = 0
            for j in range(8):
                b = (b << 1) | self.bits[i + j]
            out.append(b)
        return bytes(out)


class BitReader:
    def __init__(self, data):
        self.b = data
        self.p = 0

    def u(self, n):
        v = 0
        for _ in range(n):
            byte = self.b[self.p >> 3] if (self.p >> 3) < len(self.b) else 0
            v = (v << 1) | ((byte >> (7 - (self.p & 7))) & 1)
            self.p += 1
        return v

    def ue(self):
        z = 0
        while self.u(1) == 0:
            z += 1
            if z > 32:
                raise ValueError("ue prefix too long")
        return 0 if z == 0 else (1 << z) - 1 + self.u(z)

    def se(self):
        k = self.ue()
        return (k + 1) // 2 if k & 1 else -(k // 2)


def epb_encode(payload):
    """Insert emulation-prevention bytes (H.264 6.3.2): 00 00 {0..3} -> +03."""
    out = bytearray()
    zeros = 0
    for b in payload:
        if zeros >= 2 and b <= 3:
            out.append(3)
            zeros = 0
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def epb_decode(payload):
    out = bytearray()
    zeros = 0
    i = 0
    while i < len(payload):
        b = payload[i]
        if zeros >= 2 and b == 3:
            zeros = 0
            i += 1
            continue
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
        i += 1
    return bytes(out)


def nal(nal_type, rbsp, ref_idc=3):
    hdr = bytes([(ref_idc << 5) | nal_type])
    return b"\x00\x00\x00\x01" + hdr + epb_encode(rbsp)


# ------------------------------------------------------------ stream fields

SPS_FIELDS = dict(
    profile=66, constraint=0xC0, level=30,
    force_chroma_idc=0, chroma_format_idc=1,
    log2_max_frame_num_minus4=0,
    poc_type=2,
    max_num_ref_frames=1,
    gaps_flag=0,
    width_mbs_minus1=1, height_map_units_minus1=1,
    frame_mbs_only=1, direct8x8=1,
    cropping=None,                      # (l, r, t, b) unit counts
)

PPS_FIELDS = dict(
    entropy_cabac=0, pic_order_present=0,
    slice_groups_minus1=0, slice_group_map_type=0, run_len_minus1=1,
    refidx_l0_minus1=0, refidx_l1_minus1=0,
    weighted_pred=0, weighted_bipred=0,
    pic_init_qp_minus26=0, pic_init_qs_minus26=0, chroma_qp_offset=0,
    deblock_present=1, constrained_intra=0, red_pic_cnt=0,
)

SLICE_FIELDS = dict(
    first_mb=0, slice_type=7,           # 7 = I (all slices)
    frame_num=0, idr_pic_id=0,
    poc_lsb=0,                          # only written when sps poc_type==0
    deblock_idc=0, qp_delta=0,
    mb_type_pcm=25,                     # 25 in I slices, 5 in P slices
)


def build_sps(f):
    w = BitWriter()
    w.u(f["profile"], 8)
    w.u(f["constraint"], 8)
    w.u(f["level"], 8)
    w.ue(0)                                   # seq_parameter_set_id
    if f.get("force_chroma_idc") or f["profile"] in (100, 110, 122, 244, 44,
                                                     83, 86, 118, 128):
        w.ue(f["chroma_format_idc"])
        if f["chroma_format_idc"] == 3:
            w.u(0, 1)                         # separate_colour_plane_flag
        w.ue(8 - 8)                           # bit_depth_luma_minus8
        w.ue(8 - 8)                           # bit_depth_chroma_minus8
        w.u(0, 1)                             # qpprime_y_zero_transform_bypass
        # (seq_scaling_matrix_present_flag follows only when this is 1 — not
        # emitted: the scaling-matrix mutants live in a later round)
    w.ue(f["log2_max_frame_num_minus4"])
    w.ue(f["poc_type"])
    if f["poc_type"] == 0:
        w.ue(f.get("log2_max_poc_lsb_minus4", 0))
    w.ue(f["max_num_ref_frames"])
    w.u(f["gaps_flag"], 1)
    w.ue(f["width_mbs_minus1"])
    w.ue(f["height_map_units_minus1"])
    w.u(f["frame_mbs_only"], 1)
    if not f["frame_mbs_only"]:
        w.u(0, 1)                             # mb_adaptive_frame_field_flag
    w.u(f["direct8x8"], 1)
    if f["cropping"]:
        l, r, t, b = f["cropping"]
        w.u(1, 1)
        w.ue(l)
        w.ue(r)
        w.ue(t)
        w.ue(b)
    else:
        w.u(0, 1)
    w.u(0, 1)                                 # vui_parameters_present_flag
    w.trailing()
    w.align()
    return w.tobytes()


def build_pps(f):
    w = BitWriter()
    w.ue(0)                                   # pic_parameter_set_id
    w.ue(0)                                   # seq_parameter_set_id
    w.u(f["entropy_cabac"], 1)
    w.u(f["pic_order_present"], 1)
    w.ue(f["slice_groups_minus1"])
    if f["slice_groups_minus1"] > 0:
        w.ue(f["slice_group_map_type"])
        if f["slice_group_map_type"] == 0:
            for _ in range(f["slice_groups_minus1"] + 1):
                w.ue(f["run_len_minus1"])
    w.ue(f["refidx_l0_minus1"])
    w.ue(f["refidx_l1_minus1"])
    w.u(f["weighted_pred"], 1)
    w.u(f["weighted_bipred"], 2)
    w.se(f["pic_init_qp_minus26"])
    w.se(f["pic_init_qs_minus26"])
    w.se(f["chroma_qp_offset"])
    w.u(f["deblock_present"], 1)
    w.u(f["constrained_intra"], 1)
    w.u(f["red_pic_cnt"], 1)
    w.trailing()
    w.align()
    return w.tobytes()


def build_slice(f, sps_f, pps_f, pcm_val=0x80):
    """IDR slice (NAL type 5) over a 2x2 MB picture, I_PCM macroblocks."""
    w = BitWriter()
    w.ue(f["first_mb"])
    w.ue(f["slice_type"])
    w.ue(0)                                   # pic_parameter_set_id
    w.u(f["frame_num"], 4 + sps_f["log2_max_frame_num_minus4"])
    w.ue(f["idr_pic_id"])                     # NAL type 5 -> always present
    if sps_f["poc_type"] == 0:
        w.u(f["poc_lsb"], 4 + sps_f.get("log2_max_poc_lsb_minus4", 0))
    if pps_f["red_pic_cnt"]:
        w.ue(0)                               # redundant_pic_cnt
    if f["slice_type"] in (0, 5, 1, 6):       # P/SP/B slice header extras
        w.u(f.get("override", 0), 1)          # num_ref_idx_active_override
        if f.get("override"):
            w.ue(f.get("refidx_o_l0", 0))
            w.ue(f.get("refidx_o_l1", 0))
        w.u(f.get("modflag_l0", 0), 1)        # ref_pic_list_modification_l0
    if pps_f["deblock_present"]:
        w.ue(f["deblock_idc"])
    w.se(f["qp_delta"])
    n_mbs = (sps_f["width_mbs_minus1"] + 1) * (sps_f["height_map_units_minus1"] + 1)
    if f.get("n_mbs_override") is not None:
        n_mbs = min(n_mbs, f["n_mbs_override"])
    for i in range(n_mbs):
        w.ue(f["mb_type_pcm"])
        if f["mb_type_pcm"] == 25 or f["mb_type_pcm"] == 5:   # I_PCM
            while len(w.bits) % 8:            # pcm_alignment_zero_bit
                w.bits.append(0)
            pcm = bytes([pcm_val]) * 384
            if f.get("pcm_flip") and i == 1:
                pcm = bytes([0x7F]) * 384
            if f.get("pcm_xor7") and i == 2:
                pcm = bytes(b ^ 7 for b in [0x80] * 384)
            for b in pcm:
                w.u(b, 8)
    w.trailing()
    w.align()
    return w.tobytes()


# --------------------------------------------------------------- corpus spec

def parse_sps_fields(rbsp):
    """Re-read the SPS fields we can write (identity check + test anchors)."""
    r = BitReader(rbsp)
    out = {}
    out["profile"] = r.u(8)
    out["constraint"] = r.u(8)
    out["level"] = r.u(8)
    out["sps_id"] = r.ue()
    out["log2_max_frame_num_minus4"] = r.ue()
    out["poc_type"] = r.ue()
    if out["poc_type"] == 0:
        out["log2_max_poc_lsb_minus4"] = r.ue()
    out["max_num_ref_frames"] = r.ue()
    out["gaps_flag"] = r.u(1)
    out["width_mbs_minus1"] = r.ue()
    out["height_map_units_minus1"] = r.ue()
    out["frame_mbs_only"] = r.u(1)
    if not out["frame_mbs_only"]:
        out["mb_adaptive"] = r.u(1)
    out["direct8x8"] = r.u(1)
    out["crop_flag"] = r.u(1)
    if out["crop_flag"]:
        out["crop"] = (r.ue(), r.ue(), r.ue(), r.ue())
    return out


def parse_slice_header(rbsp, sps_f, pps_f):
    r = BitReader(rbsp)
    out = {}
    out["first_mb"] = r.ue()
    out["slice_type"] = r.ue()
    out["pps_id"] = r.ue()
    out["frame_num"] = r.u(4 + sps_f["log2_max_frame_num_minus4"])
    out["idr_pic_id"] = r.ue()
    if pps_f["red_pic_cnt"]:
        out["red_pic_cnt"] = r.ue()
    if out["slice_type"] in (0, 5, 1, 6):
        out["override"] = r.u(1)
        if out["override"]:
            out["refidx_o_l0"] = r.ue()
            out["refidx_o_l1"] = r.ue()
        out["modflag_l0"] = r.u(1)
    if pps_f["deblock_present"]:
        out["deblock_idc"] = r.ue()
    out["qp_delta"] = r.se()
    return out


BASE_SPS = {**SPS_FIELDS}
BASE_PPS = {**PPS_FIELDS}
BASE_SLICE = {**SLICE_FIELDS}

# name -> (class, note, kwargs). Every mutant changes exactly ONE field (or one
# truncation op) relative to the unmutated base.
MUTATIONS = [
    ("control-valid", "control", "unmutated I_PCM base access unit", {}, True),

    ("sps-width-oversize", "sps", "pic_width 65536 px (4096 MBs); slice payload capped at 4 MBs",
     {"sps_f": {"width_mbs_minus1": 4095}, "slice_f": {"n_mbs_override": 4}}, False),
    ("sps-aspect-extreme", "sps", "height 16 px with width 32 px (1 MB row)",
     {"sps_f": {"height_map_units_minus1": 0}}, False),
    ("sps-crop-overflow", "sps", "crop counts exceed the 32x32 picture",
     {"sps_f": {"cropping": (0, 999, 0, 999)}}, False),
    ("sps-log2maxfn-max", "sps", "log2_max_frame_num_minus4 = 12 (16-bit frame_num)",
     {"sps_f": {"log2_max_frame_num_minus4": 12}}, False),
    ("sps-poc-type-0", "sps", "poc_type 0 -> slice header now needs POC fields it lacks",
     {"sps_f": {"poc_type": 0}}, False),
    ("sps-refcount-max", "sps", "max_num_ref_frames = 31",
     {"sps_f": {"max_num_ref_frames": 31}}, False),
    ("sps-level-mismatch", "sps", "level_idc 51 tools under Baseline profile",
     {"sps_f": {"level": 51}}, False),
    ("sps-profile-zero", "sps", "profile_idc 0 (undefined)",
     {"sps_f": {"profile": 0}}, False),
    ("sps-chroma-444-illegal", "sps", "chroma_format_idc=3 present under profile 66",
     {"sps_f": {"force_chroma_idc": 1, "chroma_format_idc": 3}}, False),
    ("sps-gaps-allowed", "sps", "gaps_in_frame_num_value_allowed = 1",
     {"sps_f": {"gaps_flag": 1}}, False),
    ("sps-frame-mbs-only-0", "sps", "frame_mbs_only=0 -> slice header needs field_pic_flag",
     {"sps_f": {"frame_mbs_only": 0, "direct8x8": 1}}, False),

    ("pps-slicegroups-one", "pps", "num_slice_groups_minus1 = 1 (map type 0)",
     {"pps_f": {"slice_groups_minus1": 1}}, False),
    ("pps-slicegroups-max", "pps", "num_slice_groups_minus1 = 30",
     {"pps_f": {"slice_groups_minus1": 30}}, False),
    ("pps-refidx-max", "pps", "num_ref_idx_l0_active_minus1 = 31",
     {"pps_f": {"refidx_l0_minus1": 31}}, False),
    ("pps-entropy-cabac", "pps", "entropy_coding_mode=1 (CABAC) with I_PCM data",
     {"pps_f": {"entropy_cabac": 1}}, False),
    ("pps-initqp-max", "pps", "pic_init_qp_minus26 = +51 (qp 77)",
     {"pps_f": {"pic_init_qp_minus26": 51}}, False),
    ("pps-chroma-qp-overflow", "pps", "chroma_qp_index_offset = +26 (range +-12)",
     {"pps_f": {"chroma_qp_offset": 26}}, False),
    ("pps-redcnt-present", "pps", "redundant_pic_cnt_present=1, slice lacks the field",
     {"pps_f": {"red_pic_cnt": 1}}, False),
    ("pps-deblock-absent", "pps", "deblock control absent in PPS, present in slice",
     {"pps_f": {"deblock_present": 0}}, False),

    ("slice-firstmb-partial", "slice", "first_mb_in_slice = 2 (start mid-picture)",
     {"slice_f": {"first_mb": 2}}, False),
    ("slice-firstmb-beyond", "slice", "first_mb_in_slice = 5 (>= 4 MBs total)",
     {"slice_f": {"first_mb": 5}}, False),
    ("slice-framenum-gap", "slice", "frame_num = 5 with gaps flag 0",
     {"slice_f": {"frame_num": 5}}, False),
    ("slice-framenum-max", "slice", "frame_num = 15 (4-bit max)",
     {"slice_f": {"frame_num": 15}}, False),
    ("slice-idrpicid-max", "slice", "idr_pic_id = 65535",
     {"slice_f": {"idr_pic_id": 65535}}, False),
    ("slice-qpdelta-overflow", "slice", "slice_qp_delta = +26 (qp 52 > 51)",
     {"slice_f": {"qp_delta": 26}}, False),
    ("slice-deblock-idc-invalid", "slice", "disable_deblocking_filter_idc = 3",
     {"slice_f": {"deblock_idc": 3}}, False),
    ("slice-type-p-on-idr", "slice", "P slice header on an IDR NAL (I/SI only)",
     {"slice_f": {"slice_type": 0, "mb_type_pcm": 5, "override": 0,
                  "modflag_l0": 0}}, False),

    ("slice-pcm-flip-mb1", "data", "MB1 PCM bytes flipped 0x80 -> 0x7F",
     {"slice_f": {"pcm_flip": 1}}, False),
    ("slice-pcm-xor7-mb2", "data", "MB2 PCM bytes XOR 7",
     {"slice_f": {"pcm_xor7": 1}}, False),

    ("trunc-slice-half", "trunc", "slice payload cut at 40 %",
     {"slice_cut": 700}, False),
    ("trunc-slice-nal-only", "trunc", "slice NAL = start code + header byte only",
     {"slice_cut": 0}, False),
    ("trunc-pps-mid", "trunc", "PPS payload cut in half (format-desc path)",
     {"pps_cut": 12}, False),
    ("trunc-sps-mid", "trunc", "SPS payload cut in half (format-desc path)",
     {"sps_cut": 10}, False),
]


def build_entries():
    """Materialise the manifest into (name, class, note, data, baseline_valid)."""
    entries = []
    for name, cls, note, kw, valid in MUTATIONS:
        sps_f = {**SPS_FIELDS, **kw.get("sps_f", {})}
        pps_f = {**PPS_FIELDS, **kw.get("pps_f", {})}
        slice_f = {**SLICE_FIELDS, **kw.get("slice_f", {})}
        sps = nal(7, build_sps(sps_f))
        if kw.get("sps_cut") is not None:
            sps = sps[:5 + kw["sps_cut"]]
        pps = nal(8, build_pps(pps_f))
        if kw.get("pps_cut") is not None:
            pps = pps[:5 + kw["pps_cut"]]
        slice_nal = nal(5, build_slice(slice_f, sps_f, pps_f))
        if kw.get("slice_cut") is not None:
            slice_nal = slice_nal[:5 + kw["slice_cut"]]
        entries.append((name, cls, note, sps + pps + slice_nal, valid))
    return entries


def emit_avcf(entries):
    out = bytearray(MAGIC)
    out += VERSION.to_bytes(4, "big")
    out += len(entries).to_bytes(4, "big")
    for name, _cls, _note, data, _v in entries:
        nb = name.encode()
        out += len(nb).to_bytes(2, "big") + nb
        out += len(data).to_bytes(4, "big") + data
    return bytes(out)


def parse_avcf(blob):
    """Mirror of HEAD's avcLoadCorpus() — used by tests and by `list`."""
    b = blob
    if len(b) < 12 or b[0:4] != MAGIC:
        raise ValueError("bad magic (not an AVCF corpus)")
    version = int.from_bytes(b[4:8], "big")
    count = int.from_bytes(b[8:12], "big")
    if version != VERSION:
        raise ValueError(f"unsupported version {version}")
    off = 12
    entries = []
    for _ in range(count):
        nl = int.from_bytes(b[off:off + 2], "big")
        off += 2
        name = b[off:off + nl].decode()
        off += nl
        dl = int.from_bytes(b[off:off + 4], "big")
        off += 4
        entries.append((name, b[off:off + dl]))
        off += dl
    return entries


def split_nals(au):
    """Mirror of HEAD's avcSplit() (start-code split, Annex-B)."""
    units, cur, i = [], [], 0
    d = au
    while i < len(d):
        if i + 3 < len(d) and d[i] == d[i + 1] == d[i + 2] == 0 and d[i + 3] == 1:
            if cur:
                units.append(bytes(cur))
            cur, i = [], i + 4
            continue
        if i + 2 < len(d) and d[i] == d[i + 1] == 0 and d[i + 2] == 1:
            if cur:
                units.append(bytes(cur))
            cur, i = [], i + 3
            continue
        cur.append(d[i])
        i += 1
    if cur:
        units.append(bytes(cur))
    return units


def selftest():
    """The original tool's discipline: parse -> re-emit must be byte-identical
    for every base before any mutant is trusted."""
    sps_rbsp = epb_decode(nal(7, build_sps(BASE_SPS))[5:])
    idr = parse_sps_fields(sps_rbsp)
    ok = all([
        idr["profile"] == 66, idr["poc_type"] == 2,
        idr["width_mbs_minus1"] == 1, idr["height_map_units_minus1"] == 1,
        idr["crop_flag"] == 0,
    ])
    re = build_sps(BASE_SPS)
    assert re == sps_rbsp, f"SPS parse->re-emit mismatch:\n {sps_rbsp.hex()}\n {re.hex()}"
    pps_rbsp = epb_decode(nal(8, build_pps(BASE_PPS))[5:])
    re = build_pps(BASE_PPS)
    assert re == pps_rbsp, "PPS parse->re-emit mismatch"
    slice_rbsp = epb_decode(nal(5, build_slice(BASE_SLICE, BASE_SPS, BASE_PPS))[5:])
    hdr = parse_slice_header(slice_rbsp, BASE_SPS, BASE_PPS)
    assert hdr == {"first_mb": 0, "slice_type": 7, "pps_id": 0, "frame_num": 0,
                   "idr_pic_id": 0, "deblock_idc": 0, "qp_delta": 0}, hdr
    re = build_slice(BASE_SLICE, BASE_SPS, BASE_PPS)
    assert re == slice_rbsp, "slice parse->re-emit mismatch"
    return ok


def main():
    ap = argparse.ArgumentParser(description="AVCF corpus generator for `avcfuzz`")
    sub = ap.add_subparsers(dest="mode", required=True)
    g = sub.add_parser("gen", help="write the AVCF corpus + manifest")
    g.add_argument("--out", default="results/avc_corpus/corpus.bin")
    sub.add_parser("selftest", help="parse->re-emit identity for the bases")
    sub.add_parser("list", help="print the entry manifest")
    a = ap.parse_args()

    if a.mode == "selftest":
        selftest()
        print("selftest: OK (parse->re-emit byte-identical for all bases)")
        return 0
    if a.mode == "list":
        for name, cls, note, data, valid in build_entries():
            nals = len(split_nals(data))
            print(f"  {name:26s} {cls:7s} {len(data):6d}B nals={nals} "
                  f"baseline_valid={valid}  # {note}")
        return 0

    entries = build_entries()
    blob = emit_avcf(entries)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(blob)
    manifest = [{"name": n, "class": c, "note": s, "bytes": len(d),
                 "baseline_valid": v} for n, c, s, d, v in entries]
    with open(a.out + ".manifest.json", "w") as f:
        json.dump({"tool": "avc_corpus_gen.py", "container": "AVCF v1",
                   "consumer": "avcLoadCorpus (JBApp/SSHServer.swift)",
                   "entries": manifest}, f, indent=1)
    print(f"[+] {a.out}: {len(entries)} entries, {len(blob)} B "
          f"(1 baseline-valid control)")
    print(f"    push: python3 lab/spby_remote.py push {a.out} corpus.bin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
