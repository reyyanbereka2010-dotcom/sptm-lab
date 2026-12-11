#!/usr/bin/env python3
"""krw_push_vectors.py — rebuild and push the on-device decmpfs vector set.

`krw run` refuses to grade when `Documents/decmpfs_vectors/manifest.json` or any
vector's `original.bin` is missing, and an app reinstall wipes `Documents`. This
helper turns a flat directory of vector folders into the layout the device
expects and pushes it over the helper transport:

    <src>/<name>/decmpfs.hex     xattr blob, hex text
    <src>/<name>/original.bin    what a healthy read-back must return
    <src>/<name>/rfork.bin       optional resource fork

It writes `manifest.json` (name / note / baseline_valid) into <src> and pushes
`manifest.json` plus every vector file. Files whose bytes are empty are skipped:
the bridge tokenizer drops empty arguments, so a zero-byte push never lands.

    python3 lab/krw_push_vectors.py results/decmpfs_vectors --host 127.0.0.1
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    src = args.src if os.path.isabs(args.src) else os.path.join(ROOT, args.src)
    configs, missing = [], []
    for name in sorted(os.listdir(src)):
        d = os.path.join(src, name)
        if not os.path.isdir(d):
            continue
        hexf = os.path.join(d, "decmpfs.hex")
        orig = os.path.join(d, "original.bin")
        if not (os.path.exists(hexf) and os.path.exists(orig)):
            missing.append(name)
            continue
        configs.append({"name": name, "note": "restored by krw_push_vectors.py",
                        "baseline_valid": True})

    manifest = os.path.join(src, "manifest.json")
    with open(manifest, "w") as f:
        json.dump({"configs": configs}, f, indent=1)
    print("manifest: %d configs, %d incomplete (%s)"
          % (len(configs), len(missing), ", ".join(missing[:4])))

    plan = [("manifest.json", "decmpfs_vectors/manifest.json")]
    for c in configs:
        d = os.path.join(src, c["name"])
        for fn in ("decmpfs.hex", "original.bin", "rfork.bin"):
            p = os.path.join(d, fn)
            if os.path.exists(p) and os.path.getsize(p) > 0:
                plan.append((os.path.relpath(p, src),
                             "decmpfs_vectors/%s/%s" % (c["name"], fn)))

    print("files to push: %d" % len(plan))
    if args.dry_run:
        for a, b in plan[:8]:
            print("  %s -> %s" % (a, b))
        return 0

    for a, b in plan:
        r = subprocess.run([sys.executable, os.path.join(HERE, "spby_remote.py"),
                            "push", os.path.join(src, a), b, "--host", args.host],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("push failed for %s: %s" % (a, (r.stdout + r.stderr).strip()[-200:]))
            return 1
    print("pushed %d files" % len(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
