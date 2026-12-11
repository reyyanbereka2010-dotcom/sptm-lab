#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the paired
           bounded-length copyout callsites.
[OUTPUT]: emits a scoped stack-initialization receipt for the two rows whose
          copy length is bounded by an unsigned `x19 <= 0x100` check.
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


SCHEMA = "copyout-bounded-length-recheck-v1"


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A3D_CDBC,
        "copyout": 0xFFFF_FFF0_0A3D_CEAC,
        "bound_cmp": 0xFFFF_FFF0_0A3D_CDF4,
        "bound_branch": 0xFFFF_FFF0_0A3D_CDF8,
        "zero_block": 0xFFFF_FFF0_0A3D_CE04,
        "source": 0xFFFF_FFF0_0A3D_CEA0,
        "length": 0xFFFF_FFF0_0A3D_CEA8,
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A41_DBD0,
        "copyout": 0xFFFF_FFF0_0A41_DCC0,
        "bound_cmp": 0xFFFF_FFF0_0A41_DC08,
        "bound_branch": 0xFFFF_FFF0_0A41_DC0C,
        "zero_block": 0xFFFF_FFF0_0A41_DC18,
        "source": 0xFFFF_FFF0_0A41_DCB4,
        "length": 0xFFFF_FFF0_0A41_DCBC,
        "copyout_endpoint": 0xFFFF_FFF0_0A3E_E690,
    },
}


ZERO_STORE_OFFSETS = [0x00, 0x20, 0x40, 0x60, 0x80, 0xA0, 0xC0, 0xE0]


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


def verify_build(name: str, cfg: dict) -> dict:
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
    required = (
        "bound_cmp",
        "bound_branch",
        "source",
        "length",
        "copyout",
    )
    for key in required:
        if target[key] not in by_address:
            raise RuntimeError(f"{name}: missing {key} at {target[key]:#x}")

    if instruction_text(by_address[target["bound_cmp"]]) != "cmp x19, #0x100":
        raise RuntimeError(f"{name}: unexpected bound comparison")
    bound_branch = by_address[target["bound_branch"]]
    if bound_branch.mnemonic != "b.ls" or branch_target(bound_branch) != target["zero_block"]:
        raise RuntimeError(f"{name}: bound branch does not select the zeroing block")
    if instruction_text(by_address[target["source"]]) != "mov x0, sp":
        raise RuntimeError(f"{name}: unexpected source setup")
    if instruction_text(by_address[target["length"]]) != "mov x2, x19":
        raise RuntimeError(f"{name}: unexpected length setup")
    call = by_address[target["copyout"]]
    if call.mnemonic != "bl" or branch_target(call) != target["copyout_endpoint"]:
        raise RuntimeError(f"{name}: copyout endpoint mismatch")

    zero_block_index = next(
        (index for index, ins in enumerate(insns) if ins.address == target["zero_block"]),
        None,
    )
    if zero_block_index is None:
        raise RuntimeError(f"{name}: zeroing block is not in the decoded prefix")
    zeroing = [
        ins
        for ins in insns[zero_block_index :]
        if ins.address < target["source"]
    ]
    zeroing_text = {instruction_text(ins): ins for ins in zeroing}
    if "movi v0.2d, #0000000000000000" not in zeroing_text:
        raise RuntimeError(f"{name}: zero vector setup missing")

    store_evidence = []
    covered = set()
    for offset in ZERO_STORE_OFFSETS:
        expected = "stp q0, q0, [sp]" if offset == 0 else f"stp q0, q0, [sp, #{offset:#x}]"
        ins = zeroing_text.get(expected)
        if ins is None:
            raise RuntimeError(f"{name}: missing zero store {expected}")
        covered.update(range(offset, offset + 32))
        store_evidence.append({"instruction": expected, "address": hex(ins.address)})

    cfg_order, cfg_blocks = CFG.build(insns, target["function_start"], target["copyout"] + 4)
    cfg_index = {address: index for index, address in enumerate(cfg_order)}
    cfg_dominators = CFG.dominators(cfg_order, cfg_blocks)
    call_block = CFG.block_of(cfg_order, target["copyout"])
    zero_cfg_block = CFG.block_of(cfg_order, target["zero_block"])
    if call_block is None or zero_cfg_block is None:
        raise RuntimeError(f"{name}: CFG blocks missing")
    if not CFG.dominates(cfg_dominators, cfg_index, zero_cfg_block, call_block):
        raise RuntimeError(f"{name}: zeroing block does not dominate copyout")

    missing = [byte for byte in range(0, 0x100) if byte not in covered]
    if missing:
        raise RuntimeError(f"{name}: zeroing coverage is incomplete")

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "bound": {
            "comparison": hex(target["bound_cmp"]),
            "branch": hex(target["bound_branch"]),
            "condition": "unsigned x19 <= 0x100 reaches the zeroing path",
            "maximum_length": 0x100,
        },
        "source": {
            "address": hex(target["source"]),
            "instruction": instruction_text(by_address[target["source"]]),
            "source_offset": 0,
        },
        "length": {
            "address": hex(target["length"]),
            "instruction": instruction_text(by_address[target["length"]]),
            "possible_range": [0, 0x100],
        },
        "zeroing": {
            "block": hex(target["zero_block"]),
            "cfg_block": hex(zero_cfg_block),
            "call_cfg_block": hex(call_block),
            "dominates_copyout": True,
            "coverage": [0, 0x100],
            "stores": store_evidence,
        },
        "missing_intervals": [],
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "broader_review_status": "OPEN",
        "candidate_rows": 0,
    }


def render_report(receipt: dict) -> str:
    lines = [
        "# Copyout bounded-length recheck",
        "",
        "Host-only, hash-pinned recheck for the paired bounded-length copyout rows.",
        "",
        "## Boundary",
        "",
        "This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.",
        "",
        f"- Schema: `{receipt['schema_version']}`",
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
                f"- Bound: `{artifact['bound']['condition']}`",
                f"- Length setup: `{artifact['length']['instruction']}` at `{artifact['length']['address']}`",
                f"- Source setup: `{artifact['source']['instruction']}` at `{artifact['source']['address']}`",
                f"- Zeroing block: `{artifact['zeroing']['block']}`",
                f"- CFG dominance: `{artifact['zeroing']['dominates_copyout']}`",
                f"- Coverage: `{artifact['zeroing']['coverage']}`",
                f"- Missing intervals: `{artifact['missing_intervals']}`",
                f"- Scoped verdict: `{artifact['scope_verdict']}`",
                f"- Broader review: `{artifact['broader_review_status']}`",
                "",
            ]
        )
    lines.extend(
        [
            "## Conclusion",
            "",
            "Both builds bound the copy length to the fully zero-initialized 0x100-byte local stack buffer before the exact copyout call. This closes only the narrow stack-initialization question; destination provenance and broader kernel R/W questions remain open.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_bounded_length_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_bounded_length_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    artifacts = [verify_build(name, cfg) for name, cfg in G.BUILDS.items()]
    receipt = {
        "schema_version": SCHEMA,
        "coverage_status": "OPEN",
        "claim_boundary": "scoped stack-source initialization only; no kernel leak or kernel R/W conclusion",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report.write_text(render_report(receipt), encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
