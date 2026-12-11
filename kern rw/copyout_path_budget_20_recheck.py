#!/usr/bin/env python3
"""[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches and the
           shared ARM64 direct-branch CFG helper.
[OUTPUT]: records the dominating stack initialization and finite length range
          for the two former path-budget/unknown-source copyout rows.
[POS]: host-only evidence for a scoped stack-source negative. It does not
       establish destination validity, a leak, kernel R/W, or an exploit.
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


SCHEMA = "copyout-path-budget-20-recheck-v1"

TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A83_4CBC,
        "copyout_site": 0xFFFF_FFF0_0A83_5004,
        "init": 0xFFFF_FFF0_0A83_4D04,
        "length_load": 0xFFFF_FFF0_0A83_4FCC,
        "length_const": 0xFFFF_FFF0_0A83_4FD0,
        "length_cmp": 0xFFFF_FFF0_0A83_4FD4,
        "length_select": 0xFFFF_FFF0_0A83_4FD8,
        "destination": 0xFFFF_FFF0_0A83_4FE4,
        "source": 0xFFFF_FFF0_0A83_5000,
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A87_8AEC,
        "copyout_site": 0xFFFF_FFF0_0A87_8E34,
        "init": 0xFFFF_FFF0_0A87_8B34,
        "length_load": 0xFFFF_FFF0_0A87_8DFC,
        "length_const": 0xFFFF_FFF0_0A87_8E00,
        "length_cmp": 0xFFFF_FFF0_0A87_8E04,
        "length_select": 0xFFFF_FFF0_0A87_8E08,
        "destination": 0xFFFF_FFF0_0A87_8E14,
        "source": 0xFFFF_FFF0_0A87_8E30,
    },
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
    insns = disassemble(data, regions, target["function_start"], target["copyout_site"])
    by_address = {ins.address: ins for ins in insns}
    selected = {
        "stack_initialization": require_instruction(
            by_address, target["init"], "stp", "q0, q0, [sp]"
        ),
        "length_load": require_instruction(
            by_address, target["length_load"], "ldr", "x8, [x19, #0x18]"
        ),
        "length_constant": require_instruction(
            by_address, target["length_const"], "mov", "w9, #0x20"
        ),
        "length_compare": require_instruction(
            by_address, target["length_cmp"], "cmp", "x8, #0x20"
        ),
        "length_select": require_instruction(
            by_address, target["length_select"], "csel", "x2, x8, x9, lo"
        ),
        "destination": require_instruction(
            by_address, target["destination"], "ldr", "x1, [x19, #0x10]"
        ),
        "source": require_instruction(
            by_address, target["source"], "mov", "x0, sp"
        ),
        "copyout": require_instruction(
            by_address, target["copyout_site"], "bl", f"#{cfg['copyout']:#x}"
        ),
    }
    cfg_result = CFG.cfg_states(insns, target["function_start"], target["copyout_site"])
    indirect = [
        ins_record(ins)
        for ins in insns
        if ins.mnemonic in {"br", "blr", "braa", "blra", "braaz", "blraaz", "blraa"}
    ]
    if cfg_result["control_flow_status"] != "direct-branch-reachable":
        raise RuntimeError(f"{name}: direct CFG did not reach target")
    if indirect:
        raise RuntimeError(f"{name}: unexpected indirect transfer before target")
    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout_endpoint": hex(cfg["copyout"]),
        "copyout_site": hex(target["copyout_site"]),
        "instruction_count": len(insns),
        "direct_cfg": {
            "status": cfg_result["control_flow_status"],
            "active_block_count": len(cfg_result["active_blocks"]),
            "call_state_count": len(cfg_result["call_states"]),
            "indirect_transfers": indirect,
        },
        "selected_instructions": selected,
        "source_range": "[sp, sp+0x20)",
        "length_range": {"min": 1, "max": 0x20},
        "destination_provenance": "x1 = [x19 + 0x10]; not adjudicated here",
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "row_verdict": "OPEN_BROADER_R_W_SCOPE",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Path-budget copyout recheck")
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "artifacts": [audit_build(name) for name in ("24A446", "24B156")],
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
