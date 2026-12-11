#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the paired
           copyout callsites whose stack source is filled from a fixed
           kernel ``__const`` record.
[OUTPUT]: emits a scoped source-provenance receipt for the exact rows.
[POS]: host-only defensive recheck. It proves that the selected 0x20-byte
       stack source is initialized from a fixed kernel constant before the
       exact copyout call. It does not establish a kernel leak, kernel R/W,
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


SCHEMA = "copyout-const-fill-recheck-v1"


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A38_BE04,
        "copyout": 0xFFFF_FFF0_0A38_BEF4,
        "const_source": 0xFFFF_FFF0_0701_19B8,
        "load": 0xFFFF_FFF0_0A38_BE38,
        "fill": 0xFFFF_FFF0_0A38_BE3C,
        "source": 0xFFFF_FFF0_0A38_BEE8,
        "length": 0xFFFF_FFF0_0A38_BEF0,
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A3C_C9C8,
        "copyout": 0xFFFF_FFF0_0A3C_CAB8,
        "const_source": 0xFFFF_FFF0_0701_19C8,
        "load": 0xFFFF_FFF0_0A3C_C9FC,
        "fill": 0xFFFF_FFF0_0A3C_CA00,
        "source": 0xFFFF_FFF0_0A3C_CAAC,
        "length": 0xFFFF_FFF0_0A3C_CAB4,
        "copyout_endpoint": 0xFFFF_FFF0_0A3E_E690,
    },
}


EXPECTED_CONST = bytes.fromhex("6567617001000000" + "00" * 24)


def instruction_text(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def branch_target(ins) -> int | None:
    if not ins.operands or ins.operands[-1].type != capstone.arm64.ARM64_OP_IMM:
        return None
    value = int(ins.operands[-1].imm)
    return value + (1 << 64) if value < 0 else value


def region_for(regions: list, address: int) -> tuple | None:
    for region in regions:
        file_start, file_end, virtual_start, kext, segment = region
        virtual_end = virtual_start + (file_end - file_start)
        if virtual_start <= address < virtual_end:
            return region
    return None


def disassemble(data: bytes, regions: list, start: int, end: int) -> list:
    offset = A.v2f(regions, start)
    if offset is None:
        raise RuntimeError(f"unmapped virtual address: {start:#x}")
    size = end - start + 4
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True
    return list(md.disasm(data[offset : offset + size], start))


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
    required = ("load", "fill", "source", "length", "copyout")
    for key in required:
        if target[key] not in by_address:
            raise RuntimeError(f"{name}: missing {key} at {target[key]:#x}")

    expected = {
        "load": "ldp q0, q1, [x8]",
        "fill": "stp q0, q1, [sp]",
        "source": "mov x0, sp",
        "length": "mov w2, #0x20",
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

    const_offset = A.v2f(regions, target["const_source"])
    if const_offset is None:
        raise RuntimeError(f"{name}: constant source is not mapped")
    const_bytes = data[const_offset : const_offset + len(EXPECTED_CONST)]
    if const_bytes != EXPECTED_CONST:
        raise RuntimeError(f"{name}: fixed constant bytes changed")
    const_region = region_for(regions, target["const_source"])
    if const_region is None:
        raise RuntimeError(f"{name}: constant region is not identified")
    if const_region[3:] != ("com.apple.kernel", "__const"):
        raise RuntimeError(
            f"{name}: unexpected constant provenance: {const_region[3:]}"
        )

    order, blocks = CFG.build(
        insns,
        target["function_start"],
        target["copyout"] + 4,
    )
    if not order:
        raise RuntimeError(f"{name}: CFG is empty")
    block_index = {address: index for index, address in enumerate(order)}
    call_block = CFG.block_of(order, target["copyout"])
    fill_block = CFG.block_of(order, target["fill"])
    if call_block is None or fill_block is None:
        raise RuntimeError(f"{name}: fill/call CFG block missing")
    dominators = CFG.dominators(order, blocks)
    if not CFG.dominates(dominators, block_index, fill_block, call_block):
        raise RuntimeError(f"{name}: fixed fill does not dominate copyout")

    forward = CFG.reachable_from(order, blocks, order[0])
    backward = CFG.reaching(order, blocks, call_block)
    active = forward & backward
    active_stack_changes = []
    for address in order:
        if address not in active:
            continue
        for ins in blocks[address].insns:
            if target["fill"] < ins.address < target["copyout"]:
                if C.is_stack_change(ins):
                    active_stack_changes.append(instruction_text(ins))
    if active_stack_changes:
        raise RuntimeError(
            f"{name}: active stack changes after fixed fill: "
            f"{active_stack_changes}"
        )

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "constant_source": {
            "address": hex(target["const_source"]),
            "region": [const_region[3], const_region[4]],
            "bytes_hex": const_bytes.hex(),
            "length": len(const_bytes),
        },
        "fill": {
            "load_address": hex(target["load"]),
            "load_instruction": instruction_text(by_address[target["load"]]),
            "store_address": hex(target["fill"]),
            "store_instruction": instruction_text(by_address[target["fill"]]),
            "source_range": [0, 0x20],
            "cfg_block": hex(fill_block),
            "dominates_copyout": True,
        },
        "source": {
            "address": hex(target["source"]),
            "instruction": instruction_text(by_address[target["source"]]),
            "source_offset": 0,
        },
        "length": {
            "address": hex(target["length"]),
            "instruction": instruction_text(by_address[target["length"]]),
            "value": 0x20,
        },
        "copyout_cfg_block": hex(call_block),
        "active_stack_changes_after_fill": [],
        "missing_intervals": [],
        "scope_verdict": "CLEAN_NEGATIVE_STATIC_CONSTANT_SOURCE",
        "broader_review_status": "OPEN",
        "candidate_rows": 0,
    }


def render_report(receipt: dict) -> str:
    lines = [
        "# Copyout fixed-constant source recheck",
        "",
        "Host-only, hash-pinned recheck for the paired fixed-constant source rows.",
        "",
        "## Boundary",
        "",
        "This receipt proves only that the exact 0x20-byte stack source is filled from a fixed `com.apple.kernel.__const` record before copyout. It does not prove or test a kernel leak, kernel read, kernel write, caller reachability, or an exploit primitive.",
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
                f"- Constant source: `{artifact['constant_source']['address']}`",
                f"- Constant region: `{artifact['constant_source']['region']}`",
                f"- Fill: `{artifact['fill']['load_instruction']}` then `{artifact['fill']['store_instruction']}`",
                f"- Source setup: `{artifact['source']['instruction']}`",
                f"- Length setup: `{artifact['length']['instruction']}`",
                f"- CFG dominance: `{artifact['fill']['dominates_copyout']}`",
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
            "Both builds copy a fixed 32-byte record from the kernel `__const` region into the stack and pass that stack range to the exact copyout call. This closes only the fixed-source initialization question; destination provenance, reachability, and broader kernel R/W questions remain open.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_const_fill_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_const_fill_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    artifacts = [verify_build(name, cfg) for name, cfg in G.BUILDS.items()]
    receipt = {
        "schema_version": SCHEMA,
        "coverage_status": "OPEN",
        "claim_boundary": "scoped fixed-constant source initialization only; no kernel leak or kernel R/W conclusion",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    args.report.write_text(render_report(receipt))
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
