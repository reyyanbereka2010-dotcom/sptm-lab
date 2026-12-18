#!/usr/bin/env python3
"""Push the CVE-2026-132412 vectors into SPBYHelper's Documents and merge the
manifest (additive: existing configs are preserved).

Usage: python3 push_vector.py [host]   (default host 127.0.0.1 via iproxy 2224)
"""
import json
import os
import subprocess
import sys

ROOT = "/path/to/sptm-lab"
HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
HERE = os.path.dirname(os.path.abspath(__file__))
VEC = os.path.join(HERE, "vector")


def spby(*args):
    subprocess.run([sys.executable, "-m", "lab.spby_remote", "--host", HOST,
                    *args], cwd=ROOT, check=True)


def main():
    # 1) pull the live manifest so this stays additive
    tmp = "/tmp/manifest_dev.json"
    spby("pull", "decmpfs_vectors/manifest.json", tmp)
    with open(tmp) as f:
        manifest = json.load(f)
    have = {c["name"] for c in manifest["configs"]}

    with open(os.path.join(VEC, "manifest_missed.json")) as f:
        add = json.load(f)["configs"]
    for c in add:
        if c["name"] not in have:
            manifest["configs"].append(c)

    with open("/tmp/manifest_merged.json", "w") as f:
        json.dump(manifest, f, indent=1)

    # 2) push blobs + merged manifest
    for c in add:
        d = os.path.join(VEC, c["name"])
        for fn in ("decmpfs.hex", "rfork.bin", "original.bin"):
            spby("push", os.path.join(d, fn), f"decmpfs_vectors/{c['name']}/{fn}")
    spby("push", "/tmp/manifest_merged.json", "decmpfs_vectors/manifest.json")
    print(f"pushed {len(add)} vectors; manifest now {len(manifest['configs'])} configs")


if __name__ == "__main__":
    main()
