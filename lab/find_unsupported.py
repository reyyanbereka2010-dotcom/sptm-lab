#!/usr/bin/env python3
"""Locate the "unsupported" @%s:%d string + dump IODARTFamily cstring context."""
import os

KC_BASE = 0xFFFFFFF007004000

KC = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "kc", "kernel-24A446.decompressed")
data = open(KC, "rb").read()

s = b'"unsupported" @%s:%d\x00'
off = data.find(s)
print(f'fileoff: {off:#x}')
print(f"vmaddr:  {KC_BASE + off:#x}")

# Also dump the cstring region around it (0x825000 - 0x825300) for context
start = 0x824e00
end = 0x825300
print(f"\n=== cstrings [{start:#x}, {end:#x}) ===")
cur = start
while cur < end:
    nxt = data.find(b"\x00", cur)
    if nxt < 0 or nxt >= end:
        break
    if nxt > cur:
        try:
            txt = data[cur:nxt].decode("utf-8")
            if txt.isprintable() and len(txt) > 2:
                print(f"  {cur:#x}  {txt!r}   vm={KC_BASE + cur:#x}")
        except UnicodeDecodeError:
            pass
    cur = nxt + 1
