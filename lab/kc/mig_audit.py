#!/usr/bin/env python3
"""Workstream C -- kernel MIG subsystem routine audit (24A446).

Why this exists.  STATUS 152 audited the *BSD syscall table* and the *Mach trap
table* for stores with attacker-controlled index/pointer provenance.  A third,
distinct kernel entry class was never covered: the **MIG subsystem routines**
reached from userspace with `mach_msg` through `ipc_kobject_server` (task /
thread_act / mach_port / mach_vm / mach_host / mach_voucher / memory_entry /
clock / vm32_map / processor / ...).  Those tables live in `__DATA_CONST` and
are dispatched by `*_server_routine` stubs, which is why the syscall/trap graph
walk did not see them.

This tool:
  1. decodes each `*_server_routine` stub to recover (table_base, start, count);
  2. resolves every routine pointer in that table (chained-fixup aware);
  3. builds the direct call graph and the transitive closure from those roots;
  4. runs the same sink detector WS-A uses (register-indexed store, store
     through a fetched pointer, copyin dest, copy-shaped callee) over the
     closure, recording the index/via provenance tag for each hit;
  5. ranks the hits by whether the index/via traces to an incoming argument
     (`arg:`), a memory load (`ld(`), or a per-cpu base.

Only /usr/bin/python3 (capstone 5.0.7).
"""
import argparse
import bisect
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import capstone                                                   # noqa: E402
from capstone import arm64                                        # noqa: E402
from capstone.arm64_const import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM  # noqa: E402

import wsA_indirect as W                                          # noqa: E402

# The subsystems an unprivileged app can drive with its own task/threads/ports
# (self task, self threads, its own port space, its own vm map) or a public port
# (host, clock, bootstrap).  Privileged subsystems (host_priv, processor,
# processor_set, ...) are parsed but flagged so the ranking is honest.
APP_SUBS = {
    "task_server_routine", "thread_act_server_routine",
    "mach_port_server_routine", "mach_vm_server_routine",
    "mach_host_server_routine", "mach_voucher_server_routine",
    "memory_entry_server_routine", "clock_server_routine",
    "vm32_map_server_routine", "task_restartable_server_routine",
}
PRIV_SUBS = {
    "host_priv_server_routine", "processor_server_routine",
    "processor_set_server_routine", "mach_eventlink_server_routine",
    "catch_exc_server_routine", "catch_mach_exc_server_routine",
    "is_iokit_server_routine",
}


def parse_imm(s):
    """Parse a capstone immediate operand like `#0x42`, `#8`, `#0xae, lsl #12`
    into an int (honouring the optional lsl)."""
    s = s.strip()
    if not s.startswith("#"):
        return None
    s = s[1:].strip()
    shift = 0
    if ", lsl #" in s:
        s, sh = s.split(", lsl #", 1)
        try:
            shift = int(sh, 0)
        except ValueError:
            shift = 0
        s = s.strip()
    try:
        return int(s, 0) << shift
    except ValueError:
        return None


def parse_stub(img, name):
    """Decode a `*_server_routine` stub -> (table_base, start, count, field_off,
    stride) or None.

    Every stub has this shape (verified against the manual decode of task /
    thread_act / mach_port / mach_host / mach_vm):

        ldr   w8, [x0, #0x1c]        ; msgh_id
        sub   w9, w8, #C1            ; or: mov w9,#-C1 ; add w9,w8,w9
        cmn   w9, #C2                ; w9 + C2  (carry set  <=>  in range)
        b.hs  <table>
        mov   x0, #0
        ret                          ; out of range -> NULL routine
    <table>:
        sub   w8, w8, #start         ; (form A)
        mov   w9, #FIELD
        orr   x8, x9, x8, lsl #5
        adrp  x9, <page>
        add   x9, x9, #<lo>          ; x9 = table base
        ldr   x0, [x9, x8]           ; x0 = table[FIELD + (id - start)*32]
        ret

    so start = C1 - C2, count = C2 + 1, and the occupied slots run
    base+FIELD .. base+FIELD+(count-1)*32.
    """
    va = None
    for a, n in img.syms().items():
        if n == name:
            va = int(a)
            break
    if va is None:
        return None
    f = W.Func(img, va)
    base = None
    pending_page = None
    c1 = None
    c2 = None
    mov_w9 = None            # last positive immediate loaded into w9
    for ins in f.ins[:28]:
        m, o = ins.mnemonic, ins.op_str
        if m == "adrp":
            reg = o.split(",")[0].strip()
            imm = parse_imm(o.split(",", 1)[1])
            if imm is not None:
                pending_page = (reg, imm)
        elif m == "add" and pending_page and o.startswith(pending_page[0]):
            parts = [p.strip() for p in o.split(",")]
            if len(parts) == 3 and parts[1] == pending_page[0]:
                imm = parse_imm(parts[2])
                if imm is not None:
                    base = pending_page[1] + imm
        elif m == "sub" and o.startswith("w9, w8,"):
            imm = parse_imm(o.split(",", 2)[2])
            if imm is not None:
                c1 = imm
        elif m == "mov" and o.startswith("w9, "):
            imm = parse_imm(o.split(",", 1)[1])
            if imm is not None and imm < 0:
                c1 = -imm               # mov w9,#-C1 ; add w9,w8,w9
            elif imm is not None:
                mov_w9 = imm            # candidate field offset
        elif m == "cmn" and o.startswith("w9,"):
            imm = parse_imm(o.split(",", 1)[1])
            if imm is not None:
                c2 = imm
    if base is None or c1 is None or c2 is None:
        return None
    start = c1 - c2
    count = c2 + 1
    field_off = mov_w9 if mov_w9 is not None else 8
    return base, start, count, field_off, 32


