#!/usr/bin/env python3
"""Unit test for lab/kc/leak_classify.py — the read-leak oracle tool.

Covers each verdict level on synthetic buffers, single-file mode, the hexdump
parser (spaced and compact), and the machine JSON verdict. Host-only; no device.

  python3 lab/test_leak_classify.py
"""
import json
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "kc", "leak_classify.py")


def q(vals):
    return b"".join(struct.pack("<Q", v) for v in vals)


def run(*args):
    r = subprocess.run([sys.executable, TOOL, *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def verdict(out):
    for line in out.splitlines():
        if "VERDICT:" in line:
            return line.split("VERDICT:", 1)[1].strip()
    return None


def main():
    d = tempfile.mkdtemp(prefix="leakclass.")
    fails = []

    def w(name, data):
        p = os.path.join(d, name)
        with open(p, "wb") as fh:
            fh.write(data)
        return p

    def expect(label, got, want):
        ok = got == want
        print(f"  [{'ok' if ok else 'FAIL'}] {label}: {got}")
        if not ok:
            fails.append(f"{label}: got {got!r} want {want!r}")

    # 1) CLEAN — deterministic, no kernel pointer
    c1 = w("clean_r1.bin", q([0, 1, 2, 0x1000, 0x1_0000_0000]))
    c2 = w("clean_r2.bin", q([0, 1, 2, 0x1000, 0x1_0000_0000]))
    expect("clean", verdict(run(c1, c2)[1]), "CLEAN")

    # 2) STABLE-DISCLOSURE — same kernel pointer at a fixed offset across runs
    s1 = w("stable_r1.bin", q([0xfffffff007004000, 0x1234]))
    s2 = w("stable_r2.bin", q([0xfffffff007004000, 0x1234]))
    expect("stable", verdict(run(s1, s2)[1]), "STABLE-DISCLOSURE")

    # 3) UNSTABLE-DISCLOSURE — kernel pointer present but moves across runs
    u1 = w("unst_r1.bin", q([0xfffffff007004000, 0x1234]))
    u2 = w("unst_r2.bin", q([0, 0x1234]))
    expect("unstable", verdict(run(u1, u2)[1]), "UNSTABLE-DISCLOSURE")

    # 4) UNINITIALISED-NO-POINTER — varies, no kernel pointer
    n1 = w("nop_r1.bin", q([0x1111, 0x2222]))
    n2 = w("nop_r2.bin", q([0x3333, 0x4444]))
    expect("no-pointer", verdict(run(n1, n2)[1]), "UNINITIALISED-NO-POINTER")

    # 5) single-file mode: no fingerprint, must not crash
    rc, out = run(s1)
    expect("single rc", rc, 0)
    expect("single kernel-range found", "kernel-range qwords=1" in out, True)

    # 6) hexdump parser — spaced bytes, LE qword 0xfffffff007004000 at +0
    hx = w("cap.txt",
           b"0x0000: 00 40 00 07 f0 ff ff ff\n0x0008: 34 12 00 00 00 00 00 00\n")
    rc, out = run(hx, "--hexdump")
    expect("hexdump spaced len16", "buffer length: 16 bytes" in out, True)
    expect("hexdump spaced kr", "kernel-range qwords=1" in out, True)

    # 7) hexdump parser — compact run
    hc = w("cap2.txt", b"0010: 0011223344556677\n")
    rc, out = run(hc, "--hexdump")
    expect("hexdump compact len8", "buffer length: 8 bytes" in out, True)

    # 8) offset-less spaced bytes keep the first byte
    ho = w("cap3.txt", b"00 11 22 33\n")
    rc, out = run(ho, "--hexdump")
    expect("hexdump offset-less len4", "buffer length: 4 bytes" in out, True)

    # 9) machine verdict JSON
    jp = os.path.join(d, "v.json")
    run(s1, s2, "--json", jp)
    v = json.load(open(jp))
    expect("json level", v.get("level"), "STABLE-DISCLOSURE")
    expect("json stable offsets", v.get("kernel_range_stable_offsets"), [0])
    expect("json deterministic", v.get("deterministic"), True)

    print()
    if fails:
        print(f"FAILED ({len(fails)}):")
        for f in fails:
            print("  -", f)
        sys.exit(1)
    print("all leak_classify tests passed")


if __name__ == "__main__":
    main()
