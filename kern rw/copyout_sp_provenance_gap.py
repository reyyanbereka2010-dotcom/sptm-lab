#!/usr/bin/env python3
"""[INPUT]: the hash-pinned copyout artifacts and the existing stack analyzer.
[OUTPUT]: reports linear SP-derived source states that the current analyzer
          classifies as non-stack, including constant and dynamic origins.
[POS]: host-only coverage measurement. It is not path-sensitive and cannot
       establish a leak, kernel read, kernel write, or arbitrary R/W primitive.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import capstone

import copyout_artifact_gate as G
import copyout_mov_sp_gap as D


MASK64 = (1 << 64) - 1
BRANCHES = {
    "b", "b.eq", "b.ne", "b.cs", "b.cc", "b.mi", "b.pl", "b.vs", "b.vc",
    "b.hi", "b.ls", "b.ge", "b.lt", "b.gt", "b.le", "cbz", "cbnz",
    "tbz", "tbnz", "bl", "blr", "br",
}


@dataclass(frozen=True)
class Value:
    kind: str
    offset: int | None = None
    epoch: int | None = None


UNKNOWN = Value("unknown")
NON_SP = Value("non-sp")


def record(ins) -> dict:
    return {
        "address": hex(ins.address),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def source_value(value: Value, current_epoch: int) -> Value:
    if value.kind == "sp-constant" and value.epoch != current_epoch:
        return Value("sp-dynamic")
    return value


def invalidate_sp_aliases(values: dict[str, Value]) -> None:
    for reg, value in list(values.items()):
        if value.kind.startswith("sp-"):
            values[reg] = UNKNOWN


def writeback_memop(ins) -> bool:
    if not getattr(ins, "writeback", False):
        return False
    return any(
        op.type == capstone.arm64.ARM64_OP_MEM
        and D.canonical(ins.reg_name(op.mem.base)) == "sp"
        for op in ins.operands
    )


def mark_sp_change(values: dict[str, Value], epoch: int) -> int:
    invalidate_sp_aliases(values)
    return epoch + 1


def classify_binary(a: Value, b: Value, op: str, epoch: int) -> Value:
    a = source_value(a, epoch)
    b = source_value(b, epoch)
    if a.kind == "sp-constant" and op in {"add", "sub"}:
        if b.kind == "constant" and b.offset is not None:
            delta = b.offset if op == "add" else -b.offset
            return Value("sp-constant", a.offset + delta, epoch)
        return Value("sp-dynamic")
    if a.kind == "sp-dynamic" or b.kind.startswith("sp-"):
        return Value("sp-dynamic")
    if a.kind == "non-sp" and b.kind in {"non-sp", "constant"}:
        return NON_SP
    return UNKNOWN


def linear_prefix(data: bytes, regions: list, fstart: int, site: int) -> dict:
    file_offset = D.A.v2f(regions, fstart)
    if file_offset is None:
        return {
            "state": UNKNOWN,
            "last_x0": None,
            "sp_changes": [],
            "branch_or_call_count": 0,
            "direct_mov_x0_sp": 0,
            "mov_alias_sp": 0,
            "mov_x0_alias": 0,
        }

    buf = data[file_offset : file_offset + (site - fstart) + 4]
    values: dict[str, Value] = {"sp": Value("sp-constant", 0, 0)}
    constants: dict[str, Value] = {}
    epoch = 0
    last_x0 = None
    sp_changes = []
    branch_or_call_count = 0
    direct_mov_x0_sp = 0
    mov_alias_sp = 0
    mov_x0_alias = 0

    for ins in D.S.MD.disasm(buf, fstart):
        if ins.address >= site:
            break
        m = ins.mnemonic
        ops = ins.operands
        if m in BRANCHES:
            branch_or_call_count += 1

        # Stack-coordinate writes, including pre/post-indexed memory access.
        if writeback_memop(ins):
            sp_changes.append({"kind": "stack-memory-writeback", **record(ins)})
            epoch = mark_sp_change(values, epoch)
            values["sp"] = Value("sp-constant", 0, epoch)

        dest = None
        for op in ops:
            if (
                op.type == capstone.arm64.ARM64_OP_REG
                and (op.access & capstone.CS_AC_WRITE)
            ):
                dest = D.canonical(ins.reg_name(op.reg))
                break

        if dest == "sp":
            sp_changes.append({"kind": "explicit-sp-write", **record(ins)})
            epoch = mark_sp_change(values, epoch)
            values["sp"] = Value("sp-constant", 0, epoch)
            continue

        if m in {"bl", "blr"}:
            for i in range(19):
                values.pop(f"x{i}", None)
                constants.pop(f"x{i}", None)
            continue
        if dest is None:
            continue

        values.pop(dest, None)
        constants.pop(dest, None)
        if dest == "x0":
            last_x0 = record(ins)

        if m in {"mov", "movz"} and len(ops) >= 2:
            src = ops[1]
            if src.type == capstone.arm64.ARM64_OP_IMM:
                constants[dest] = Value("constant", src.imm & MASK64)
                continue
            if src.type == capstone.arm64.ARM64_OP_REG:
                src_reg = D.canonical(ins.reg_name(src.reg))
                if src_reg == "sp":
                    values[dest] = Value("sp-constant", 0, epoch)
                    if dest == "x0":
                        direct_mov_x0_sp += 1
                    elif dest.startswith("x"):
                        mov_alias_sp += 1
                    continue
                src_val = source_value(values.get(src_reg, UNKNOWN), epoch)
                if dest == "x0" and src_val.kind.startswith("sp-"):
                    mov_x0_alias += 1
                if src_val.kind.startswith("sp-"):
                    values[dest] = src_val
                elif src_val.kind == "non-sp":
                    values[dest] = NON_SP
                else:
                    values[dest] = UNKNOWN
                continue

        if m in {"add", "sub"} and len(ops) >= 3:
            left, right = ops[1], ops[2]
            if left.type != capstone.arm64.ARM64_OP_REG:
                values[dest] = UNKNOWN
                continue
            left_reg = D.canonical(ins.reg_name(left.reg))
            left_val = values.get(left_reg, UNKNOWN)
            if right.type == capstone.arm64.ARM64_OP_IMM:
                right_val = Value("constant", right.imm & MASK64)
            elif right.type == capstone.arm64.ARM64_OP_REG:
                right_val = values.get(D.canonical(ins.reg_name(right.reg)), UNKNOWN)
            else:
                right_val = UNKNOWN
            values[dest] = classify_binary(left_val, right_val, m, epoch)
            continue

        if m in {"orr", "and", "eor", "csel", "csinc", "csinv", "csneg"}:
            source_values = []
            for op in ops[1:]:
                if op.type == capstone.arm64.ARM64_OP_REG:
                    source_values.append(
                        source_value(values.get(D.canonical(ins.reg_name(op.reg)), UNKNOWN), epoch)
                    )
            if any(value.kind.startswith("sp-") for value in source_values):
                values[dest] = Value("sp-dynamic")
            elif source_values and all(value.kind == "non-sp" for value in source_values):
                values[dest] = NON_SP
            else:
                values[dest] = UNKNOWN
            continue

        values[dest] = UNKNOWN

    return {
        "state": source_value(values.get("x0", UNKNOWN), epoch),
        "last_x0": last_x0,
        "sp_changes": sp_changes,
        "branch_or_call_count": branch_or_call_count,
        "direct_mov_x0_sp": direct_mov_x0_sp,
        "mov_alias_sp": mov_alias_sp,
        "mov_x0_alias": mov_x0_alias,
    }


def scan_build(name: str, cfg: dict, data: bytes) -> dict:
    D.A._STARTS.clear()
    regions = D.A.kext_regions(data)
    index = D.A.build_index(data, regions)
    sites = sorted(index.get(cfg["copyout"], []))
    if len(sites) != cfg["expected_sites"]:
        raise RuntimeError(
            f"{name}: copyout site-count mismatch: expected "
            f"{cfg['expected_sites']}, got {len(sites)}"
        )

    states = {"sp-constant": 0, "sp-dynamic": 0, "non-sp": 0, "unknown": 0}
    baseline_non_stack = 0
    rows = []
    prefix_counts = {
        "direct_mov_x0_sp": 0,
        "mov_alias_sp": 0,
        "mov_x0_alias": 0,
        "sp_memory_writeback": 0,
        "explicit_sp_write": 0,
    }

    for copyout_va in sites:
        fstart = D.A.func_start(data, regions, copyout_va)
        if fstart is None:
            continue
        baseline = D.S.analyze_function(data, regions, fstart, copyout_va)
        if not baseline:
            continue
        if baseline[0] is None:
            baseline_non_stack += 1
        measurement = linear_prefix(data, regions, fstart, copyout_va)
        state = measurement["state"]
        states[state.kind] += 1
        prefix_counts["direct_mov_x0_sp"] += measurement["direct_mov_x0_sp"]
        prefix_counts["mov_alias_sp"] += measurement["mov_alias_sp"]
        prefix_counts["mov_x0_alias"] += measurement["mov_x0_alias"]
        prefix_counts["sp_memory_writeback"] += sum(
            change["kind"] == "stack-memory-writeback"
            for change in measurement["sp_changes"]
        )
        prefix_counts["explicit_sp_write"] += sum(
            change["kind"] == "explicit-sp-write"
            for change in measurement["sp_changes"]
        )

        if baseline[0] is None and state.kind in {"sp-constant", "sp-dynamic"}:
            rows.append({
                "build": name,
                "kernel_sha256": cfg["sha256"],
                "copyout_endpoint": hex(cfg["copyout"]),
                "copyout": hex(copyout_va),
                "function_start": hex(fstart),
                "baseline_source_offset": baseline[0],
                "linear_source_state": state.kind,
                "linear_source_offset": state.offset,
                "linear_last_x0": measurement["last_x0"],
                "sp_changes": measurement["sp_changes"],
                "branch_or_call_count": measurement["branch_or_call_count"],
                "length": baseline[1],
                "length_description": baseline[6],
                "review_status": "OPEN",
            })

    missed_constant = sum(row["linear_source_state"] == "sp-constant" for row in rows)
    missed_dynamic = sum(row["linear_source_state"] == "sp-dynamic" for row in rows)
    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "copyout": hex(cfg["copyout"]),
        "copyout_sites": len(sites),
        "baseline_non_stack_source_sites": baseline_non_stack,
        "linear_state_counts": states,
        "missed_sp_constant_sites": missed_constant,
        "missed_sp_dynamic_sites": missed_dynamic,
        "missed_sp_derived_sites": len(rows),
        "missed_rows_with_branch_or_call": sum(
            row["branch_or_call_count"] > 0 for row in rows
        ),
        "prefix_counts": prefix_counts,
        "rows": rows,
        "coverage_status": "OPEN",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only linear SP-provenance gap measurement"
    )
    parser.add_argument("--json", type=Path, help="optional JSON output path")
    args = parser.parse_args()
    artifacts = []
    for name, cfg in G.BUILDS.items():
        data = G.validate_artifact(name, cfg)
        artifacts.append(scan_build(name, cfg, data))
    result = {
        "schema_version": "copyout-sp-provenance-gap-v1",
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "model": "linear-not-CFG",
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
