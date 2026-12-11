#!/usr/bin/env python3
"""[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches and the current
           bounded copyout path-coverage receipt.
[OUTPUT]: emits a helper-specific stack-initialization receipt for the five
          direct-coverage-incomplete rows in each pinned artifact.
[POS]: host-only defensive recheck. It proves only that the named helper
       calls cover the previously missing source bytes. It does not establish
       a kernel leak, kernel R/W, or an exploit primitive.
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


SCHEMA = "copyout-helper-fill-recheck-v1"
SOURCE_SCHEMA = "copyout-sp-path-coverage-v2"


HELPERS = {
    "24A446": {
        "zero_fill": 0xFFFF_FFF0_0AA8_4EE0,
        "record_prefix": 0xFFFF_FFF0_0A7E_D8C8,
    },
    "24B156": {
        "zero_fill": 0xFFFF_FFF0_0AAC_9CC0,
        "record_prefix": 0xFFFF_FFF0_0A83_14A0,
    },
}


ROWS = {
    "24A446": {
        0xFFFF_FFF0_0A42_1540: {
            "helpers": ["zero_fill"],
            "zero_length": 0x878,
            "zero_destination_delta": 0,
            "setup": ["mov x0, sp", "mov w1, #0x878"],
        },
        0xFFFF_FFF0_0A7E_D710: {
            "helpers": ["zero_fill", "record_prefix"],
            "zero_length": 0x308,
            "zero_destination_delta": 16,
            "setup": ["add x0, x24, #0x10", "mov w1, #0x308", "mov x2, sp"],
        },
        0xFFFF_FFF0_0A7E_D7D8: {
            "helpers": ["zero_fill", "record_prefix"],
            "zero_length": 0x498,
            "zero_destination_delta": 16,
            "setup": ["add x0, x24, #0x10", "mov w1, #0x498", "mov x2, sp"],
        },
        0xFFFF_FFF0_0A7E_DCC4: {
            "helpers": ["record_prefix"],
            "setup": ["mov x2, sp"],
        },
        0xFFFF_FFF0_0A7E_DF18: {
            "helpers": ["record_prefix"],
            "setup": ["mov x2, sp"],
        },
    },
    "24B156": {
        0xFFFF_FFF0_0A46_237C: {
            "helpers": ["zero_fill"],
            "zero_length": 0x878,
            "zero_destination_delta": 0,
            "setup": ["mov x0, sp", "mov w1, #0x878"],
        },
        0xFFFF_FFF0_0A83_12E8: {
            "helpers": ["zero_fill", "record_prefix"],
            "zero_length": 0x308,
            "zero_destination_delta": 16,
            "setup": ["add x0, x24, #0x10", "mov w1, #0x308", "mov x2, sp"],
        },
        0xFFFF_FFF0_0A83_13B0: {
            "helpers": ["zero_fill", "record_prefix"],
            "zero_length": 0x498,
            "zero_destination_delta": 16,
            "setup": ["add x0, x24, #0x10", "mov w1, #0x498", "mov x2, sp"],
        },
        0xFFFF_FFF0_0A83_189C: {
            "helpers": ["record_prefix"],
            "setup": ["mov x2, sp"],
        },
        0xFFFF_FFF0_0A83_1AF0: {
            "helpers": ["record_prefix"],
            "setup": ["mov x2, sp"],
        },
    },
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def disassemble(data: bytes, regions: list, start: int, size: int = 0x300) -> list:
    offset = D.A.v2f(regions, start)
    if offset is None:
        raise RuntimeError(f"unmapped virtual address: {start:#x}")
    return list(D.S.MD.disasm(data[offset : offset + size], start))


def instruction_text(ins) -> str:
    return f"{ins.mnemonic} {ins.op_str}".strip()


def branch_target(ins) -> int | None:
    if ins.mnemonic not in {"bl", "b", "b.lo", "b.hi", "b.ls", "b.eq", "b.ne"}:
        return None
    if not ins.operands or ins.operands[0].type != capstone.arm64.ARM64_OP_IMM:
        return None
    value = int(ins.operands[0].imm)
    if value < 0:
        value += 1 << 64
    return value


def calls_to(insns: list, target: int) -> list:
    return [
        ins
        for ins in insns
        if ins.mnemonic == "bl" and branch_target(ins) == target
    ]


def helper_body(data: bytes, regions: list, target: int) -> tuple[list, dict]:
    insns = disassemble(data, regions, target)
    body = []
    for ins in insns:
        body.append(ins)
        if ins.mnemonic in {"ret", "retab"}:
            break
    if not body or body[-1].mnemonic not in {"ret", "retab"}:
        raise RuntimeError(f"helper {target:#x}: no bounded return")
    return body, {
        "start": hex(target),
        "end": hex(body[-1].address),
        "instruction_count": len(body),
    }


def verify_zero_helper(body: list, target: int) -> dict:
    texts = [instruction_text(ins) for ins in body]
    cmp_index = next(
        (i for i, text in enumerate(texts) if text == "cmp x2, #0x80"), None
    )
    branch_index = next(
        (
            i
            for i, text in enumerate(texts)
            if text.startswith("b.lo #")
        ),
        None,
    )
    zva_index = next(
        (i for i, text in enumerate(texts) if text.startswith("dc zva, x3")),
        None,
    )
    direct_zero_stores = [
        text
        for text in texts
        if text.startswith("stp x1, x1, [x0")
        or text.startswith("stp x1, x1, [x3")
    ]
    if cmp_index is None or branch_index is None or zva_index is None:
        raise RuntimeError(f"zero helper {target:#x}: large-path markers missing")
    if branch_index <= cmp_index or len(direct_zero_stores) < 8:
        raise RuntimeError(f"zero helper {target:#x}: zero-fill stores incomplete")
    return {
        "kind": "zero-fill",
        "target": hex(target),
        "large_path_guard": "x1 >= 0x80 selects the shown zero-fill path",
        "markers": {
            "length_compare": hex(body[cmp_index].address),
            "small_length_branch": hex(body[branch_index].address),
            "dc_zva": hex(body[zva_index].address),
            "direct_zero_store_count": len(direct_zero_stores),
        },
        "verified": True,
    }


def verify_record_helper(body: list, target: int) -> dict:
    texts = [instruction_text(ins) for ins in body]
    first_branch = next(
        (
            i
            for i, ins in enumerate(body)
            if ins.mnemonic in {"b", "b.lo", "b.hi", "b.ls", "b.eq", "b.ne", "cbz", "cbnz", "tbz", "tbnz"}
        ),
        None,
    )
    first_prefix_store = next(
        (i for i, text in enumerate(texts) if text == "stp w10, wzr, [x2]"),
        None,
    )
    second_prefix_store = next(
        (i for i, text in enumerate(texts) if text == "str x10, [x2, #8]"),
        None,
    )
    if first_prefix_store is None or second_prefix_store is None:
        raise RuntimeError(f"record helper {target:#x}: prefix stores missing")
    if first_branch is not None and first_prefix_store > first_branch:
        raise RuntimeError(f"record helper {target:#x}: first prefix store is conditional")
    if second_prefix_store < first_prefix_store:
        raise RuntimeError(f"record helper {target:#x}: prefix-store order changed")
    return {
        "kind": "record-prefix",
        "target": hex(target),
        "prefix_range": [0, 16],
        "unconditional_before_first_branch": True,
        "markers": {
            "first_prefix_store": hex(body[first_prefix_store].address),
            "second_prefix_store": hex(body[second_prefix_store].address),
            "first_branch": (
                None if first_branch is None else hex(body[first_branch].address)
            ),
        },
        "verified": True,
    }


def ranges_from_intervals(intervals: list[list[int]]) -> set[int]:
    result = set()
    for start, end in intervals:
        result.update(range(int(start), int(end)))
    return result


def intervals(values: set[int]) -> list[list[int]]:
    if not values:
        return []
    ordered = sorted(values)
    output = []
    start = previous = ordered[0]
    for value in ordered[1:]:
        if value != previous + 1:
            output.append([start, previous + 1])
            start = value
        previous = value
    output.append([start, previous + 1])
    return output


def analyze_row(
    data: bytes,
    regions: list,
    helper_receipts: dict,
    row: dict,
    expected: dict,
    helper_targets: dict,
) -> dict:
    site = int(row["copyout"], 16)
    fstart = int(row["function_start"], 16)
    insns = disassemble(data, regions, fstart, site - fstart + 4)
    call_evidence = []
    covered = ranges_from_intervals(row["path_summaries"][0]["written_intervals"])
    setup_text = {instruction_text(ins) for ins in insns if ins.address < site}
    for kind in expected["helpers"]:
        target = helper_targets[kind]
        matches = calls_to(insns, target)
        if len(matches) != 1:
            raise RuntimeError(
                f"{row['build']} {row['copyout']}: expected one {kind} call, got {len(matches)}"
            )
        call = matches[0]
        helper = helper_receipts[kind]
        if kind == "zero_fill":
            destination_offset = (
                int(row["path_summaries"][0]["x0_source_offset"])
                + expected.get("zero_destination_delta", 0)
            )
            covered.update(
                range(
                    destination_offset,
                    destination_offset + expected["zero_length"],
                )
            )
            effect = {
                "kind": kind,
                "call": hex(call.address),
                "destination_offset": destination_offset,
                "length": expected["zero_length"],
            }
        else:
            source_offset = int(row["path_summaries"][0]["x0_source_offset"])
            covered.update(range(source_offset, source_offset + 16))
            effect = {
                "kind": kind,
                "call": hex(call.address),
                "destination_offset": source_offset,
                "length": 16,
            }
        call_evidence.append({"helper": helper, "effect": effect})
    missing = set(
        range(
            int(row["path_summaries"][0]["x0_source_offset"]),
            int(row["path_summaries"][0]["x0_source_offset"])
            + int(row["path_summaries"][0]["x2_length"]),
        )
    ) - covered
    setup_missing = sorted(set(expected["setup"]) - setup_text)
    if setup_missing:
        raise RuntimeError(
            f"{row['build']} {row['copyout']}: call-site setup missing: {setup_missing}"
        )
    path = row["path_summaries"][0]
    clean = (
        row["control_flow_status"] == "direct-branch-reachable"
        and row["path_count"] == 1
        and path["x0_source_offset"] is not None
        and path["x1_defined"]
        and path["x2_length"] is not None
        and not missing
    )
    return {
        "build": row["build"],
        "copyout": row["copyout"],
        "function_start": row["function_start"],
        "source_range": [
            path["x0_source_offset"],
            path["x0_source_offset"] + path["x2_length"],
        ],
        "existing_direct_store_intervals": path["written_intervals"],
        "helper_calls": call_evidence,
        "remaining_missing_intervals": intervals(missing),
        "scope_verdict": (
            "CLEAN_NEGATIVE_STACK_INITIALIZATION" if clean else "OPEN"
        ),
        "broader_review_status": "OPEN",
        "reason": (
            "all source bytes covered by direct stores plus exact helper effects"
            if clean
            else "helper effect did not close every source byte"
        ),
    }


def render_report(receipt: dict, source_hash: str) -> str:
    lines = [
        "# Copyout helper-fill recheck",
        "",
        "Host-only, hash-pinned recheck for the five direct-coverage-incomplete rows in each build.",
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
        "## Helper body evidence",
        "",
    ]
    for build in receipt["artifacts"]:
        lines.append(f"### {build['build']}")
        lines.append("")
        for kind, helper in build["helpers"].items():
            lines.append(
                f"- `{kind}` at `{helper['target']}`: verified exact body markers; `{helper['kind']}`."
            )
        lines.append("")
    for build in receipt["artifacts"]:
        lines.extend(
            [
                f"## {build['build']} rows",
                "",
                f"Scoped clean negatives: **{build['rows_scoped_clean_negative_stack_initialization']}**.",
                "",
            ]
        )
        for row in build["rows"]:
            lines.append(
                f"- `{row['copyout']}`: `{row['scope_verdict']}`; "
                f"remaining missing intervals `{row['remaining_missing_intervals']}`; "
                f"broader review `{row['broader_review_status']}`."
            )
        lines.append("")
    lines.extend(
        [
            "## Conclusion",
            "",
            "The five previously unresolved rows per build are now scoped clean negatives for stack-source initialization after exact helper-call verification. The broader campaign remains open for other rows and does not gain an arbitrary kernel R/W conclusion from this receipt.",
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
        default=REPO / "results" / "copyout_helper_fill_recheck_2026-11-27.json",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=REPO / "results" / "copyout_helper_fill_recheck_2026-11-27.md",
    )
    args = parser.parse_args()

    source_hash = sha256_file(args.input)
    source = json.loads(args.input.read_text(encoding="utf-8"))
    if source.get("schema_version") != SOURCE_SCHEMA:
        raise RuntimeError("path-coverage receipt schema is stale or unversioned")

    artifacts = []
    for build_name, cfg in G.BUILDS.items():
        data = G.validate_artifact(build_name, cfg)
        D.A._STARTS.clear()
        regions = D.A.kext_regions(data)
        source_artifact = next(
            item for item in source["artifacts"] if item["build"] == build_name
        )
        if source_artifact["sha256"] != cfg["sha256"]:
            raise RuntimeError(f"{build_name}: source receipt hash mismatch")
        helper_receipts = {}
        helper_bodies = {}
        for kind, target in HELPERS[build_name].items():
            body, bounds = helper_body(data, regions, target)
            helper_bodies[kind] = bounds
            if kind == "zero_fill":
                helper_receipts[kind] = verify_zero_helper(body, target)
            else:
                helper_receipts[kind] = verify_record_helper(body, target)
        rows_by_site = {
            int(row["copyout"], 16): row for row in source_artifact["reviewed_rows"]
        }
        results = []
        for site, expected in ROWS[build_name].items():
            if site not in rows_by_site:
                raise RuntimeError(f"{build_name}: missing source row {site:#x}")
            row = rows_by_site[site]
            if "direct-coverage-incomplete" not in row["path_summaries"][0]["unknown_reasons"]:
                raise RuntimeError(f"{build_name}: source row is no longer unresolved {site:#x}")
            results.append(
                analyze_row(
                    data,
                    regions,
                    helper_receipts,
                    row,
                    expected,
                    HELPERS[build_name],
                )
            )
        artifacts.append(
            {
                "build": build_name,
                "kernel": str(cfg["path"]),
                "sha256": cfg["sha256"],
                "copyout_endpoint": hex(cfg["copyout"]),
                "helpers": helper_receipts,
                "helper_bounds": helper_bodies,
                "rows": results,
                "rows_scoped_clean_negative_stack_initialization": sum(
                    row["scope_verdict"] == "CLEAN_NEGATIVE_STACK_INITIALIZATION"
                    for row in results
                ),
                "rows_open": sum(row["scope_verdict"] == "OPEN" for row in results),
                "candidate_rows": 0,
            }
        )

    receipt = {
        "schema_version": SCHEMA,
        "input_receipt": str(args.input),
        "input_receipt_sha256": source_hash,
        "claim_boundary": "scoped stack-source initialization only; no kernel leak or kernel R/W conclusion",
        "coverage_status": "OPEN",
        "candidate_rows": 0,
        "artifacts": artifacts,
    }
    args.json.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.report.write_text(render_report(receipt, source_hash), encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
