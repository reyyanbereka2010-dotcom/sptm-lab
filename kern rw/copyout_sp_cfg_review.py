#!/usr/bin/env python3
"""[INPUT]: the hash-pinned copyout artifacts, the current shadow receipt,
           and the shared direct-branch ARM64 CFG helper.
[OUTPUT]: emits artifact-bound path summaries for recovered source rows,
          including possible x0 origins, argument-definition addresses, and
          stack changes on paths to call.
[POS]: host-only control-flow review for analyzer undercoverage. It keeps
       every row OPEN and does not establish a leak, kernel R/W, or exploit.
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

import arm64_cfg as CFG  # noqa: E402
import copyout_artifact_gate as G  # noqa: E402
import copyout_mov_sp_gap as D  # noqa: E402


SCHEMA = "copyout-sp-cfg-review-v2"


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
    return list(D.S.MD.disasm(buf, fstart))


def writes_register(ins, name: str) -> bool:
    return any(
        op.type == capstone.arm64.ARM64_OP_REG
        and (op.access & capstone.CS_AC_WRITE)
        and D.canonical(ins.reg_name(op.reg)) == name
        for op in ins.operands
    )


def is_direct_mov_x0_sp(ins) -> bool:
    if ins.mnemonic != "mov" or len(ins.operands) < 2:
        return False
    dst, src = ins.operands[0], ins.operands[1]
    return (
        dst.type == capstone.arm64.ARM64_OP_REG
        and src.type == capstone.arm64.ARM64_OP_REG
        and D.canonical(ins.reg_name(dst.reg)) == "x0"
        and D.canonical(ins.reg_name(src.reg)) == "sp"
    )


def is_stack_change(ins) -> bool:
    if writes_register(ins, "sp"):
        return True
    if not getattr(ins, "writeback", False):
        return False
    return any(
        op.type == capstone.arm64.ARM64_OP_MEM
        and D.canonical(ins.reg_name(op.mem.base)) == "sp"
        for op in ins.operands
    )


def x0_origin(ins) -> str | None:
    if not writes_register(ins, "x0"):
        return None
    return "direct-mov-sp" if is_direct_mov_x0_sp(ins) else "other-x0-write"


# State fields:
#   (last x0 origin, source-preceding-SP-change, pending-SP-change,
#    post-source-SP-change, last x0 definition, last x1 definition,
#    last x2 definition)
State = tuple[str, bool | None, bool, bool, int | None, int | None, int | None]


INITIAL: State = ("unknown", None, False, False, None, None, None)


def transfer(states: set[State], instructions: list, site: int) -> set[State]:
    current = set(states)
    for ins in instructions:
        if ins.address >= site:
            break
        next_states: set[State] = set()
        for origin, source_pre, pending, post, x0_addr, x1_addr, x2_addr in current:
            new_origin = origin
            new_source_pre = source_pre
            new_pending = pending
            new_post = post
            new_x0_addr = x0_addr
            new_x1_addr = x1_addr
            new_x2_addr = x2_addr

            if is_stack_change(ins):
                new_pending = True
                if origin != "unknown":
                    new_post = True

            if CFG.is_call(ins.mnemonic):
                new_origin = "unknown"
                new_source_pre = None
                new_x0_addr = None
                new_x1_addr = None
                new_x2_addr = None

            origin_write = x0_origin(ins)
            if origin_write is not None:
                new_origin = origin_write
                new_source_pre = new_pending
                new_pending = False
                new_post = False
                new_x0_addr = ins.address
            if writes_register(ins, "x1"):
                new_x1_addr = ins.address
            if writes_register(ins, "x2"):
                new_x2_addr = ins.address
            next_states.add((
                new_origin,
                new_source_pre,
                new_pending,
                new_post,
                new_x0_addr,
                new_x1_addr,
                new_x2_addr,
            ))
        current = next_states
    return current


def cfg_states(insns: list, fstart: int, site: int) -> dict:
    order, blocks = CFG.build(insns, fstart, site + 4)
    if not order:
        return {
            "order": [],
            "blocks": {},
            "call_block": None,
            "active_blocks": set(),
            "call_states": set(),
            "control_flow_status": "no-disassembly",
        }
    entry = order[0]
    call_block = CFG.block_of(order, site)
    if call_block is None:
        return {
            "order": order,
            "blocks": blocks,
            "call_block": None,
            "active_blocks": set(),
            "call_states": set(),
            "control_flow_status": "call-block-unresolved",
        }
    forward = CFG.reachable_from(order, blocks, entry)
    backward = CFG.reaching(order, blocks, call_block)
    active = forward & backward
    if call_block in forward and call_block in backward:
        control_flow_status = "direct-branch-reachable"
    elif call_block in backward:
        control_flow_status = "entry-to-call-unresolved-under-direct-branch-model"
    else:
        control_flow_status = "call-not-reachable"

    in_states: dict[int, set[State]] = {entry: {INITIAL}}
    out_states: dict[int, set[State]] = {}
    work = [entry]
    queued = {entry}
    while work:
        block_addr = work.pop(0)
        queued.discard(block_addr)
        if block_addr not in active:
            continue
        block = blocks[block_addr]
        if block_addr != entry:
            incoming: set[State] = set()
            for pred in order:
                if block_addr in blocks[pred].succ:
                    incoming |= out_states.get(pred, set())
            if not incoming:
                continue
            in_states[block_addr] = incoming
        out = transfer(in_states.get(block_addr, set()), block.insns, site)
        if out_states.get(block_addr) == out:
            continue
        out_states[block_addr] = out
        for successor in block.succ:
            if successor in active and successor not in queued:
                work.append(successor)
                queued.add(successor)

    call_input = in_states.get(call_block, set())
    call_states = transfer(call_input, blocks[call_block].insns, site)
    return {
        "order": order,
        "blocks": blocks,
        "call_block": call_block,
        "active_blocks": active,
        "call_states": call_states,
        "control_flow_status": control_flow_status,
    }


def summarize_states(states: set[State]) -> dict:
    origins = sorted({state[0] for state in states})
    pre_values = sorted({
        "yes" if state[1] else "no" if state[1] is False else "unknown"
        for state in states
    })
    post_values = sorted({
        "yes" if state[3] or state[2] else "no"
        for state in states
    })
    def addresses(index: int) -> list:
        values = {state[index] for state in states}
        return [
            hex(value) if value is not None else None
            for value in sorted(
                values,
                key=lambda value: -1 if value is None else value,
            )
        ]

    x0_defs = addresses(4)
    x1_defs = addresses(5)
    x2_defs = addresses(6)
    all_direct = bool(states) and origins == ["direct-mov-sp"]
    all_no_pre_change = bool(states) and pre_values == ["no"]
    if not states:
        status = "no-path-state"
    elif not all_direct:
        status = "mixed-or-unknown-x0-origin"
    elif not all_no_pre_change:
        status = "direct-source-with-stack-change"
    else:
        status = "all-paths-direct-source"
    return {
        "path_state_count": len(states),
        "possible_x0_origins": origins,
        "possible_source_pre_stack_change": pre_values,
        "possible_post_source_stack_change": post_values,
        "possible_x0_definition_addresses": x0_defs,
        "possible_x1_definition_addresses": x1_defs,
        "possible_x2_definition_addresses": x2_defs,
        "single_x0_definition_on_all_paths": (
            len(x0_defs) == 1 and x0_defs[0] is not None
        ),
        "single_x1_definition_on_all_paths": (
            len(x1_defs) == 1 and x1_defs[0] is not None
        ),
        "single_x2_definition_on_all_paths": (
            len(x2_defs) == 1 and x2_defs[0] is not None
        ),
        "unknown_x1_on_some_path": None in x1_defs,
        "unknown_x2_on_some_path": None in x2_defs,
        "all_paths_direct_mov_x0_sp": all_direct,
        "all_paths_source_before_stack_change_free": all_no_pre_change,
        "status": status,
    }


def review_row(data: bytes, regions: list, cfg: dict, row: dict) -> dict:
    site = int(row["copyout"], 16)
    fstart = int(row["function_start"], 16)
    insns = disassemble_to_site(data, regions, fstart, site)
    result = cfg_states(insns, fstart, site)
    summary = summarize_states(result["call_states"])
    if result["control_flow_status"] != "direct-branch-reachable":
        summary["status"] = "unresolved-control-flow"
    return {
        "build": row["build"],
        "kernel_sha256": row["kernel_sha256"],
        "copyout_endpoint": row["copyout_endpoint"],
        "copyout": row["copyout"],
        "function_start": row["function_start"],
        "review_status": "OPEN",
        "cfg_model": "direct-branch-only",
        "control_flow_status": result["control_flow_status"],
        "active_block_count": len(result["active_blocks"]),
        "cfg_call_block": (
            hex(result["call_block"]) if result["call_block"] is not None else None
        ),
        **summary,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only CFG review of recovered copyout source rows"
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
        rows = artifact["newly_resolved_rows"]
        if len(rows) != artifact["newly_resolved_sites"]:
            raise RuntimeError(f"{name}: shadow receipt row count is inconsistent")
        row_sites = [int(row["copyout"], 16) for row in rows]
        if len(set(row_sites)) != len(row_sites):
            raise RuntimeError(f"{name}: shadow receipt has duplicate rows")
        if not set(row_sites).issubset(expected_sites):
            raise RuntimeError(f"{name}: shadow receipt contains a stale callsite")

        reviewed = [review_row(data, regions, cfg, row) for row in rows]
        artifacts.append({
            "build": name,
            "kernel": str(cfg["path"]),
            "sha256": cfg["sha256"],
            "copyout": hex(cfg["copyout"]),
            "rows": len(reviewed),
            "rows_all_paths_direct_source": sum(
                row["all_paths_direct_mov_x0_sp"] for row in reviewed
            ),
            "rows_all_paths_source_before_stack_change_free": sum(
                row["all_paths_source_before_stack_change_free"]
                for row in reviewed
            ),
            "rows_with_pre_source_stack_change": sum(
                "yes" in row["possible_source_pre_stack_change"]
                for row in reviewed
            ),
            "rows_with_post_source_stack_change": sum(
                "yes" in row["possible_post_source_stack_change"]
                for row in reviewed
            ),
            "rows_single_x0_definition_on_all_paths": sum(
                row["single_x0_definition_on_all_paths"] for row in reviewed
            ),
            "rows_single_x1_definition_on_all_paths": sum(
                row["single_x1_definition_on_all_paths"] for row in reviewed
            ),
            "rows_single_x2_definition_on_all_paths": sum(
                row["single_x2_definition_on_all_paths"] for row in reviewed
            ),
            "rows_with_unknown_x1_on_some_path": sum(
                row["unknown_x1_on_some_path"] for row in reviewed
            ),
            "rows_with_unknown_x2_on_some_path": sum(
                row["unknown_x2_on_some_path"] for row in reviewed
            ),
            "rows_unresolved_control_flow": sum(
                row["status"] == "unresolved-control-flow" for row in reviewed
            ),
            "rows_mixed_or_unknown_x0_origin": sum(
                row["status"] == "mixed-or-unknown-x0-origin"
                for row in reviewed
            ),
            "candidate_rows": 0,
            "coverage_status": "OPEN",
            "reviewed_rows": reviewed,
        })

    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "model": "direct-branch-only CFG with finite path-state join",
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
