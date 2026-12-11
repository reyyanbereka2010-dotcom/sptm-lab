#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the paired
           copyout callsites that clamp a variable length into a zero-filled
           0x1a8-byte stack buffer.
[OUTPUT]: emits a scoped source-initialization receipt for the exact rows.
[POS]: host-only defensive recheck. It proves only the bounded source range
       for these callsites. It does not establish a kernel leak, kernel R/W,
       caller reachability, or an exploit primitive.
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


SCHEMA = "copyout-clamped-zero-1a8-variant-recheck-v1"
MAX_LENGTH = 0x1A8


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A68_7ADC,
        "copyout": 0xFFFF_FFF0_0A68_7D10,
        "bound_value": 0xFFFF_FFF0_0A68_7CAC,
        "bound_cmp": 0xFFFF_FFF0_0A68_7CB4,
        "bound_select": 0xFFFF_FFF0_0A68_7CB8,
        "zero_vector": 0xFFFF_FFF0_0A68_7CBC,
        "tail_zero": 0xFFFF_FFF0_0A68_7CB0,
        "source": 0xFFFF_FFF0_0A68_7D04,
        "length": 0xFFFF_FFF0_0A68_7D0C,
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A6C_A5C0,
        "copyout": 0xFFFF_FFF0_0A6C_A7F4,
        "bound_value": 0xFFFF_FFF0_0A6C_A790,
        "bound_cmp": 0xFFFF_FFF0_0A6C_A798,
        "bound_select": 0xFFFF_FFF0_0A6C_A79C,
        "zero_vector": 0xFFFF_FFF0_0A6C_A7A0,
        "tail_zero": 0xFFFF_FFF0_0A6C_A794,
        "source": 0xFFFF_FFF0_0A6C_A7E8,
        "length": 0xFFFF_FFF0_0A6C_A7F0,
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
    insns = disassemble(data, regions, target["function_start"], target["copyout"])
    by_address = {ins.address: ins for ins in insns}
    required = (
        "bound_value",
        "bound_cmp",
        "bound_select",
        "zero_vector",
        "tail_zero",
        "source",
        "length",
        "copyout",
    )
    for key in required:
        if target[key] not in by_address:
            raise RuntimeError(f"{name}: missing {key} at {target[key]:#x}")

    expected = {
        "bound_value": "mov w9, #0x1a8",
        "bound_cmp": "cmp w8, #0x1a8",
        "bound_select": "csel w20, w8, w9, lo",
        "zero_vector": "movi v0.2d, #0000000000000000",
        "tail_zero": "str xzr, [sp, #0x1a0]",
        "source": "mov x0, sp",
        "length": "mov x2, x20",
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
    covered = set(range(0x1A0, MAX_LENGTH))
    stores.append({
        "address": hex(target["tail_zero"]),
        "instruction": instruction_text(by_address[target["tail_zero"]]),
        "range": [0x1A0, MAX_LENGTH],
    })
    for offset in range(0, 0x1A0, 0x20):
        text = "stp q0, q0, [sp]" if offset == 0 else f"stp q0, q0, [sp, #{offset:#x}]"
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

    order, blocks = CFG.build(insns, target["function_start"], target["copyout"] + 4)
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
        if target["bound_select"] < ins.address < target["length"]
        and writes_x20(ins)
    ]
    if explicit_x20_writes:
        raise RuntimeError(f"{name}: x20 rewritten before copyout: {explicit_x20_writes}")

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "length_bound": {
            "compare": hex(target["bound_cmp"]),
            "select": hex(target["bound_select"]),
            "expression": "x20 = min(unsigned w8, 0x1a8); x2 = x20",
            "possible_range": [0, MAX_LENGTH],
            "x20_explicit_writes_after_select": [],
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
        "# Copyout clamped-zero 0x1a8 variant recheck",
        "",
        "Host-only, hash-pinned recheck for the paired variant copyout rows.",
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
            "Both builds clamp the copied length to at most 0x1a8 and initialize the complete selected stack range before copyout. This closes only the exact stack-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_clamped_zero_1a8_variant_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_clamped_zero_1a8_variant_recheck_2026-11-27.md",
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
