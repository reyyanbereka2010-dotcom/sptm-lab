#!/usr/bin/env python3
"""[INPUT]: the hash-pinned copyout artifacts and the persisted mov x0, sp
           shadow rows from copyout_mov_sp_shadow.py.
[OUTPUT]: emits bounded instruction windows, argument-write provenance,
          writeback-aware coordinate review, and shadow-coverage rechecks.
[POS]: host-only manual-review aid for recovered analyzer rows. It preserves
       OPEN status and never assigns a kernel leak or R/W verdict.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import capstone

import copyout_artifact_gate as G
import copyout_mov_sp_gap as D
import copyout_mov_sp_shadow as M


SCHEMA = "copyout-mov-sp-review-v2"
WINDOW_INSTRUCTIONS = 20


def ins_record(ins) -> dict:
    return {
        "address": hex(ins.address),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def disassemble_to_site(data: bytes, regions: list, fstart: int, site: int):
    file_offset = D.A.v2f(regions, fstart)
    if file_offset is None:
        return []
    buf = data[file_offset : file_offset + (site - fstart) + 4]
    return [ins for ins in D.S.MD.disasm(buf, fstart) if ins.address <= site]


def last_register_writes(insns: list) -> dict:
    result = {}
    for ins in insns:
        for op in ins.operands:
            if op.type != capstone.arm64.ARM64_OP_REG:
                continue
            if not (op.access & capstone.CS_AC_WRITE):
                continue
            result[D.canonical(ins.reg_name(op.reg))] = ins_record(ins)
    return result


def stack_changes(insns: list) -> list:
    changes = []
    for ins in insns:
        explicit = any(
            op.type == capstone.arm64.ARM64_OP_REG
            and (op.access & capstone.CS_AC_WRITE)
            and D.canonical(ins.reg_name(op.reg)) == "sp"
            for op in ins.operands
        )
        if explicit:
            changes.append({"kind": "explicit-sp-write", **ins_record(ins)})

        if not getattr(ins, "writeback", False):
            continue
        for op in ins.operands:
            if op.type != capstone.arm64.ARM64_OP_MEM:
                continue
            if D.canonical(ins.reg_name(op.mem.base)) != "sp":
                continue
            changes.append({"kind": "stack-memory-writeback", **ins_record(ins)})
            break
    return changes


def copyout_target_matches(insns: list, site: int, endpoint: int) -> bool:
    for ins in insns:
        if ins.address != site or ins.mnemonic != "bl":
            continue
        if not ins.operands:
            return False
        op = ins.operands[0]
        return (
            op.type == capstone.arm64.ARM64_OP_IMM
            and (op.imm & ((1 << 64) - 1)) == endpoint
        )
    return False


def length_state(length: int | None) -> str:
    if length is None:
        return "unknown"
    if length <= 0 or length > 0x4000:
        return "exact-out-of-range"
    return "exact-in-range"


def review_row(data: bytes, regions: list, cfg: dict, row: dict, shadow_analyzer):
    site = int(row["copyout"], 16)
    fstart = int(row["function_start"], 16)
    insns = disassemble_to_site(data, regions, fstart, site)
    before = [ins for ins in insns if ins.address < site]
    last_writes = last_register_writes(before)
    changes = stack_changes(before)
    x0 = last_writes.get("x0")
    source_address = int(x0["address"], 16) if x0 else None
    post_source_changes = [
        change for change in changes
        if source_address is not None
        and int(change["address"], 16) > source_address
    ]
    has_stack_writeback_before_source = bool(
        source_address is not None
        and any(
            change["kind"] == "stack-memory-writeback"
            and int(change["address"], 16) < source_address
            for change in changes
        )
    )
    has_stack_writeback_after_source = bool(
        source_address is not None
        and any(
            change["kind"] == "stack-memory-writeback"
            and int(change["address"], 16) > source_address
            for change in changes
        )
    )

    shadow = shadow_analyzer(data, regions, fstart, site)
    shadow_class = M.classify(shadow)
    written = shadow[2]
    call_cover = shadow[3]
    src_off, length = shadow[0], shadow[1]
    missing = []
    uncovered = []
    if src_off is not None and length is not None and 0 < length <= 0x4000:
        missing = [
            byte for byte in range(src_off, src_off + length)
            if byte not in written
        ]
        uncovered = [
            byte for byte in missing
            if not any(start <= byte for start in call_cover)
        ]

    receipt_coordinate_model_exact = bool(row["coordinate_model_exact"])
    linear_coordinate_model_exact = bool(
        x0
        and x0["op_str"].replace(" ", "") in {"x0,sp", "w0,wsp"}
        and shadow[0] == 0
        and shadow[4] is None
        and len(changes) <= 1
    )
    reviewed_coordinate_model_exact = bool(
        linear_coordinate_model_exact
        and not has_stack_writeback_before_source
    )

    anomalies = []
    if not copyout_target_matches(insns, site, cfg["copyout"]):
        anomalies.append("copyout-target-not-confirmed")
    if not x0 or x0["op_str"].replace(" ", "") not in {"x0,sp", "w0,wsp"}:
        anomalies.append("last-x0-write-not-direct-mov-sp")
    if shadow_class["bucket"] != row["shadow_bucket"]:
        anomalies.append("shadow-bucket-mismatch")
    if has_stack_writeback_before_source:
        anomalies.append("stack-writeback-before-source-requires-review")
    if receipt_coordinate_model_exact != reviewed_coordinate_model_exact:
        anomalies.append("receipt-coordinate-predicate-mismatch")
    if uncovered:
        anomalies.append("uncovered-shadow-source-bytes")

    window = [ins_record(ins) for ins in insns[-(WINDOW_INSTRUCTIONS + 1):]]
    return {
        "build": row["build"],
        "kernel_sha256": row["kernel_sha256"],
        "copyout_endpoint": row["copyout_endpoint"],
        "copyout": row["copyout"],
        "function_start": row["function_start"],
        "review_status": "OPEN",
        "shadow_bucket": row["shadow_bucket"],
        "receipt_coordinate_model_exact": receipt_coordinate_model_exact,
        "linear_coordinate_model_exact": linear_coordinate_model_exact,
        "reviewed_coordinate_model_exact": reviewed_coordinate_model_exact,
        "has_stack_writeback_before_source": has_stack_writeback_before_source,
        "has_stack_writeback_after_source": has_stack_writeback_after_source,
        "site_instruction_target_matches": copyout_target_matches(
            insns, site, cfg["copyout"]
        ),
        "last_x0_write": x0,
        "last_x1_write": last_writes.get("x1"),
        "last_x2_write": last_writes.get("x2"),
        "source_to_copyout_instruction_count": sum(
            ins.address >= source_address for ins in insns
        ) if source_address is not None else None,
        "stack_changes_before_copyout": changes,
        "stack_changes_after_source": post_source_changes,
        "shadow_source_offset": shadow[0],
        "shadow_length": shadow[1],
        "shadow_length_state": length_state(shadow[1]),
        "shadow_sp_moved": (
            hex(shadow[4]) if shadow[4] is not None else None
        ),
        "shadow_missing_bytes": [hex(byte) for byte in missing],
        "shadow_uncovered_bytes": [hex(byte) for byte in uncovered],
        "anomalies": anomalies,
        "instruction_window": window,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only manual review of recovered mov x0,sp rows"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../results/copyout_mov_sp_shadow_2026-11-27.json"),
        help="persisted shadow JSON receipt",
    )
    parser.add_argument("--json", type=Path, help="optional JSON output path")
    args = parser.parse_args()

    source = json.loads(args.input.read_text(encoding="utf-8"))
    if source.get("schema_version") != "copyout-mov-sp-shadow-v2":
        raise RuntimeError("shadow receipt schema is stale or unversioned")
    shadow_analyzer = M.load_shadow_analyzer()
    artifacts = []
    for name, cfg in G.BUILDS.items():
        data = G.validate_artifact(name, cfg)
        regions = D.A.kext_regions(data)
        D.A._STARTS.clear()
        call_index = D.A.build_index(data, regions)
        expected_sites = set(call_index.get(cfg["copyout"], []))
        artifact = next(item for item in source["artifacts"]
                        if item["build"] == name)
        if artifact["sha256"] != cfg["sha256"]:
            raise RuntimeError(f"{name}: shadow receipt hash does not match config")
        if int(artifact["copyout"], 16) != cfg["copyout"]:
            raise RuntimeError(f"{name}: shadow receipt endpoint does not match config")
        if len(artifact["newly_resolved_rows"]) != artifact["newly_resolved_sites"]:
            raise RuntimeError(f"{name}: shadow receipt row count is inconsistent")
        row_sites = [int(row["copyout"], 16)
                     for row in artifact["newly_resolved_rows"]]
        if len(set(row_sites)) != len(row_sites):
            raise RuntimeError(f"{name}: shadow receipt has duplicate copyout rows")
        if not set(row_sites).issubset(expected_sites):
            raise RuntimeError(f"{name}: shadow receipt contains a stale callsite")
        rows = [
            review_row(data, regions, cfg, row, shadow_analyzer)
            for row in artifact["newly_resolved_rows"]
        ]
        artifacts.append({
            "build": name,
            "kernel": str(cfg["path"]),
            "sha256": cfg["sha256"],
            "copyout": hex(cfg["copyout"]),
            "rows": len(rows),
            "rows_with_anomalies": sum(bool(row["anomalies"]) for row in rows),
            "rows_with_post_source_stack_change": sum(
                bool(row["stack_changes_after_source"]) for row in rows
            ),
            "rows_with_stack_writeback_before_source": sum(
                row["has_stack_writeback_before_source"]
                for row in rows
            ),
            "rows_with_stack_writeback_after_source": sum(
                row["has_stack_writeback_after_source"]
                for row in rows
            ),
            "rows_with_receipt_coordinate_predicate_mismatch": sum(
                "receipt-coordinate-predicate-mismatch" in row["anomalies"]
                for row in rows
            ),
            "rows_with_reviewed_coordinate_model_exact": sum(
                row["reviewed_coordinate_model_exact"] for row in rows
            ),
            "rows_with_uncovered_shadow_bytes": sum(
                bool(row["shadow_uncovered_bytes"]) for row in rows
            ),
            "candidate_rows": 0,
            "coverage_status": "OPEN",
            "reviewed_rows": rows,
        })

    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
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
