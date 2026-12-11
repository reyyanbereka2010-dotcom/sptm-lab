#!/usr/bin/env python3
"""krw_repeat.py — host driver for the repeatable kernel-R/W harness on MiPhone.

What this does (and does not do):

  status    read the device identity + the helper's build gate
  run       drive `krw repeat N GAP` on the device, pull the captured samples,
            recompute every statistic on the host, and require the device's
            numbers and the host's numbers to agree (parity check)
  read64    issue a read request; a refusal is the expected result while no
            address-select backend exists (exit 3), a success is exit 0
  write64   same contract for writes
  selftest  run the on-device statistics self-test

The harness grades *stability of bounded disclosure*. It never claims an
arbitrary kernel read or write: that requires an address-select backend, which
this build does not have, and the driver exits non-zero rather than pretending.

Pinned inputs live in `kern rw/krw_pin.json`. A device that does not match the
pinned build is refused before any sample is taken.

Examples:
  python3 lab/krw_repeat.py status
  python3 lab/krw_repeat.py run --samples 4 --gap-ms 250
  python3 lab/krw_repeat.py read64 0xfffffff007004000
"""
import argparse
import datetime as dt
import json
import os
import statistics
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from lab import spby_remote as S  # noqa: E402

PIN_PATH = os.path.join(ROOT, "kern rw", "krw_pin.json")
KERNEL_SHAPED_MIN = 0xFFFF000000000000
SENTINEL = 0xFFFFFFFFFFFFFFFF
POINTER_TOPS = (0xFFFFFFF0, 0xFFFFFFE0)   # kernel text/kexts, kernel heap
HIGH_FILL_TOP = 0xFFFFFFFF


def pointer_like(v):
    return (v >> 32) in POINTER_TOPS


def high_fill(v):
    return (v >> 32) == HIGH_FILL_TOP


def pattern_hits(words, run):
    """Count the 8-byte fill word the device sprayed on groom run `run`."""
    fill = 0x40 + (run % 15)
    pat = int.from_bytes(bytes([fill]) * 8, "little")
    return sum(1 for w in words if w == pat)


# ------------------------------------------------------------------ config

def load_pin(path=PIN_PATH):
    with open(path, "r", encoding="utf-8") as f:
        pin = json.load(f)
    for key in ("device", "build", "helper_bundle", "transport", "vector"):
        if key not in pin:
            raise SystemExit(f"pin config {path}: missing key {key!r}")
    return pin


# -------------------------------------------------------------- statistics
# This is the same algorithm the device runs in JBApp/KRWRepeat.swift. The
# parity check is only meaningful if the two implementations are independent
# and produce identical numbers from identical bytes.

def words_from_bytes(data):
    n = len(data) - (len(data) % 8)
    return [int.from_bytes(data[i:i + 8], "little") for i in range(0, n, 8)]


def kernel_pairs(words, kernel_min=KERNEL_SHAPED_MIN):
    return {(i * 8, v) for i, v in enumerate(words) if v >= kernel_min}


def jaccard(a, b):
    if not a and not b:
        return 1.0
    union = len(a | b)
    return 1.0 if union == 0 else len(a & b) / union


def analyze(samples, kernel_min=KERNEL_SHAPED_MIN):
    """samples: list of word lists. Returns the same fields the device prints."""
    if not samples:
        return {"samples": 0, "words_per_sample": 0, "kernel_words": 0,
                "sentinel_words": 0, "pointer_like": 0, "high_fill": 0,
                "unique_kernel_offsets": 0, "stable": [],
                "jaccard_min": 0.0, "jaccard_avg": 0.0}
    by_offset = {}
    kernel_words = 0
    sentinel_words = 0
    pointer_words = 0
    high_fill_words = 0
    for words in samples:
        for i, v in enumerate(words):
            if v >= kernel_min:
                kernel_words += 1
                if v == SENTINEL:
                    sentinel_words += 1
                if pointer_like(v):
                    pointer_words += 1
                if high_fill(v):
                    high_fill_words += 1
                by_offset.setdefault(i * 8, []).append(v)
    stable = []
    for off in sorted(by_offset):
        vals = by_offset[off]
        if len(vals) == len(samples) and all(v == vals[0] for v in vals):
            stable.append({"off": off, "val": vals[0]})
    sets = [kernel_pairs(w, kernel_min) for w in samples]
    sims = [jaccard(sets[i - 1], sets[i]) for i in range(1, len(sets))]
    return {
        "samples": len(samples),
        "words_per_sample": len(samples[0]),
        "kernel_words": kernel_words,
        "sentinel_words": sentinel_words,
        "pointer_like": pointer_words,
        "high_fill": high_fill_words,
        "unique_kernel_offsets": len(by_offset),
        "stable": stable,
        "jaccard_min": min(sims) if sims else 1.0,
        "jaccard_avg": statistics.fmean(sims) if sims else 1.0,
    }


