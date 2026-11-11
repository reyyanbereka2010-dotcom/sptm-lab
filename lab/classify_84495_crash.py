#!/usr/bin/env python3
"""Classify iOS kernel panic reports against the CVE-2026-84495 candidates.

Device-side test oracle for the two 84495-plausible sites on iPhone SE 3 /
A15 (iPhone14,6), 24A446. The probe never returns a userspace code on a hit —
a hit is a **kernel panic** — so the only evidence surface is the panic `.ips`
the device drops on reboot. This tool turns that report into an answer to one
question: *did the faulting PC land in a 84495 candidate, in the neighbouring
112507 request-table band, in the known 112477 IOSurface class, or somewhere
else entirely?*

Slide convention (verified against the §268 ground truth in STATUS.md):
    static = runtime - `KernelCache slide`
e.g. 0xfffffff048496014 - 0x3e24c000 = 0xfffffff00a24a014 (`lck_mtx_lock`).

Ranges are static 24A446 addresses. The two candidate bounds were measured on
`lab/kc/kernel-24A446.decompressed`; the 112507 band is the union of the four
request-table functions (`{cancel,type,sparm,alloc}`) and is disjoint from
`_ipc_port_dnnotify`.

Usage:
    classify_84495_crash.py [FILE ...] [--json OUT] [--quiet]
    (no FILE -> every results/**/*.ips that mentions panicString)
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))      # .../lab
ROOT = os.path.dirname(HERE)                            # repo root
sys.path.insert(0, os.path.join(ROOT, "lab/kc"))

import func_index  # noqa: E402

# static ranges, most specific first: (label, lo, hi, kind, note)
RANGES = [
    ("84495-plausible-1", 0xfffffff00a215e24, 0xfffffff00a215f18,
     "_ipc_port_dnnotify",
     "dead-name notify walk; restructured guards, read-only walk + table stores"),
    ("84495-plausible-2", 0xfffffff00aa064c4, 0xfffffff00aa065fc,
     "IOSKMapper::free",
     "mapper object teardown; A->B adds release of [x19+0x18] + ldaddl -1 on [x19+0x10]"),
    ("112507-band", 0xfffffff00a21475c, 0xfffffff00a21512c,
     "ipc_port_request_{alloc,sparm,type,cancel}",
     "request-table OOB index consumer band; NOT dnnotify"),
    ("112477-null-lock", 0xfffffff00a24a000, 0xfffffff00a24a02c,
     "lck_mtx_lock",
     "iosurface notify null-lock DoS; the 11-07 panic PC"),
]

# Known static frames of the 2026-11-07 112477 panic (lab/kc/kernel-24A446).
KNOWN_FRAMES = {
    0xfffffff009c5c408: "112477 IOSurface notify walk retaddr",
    0xfffffff009c49ab4: "112477 IOSurface notify walk entry",
    0xfffffff009c4d2d4: "112477 IOSurface client notify entrypoint",
    0xfffffff009976540: "112477 IOGPUFamily completion broadcast",
    0xfffffff0081b3e3c: "112477 AGXG14P completion",
    0xfffffff00a24a014: "112477 lck_mtx_lock (data abort, far=0x8)",
}

RE_SLIDE = re.compile(r"KernelCache slide:\s*(0x[0-9a-fA-F]+)")
RE_BASE = re.compile(r"KernelCache base:\s*(0x[0-9a-fA-F]+)")
RE_PC = re.compile(r"\bat pc (0x[0-9a-fA-F]+)")
RE_CALLER = re.compile(r"caller (0x[0-9a-fA-F]+)")
RE_LR = re.compile(r"lr:\s*(0x[0-9a-fA-F]+)")
RE_PROD = re.compile(r'"product"\s*:\s*"([^"]+)"')
RE_OSVER = re.compile(r"iPhone OS ([0-9.]+ \([0-9A-Za-z]+\))")
RE_BT_LINE = re.compile(r"^[ \t]*lr:\s*(0x[0-9a-fA-F]+)", re.M)


def parse(path):
    raw = open(path, errors="replace").read()
    rec = {"path": path, "name": os.path.basename(path)}
    i = raw.find("\n{")
    if raw.startswith("{"):
        try:
            hdr = json.loads(raw[:i] if i > 0 else raw)
            rec["bug_type"] = hdr.get("bug_type")
            rec["os_version"] = hdr.get("os_version")
            rec["timestamp"] = hdr.get("timestamp")
        except Exception:
            rec["header_json"] = "malformed"
    if not rec.get("os_version"):
        m = RE_OSVER.search(raw)
        rec["os_version"] = m.group(1) if m else None
    m = RE_PROD.search(raw)
    rec["product"] = m.group(1) if m else None

    def one(rx):
        m = rx.search(raw)
        return int(m.group(1), 16) if m else None

    rec["slide"] = one(RE_SLIDE)
    rec["base"] = one(RE_BASE)
    rec["pc"] = one(RE_PC)
    rec["caller"] = one(RE_CALLER)
    rec["lr"] = one(RE_LR)
    # First `lr:` in the panicString is the fault lr; the rest are the backtrace.
    frames = [int(x, 16) for x in RE_BT_LINE.findall(raw)]
    rec["frames"] = frames[:64]
    ps = re.search(r"panicString\s*:\s*\"", raw)
    rec["parsed_json"] = rec.get("header_json") != "malformed" or "panicString" in raw
    rec["has_panic_string"] = "panicString" in raw
    del ps
    return rec


def range_of(addr):
    for label, lo, hi, kind, note in RANGES:
        if lo <= addr < hi:
            return {"label": label, "kind": kind, "note": note, "lo": lo, "hi": hi}
    return None


def classify_addr(index, addr, slide):
    st = addr - slide
    r = range_of(st)
    if r:
        return {"addr": addr, "static": st, "verdict": r["label"],
                "kind": r["kind"], "note": r["note"], "where": "candidate-range"}
    if st in KNOWN_FRAMES:
        return {"addr": addr, "static": st, "verdict": "112477-frame",
                "kind": KNOWN_FRAMES[st], "where": "known-frame"}
    nm, f = func_index.label(index, st, "a")
    if f:
        return {"addr": addr, "static": st, "verdict": "core-kernel",
                "kind": nm or "unnamed", "where": "core-text",
                "start": f["start"], "end": f["end"], "off": f["off"]}
    m = index["meta"]
    if m["text_lo"] <= st <= m["text_hi"]:
        return {"addr": addr, "static": st, "verdict": "core-kernel",
                "kind": "unnamed", "where": "core-text"}
    return {"addr": addr, "static": st, "verdict": "outside-core",
            "kind": "sub-kext / boot range", "where": "outside"}


def classify_file(index, path):
    rec = parse(path)
    slide = rec.get("slide")
    rec["addresses"] = []
    if slide is None:
        rec["verdict"] = "unparseable"
        return rec
    seen = set()
    order = [("pc", rec.get("pc")), ("caller", rec.get("caller"))]
    order += [("frame", a) for a in rec.get("frames", [])]
    if rec.get("lr") is not None and rec["lr"] != rec.get("pc"):
        order.insert(1, ("lr", rec["lr"]))
    for role, addr in order:
        if addr is None or addr in seen:
            continue
        seen.add(addr)
        c = classify_addr(index, addr, slide)
        c["role"] = role
        rec["addresses"].append(c)

    hits = [c for c in rec["addresses"] if c["verdict"].startswith("84495-plausible")]
    band = [c for c in rec["addresses"] if c["verdict"] == "112507-band"]
    # `112477-frame` entries are specific 112477 return addresses (match on any
    # frame). `112477-null-lock` is the *generic* `lck_mtx_lock` function, so it
    # only marks 112477 when it is the faulting PC (as in the 11-07 panic);
    # `lck_mtx_lock` in a backtrace is ubiquitous, and matching it there would
    # re-label an unrelated DART/GPU panic as 112477-class.
    iso = [c for c in rec["addresses"]
           if c["verdict"] == "112477-frame"
           or (c["verdict"] == "112477-null-lock" and c["role"] == "pc")]
    if hits:
        rec["verdict"] = "HIT-84495"
        rec["hit"] = hits[0]["kind"]
    elif band:
        rec["verdict"] = "112507-class"
    elif iso:
        rec["verdict"] = "112477-class"
    else:
        rec["verdict"] = "no-candidate-range"
    return rec


def render(rec, quiet=False):
    out = []
    if quiet:
        return "%-56s %s" % (rec["name"], rec.get("verdict"))
    out.append("== %s" % rec["path"])
    out.append("   product=%s build=%s bug_type=%s ts=%s"
               % (rec.get("product"), rec.get("os_version"), rec.get("bug_type"),
                  rec.get("timestamp")))
    if rec.get("slide") is not None:
        out.append("   KernelCache slide=%#x base=%#x  (static = runtime - slide)"
                   % (rec["slide"], rec.get("base") or 0))
    if rec.get("verdict") == "unparseable":
        out.append("   !! no KernelCache slide found (not a kernel panic, or new format)")
        return "\n".join(out)
    for c in rec["addresses"]:
        if c["where"] == "candidate-range":
            out.append("   %-6s %#x -> %#x  **%s** [%s]  (%s)"
                       % (c["role"], c["addr"], c["static"], c["verdict"],
                          c["kind"], c["note"]))
        elif c["where"] == "known-frame":
            out.append("   %-6s %#x -> %#x  %s: %s"
                       % (c["role"], c["addr"], c["static"], c["verdict"], c["kind"]))
        elif c["where"] == "core-text":
            span = (" [%#x-%#x +%#x]" % (c["start"], c["end"], c["off"])
                    if "start" in c else "")
            out.append("   %-6s %#x -> %#x  core-kernel: %s%s"
                       % (c["role"], c["addr"], c["static"], c["kind"], span))
        else:
            out.append("   %-6s %#x -> %#x  outside core text (%s)"
                       % (c["role"], c["addr"], c["static"], c["kind"]))
    out.append("   VERDICT: %s%s" % (rec["verdict"],
               ("  hit=%s" % rec["hit"]) if rec.get("hit") else ""))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--json", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    paths = args.files
    if not paths:
        cand = []
        for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "results")):
            for fn in files:
                if fn.endswith(".ips"):
                    cand.append(os.path.join(dirpath, fn))
        paths = [p for p in sorted(cand)
                 if "panicString" in open(p, errors="replace").read()]
    if not paths:
        print("no panic .ips found")
        return 1

    index = func_index.load()
    recs = [classify_file(index, p) for p in paths]

    print("classify_84495_crash — %d report(s), index A=%s/B=%s"
          % (len(recs), index["meta"]["kernel_a"], index["meta"]["kernel_b"]))
    print()
    for r in recs:
        print(render(r, quiet=args.quiet))
        if not args.quiet:
            print()

    n_hit = sum(1 for r in recs if r["verdict"] == "HIT-84495")
    n_112507 = sum(1 for r in recs if r["verdict"] == "112507-class")
    n_112477 = sum(1 for r in recs if r["verdict"] == "112477-class")
    n_none = sum(1 for r in recs if r["verdict"] == "no-candidate-range")
    n_bad = sum(1 for r in recs if r["verdict"] == "unparseable")
    print("summary: HIT-84495=%d  112507-class=%d  112477-class=%d  "
          "no-candidate-range=%d  unparseable=%d"
          % (n_hit, n_112507, n_112477, n_none, n_bad))
    print("HIT84495: %s" % ("YES" if n_hit else "no"))

    if args.json:
        json.dump(recs, open(args.json, "w"), indent=1)
        print("[written %s]" % args.json)
    return 2 if n_hit else 0


if __name__ == "__main__":
    sys.exit(main())
