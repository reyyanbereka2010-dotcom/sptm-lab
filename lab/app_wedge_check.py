#!/usr/bin/env python3
"""app_wedge_check.py — tell an app-side SSH wedge from a device/kernel crash.

The on-device SPBYHelper app leaks 2 pipe FDs per command (`ShellProcess.spawn`
opens the stdin/stdout pipes, then throws on the sandbox's EPERM
posix_spawn(/bin/sh) without closing them). After ~250-540 commands the process
FD ceiling is hit, its NWListener can no longer accept, and every SSH
connection stalls at "Connection timed out during banner exchange" — while the
device and the app process are both fine.

A plain SSH timeout is therefore ambiguous. This verdicts it:

  * SSH answers                     -> ALIVE
  * SSH dead, device answers
    lockdownd, app visible in syslog-> WEDGED (app FD exhaustion, not a crash)
  * SSH dead, device does not answer
    lockdownd                       -> DOWN (possible panic/reboot)

Exit codes: 0 alive, 3 wedged, 4 down.
"""
import os
import re
import subprocess
import sys

UDID = os.environ.get("SPBY_UDID", "<UDID>")
assert UDID != "<UDID>", "set SPBY_UDID=<device udid> (no UDID baked into this copy)"


def ssh_id():
    try:
        p = subprocess.run(
            ["ssh", "-p", "2224",
             "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
             "-o", "LogLevel=ERROR", "-o", "PreferredAuthentications=password",
             "-o", "PubkeyAuthentication=no", "-o", "ConnectTimeout=8",
             "spby@127.0.0.1", "id"],
            capture_output=True, text=True, timeout=14)
        return p.stdout.strip()
    except Exception:
        return ""


def device_up():
    try:
        p = subprocess.run(["idevicedate", "-u", UDID],
                           capture_output=True, text=True, timeout=12)
        return p.returncode == 0 and bool(p.stdout.strip()), p.stdout.strip()
    except Exception:
        return False, ""


def app_seen():
    try:
        p = subprocess.run(["idevicesyslog", "-u", UDID],
                           capture_output=True, text=True, timeout=8)
        return bool(re.search(r"SPBYHelper2|VTDraw", p.stdout))
    except Exception:
        return False


def main():
    ident = ssh_id()
    if "uid=" in ident:
        print(f"ALIVE — SSH ok: {ident}")
        return 0
    up, when = device_up()
    seen = app_seen()
    print(f"SSH: no banner")
    print(f"device lockdownd: {'up @ ' + when if up else 'NOT ANSWERING'}")
    print(f"app visible in syslog: {seen}")
    if up:
        print("=> WEDGED: device up, app SSH listener dead (FD exhaustion). "
              "Restart the app to clear; a rebuild with the SSHServer.swift "
              "pipe-close fix prevents it.")
        return 3
    print("=> DOWN: device not answering lockdownd — verify for a panic/reboot.")
    return 4


if __name__ == "__main__":
    sys.exit(main())
