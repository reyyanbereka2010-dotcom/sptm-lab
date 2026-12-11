#!/usr/bin/env python3
"""[INPUT]: the hash-pinned copyout artifacts, the shadow-recovered rows,
           the prior hash-validated CFG receipt, and the existing store-width
           rules.
[OUTPUT]: emits bounded path-state summaries for source, length, stack
          coordinate, direct-store coverage, and helper-call uncertainty.
[POS]: host-only defensive coverage review. It keeps every artifact OPEN and
       does not establish a kernel leak, kernel R/W, or exploit primitive.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path

import capstone

import copyout_artifact_gate as G
import copyout_mov_sp_gap as D
import copyout_sp_cfg_review as C
import stack_leak as S


SCHEMA = "copyout-sp-path-coverage-v2"
MAX_STATES = 32
MAX_INSTRUCTIONS = 4096
MAX_WORK_STEPS = 256
MAX_TOTAL_STATES = 1024
REGISTERS = tuple(f"x{i}" for i in range(30))
CALLER_SAVED = tuple(f"x{i}" for i in range(19))
COVERAGE_ONLY_REASONS = frozenset({
    "store-without-memory-operand",
    "unmodeled-store-address",
    "unsupported-store-width",
})


@dataclass(frozen=True)
class PathState:
    sp_delta: int | None
    reg_sp: tuple[tuple[str, int], ...]
    reg_const: tuple[tuple[str, int], ...]
    x0_source: int | None
    x1_defined: bool
    x2_const: int | None
    written: frozenset[int]
    helper_cover: frozenset[int]
    unknown_reasons: frozenset[str]


INITIAL = PathState(
    sp_delta=0,
    reg_sp=(),
    reg_const=(),
    x0_source=None,
    x1_defined=False,
    x2_const=None,
    written=frozenset(),
    helper_cover=frozenset(),
    unknown_reasons=frozenset(),
)


def mapping(state: PathState, field: str) -> dict[str, int]:
    return dict(getattr(state, field))


def with_mapping(state: PathState, field: str, values: dict[str, int]) -> PathState:
    return replace(state, **{field: tuple(sorted(values.items()))})


def canonical(reg: str) -> str:
    if reg == "fp":
        return "x29"
    if reg == "lr":
        return "x30"
    return D.canonical(reg)


def width_register(reg: str) -> str:
    """Normalize aliases without erasing w-register store width."""
    if reg == "fp":
        return "x29"
    if reg == "lr":
        return "x30"
    return reg


def immediate(op):
    return op.imm if op.type == capstone.arm64.ARM64_OP_IMM else None


def written_register(ins) -> str | None:
    for op in ins.operands:
        if (
            op.type == capstone.arm64.ARM64_OP_REG
            and (op.access & capstone.CS_AC_WRITE)
        ):
            return canonical(ins.reg_name(op.reg))
    return None


def memory_operand(ins):
    for op in ins.operands:
        if op.type == capstone.arm64.ARM64_OP_MEM:
            return op
    return None


def add_range(values: frozenset[int], start: int, width: int) -> frozenset[int]:
    return values | frozenset(range(start, start + width))


def store_width(ins, dataregs: list[str]) -> int:
    if ins.mnemonic in S.PAIRW:
        return 2 * S.reg_width(dataregs[0] if dataregs else "x0", "str")
    return S.reg_width(dataregs[0] if dataregs else "x0", ins.mnemonic)


def stack_store(state: PathState, ins) -> PathState:
    if ins.mnemonic not in S.STOREW and ins.mnemonic not in S.PAIRW:
        return state
    mem = memory_operand(ins)
    if mem is None:
        return replace(
            state,
            unknown_reasons=state.unknown_reasons | {"store-without-memory-operand"},
        )
    dataregs = [
        width_register(ins.reg_name(op.reg))
        for op in ins.operands
        if op.type == capstone.arm64.ARM64_OP_REG
        and not (op.access & capstone.CS_AC_WRITE)
    ]
    width = store_width(ins, dataregs)
    if width <= 0:
        return replace(
            state,
            unknown_reasons=state.unknown_reasons | {"unsupported-store-width"},
        )
    base = canonical(ins.reg_name(mem.mem.base)) if mem.mem.base else None
    reg_sp = mapping(state, "reg_sp")
    if base == "sp":
        base_offset = state.sp_delta
    else:
        base_offset = reg_sp.get(base)
    if base_offset is None:
        return replace(
            state,
            unknown_reasons=state.unknown_reasons | {"unmodeled-store-address"},
        )
    offset = base_offset + (mem.mem.disp or 0)
    updated = replace(state, written=add_range(state.written, offset, width))
    if getattr(ins, "writeback", False):
        if base != "sp" or state.sp_delta is None:
            return replace(
                updated,
                sp_delta=None,
                unknown_reasons=updated.unknown_reasons
                | {"unmodeled-stack-writeback"},
            )
        updated = replace(updated, sp_delta=state.sp_delta + (mem.mem.disp or 0))
    return updated


def update_sp(state: PathState, ins) -> PathState:
    if not C.writes_register(ins, "sp"):
        return state
    ops = ins.operands
    if (
        ins.mnemonic in {"add", "sub"}
        and len(ops) >= 3
        and ops[1].type == capstone.arm64.ARM64_OP_REG
        and canonical(ins.reg_name(ops[1].reg)) == "sp"
        and immediate(ops[2]) is not None
        and state.sp_delta is not None
    ):
        amount = immediate(ops[2])
        delta = amount if ins.mnemonic == "add" else -amount
        return replace(state, sp_delta=state.sp_delta + delta)
    return replace(
        state,
        sp_delta=None,
        unknown_reasons=state.unknown_reasons | {"unmodeled-sp-change"},
    )


def derive_register(state: PathState, ins, dest: str) -> PathState:
    reg_sp = mapping(state, "reg_sp")
    reg_const = mapping(state, "reg_const")
    reg_sp.pop(dest, None)
    reg_const.pop(dest, None)
    ops = ins.operands
    if len(ops) < 2:
        return with_mapping(with_mapping(state, "reg_sp", reg_sp), "reg_const", reg_const)

    src = canonical(ins.reg_name(ops[1].reg)) \
        if ops[1].type == capstone.arm64.ARM64_OP_REG else None
    imm = immediate(ops[1])
    sp_value = None
    const_value = None
    if ins.mnemonic in {"mov", "movz"} and imm is not None:
        const_value = imm & ((1 << 64) - 1)
    elif ins.mnemonic == "mov" and src is not None:
        sp_value = state.sp_delta if src == "sp" else reg_sp.get(src)
        const_value = reg_const.get(src)
    elif ins.mnemonic in {"add", "sub"} and len(ops) >= 3:
        amount = immediate(ops[2])
        if amount is not None and src is not None:
            if src == "sp":
                if state.sp_delta is not None:
                    sp_value = state.sp_delta + (amount if ins.mnemonic == "add" else -amount)
            elif src in reg_sp:
                sp_value = reg_sp[src] + (amount if ins.mnemonic == "add" else -amount)
            elif src in reg_const:
                const_value = (reg_const[src] + (amount if ins.mnemonic == "add" else -amount)) & ((1 << 64) - 1)
    elif ins.mnemonic == "lsl" and len(ops) >= 3 and src in reg_const:
        amount = immediate(ops[2])
        if amount is not None:
            const_value = (reg_const[src] << amount) & ((1 << 64) - 1)
    elif ins.mnemonic == "and" and len(ops) >= 3 and src in reg_const:
        amount = immediate(ops[2])
        if amount is not None:
            const_value = reg_const[src] & amount

    if sp_value is not None:
        reg_sp[dest] = sp_value
    if const_value is not None:
        reg_const[dest] = const_value
    state = with_mapping(with_mapping(state, "reg_sp", reg_sp), "reg_const", reg_const)
    if dest == "x0":
        reasons = set(state.unknown_reasons)
        if sp_value is not None:
            reasons.discard("unknown-x0-source")
        else:
            reasons.add("unknown-x0-source")
        state = replace(
            state,
            x0_source=sp_value,
            unknown_reasons=frozenset(reasons),
        )
    if dest == "x1":
        reasons = set(state.unknown_reasons)
        reasons.discard("unknown-destination")
        state = replace(
            state,
            x1_defined=True,
            unknown_reasons=frozenset(reasons),
        )
    if dest == "x2":
        reasons = set(state.unknown_reasons)
        if const_value is not None:
            reasons.discard("unknown-length")
        state = replace(
            state,
            x2_const=const_value,
            unknown_reasons=frozenset(reasons),
        )
    return state


def clobber_call(state: PathState, ins) -> PathState:
    reg_sp = mapping(state, "reg_sp")
    reg_const = mapping(state, "reg_const")
    helper = set(state.helper_cover)
    for reg in REGISTERS[:8]:
        if reg in reg_sp:
            helper.add(reg_sp[reg])
    clobbered = CALLER_SAVED if ins.mnemonic == "bl" else REGISTERS
    for reg in clobbered:
        reg_sp.pop(reg, None)
        reg_const.pop(reg, None)
    return replace(
        with_mapping(with_mapping(state, "reg_sp", reg_sp), "reg_const", reg_const),
        x0_source=None,
        x1_defined=False,
        x2_const=None,
        helper_cover=frozenset(helper),
    )


def transfer_one(state: PathState, ins, site: int) -> PathState:
    if ins.address >= site:
        return state
    state = stack_store(state, ins)
    state = update_sp(state, ins)
    if C.CFG.is_call(ins.mnemonic):
        return clobber_call(state, ins)
    dest = written_register(ins)
    if dest is None or dest == "sp":
        return state
    return derive_register(state, ins, dest)


def cap_states(states: set[PathState]) -> set[PathState]:
    if len(states) <= MAX_STATES:
        return states
    return {
        replace(
            INITIAL,
            unknown_reasons=frozenset({"path-state-cap"}),
        )
    }


def path_states(insns: list, fstart: int, site: int) -> tuple[set[PathState], str]:
    if len(insns) > MAX_INSTRUCTIONS:
        return {
            replace(INITIAL, unknown_reasons=frozenset({"instruction-budget"}))
        }, "instruction-budget"
    order, blocks = C.CFG.build(insns, fstart, site + 4)
    if not order:
        return set(), "no-disassembly"
    entry = order[0]
    call_block = C.CFG.block_of(order, site)
    if call_block is None:
        return set(), "call-block-unresolved"
    forward = C.CFG.reachable_from(order, blocks, entry)
    backward = C.CFG.reaching(order, blocks, call_block)
    active = forward & backward
    if call_block not in forward:
        return set(), "entry-to-call-unresolved-under-direct-branch-model"
    in_states: dict[int, set[PathState]] = {entry: {INITIAL}}
    out_states: dict[int, set[PathState]] = {}
    work = [entry]
    queued = {entry}
    work_steps = 0
    while work:
        work_steps += 1
        if work_steps > MAX_WORK_STEPS:
            return {
                replace(INITIAL, unknown_reasons=frozenset({"path-state-budget"}))
            }, "path-state-budget"
        block_addr = work.pop(0)
        queued.discard(block_addr)
        if block_addr not in active:
            continue
        if block_addr != entry:
            incoming = set()
            for pred in order:
                if block_addr in blocks[pred].succ:
                    incoming |= out_states.get(pred, set())
            if not incoming:
                continue
            in_states[block_addr] = cap_states(incoming)
        current = in_states.get(block_addr, set())
        out = set()
        for state in current:
            for ins in blocks[block_addr].insns:
                state = transfer_one(state, ins, site)
            out.add(state)
        out = cap_states(out)
        if sum(len(states) for states in out_states.values()) + len(out) > MAX_TOTAL_STATES:
            return {
                replace(INITIAL, unknown_reasons=frozenset({"path-state-budget"}))
            }, "path-state-budget"
        if out_states.get(block_addr) == out:
            continue
        out_states[block_addr] = out
        for successor in blocks[block_addr].succ:
            if successor in active and successor not in queued:
                work.append(successor)
                queued.add(successor)
    call_states = set()
    for state in in_states.get(call_block, set()):
        current = state
        for ins in blocks[call_block].insns:
            current = transfer_one(current, ins, site)
        call_states.add(current)
    return cap_states(call_states), "direct-branch-reachable"


def intervals(values: frozenset[int] | set[int]) -> list[list[int]]:
    ordered = sorted(values)
    if not ordered:
        return []
    out = []
    start = previous = ordered[0]
    for value in ordered[1:]:
        if value != previous + 1:
            out.append([start, previous + 1])
            start = value
        previous = value
    out.append([start, previous + 1])
    return out


def evaluate(state: PathState) -> dict:
    if state.x0_source is None:
        return {"status": "unknown", "unknown_reasons": sorted(state.unknown_reasons | {"unknown-source"})}
    if not state.x1_defined:
        return {"status": "unknown", "unknown_reasons": sorted(state.unknown_reasons | {"unknown-destination"})}
    if state.x2_const is None or not 0 < state.x2_const <= 0x4000:
        return {"status": "unknown", "unknown_reasons": sorted(state.unknown_reasons | {"unknown-length"})}
    missing = frozenset(
        value for value in range(state.x0_source, state.x0_source + state.x2_const)
        if value not in state.written
    )
    helper_missing = frozenset(
        value for value in missing
        if any(start <= value for start in state.helper_cover)
    )
    reasons = set(state.unknown_reasons)
    if not missing:
        # Unknown stores cannot make an already initialized source range
        # uninitialized. Keep these reasons when bytes are missing because
        # the unknown store might be the missing write.
        reasons -= COVERAGE_ONLY_REASONS
    if missing and not helper_missing and not reasons:
        status = "some-path-uncovered"
    elif missing:
        status = "unknown"
        reasons = reasons | {"direct-coverage-incomplete"}
    else:
        status = "all-paths-covered" if not reasons else "unknown"
    return {
        "status": status,
        "x0_source_offset": state.x0_source,
        "x1_defined": state.x1_defined,
        "x2_length": state.x2_const,
        "sp_delta": state.sp_delta,
        "written_intervals": intervals(state.written),
        "missing_intervals": intervals(missing),
        "helper_cover_starts": sorted(state.helper_cover),
        "unknown_reasons": sorted(reasons),
    }


def review_row(data: bytes, regions: list, row: dict) -> dict:
    site = int(row["copyout"], 16)
    fstart = int(row["function_start"], 16)
    insns = C.disassemble_to_site(data, regions, fstart, site)
    states, control_flow_status = path_states(insns, fstart, site)
    evaluated = [evaluate(state) for state in states]
    if control_flow_status != "direct-branch-reachable":
        aggregate = "unknown"
    elif not evaluated:
        aggregate = "unknown"
    elif all(item["status"] == "all-paths-covered" for item in evaluated):
        aggregate = "all-paths-covered"
    elif any(item["status"] == "some-path-uncovered" for item in evaluated):
        aggregate = "some-path-uncovered"
    else:
        aggregate = "unknown"
    return {
        "build": row["build"],
        "kernel_sha256": row["kernel_sha256"],
        "copyout_endpoint": row["copyout_endpoint"],
        "copyout": row["copyout"],
        "function_start": row["function_start"],
        "review_status": "OPEN",
        "scope_verdict": (
            "CLEAN_NEGATIVE_STACK_INITIALIZATION"
            if aggregate == "all-paths-covered"
            else "OPEN"
        ),
        "cfg_model": "direct-branch-only",
        "control_flow_status": control_flow_status,
        "path_count": len(evaluated),
        "aggregate_status": aggregate,
        "path_summaries": evaluated,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Host-only path-specific copyout coverage review"
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("../results/copyout_mov_sp_shadow_2026-11-27.json"),
        help="persisted shadow JSON receipt",
    )
    parser.add_argument(
        "--cfg-receipt",
        type=Path,
        default=Path("../results/copyout_sp_cfg_review_2026-11-27.json"),
        help="prior hash-validated direct-branch CFG receipt",
    )
    parser.add_argument("--json", type=Path, help="optional JSON output path")
    args = parser.parse_args()

    source = json.loads(args.input.read_text(encoding="utf-8"))
    if source.get("schema_version") != "copyout-mov-sp-shadow-v2":
        raise RuntimeError("shadow receipt schema is stale or unversioned")
    cfg_source = json.loads(args.cfg_receipt.read_text(encoding="utf-8"))
    if cfg_source.get("schema_version") != "copyout-sp-cfg-review-v2":
        raise RuntimeError("CFG receipt schema is stale or unversioned")
    artifacts = []
    for name, cfg in G.BUILDS.items():
        data = G.validate_artifact(name, cfg)
        regions = D.A.kext_regions(data)
        artifact = next(item for item in source["artifacts"] if item["build"] == name)
        if artifact["sha256"] != cfg["sha256"]:
            raise RuntimeError(f"{name}: shadow receipt hash does not match config")
        if int(artifact["copyout"], 16) != cfg["copyout"]:
            raise RuntimeError(f"{name}: shadow receipt endpoint does not match config")
        cfg_artifact = next(
            item for item in cfg_source["artifacts"] if item["build"] == name
        )
        if cfg_artifact["sha256"] != cfg["sha256"]:
            raise RuntimeError(f"{name}: CFG receipt hash does not match config")
        if int(cfg_artifact["copyout"], 16) != cfg["copyout"]:
            raise RuntimeError(f"{name}: CFG receipt endpoint does not match config")
        rows = artifact["newly_resolved_rows"]
        row_sites = [int(row["copyout"], 16) for row in rows]
        cfg_sites = {
            int(row["copyout"], 16): row
            for row in cfg_artifact["reviewed_rows"]
        }
        if len(row_sites) != len(set(row_sites)) or set(row_sites) != set(cfg_sites):
            raise RuntimeError(f"{name}: shadow receipt row population is stale")
        for row in rows:
            cfg_row = cfg_sites[int(row["copyout"], 16)]
            if row["function_start"] != cfg_row["function_start"]:
                raise RuntimeError(f"{name}: row function start differs from CFG receipt")
        reviewed = [review_row(data, regions, row) for row in rows]
        artifacts.append({
            "build": name,
            "kernel": str(cfg["path"]),
            "sha256": cfg["sha256"],
            "copyout": hex(cfg["copyout"]),
            "rows": len(reviewed),
            "rows_all_paths_covered": sum(
                row["aggregate_status"] == "all-paths-covered" for row in reviewed
            ),
            "rows_some_path_uncovered": sum(
                row["aggregate_status"] == "some-path-uncovered" for row in reviewed
            ),
            "rows_unknown": sum(
                row["aggregate_status"] == "unknown" for row in reviewed
            ),
            "rows_scoped_clean_negative_stack_initialization": sum(
                row["scope_verdict"] == "CLEAN_NEGATIVE_STACK_INITIALIZATION"
                for row in reviewed
            ),
            "rows_with_helper_uncertainty": sum(
                any(
                    "helper" in reason
                    for path in row["path_summaries"]
                    for reason in path.get("unknown_reasons", [])
                )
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
        "model": "direct-branch-only path states with conservative store coverage",
        "claim_boundary": (
            "Scoped clean negatives cover only modeled stack-byte initialization; "
            "no vulnerability or kernel R/W verdict"
        ),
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
