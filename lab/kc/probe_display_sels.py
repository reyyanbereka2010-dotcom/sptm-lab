#!/usr/bin/env python3
"""Per-selector probe of an IOKit user client (default: the display client).

Why per-selector.  A single full-service `selsweep` of AppleCLCD2 blocks on a
selector (see STATUS §161: selector 6 under nonzero input), which wedges the SSH
connection for the whole command and loses the digest.  One selector per SSH
command localises the blocking selector and still maps the live ones; each SSH
connection runs on its own app thread, so a wedged selector costs only that
command and the next connection recovers.

Each probe uses zeroed input (`pats=1`) — the least likely to touch a write
path.  Note (STATUS §161 §4): `kIOReturnBadArgument` is also a legal *handler*
return, so a zeroed-input "no response" can still be an accepted shape whose
handler rejects the zero input; confirm coverage with a `pats=4` sweep once the
map is known.  Stops after MAXBLOCK timeouts so an unbounded number of blocked
connection threads are not leaked into the app.

Usage:
  probe_display_sels.py [SERVICE] [FIRSTSEL]
  probe_display_sels.py IOMobileFramebuffer 0
"""
import re
import subprocess
import sys

SVC = sys.argv[1] if len(sys.argv) > 1 else "IOMobileFramebuffer"
SELS = range(int(sys.argv[2]) if len(sys.argv) > 2 else 0, 59)
MAXBLOCK = 3
SSHTO = 20

runner = ["/usr/bin/python3", "lab/spby_remote.py", "run"]


def run(cmd, to):
    p = subprocess.run(runner + [cmd, "--timeout", str(to)],
                       capture_output=True, text=True, timeout=to + 60)
    return p.stdout


def main():
    results, blocked, nblock = {}, [], 0
    for sel in SELS:
        out = run(f"selsweep svc={SVC} sel={sel} pats=1 secs=6", SSHTO)
        if "total calls:" not in out:
            blocked.append(sel)
            nblock += 1
            print(f"sel {sel:2d}: BLOCK/timeout", flush=True)
            if nblock >= MAXBLOCK:
                print(f"stopping after {nblock} block(s)", flush=True)
                break
            continue
        reached = re.findall(
            r"si=\s*(\d+)\s+st=(\S+)\s+so=\s*(\d+)\s+sos=(\S+)\s+->\s+(\S+)", out)
        results[sel] = reached
        tag = " ".join(f"[{a}/{b}/{c}/{d}->{e}]" for a, b, c, d, e in reached)
        print(f"sel {sel:2d}: {len(reached)} reached {tag}", flush=True)

    print(f"\n=== summary === {SVC}")
    print("live sels:", sorted(s for s in results if results[s]))
    print("all-BadArgument sels:",
          sorted(s for s in results if not results[s]))
    print("blocked sels:", blocked)


if __name__ == "__main__":
    main()
