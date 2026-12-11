#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the paired
           copyout callsites that clamp a length to 0x190 after zeroing a
           stack buffer.
[OUTPUT]: emits a scoped length-and-source-initialization receipt.
[POS]: host-only defensive recheck. It proves only the exact bounded source
       range for these callsites. It does not establish a kernel leak, kernel
       R/W, caller reachability, or an exploit primitive.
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
import arm64_cfg as CFG  # noqa: E402
import copyout_artifact_gate as G  # noqa: E402
import copyout_sp_cfg_review as C  # noqa: E402


SCHEMA = "copyout-clamped-zero-190-recheck-v1"
MAX_LENGTH = 0x190


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A79_7240,
        "copyout": 0xFFFF_FFF0_0A79_72C8,
        "capture": 0xFFFF_FFF0_0A79_7258,
        "bound_value": 0xFFFF_FFF0_0A79_72B4,
        "bound_cmp": 0xFFFF_FFF0_0A79_72B8,
        "bound_select": 0xFFFF_FFF0_0A79_72BC,
        "zero_vector": 0xFFFF_FFF0_0A79_7260,
        "source": 0xFFFF_FFF0_0A79_72C0,
        "length": 0xFFFF_FFF0_0A79_72BC,
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A7D_A928,
        "copyout": 0xFFFF_FFF0_0A7D_A9B0,
        "capture": 0xFFFF_FFF0_0A7D_A940,
        "bound_value": 0xFFFF_FFF0_0A7D_A99C,
        "bound_cmp": 0xFFFF_FFF0_0A7D_A9A0,
        "bound_select": 0xFFFF_FFF0_0A7D_A9A4,
        "zero_vector": 0xFFFF_FFF0_0A7D_A948,
        "source": 0xFFFF_FFF0_0A7D_A9A8,
        "length": 0xFFFF_FFF0_0A7D_A9A4,
        "copyout_endpoint": 0xFFFF_FFF0_0A3E_E690,
    },
}


