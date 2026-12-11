#!/usr/bin/env python3
"""[INPUT]: the hash-pinned artifacts and copyout configuration from
           copyout_artifact_gate.py, plus the existing stack-source analyzer.
[OUTPUT]: records direct `mov x0, sp` observations at copyout sites and the
          analyzer result for each observation without assigning a vulnerability.
[POS]: host-only coverage diagnostic for the copyout gate. It measures a
       possible analyzer blind spot and never converts it into a leak or R/W.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import capstone


HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "lab" / "kc"))

import alloc_undersize as A  # noqa: E402
import copyout_artifact_gate as G  # noqa: E402
import stack_leak as S  # noqa: E402


def canonical(reg: str) -> str:
    if reg == "wsp":
        return "sp"
    if reg == "wzr":
        return "xzr"
    if len(reg) >= 2 and reg[0] == "w" and reg[1:].isdigit():
        return "x" + reg[1:]
    return reg


def length_state(length: int | None) -> str:
    if length is None:
        return "unknown"
    if length <= 0 or length > 0x4000:
        return "exact-out-of-range"
    return "exact-in-range"


def inspect_x0(data: bytes, regions: list, fstart: int, site: int) -> dict:
    file_offset = A.v2f(regions, fstart)
    if file_offset is None:
        return {"mov_x0_sp": [], "last_x0_write": None}

    buf = data[file_offset : file_offset + (site - fstart) + 4]
    direct = []
    last_x0_write = None
    for ins in S.MD.disasm(buf, fstart):
        if ins.address >= site:
            break
        ops = ins.operands
        writes_x0 = any(
            op.type == capstone.arm64.ARM64_OP_REG
            and (op.access & capstone.CS_AC_WRITE)
            and canonical(ins.reg_name(op.reg)) == "x0"
            for op in ops
        )
        if writes_x0:
            last_x0_write = {
                "address": hex(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
            }

        if (
            ins.mnemonic == "mov"
            and len(ops) >= 2
            and ops[0].type == capstone.arm64.ARM64_OP_REG
            and ops[1].type == capstone.arm64.ARM64_OP_REG
            and canonical(ins.reg_name(ops[0].reg)) == "x0"
            and canonical(ins.reg_name(ops[1].reg)) == "sp"
        ):
            direct.append({
                "address": hex(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
            })

    return {"mov_x0_sp": direct, "last_x0_write": last_x0_write}


def scan_build(name: str, cfg: dict, data: bytes) -> dict:
    A._STARTS.clear()
    regions = A.kext_regions(data)
    call_index = A.build_index(data, regions)
    sites = sorted(call_index.get(cfg["copyout"], []))
    if len(sites) != cfg["expected_sites"]:
        raise RuntimeError(
            f"{name}: copyout site-count mismatch: expected "
            f"{cfg['expected_sites']}, got {len(sites)}"
        )

    rows = []
    current_non_stack = 0
    current_stack = 0
    unresolved = 0
    failed = 0
    for copyout_va in sites:
        fstart = A.func_start(data, regions, copyout_va)
        if fstart is None:
            unresolved += 1
            continue
        result = S.analyze_function(data, regions, fstart, copyout_va)
        if not result:
            failed += 1
            continue
        src_off, length, _written, _call_cover, sp_moved, notes, len_desc = result
        if src_off is None:
            current_non_stack += 1
        else:
            current_stack += 1

        observation = inspect_x0(data, regions, fstart, copyout_va)
        if not observation["mov_x0_sp"]:
            continue

        rows.append({
            "build": name,
            "kernel_sha256": cfg["sha256"],
            "copyout_endpoint": hex(cfg["copyout"]),
            "copyout": hex(copyout_va),
            "function_start": hex(fstart),
            "analyzer_source_offset": src_off,
            "analyzer_length": length,
            "length_state": length_state(length),
            "analyzer_sp_moved": hex(sp_moved) if sp_moved is not None else None,
            "len_desc": len_desc,
            "notes": notes,
            "mov_x0_sp": observation["mov_x0_sp"],
            "last_x0_write": observation["last_x0_write"],
            "current_class": "non-stack" if src_off is None else "stack-source",
            "gap_candidate": (
                src_off is None
                and observation["last_x0_write"] is not None
                and observation["last_x0_write"]["mnemonic"] == "mov"
                and observation["last_x0_write"]["op_str"].replace(" ", "")
                in {"x0,sp", "w0,wsp"}
            ),
        })

    gap_rows = [row for row in rows if row["gap_candidate"]]
    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "copyout": hex(cfg["copyout"]),
        "copyout_sites": len(sites),
        "current_stack_source_sites": current_stack,
        "current_non_stack_source_sites": current_non_stack,
        "unresolved_function_start_sites": unresolved,
        "analysis_failed_sites": failed,
        "direct_mov_x0_sp_sites": len(rows),
        "direct_mov_x0_sp_current_non_stack": sum(
            row["current_class"] == "non-stack" for row in rows
        ),
        "last_x0_write_mov_sp_rows": sum(row["gap_candidate"] for row in rows),
        "gap_rows": gap_rows,
        "rows": rows,
        "coverage_status": "OPEN",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only mov x0,sp coverage-gap diagnostic"
    )
    parser.add_argument("--json", type=Path, help="optional JSON output path")
    args = parser.parse_args()

    artifacts = []
    for name, cfg in G.BUILDS.items():
        data = G.validate_artifact(name, cfg)
        artifacts.append(scan_build(name, cfg, data))

    result = {
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "purpose": "coverage-gap-diagnostic",
        "claim_boundary": "No vulnerability or kernel R/W verdict",
        "artifacts": artifacts,
    }
    encoded = json.dumps(result, indent=2, sort_keys=True)
    print(encoded)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(encoded + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
