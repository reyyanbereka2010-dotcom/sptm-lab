#!/usr/bin/env python3
"""Map BL callers of ipc_port request-table free-path (24A446).

Target: 0xfffffff00a215050 — Site-2 discarded-bounds stores [O].
"""
from __future__ import annotations

import bisect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import funcstarts  # noqa: E402
from bl_callers import load as bl_load  # noqa: E402

KERNEL = Path(__file__).resolve().parent / "kernel-24A446.decompressed"
SITE2 = 0xFFFF_FFF0_0A21_5050


def main() -> int:
    data = KERNEL.read_bytes()
    _nm, _base, starts = funcstarts.decode(data, "com.apple.kernel")
    starts = sorted(starts)
    idx = bl_load()
    callers = idx[SITE2]
    print(f"target {SITE2:#x}  callers={len(callers)}")
    print(f"kernel functions with LC_FUNCTION_STARTS: {len(starts)}\n")
    for cva in callers:
        i = bisect.bisect_right(starts, cva) - 1
        fn = starts[i] if i >= 0 else 0
        nxt = starts[i + 1] if 0 <= i + 1 < len(starts) else 0
        off = cva - fn
        print(f"  bl @{cva:#x}  in fn {fn:#x}  +{off:#x}  fn_end~{nxt:#x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
