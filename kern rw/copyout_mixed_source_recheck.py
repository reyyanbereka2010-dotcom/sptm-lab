#!/usr/bin/env python3
"""[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches and the
           shared ARM64 direct-branch CFG helpers.
[OUTPUT]: records path-specific source and length provenance for the mixed
          copyout rows at 0xa74c5fc and 0xa78fc4c.
[POS]: host-only evidence for one copyout family. It closes only the
       zero-entry stack path and keeps the caller-supplied alternate path
       OPEN. It does not establish a leak, kernel R/W, or exploit primitive.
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

import copyout_artifact_gate as G  # noqa: E402
import copyout_mov_sp_gap as D  # noqa: E402
import copyout_sp_cfg_review as CFG  # noqa: E402


SCHEMA = "copyout-mixed-source-recheck-v1"

TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A74_C580,
        "copyout_site": 0xFFFF_FFF0_0A74_C5FC,
        "init": 0xFFFF_FFF0_0A74_C5A0,
        "entry_size_check": 0xFFFF_FFF0_0A74_C5A4,
        "source_select": 0xFFFF_FFF0_0A74_C5B4,
        "length_relation": 0xFFFF_FFF0_0A74_C5B8,
        "stack_source": 0xFFFF_FFF0_0A74_C5E8,
        "stack_length": 0xFFFF_FFF0_0A74_C5EC,
        "alternate_length": 0xFFFF_FFF0_0A74_C5F4,
        "destination": 0xFFFF_FFF0_0A74_C5F8,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A78_FBD0,
        "copyout_site": 0xFFFF_FFF0_0A78_FC4C,
        "init": 0xFFFF_FFF0_0A78_FBF0,
        "entry_size_check": 0xFFFF_FFF0_0A78_FBF4,
        "source_select": 0xFFFF_FFF0_0A78_FC04,
        "length_relation": 0xFFFF_FFF0_0A78_FC08,
        "stack_source": 0xFFFF_FFF0_0A78_FC38,
        "stack_length": 0xFFFF_FFF0_0A78_FC3C,
        "alternate_length": 0xFFFF_FFF0_0A78_FC44,
        "destination": 0xFFFF_FFF0_0A78_FC48,
    },
}

CALLERS = {
    "24A446": [
        {
            "callsite": 0xFFFF_FFF0_0A74_BBE4,
            "function_start": 0xFFFF_FFF0_0A74_B788,
            "class": "internal-helper-output",
            "markers": {
                0xFFFF_FFF0_0A74_BB78: ("str", "xzr, [sp, #0x40]"),
                0xFFFF_FFF0_0A74_BB7C: ("str", "xzr, [sp, #0x90]"),
                0xFFFF_FFF0_0A74_BBCC: ("bl", "#0xfffffff00a70dbb8"),
                0xFFFF_FFF0_0A74_BBD4: ("ldr", "x0, [sp, #0x40]"),
                0xFFFF_FFF0_0A74_BBD8: ("ldr", "x1, [sp, #0x90]"),
                0xFFFF_FFF0_0A74_BBDC: ("mov", "x2, x21"),
                0xFFFF_FFF0_0A74_BBE0: ("mov", "x3, x24"),
            },
        },
        {
            "callsite": 0xFFFF_FFF0_0A74_BE64,
            "function_start": 0xFFFF_FFF0_0A74_B788,
            "class": "internal-helper-output",
            "markers": {
                0xFFFF_FFF0_0A74_BDD8: ("str", "xzr, [sp, #0x40]"),
                0xFFFF_FFF0_0A74_BDDC: ("str", "xzr, [sp, #0x90]"),
                0xFFFF_FFF0_0A74_BE44: ("bl", "#0xfffffff00a7a62fc"),
                0xFFFF_FFF0_0A74_BE54: ("ldr", "x1, [sp, #0x90]"),
                0xFFFF_FFF0_0A74_BE58: ("mov", "x0, x8"),
                0xFFFF_FFF0_0A74_BE5C: ("mov", "x2, x21"),
                0xFFFF_FFF0_0A74_BE60: ("mov", "x3, x20"),
            },
        },
        {
            "callsite": 0xFFFF_FFF0_0A74_BF50,
            "function_start": 0xFFFF_FFF0_0A74_B788,
            "class": "authenticated-callback-output-and-field-length",
            "markers": {
                0xFFFF_FFF0_0A74_BF10: ("str", "xzr, [sp, #0x40]"),
                0xFFFF_FFF0_0A74_BF2C: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A74_BF34: ("ldr", "x22, [sp, #0x40]"),
                0xFFFF_FFF0_0A74_BF38: ("ldr", "w8, [x22, #4]"),
                0xFFFF_FFF0_0A74_BF3C: ("rev", "w23, w8"),
                0xFFFF_FFF0_0A74_BF40: ("mov", "x0, x22"),
                0xFFFF_FFF0_0A74_BF44: ("mov", "x1, x23"),
                0xFFFF_FFF0_0A74_BF48: ("mov", "x2, x21"),
                0xFFFF_FFF0_0A74_BF4C: ("mov", "x3, x20"),
            },
        },
    ],
    "24B156": [
        {
            "callsite": 0xFFFF_FFF0_0A78_F58C,
            "function_start": 0xFFFF_FFF0_0A78_ED88,
            "class": "internal-helper-output",
            "markers": {
                0xFFFF_FFF0_0A78_F534: ("str", "xzr, [sp, #0x50]"),
                0xFFFF_FFF0_0A78_F538: ("str", "xzr, [sp, #0xa0]"),
                0xFFFF_FFF0_0A78_F568: ("bl", "#0xfffffff00a7e9dc8"),
                0xFFFF_FFF0_0A78_F574: ("ldr", "x8, [sp, #0x50]"),
                0xFFFF_FFF0_0A78_F57C: ("ldr", "x1, [sp, #0xa0]"),
                0xFFFF_FFF0_0A78_F580: ("mov", "x0, x8"),
                0xFFFF_FFF0_0A78_F584: ("mov", "x2, x22"),
                0xFFFF_FFF0_0A78_F588: ("ldr", "x3, [sp, #8]"),
            },
        },
        {
            "callsite": 0xFFFF_FFF0_0A78_F644,
            "function_start": 0xFFFF_FFF0_0A78_ED88,
            "class": "authenticated-callback-output-and-field-length",
            "markers": {
                0xFFFF_FFF0_0A78_F604: ("str", "xzr, [sp, #0x50]"),
                0xFFFF_FFF0_0A78_F620: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A78_F628: ("ldr", "x23, [sp, #0x50]"),
                0xFFFF_FFF0_0A78_F62C: ("ldr", "w8, [x23, #4]"),
                0xFFFF_FFF0_0A78_F630: ("rev", "w24, w8"),
                0xFFFF_FFF0_0A78_F634: ("mov", "x0, x23"),
                0xFFFF_FFF0_0A78_F638: ("mov", "x1, x24"),
                0xFFFF_FFF0_0A78_F63C: ("mov", "x2, x22"),
                0xFFFF_FFF0_0A78_F640: ("ldr", "x3, [sp, #8]"),
            },
        },
        {
            "callsite": 0xFFFF_FFF0_0A78_F8C0,
            "function_start": 0xFFFF_FFF0_0A78_ED88,
            "class": "zero-entry-stack-path",
            "markers": {
                0xFFFF_FFF0_0A78_F8B0: ("mov", "x0, #0"),
                0xFFFF_FFF0_0A78_F8B4: ("mov", "x1, #0"),
                0xFFFF_FFF0_0A78_F8B8: ("mov", "x2, x22"),
                0xFFFF_FFF0_0A78_F8BC: ("ldr", "x3, [sp, #8]"),
            },
        },
    ],
}


def ins_record(ins) -> dict:
    return {
        "address": hex(ins.address),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def disassemble(data: bytes, regions: list, start: int, end: int) -> list:
    file_offset = D.A.v2f(regions, start)
    if file_offset is None:
        raise RuntimeError(f"cannot map function start {start:#x}")
    buf = data[file_offset : file_offset + (end - start) + 4]
    return list(D.S.MD.disasm(buf, start))


def require_instruction(by_address: dict[int, object], address: int, mnemonic: str,
                        op_str: str) -> dict:
    ins = by_address.get(address)
    if ins is None:
        raise RuntimeError(f"missing instruction at {address:#x}")
    if ins.mnemonic != mnemonic or ins.op_str != op_str:
        raise RuntimeError(
            f"unexpected instruction at {address:#x}: "
            f"{ins.mnemonic} {ins.op_str!r}; expected {mnemonic} {op_str!r}"
        )
    return ins_record(ins)


def audit_build(name: str) -> dict:
    cfg = G.BUILDS[name]
    target = TARGETS[name]
    data = G.validate_artifact(name, cfg)
    D.A._STARTS.clear()
    regions = D.A.kext_regions(data)

    insns = disassemble(
        data,
        regions,
        target["function_start"],
        target["copyout_site"],
    )
    by_address = {ins.address: ins for ins in insns}
    selected = {
        "stack_initialization": require_instruction(
            by_address, target["init"], "str", "xzr, [sp]"
        ),
        "entry_size_check": require_instruction(
            by_address, target["entry_size_check"], "cmp", "x2, #8"
        ),
        "source_select": require_instruction(
            by_address, target["source_select"], "cbz", 
            f"x0, #{target['stack_source']:#x}"
        ),
        "length_relation": require_instruction(
            by_address, target["length_relation"], "cmp", "x2, x1"
        ),
        "stack_source": require_instruction(
            by_address, target["stack_source"], "mov", "x0, sp"
        ),
        "stack_length": require_instruction(
            by_address, target["stack_length"], "mov", "w2, #8"
        ),
        "alternate_length": require_instruction(
            by_address, target["alternate_length"], "mov", "x2, x1"
        ),
        "destination": require_instruction(
            by_address, target["destination"], "mov", "x1, x3"
        ),
        "copyout": require_instruction(
            by_address,
            target["copyout_site"],
            "bl",
            f"#{cfg['copyout']:#x}",
        ),
    }

    cfg_result = CFG.cfg_states(insns, target["function_start"], target["copyout_site"])
    if cfg_result["control_flow_status"] != "direct-branch-reachable":
        raise RuntimeError(
            f"{name}: direct CFG did not reach requested callsite: "
            f"{cfg_result['control_flow_status']}"
        )
    if len(cfg_result["call_states"]) != 2:
        raise RuntimeError(
            f"{name}: expected two call states, got "
            f"{len(cfg_result['call_states'])}"
        )

    caller_records = []
    for caller in CALLERS[name]:
        caller_insns = disassemble(
            data,
            regions,
            caller["function_start"],
            caller["callsite"],
        )
        by_caller_address = {ins.address: ins for ins in caller_insns}
        marker_records = {}
        for address, (mnemonic, op_str) in caller["markers"].items():
            marker_records[hex(address)] = require_instruction(
                by_caller_address, address, mnemonic, op_str
            )
        call_ins = by_caller_address.get(caller["callsite"])
        if call_ins is None or call_ins.mnemonic != "bl":
            raise RuntimeError(f"{name}: caller callsite missing at {caller['callsite']:#x}")
        if call_ins.op_str != f"#{target['function_start']:#x}":
            raise RuntimeError(
                f"{name}: caller at {caller['callsite']:#x} does not target "
                f"{target['function_start']:#x}"
            )
        caller_records.append({
            "callsite": hex(caller["callsite"]),
            "function_start": hex(caller["function_start"]),
            "class": caller["class"],
            "markers": marker_records,
        })

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout_endpoint": hex(cfg["copyout"]),
        "copyout_site": hex(target["copyout_site"]),
        "control_flow": {
            "model": "direct-branch-only",
            "status": cfg_result["control_flow_status"],
            "active_block_count": len(cfg_result["active_blocks"]),
            "call_state_count": len(cfg_result["call_states"]),
            "summary": CFG.summarize_states(cfg_result["call_states"]),
        },
        "selected_instructions": selected,
        "paths": [
            {
                "name": "zero-entry-stack-path",
                "conditions": ["E2 >= 8", "E0 == 0"],
                "x0_at_copyout": "sp",
                "x1_at_copyout": "E3",
                "x2_at_copyout": 8,
                "source_range": "[sp, sp+8)",
                "source_initialization": "str xzr, [sp]",
                "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
            },
            {
                "name": "nonzero-entry-alternate-path",
                "conditions": ["E2 >= 8", "E0 != 0", "E2 >= E1"],
                "x0_at_copyout": "E0",
                "x1_at_copyout": "E3",
                "x2_at_copyout": "E1",
                "source_range": "caller-selected by entry provenance",
                "source_initialization": "not established by this function",
                "scope_verdict": "OPEN_SOURCE_AND_LENGTH_PROVENANCE",
            },
        ],
        "direct_callers": caller_records,
        "row_verdict": "OPEN",
        "claim_boundary": (
            "The stack subpath is covered only for local initialization. "
            "The alternate path has caller-supplied source and length with "
            "no function-local kernel-ownership or upper-bound proof."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Mixed copyout source recheck")
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    artifacts = [audit_build(name) for name in ("24A446", "24B156")]
    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "artifacts": artifacts,
        "row_verdict": "OPEN",
        "candidates": 0,
        "device_operation": "none",
    }
    encoded = json.dumps(result, indent=2, sort_keys=True)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
