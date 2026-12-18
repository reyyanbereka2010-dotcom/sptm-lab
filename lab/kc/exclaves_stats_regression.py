#!/usr/bin/env python3
"""Host-only regression oracle for the T8140 exclaves_stats allocation fix.

[INPUT]: T8140 A/B/C kernelcache filesets; `va_disasm` for VA-to-instruction
         decoding; `kcimage` for the T8140 identity guard.
[OUTPUT]: PASS/FAIL evidence for the A-build 32-bit allocation shape and the
          B/C high-half count guard plus 64-bit allocation shape.
[POS]: Defensive regression checker for the `exclaves_stats` selector `0x1e`.
       It reads shipped kernelcache bytes only. It does not contact a device,
       invoke a mach trap, or construct an overflow request.

Run from the repository root with the capstone-enabled interpreter:

  ~/pwnenv/bin/python lab/kc/exclaves_stats_regression.py

The default paths are the T8140 24A446, 24B156, and 24C5058a images. Override
them with `--a`, `--b`, and `--c` when reproducing against copied artifacts.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kcimage  # noqa: E402
import va_disasm  # noqa: E402


ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = {
    "A": ROOT / "lab/kc/27.0.1/24A446__iPhone17,5"
    / "kernelcache.release.iPhone17,5",
    "B": ROOT / "lab/kc/27.2.1/24B156__iPhone17,5"
    / "kernelcache.release.iPhone17,5",
    "C": ROOT / "lab/kc/24C5037i/24C5058a__iPhone17,5"
    / "kernelcache.release.iPhone17,5",
}


# Each check is tied to a measured instruction in the named T8140 build.
# Exact branch targets are deliberately not part of the oracle because code
# motion can change them without changing the validation invariant.
CHECKS = {
    "A": (
        ("A allocation uses a 32-bit shifted size",
         0xFFFF_FFF0_0ABA_93CC, "lsl", "w20,w19,#8", None),
        ("A worker derives the 32-bit record span",
         0xFFFF_FFF0_0ABB_A528, "ubfiz", "x26,x2,#8,#0x20", None),
        ("A worker advances by one 0x100-byte record",
         0xFFFF_FFF0_0ABB_A59C, "add", "x25,x25,#0x100", None),
        ("A worker compares the span-bound counter",
         0xFFFF_FFF0_0ABB_A5A4, "cmp", "x26,x25", None),
    ),
    "B": (
        ("B rejects a nonzero count high half",
         0xFFFF_FFF0_0ABE_D658, "lsr", "x8,x19,#0x20", None),
        ("B branches on the high-half result",
         0xFFFF_FFF0_0ABE_D65C, "cbnz", None, "x8,"),
        ("B allocates with a 64-bit shifted size",
         0xFFFF_FFF0_0ABE_D6B4, "lsl", "x21,x23,#8", None),
        ("B worker keeps the 32-bit record span",
         0xFFFF_FFF0_0ABF_ED84, "ubfiz", "x26,x2,#8,#0x20", None),
    ),
    "C": (
        ("C rejects a nonzero count high half",
         0xFFFF_FFF0_0AC4_243C, "lsr", "x8,x8,#0x20", None),
        ("C branches on the high-half result",
         0xFFFF_FFF0_0AC4_2440, "cbnz", None, "x8,"),
        ("C allocates with a 64-bit shifted size",
         0xFFFF_FFF0_0AC4_24A0, "lsl", "x20,x19,#8", None),
    ),
}


def _canonical_operands(op_str: str) -> str:
    """Normalize capstone spacing without hiding operand identity."""
    return op_str.lower().replace(" ", "")


def _load_images(paths: dict[str, Path]) -> dict[str, tuple[Path, list[tuple]]]:
    """Validate T8140 identity and load each image's segment map."""
    loaded = {}
    for build, path in paths.items():
        if not path.is_file():
            raise FileNotFoundError(f"{build}: kernelcache not found: {path}")
        image = kcimage.assert_device(str(path), "t8140")
        segments = va_disasm.segments(str(path))
        print(f"[IMAGE] {build}: {image}")
        loaded[build] = (path, segments)
    return loaded


def _check_instruction(build: str, path: Path, segments: list[tuple],
                       check: tuple) -> None:
    label, va, expected_mnemonic, expected_operands, prefix = check
    instructions = va_disasm.disasm(str(path), va, 1, segments)
    if len(instructions) != 1:
        raise AssertionError(
            f"{build} {label}: no instruction decoded at 0x{va:x}")
    address, mnemonic, operands = instructions[0]
    actual = _canonical_operands(operands)
    if mnemonic != expected_mnemonic:
        raise AssertionError(
            f"{build} {label}: expected {expected_mnemonic}, "
            f"got {mnemonic} at 0x{address:x}")
    if expected_operands is not None and actual != expected_operands:
        raise AssertionError(
            f"{build} {label}: expected {expected_operands}, got {actual} "
            f"at 0x{address:x}")
    if prefix is not None and not actual.startswith(prefix):
        raise AssertionError(
            f"{build} {label}: expected operands starting {prefix}, "
            f"got {actual} at 0x{address:x}")
    print(f"[PASS] {build}: 0x{address:x} {mnemonic} {operands} — {label}")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--a", type=Path, default=DEFAULTS["A"],
                        help="T8140 24A446 kernelcache")
    parser.add_argument("--b", type=Path, default=DEFAULTS["B"],
                        help="T8140 24B156 kernelcache")
    parser.add_argument("--c", type=Path, default=DEFAULTS["C"],
                        help="T8140 24C5058a kernelcache")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    paths = {"A": args.a, "B": args.b, "C": args.c}
    try:
        loaded = _load_images(paths)
        for build, checks in CHECKS.items():
            path, segments = loaded[build]
            for check in checks:
                _check_instruction(build, path, segments, check)
    except (AssertionError, FileNotFoundError, SystemExit) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    print("[PASS] T8140 A/B/C exclaves_stats regression oracle")
    print("[PASS] A records the vulnerable 32-bit allocation/worker shape")
    print("[PASS] B/C record high-half rejection and 64-bit allocation")
    print("[PASS] host-only: no device, mach trap, or overflow request used")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
