#!/usr/bin/env python3
"""[INPUT]: the hash-pinned copyout artifacts, the existing stack analyzer,
           and the in-memory mov x0, sp coverage-gap diagnostic.
[OUTPUT]: compares the baseline analyzer with a shadow that initializes the
          current SP base to offset zero, preserving writeback-aware row
          provenance.
[POS]: host-only recheck for an analyzer coverage defect. The shadow is not a
       kernel model and cannot establish a leak, write, or arbitrary R/W.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import capstone

import copyout_artifact_gate as G
import copyout_mov_sp_gap as D


def load_shadow_analyzer():
    source_path = Path(D.S.__file__).resolve()
    source = source_path.read_text(encoding="utf-8")
    needle = '    SP = {}       # reg -> constant offset from sp\n'
    if source.count(needle) != 1:
        raise RuntimeError("stack analyzer SP initialization changed; shadow is stale")
    shadow_source = source.replace(
        needle,
        '    SP = {"sp": 0}  # shadow-only current SP base\n',
        1,
    )
    namespace = dict(vars(D.S))
    namespace["__name__"] = "stack_leak_shadow"
    exec(compile(shadow_source, str(source_path) + " [shadow]", "exec"), namespace)
    return namespace["analyze_function"]


def ins_record(ins) -> dict:
    return {
        "address": hex(ins.address),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def inspect_flow(data: bytes, regions: list, fstart: int, site: int) -> dict:
    file_offset = D.A.v2f(regions, fstart)
    if file_offset is None:
        return {"last_x0_write": None, "sp_writes": []}
    buf = data[file_offset : file_offset + (site - fstart) + 4]
    last_x0_write = None
    sp_writes = []
    for ins in D.S.MD.disasm(buf, fstart):
        if ins.address >= site:
            break
        for op in ins.operands:
            if op.type != capstone.arm64.ARM64_OP_REG:
                continue
            if not (op.access & capstone.CS_AC_WRITE):
                continue
            reg = D.canonical(ins.reg_name(op.reg))
            record = {
                "address": hex(ins.address),
                "mnemonic": ins.mnemonic,
                "op_str": ins.op_str,
            }
            if reg == "x0":
                last_x0_write = record
            if reg == "sp":
                sp_writes.append({"kind": "explicit-sp-write", **record})
        if not getattr(ins, "writeback", False):
            continue
        if any(
            op.type == capstone.arm64.ARM64_OP_MEM
            and D.canonical(ins.reg_name(op.mem.base)) == "sp"
            for op in ins.operands
        ):
            sp_writes.append({
                "kind": "stack-memory-writeback",
                **ins_record(ins),
            })
    return {"last_x0_write": last_x0_write, "sp_writes": sp_writes}


def classify(result: tuple | None) -> dict:
    if not result:
        return {"bucket": "analysis-failed", "candidate": None}
    src_off, length, written, call_cover, sp_moved, _notes, len_desc = result
    if src_off is None:
        return {"bucket": "non-stack", "candidate": None}
    if length is None:
        return {
            "bucket": "undecidable-length",
            "candidate": None,
            "source_offset": src_off,
            "length": None,
            "sp_moved": sp_moved,
            "len_desc": len_desc,
        }
    if length <= 0 or length > 0x4000:
        return {
            "bucket": "undecidable-length",
            "candidate": None,
            "source_offset": src_off,
            "length": length,
            "sp_moved": sp_moved,
            "len_desc": len_desc,
        }
    if sp_moved is not None:
        return {
            "bucket": "sp-moved",
            "candidate": None,
            "source_offset": src_off,
            "length": length,
            "sp_moved": sp_moved,
            "len_desc": len_desc,
        }
    missing = [byte for byte in range(src_off, src_off + length)
               if byte not in written]
    if not missing:
        return {
            "bucket": "clean-direct",
            "candidate": None,
            "source_offset": src_off,
            "length": length,
            "sp_moved": None,
            "len_desc": len_desc,
        }
    uncovered = [
        byte for byte in missing
        if not any(start <= byte for start in call_cover)
    ]
    if not uncovered:
        return {
            "bucket": "clean-via-call",
            "candidate": None,
            "source_offset": src_off,
            "length": length,
            "sp_moved": None,
            "len_desc": len_desc,
        }
    return {
        "bucket": "candidate",
        "candidate": [hex(byte) for byte in uncovered],
        "source_offset": src_off,
        "length": length,
        "sp_moved": None,
        "len_desc": len_desc,
    }


def scan_build(name: str, cfg: dict, data: bytes, shadow_analyzer) -> dict:
    D.A._STARTS.clear()
    regions = D.A.kext_regions(data)
    index = D.A.build_index(data, regions)
    sites = sorted(index.get(cfg["copyout"], []))
    if len(sites) != cfg["expected_sites"]:
        raise RuntimeError(
            f"{name}: copyout site-count mismatch: expected "
            f"{cfg['expected_sites']}, got {len(sites)}"
        )

    baseline_stack = 0
    shadow_stack = 0
    baseline_non_stack = 0
    newly_resolved = []
    shadow_candidates = []
    failed = 0
    unresolved = 0

    for copyout_va in sites:
        fstart = D.A.func_start(data, regions, copyout_va)
        if fstart is None:
            unresolved += 1
            continue
        baseline = D.S.analyze_function(data, regions, fstart, copyout_va)
        shadow = shadow_analyzer(data, regions, fstart, copyout_va)
        if not baseline or not shadow:
            failed += 1
            continue
        if baseline[0] is None:
            baseline_non_stack += 1
        else:
            baseline_stack += 1
        if shadow[0] is not None:
            shadow_stack += 1

        if baseline[0] is not None or shadow[0] is None:
            continue

        flow = inspect_flow(data, regions, fstart, copyout_va)
        direct_mov = D.inspect_x0(data, regions, fstart, copyout_va)
        shadow_class = classify(shadow)
        row = {
            "build": name,
            "kernel_sha256": cfg["sha256"],
            "copyout_endpoint": hex(cfg["copyout"]),
            "copyout": hex(copyout_va),
            "function_start": hex(fstart),
            "baseline_source_offset": baseline[0],
            "shadow_source_offset": shadow[0],
            "shadow_length": shadow[1],
            "shadow_length_state": D.length_state(shadow[1]),
            "shadow_sp_moved": (
                hex(shadow[4]) if shadow[4] is not None else None
            ),
            "shadow_bucket": shadow_class["bucket"],
            "shadow_candidate_missing": shadow_class["candidate"],
            "last_x0_write": flow["last_x0_write"],
            "mov_x0_sp": direct_mov["mov_x0_sp"],
            "sp_writes": flow["sp_writes"],
            "notes": shadow[5],
        }
        row["direct_last_mov_x0_sp"] = bool(
            flow["last_x0_write"]
            and flow["last_x0_write"]["mnemonic"] == "mov"
            and flow["last_x0_write"]["op_str"].replace(" ", "")
            in {"x0,sp", "w0,wsp"}
        )
        row["coordinate_model_exact"] = bool(
            row["direct_last_mov_x0_sp"]
            and shadow[0] == 0
            and shadow[4] is None
            and not any(
                change["kind"] == "stack-memory-writeback"
                for change in flow["sp_writes"]
            )
            and len(flow["sp_writes"]) <= 1
        )
        newly_resolved.append(row)
        if shadow_class["bucket"] == "candidate":
            shadow_candidates.append(row)

    recovered_exact = [
        row for row in newly_resolved if row["coordinate_model_exact"]
    ]
    recovered_uncertain = [
        row for row in newly_resolved if not row["coordinate_model_exact"]
    ]
    if shadow_stack != baseline_stack + len(newly_resolved):
        raise RuntimeError(
            f"{name}: shadow accounting mismatch: baseline stack "
            f"{baseline_stack} + recovered {len(newly_resolved)} != "
            f"shadow stack {shadow_stack}"
        )

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "copyout": hex(cfg["copyout"]),
        "copyout_sites": len(sites),
        "baseline_stack_source_sites": baseline_stack,
        "baseline_non_stack_source_sites": baseline_non_stack,
        "shadow_stack_source_sites": shadow_stack,
        "newly_resolved_sites": len(newly_resolved),
        "recovered_coordinate_model_exact": len(recovered_exact),
        "recovered_uncertain": len(recovered_uncertain),
        "shadow_candidate_sites": len(shadow_candidates),
        "unresolved_function_start_sites": unresolved,
        "analysis_failed_sites": failed,
        "newly_resolved_rows": newly_resolved,
        "shadow_candidate_rows": shadow_candidates,
        "coverage_status": "OPEN",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only shadow check for mov x0,sp analyzer coverage"
    )
    parser.add_argument("--json", type=Path, help="optional JSON output path")
    args = parser.parse_args()
    shadow_analyzer = load_shadow_analyzer()

    artifacts = []
    for name, cfg in G.BUILDS.items():
        data = G.validate_artifact(name, cfg)
        artifacts.append(scan_build(name, cfg, data, shadow_analyzer))

    result = {
        "schema_version": "copyout-mov-sp-shadow-v2",
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "purpose": "in-memory-shadow-coverage-check",
        "shadow_change": "initialize analyzer SP base to offset zero",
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
