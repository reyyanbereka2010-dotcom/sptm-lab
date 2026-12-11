#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the exact
           finite-length copyout callsites in the paired functions.
[OUTPUT]: emits a scoped stack-initialization receipt for the two callsites
          whose copy length is selected by a two-value csel.
[POS]: host-only defensive recheck. It proves only source-byte initialization
       for these two callsites. It does not establish a kernel leak, kernel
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

import copyout_artifact_gate as G  # noqa: E402
import copyout_mov_sp_gap as D  # noqa: E402
import copyout_sp_cfg_review as C  # noqa: E402
import arm64_cfg as CFG  # noqa: E402


SCHEMA = "copyout-csel-length-recheck-v1"


TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A42_0668,
        "copyout": 0xFFFF_FFF0_0A42_0980,
        "csel": 0xFFFF_FFF0_0A42_0974,
        "source": 0xFFFF_FFF0_0A42_0978,
        "length_values": [0x12F, 0x150],
        "copyout_endpoint": 0xFFFF_FFF0_0A3A_DA3C,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A46_14A4,
        "copyout": 0xFFFF_FFF0_0A46_17BC,
        "csel": 0xFFFF_FFF0_0A46_17B0,
        "source": 0xFFFF_FFF0_0A46_17B4,
        "length_values": [0x12F, 0x150],
        "copyout_endpoint": 0xFFFF_FFF0_0A3E_E690,
    },
}


STORE_OFFSETS = [0x10, 0x30, 0x50, 0x70, 0x90, 0xB0, 0xD0, 0xF0, 0x110, 0x130]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instruction_text(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def disassemble(data: bytes, regions: list, start: int, size: int) -> list:
    offset = D.A.v2f(regions, start)
    if offset is None:
        raise RuntimeError(f"unmapped virtual address: {start:#x}")
    return list(D.S.MD.disasm(data[offset : offset + size], start))


def branch_target(ins) -> int | None:
    if ins.mnemonic not in {"bl", "b", "b.lo", "b.hi", "b.ls", "b.eq", "b.ne"}:
        return None
    if not ins.operands or ins.operands[0].type != capstone.arm64.ARM64_OP_IMM:
        return None
    value = int(ins.operands[0].imm)
    return value + (1 << 64) if value < 0 else value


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
    for address in (target["csel"], target["source"], target["copyout"]):
        if address not in by_address:
            raise RuntimeError(f"{name}: missing instruction at {address:#x}")

    csel = by_address[target["csel"]]
    source = by_address[target["source"]]
    call = by_address[target["copyout"]]
    if instruction_text(csel) != "csel x2, x21, x8, eq":
        raise RuntimeError(f"{name}: unexpected length selector: {instruction_text(csel)}")
    if instruction_text(source) != "mov x0, sp":
        raise RuntimeError(f"{name}: unexpected source setup: {instruction_text(source)}")
    if call.mnemonic != "bl" or branch_target(call) != target["copyout_endpoint"]:
        raise RuntimeError(f"{name}: copyout endpoint mismatch at {target['copyout']:#x}")

    csel_index = insns.index(csel)
    setup = [instruction_text(ins) for ins in insns[max(0, csel_index - 4) : csel_index]]
    for expected in ("mov w8, #0x12f", "mov w21, #0x150"):
        if expected not in setup:
            raise RuntimeError(f"{name}: missing finite length setup: {expected}")

    covered = set(range(0, 16))
    store_evidence = []
    expected_store_text = {"str q0, [sp]"}
    for offset in STORE_OFFSETS:
        expected_store_text.add(f"stp q0, q0, [sp, #{offset:#x}]")
        covered.update(range(offset, offset + 32))
    found_all = {}
    for ins in insns:
        if ins.address < target["csel"]:
            found_all.setdefault(instruction_text(ins), []).append(ins)
    found = {
        text: min(matches, key=lambda ins: ins.address)
        for text, matches in found_all.items()
    }
    cfg_order, cfg_blocks = CFG.build(insns, target["function_start"], target["copyout"] + 4)
    cfg_index = {address: index for index, address in enumerate(cfg_order)}
    cfg_dominators = CFG.dominators(cfg_order, cfg_blocks)
    call_block = CFG.block_of(cfg_order, target["copyout"])
    initializer_block = CFG.block_of(cfg_order, found["str q0, [sp]"].address)
    if call_block is None or initializer_block is None:
        raise RuntimeError(f"{name}: could not resolve CFG blocks")
    if not CFG.dominates(cfg_dominators, cfg_index, initializer_block, call_block):
        raise RuntimeError(f"{name}: initializer block does not dominate copyout")
    for text in sorted(expected_store_text):
        if text not in found:
            raise RuntimeError(f"{name}: missing unconditional stack initializer: {text}")
        store_evidence.append({"instruction": text, "address": hex(found[text].address)})
        if CFG.block_of(cfg_order, found[text].address) != initializer_block:
            raise RuntimeError(f"{name}: initializer is not in the dominating block: {text}")

    missing_by_length = {}
    for length in target["length_values"]:
        missing = [byte for byte in range(0, length) if byte not in covered]
        missing_by_length[hex(length)] = [] if not missing else [
            [missing[0], missing[-1] + 1]
        ]
    if any(missing_by_length.values()):
        raise RuntimeError(f"{name}: finite source range is not fully covered")

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout": hex(target["copyout"]),
        "copyout_endpoint": hex(target["copyout_endpoint"]),
        "csel": {
            "address": hex(target["csel"]),
            "instruction": instruction_text(csel),
            "length_values": target["length_values"],
            "length_setup": setup,
        },
        "source": {
            "address": hex(target["source"]),
            "instruction": instruction_text(source),
            "source_offset": 0,
        },
        "direct_store_coverage": [0, max(covered) + 1],
        "store_evidence": store_evidence,
        "initializer_block": hex(initializer_block),
        "copyout_block": hex(call_block),
        "initializer_dominates_copyout": True,
        "missing_by_length": missing_by_length,
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "broader_review_status": "OPEN",
        "candidate_rows": 0,
    }


