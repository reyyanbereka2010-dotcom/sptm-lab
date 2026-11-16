#!/usr/bin/env python3
"""Unit test for lab/spby_remote.py's host-side pull layer.

No device, no SSH: the transport (`ssh_run`) is monkeypatched, so every check
here exercises the real `parse_stat_size` / `decode_readfile` / `pull` code on
synthetic device replies.  This pins the read half of the §9.1 oracle — the
pull path turns `statfile` + chunked `readfile` base64 into exact bytes — before
any device time is spent.

  python3 lab/test_spby_pull.py
"""
import base64
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import spby_remote as SR                                    # noqa: E402


def test_parse_stat_size_ok():
    assert SR.parse_stat_size("size=0\n") == 0
    assert SR.parse_stat_size("size=9984\n") == 9984
    assert SR.parse_stat_size("noise\nsize=42\ntail\n") == 42


def test_parse_stat_size_raises_on_no_such_file():
    try:
        SR.parse_stat_size("statfile: no such file: foo\n")
    except ValueError as e:
        assert "statfile" in str(e)
    else:
        raise AssertionError("expected ValueError")


def test_parse_stat_size_raises_on_usage_and_garbage():
    for out in ("usage: statfile <name>\n", "", "just text\n"):
        try:
            SR.parse_stat_size(out)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {out!r}")


def test_decode_readfile_roundtrip():
    payload = bytes(range(256)) * 3
    b64 = base64.b64encode(payload).decode()
    assert SR.decode_readfile(b64 + "\n") == payload
    # leading blank lines are skipped, first non-empty line is the data
    assert SR.decode_readfile("\n\n" + b64 + "\n") == payload
    # P7: the built-in interpreter banner (Unicode em-dash included) prefixes
    # every real reply on-device; it is not data
    banner = "[spby] /bin/sh unavailable (posix_spawn EPERM) \u2014 built-in interpreter active"
    assert SR.decode_readfile(banner + "\n" + b64 + "\n") == payload
    assert SR.decode_readfile(banner + "\n\n" + b64 + "\n") == payload


def test_decode_readfile_raises_on_error_lines():
    for out in ("readfile: no such file: foo\n",
                "usage: readfile <name> [offset] [len]\n"):
        try:
            SR.decode_readfile(out)
        except ValueError as e:
            assert "readfile" in str(e) or "usage" in str(e)
        else:
            raise AssertionError(f"expected ValueError for {out!r}")


def test_decode_readfile_rejects_non_base64():
    try:
        SR.decode_readfile("!!! not base64 !!!\n")
    except ValueError as e:
        assert "base64" in str(e)
    else:
        raise AssertionError("expected ValueError")


def _fake_ssh(device_bytes, calls):
    """Return an ssh_run stand-in backed by `device_bytes`; records commands."""
    def run(ip, cmd, timeout=120.0):
        calls.append(cmd)
        parts = cmd.split()
        if parts[0] == "statfile":
            return 0, f"size={len(device_bytes)}\n"
        if parts[0] == "readfile":
            off = int(parts[2])
            n = int(parts[3])
            return 0, base64.b64encode(device_bytes[off:off + n]).decode() + "\n"
        return 1, f"unexpected: {cmd}\n"
    return run


def test_pull_roundtrips_and_chunks():
    # > 2 windows so the chunk loop is exercised (window = 18000 raw bytes)
    payload = os.urandom(SR.WINDOW * 2 + 123)
    calls = []
    orig = SR.ssh_run
    SR.ssh_run = _fake_ssh(payload, calls)
    try:
        with tempfile.TemporaryDirectory() as td:
            dest = os.path.join(td, "sub", "out.bin")
            SR.pull("0.0.0.0", "Documents/artifact.bin", dest)
            assert open(dest, "rb").read() == payload
    finally:
        SR.ssh_run = orig
    # 1 statfile + ceil(entries/window) readfile
    nreads = (len(payload) + SR.WINDOW - 1) // SR.WINDOW
    assert calls[0] == "statfile Documents/artifact.bin", calls
    assert sum(c.startswith("readfile") for c in calls) == nreads, calls
    # each readfile window is at most one base64 line's worth of raw bytes
    for c in calls[1:]:
        assert int(c.split()[3]) <= SR.WINDOW


def test_pull_empty_file():
    calls = []
    orig = SR.ssh_run
    SR.ssh_run = _fake_ssh(b"", calls)
    try:
        with tempfile.TemporaryDirectory() as td:
            dest = os.path.join(td, "empty.bin")
            SR.pull("0.0.0.0", "empty", dest)
            assert open(dest, "rb").read() == b""
    finally:
        SR.ssh_run = orig
    assert not any(c.startswith("readfile") for c in calls), calls


