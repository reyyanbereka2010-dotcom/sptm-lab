#!/usr/bin/env python3
"""
sptm_symexec.py — Stage A: symbolic execution pass over SPTM handler code
(iPhone SE 3 / A15, iOS 27.0.1).

Triage automation for the code paths sptm_diff.py flags as changed: loads
the SPTM binary with angr, makes the request-block registers symbolic
(x0..x3 — the SPTM call convention: x0 = request id, x1..x3 = args), and
searches for the classic first-pass signals from the plan:

  - errored states    : invalid memory reads/writes, NULL derefs, and other
                        SimError conditions angr catches along the path
  - unconstrained     : successors with a fully symbolic jump target —
                        the control-flow-hijack signature
  - active remainder  : paths that ran to the step budget without a signal

Requires angr (pip3 install angr). This is a first-pass harness: every
finding it reports needs human triage against the real firmware.

Usage:
  python3 sptm_symexec.py sptm_27.0.1.bin --addr 0x10000
  python3 sptm_symexec.py sptm_27.0.1.bin --symbol sptm_handle_map_page
  python3 sptm_symexec.py sptm_27.0.1.bin --raw --base 0x100000
"""

import argparse
import sys
from datetime import datetime

try:
    import angr
except ImportError:
    print("[!] angr is required: pip3 install angr")
    sys.exit(1)


def load_project(path: str, raw: bool, base: int):
    """Load the SPTM binary. Mach-O images load via cle directly; raw flat
    images load as a blob at --base."""
    if raw:
        return angr.Project(
            path,
            main_opts={"backend": "blob", "base_addr": base, "arch": "AArch64"},
            auto_load_libs=False,
        )
    return angr.Project(path, auto_load_libs=False)


def find_entry(project, addr, symbol):
    """Resolve the analysis entry: explicit --addr, or a symbol name via a
    fast CFG pass."""
    if addr is not None:
        return addr
    if symbol is None:
        raise ValueError("provide --addr or --symbol")
    cfg = project.analyses.CFGFast(normalize=True)
    for node in cfg.nodes():
        if node.name == symbol or node.name.lstrip("_") == symbol.lstrip("_"):
            return node.addr
    raise ValueError(f"symbol '{symbol}' not found in CFG")


def make_entry_state(project, entry: int):
    """Entry state with the SPTM request block fully symbolic.
    x0 (request id) is constrained to the implemented request range."""
    state = project.factory.blank_state(addr=entry)
    x0 = state.solver.BVS("req_id", 64, explicit_name=True)
    x1 = state.solver.BVS("req_arg1", 64, explicit_name=True)
    x2 = state.solver.BVS("req_arg2", 64, explicit_name=True)
    x3 = state.solver.BVS("req_arg3", 64, explicit_name=True)
    state.solver.add(x0 < 0x100)          # request ids are a small enum
    state.regs.x0 = x0
    state.regs.x1 = x1
    state.regs.x2 = x2
    state.regs.x3 = x3
    return state


def regs_snapshot(state) -> str:
    parts = []
    for name in ("x0", "x1", "x2", "x3", "pc"):
        try:
            v = state.regs.load(name)
            parts.append(f"{name}={state.solver.eval(v):#x}")
        except Exception:
            parts.append(f"{name}=?")
    return " ".join(parts)


def run(state, steps: int):
    simgr = project_simgr(state)
    simgr.run(n=steps)
    return simgr


def project_simgr(state):
    return state.project.factory.simgr(state)


def write_report(path: str, meta: dict, simgr) -> int:
    lines = [
        "# sptm_symexec findings",
        f"# binary : {meta['binary']}",
        f"# entry  : {meta['entry']:#x}",
        f"# steps  : {meta['steps']}",
        f"# generated: {datetime.now().isoformat(timespec='seconds')}",
        "# note: first-pass automation — every finding needs human triage",
        "#",
    ]
    count = 0

    errored = getattr(simgr, "errored", [])
    if errored:
        lines.append(f"\n== errored states ({len(errored)}) — deref/NULL/memory-error signals ==")
        for rec in errored:
            count += 1
            err = type(rec.error).__name__ if rec.error is not None else "Unknown"
            lines.append(f"\n[{count}] error={err}")
            lines.append(f"    regs: {regs_snapshot(rec.state)}")
            if rec.error is not None:
                msg = str(rec.error).strip().splitlines()
                lines.append(f"    detail: {msg[0] if msg else ''}")

    unconstrained = simgr.stashes.get("unconstrained", [])
    if unconstrained:
        lines.append(f"\n== unconstrained states ({len(unconstrained)}) — "
                     "symbolic jump target: control-flow-hijack candidates ==")
        for st in unconstrained:
            count += 1
            lines.append(f"\n[{count}] unconstrained")
            lines.append(f"    regs: {regs_snapshot(st)}")

    active = simgr.active
    lines.append(f"\n== active remainder ({len(active)}) — no signal within step budget ==")
    for st in active[:8]:
        lines.append(f"    regs: {regs_snapshot(st)}")

    if count == 0:
        lines.append("\n== no errored/unconstrained states found in this pass ==")

    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return count


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Stage A: angr symbolic execution pass over SPTM handlers")
    ap.add_argument("binary", help="SPTM binary (Mach-O, or --raw flat image)")
    ap.add_argument("--addr", type=lambda s: int(s, 0), help="handler entry address")
    ap.add_argument("--symbol", help="handler symbol name (resolved via CFGFast)")
    ap.add_argument("--raw", action="store_true", help="binary is a raw flat image")
    ap.add_argument("--base", type=lambda s: int(s, 0), default=0x100000,
                    help="base address for --raw blobs (default 0x100000)")
    ap.add_argument("--steps", type=int, default=2000,
                    help="symbolic step budget (default 2000)")
    ap.add_argument("--out", help="findings path (default symexec_findings_<ts>.txt)")
    args = ap.parse_args()

    try:
        project = load_project(args.binary, args.raw, args.base)
        entry = find_entry(project, args.addr, args.symbol)
        state = make_entry_state(project, entry)
        simgr = run(state, args.steps)
    except ValueError as e:
        print(f"[!] {e}")
        return 1
    except Exception as e:
        print(f"[!] angr run failed: {e}")
        return 1

    out_path = args.out or datetime.now().strftime("symexec_findings_%Y%m%d-%H%M%S.txt")
    count = write_report(out_path, {
        "binary": args.binary,
        "entry": entry,
        "steps": args.steps,
    }, simgr)

    print(f"[+] findings written: {out_path} ({count} signal state(s))")
    print("[*] triage the report, then fold confirmed paths into the findings diff")
    return 0


if __name__ == "__main__":
    sys.exit(main())