def cross_run_matches(stable_now, stable_prev):
    if not stable_prev:
        return 0
    prev = {(p["off"], p["val"]) for p in stable_prev}
    return sum(1 for p in stable_now if (p["off"], p["val"]) in prev)


def grade(report, pin, previous_record=None):
    """Map a report to a verdict. Promotion to kread is never granted here."""
    gates = pin.get("gates", {})
    need = gates.get("repeatable_requires", {})
    stable_n = len(report.get("stable", []))
    prev = (previous_record or {}).get("stable", [])
    cross = cross_run_matches(report.get("stable", []), prev)
    if stable_n >= int(need.get("stable_count_min", 1)) and \
            cross >= int(need.get("cross_run_matches_min", 1)):
        verdict = "REPEATABLE_BOUNDED_READ"
    elif stable_n == 0:
        verdict = "NO_STABLE_OFFSET"
    else:
        verdict = "UNSTABLE_BOUNDED_READ"
    return verdict, {"stable": stable_n, "cross_run": cross,
                     "kread": "NONE"}


# --------------------------------------------------------------- transport

class Device:
    def __init__(self, pin, host=None, port=None):
        self.pin = pin
        self.host = host or pin["transport"].get("host", "127.0.0.1")
        self.port = port or pin["transport"].get("port", 2224)
        self._saved_port = S.PORT
        S.PORT = self.port

    def run(self, cmd, timeout=180.0):
        rc, out = S.ssh_run(self.host, cmd, timeout=timeout)
        return rc, out

    def pull(self, remote, local):
        return S.pull(self.host, remote, local)


def strip_banner(text):
    return "\n".join(l for l in text.splitlines() if not l.startswith("[spby]"))


def parse_krw_json(text):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("KRW_JSON "):
            return json.loads(line[len("KRW_JSON "):])
    return None


def parse_kv(text, key):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(key):
            return line
    return None


# ----------------------------------------------------------------- commands

def cmd_status(dev):
    rc, out = dev.run("krw status", timeout=90)
    body = strip_banner(out)
    print(body, end="" if body.endswith("\n") else "\n")
    gate = parse_kv(body, "krw gate:")
    ok = gate is not None and "MATCH" in gate and "MISMATCH" not in gate
    if not ok:
        print("status: build gate FAILED — device is not the pinned build", file=sys.stderr)
        return 1
    return 0


def cmd_selftest(dev):
    rc, out = dev.run("krw selftest", timeout=120)
    body = strip_banner(out)
    print(body, end="" if body.endswith("\n") else "\n")
    return 0 if "selftest: PASS" in body else 1


def capture_problem(samples):
    """Return a refusal message when a capture set carries no words.

    An empty read-back is not a negative result: it means the decmpfs vector never
    decompressed, so grading it would report "NO_STABLE_OFFSET" over nothing.
    """
    if sum(len(s) for s in samples) == 0:
        return ("run: every sample is empty (%d file(s), 0 words) — the vector did "
                "not decompress; refusing to grade" % len(samples))
    return None


