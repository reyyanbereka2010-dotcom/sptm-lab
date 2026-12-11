#!/usr/bin/env python3
"""[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches and the
           shared ARM64 direct-branch CFG helper.
[OUTPUT]: resolves the bounded jump-table dispatch before the two former
          entry-to-call copyout rows and verifies the common stack record.
[POS]: host-only evidence for a scoped stack-source negative. It does not
       establish destination validity, a leak, kernel R/W, or an exploit.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "lab" / "kc"))

import copyout_artifact_gate as G  # noqa: E402
import copyout_mov_sp_gap as D  # noqa: E402
import copyout_sp_cfg_review as CFG  # noqa: E402
import arm64_cfg as ARM64CFG  # noqa: E402


SCHEMA = "copyout-switch-dispatch-recheck-v1"

TARGETS = {
    "24A446": {
        "function_start": 0xFFFF_FFF0_0A75_4E5C,
        "copyout_site": 0xFFFF_FFF0_0A75_51B0,
        "switch_anchor": 0xFFFF_FFF0_0A75_4EF0,
        "switch_branch": 0xFFFF_FFF0_0A75_4EF8,
        "selector_load": 0xFFFF_FFF0_0A75_4ED0,
        "selector_compare": 0xFFFF_FFF0_0A75_4ED4,
        "selector_guard": 0xFFFF_FFF0_0A75_4ED8,
        "selector_guard_target": 0xFFFF_FFF0_0A75_51E0,
        "selector_compare64": 0xFFFF_FFF0_0A75_4EDC,
        "selector_csel": 0xFFFF_FFF0_0A75_4EE0,
        "table_adrp": 0xFFFF_FFF0_0A75_4EE4,
        "table_add": 0xFFFF_FFF0_0A75_4EE8,
        "table_load": 0xFFFF_FFF0_0A75_4EEC,
        "table_add_imm": 0x1E8,
        "table_page": 0xFFFF_FFF0_0A75_5000,
        "table": 0xFFFF_FFF0_0A75_51E8,
        "init_full": 0xFFFF_FFF0_0A75_4E80,
        "init_tail": 0xFFFF_FFF0_0A75_4E84,
        "final_length": 0xFFFF_FFF0_0A75_51AC,
        "final_destination": 0xFFFF_FFF0_0A75_51A4,
        "final_source": 0xFFFF_FFF0_0A75_51A8,
        "final_guard_load": 0xFFFF_FFF0_0A75_5198,
        "final_guard_cmp": 0xFFFF_FFF0_0A75_519C,
        "table_words": [
            0x0C, 0x190, 0xF8, 0x140, 0x88, 0x1B4, 0x20C, 0x16C,
            0x254, 0xD4, 0x230, 0x60, 0xAC, 0x1D8, 0x3C, 0x11C,
        ],
    },
    "24B156": {
        "function_start": 0xFFFF_FFF0_0A79_84AC,
        "copyout_site": 0xFFFF_FFF0_0A79_8800,
        "switch_anchor": 0xFFFF_FFF0_0A79_8540,
        "switch_branch": 0xFFFF_FFF0_0A79_8548,
        "selector_load": 0xFFFF_FFF0_0A79_8520,
        "selector_compare": 0xFFFF_FFF0_0A79_8524,
        "selector_guard": 0xFFFF_FFF0_0A79_8528,
        "selector_guard_target": 0xFFFF_FFF0_0A79_8830,
        "selector_compare64": 0xFFFF_FFF0_0A79_852C,
        "selector_csel": 0xFFFF_FFF0_0A79_8530,
        "table_adrp": 0xFFFF_FFF0_0A79_8534,
        "table_add": 0xFFFF_FFF0_0A79_8538,
        "table_load": 0xFFFF_FFF0_0A79_853C,
        "table_add_imm": 0x838,
        "table_page": 0xFFFF_FFF0_0A79_8000,
        "table": 0xFFFF_FFF0_0A79_8838,
        "init_full": 0xFFFF_FFF0_0A79_84D0,
        "init_tail": 0xFFFF_FFF0_0A79_84D4,
        "final_length": 0xFFFF_FFF0_0A79_87FC,
        "final_destination": 0xFFFF_FFF0_0A79_87F4,
        "final_source": 0xFFFF_FFF0_0A79_87F8,
        "final_guard_load": 0xFFFF_FFF0_0A79_87E8,
        "final_guard_cmp": 0xFFFF_FFF0_0A79_87EC,
        "table_words": [
            0x0C, 0x190, 0xF8, 0x140, 0x88, 0x1B4, 0x20C, 0x16C,
            0x254, 0xD4, 0x230, 0x60, 0xAC, 0x1D8, 0x3C, 0x11C,
        ],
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


def require(by_address: dict[int, object], address: int, mnemonic: str,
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
        "selector_load": require(by_address, target["selector_load"], "ldr", "w16, [sp, #4]"),
        "selector_compare": require(by_address, target["selector_compare"], "cmp", "w16, #0xf"),
        "selector_guard": require(
            by_address,
            target["selector_guard"],
            "b.hi",
            f"#{target['selector_guard_target']:#x}",
        ),
        "selector_compare64": require(by_address, target["selector_compare64"], "cmp", "x16, #0xf"),
        "selector_csel": require(by_address, target["selector_csel"], "csel", "x16, x16, xzr, ls"),
        "table_adrp": require(
            by_address,
            target["table_adrp"],
            "adrp",
            f"x17, #{target['table_page']:#x}",
        ),
        "table_add": require(
            by_address,
            target["table_add"],
            "add",
            f"x17, x17, #{target['table_add_imm']:#x}",
        ),
        "table_load": require(
            by_address,
            target["table_load"],
            "ldrsw",
            "x16, [x17, x16, lsl #2]",
        ),
        "switch_anchor": require(by_address, target["switch_anchor"], "adr", 
                                  f"x17, #{target['switch_anchor']:#x}"),
        "switch_branch": require(by_address, target["switch_branch"], "br", "x16"),
        "initializer_full": require(by_address, target["init_full"], "str", "wzr, [sp, #8]"),
        "initializer_tail": require(by_address, target["init_tail"], "str", "xzr, [sp]"),
        "final_guard_load": require(by_address, target["final_guard_load"], "ldr", "w8, [x19]"),
        "final_guard_compare": require(by_address, target["final_guard_cmp"], "cmp", "w8, #1"),
        "final_destination": require(by_address, target["final_destination"], "ldr", "x1, [x19, #8]"),
        "final_source": require(by_address, target["final_source"], "mov", "x0, sp"),
        "final_length": require(by_address, target["final_length"], "mov", "w2, #0xc"),
        "copyout": require(by_address, target["copyout_site"], "bl", f"#{cfg['copyout']:#x}"),
    }
    require(by_address, target["switch_anchor"] + 4, "add", "x16, x17, x16")
    if target["table_page"] + target["table_add_imm"] != target["table"]:
        raise RuntimeError(f"{name}: table page/add does not reconstruct table address")
    table_offset = D.A.v2f(regions, target["table"])
    if table_offset is None:
        raise RuntimeError(f"{name}: jump-table address is not mapped")
    words = list(struct.unpack_from("<16i", data, table_offset))
    if words != target["table_words"]:
        raise RuntimeError(f"{name}: jump-table words changed")
    table_targets = [target["switch_anchor"] + word for word in words]
    if not all(target["function_start"] <= value < target["copyout_site"]
               for value in table_targets):
        raise RuntimeError(f"{name}: jump-table target escaped function prefix")
    instruction_addresses = {ins.address for ins in insns}
    if any(value not in instruction_addresses for value in table_targets):
        raise RuntimeError(f"{name}: jump-table target is not a decoded instruction boundary")

    order, blocks = ARM64CFG.build(
        insns,
        target["function_start"],
        target["copyout_site"] + 4,
    )
    switch_block = ARM64CFG.block_of(order, target["switch_branch"])
    call_block = ARM64CFG.block_of(order, target["copyout_site"])
    init_full_block = ARM64CFG.block_of(order, target["init_full"])
    init_tail_block = ARM64CFG.block_of(order, target["init_tail"])
    source_block = ARM64CFG.block_of(order, target["final_source"])
    if None in (switch_block, call_block, init_full_block, init_tail_block, source_block):
        raise RuntimeError(f"{name}: augmented CFG block lookup failed")
    if init_full_block != init_tail_block:
        raise RuntimeError(f"{name}: initializers are not in the same basic block")
    if any(ARM64CFG.block_of(order, value) != value for value in table_targets):
        raise RuntimeError(f"{name}: handler target is not a basic-block boundary")
    blocks[switch_block].succ.extend(table_targets)
    dom = ARM64CFG.dominators(order, blocks)
    block_index = {address: index for index, address in enumerate(order)}
    init_dominates_call = ARM64CFG.dominates(
        dom, block_index, init_full_block, call_block
    )
    init_dominates_source = ARM64CFG.dominates(
        dom, block_index, init_full_block, source_block
    )
    if not init_dominates_call or not init_dominates_source:
        raise RuntimeError(f"{name}: stack initializer does not dominate source/call")
    if any(
        not ARM64CFG.dominates(dom, block_index, init_full_block, value)
        for value in table_targets
    ):
        raise RuntimeError(f"{name}: stack initializer does not dominate a handler")

    active_after_init = (
        ARM64CFG.reachable_from(order, blocks, init_full_block)
        & ARM64CFG.reaching(order, blocks, source_block)
    )
    back_edges = [
        (block, successor)
        for block in active_after_init
        for successor in blocks[block].succ
        if successor in active_after_init and successor <= block
    ]
    if back_edges:
        raise RuntimeError(f"{name}: stack-stability scan encountered a back edge")
    stack_changes = []
    for block in active_after_init:
        for ins in blocks[block].insns:
            if ins.address <= target["init_tail"] or ins.address >= target["final_source"]:
                continue
            if CFG.is_stack_change(ins):
                stack_changes.append(ins_record(ins))
    if stack_changes:
        raise RuntimeError(f"{name}: stack changed after initialization: {stack_changes}")

    handler_results = []
    for index, handler in enumerate(table_targets):
        handler_block = ARM64CFG.block_of(order, handler)
        handler_active = (
            ARM64CFG.reachable_from(order, blocks, handler_block)
            & ARM64CFG.reaching(order, blocks, call_block)
        )
        handler_insns = [ins for ins in insns if ins.address >= handler]
        result = CFG.cfg_states(handler_insns, handler, target["copyout_site"])
        if result["control_flow_status"] != "direct-branch-reachable":
            raise RuntimeError(
                f"{name}: switch case {index} did not reach the call under "
                f"the direct-branch model"
            )
        indirect = [
            ins_record(ins)
            for block in handler_active
            for ins in blocks[block].insns
            if ARM64CFG.is_indirect_branch(ins.mnemonic)
        ]
        if indirect:
            raise RuntimeError(f"{name}: case {index} has an unexpected indirect transfer")
        handler_results.append({
            "index": index,
            "target": hex(handler),
            "instruction_boundary": True,
            "control_flow": "direct-branch-reachable",
            "active_block_count": len(result["active_blocks"]),
            "augmented_active_block_count": len(handler_active),
            "initializer_dominates_handler": True,
            "indirect_transfers": [],
        })

    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "function_start": hex(target["function_start"]),
        "copyout_endpoint": hex(cfg["copyout"]),
        "copyout_site": hex(target["copyout_site"]),
        "selected_instructions": selected,
        "jump_table": {
            "address": hex(target["table"]),
            "entry_count": 16,
            "signed_words": [hex(word & 0xFFFFFFFF) for word in words],
            "targets": handler_results,
        },
        "runtime_dispatch": {
            "selector_source": "ldr w16, [sp, #4]",
            "selector_upper_bound": 15,
            "selector_bound_verified": True,
            "table_address_reconstructed": hex(target["table_page"] + target["table_add_imm"]),
            "table_address_verified": True,
            "handler_instruction_boundaries_verified": True,
            "switch_edges_added_to_augmented_cfg": 16,
            "initializer_dominates_source_and_call": True,
            "stack_changes_after_initializer_before_source": [],
            "indirect_transfer_family": "arm64_cfg.is_indirect_branch",
            "indirect_transfers_after_dispatch": [],
        },
        "source_range": "[sp, sp+0xc)",
        "length": 0xC,
        "destination_provenance": "x1 = [x19 + 8]; not adjudicated here",
        "scope_verdict": "CLEAN_NEGATIVE_STACK_INITIALIZATION",
        "row_verdict": "OPEN_BROADER_R_W_SCOPE",
        "candidate_count": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Jump-table copyout recheck")
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "artifacts": [audit_build(name) for name in ("24A446", "24B156")],
        "device_operation": "none",
    }
    encoded = json.dumps(result, indent=2, sort_keys=True)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
