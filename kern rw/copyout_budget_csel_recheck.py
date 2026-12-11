#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the current
           bounded path-coverage receipt, and the two path-budgeted final
           copyout callsites.
[OUTPUT]: emits a finite-length CFG receipt for the two rows whose existing
          analyzer hit its state budget.
[POS]: host-only defensive recheck. It proves only source-byte initialization
       for these exact callsites. It does not establish a kernel leak, kernel
       R/W, or an exploit primitive.
"""

from __future__ import annotations

import argparse
import hashlib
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
import copyout_sp_cfg_review as C  # noqa: E402


SCHEMA = "copyout-budget-csel-recheck-v1"
SOURCE_SCHEMA = "copyout-sp-path-coverage-v2"


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A42_0668,
        "copyout": 0xFFFF_FFF0_0A42_0AB8,
        "csel": 0xFFFF_FFF0_0A42_0AAC,
        "source": 0xFFFF_FFF0_0A42_0AB0,
        "length_setup_cmp": 0xFFFF_FFF0_0A42_0AA0,
        "zero_block": 0xFFFF_FFF0_0A42_079C,
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A46_14A4,
        "copyout": 0xFFFF_FFF0_0A46_18F4,
        "csel": 0xFFFF_FFF0_0A46_18E8,
        "source": 0xFFFF_FFF0_0A46_18EC,
        "length_setup_cmp": 0xFFFF_FFF0_0A46_18DC,
        "zero_block": 0xFFFF_FFF0_0A46_15D8,
        "copyout_endpoint": 0xFFFF_FFF0_0A3E_E690,
    },
}


ZERO_STORE_OFFSETS = [0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instruction_text(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def branch_target(ins) -> int | None:
    if not ins.operands or ins.operands[-1].type != capstone.arm64.ARM64_OP_IMM:
        return None
    value = int(ins.operands[-1].imm)
    return value + (1 << 64) if value < 0 else value


def disassemble(data: bytes, regions: list, start: int, size: int) -> list:
    offset = D.A.v2f(regions, start)
    if offset is None:
        raise RuntimeError(f"unmapped virtual address: {start:#x}")
    return list(D.S.MD.disasm(data[offset : offset + size], start))


def verify_build(name: str, cfg: dict, source_artifact: dict) -> dict:
    target = TARGETS[name]
    data = G.validate_artifact(name, cfg)
    D.A._STARTS.clear()
    regions = D.A.kext_regions(data)
    insns = C.disassemble_to_site(
        data,
        regions,
        target["function_start"],
        target["copyout"],
    )
    by_address = {ins.address: ins for ins in insns}
    for key in ("length_setup_cmp", "csel", "source", "copyout"):
        if target[key] not in by_address:
            raise RuntimeError(f"{name}: missing {key} at {target[key]:#x}")

    expected = {
        "length_setup_cmp": "cmp w21, #0",
        "csel": "csel x2, x21, x8, eq",
        "source": "mov x0, sp",
    }
    for key, text in expected.items():
        if instruction_text(by_address[target[key]]) != text:
            raise RuntimeError(f"{name}: unexpected {key}: {instruction_text(by_address[target[key]])}")
    if instruction_text(by_address[target["copyout"]]) != f"bl #{target['copyout_endpoint']:#x}":
        raise RuntimeError(f"{name}: copyout instruction text changed")

    csel_index = next(index for index, ins in enumerate(insns) if ins.address == target["csel"])
    setup = [instruction_text(ins) for ins in insns[max(0, csel_index - 3) : csel_index]]
    for text in ("mov w8, #0xff", "mov w21, #0x110"):
        if text not in setup:
            raise RuntimeError(f"{name}: missing finite length setup: {text}")

    zero_index = next(
        (index for index, ins in enumerate(insns) if ins.address == target["zero_block"]),
        None,
    )
    if zero_index is None:
        raise RuntimeError(f"{name}: zeroing block not decoded")
    zeroing = [ins for ins in insns[zero_index:] if ins.address < target["source"]]
    zero_text = {instruction_text(ins): ins for ins in zeroing}
    if "movi v0.2d, #0000000000000000" not in zero_text:
        raise RuntimeError(f"{name}: zero vector setup missing")

    stores = []
    covered = set(range(0, 16))
    if "str q0, [sp]" not in zero_text:
        raise RuntimeError(f"{name}: first zero store missing")
    stores.append({"instruction": "str q0, [sp]", "address": hex(zero_text["str q0, [sp]"].address)})
    for offset in ZERO_STORE_OFFSETS:
        text = f"stp q0, q0, [sp, #{offset:#x}]"
        if text not in zero_text:
            raise RuntimeError(f"{name}: zero store missing: {text}")
        covered.update(range(offset, offset + 32))
        stores.append({"instruction": text, "address": hex(zero_text[text].address)})
    if min(covered) != 0 or max(covered) + 1 != 0x110 or len(covered) != 0x110:
        raise RuntimeError(f"{name}: zero-store interval is not contiguous [0,0x110)")

    cfg_order, cfg_blocks = CFG.build(insns, target["function_start"], target["copyout"] + 4)
    cfg_index = {address: index for index, address in enumerate(cfg_order)}
    cfg_dominators = CFG.dominators(cfg_order, cfg_blocks)
    zero_cfg_block = CFG.block_of(cfg_order, target["zero_block"])
    call_cfg_block = CFG.block_of(cfg_order, target["copyout"])
    if zero_cfg_block is None or call_cfg_block is None:
        raise RuntimeError(f"{name}: CFG block missing")
    if not CFG.dominates(cfg_dominators, cfg_index, zero_cfg_block, call_cfg_block):
        raise RuntimeError(f"{name}: zeroing block does not dominate copyout")
    if any(
        ins.mnemonic.startswith(("blr", "blra")) or CFG.is_indirect_exit(ins.mnemonic)
        for ins in insns
    ):
        raise RuntimeError(f"{name}: indirect control flow appears before copyout")
    active_blocks = CFG.reaching(cfg_order, cfg_blocks, call_cfg_block)
    if any(
        C.is_stack_change(ins)
        for block in active_blocks
        for ins in cfg_blocks[block].insns
        if target["zero_block"] <= ins.address < target["source"]
    ):
        raise RuntimeError(f"{name}: stack pointer changes after zeroing block")

    source_rows = [row for row in source_artifact["reviewed_rows"] if row["copyout"] == hex(target["copyout"])]
    if len(source_rows) != 1:
        raise RuntimeError(f"{name}: path receipt row missing or duplicated")
    if source_rows[0]["control_flow_status"] != "path-state-budget":
        raise RuntimeError(f"{name}: source row is not the expected budgeted row")

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "source_receipt_status": source_rows[0]["control_flow_status"],
        "cfg": {
            "block_count": len(cfg_order),
            "zero_block": hex(zero_cfg_block),
            "call_block": hex(call_cfg_block),
            "zero_block_dominates_call": True,
            "indirect_control_flow_before_call": False,
            "stack_change_after_zero_block": False,
        },
        "length": {
            "condition": "cmp w21,#0 followed by csel x2,x21,x8,eq",
            "possible_values": [0xFF, 0x110],
        },
        "source": {
            "instruction": instruction_text(by_address[target["source"]]),
            "source_offset": 0,
            "coverage": [0, 0x110],
            "missing_by_length": {"0xff": [], "0x110": []},
        },
        "zero_stores": stores,
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "broader_review_status": "OPEN",
        "candidate_rows": 0,
    }


def render_report(receipt: dict, source_hash: str) -> str:
    lines = [
        "# Copyout path-budget csel recheck",
        "",
        "Host-only, hash-pinned loop-invariant recheck for the two path-budgeted final copyout rows.",
        "",
        "## Boundary",
        "",
        "This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.",
        "",
        f"- Schema: `{receipt['schema_version']}`",
        f"- Input receipt SHA-256: `{source_hash}`",
        f"- 24A446 kernel SHA-256: `{G.BUILDS['24A446']['sha256']}`",
        f"- 24B156 kernel SHA-256: `{G.BUILDS['24B156']['sha256']}`",
        "",
    ]
    for artifact in receipt["artifacts"]:
        lines.extend(
            [
                f"## {artifact['build']}",
                "",
                f"- Copyout callsite: `{artifact['copyout']}`",
                f"- Existing analyzer state: `{artifact['source_receipt_status']}`",
                f"- CFG blocks: `{artifact['cfg']['block_count']}`",
                f"- Zeroing block: `{artifact['cfg']['zero_block']}`",
                f"- Call block: `{artifact['cfg']['call_block']}`",
                f"- Dominance: `{artifact['cfg']['zero_block_dominates_call']}`",
                f"- Possible lengths: `{artifact['length']['possible_values']}`",
                f"- Coverage: `{artifact['source']['coverage']}`",
                f"- Missing intervals: `{artifact['source']['missing_by_length']}`",
                f"- Scoped verdict: `{artifact['scope_verdict']}`",
                f"- Broader review: `{artifact['broader_review_status']}`",
                "",
            ]
        )
    lines.extend(
        [
            "## Conclusion",
            "",
            "The finite length set and dominating zeroing block resolve the two path-budget rows for the narrow stack-initialization predicate. The original bounded analyzer receipt remains unchanged; destination provenance and broader security claims remain OPEN.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=REPO / "results" / "copyout_sp_path_coverage_2026-11-27.json",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_budget_csel_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_budget_csel_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    source_hash = sha256_file(args.input)
    source = json.loads(args.input.read_text(encoding="utf-8"))
    if source.get("schema_version") != SOURCE_SCHEMA:
        raise RuntimeError("path-coverage receipt schema is stale or unversioned")
    artifacts = []
    for name, cfg in G.BUILDS.items():
        source_artifact = next(item for item in source["artifacts"] if item["build"] == name)
        if source_artifact["sha256"] != cfg["sha256"]:
            raise RuntimeError(f"{name}: source receipt hash mismatch")
        artifacts.append(verify_build(name, cfg, source_artifact))
    receipt = {
        "schema_version": SCHEMA,
        "input_receipt": str(args.input),
        "input_receipt_sha256": source_hash,
        "coverage_status": "OPEN",
        "claim_boundary": "scoped stack-source initialization only; no kernel leak or kernel R/W conclusion",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report.write_text(render_report(receipt, source_hash), encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
