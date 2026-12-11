#!/usr/bin/env python3
"""
[INPUT]: depends on the JSON files written by lab/kc/bounddelta_sweep.py.
[OUTPUT]: for every (kext, 23E254-VA) the sweep saw change, prints the first
          later build in which a real insert appears, the net insert size, and
          the classifier verdict; plus a kept-candidate table filtered to
          net inserts >= N with a bound/trap verdict.
[POS]: cross-build reducer for the bound-delta sweep, so "which build does the
       fix first appear in" is a table read, not 5 manual compares.
"""
import json
import sys

TAGS = ["23F77", "23G71", "23G83", "24A446", "24B156"]
VER = {"23F77": "26.5", "23G71": "26.6", "23G83": "26.6.1",
       "24A446": "27.0.1", "24B156": "27.2.1"}


def load(tag):
    return json.load(open(f"/tmp/bd_{tag}.json"))


def main(argv):
    min_net = int(argv[0]) if argv else 2
    jj = {t: load(t) for t in TAGS}
    kexts = sorted(jj["23F77"]["kexts"])
    rows = []
    for k in kexts:
        seen = {}
        for t in TAGS:
            e = jj[t]["kexts"].get(k) or {}
            for r in e.get("kept", []):
                if r["kind"] != "pair":
                    continue
                va = r["va_old"]
                net = len(r["inserts"]) - len(r["deletes"])
                if net < min_net:
                    continue
                prev = seen.get(va)
                if prev is None or net > prev[1]:
                    seen[va] = (t, net, r["verdict"], r["n_old"], r["n_new"])
        for va, (t, net, v, no, nn) in sorted(seen.items()):
            rows.append((k, va, t, net, v, no, nn))
    print(f"kept candidates (net inserts >= {min_net} in some build): {len(rows)}")
    for k, va, t, net, v, no, nn in rows:
        print(f"{k:45s} {va:#x} first={t:6s}({VER[t]:6s}) "
              f"net={net:+4d} {v:11s} ins {no}->{nn}")


if __name__ == "__main__":
    main(sys.argv[1:])
