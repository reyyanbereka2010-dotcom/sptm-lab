# HEVC long-term-SPS guard-only probe on 23E254 — 2026-12-01

Device: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`. No flash, no
restore, no reboot. This is the non-destructive half of the CVE-2026-112689 work:
exercise the HEVC SPS parser with the long-term-reference fields present and
**in range**, so the vulnerable parser is pinned before any out-of-range value is
submitted.


## 1. Why the flag bit is found by oracle, not by hand

A hand-rolled `profile_tier_level` reader drifted 18 bits on the x265 Main-profile
SPS, placing the flag at RBSP bit 189. The local `ffmpeg` binary already ships the
authoritative parser as a bitstream filter, `trace_headers`, which prints every
parsed SPS field in order. The generator therefore locates the flag empirically:
flip one candidate RBSP bit, re-run `trace_headers`, and accept the single bit
whose flip turns `long_term_ref_pics_present_flag` to 1 while
`log2_max_pic_order_cnt_lsb_minus4` and `num_short_term_ref_pic_sets` are
unchanged.

Observed:

```
located long_term_ref_pics_present_flag at SPS RBSP bit 171 (log2_poc=8, num_short_term_rps=0)
wrote hevc_ltr.hevc: SPS 34 -> 36 RBSP bytes, num_long_term_ref_pics_sps=1
verify: trace_headers long_term_ref_pics_present_flag=['1','1'] log2=['4','4']
        num_short_term_rps=['0','0'] -> OK
```

Tool: `lab/hevc_ltr_patch.py` (writes `IN.hevc OUT.hevc [NUM_LTR]`; it also
re-verifies its own output through `trace_headers`). The insertion is
`sps[0:171] + '1' + ue(num_ltr) + num_ltr*(8-bit POC + 1-bit used_flag) +
sps[172:]`, with the RBSP re-escaped.

## 2. Baseline: HEVC decode is live on 23E254

Unpatched `hevc_test.mp4` (ffmpeg/libx265, Main, 64x64, 5 frames), pushed to the
helper's Documents and read through the normal AVFoundation path:

```
$ spby_remote.py run "avread hevc_test.mp4"
track: 64.0x64.0 duration=1.0s nominalFrameRate=5.0
frames=5 status=2
f0 pts=0.0000 n=1 64x64 fmt=0x42475241 c41ed2c761058dc4
f1 pts=0.2000 n=1 64x64 fmt=0x42475241 7fdddda13d5c3181
f2 ... f4 ...
images 913 -> 913
verdict: no new image — decode did not execute in this process
```

`frames=5 status=2` = full decode. The image count is unchanged because the
kernel-side AVD kext decodes out-of-process; that is expected and matches the
earlier `vtprobe` result.

## 3. Patched SPS is accepted by the on-device parser

`hevc_ltr.mp4` (same 5 frames, SPS now `long_term_ref_pics_present_flag=1`,
`num_long_term_ref_pics_sps=1`):

```
$ spby_remote.py run "avread hevc_ltr.mp4"
track: 64.0x64.0 duration=1.0s nominalFrameRate=5.0
frames=1 status=3 err=Error Domain=AVFoundationErrorDomain Code=-11821
        "Cannot Decode" ... NSOSStatusErrorDomain Code=-12137
f0 pts=0.0000 n=1 64x64 fmt=0x42475241 c41ed2c761058dc4
images 913 -> 913
verdict: no new image — decode did not execute in this process
```

Reading of the result, stated as observed fact:

- The SPS carrying the long-term fields **parsed and was accepted**: the IDR
  frame decoded to a real 64x64 `BGRA` buffer (`f0 ... c41ed2c761058dc4`), the
  same checksum the baseline produced for frame 0.
- The stream then fails at `status=3`. Cause is known and intentional: with
  `long_term_ref_pics_present_flag=1`, every slice header gains
  `num_long_term_sps` and `num_long_term_pics`. Those slice bytes were **not**
  patched, so the decoder misparses the frame RPS and reports "Cannot Decode".
  The software decoder on the host reports the identical failure
  (`Could not find ref with POC 2`, `Error constructing the frame RPS`), which
  confirms the fault is the unpatched slice header and not the device.
- The 27.2 SPS-side bound (`sps_max_sub_layers_minus1 < 7 &&
  num_long_term_ref_pics_sps <= 16`) is evaluated while parsing the SPS, i.e.
  before the slice-level RPS. The SPS was therefore parsed on the target by
  AppleAVD with the field present and in range.

So the guard-only milestone is met: **the HEVC long-term-SPS parser is reachable
and live on 23E254**, reached through `VTDecompressionSession` / AVFoundation
decode, with the same bitstream reaching the kernel AVD decoder.

## 4. What this does and does not establish

Establishes: on 23E254 a crafted SPS with the long-term fields is parsed by the
on-device decoder; the parser that 27.2 hardens is present and exercised.

Does not establish: any kernel memory effect. `num_long_term_ref_pics_sps = 1`
is in range by construction. The out-of-range value (17+) that would trip a
missing bound is the destructive step, and it has not been submitted.

To make the stream fully decode end to end, the slice headers must also be
patched with a matching `num_long_term_sps`/`num_long_term_pics` and the
reference POCs made consistent. That is a validity improvement, not a
requirement for the guard-only goal, and it is not yet done.

