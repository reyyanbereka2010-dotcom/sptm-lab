#!/usr/bin/env python3
"""[INPUT]: pinned 24A446 and 24B156 decompressed kernelcaches and the
           existing read-only copyout stack-source analyzers in lab/kc/.
[OUTPUT]: emits artifact-validated copyout coverage summaries, optional
          row-level residual diagnostics, and an explicit CLEAN_NEGATIVE or
          OPEN verdict for the covered rule.
[POS]: host-only tooling gate for the kern-rw campaign. It prevents cross-image
       function-start cache reuse and stale copyout endpoint defaults.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
KC_DIR = REPO / "lab" / "kc"
sys.path.insert(0, str(KC_DIR))

import alloc_undersize as A  # noqa: E402
import stack_leak as S  # noqa: E402


BUILDS = {
    "24A446": {
        "path": REPO / "lab" / "kc" / "kernel-24A446.decompressed",
        "sha256": "786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71",
        "copyout": 0xFFFF_FFF0_0A3A_DA3C,
        "expected_sites": 550,
    },
    "24B156": {
        "path": REPO / ".analysis" / "27.2.1_24B156" / "kernel-24B156.decompressed",
        "sha256": "7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4",
        "copyout": 0xFFFF_FFF0_0A3E_E690,
        "expected_sites": 548,
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_artifact(name: str, cfg: dict) -> bytes:
    path = cfg["path"]
    if not path.is_file():
        raise FileNotFoundError(f"{name}: missing kernelcache: {path}")
    data = path.read_bytes()
    actual = sha256_bytes(data)
    if actual != cfg["sha256"]:
        raise ValueError(
            f"{name}: SHA-256 mismatch: expected {cfg['sha256']}, got {actual}"
        )
    if data[:4] != b"\xcf\xfa\xed\xfe":
        raise ValueError(f"{name}: input is not a little-endian Mach-O 64-bit image")
    return data


def scan_build(
    name: str,
    cfg: dict,
    data: bytes,
    include_details: bool = False,
) -> dict:
    # alloc_undersize.py historically keyed this cache only by kext name.
    # Clear it before every artifact so A and B cannot share LC_FUNCTION_STARTS.
    A._STARTS.clear()

    regions = A.kext_regions(data)
    call_index = A.build_index(data, regions)
    target = cfg["copyout"]
    sites = sorted(call_index.get(target, []))
    if len(sites) != cfg["expected_sites"]:
        raise RuntimeError(
            f"{name}: copyout site-count mismatch: expected "
            f"{cfg['expected_sites']}, got {len(sites)}"
        )

    stack_sites = 0
    const_len_sites = 0
    undecided_len = 0
    skipped_sp = 0
    clean_direct = 0
    clean_via_call = 0
    unresolved_func_start = 0
    non_stack_source = 0
    analysis_failed = 0
    candidates = []
    residual_rows = []

    for copyout_va in sites:
        fstart = A.func_start(data, regions, copyout_va)
        if fstart is None:
            unresolved_func_start += 1
            residual_rows.append({
                "status": "unresolved-function-start",
                "row_verdict": "OPEN",
                "reason": "unresolved-function-start",
                "reason_codes": ["unresolved-function-start"],
                "build": name,
                "kernel_sha256": cfg["sha256"],
                "copyout_endpoint": hex(target),
                "copyout": hex(copyout_va),
                "function_start": None,
                "source_offset": None,
                "length": None,
                "length_state": "unknown",
                "sp_moved": None,
                "len_desc": None,
                "notes": [],
            })
            continue
        result = S.analyze_function(data, regions, fstart, copyout_va)
        if not result:
            analysis_failed += 1
            residual_rows.append({
                "status": "analysis-failed",
                "row_verdict": "OPEN",
                "reason": "analysis-failed",
                "reason_codes": ["analysis-failed"],
                "build": name,
                "kernel_sha256": cfg["sha256"],
                "copyout_endpoint": hex(target),
                "copyout": hex(copyout_va),
                "function_start": hex(fstart),
                "source_offset": None,
                "length": None,
                "length_state": "unknown",
                "sp_moved": None,
                "len_desc": None,
                "notes": [],
            })
            continue
        src_off, length, written, call_cover, sp_moved, notes, len_desc = result
        if src_off is None:
            non_stack_source += 1
            continue

        stack_sites += 1
        if length is None:
            length_state = "unknown"
        elif length <= 0 or length > 0x4000:
            length_state = "exact-out-of-range"
        else:
            length_state = "exact-in-range"
        reason_codes = []
        if length_state != "exact-in-range":
            reason_codes.append("undecidable-length")
        if sp_moved is not None:
            reason_codes.append("sp-moved")
        row = {
            "status": None,
            "row_verdict": "OPEN",
            "reason": None,
            "reason_codes": reason_codes,
            "build": name,
            "kernel_sha256": cfg["sha256"],
            "copyout_endpoint": hex(target),
            "copyout": hex(copyout_va),
            "function_start": hex(fstart),
            "source_offset": src_off,
            "length": length,
            "length_state": length_state,
            "sp_moved": hex(sp_moved) if sp_moved is not None else None,
            "len_desc": len_desc,
            "notes": notes,
        }
        if length is None or length <= 0 or length > 0x4000:
            undecided_len += 1
            if length is None:
                length_reason = "unresolved"
            elif length <= 0:
                length_reason = "nonpositive"
            else:
                length_reason = "over-proof-range"
            residual_rows.append({
                **row,
                "status": "undecidable-length",
                "reason": length_reason,
            })
            continue
        const_len_sites += 1
        if sp_moved is not None:
            skipped_sp += 1
            residual_rows.append({
                **row,
                "status": "sp-moved",
                "reason": "second-explicit-stack-adjustment-unproven-coordinate",
            })
            continue

        missing = [byte for byte in range(src_off, src_off + length)
                   if byte not in written]
        if not missing:
            clean_direct += 1
            continue

        uncovered = [
            byte for byte in missing
            if not any(start <= byte for start in call_cover)
        ]
        if not uncovered:
            clean_via_call += 1
            continue

        candidates.append({
            "copyout": hex(copyout_va),
            "func": hex(fstart),
            "src_off": src_off,
            "length": length,
            "missing": [hex(byte) for byte in uncovered],
            "len_desc": len_desc,
        })

    residual_status_counts = {}
    for row in residual_rows:
        status = row["status"]
        residual_status_counts[status] = residual_status_counts.get(status, 0) + 1
    expected_residual_counts = {
        "sp-moved": skipped_sp,
        "undecidable-length": undecided_len,
        "unresolved-function-start": unresolved_func_start,
        "analysis-failed": analysis_failed,
    }
    observed_residual_counts = {
        status: residual_status_counts.get(status, 0)
        for status in expected_residual_counts
    }
    expected_statuses = {
        status for status, count in expected_residual_counts.items() if count
    }
    observed_statuses = set(residual_status_counts)
    if any(row["status"] is None for row in residual_rows):
        raise RuntimeError(f"{name}: residual row has no status")
    if (
        observed_residual_counts != expected_residual_counts
        or observed_statuses != expected_statuses
        or len(residual_rows) != sum(expected_residual_counts.values())
    ):
        raise RuntimeError(
            f"{name}: residual-row accounting mismatch: expected "
            f"{expected_residual_counts}, got {observed_residual_counts}; "
            f"statuses expected {expected_statuses}, got {observed_statuses}; "
            f"rows expected {sum(expected_residual_counts.values())}, got "
            f"{len(residual_rows)}"
        )

    unresolved = (
        undecided_len
        + skipped_sp
        + unresolved_func_start
        + analysis_failed
    )
    if candidates:
        verdict = "OPEN"
    elif unresolved:
        verdict = "OPEN"
    else:
        verdict = "CLEAN_NEGATIVE"

    summary = {
        "build": name,
        "kernel": str(cfg["path"]),
        "sha256": cfg["sha256"],
        "copyout": hex(target),
        "copyout_sites": len(sites),
        "stack_source_sites": stack_sites,
        "constant_length_sites": const_len_sites,
        "undecidable_length_sites": undecided_len,
        "sp_moved_sites": skipped_sp,
        "clean_direct_sites": clean_direct,
        "clean_via_call_sites": clean_via_call,
        "unresolved_function_start_sites": unresolved_func_start,
        "non_stack_source_sites": non_stack_source,
        "analysis_failed_sites": analysis_failed,
        "candidate_sites": candidates,
        "unresolved_coverage": unresolved,
        "verdict": verdict,
    }
    if include_details:
        summary["residual_row_counts"] = observed_residual_counts
        summary["residual_rows"] = residual_rows
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Artifact-keyed, host-only copyout coverage gate"
    )
    parser.add_argument(
        "--json",
        type=Path,
        help="optional output path for the machine-readable summary",
    )
    parser.add_argument(
        "--details",
        action="store_true",
        help="include auditable row-level residual diagnostics",
    )
    args = parser.parse_args()

    summaries = []
    for name, cfg in BUILDS.items():
        data = validate_artifact(name, cfg)
        summaries.append(scan_build(name, cfg, data, include_details=args.details))

    result = {
        "tool": str(Path(__file__).resolve()),
        "mode": "host-only",
        "artifacts": summaries,
        "cross_artifact_cache_reset": True,
        "endpoint_counts_validated": True,
    }
    if args.details:
        result["schema_version"] = "copyout-residual-v1"
        result["detail_level"] = "rows"
    encoded = json.dumps(result, indent=2, sort_keys=True)
    print(encoded)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(encoded + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
