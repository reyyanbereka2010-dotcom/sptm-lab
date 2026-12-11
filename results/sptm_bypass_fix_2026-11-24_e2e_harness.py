#!/usr/bin/env python3
"""Host-side E2E of the sptm_jb stage chain against a local protocol mock.

No physical device is attached (usbmux: 0 devices), so this drives the REAL
host-side code path — Device -> findings diff -> diff-derived BypassConstraints
-> SPTMBypass/KernelElevator -> ExploitChannel (real TCP transport) ->
run_stage_b/c/d + sptm_tweak.run_stage_e — against a mock endpoint that speaks
the documented wire protocol (32-byte header, optional data, 8-byte answer).

Everything except the physical endpoint is production code.
"""
import json
import os
import socket
import struct
import sys
import tempfile
import threading

REPO = "/path/to/sptm-lab"
sys.path.insert(0, REPO)

import sptm_jb
import sptm_payload
from sptm_jb import (Device, ExploitChannel, KernelElevator, SPTMBypass,
                     SPTMRequest, resolve_db_entry, write_findings,
                     load_bypass_constraints, run_stage_b, run_stage_c,
                     run_stage_d)
from sptm_tweak import run_stage_e

PROC_VA = 0xFFFFFE0007003000
UCRED_VA = 0xFFFFFE0007014560
MAGIC = sptm_payload.PAYLOAD_MAGIC
PORT = 53777


class MockSpby(threading.Thread):
    """Mock of the SPBY Helper wire protocol (see sptm_jb ExploitChannel)."""

    def __init__(self, port):
        super().__init__(daemon=True)
        self.port = port
        self.log = []
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind(("127.0.0.1", port))
        self.srv.listen(1)
        self.writes = {}

    def _recv_exact(self, conn, n):
        buf = b""
        while len(buf) < n:
            c = conn.recv(n - len(buf))
            if not c:
                return None
            buf += c
        return buf

    def handle(self, rid, a1, a2, a3):
        if rid == 0x00:                              # getProc
            return PROC_VA
        if rid == sptm_jb.SPTM_QUERY_LAYOUT:         # 0x20
            return 0
        if rid == sptm_jb.SPTM_TXM_HANDOFF:          # 0x30
            return 0
        if rid == sptm_jb.SPTM_PAYLOAD_WRITE:        # 0x40
            return 0
        if rid == sptm_jb.SPTM_PAYLOAD_EXEC:         # 0x41
            return MAGIC
        if rid == sptm_jb.SPTM_UPDATE_PTE:           # 0x14
            if a3 & 0x100:                           # read-back
                if a1 == PROC_VA + 0x160:            # proc -> ucred (default offsets)
                    return UCRED_VA
                if a1 == UCRED_VA + 0x20:            # cr_uid read-back (verify step)
                    return 0
                return 0
            self.writes[a1] = a2                     # kwrite32/64
            return 0
        if rid == sptm_jb.SPTM_SPAWN_SHELL:          # 0x50
            return 0
        if rid == sptm_jb.SPTM_CLEANUP:              # 0x60
            return 0
        if rid == sptm_jb.SPTM_BOOTSTRAP_INSTALL:    # 0x70
            return 0
        if rid == sptm_jb.SPTM_TWEAK_WRITE:          # 0x71
            return 0
        if rid == sptm_jb.SPTM_TWEAK_STATUS:         # 0x72
            return 1                                 # 1 enabled tweak
        return 0xEE  # unknown -> non-success so a protocol drift is visible

    def run(self):
        conn, _ = self.srv.accept()
        with conn:
            while True:
                hdr = self._recv_exact(conn, 32)
                if hdr is None:
                    break
                rid, a1, a2, a3 = struct.unpack("<QQQQ", hdr)
                data = self._recv_exact(conn, a2) if rid in (0x40, 0x71) else b""
                if data is None:
                    break
                self.log.append((rid, a1, a2, a3, len(data)))
                conn.sendall(struct.pack("<Q", self.handle(rid, a1, a2, a3)))


def main():
    tmp = tempfile.mkdtemp(prefix="sptm_e2e_")
    # stage E config: one tweak under /var/jb + its local dylib next to the config
    tweaks_json = os.path.join(tmp, "tweaks.json")
    with open(tweaks_json, "w") as f:
        json.dump({"version": 1, "loader": "/var/jb/usr/lib/Loader.dylib",
                   "tweaks": [{"name": "example",
                               "path": "/var/jb/usr/lib/example.dylib"}]}, f)
    os.makedirs(os.path.join(tmp, "usr", "lib"), exist_ok=True)
    with open(os.path.join(tmp, "usr", "lib", "example.dylib"), "wb") as f:
        f.write(b"MachO-dylib-bytes")

    # 1. device model + findings + diff-derived constraints (real code)
    device = Device(udid="E2E-TEST-UDID", model="iPhone14,6",
                    name="E2E Mock", ios="27.0.1", build="24A446")
    sptm_jb.FINDINGS_ROOT = os.path.join(tmp, "findings")
    db_entry = resolve_db_entry(device.ios)
    path = write_findings(device, db_entry)
    print(f"[e2e] findings written: {path}")
    constraints = load_bypass_constraints(device, path)
    print(f"[e2e] constraints: vector={constraints.vector!r} "
          f"level_max={constraints.level_max} "
          f"level_check={constraints.has_level_check} "
          f"owner_check={constraints.has_owner_check}")
    assert constraints.has_owner_check is True, "diff parse failed"

    # 2. real transport against the mock endpoint
    srv = MockSpby(PORT)
    srv.start()
    channel = ExploitChannel(device, app_host="127.0.0.1", app_port=PORT)
    channel.connect()
    channel.open()
    bypass = SPTMBypass(channel, constraints)
    print(f"[e2e] bypass strategy: {bypass.strategy}")

    try:
        run_stage_b(channel, payload_out=os.path.join(tmp, "stage_b_payload.bin"))
        rc = run_stage_c(channel, bypass, device, offsets=None)
        run_stage_d(channel, bypass, persist_addr=0xFFFFFE0007000000)
        n = run_stage_e(channel, bypass, device, tweaks_json=tweaks_json,
                        offsets={})
        print(f"[e2e] run_stage_e returned loader status {n}")
        assert n == 1, f"stage E status {n}"
    finally:
        channel.close()

    ids = [r for (r, *_ ) in srv.log]
    print(f"[e2e] mock saw {len(srv.log)} requests; ids: "
          f"{[hex(i) for i in sorted(set(ids))]}")
    # protocol expectations
    assert sptm_jb.SPTM_PAYLOAD_EXEC in ids
    assert sptm_jb.SPTM_UPDATE_PTE in ids
    assert sptm_jb.SPTM_SPAWN_SHELL in ids
    assert sptm_jb.SPTM_CLEANUP in ids
    assert sptm_jb.SPTM_BOOTSTRAP_INSTALL in ids
    assert sptm_jb.SPTM_TWEAK_STATUS in ids
    assert 0xEE not in ids, "unknown request id reached the endpoint"
    # elevator actually read proc->ucred and wrote the uid fields
    assert srv.writes.get(UCRED_VA + 0x20) == 0, "cr_uid not patched"
    assert srv.writes.get(UCRED_VA + 0x24) == 0, "cr_ruid not patched"
    assert srv.writes.get(UCRED_VA + 0x28) == 0, "cr_svuid not patched"
    print("[e2e] full stage chain B->C->D->E executed against the mock: OK")
    print("E2E OK")


if __name__ == "__main__":
    main()
