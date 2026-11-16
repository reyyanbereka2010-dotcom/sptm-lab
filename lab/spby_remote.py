#!/usr/bin/env python3
"""spby_remote.py — drive SPBYHelper on the MiPhone over Wi-Fi (SSH :2224).

Why: devicectl needs an unlocked screen for launch and is clumsy for logs.
The app ships a real SSH-2 server (any user/password accepted, exec
requests supported), so once the app is alive in memory the whole
experiment loop — run sweep, tail journal, push vectors — works from this
Mac with no cables, no unlocks, no Xcode.

Usage:
  spby_remote.py discover [--timeout T]      find the phone on the LAN
  spby_remote.py wait [--timeout T]          poll until SSH answers
  spby_remote.py run "<remote command>"      exec, stream output
  spby_remote.py decmpfs                     run the on-device sweep
  spby_remote.py log [N]                     tail decmpfs_results.log
  spby_remote.py vectors                     what loadVectors() sees
  spby_remote.py push <local> <remote-rel>   chunked push into Documents
  spby_remote.py pull <remote-rel> [local]   chunked pull from Documents
                                             (readfile/statfile -> bytes)

The last-seen IP is cached in lab/.spby_remote.json; discovery only runs
when the cache misses.
"""
import argparse
import base64
import concurrent.futures as cf
import ipaddress
import json
import os
import socket
import subprocess
import sys
import time

STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".spby_remote.json")
PORT = 2224          # keep in sync with Agent.sshPort in JBApp/Agent.swift
USER = "spby"        # the server accepts any credentials
PASSWORD = "spby"
CHUNK = 24000        # base64 chars per writefile/appendfile (~18 KB raw)


# ---------------------------------------------------------------- transport

def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(ip):
    with open(STATE, "w") as f:
        json.dump({"last_ip": ip, "ts": time.time()}, f)


_ASKPASS = "/tmp/vtladder/askpass.sh"


def _ensure_askpass():
    """Write a tiny askpass helper that echoes the password."""
    os.makedirs(os.path.dirname(_ASKPASS), exist_ok=True)
    if not os.path.exists(_ASKPASS):
        with open(_ASKPASS, "w") as f:
            f.write("#!/bin/sh\necho %s\n" % PASSWORD)
        os.chmod(_ASKPASS, 0o700)