def test_push_roundtrips_and_verifies():
    payload = os.urandom(SR.CHUNK + 999)          # 2 chunks (> 1 CHUNK of b64)
    device = bytearray()
    calls = []

    def run(ip, cmd, timeout=120.0):
        calls.append(cmd)
        parts = cmd.split()
        if parts[0] == "writefile":
            device.clear()
            device.extend(base64.b64decode(parts[2]))
            return 0, f"writefile: {len(device)} bytes -> /Documents/x\n"
        if parts[0] == "appendfile":
            device.extend(base64.b64decode(parts[2]))
            return 0, "appendfile: ok\n"
        if parts[0] == "statfile":
            return 0, f"size={len(device)}\n"
        return 1, f"unexpected: {cmd}\n"

    orig = SR.ssh_run
    SR.ssh_run = run
    try:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.bin")
            open(src, "wb").write(payload)
            SR.push("0.0.0.0", src, "x.bin")      # must not raise
    finally:
        SR.ssh_run = orig
    assert bytes(device) == payload
    # last call is the verification, and it came after every chunk
    assert calls[-1].startswith("statfile"), calls
    assert sum(c.startswith("writefile") for c in calls) == 1
    assert sum(c.startswith("appendfile") for c in calls) >= 1


def test_push_detects_silent_truncation():
    """A device that silently drops the last append's bytes must FAIL the push,
    not print `pushed N bytes` over a truncated file."""
    payload = os.urandom(SR.CHUNK + 999)
    device = bytearray()

    def run(ip, cmd, timeout=120.0):
        parts = cmd.split()
        if parts[0] == "writefile":
            device.clear()
            device.extend(base64.b64decode(parts[2]))
            return 0, "writefile: ok\n"
        if parts[0] == "appendfile":
            device.extend(base64.b64decode(parts[2])[:-10])   # silent short
            return 0, "appendfile: ok\n"
        if parts[0] == "statfile":
            return 0, f"size={len(device)}\n"
        return 1, f"unexpected: {cmd}\n"

    orig = SR.ssh_run
    SR.ssh_run = run
    try:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.bin")
            open(src, "wb").write(payload)
            try:
                SR.push("0.0.0.0", src, "x.bin")
            except SystemExit as e:
                assert "VERIFY FAILED" in str(e), e
            else:
                raise AssertionError("silent truncation accepted")
    finally:
        SR.ssh_run = orig


def test_push_refuses_empty_file_and_bad_remote_rel():
    calls = []

    def run(ip, cmd, timeout=120.0):
        calls.append(cmd)
        return 0, ""

    orig = SR.ssh_run
    SR.ssh_run = run
    try:
        with tempfile.TemporaryDirectory() as td:
            empty = os.path.join(td, "empty.bin")
            open(empty, "wb").close()
            try:
                SR.push("0.0.0.0", empty, "empty.bin")
            except SystemExit as e:
                assert "0-byte" in str(e), e
            else:
                raise AssertionError("0-byte push accepted")
            try:
                SR.push("0.0.0.0", empty, "a b.bin")
            except SystemExit:
                pass                              # 0-byte check fires first; ok
            src = os.path.join(td, "in.bin")
            open(src, "wb").write(b"x")
            try:
                SR.push("0.0.0.0", src, "has space.bin")
            except SystemExit as e:
                assert "one token" in str(e), e
            else:
                raise AssertionError("space-bearing remote path accepted")
    finally:
        SR.ssh_run = orig
    # neither refusal may have reached the transport
    assert calls == [], calls


def test_push_detects_usage_reply():
    """`writefile <name>` with no data yields `usage:` — which contains neither
    'failed' nor 'bad base64'; the failure check must catch it anyway."""
    def run(ip, cmd, timeout=120.0):
        return 0, "usage: writefile <name> <base64>\n"

    orig = SR.ssh_run
    SR.ssh_run = run
    try:
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.bin")
            open(src, "wb").write(b"x")
            try:
                SR.push("0.0.0.0", src, "x.bin")
            except SystemExit as e:
                assert "chunk 0 failed" in str(e), e
            else:
                raise AssertionError("usage reply accepted as success")
    finally:
        SR.ssh_run = orig


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception as e:                          # noqa: BLE001
                fails += 1
                print(f"FAIL {name}: {e!r}")
    print(f"\n{'all tests passed' if not fails else f'{fails} FAILED'}")
    sys.exit(1 if fails else 0)
