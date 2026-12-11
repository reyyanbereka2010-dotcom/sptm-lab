#!/usr/bin/env python3
"""[INPUT]: the hash-pinned 24A446 and 24B156 kernelcaches, the mixed-source
           caller coordinates, and exact helper/callback instruction markers.
[OUTPUT]: records the internal helper and authenticated-callback contracts
          that feed the mixed copyout rows.
[POS]: host-only provenance evidence for an OPEN source/length residual. It
       does not establish a leak, kernel R/W, or exploit primitive.
"""

from __future__ import annotations

import argparse
import bisect
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "lab" / "kc"))

import copyout_artifact_gate as G  # noqa: E402
import copyout_mixed_source_recheck as M  # noqa: E402
import copyout_mov_sp_gap as D  # noqa: E402


SCHEMA = "copyout-mixed-contract-recheck-v1"

HELPERS = {
    "24A446": [
        {
            "name": "internal-helper-0xa70dbb8",
            "function_start": 0xFFFF_FFF0_0A70_DBB8,
            "markers": {
                0xFFFF_FFF0_0A70_DBBC: ("str", "xzr, [x1]"),
                0xFFFF_FFF0_0A70_DBC0: ("str", "xzr, [x2]"),
                0xFFFF_FFF0_0A70_DBC4: ("ldr", "x16, [x0, #0x538]"),
                0xFFFF_FFF0_0A70_DC04: ("bl", "#0xfffffff00a7ab1dc"),
                0xFFFF_FFF0_0A70_DC14: ("ldr", "x9, [x8, #0x50]"),
                0xFFFF_FFF0_0A70_DC18: ("str", "x9, [x20]"),
                0xFFFF_FFF0_0A70_DC1C: ("ldr", "x8, [x8, #0x40]"),
                0xFFFF_FFF0_0A70_DC20: ("str", "x8, [x19]"),
            },
            "observed_contract": (
                "returns x0+0x50 as source and x0+0x40 as length-related output"
            ),
            "verdict": "OPEN_HELPER_OBJECT_AND_LENGTH_PROVENANCE",
        },
        {
            "name": "internal-helper-0xa7a62fc",
            "function_start": 0xFFFF_FFF0_0A7A_62FC,
            "markers": {
                0xFFFF_FFF0_0A7A_6328: ("str", "xzr, [x1]"),
                0xFFFF_FFF0_0A7A_632C: ("str", "xzr, [x2]"),
                0xFFFF_FFF0_0A7A_6388: ("ldr", "x19, [x0, #0xc8]"),
                0xFFFF_FFF0_0A7A_63E0: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7A_63EC: ("ldr", "w9, [x19, #4]"),
                0xFFFF_FFF0_0A7A_6400: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7A_6418: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7A_6434: ("str", "x19, [x22]"),
                0xFFFF_FFF0_0A7A_6438: ("ldr", "w8, [x19, #4]"),
                0xFFFF_FFF0_0A7A_6440: ("str", "x8, [x21]"),
            },
            "observed_contract": (
                "returns x19 as source and byte-swapped *(x19+4) as length-related output"
            ),
            "verdict": "OPEN_HELPER_OBJECT_AND_LENGTH_PROVENANCE",
        },
    ],
    "24B156": [
        {
            "name": "internal-helper-0xa7e9dc8",
            "function_start": 0xFFFF_FFF0_0A7E_9DC8,
            "markers": {
                0xFFFF_FFF0_0A7E_9DF4: ("str", "xzr, [x1]"),
                0xFFFF_FFF0_0A7E_9DF8: ("str", "xzr, [x2]"),
                0xFFFF_FFF0_0A7E_9E54: ("ldr", "x19, [x0, #0xc8]"),
                0xFFFF_FFF0_0A7E_9EAC: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7E_9EB8: ("ldr", "w9, [x19, #4]"),
                0xFFFF_FFF0_0A7E_9ECC: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7E_9EE4: ("blraa", "x8, x17"),
                0xFFFF_FFF0_0A7E_9F00: ("str", "x19, [x22]"),
                0xFFFF_FFF0_0A7E_9F04: ("ldr", "w8, [x19, #4]"),
                0xFFFF_FFF0_0A7E_9F0C: ("str", "x8, [x21]"),
            },
            "observed_contract": (
                "returns x19 as source and byte-swapped *(x19+4) as length-related output"
            ),
            "verdict": "OPEN_HELPER_OBJECT_AND_LENGTH_PROVENANCE",
        },
    ],
}