def ssh_run(ip, cmd, timeout=120.0):
    """Exec one command on the device via system ssh (which supports the
    app's chacha20-poly1305 cipher, unlike this paramiko build). Returns
    (rc, combined_output)."""
    _ensure_askpass()
    env = dict(os.environ,
               SSH_ASKPASS=_ASKPASS,
               SSH_ASKPASS_REQUIRE="force",
               DISPLAY=":0")
    ssh_argv = [
        "ssh", "-p", str(PORT),
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", "LogLevel=ERROR",
        "-o", "NumberOfPasswordPrompts=1",
        f"{USER}@{ip}",
        cmd,
    ]
    try:
        proc = subprocess.run(ssh_argv, capture_output=True, text=True,
                              timeout=timeout, env=env,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return 124, "ssh: command timed out"
    return proc.returncode, proc.stdout + proc.stderr


# ---------------------------------------------------------------- discovery

def _port_open(ip, port=PORT, t=0.5):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(t)
    try:
        return s.connect_ex((ip, port)) == 0
    finally:
        s.close()


def local_addresses():
    """(subnets, addresses) for this Mac's own private v4 interfaces.

    `addresses` is every address the host itself owns, from `ifconfig` --
    including loopback.  Discovery must exclude them: a local forwarder
    (`iproxy`) binds `*:PORT`, so a TCP probe of the host's *own* LAN address
    succeeds and the Mac looks like a device.  The loopback /24 is kept out of
    `subnets` for the same reason (every 127.0.0.0/24 host would probe as open),
    but 127.0.0.1 stays in `addresses` so an explicit `--host 127.0.0.1` still
    works while a *cached* 127.0.0.1 is rejected.
    """
    nets, addrs = set(), set()
    try:
        txt = subprocess.run(["ifconfig"], capture_output=True, text=True,
                             timeout=5).stdout
    except Exception:
        return [], set()
    for line in txt.splitlines():
        line = line.strip()
        if not line.startswith("inet "):
            continue
        addr = line.split()[1].split("/")[0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        if ip.is_loopback:
            addrs.add(addr)
        elif ip.is_private:
            addrs.add(addr)
            nets.add(str(ipaddress.ip_network(f"{addr}/24", strict=False)))
    return sorted(nets), addrs


def local_subnets():
    """/24s of this Mac's private v4 addresses, from ifconfig."""
    return local_addresses()[0]


def discovery_candidates(state_ip, nets, own):
    """Discovery candidates: the cached IP plus every host of `nets`, minus the
    host's own addresses (`own`).  Pure so it can be regression-tested."""
    cands = []
    if state_ip and state_ip not in own:
        cands.append(state_ip)
    for net in nets:
        cands += [str(h) for h in ipaddress.ip_network(net).hosts()
                  if str(h) not in own]
    return list(dict.fromkeys(cands))


def discover(timeout=8.0):
    st = load_state()
    nets, own = local_addresses()
    cands = discovery_candidates(st.get("last_ip"), nets, own)
    found = []

    def probe(ip):
        return ip if _port_open(ip) else None

    with cf.ThreadPoolExecutor(max_workers=64) as ex:
        futs = {ex.submit(probe, ip): ip for ip in cands}
        try:
            for fut in cf.as_completed(futs, timeout=timeout):
                r = fut.result()
                if r:
                    found.append(r)
        except cf.TimeoutError:
            # Best-effort LAN scan. A slow or filtered subnet must not raise out
            # of here: callers pipe stderr away (the watcher's LAN fallback,
            # `discover --timeout 5 2>/dev/null`), so an exception would be
            # invisible and the fallback silently skipped -- losing a real
            # unlock window. Keep whatever answered inside the timeout.
            pass
    found.sort(key=lambda x: (x != st.get("last_ip"), x))
    return found


# ---------------------------------------------------------------- push

def push(ip, local, remote_rel):
    """Chunked push into Documents, with an end-to-end size verification.

    The `writefile`/`appendfile` replies do not prove what the device file
    finally contains: a dropped or silently-short `appendfile` leaves a
    truncated file that consumers then parse as a plausible-but-wrong negative
    (a corpus that fails to load looks exactly like "no hits").  So after the
    chunk loop the file is verified with `statfile` against the LOCAL byte
    count, and a mismatch is a hard error, not a warning.

    Failure semantics: chunk 0 (`writefile`) truncates/creates, so a failed
    push is always safe to retry in full — but the device may hold a PARTIAL
    file in the meantime, which is why the failure message says so.
    """
    data = open(local, "rb").read()
    if not data:
        # Device `writefile` requires a base64 argument (JBApp/SSHServer.swift
        # `guard args.count >= 2`), so an empty file cannot be expressed —
        # sending `writefile <name>` alone yields a `usage:` reply that is not
        # a "failed"/"bad base64" match.  Refuse here, with the real reason.
        raise SystemExit(f"push: refusing 0-byte file {local} "
                         f"(device writefile cannot express an empty file)")
    if any(c in remote_rel for c in ' \t"\''):
        # The device-side dispatcher splits the request on whitespace, so the
        # remote path must be exactly one token.
        raise SystemExit(f"push: remote path must be one token "
                         f"(no spaces/quotes): {remote_rel!r}")
    b64 = base64.b64encode(data).decode()
    chunks = [b64[i:i + CHUNK] for i in range(0, len(b64), CHUNK)]
    for i, ch in enumerate(chunks):
        cmd = (f"writefile {remote_rel} {ch}" if i == 0
               else f"appendfile {remote_rel} {ch}")
        rc, out = ssh_run(ip, cmd, timeout=30)
        if rc != 0 or "failed" in out or "bad base64" in out \
                or "usage:" in out:
            raise SystemExit(f"push chunk {i} failed (device may hold a PARTIAL "
                             f"{remote_rel}; a retry overwrites from chunk 0): "
                             f"{out}")
    # verify: what the device holds must equal what was read locally
    rc, out = ssh_run(ip, f"statfile {remote_rel}", timeout=30)
    try:
        dev_size = parse_stat_size(out) if rc == 0 else None
    except ValueError:
        dev_size = None
    if dev_size != len(data):
        raise SystemExit(f"push VERIFY FAILED: statfile {remote_rel} = "
                         f"{dev_size if dev_size is not None else 'unreadable'}"
                         f" B, local {len(data)} B (device may hold a PARTIAL "
                         f"file; re-run push)")
    print(f"pushed {len(data)} bytes -> {remote_rel} "
          f"({len(chunks)} chunk(s), statfile-verified)")
    parent = os.path.dirname(remote_rel)
    if parent and parent != ".":
        rc, out = ssh_run(ip, f"ls -l {parent}")
        print(out, end="")


# ---------------------------------------------------------------- pull

# Raw bytes per `readfile`.  The on-device command returns one base64 line, so
# the line length is ~4/3 the window; 18000 raw -> 24000 base64 chars = CHUNK,
# keeping each readfile reply the same size as a push chunk.
WINDOW = 18000


def parse_stat_size(out):
    """Extract the byte count from `statfile` output (`size=N`).  Raise on the
    `statfile: no such file` line or any output without a size field."""
    for line in (out or "").splitlines():
        line = line.strip()
        if line.startswith("size="):
            try:
                return int(line[5:])
            except ValueError:
                raise ValueError(f"statfile: bad size field: {line!r}")
        if line.startswith("statfile:"):
            raise ValueError(line)
    raise ValueError(f"statfile: no size in output: {out!r}")


def decode_readfile(out_text):
    """Decode one `readfile` reply to bytes.  The device writes a bare base64
    line (no prefix); an error reply starts with `readfile:` or `usage:`.  The
    built-in interpreter prefixes the reply with its banner
    ("[spby] /bin/sh unavailable ...") — skipped, it is not data.  Pure so it
    is regression-tested without a device."""
    line = ""
    for cand in (out_text or "").splitlines():
        cand = cand.strip()
        if not cand or cand.startswith("[spby]"):
            continue
        line = cand
        break
    if line.startswith("readfile:") or line.startswith("usage:"):
        raise ValueError(line)
    try:
        return base64.b64decode(line, validate=True)
    except Exception:
        raise ValueError(f"readfile: not base64: {line[:64]!r}")


def pull(ip, remote_rel, local=None, timeout=60.0):
    """Pull a Documents file to the host: `statfile` for the size, then chunked
    `readfile <name> <off> <len>` (each window ~18 KB raw so its base64 line is
    one CHUNK).  The counterpart of `push`; the read half of the §9.1 oracle."""
    rc, out = ssh_run(ip, f"statfile {remote_rel}", timeout=timeout)
    if rc != 0:
        raise SystemExit(f"statfile {remote_rel} failed: {out}")
    size = parse_stat_size(out)

    data = b""
    if size:
        for off in range(0, size, WINDOW):
            n = min(WINDOW, size - off)
            rc, out = ssh_run(ip, f"readfile {remote_rel} {off} {n}",
                              timeout=timeout)
            if rc != 0:
                raise SystemExit(f"readfile {remote_rel} @{off} failed: {out}")
            data += decode_readfile(out)

    dest = local or os.path.basename(remote_rel)
    parent = os.path.dirname(os.path.abspath(dest))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)

    nchunks = max(1, (size + WINDOW - 1) // WINDOW)
    print(f"pulled {len(data)} bytes <- {remote_rel} -> {dest} "
          f"({nchunks} chunk(s))")
    if len(data) != size:
        print(f"  WARNING: read-back {len(data)}B != statfile {size}B",
              file=sys.stderr)
    return dest


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["discover", "wait", "run", "decmpfs",
                                       "log", "vectors", "push", "pull"])
    ap.add_argument("extra", nargs="*", default=[])
    ap.add_argument("--host", help="device IP (skips discovery/cache)")
    ap.add_argument("--timeout", type=float, default=8.0)
    a = ap.parse_args()

    ip = a.host
    if not ip:
        cached = load_state().get("last_ip")
        # A cached entry equal to one of this Mac's own addresses is poison
        # (see `local_addresses`): a stale cache written before the fix may
        # hold the host's own LAN IP, and probing it would "succeed" against
        # the local iproxy.  Fall through to discovery instead.
        if cached and cached not in local_addresses()[1]:
            ip = cached

    if a.action == "discover":
        found = discover(a.timeout)
        if not found:
            raise SystemExit("no SPBYHelper SSH endpoint found on the LAN")
        for f in found:
            print(f)
        save_state(found[0])
        return

    if a.action == "wait":
        deadline = time.time() + max(a.timeout, 8.0) * 30
        while time.time() < deadline:
            if ip and _port_open(ip, t=1.0):
                print(f"up: {ip}:{PORT}")
                return
            found = discover(6.0)
            if found:
                save_state(found[0])
                print(f"up: {found[0]}:{PORT}")
                return
            time.sleep(2)
        raise SystemExit("device never answered (locked? app dead? wrong LAN?)")

    if not ip:
        found = discover(a.timeout)
        if not found:
            raise SystemExit("no device; run `discover` first")
        ip = found[0]
        save_state(ip)

    if a.action == "run":
        if not a.extra:
            raise SystemExit('usage: spby_remote.py run "<remote command>"')
        run_to = max(a.timeout, 120.0)
        rc, out = ssh_run(ip, " ".join(a.extra), timeout=run_to)
        print(out, end="")
        sys.exit(rc)
    if a.action == "decmpfs":
        rc, out = ssh_run(ip, "decmpfs", timeout=300)
        print(out, end="")
        sys.exit(rc)
    if a.action == "log":
        n = int(a.extra[0]) if a.extra else 40
        rc, out = ssh_run(ip, f"decmpfs log {n}")
        print(out, end="")
        sys.exit(rc)
    if a.action == "vectors":
        rc, out = ssh_run(ip, "decmpfs vectors")
        print(out, end="")
        sys.exit(rc)
    if a.action == "push":
        if len(a.extra) != 2:
            raise SystemExit("usage: spby_remote.py push <local> <remote-rel>")
        push(ip, a.extra[0], a.extra[1])
    if a.action == "pull":
        if not a.extra:
            raise SystemExit("usage: spby_remote.py pull <remote-rel> [local]")
        pull(ip, a.extra[0], a.extra[1] if len(a.extra) > 1 else None)


if __name__ == "__main__":
    main()
