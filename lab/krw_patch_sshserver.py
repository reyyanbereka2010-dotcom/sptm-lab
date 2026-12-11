#!/usr/bin/env python3
"""Insert the `krw` command into an SSHServer.swift copy.

The kernel-r/w harness lives in JBApp/KRWRepeat.swift. This script wires it into
the helper's built-in interpreter without touching any other dispatch case.

Two source states exist in this repo and both are supported:

  * the pinned buildable commit (cacdf228): no `krwprep` command yet
  * the newer working-tree WIP: has `krwprep`

The script is idempotent and refuses to guess when an anchor is ambiguous.

Usage: krw_patch_sshserver.py <path/to/SSHServer.swift>
"""
import sys

HELP_ADDS = "          krw [status|backends|repeat|ledger|read64|write64|selftest]\n" \
            "                            repeatable kread/kwrite harness: build gate,\n" \
            "                            capability table, decmpfs stability grading\n"

HELP_ANCHORS = [
    "          krwprep [sandbox|leak|race|status]\n",
    "          id | whoami       real uid/gid of the app process\n",
]

DISPATCH_ADD = '        case "krw": out = KRWRepeat.dispatch(args: Array(parts.dropFirst()))\n'
DISPATCH_ANCHORS = [
    '        case "krwprep": out = cmdKRWPrep(args: Array(parts.dropFirst()))\n',
    '        case "uid0": out = cmdUID0()\n',
]


HELP_ADDS_RACE = "          ipcrace [ITERS] [sp|dead|mix] [SENDERS]\n" \
                 "                            port-request-table race stimulus (sends vs request teardown)\n"

DISPATCH_ADD_RACE = '        case "ipcrace": out = KRWIpcRace.run(args: Array(parts.dropFirst()))\n'


def pick(src, anchors, what):
    hits = [a for a in anchors if src.count(a) == 1]
    if len(hits) != 1:
        raise SystemExit(f"patch: {what} anchor ambiguous "
                         f"(matches={[src.count(a) for a in anchors]}) — refusing to guess")
    return hits[0]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip())
        return 2
    path = sys.argv[1]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()

    if DISPATCH_ADD in src:
        print("patch: already applied")
        return 0

    help_anchor = pick(src, HELP_ANCHORS, "help")
    dispatch_anchor = pick(src, DISPATCH_ANCHORS, "dispatch")

    src = src.replace(help_anchor, help_anchor + HELP_ADDS, 1)
    src = src.replace(dispatch_anchor, dispatch_anchor + DISPATCH_ADD, 1)
    if DISPATCH_ADD_RACE not in src:
        src = src.replace(dispatch_anchor, dispatch_anchor + DISPATCH_ADD_RACE, 1)
        src = src.replace(help_anchor, help_anchor + HELP_ADDS_RACE, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    print(f"patch: krw help + dispatch inserted (help via {help_anchor.strip()[:24]!r})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
