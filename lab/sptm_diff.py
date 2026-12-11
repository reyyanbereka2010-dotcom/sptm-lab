#!/usr/bin/env python3
"""
sptm_diff.py — Stage A: disassembly diff of the SPTM binaries between two
firmware builds (iPhone SE 3 / A15: iOS 27.0 vs iOS 27.0.1).

Extract sptm.bin from each IPSW first (ipsw extract / pzb / your tooling),
then:

    python3 sptm_diff.py sptm_27.0.bin sptm_27.0.1.bin
    python3 sptm_diff.py old.bin new.bin --tool objdump
    python3 sptm_diff.py old.bin new.bin --raw     # raw flat images

Output: a report listing every changed / added / removed function with a
unified disassembly diff. The changed-function list is the triage input
for sptm_symexec.py and for updating the findings diff.
"""

import argparse
import difflib
import re
import subprocess
import sys
from datetime import datetime

# otool function label:  _name:
# objdump function label: 0000000000 <_name>:
FUNC_RE = re.compile(
    r"^\s*(?:_(?P<n1>[A-Za-z0-9_$.]+):|[0-9a-fA-F]+ <(?P<n2>[A-Za-z0-9_$.]+)>:)\s*$"
)

# instruction line, either tool: objdump "addr: word <mnemonic>" or
# otool "addr<TAB>mnemonic"
INSN_RE = re.compile(
    r"(?:^[0-9a-fA-F]{8,16}:\s+[0-9a-fA-F]{8}\b"    # objdump
    r"|^[0-9a-fA-F]{8,16}\t[^\t]+)"                  # otool
)

BLOCK_LINES = 512   # fallback chunk size when no function labels exist


def _has_instructions(text: str) -> bool:
    return any(INSN_RE.match(line) for line in text.splitlines())


def disassemble(path: str, tool: str, raw: bool, arch: str):
    """Disassemble `path` with otool or objdump. Raw flat images go through
    objdump -D -b binary (otool cannot handle them).

    Returns (disassembly_text, tool_actually_used). otool only disassembles
    the standard __TEXT,__text section; Apple images keep their code in
    __TEXT_EXEC,__text (all SPTM builds do), for which otool -tv silently
    emits nothing at all — fall back to objdump in that case instead of
    reporting an empty diff.
    """
    if raw:
        if tool == "otool":
            raise RuntimeError("otool cannot disassemble raw flat images — use --tool objdump")
        last_err = None
        for machine in ("aarch64", "aarch64:linux"):
            cmd = ["objdump", "-D", "-b", "binary", "-m", machine, path]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0:
                return proc.stdout, "objdump"
            last_err = proc.stderr
        raise RuntimeError(f"objdump failed on raw image: {(last_err or '').strip()[:400]}")
    if tool == "otool":
        cmd = ["otool", "-arch", arch, "-tvV", path]
    else:
        cmd = ["objdump", "-d", path]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{tool} failed ({proc.returncode}): {(proc.stderr or '').strip()[:400]}")
    if tool == "otool" and not _has_instructions(proc.stdout):
        alt = subprocess.run(["objdump", "-d", path], capture_output=True, text=True)
        if alt.returncode == 0 and _has_instructions(alt.stdout):
            print(f"[*] otool disassembled nothing for {path} (no __TEXT,__text) "
                  "— falling back to objdump")
            return alt.stdout, "objdump"
    return proc.stdout, tool


def split_functions(disasm: str):
    """Split disassembly text into named chunks. Falls back to fixed-size
    blocks when the tool emits no function labels (raw images)."""
    funcs, order = {}, []
    cur_name, cur_lines = None, []

    for line in disasm.splitlines():
        m = FUNC_RE.match(line)
        if m:
            if cur_name is not None:
                funcs[cur_name] = cur_lines
                order.append(cur_name)
            cur_name = m.group("n1") or m.group("n2")
            cur_lines = [line]
        else:
            if cur_name is not None:
                cur_lines.append(line)
    if cur_name is not None:
        funcs[cur_name] = cur_lines
        order.append(cur_name)

    if len(funcs) < 2:   # no usable labels — block-split instead
        funcs, order = {}, []
        lines = disasm.splitlines()
        for i in range(0, len(lines), BLOCK_LINES):
            name = f"block_{i // BLOCK_LINES:04x}"
            funcs[name] = lines[i:i + BLOCK_LINES]
            order.append(name)
    return funcs, order


def diff_disassembly(old_text: str, new_text: str) -> str:
    """Per-function unified diff; whole-text fallback if labels are absent."""
    old_funcs, old_order = split_functions(old_text)
    new_funcs, new_order = split_functions(new_text)

    removed = [n for n in old_order if n not in new_funcs]
    added = [n for n in new_order if n not in old_funcs]
    common = [n for n in old_order if n in new_funcs]

    changed = []
    for name in common:
        if old_funcs[name] != new_funcs[name]:
            changed.append(name)

    out = []
    out.append(f"# functions: old={len(old_order)} new={len(new_order)} "
               f"changed={len(changed)} added={len(added)} removed={len(removed)}")

    if changed:
        out.append(f"\n== changed ({len(changed)}) ==")
        out.append(", ".join(changed))
    if added:
        out.append(f"\n== added ({len(added)}) ==")
        out.append(", ".join(added))
    if removed:
        out.append(f"\n== removed ({len(removed)}) ==")
        out.append(", ".join(removed))

    for name in changed:
        out.append(f"\n--- a/{name}")
        out.append(f"+++ b/{name}")
        # unified_diff is a generator; materialise it before skipping the
        # two ---/+++ header lines (they are re-emitted above with our names)
        out.extend(list(difflib.unified_diff(
            old_funcs[name], new_funcs[name],
            fromfile=f"a/{name}", tofile=f"b/{name}", lineterm="", n=2))[2:])

    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Stage A: disassembly diff of SPTM binaries (27.0 vs 27.0.1)")
    ap.add_argument("old", help="sptm.bin from the older firmware (e.g. 27.0)")
    ap.add_argument("new", help="sptm.bin from the newer firmware (e.g. 27.0.1)")
    ap.add_argument("--tool", choices=["otool", "objdump"], default="otool")
    ap.add_argument("--arch", default="arm64", help="arch for otool (default arm64)")
    ap.add_argument("--raw", action="store_true",
                    help="inputs are raw flat images (objdump -D -b binary)")
    ap.add_argument("--out", help="report path (default sptm_diff_report_<ts>.txt)")
    args = ap.parse_args()

    try:
        old_text, old_tool = disassemble(args.old, args.tool, args.raw, args.arch)
        new_text, new_tool = disassemble(args.new, args.tool, args.raw, args.arch)
    except (RuntimeError, OSError) as e:
        print(f"[!] {e}")
        return 1

    tool_desc = old_tool if old_tool == new_tool else f"{old_tool}/{new_tool}"
    report = (
        "# sptm_diff report\n"
        f"# old: {args.old}\n"
        f"# new: {args.new}\n"
        f"# tool: {tool_desc}{' (raw)' if args.raw else ''}\n"
        f"# generated: {datetime.now().isoformat(timespec='seconds')}\n"
        "#\n"
    ) + diff_disassembly(old_text, new_text)

    out_path = args.out or datetime.now().strftime("sptm_diff_report_%Y%m%d-%H%M%S.txt")
    with open(out_path, "w") as f:
        f.write(report)

    summary = report.splitlines()[5] if len(report.splitlines()) > 5 else ""
    print(f"[*] {summary.lstrip('# ')}")
    print(f"[+] report written: {out_path}")
    print("[*] next: triage changed handlers with sptm_symexec.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
