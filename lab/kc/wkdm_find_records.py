#!/usr/bin/env python3
"""Find every emitter of a 6-byte record: `str wT,[xR],#4` immediately followed
(or 1-2 insns later, same reg) by `strh wT2,[xR],#2` with the SAME base register.

This is the shape used by the 0x4321 sparse-page producers (0xa1f1624/0xa1f1628
in the 16KB flavor). Kernel-wide scan, prefilters on post-index encodings:
  STR  w post-index imm9=4   -> 0xB8000400 class
  STRH    post-index imm9=2  -> 0x78002400 class
"""
import struct
import sys

KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
BASE = 0xFFFFFFF007004000
d = open(KC, "rb").read()
N = len(d) // 4

words = struct.unpack_from(f"<{N}I", d, 0)

def is_str_w_post4(w):
    # encoding verified against 0xa1f1624: str w13,[x1],#4 == 0xb800442d
    return (w & 0xFFFFFC00) == 0xB8004400

def is_strh_post2(w):
    # encoding verified against 0xa1f1628: strh w15,[x1],#2 == 0x7800242f
    return (w & 0xFFFFFC00) == 0x78002400

hits = []
for i in range(N - 1):
    w0 = words[i]
    if not is_str_w_post4(w0):
        continue
    rn0 = (w0 >> 5) & 0x1F
    rt0 = w0 & 0x1F
    # look ahead up to 3 instructions for strh post #2, same Rn
    for k in range(1, 4):
        if i + k >= N:
            break
        w1 = words[i + k]
        if is_strh_post2(w1) and ((w1 >> 5) & 0x1F) == rn0:
            hits.append((i * 4 + BASE, k, rn0, rt0, w1 & 0x1F))
            break

for va, k, rn, rt, rt2 in hits:
    print(f"{va:#018x}  str w{rt},[x{rn}],#4 ; (+{k}) strh w{rt2},[x{rn}],#2")
print(f"total {len(hits)} record-emitter candidates")
