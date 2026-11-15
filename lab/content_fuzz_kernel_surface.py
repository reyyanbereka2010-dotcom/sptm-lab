#!/usr/bin/env python3
"""content_fuzz_kernel_surface.py — randomized content-fuzz driver for the
app-openable IOKit method surface, driven through the on-device command
interpreter (lab/spby_remote.py), not through a rebuild.

Why this exists.  Every prior dynamic pass (selsweep / fuzzsvc / iospin) fires
the *exact declared shape* with a handful of fixed, mostly-zero content
patterns.  This driver keeps the declared shape (the IOExternalMethod dispatcher
rejects any other size with kIOReturnBadArgument before the handler runs) but
randomizes the *content* of the scalar and structure inputs, across many
iterations, and watches for

  * a return code that changes off the zeroed-content baseline (the handler
    reading a field it only reads on some paths), and
  * a device that stops answering (panic/reboot) between iterations.

It is not a claims engine.  A clean run means "no crash and no code drift on
this surface for this campaign", nothing more.

Targets are selected from results/kctriage_all_24A446.json (the 2022-style
dispatch tables) restricted to the app-openable, non-excluded kexts.
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import time

UDID = os.environ.get("SPBY_UDID", "<UDID>")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNNER = os.path.join(HERE, "spby_remote.py")

VAR = 0xFFFFFFFF

# (svc, sel, si, st, so, sto, async)  — only sel/size-bearing entries.
# Sourced from the on-device census + kctriage tables; verified openable.
JPEG = "AppleJPEGDriver"
IMF = "IOMobileFramebuffer"
CLCD = "AppleCLCD2"

SYNC_TARGETS = [
    # AppleJPEGDriver — structured encode/decode structs
    (JPEG, 1, 0, 88, 0, 88),
    (JPEG, 3, 0, 88, 0, 88),
    (JPEG, 4, 0, 4096, 0, 4096),
    (JPEG, 5, 0, 4096, 0, 4096),
    (JPEG, 8, 0, 4, 0, 0),
    # IOMobileFramebuffer (opens via AppleCLCD2 too) — struct-bearing
    (IMF, 3, 1, 136, 0, 0),
    (IMF, 4, 0, 4, 0, 0),
    (IMF, 5, 0, 1760, 0, 0),
    (IMF, 7, 1, 20, 0, 0),
    (IMF, 9, 1, 20, 0, 0),
    (IMF, 17, 0, 3084, 0, 0),
    (IMF, 24, 0, 0, 0, 16),
    (IMF, 27, 0, 0, 0, 3084),
    (IMF, 42, 0, 0, 0, 20),
    (IMF, 43, 0, 4, 0, 0),
    (IMF, 44, 0, 16, 0, 0),
    (IMF, 54, 1, 0, 0, 72),
    (IMF, 55, 0, 72, 0, 0),
    (IMF, 56, 0, 156, 0, 0),
    (CLCD, 3, 1, 136, 0, 0),
    (CLCD, 17, 0, 3084, 0, 0),
]

# async-declared, arbitrary full-struct content via `aneprog set=`
ASYNC_TARGETS = [
    (JPEG, 6, 0, 0xDA0, 0, 0xDA0),
    (JPEG, 7, 0, 0xDA0, 0, 0xDA0),
]

HEXW = [1, 2, 4, 8]


NN = 0  # count of SSH execs issued this run (each leaks 2 FDs on the
        # currently-installed binary; see classify_timeout()).


def device_answers_lockdown(timeout=12.0):
    """ldid/lockdownd reachability — true iff the device is up at all. Used to
    tell an app-side hang from a kernel panic/reboot."""
    try:
        p = subprocess.run(
            ["idevicedate", "-u", UDID],
            capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0 and bool(p.stdout.strip())
    except Exception:
        return False


def classify_timeout():
    """An SSH banner timeout is NOT a crash by itself. On this app every command
    leaks 2 pipe FDs (`ShellProcess.spawn` throws on the EPERM posix_spawn after
    opening the pipes), so after ~250-540 commands the NWListener can no longer
    accept and every connection stalls at banner exchange while the device and
    the app process stay alive. Disambiguate: the device answering lockdownd
    while SSH is dead == app wedge, not panic."""
    if device_answers_lockdown():
        return "WEDGE_FD_EXHAUSTION (device up, app SSH dead)"
    return "DEVICE_DOWN (possible panic/reboot — verify)"


def run(cmd, timeout=6.0):
    """One on-device command.  Returns (ok, text).  ok=False means SSH did not
    answer; call classify_timeout() to decide whether that is a wedge or a
    crash."""
    global NN
    NN += 1
    try:
        p = subprocess.run(
            [sys.executable, RUNNER, "--host", "127.0.0.1", "run", cmd],
            capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "TIMEOUT"
    return True, p.stdout + p.stderr


CODE_RE = re.compile(r"->\s*0x([0-9a-fA-F]{8})")
SYNC_RE = re.compile(r"SYNC\s+sel\s+\d+\s*->\s*0x([0-9a-fA-F]{8})")


def baseline():
    """Zeroed-content code for every target, so drift is measured against it."""
    base = {}
    for (svc, sel, si, st, so, sto) in SYNC_TARGETS:
        cmd = f"ioscall {sel} svc={svc} si={si} st={st} so={so} sto={sto}"
        ok, out = run(cmd)
        m = SYNC_RE.search(out)
        base[("sync", svc, sel, st, sto)] = (m.group(1).lower() if m else "?")
    for (svc, sel, si, st, so, sto) in ASYNC_TARGETS:
        cmd = (f"aneprog svc={svc} sel={sel} type=0 st={st:x} si={si} "
               f"so={so} sos={sto:x} wait=15")
        ok, out = run(cmd)
        m = CODE_RE.search(out)
        base[("async", svc, sel, st, sto)] = (m.group(1).lower() if m else "?")
    return base


def rand_word():
    return random.choice([
        0, 1, 2, 3, 7, 8, 0xF, 0x10, 0x7F, 0x80, 0xFF, 0x100, 0xFFFF,
        0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF,
        random.getrandbits(64), random.getrandbits(32), random.getrandbits(16),
        0xFFFFFFF007004000,
    ])


def fuzz_sync(svc, sel, si, st, so, sto, base_code, iters):
    hits = []
    for _ in range(iters):
        parts = [f"ioscall", str(sel), f"svc={svc}", f"st={st}", f"sto={sto}"]
        if si:
            parts.append(f"si={si}")
            for i in range(min(si, 8)):
                parts.append(f"s{i}={rand_word():x}")
        parts.append(f"w0={rand_word():x}")
        if st >= 16:
            parts.append(f"w1={rand_word():x}")
        if st >= 24:
            parts.append(f"w2={rand_word():x}")
        ok, out = run(" ".join(parts))
        if not ok:
            return ("CRASH", None, out)
        m = SYNC_RE.search(out)
        code = m.group(1).lower() if m else "?"
        if code != base_code:
            hits.append((code, " ".join(parts)))
    return ("OK", hits, None)


def fuzz_async(svc, sel, si, st, so, sto, base_code, iters):
    hits = []
    for _ in range(iters):
        sets = []
        # random offsets across the whole struct, widths 1/2/4/8
        for _ in range(random.randint(1, 12)):
            off = random.randrange(0, st - 8)
            w = random.choice(HEXW)
            sets.append(f"{off:x}:{rand_word() & ((1 << (8 * w)) - 1):x}:{w}")
        cmd = (f"aneprog svc={svc} sel={sel} type=0 st={st:x} si={si} "
               f"so={so} sos={sto:x} wait=10 set={','.join(sets)}")
        ok, out = run(cmd)
        if not ok:
            return ("CRASH", None, out)
        m = CODE_RE.search(out)
        code = m.group(1).lower() if m else "?"
        if code != base_code:
            hits.append((code, cmd))
    return ("OK", hits, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=40,
                    help="iterations per target (default 40)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--only", default=None,
                    help="only targets whose svc contains this substring")
    ap.add_argument("--sync-only", action="store_true")
    ap.add_argument("--async-only", action="store_true")
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)

    print("== baseline (zeroed content) ==", flush=True)
    base = baseline()
    for k, v in base.items():
        print(f"  {k} -> 0x{v}", flush=True)
    print(f"  baseline records: {len(base)}\n", flush=True)

    drift_total = 0
    crash = None

    if not a.async_only:
        for (svc, sel, si, st, so, sto) in SYNC_TARGETS:
            if a.only and a.only not in svc:
                continue
            bc = base[("sync", svc, sel, st, sto)]
            res, hits, out = fuzz_sync(svc, sel, si, st, so, sto, bc, a.iters)
            if res == "CRASH":
                kind = classify_timeout()
                crash = (svc, sel, "sync", kind)
                print(f"!! SSH STOPPED during {svc} sel{sel} sync after "
                      f"{NN} commands: {kind}", flush=True)
                break
            drift_total += len(hits)
            tag = "DRIFT" if hits else "flat "
            print(f"  [{tag}] {svc} sel {sel} si={si} st={st} sto={sto}: "
                  f"{len(hits)}/{a.iters} code!=0x{bc}", flush=True)
            for c, cmd in hits[:4]:
                print(f"        new=0x{c}  {cmd}", flush=True)
            if hits:
                with open(os.path.join(ROOT, "results",
                                       "content_fuzz_drift.jsonl"), "a") as f:
                    for c, cmd in hits:
                        f.write(json.dumps({"svc": svc, "sel": sel, "si": si,
                                            "st": st, "sto": sto, "base": bc,
                                            "new": c, "cmd": cmd}) + "\n")

    if not a.sync_only and crash is None:
        for (svc, sel, si, st, so, sto) in ASYNC_TARGETS:
            if a.only and a.only not in svc:
                continue
            bc = base[("async", svc, sel, st, sto)]
            res, hits, out = fuzz_async(svc, sel, si, st, so, sto, bc, a.iters)
            if res == "CRASH":
                kind = classify_timeout()
                crash = (svc, sel, "async", kind)
                print(f"!! SSH STOPPED during {svc} sel{sel} async after "
                      f"{NN} commands: {kind}", flush=True)
                break
            drift_total += len(hits)
            tag = "DRIFT" if hits else "flat "
            print(f"  [{tag}] {svc} sel {sel} async st=0x{st:x}: "
                  f"{len(hits)}/{a.iters} code!=0x{bc}", flush=True)
            for c, cmd in hits[:4]:
                print(f"        new=0x{c}  {cmd}", flush=True)

    print(f"\n== done: drift_cases={drift_total} crash={crash} ==", flush=True)
    if crash:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
