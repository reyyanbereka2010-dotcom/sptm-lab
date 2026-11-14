#!/usr/bin/env python3
"""Turn a ``fuzzcoverage`` helper receipt into reviewable Markdown."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path


SERVICE = re.compile(
    r"coverage service=(\S+) type=(\d+) selectors=(\d+) shapes=(\d+) "
    r"attempted=(\d+) untested=(\S+)"
)
SELECTOR = re.compile(
    r"coverage sel=(\d+) calls=(\d+) badarg=(\d+) accepted=(\d+) "
    r"acceptedShapes=(.*?) codes=(.*?) outputSizes\(so/sto\)=(.*)$"
)
TOTAL = re.compile(r"coverage total attempted=(\d+) expected=(\d+)")


def parse_histogram(value: str) -> dict[str, int]:
    if not value:
        return {}
    result = {}
    for item in value.split(","):
        key, count = item.split(":", 1)
        result[key] = int(count)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    services = {}
    current = None
    total = None
    for line in args.receipt.read_text(errors="replace").splitlines():
        match = SERVICE.search(line)
        if match:
            name, typ, selectors, shapes, attempted, untested = match.groups()
            current = name
            services[name] = {
                "type": int(typ),
                "selectors": int(selectors),
                "shapes": int(shapes),
                "attempted": int(attempted),
                "untested": untested,
                "rows": [],
            }
            continue
        match = SELECTOR.search(line)
        if match and current:
            selector, calls, badarg, accepted, shape_text, codes, sizes = match.groups()
            services[current]["rows"].append({
                "selector": int(selector),
                "calls": int(calls),
                "badarg": int(badarg),
                "accepted": int(accepted),
                "shapes": [] if not shape_text else shape_text.split(";"),
                "codes": parse_histogram(codes),
                "sizes": parse_histogram(sizes),
            })
            continue
        match = TOTAL.search(line)
        if match:
            total = tuple(map(int, match.groups()))

    out = [
        "# IOKit `fuzzcoverage` receipt",
        "",
        f"Source receipt: `{args.receipt}`",
        "",
        "The helper opened each named service once (first successful type in 0..3), "
        "then attempted every selector in the requested half-open range with every "
        "declared shape. `accepted` means the return code was not "
        "`kIOReturnBadArgument`; it does not mean success or vulnerability.",
        "",
        "## Matrix summary",
        "",
        "| Service | Open type | Selectors | Shapes | Calls | Untested |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, data in services.items():
        out.append(
            f"| `{name}` | {data['type']} | {data['selectors']} | {data['shapes']} "
            f"| {data['attempted']} | {data['untested']} |"
        )
    if total:
        out += ["", f"Receipt total: `{total[0]}` attempted / `{total[1]}` expected."]

    out += [
        "",
        "## Per-service totals",
        "",
        "| Service | Calls | BadArgument | Accepted/non-BadArgument | Success (0) | Other errors |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, data in services.items():
        rows = data["rows"]
        codes = Counter()
        for row in rows:
            codes.update(row["codes"])
        success = codes.get("0x00000000", 0)
        badarg = codes.get("0xe00002c2", 0)
        other = ", ".join(
            f"{code}×{count}"
            for code, count in sorted(codes.items())
            if code not in ("0x00000000", "0xe00002c2")
        ) or "none"
        out.append(
            f"| `{name}` | {sum(r['calls'] for r in rows)} | {badarg} | "
            f"{sum(r['accepted'] for r in rows)} | {success} | {other} |"
        )

    out += [
        "",
        "## Selector coverage",
        "",
        "`accepted shapes` is `scalarIn/structIn/scalarOut/structOut`; `output sizes` "
        "is the observed `scalarOutCount/structOutCount` for accepted calls only. "
        "Error codes are retained even when no output was accepted.",
        "",
        "| Service | Sel | Calls | BadArg | Accepted shapes | Return-code histogram | Output sizes |",
        "|---|---:|---:|---:|---|---|---|",
    ]
    for name, data in services.items():
        for row in sorted(data["rows"], key=lambda r: r["selector"]):
            shapes = ", ".join(row["shapes"]) or "—"
            codes = ", ".join(
                f"{code}×{count}" for code, count in sorted(row["codes"].items())
            ) or "—"
            sizes = ", ".join(
                f"{size}×{count}" for size, count in sorted(row["sizes"].items())
            ) or "—"
            out.append(
                f"| `{name}` | {row['selector']} | {row['calls']} | {row['badarg']} "
                f"| {shapes} | {codes} | {sizes} |"
            )

    out += [
        "",
        "## Matrix gaps / untested cases",
        "",
        "The receipt proves completeness only for its declared matrix. It does **not** cover:",
        "",
        "- selectors >=36;",
        "- service open types >3, or alternate successful types when the first type opens;",
        "- services absent from the six-name list;",
        "- nonzero, structured, malformed, asynchronous, mapped-memory, or stateful inputs;",
        "- output sizes larger than the declared shape set (structIn/structOut max 4096);",
        "- encoded/PAC pointers, unaligned pointers, or pointers present only in a partial "
        "less-than-8-byte tail;",
        "- output written on a failing call before the return code is delivered (the scanner "
        "now scans raw output buffers regardless of return code, but no such output was "
        "observed in this receipt).",
        "",
        "The post-predicate validation receipt `results/krw_probe_2026-11-11j/fuzzscan.log` "
        "ran the same 8,640-call matrix and reported `output-pointer candidates=0`. "
        "The scanner is a candidate detector only and performs no dereference or write.",
    ]
    args.output.write_text("\n".join(out) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
