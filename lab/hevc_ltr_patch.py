#!/usr/bin/env python3
"""
[INPUT]: an Annex-B HEVC elementary stream (x265 Main-profile) and a target count
         of long-term reference pictures. Uses the local `ffmpeg` binary only as an
         oracle: `trace_headers` prints the parsed SPS fields.
[OUTPUT]: writes a patched Annex-B stream whose SPS sets
          long_term_ref_pics_present_flag = 1 with an in-range
          num_long_term_ref_pics_sps, preserving every following SPS field; prints
          the located flag bit and re-verifies the result through `ffmpeg`.
[POS]: the guard-only generator for the CVE-2026-112689 HEVC SPS path. The 27.2 fix
       adds `sps_max_sub_layers_minus1 < 7 && num_long_term_ref_pics_sps <= 16` to
       the AppleAVE2/AppleAVD SPS parser. This tool enters that parser with an
       in-range long-term field so the decode path can be exercised without an
       out-of-range (destructive) value.

Why the flag bit is found by search, not by a hand parser: a hand-rolled
profile_tier_level drifted by 18 bits on this stream, while ffmpeg's own
`trace_headers` bitstream filter reports the flag and every preceding field
exactly. The tool therefore flips one candidate bit at a time, re-parses, and
accepts the bit whose flip turns the flag to 1 while leaving
log2_max_pic_order_cnt_lsb_minus4 and num_short_term_ref_pic_sets unchanged. The
resulting patch is then re-verified end to end with the same oracle.

Usage:
  hevc_ltr_patch.py IN.hevc OUT.hevc [NUM_LTR]
"""
import os
import re
import subprocess
import sys
import tempfile

FFMPEG = "ffmpeg"
FLAG_RE = re.compile(r"long_term_ref_pics_present_flag\s+\S+\s*=\s*(\d+)")
L2_RE = re.compile(r"log2_max_pic_order_cnt_lsb_minus4\s+\S+\s*=\s*(\d+)")
NS_RE = re.compile(r"num_short_term_ref_pic_sets\s+\S+\s*=\s*(\d+)")


def unescape(rbsp):
    """Remove HEVC emulation-prevention 0x03 bytes."""
    out = bytearray()
    zeros = 0
    i = 0
    while i < len(rbsp):
        b = rbsp[i]
        if zeros >= 2 and b == 0x03 and i + 1 < len(rbsp) and rbsp[i + 1] <= 0x03:
            zeros = 0
            i += 1
            continue
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
        i += 1
    return bytes(out)


def escape(rbsp):
    """Insert HEVC emulation-prevention 0x03 bytes."""
    out = bytearray()
    zeros = 0
    for b in rbsp:
        if zeros >= 2 and b <= 0x03:
            out.append(0x03)
            zeros = 0
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def split_annexb(raw):
    """Return [(start_offset, start_code_len, end_offset), ...] for every NAL."""
    starts = []
    j = 0
    while j < len(raw) - 3:
        if raw[j:j + 4] == b"\x00\x00\x00\x01":
            starts.append((j, 4)); j += 4
        elif raw[j:j + 3] == b"\x00\x00\x01":
            starts.append((j, 3)); j += 3
        else:
            j += 1
    segs = []
    for k, (s, sc) in enumerate(starts):
        e = starts[k + 1][0] if k + 1 < len(starts) else len(raw)
        segs.append((s, sc, e))
    return segs


def nal_type(raw, s, sc, e):
    if s + sc >= e:
        return None
    return (raw[s + sc] >> 1) & 0x3F


def trace_fields(blob):
    """Run ffmpeg trace_headers on a stream; return (flag_list, log2_list, ns_list, text)."""
    with tempfile.NamedTemporaryFile(suffix=".hevc", delete=False) as t:
        t.write(blob)
        path = t.name
    try:
        r = subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "trace", "-i", path,
             "-c", "copy", "-bsf:v", "trace_headers", "-f", "null", "-"],
            capture_output=True, text=True)
        txt = r.stdout + r.stderr
    finally:
        os.unlink(path)
    return (FLAG_RE.findall(txt), L2_RE.findall(txt), NS_RE.findall(txt), txt)


