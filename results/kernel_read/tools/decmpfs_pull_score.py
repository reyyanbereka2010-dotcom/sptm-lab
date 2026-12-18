#!/usr/bin/env python3
"""Pull decmpfs_reads artifacts from the device and score leak stability.

Usage:
    python3 lab/decmpfs_pull_score.py --host 192.0.2.50 \
        --vec chunked-produce0-one --runs 1..50 --gports 20

Pulls `decmpfs_reads/<vec>_rN.bin` and `decmpfs_reads/groom_ports_rN.bin`
into results/decmpfs_pull_<date>/, then scores every 8-byte slot:

  * value frequency across runs (per offset)
  * "stable" = same nonzero qword in >= MIN_HITS runs
  * classify each stable qword: kernel-text-ish (0xfffffff0..0xfffffff7),
    kernel-other (0xffffffff8.. and 0xfffffff8..), user (0x0..0x7ff.. / 0x10..),
    or bitmask-noise (alternating 0xf...f nibble runs)

Writes results/decmpfs_stability_<date>.md.
"""
import argparse, base64, os, subprocess, sys, datetime, collections

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REMOTE = os.path.join(BASE, "lab", "spby_remote.py")


def run_remote(host, cmd, timeout=180):
    p = subprocess.run([sys.executable, REMOTE, "--host", host, "run", cmd],
                       capture_output=True, text=True, timeout=timeout)
    out = "\n".join(l for l in (p.stdout or "").splitlines() if not l.startswith("[spby]"))
    return out.strip()


def pull(host, remote_name, dest, timeout=240):
    for attempt in range(3):
        out = run_remote(host, f"readfile {remote_name}", timeout=timeout)
        if out.startswith("readfile:"):
            return False, out
        try:
            data = base64.b64decode(out, validate=False)
        except Exception as e:
            data = b""
        if data:
            with open(dest, "wb") as f:
                f.write(data)
            return True, len(data)
    return False, "empty/undecodable"


def classify(v):
    if v == 0:
        return "zero"
    if (v >> 60) == 0xF:
        hi = v >> 32
        if hi >= 0xFFFFFFF0:
            # all-f nibbles but no low32 variety -> likely mask noise
            low = v & 0xFFFFFFFF
            if low in (0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFF00, 0xFFFFFFBF) or bin(low).count("1") > 20:
                return "mask-noise?"
            return "kernel-high"
    if v >> 56 in (# user-ish
                   0x00, 0x01, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17):
        return "user"
    return "other"


def qwords(data):
    n = len(data) - 7
    for off in range(0, max(n, 0), 8):
        yield off, int.from_bytes(data[off:off + 8], "little")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--vec", default="chunked-produce0-one")
    ap.add_argument("--runs", default="1..50")
    ap.add_argument("--gports", type=int, default=0)
    ap.add_argument("--min-hits", type=int, default=6)
    args = ap.parse_args()

    a, b = args.runs.split("..")
    run_ids = list(range(int(a), int(b) + 1))
    stamp = datetime.datetime.now().strftime("%Y-%m-%d")
    outdir = os.path.join(BASE, "results", f"decmpfs_pull_{stamp}")
    os.makedirs(outdir, exist_ok=True)

    series = {}   # label -> list[(run, data)]
    ok = fail = 0
    for i in run_ids:
        dest = os.path.join(outdir, f"{args.vec}_r{i}.bin")
        good, info = pull(args.host, f"decmpfs_reads/{args.vec}_r{i}.bin", dest)
        if good:
            ok += 1
            series.setdefault(args.vec, []).append((i, open(dest, "rb").read()))
        else:
            fail += 1
    for i in range(1, args.gports + 1):
        dest = os.path.join(outdir, f"groom_ports_r{i}.bin")
        good, info = pull(args.host, f"decmpfs_reads/groom_ports_r{i}.bin", dest)
        if good:
            ok += 1
            series.setdefault("groom_ports", []).append((i, open(dest, "rb").read()))
        else:
            fail += 1
    print(f"pulled ok={ok} fail={fail} -> {outdir}")

    lines = [f"# decmpfs leak stability — {stamp}", ""]
    for label, runs in sorted(series.items()):
        lines.append(f"## {label} ({len(runs)} runs)")
        # per-offset value frequency
        freq = collections.defaultdict(collections.Counter)
        for _, data in runs:
            for off, v in qwords(data):
                freq[off][v] += 1
        stable = []
        for off, c in freq.items():
            v, n = c.most_common(1)[0]
            if v != 0 and n >= args.min_hits:
                stable.append((off, v, n, classify(v)))
        stable.sort(key=lambda t: (-t[2], t[0]))
        lines.append(f"- offsets with a same nonzero qword in >= {args.min_hits} runs: **{len(stable)}**")
        bycls = collections.Counter(t[3] for t in stable)
        lines.append(f"- class mix: {dict(bycls)}")
        for off, v, n, cls in stable[:25]:
            lines.append(f"  - +0x{off:05x} = 0x{v:016x} ×{n} ({cls})")
        # union of kernel-ish values anywhere
        ku = collections.Counter()
        for _, data in runs:
            for off, v in qwords(data):
                if classify(v).startswith("kernel"):
                    ku[v] += 1
        if ku:
            lines.append("- most frequent kernel-ish qwords (any offset):")
            for v, n in ku.most_common(10):
                lines.append(f"  - 0x{v:016x} ×{n} ({classify(v)})")
        lines.append("")

    path = os.path.join(BASE, "results", f"decmpfs_stability_{stamp}.md")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", path)
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
