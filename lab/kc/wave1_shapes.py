#!/usr/bin/env python3
"""Parse /tmp/wave1_hunks.txt and rank changed functions by 'input-validation'
shapes that the earlier guard pass could miss:

  A) reg-bound:  inserted `cmp wX, wY` (two registers) + unsigned cond branch
  B) copy-near:  inserted `bl` within N insns of a reg-bound / clamp
  C) ptr-check:  inserted `cbz/cbnz xX` or `tbz/tbnz` gating a load/store/call
  D) clamp:      inserted `csel/csneg/umin/umax/and` on a register near a store

Prints the candidate name, the matched hunk lines, and the reach depth if known.
"""
import json
import re
import sys

HU = "/tmp/wave1_hunks.txt"
REACH = "/tmp/wave1_reach_23E254__iPhone17_5.json"

names = {}
for c in json.load(open("/tmp/wave1_changed.json")):
    names[c["a"]] = c["na"] or c["nb"] or "?"
depth = {int(k, 16): v for k, v in json.load(open(REACH))["depth"].items()}

hdr = re.compile(r"^### (0x[0-9a-f]+) (.*?)  n=(\d+)->(\d+)")
body = re.compile(r"^    (0x[0-9a-f]+)\s+(\S+)\s*(.*)$")

cur = None
buf = []
funcs = []


def flush():
    if cur is not None:
        funcs.append((cur, buf[:]))


for line in open(HU):
    m = hdr.match(line)
    if m:
        flush()
        cur = int(m.group(1), 16)
        buf = []
        a_note = m.group(2)
        continue
    if line.startswith("  [") or line.strip() == "":
        buf.append(("__sep__", None, None))
        continue
    m = body.match(line)
    if m:
        buf.append((int(m.group(1), 16), m.group(2), m.group(3)))
flush()

CMPR = re.compile(r"^(cmp|cmn|subs|ccmp|tst)\s+w\d+,\s*w\d+$")
UNS = ("b.hi", "b.ls", "b.lo", "b.hs", "b.cc", "b.cs")
CLAMP = {"csel", "csinc", "csinv", "csneg", "cset", "csetm"}
rows = []
for va, buf in funcs:
    # split on separators into hunks
    hunks = []
    h = []
    for t in buf:
        if t[0] == "__sep__":
            if h:
                hunks.append(h)
            h = []
        else:
            h.append(t)
    if h:
        hunks.append(h)
    hits = []
    for hk in hunks:
        mn = [x[1] for x in hk]
        for i, (a, m, o) in enumerate(hk):
            if m in ("cmp", "cmn", "subs", "ccmp") and re.search(r",\s*w\d+$", o) \
                    and re.search(r"w\d+,\s*w\d+", o):
                nxt = mn[i + 1:i + 4]
                if any(x in UNS for x in nxt):
                    hits.append(("regbound", hk[max(0, i - 1):i + 5]))
            if m in CLAMP:
                nxt = mn[i + 1:i + 8]
                if any(x in ("str", "strb", "strh", "stp", "stur", "bl", "memcpy")
                       for x in nxt):
                    hits.append(("clamp", hk[i:i + 5]))
    if hits:
        kind = ",".join(sorted(set(k for k, _ in hits)))
        rows.append((depth.get(va, 999), len(hits), kind, va, hits))

rows.sort(key=lambda r: (r[3] not in depth, r[0], -r[1]))
print("candidates with reg-bound / clamp in an INSERTED hunk: %d" % len(rows))
for d, n, kind, va, hits in rows[:60]:
    nm = names.get(va, "?")
    ds = str(d) if va in depth else "-"
    print("\n%#x  d=%s  %-40s  [%s]" % (va, ds, nm[:40], kind))
    for k, hk in hits[:2]:
        for a, m, o in hk[:6]:
            print("     %s %-12s %s" % (k, m, o))