def instruction_text(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def branch_target(ins) -> int | None:
    if not ins.operands or ins.operands[-1].type != capstone.arm64.ARM64_OP_IMM:
        return None
    value = int(ins.operands[-1].imm)
    return value + (1 << 64) if value < 0 else value


def disassemble(data: bytes, regions: list, start: int, end: int) -> list:
    offset = A.v2f(regions, start)
    if offset is None:
        raise RuntimeError(f"unmapped virtual address: {start:#x}")
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True
    return list(md.disasm(data[offset : offset + (end - start) + 4], start))


def writes_x20(ins) -> bool:
    if ins.mnemonic in {"cmp", "cmn", "tst", "ccmp", "ccmn"}:
        return False
    return any(
        op.type == capstone.arm64.ARM64_OP_REG
        and op.access & capstone.CS_AC_WRITE
        and ins.reg_name(op.reg) in {"w20", "x20"}
        for op in ins.operands
    )


def verify_build(name: str, cfg: dict) -> dict:
    target = TARGETS[name]
    data = G.validate_artifact(name, cfg)
    A._STARTS.clear()
    regions = A.kext_regions(data)
    insns = disassemble(
        data,
        regions,
        target["function_start"],
        target["copyout"],
    )
    by_address = {ins.address: ins for ins in insns}
    required = (
        "capture",
        "bound_value",
        "bound_cmp",
        "bound_select",
        "zero_vector",
        "source",
        "length",
        "copyout",
    )
    for key in required:
        if target[key] not in by_address:
            raise RuntimeError(f"{name}: missing {key} at {target[key]:#x}")

    expected = {
        "capture": "mov x20, x2",
        "bound_value": "mov w8, #0x190",
        "bound_cmp": "cmp x20, #0x190",
        "bound_select": "csel x2, x20, x8, lo",
        "zero_vector": "movi v0.2d, #0000000000000000",
        "source": "mov x0, sp",
        "length": "csel x2, x20, x8, lo",
    }
    for key, text in expected.items():
        actual = instruction_text(by_address[target[key]])
        if actual != text:
            raise RuntimeError(
                f"{name}: unexpected {key} instruction: {actual!r} != {text!r}"
            )

    call = by_address[target["copyout"]]
    if call.mnemonic != "bl" or branch_target(call) != target["copyout_endpoint"]:
        raise RuntimeError(f"{name}: copyout endpoint mismatch")

    stores = []
    covered = set(range(0, 0x10))
    base_text = "str q0, [sp]"
    base_matches = [
        ins
        for ins in insns
        if ins.address >= target["zero_vector"]
        and ins.address < target["source"]
        and instruction_text(ins) == base_text
    ]
    if len(base_matches) != 1:
        raise RuntimeError(
            f"{name}: expected one zero store {base_text}, found {len(base_matches)}"
        )
    stores.append({
        "address": hex(base_matches[0].address),
        "instruction": base_text,
        "range": [0, 0x10],
    })
    for offset in range(0x10, MAX_LENGTH, 0x20):
        text = f"stp q0, q0, [sp, #{offset:#x}]"
        matches = [
            ins
            for ins in insns
            if ins.address >= target["zero_vector"]
            and ins.address < target["source"]
            and instruction_text(ins) == text
        ]
        if len(matches) != 1:
            raise RuntimeError(f"{name}: expected one zero store {text}, found {len(matches)}")
        covered.update(range(offset, offset + 0x20))
        stores.append({
            "address": hex(matches[0].address),
            "instruction": text,
            "range": [offset, offset + 0x20],
        })
    missing = [byte for byte in range(MAX_LENGTH) if byte not in covered]
    if missing:
        raise RuntimeError(f"{name}: zero coverage incomplete: {missing[:8]}")

    order, blocks = CFG.build(
        insns,
        target["function_start"],
        target["copyout"] + 4,
    )
    if not order:
        raise RuntimeError(f"{name}: CFG is empty")
    block_index = {address: index for index, address in enumerate(order)}
    call_block = CFG.block_of(order, target["copyout"])
    fill_block = CFG.block_of(order, target["zero_vector"])
    if call_block is None or fill_block is None:
        raise RuntimeError(f"{name}: fill/copyout CFG block missing")
    dominators = CFG.dominators(order, blocks)
    if not CFG.dominates(dominators, block_index, fill_block, call_block):
        raise RuntimeError(f"{name}: zero-fill block does not dominate copyout")

    forward = CFG.reachable_from(order, blocks, order[0])
    backward = CFG.reaching(order, blocks, call_block)
    active_stack_changes = []
    for address in order:
        if address not in (forward & backward):
            continue
        for ins in blocks[address].insns:
            if target["zero_vector"] < ins.address < target["copyout"]:
                if C.is_stack_change(ins):
                    active_stack_changes.append(instruction_text(ins))
    if active_stack_changes:
        raise RuntimeError(
            f"{name}: active stack changes after zeroing: {active_stack_changes}"
        )

    explicit_x20_writes = [
        instruction_text(ins)
        for ins in insns
        if target["capture"] < ins.address < target["bound_select"]
        and writes_x20(ins)
    ]
    if explicit_x20_writes:
        raise RuntimeError(f"{name}: x20 rewritten before clamp: {explicit_x20_writes}")

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "length_bound": {
            "capture": hex(target["capture"]),
            "compare": hex(target["bound_cmp"]),
            "select": hex(target["bound_select"]),
            "expression": "x2 = min(unsigned input x20, 0x190)",
            "possible_range": [0, MAX_LENGTH],
            "x20_explicit_writes_after_capture": [],
        },
        "source": {
            "address": hex(target["source"]),
            "instruction": instruction_text(by_address[target["source"]]),
            "source_range": [0, MAX_LENGTH],
        },
        "zeroing": {
            "vector_zero": hex(target["zero_vector"]),
            "stores": stores,
            "coverage": [0, MAX_LENGTH],
            "cfg_block": hex(fill_block),
            "copyout_cfg_block": hex(call_block),
            "dominates_copyout": True,
        },
        "active_stack_changes_after_zeroing": [],
        "missing_intervals": [],
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "broader_review_status": "OPEN",
        "candidate_rows": 0,
    }


def render_report(receipt: dict) -> str:
    lines = [
        "# Copyout clamped-zero-0x190 recheck",
        "",
        "Host-only, hash-pinned recheck for the paired 0x190-clamped copyout rows.",
        "",
        "## Boundary",
        "",
        "This receipt proves only the bounded source range and its stack initialization. It does not prove or test a kernel leak, kernel read, kernel write, caller reachability, or an exploit primitive.",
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
                f"- Length model: `{artifact['length_bound']['expression']}`",
                f"- Possible length range: `{artifact['length_bound']['possible_range']}`",
                f"- Source setup: `{artifact['source']['instruction']}`",
                f"- Zeroing coverage: `{artifact['zeroing']['coverage']}`",
                f"- CFG dominance: `{artifact['zeroing']['dominates_copyout']}`",
                f"- Active stack changes after zeroing: `{artifact['active_stack_changes_after_zeroing']}`",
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
            "Both builds clamp the copied length to at most 0x190 and initialize the complete selected stack range before copyout. This closes only the exact stack-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_clamped_zero_190_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_clamped_zero_190_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    artifacts = [verify_build(name, cfg) for name, cfg in G.BUILDS.items()]
    receipt = {
        "schema_version": SCHEMA,
        "coverage_status": "OPEN",
        "claim_boundary": "scoped clamped-length stack-source initialization only; no kernel leak or kernel R/W conclusion",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    args.report.write_text(render_report(receipt))
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
