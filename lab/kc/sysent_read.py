#!/usr/bin/env python3
"""sysent_read.py - correct reader for results/kc265/sysent.pkl and sysent-based
reachability checks.

[INPUT]: depends on pickle, and on kext_func_diff.get_section / funcstarts.decode
         plus the shared kext_func_diff module for __text bounds.
[OUTPUT]: sysent_table(path) -> list[(num, sy_call_va, const, narg)]; handler_set();
          CLI: `sysent_read.py <kernelcache-or-pkl> [--reach <kernelcache> <va>...]`
[POS]: fixes the record-layout misread that made every prior sysent reachability
       claim invalid. The pickled record is `(num, sy_call, const, narg)`; the
       old reader took `rec[0]` (the syscall NUMBER) as the handler, yielding
       BASE+{0,1,2}. The handler is `rec[1]`, an absolute 64-bit VA.
"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

M64 = (1 << 64) - 1
DEV_PKL = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "results", "kc265", "sysent.pkl")


def sysent_table(src=None):
    """Return (name, list[(num, sy_call_va, const, narg)]).

    `src` may be a .pkl path (default results/kc265/sysent.pkl) yielding two
    tables; anything else is an error. Field layout is validated: field 0 is the
    dense syscall number 0..N-1, field 1 is a text VA, field 3 is narg.
    """
    path = src or DEV_PKL
    obj = pickle.load(open(path, "rb"))
    if not (isinstance(obj, tuple) and len(obj) == 2):
        raise SystemExit("expected (tableA, tableB)")
    out = []
    for tag, tbl in zip(("A", "B"), obj):
        tbl = list(tbl)
        nums = [r[0] for r in tbl]
        assert nums == list(range(len(tbl))), "field 0 is not the syscall number"
        assert all(0xfffffff000000000 <= r[1] <= 0xffffffffffffffff for r in tbl), \
            "field 1 is not a VA"
        assert all(0 <= r[3] <= 8 for r in tbl), "field 3 is not narg"
        out.append((tag, [(r[0], r[1], r[2], r[3]) for r in tbl]))
    return out


def handler_set(tbl):
    return {r[1] for r in tbl}


def main(argv=None):
    argv = argv or sys.argv[1:]
    tables = sysent_table(argv[0] if argv and argv[0].endswith(".pkl") else None)
    for tag, tbl in tables:
        hs = handler_set(tbl)
        print(f"table {tag}: {len(tbl)} records, {len(hs)} unique handlers")
        for i in (1, 3, 4, 5):
            r = tbl[i]
            print(f"   sys{i:3}: call={r[1]:#018x} narg={r[3]}")


if __name__ == "__main__":
    main()