CALLBACK_MARKERS = {
    "24A446": {
        0xFFFF_FFF0_0A74_BF10: ("str", "xzr, [sp, #0x40]"),
        0xFFFF_FFF0_0A74_BF20: ("add", "x1, sp, #0x40"),
        0xFFFF_FFF0_0A74_BF2C: ("blraa", "x8, x17"),
        0xFFFF_FFF0_0A74_BF30: ("cbz", "w0, #0xfffffff00a74b984"),
        0xFFFF_FFF0_0A74_BF34: ("ldr", "x22, [sp, #0x40]"),
        0xFFFF_FFF0_0A74_BF38: ("ldr", "w8, [x22, #4]"),
        0xFFFF_FFF0_0A74_BF3C: ("rev", "w23, w8"),
        0xFFFF_FFF0_0A74_BF40: ("mov", "x0, x22"),
        0xFFFF_FFF0_0A74_BF44: ("mov", "x1, x23"),
    },
    "24B156": {
        0xFFFF_FFF0_0A78_F604: ("str", "xzr, [sp, #0x50]"),
        0xFFFF_FFF0_0A78_F614: ("add", "x1, sp, #0x50"),
        0xFFFF_FFF0_0A78_F620: ("blraa", "x8, x17"),
        0xFFFF_FFF0_0A78_F624: ("cbz", "w0, #0xfffffff00a78fb14"),
        0xFFFF_FFF0_0A78_F628: ("ldr", "x23, [sp, #0x50]"),
        0xFFFF_FFF0_0A78_F62C: ("ldr", "w8, [x23, #4]"),
        0xFFFF_FFF0_0A78_F630: ("rev", "w24, w8"),
        0xFFFF_FFF0_0A78_F634: ("mov", "x0, x23"),
        0xFFFF_FFF0_0A78_F638: ("mov", "x1, x24"),
    },
}


def ins_record(ins) -> dict:
    return {
        "address": hex(ins.address),
        "mnemonic": ins.mnemonic,
        "op_str": ins.op_str,
    }


def function_instructions(data: bytes, regions: list, start: int) -> tuple[list, int]:
    file_offset, kext, _section = D.A.va_of_region(regions, start)
    if file_offset is None or kext is None:
        raise RuntimeError(f"cannot map function {start:#x}")
    starts = D.A.starts_for(data, kext)
    if not starts or start not in starts:
        raise RuntimeError(f"{start:#x} is not an LC_FUNCTION_STARTS boundary")
    index = bisect.bisect_left(starts, start)
    end = starts[index + 1] if index + 1 < len(starts) else start + 0x400
    buf = data[file_offset:file_offset + (end - start)]
    return list(D.S.MD.disasm(buf, start)), end


def require(by_address: dict[int, object], address: int, mnemonic: str,
            op_str: str) -> dict:
    ins = by_address.get(address)
    if ins is None:
        raise RuntimeError(f"missing instruction at {address:#x}")
    if ins.mnemonic != mnemonic or ins.op_str != op_str:
        raise RuntimeError(
            f"unexpected instruction at {address:#x}: {ins.mnemonic} "
            f"{ins.op_str!r}; expected {mnemonic} {op_str!r}"
        )
    return ins_record(ins)


def review_helper(data: bytes, regions: list, spec: dict) -> dict:
    insns, end = function_instructions(data, regions, spec["function_start"])
    by_address = {ins.address: ins for ins in insns}
    markers = {
        hex(address): require(by_address, address, mnemonic, op_str)
        for address, (mnemonic, op_str) in spec["markers"].items()
    }
    return {
        "name": spec["name"],
        "function_start": hex(spec["function_start"]),
        "function_end": hex(end),
        "markers": markers,
        "observed_contract": spec["observed_contract"],
        "source_ownership_proven": False,
        "length_upper_bound_proven": False,
        "verdict": spec["verdict"],
    }


def review_callback(data: bytes, regions: list, name: str) -> dict:
    caller = next(
        item for item in M.CALLERS[name]
        if item["class"] == "authenticated-callback-output-and-field-length"
    )
    insns, end = function_instructions(data, regions, caller["function_start"])
    by_address = {ins.address: ins for ins in insns}
    marker_specs = dict(caller["markers"])
    marker_specs.update(CALLBACK_MARKERS[name])
    markers = {
        hex(address): require(by_address, address, mnemonic, op_str)
        for address, (mnemonic, op_str) in marker_specs.items()
    }
    call = by_address.get(caller["callsite"])
    if call is None or call.mnemonic != "bl":
        raise RuntimeError(f"{name}: mixed caller callsite is missing")
    if call.op_str != f"#{M.TARGETS[name]['function_start']:#x}":
        raise RuntimeError(f"{name}: mixed caller target changed")
    return {
        "caller_function_start": hex(caller["function_start"]),
        "caller_function_end": hex(end),
        "caller_callsite": hex(caller["callsite"]),
        "callback_result_slot": (
            "[sp,#0x40]" if name == "24A446" else "[sp,#0x50]"
        ),
        "length_expression": (
            "byte_swap_32(*(uint32_t *)(callback_object + 4))"
        ),
        "caller_side_null_or_object_bound": False,
        "caller_side_length_bound": False,
        "markers": markers,
        "verdict": "OPEN_CALLBACK_OBJECT_AND_LENGTH_PROVENANCE",
    }


def audit_build(name: str) -> dict:
    cfg = G.BUILDS[name]
    data = G.validate_artifact(name, cfg)
    D.A._STARTS.clear()
    regions = D.A.kext_regions(data)
    helpers = [review_helper(data, regions, spec) for spec in HELPERS[name]]
    callback = review_callback(data, regions, name)
    return {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "helpers": helpers,
        "authenticated_callback": callback,
        "row_verdict": "OPEN",
        "candidate_count": 0,
        "claim_boundary": (
            "The receipt proves only exact internal dataflow markers. It does "
            "not prove object ownership, object lifetime, a length bound, a "
            "kernel disclosure, or arbitrary kernel R/W."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Mixed copyout contract recheck")
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()
    result = {
        "schema_version": SCHEMA,
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "artifacts": [audit_build(name) for name in ("24A446", "24B156")],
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
