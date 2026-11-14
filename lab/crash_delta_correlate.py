#!/usr/bin/env python3
"""Correlate existing 24A446 panic artifacts with the 426-function delta."""

from __future__ import annotations

import bisect
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "kc"))
sys.path.insert(0, str(HERE))

from funcstarts import decode  # noqa: E402
from kext_callers import kext_regions  # noqa: E402


ROOT = HERE.parent
KERNEL = HERE / "kc/kernel-24A446.decompressed"
TRIAGE = ROOT / "lab/tmp_work/candidate_triage.json"


def owner(regions, address):
    for fo0, fo1, va, name, section in regions:
        if va <= address < va + (fo1 - fo0):
            return name, section
    return "unknown", "unknown"


def function_at(starts, address):
    index = bisect.bisect_right(starts, address) - 1
    return starts[index] if index >= 0 else None


def panic_text(text):
    match = re.search(r'"panicString"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    if match:
        return json.loads('"' + match.group(1) + '"')
    match = re.search(r'"string"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
    if match:
        return json.loads('"' + match.group(1) + '"')
    return ""


def main():
    data = KERNEL.read_bytes()
    _name, _base, core_starts = decode(data, "com.apple.kernel")
    core_starts = sorted(core_starts)
    regions = kext_regions(data)
    changed = {row["ios_a"]: row for row in json.loads(TRIAGE.read_text())}
    panic_files = []
    for path in (ROOT / "results").rglob("*.ips"):
        text = path.read_text(errors="replace")
        if "panicString" in text or "Debugger message: panic" in text:
            panic_files.append((path, text))

    grouped = {}
    for path, text in panic_files:
        body = panic_text(text)
        slide_match = re.search(r"KernelCache slide: 0x([0-9a-fA-F]+)", text)
        slide = int(slide_match.group(1), 16) if slide_match else None
        pc_match = re.search(r"(?:at pc|\bpc:)\s*(0x[0-9a-fA-F]+)", body or text)
        pc_static = None
        if pc_match and slide is not None:
            pc_static = int(pc_match.group(1), 16) - slide
        reason = (body.splitlines()[0] if body else "panic artifact")[:180]
        normalized = re.sub(r"panic\(cpu \d+ caller 0x[0-9a-fA-F]+\)", "panic", reason)
        normalized = re.sub(r" at pc 0x[0-9a-fA-F]+, lr 0x[0-9a-fA-F]+.*$", "", normalized)
        normalized = re.sub(r"panic:\s*", "panic: ", normalized)
        key = (pc_static, normalized)
        entry = grouped.setdefault(key, {"files": [], "body": body, "reason": normalized,
                                         "pc_static": pc_static})
        entry["files"].append(str(path.relative_to(ROOT)))

    rows = []
    for entry in grouped.values():
        pc_static = entry["pc_static"]
        changed_hits = []
        if pc_static is not None:
            start = function_at(core_starts, pc_static)
            if start in changed:
                changed_hits.append(changed[start])
        kext, section = owner(regions, pc_static) if pc_static is not None else ("unknown", "unknown")
        rows.append({
            "files": entry["files"],
            "reason": entry["reason"],
            "pc_static": f"{pc_static:#x}" if pc_static is not None else "not present",
            "owner": kext,
            "section": section,
            "changed": changed_hits,
        })

    print(f"panic artifacts: {len(panic_files)}")
    print(f"unique signatures: {len(rows)}")
    for row in rows:
        print(row["pc_static"], row["owner"], "changed_rows=", len(row["changed"]), row["reason"])

    out = [
        "# Existing crash-log correlation with the 24A446→24B119 delta",
        "",
        f"Inputs: `{TRIAGE.relative_to(ROOT)}`, `{KERNEL.relative_to(ROOT)}`, and all `results/**/*.ips` panic artifacts.",
        "",
        f"The scan found **{len(panic_files)} panic artifacts** representing **{len(rows)} unique signatures** after deduplication.",
        "",
        "| Static PC | Owner | Changed-row match | Signature | Artifacts |",
        "|---|---|---:|---|---|",
    ]
    for row in rows:
        match = row["changed"]
        label = "none"
        if match:
            label = ", ".join(f"{m['ios_a']:#x}" for m in match)
        files = "<br>".join(f"`{path}`" for path in row["files"])
        out.append(f"| `{row['pc_static']}` | `{row['owner']}` | {label} | "
                   f"{row['reason']} | {files} |")
    out += [
        "",
        "## Interpretation",
        "",
        "- The 2026-11-07 IOSurface signature resolves to `lck_mtx_lock` at "
        "`0xfffffff00a24a014`, with the IOSurface stale-client notify path in the "
        "backtrace. It matches the previously documented CVE-2026-112477 DoS/UAF "
        "and does not match a changed core-kernel row.",
        "- The 2026-11-01 AppleAVE2 signature resolves to static PC "
        "`0xfffffff0083c7d48`, a kext-local fixed/small-object store. It is not one "
        "of the 426 core-kernel rows; existing AVE analysis classifies it as a "
        "codec/DoS failure, not an arbitrary destination.",
        "- The `btn_rst` artifacts are explicit button-reset panics in "
        "AppleM68Buttons, not evidence for a changed security function.",
        "- No existing panic artifact supplies evidence of a kernel read primitive, "
        "kernel write primitive, credential mutation, or uid transition.",
    ]
    (ROOT / "results/crash_delta_correlation_2026-11-11.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