def cmd_run(dev, args):
    pin = dev.pin
    n, gap, mode = args.samples, args.gap_ms, args.mode
    cmd = f"krw repeat {n} {gap}" + (" groom" if mode == "groom" else "")
    rc, out = dev.run(cmd, timeout=900)
    body = strip_banner(out)
    print(body, end="" if body.endswith("\n") else "\n")
    report = parse_krw_json(body)
    if report is None:
        print("run: device produced no KRW_JSON record — refusing to grade",
              file=sys.stderr)
        return 2
    if report.get("build") != pin["build"]:
        print(f"run: build mismatch device={report.get('build')} "
              f"pinned={pin['build']}", file=sys.stderr)
        return 2

    # Independent host recomputation from the same captured bytes.
    files = report.get("sample_files") or [
        f"chunked-produce0-one_r{i}.bin" for i in range(1, n + 1)]
    if len(files) < 2:
        print(f"run: device captured {len(files)} sample(s) — refusing to grade",
              file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        samples = []
        for idx, name in enumerate(files, 1):
            remote = f"decmpfs_reads/{name}"
            local = os.path.join(tmp, f"r{idx}.bin")
            try:
                dev.pull(remote, local)
            except SystemExit as exc:
                print(f"run: sample {name} pull failed: {exc}", file=sys.stderr)
                return 2
            with open(local, "rb") as f:
                samples.append(words_from_bytes(f.read()))
        host = analyze(samples)

    # An empty capture is not a negative result: it means the vector never
    # decompressed, so there is nothing to measure. Refuse instead of grading.
    problem = capture_problem(samples)
    if problem:
        print(problem, file=sys.stderr)
        return 2

    parity = {
        "samples": (host["samples"], report.get("samples")),
        "kernel_words": (host["kernel_words"], report.get("kernel_words")),
        "sentinel_words": (host["sentinel_words"], report.get("sentinel_words")),
        "pointer_like": (host["pointer_like"], report.get("pointer_like")),
        "high_fill": (host["high_fill"], report.get("high_fill")),
        "unique_kernel_offsets": (host["unique_kernel_offsets"],
                                  report.get("unique_kernel_offsets")),
        "stable_count": (len(host["stable"]), report.get("stable_count")),
    }
    bad = {k: v for k, v in parity.items() if v[0] != v[1]}
    if abs(host["jaccard_min"] - float(report.get("jaccard_min", -1))) > 1e-6:
        bad["jaccard_min"] = (host["jaccard_min"], report.get("jaccard_min"))

    verdict, extra = grade(report, pin, previous_record=args.previous)
    if report.get("mode") == "groom":
        # Groom mode grades controlled content, not cross-run address stability.
        hits = report.get("pattern_hits") or []
        host_hits = sum(pattern_hits(words, i) for i, words in enumerate(samples, 1))
        parity["pattern_hits"] = (host_hits, sum(hits))
        bad = {k: v for k, v in parity.items() if v[0] != v[1]}
        if bad:
            print(f"parity: MISMATCH {bad}")
            return 2
        print(f"parity: OK (groom)")
        print(f"grade: {report.get('verdict')} hits={sum(hits)} total_words="
              f"{sum(len(w) for w in samples)}")
        if args.receipt:
            write_receipt(dev.pin, body, report, host, report.get("verdict"))
        return 0

    print("parity: " + ("OK" if not bad else f"MISMATCH {bad}"))
    verdict, extra = grade(report, pin, previous_record=args.previous)
    print(f"grade: {verdict} stable={extra['stable']} "
          f"cross_run={extra['cross_run']} kread={extra['kread']}")
    if bad:
        return 2
    if verdict == "REPEATABLE_BOUNDED_READ":
        print("note: repeatable bounded disclosure — still not an address-selected read")
    if args.receipt:
        write_receipt(dev.pin, body, report, host, verdict)
    return 0


def write_receipt(pin, body, report, host, verdict):
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M")
    out = os.path.join(ROOT, "results", f"krw_repeat_{stamp}.md")
    rows = "\n".join(
        f"| {k} | {v[0]} | {v[1]} |" for k, v in (
            ("samples", (host["samples"], report.get("samples"))),
            ("kernel_words", (host["kernel_words"], report.get("kernel_words"))),
            ("sentinel_words", (host["sentinel_words"], report.get("sentinel_words"))),
            ("pointer_like", (host["pointer_like"], report.get("pointer_like"))),
            ("high_fill", (host["high_fill"], report.get("high_fill"))),
            ("unique_kernel_offsets", (host["unique_kernel_offsets"],
                                       report.get("unique_kernel_offsets"))),
            ("stable_count", (len(host["stable"]), report.get("stable_count"))),
        ))
    text = f"""# krw repeat receipt — {stamp}

Device: {pin['device']} build `{pin['build']}` (pinned)  
Vector: `{pin['vector']}`  
Verdict: **{verdict}**  
kread backend: NONE · kwrite backend: NONE

## Parity (host recomputation vs device statistics)

| field | host | device |
|---|---|---|
{rows}

## Device output

```text
{body.strip()}
```

## Host recomputation

```json
{json.dumps(host, indent=2)}
```
"""
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"receipt: {out}")


def cmd_read64(dev, addr):
    rc, out = dev.run(f"krw read64 {addr}", timeout=60)
    body = strip_banner(out)
    print(body, end="" if body.endswith("\n") else "\n")
    if "REFUSED" in body and "E_NOSYS" in body:
        return 3
    return 0 if "0x" in body and "REFUSED" not in body else 1


def cmd_write64(dev, addr, value):
    rc, out = dev.run(f"krw write64 {addr} {value}", timeout=60)
    body = strip_banner(out)
    print(body, end="" if body.endswith("\n") else "\n")
    if "REFUSED" in body and "E_NOSYS" in body:
        return 3
    return 0 if "REFUSED" not in body else 1


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pin", default=PIN_PATH)
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status")
    sub.add_parser("selftest")

    p = sub.add_parser("run")
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--gap-ms", type=int, default=250)
    p.add_argument("--mode", choices=["plain", "groom"], default="plain")
    p.add_argument("--receipt", action="store_true")
    p.add_argument("--previous", type=json.loads, default=None,
                   help="previous ledger record as JSON (for cross-run grading)")

    p = sub.add_parser("read64")
    p.add_argument("addr")
    p = sub.add_parser("write64")
    p.add_argument("addr")
    p.add_argument("value")

    args = ap.parse_args()
    pin = load_pin(args.pin)
    dev = Device(pin, host=args.host, port=args.port)

    if args.cmd == "status":
        return cmd_status(dev)
    if args.cmd == "selftest":
        return cmd_selftest(dev)
    if args.cmd == "run":
        return cmd_run(dev, args)
    if args.cmd == "read64":
        return cmd_read64(dev, args.addr)
    if args.cmd == "write64":
        return cmd_write64(dev, args.addr, args.value)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