def render_report(receipt: dict, source_hash: str) -> str:
    lines = [
        "# Copyout finite-csel length recheck",
        "",
        "Host-only, hash-pinned recheck for the paired finite-length `csel` callsites.",
        "",
        "## Boundary",
        "",
        "This receipt proves only scoped stack-source initialization. It does not prove or test a kernel leak, kernel read, kernel write, or an exploit primitive.",
        "",
        f"- Schema: `{receipt['schema_version']}`",
        f"- 24A446 kernel SHA-256: `{G.BUILDS['24A446']['sha256']}`",
        f"- 24B156 kernel SHA-256: `{G.BUILDS['24B156']['sha256']}`",
        f"- Receipt input context hash: `{source_hash}`",
        "",
    ]
    for artifact in receipt["artifacts"]:
        lines.extend(
            [
                f"## {artifact['build']}",
                "",
                f"- Callsite: `{artifact['copyout']}`",
                f"- Length selector: `{artifact['csel']['instruction']}` at `{artifact['csel']['address']}`",
                f"- Possible lengths: `{artifact['csel']['length_values']}`",
                f"- Source setup: `{artifact['source']['instruction']}` at `{artifact['source']['address']}`",
                f"- Direct initializer coverage: `{artifact['direct_store_coverage']}`",
                f"- Missing bytes by length: `{artifact['missing_by_length']}`",
                f"- Scoped verdict: `{artifact['scope_verdict']}`",
                f"- Broader review: `{artifact['broader_review_status']}`",
                "",
            ]
        )
    lines.extend(
        [
            "## Conclusion",
            "",
            "Both possible copy lengths are fully covered by unconditional early stack stores. This closes only the finite stack-initialization question at these two callsites; it adds no kernel R/W conclusion.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=REPO / "results" / "copyout_csel_length_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_csel_length_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    artifacts = [verify_build(name, cfg) for name, cfg in G.BUILDS.items()]
    context = json.dumps(artifacts, sort_keys=True).encode()
    context_hash = hashlib.sha256(context).hexdigest()
    receipt = {
        "schema_version": SCHEMA,
        "coverage_status": "OPEN",
        "claim_boundary": "scoped stack-source initialization only; no kernel leak or kernel R/W conclusion",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report.write_text(render_report(receipt, context_hash), encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