def collect_routines(img, subs, verbose=False):
    roots = {}          # routine_va -> dict(sub, msgh_id)
    tabs = []
    for name in sorted(subs):
        p = parse_stub(img, name)
        if p is None:
            if verbose:
                print("  !! parse failed:", name)
            continue
        base, start, count, foff, stride = p
        got = 0
        for i in range(count):
            w = img.q(base + foff + i * stride)
            t = img.fixup(w)
            if t is None or not img.in_text(t):
                continue
            if img.fn_of(t) is None:
                continue
            roots.setdefault(t, dict(sub=name, msgh_id=start + i))
            got += 1
        tabs.append(dict(sub=name, table=W.hx(base), start=start, count=count,
                         stride=stride, resolved=got))
        if verbose:
            print("  %-34s table %#x start %#x count %d -> %d routines"
                  % (name, base, start, count, got))
    return roots, tabs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=os.path.join(
        HERE, "kernel-24A446.decompressed"))
    ap.add_argument("--json")
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    img = W.Image(args.image)
    print("[*] parsing server-routine stubs")
    roots, tabs = collect_routines(img, APP_SUBS | PRIV_SUBS,
                                   verbose=True)
    napp = sum(1 for v in roots.values() if v["sub"] in APP_SUBS)
    print("[*] %d routine pointers (%d app-reachable subsystems)"
          % (len(roots), napp))

    print("[*] building direct call graph")
    edges, raw = W.build_graph(img)
    print("    %d callers, %d raw edges" % (len(edges), raw))

    # closure from the MIG roots
    depth = {}
    dq = collections.deque()
    for r in roots:
        depth[r] = 0
        dq.append(r)
    while dq:
        u = dq.popleft()
        if depth[u] >= args.depth:
            continue
        for v in edges.get(u, ()):
            if v not in depth:
                depth[v] = depth[u] + 1
                dq.append(v)
    print("[*] closure (depth<=%d): %d functions" % (args.depth, len(depth)))

    # sink scan over the closure
    fns = sorted(depth)
    copyish = W.find_copyish(img, fns)
    print("    %d copy-shaped callees" % len(copyish))
    hits = []
    for fn in fns:
        f = W.Func(img, fn)
        try:
            sk = W.sink_scan(img, f, copyish)
        except Exception:
            continue
        for s in sk:
            s["fn"] = W.hx(fn)
            s["depth"] = depth[fn]
            s["kext"] = img.kext(fn)
            hits.append(s)
    print("[*] sinks in closure: %s"
          % collections.Counter(s["kind"] for s in hits))

    # rank: index/via that traces to an argument or a memory load
    def hot(s):
        tag = s.get("index") or s.get("via") or ""
        return tag.startswith(("arg:", "ld(", "mem", "derived", "percpu"))

    hot_hits = [s for s in hits if hot(s)]
    print("[*] hot sinks (arg/ld-derived index or via): %d" % len(hot_hits))

    def rank(s):
        tag = s.get("index") or s.get("via") or ""
        pri = 0 if tag.startswith("arg:") else 1
        return (s["kind"] != "idx_store", pri, s["depth"], s["fn"])

    hot_hits.sort(key=rank)
    for s in hot_hits[:60]:
        print("  d%-2d %-10s %s  %-34s idx/via=%s"
              % (s["depth"], s["kind"], s["addr"], s["text"][:34],
                 s.get("index") or s.get("via")))

    if args.json:
        out = dict(image=args.image, tables=tabs,
                   roots={W.hx(k): v for k, v in roots.items()},
                   closure=len(depth), sinks=len(hits),
                   hot=hot_hits)
        json.dump(out, open(args.json, "w"), indent=1)
        print("[*] wrote", args.json)


if __name__ == "__main__":
    main()
