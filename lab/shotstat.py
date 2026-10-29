#!/usr/bin/env python3
"""Report mean RGB and luminance of screenshots, to detect display-state changes.

Written because a screenshot's *file size* cannot detect colour inversion: an
inverted full-colour screen compresses to almost the same size as a normal one,
so a size-based before/after test reports "unchanged" for the exact symptom it is
supposed to catch. That mistake was made once here and cost a wrong conclusion.
Pixels are the only honest signal.

A dark-themed UI that has been colour-inverted jumps from ~0.10 mean luminance to
~0.85. Anything above a 0.4 delta between frames is a display-state change, not
UI variation.

Usage:
  shotstat.py <png> [<png> ...]
"""
import sys

from PIL import Image


def stats(path):
    im = Image.open(path).convert("RGB")
    small = im.resize((64, 64))
    px = list(small.getdata())
    n = len(px)
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    luma = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
    return r, g, b, luma


def main(argv):
    prev = None
    for p in argv:
        try:
            r, g, b, luma = stats(p)
        except Exception as e:
            print(f"{p}: ERROR {e}")
            continue
        delta = "" if prev is None else f"  delta={luma - prev:+.3f}"
        flag = ""
        if prev is not None and abs(luma - prev) > 0.4:
            flag = "   <-- DISPLAY STATE CHANGE"
        print(f"{p.split('/')[-1]:24s} R={r:6.1f} G={g:6.1f} B={b:6.1f} "
              f"luma={luma:.3f}{delta}{flag}")
        prev = luma
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