def locate_flag_bit(raw, sps_seg):
    """Flip single bits in the SPS RBSP; return the bit offset whose flip sets the
    flag to 1 with preceding fields unchanged."""
    s, sc, e = sps_seg
    body = raw[s:e]
    rb = unescape(body[sc + 2:])          # drop start code + 2-byte NAL header
    base_flag, base_l2, base_ns, _ = trace_fields(raw)
    if len(set(base_l2)) != 1 or len(set(base_ns)) != 1:
        raise SystemExit("baseline SPS fields not uniform across NALs: "
                         f"log2={base_l2} ns={base_ns}")
    b_l2, b_ns = base_l2[0], base_ns[0]
    hits = []
    for bit in range(96, min(len(rb) * 8, 400)):
        mod = bytearray(rb)
        mod[bit >> 3] ^= 1 << (7 - (bit & 7))
        blob = raw[:s] + body[:sc] + body[sc:sc + 2] + escape(bytes(mod)) + raw[e:]
        flags, l2, ns, _ = trace_fields(blob)
        if flags and int(flags[0]) == 1 and set(l2) == {b_l2} and set(ns) == {b_ns}:
            hits.append(bit)
    if len(hits) != 1:
        raise SystemExit(f"flag-bit search not unique: {hits}")
    return hits[0], int(b_l2), int(b_ns)


def put_ue(bits, v):
    v1 = v + 1
    n = v1.bit_length()
    bits.extend([0] * (n - 1))
    for k in range(n - 1, -1, -1):
        bits.append((v1 >> k) & 1)


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    inp, outp = argv[0], argv[1]
    num_ltr = int(argv[2]) if len(argv) > 2 else 1
    if not 0 <= num_ltr <= 16:
        raise SystemExit("NUM_LTR must be 0..16 (the 27.2 bound)")
    raw = open(inp, "rb").read()
    segs = split_annexb(raw)

    sps_segs = [seg for seg in segs if nal_type(raw, *seg) == 33]
    if not sps_segs:
        raise SystemExit("no SPS (type 33) found")
    target = sps_segs[0]
    s, sc, e = target
    old_rbsp = unescape(raw[s + sc + 2:e])

    flag_bit, l2_minus4, num_ns = locate_flag_bit(raw, target)
    log2poc = l2_minus4 + 4
    print(f"located long_term_ref_pics_present_flag at SPS RBSP bit {flag_bit} "
          f"(log2_poc={log2poc}, num_short_term_rps={num_ns})")

    bits = []
    for i in range(len(old_rbsp) * 8):
        bits.append((old_rbsp[i >> 3] >> (7 - (i & 7))) & 1)
    if bits[flag_bit] != 0:
        print("long_term_ref_pics_present_flag already set; nothing to inject")
        return

    # new bits: prefix + flag=1 + num_long_term_ref_pics_sps + entries + suffix
    new = bits[:flag_bit]
    new.append(1)
    put_ue(new, num_ltr)
    for i in range(num_ltr):
        for k in range(log2poc - 1, -1, -1):
            new.append(((i + 1) >> k) & 1)   # POC LSBs, in range
        new.append(1)                        # used_by_curr_pic_lt_sps_flag
    new.extend(bits[flag_bit + 1:])

    out_bytes = bytearray((len(new) + 7) // 8)
    for i, b in enumerate(new):
        if b:
            out_bytes[i >> 3] |= 1 << (7 - (i & 7))
    new_nal = bytearray(raw[s:s + sc]) + bytearray(b"\x42\x01") + bytearray(escape(bytes(out_bytes)))

    blob = bytearray()
    for seg in segs:
        if seg is target:
            blob += new_nal
        else:
            blob += raw[seg[0]:seg[2]]
    blob = bytes(blob)
    open(outp, "wb").write(blob)

    # end-to-end verification through the same oracle
    flags, l2, ns, txt = trace_fields(blob)
    ok = bool(flags) and int(flags[0]) == num_ltr and set(l2) == {str(l2_minus4)}
    print(f"wrote {outp}: SPS {len(old_rbsp)} -> {len(out_bytes)} RBSP bytes, "
          f"num_long_term_ref_pics_sps={num_ltr}")
    print(f"verify: trace_headers long_term_ref_pics_present_flag={flags} "
          f"log2={l2} num_short_term_rps={ns} -> {'OK' if ok else 'MISMATCH'}")
    for bad in ("does not exist", "Overread", "Invalid"):
        if bad in txt:
            print(f"verify: parser complaint present: {bad!r}")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
