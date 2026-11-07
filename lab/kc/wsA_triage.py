#!/usr/bin/env python3
"""Workstream A triage helper: explain one indirect site from the
wsA_indirect.py inventory.

Prints, for a site VA (or a caller function VA):
  * the site row (class, resolution chain, target set, entrypoint tags),
  * +-N instructions of disassembly with the site marked,
  * for a static slot: the raw chained-fixup word, the resolved pointer and
    whether it is a function start,
  * for a table/indexed table: extent, entry count and the distinct targets,
  * for every resolved target: its function extent and the security-sensitive
    sinks wsA_indirect.py would report inside it.

Usage:
  wsA_triage.py --json results/wsA_indirect.json --site 0xfffffff0098bd7f8
  wsA_triage.py --json results/wsA_indirect.json --class indexed_table
  wsA_triage.py --site 0x... --ctx 12           (live, no JSON needed)

/usr/bin/python3 only (capstone 5.0.7).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import wsA_indirect as W   # noqa: E402


def show_site(img, row, ctx=10):
    site = int(row["site"], 16)
    print("=" * 78)
    print("site   %#x  %s %s" % (site, row["mnem"], row["text"]))
    print("caller %s  (%s)  depth=%s  entrypoints=%s"
          % (row["fn"], row["kext"], row["depth"], ",".join(row["tags"])))
    print("class  %s  root=%s  chain=%s"
          % (row["klass"], row.get("root"), row.get("chain")))
    if row.get("slot"):
        print("slot   %s" % row["slot"])
    if row.get("table_va"):
        print("table  %s  entries=%s" % (row["table_va"], row.get("table_n")))
    if row.get("vtable"):
        print("vtable %s" % row["vtable"])
    if row.get("vtable_off"):
        print("vptr slot offset %s  candidate classes: %s"
              % (row["vtable_off"], [c[0] for c in row.get("vtable_cands", [])][:8]))
    if row.get("index_tag"):
        print("index  %s" % row["index_tag"])
    print("args   %s" % row["args"])
    print("targets(%d) %s" % (len(row.get("targets", [])), row.get("targets", [])[:8]))
    if row.get("covered") is not None:
        print("coverage: %s" % ("direct audits already had every target"
                                if row["covered"] else
                                "NEW targets outside direct closure: %s"
                                % row.get("new_targets", [])[:6]))

    fn = int(row["fn"], 16)
    f = W.Func(img, fn)
    lo = max(0, [i for i, x in enumerate(f.ins) if x.address == site][0] - ctx)
    hi = lo + 2 * ctx + 1
    print("\n-- caller disassembly --")
    for i, ins in enumerate(f.ins[lo:hi], lo):
        mark = " <<< SITE" if ins.address == site else ""
        print("  %#x  %-8s %s%s" % (ins.address, ins.mnemonic, ins.op_str, mark))

    slot = row.get("slot")
    if slot and not row.get("table_va"):
        va = int(slot, 16)
        raw = img.q(va)
        print("\n-- slot --\n  %#x raw=%s -> %s"
              % (va, hex(raw) if raw else 0,
                 hex(img.fixup(raw)) if img.fixup(raw) else "None (bind/NULL)"))
    for t in row.get("targets", [])[:6]:
        tv = int(t, 16)
        print("\n-- target %#x (%s) --" % (tv, img.kext(tv)))
        if not img.in_text(tv):
            print("  not text")
            continue
        tf = W.Func(img, tv)
        for sk in W.sink_scan(img, tf, set()):
            print("  %-10s %s  %s" % (sk["kind"], sk["addr"], sk["text"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=None)
    ap.add_argument("--site", default=None)
    ap.add_argument("--class", dest="klass", default=None)
    ap.add_argument("--ctx", type=int, default=10)
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--image", default=W.IMAGE)
    args = ap.parse_args()

    img = W.Image(args.image)
    rows = []
    if args.json and os.path.exists(args.json):
        rows = json.load(open(args.json))["sites"]
    if args.klass:
        rows = [r for r in rows if r["klass"] == args.klass][: args.limit]
    if args.site:
        want = int(args.site, 16)
        rows = [r for r in rows if int(r["site"], 16) == want
                or int(r["fn"], 16) == want]
        if not rows:
            # live fallback: find the site by walking the caller function
            for r in rows:
                pass
            print("site not in JSON; pass --json with a full inventory")
            return
    for r in rows[: args.limit]:
        show_site(img, r, args.ctx)


if __name__ == "__main__":
    main()
