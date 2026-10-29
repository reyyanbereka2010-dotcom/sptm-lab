#!/usr/bin/env python3
"""
sptm_tweak.py — Stage E: tweak injection (iPhone SE 3 / A15, iOS 27.0.1).

Turns the stage C elevation into userland tweak loading:

  E.1 Bootstrap      — a /var/jb/ tree on the (writable) data partition:
                       tweaks.json (the filter config consumed by the
                       loader) plus the loader dylib and any number of
                       tweak dylibs. No rootFS remount is needed.
  E.2 Code-signing   — the stage B/C kernel write primitive (SPTM bypass)
                       patches the page-validation call site at
                       cs_page_validate_addr so unsigned tweak dylibs
                       may load into platform binaries.
  E.3 launchd env    — the loader path is written into launchd's
                       environment area (launchd_env_addr) as
                       DYLD_INSERT_LIBRARIES, so every process launched
                       after the patch runs the loader first.
  E.4 Status         — the staging channel reports the loader state.

Filter model (the host validates it, the loader enforces it):

    a process receives a tweak when the tweak is enabled AND
      - its bundle-id pattern matches (fnmatch, e.g. "com.example.*"), OR
      - its executable name is listed in the tweak's "executables".

Bootstrap blob format (little-endian), concatenated per file:

    uint32 name_len | name (UTF-8, not NUL-terminated)
    uint32 data_len | data

The staging stub writes each file under BOOTSTRAP_DIR/<name>; the SPBY
Helper app stages it inside its own sandbox until the exploit core lands.

Honest boundaries, same discipline as the other stages:

  - E.2/E.3 use the kernel write primitive: real through the lockdown
    staging stub, honestly reported as pending when driven against the
    SPBY Helper app until the exploit core lands.
  - cs_page_validate_addr / launchd_env_addr are build-specific and must
    be resolved from the 27.0.1 kernelcache (see kc_offsets.py) and passed
    via --offsets-json. Without them stage E installs the bootstrap only
    and says so.

Usage (from sptm_jb.py):

    python3 sptm_jb.py --stage E --tweaks-json tweaks.json
    python3 sptm_jb.py --list-tweaks --tweaks-json tweaks.json
    python3 sptm_jb.py --tweak-dylib example.dylib
    python3 sptm_jb.py --tweak enable example

Standalone (config validation only, no device needed):

    python3 sptm_tweak.py tweaks.json
"""

import fnmatch
import json
import os
import struct
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# ---------------------------------------------------------------------------
# On-device layout (the staging stub writes these under BOOTSTRAP_DIR)
# ---------------------------------------------------------------------------

BOOTSTRAP_DIR = "/var/jb"
TWEAKS_CONFIG_PATH = "/var/jb/tweaks.json"
LOADER_PATH = "/var/jb/usr/lib/Loader.dylib"

ENV_VAR_NAME = "DYLD_INSERT_LIBRARIES"

TWEAK_CHUNK = 24    # data bytes per TWEAK_WRITE request (matches PAYLOAD_CHUNK)


def pack_bootstrap(files: Dict[str, bytes]) -> bytes:
    """Pack the bootstrap blob: name-len + name + data-len + data per file."""
    blob = b""
    for name, data in files.items():
        blob += struct.pack("<I", len(name)) + name.encode()
        blob += struct.pack("<I", len(data)) + data
    return blob


def unpack_bootstrap(blob: bytes) -> Dict[str, bytes]:
    """Inverse of pack_bootstrap (used by staging stub / tests)."""
    files = {}
    i = 0
    while i + 8 <= len(blob):
        name_len = struct.unpack_from("<I", blob, i)[0]
        i += 4
        if i + name_len + 4 > len(blob):
            break
        name = blob[i:i + name_len].decode()
        i += name_len
        data_len = struct.unpack_from("<I", blob, i)[0]
        i += 4
        if i + data_len > len(blob):
            break
        files[name] = blob[i:i + data_len]
        i += data_len
    return files


# ---------------------------------------------------------------------------
# Tweak config
# ---------------------------------------------------------------------------


@dataclass
class Tweak:
    name: str
    path: str                       # on-device dylib path (under /var/jb)
    bundle_id: str = "*"            # fnmatch pattern against the bundle id
    executables: List[str] = field(default_factory=list)
    enabled: bool = True

    @staticmethod
    def matches(tweak: "Tweak", bundle_id: str, executable: str) -> bool:
        """A process matches a tweak when the tweak is enabled AND its
        bundle-id pattern matches OR its executable name is listed."""
        if not tweak.enabled:
            return False
        if fnmatch.fnmatchcase(bundle_id or "", tweak.bundle_id):
            return True
        return executable in (tweak.executables or [])


class TweakManager:
    """tweaks.json: the filter config consumed by the on-device loader."""

    def __init__(self, loader: str = LOADER_PATH, tweaks=None, version: int = 1):
        self.loader = loader
        self.tweaks: List[Tweak] = tweaks if tweaks is not None else []
        self.version = version

    # -- config -----------------------------------------------------

    @classmethod
    def from_file(cls, path: str) -> "TweakManager":
        with open(path) as f:
            try:
                data = json.load(f)
            except ValueError as e:
                raise ValueError(f"{path}: not valid JSON ({e})") from e
        if not isinstance(data, dict) or not isinstance(data.get("tweaks"), list):
            raise ValueError(f"{path}: expected a config with a 'tweaks' list")
        tweaks = []
        for entry in data["tweaks"]:
            if not isinstance(entry, dict) or "name" not in entry or "path" not in entry:
                raise ValueError(f"{path}: every tweak needs 'name' and 'path'")
            tweaks.append(Tweak(
                name=entry["name"],
                path=entry["path"],
                bundle_id=entry.get("bundle_id", "*"),
                executables=entry.get("executables", []),
                enabled=entry.get("enabled", True),
            ))
        return cls(
            loader=data.get("loader", LOADER_PATH),
            tweaks=tweaks,
            version=data.get("version", 1),
        )

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "loader": self.loader,
            "tweaks": [
                {
                    "name": t.name,
                    "path": t.path,
                    "bundle_id": t.bundle_id,
                    "executables": t.executables,
                    "enabled": t.enabled,
                }
                for t in self.tweaks
            ],
        }

    def dump(self) -> bytes:
        return json.dumps(self.to_dict(), indent=2).encode()

    def save(self, path: str) -> str:
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)
            f.write("\n")
        return path

    # -- queries ----------------------------------------------------

    def enabled(self) -> List[Tweak]:
        return [t for t in self.tweaks if t.enabled]

    def set_enabled(self, name: str, enabled: bool) -> bool:
        for t in self.tweaks:
            if t.name == name:
                t.enabled = enabled
                return True
        return False

    def validate(self) -> List[str]:
        errors = []
        if self.version != 1:
            errors.append(f"unsupported config version {self.version!r}")
        if not self.loader or not isinstance(self.loader, str):
            errors.append("loader path missing")
        names = set()
        for t in self.tweaks:
            if not t.name:
                errors.append("tweak without a name")
            if t.name in names:
                errors.append(f"duplicate tweak name {t.name!r}")
            names.add(t.name)
            if not t.path:
                errors.append(f"tweak {t.name!r} has no path")
            elif not t.path.startswith(BOOTSTRAP_DIR + "/"):
                errors.append(
                    f"tweak {t.name!r}: path {t.path!r} must live under {BOOTSTRAP_DIR}")
        return errors

    # -- bootstrap --------------------------------------------------

    def _resolve_local_path(self, device_path: str, config_dir: Optional[str]):
        """Find the host-side copy of an on-device dylib path: next to the
        config under its /var/jb-relative path, next to the config under
        its basename, or at the literal path."""
        candidates = [device_path]
        if config_dir:
            rel = device_path[len(BOOTSTRAP_DIR):].lstrip("/")
            candidates.insert(0, os.path.join(config_dir, rel))
            candidates.insert(1, os.path.join(config_dir, os.path.basename(device_path)))
        for c in candidates:
            if os.path.isfile(c):
                return c
        return None

    def bootstrap_files(self, config_dir: Optional[str] = None) -> Dict[str, bytes]:
        """The files that make up the bootstrap blob: the serialised config
        plus every enabled tweak dylib that can be found on disk."""
        files = {TWEAKS_CONFIG_PATH[len(BOOTSTRAP_DIR) + 1:]: self.dump()}
        for t in self.enabled():
            local = self._resolve_local_path(t.path, config_dir)
            if local:
                with open(local, "rb") as f:
                    files[t.path[len(BOOTSTRAP_DIR) + 1:]] = f.read()
            else:
                print(f"[!] E: tweak dylib not found, not staged: {t.path}")
        return files


# ---------------------------------------------------------------------------
# Stage E — tweak injection
# ---------------------------------------------------------------------------


def run_stage_e(channel, bypass, device, tweaks_json: str = None,
                offsets: dict = None) -> int:
    """Stage E: install the tweak bootstrap, apply the code-signing and
    launchd-env kernel patches, query loader status. See module docstring.

    Returns the loader status word (enabled-tweak count).
    """
    # late import — sptm_jb imports this module for stage E
    from sptm_jb import (SPTM_SUCCESS, SPTMRequest,
                         SPTM_BOOTSTRAP_INSTALL, SPTM_TWEAK_WRITE,
                         SPTM_TWEAK_STATUS)
    from sptm_payload import build_cs_return_success_patch, build_launchd_env_patch

    if not bypass.gate_open:
        bypass.open_call_gate()

    # -- E.1: load + validate config ----------------------------------

    if not (tweaks_json and os.path.isfile(tweaks_json)):
        raise RuntimeError(
            f"tweaks config not found: {tweaks_json!r} — register a tweak "
            "with --tweak-dylib <path> first, or point --tweaks-json at a config")
    mgr = TweakManager.from_file(tweaks_json)
    errors = mgr.validate()
    if errors:
        raise RuntimeError(f"{tweaks_json} is invalid: " + "; ".join(errors))
    print(f"[*] E: {len(mgr.tweaks)} tweak(s) in {tweaks_json}, "
          f"{len(mgr.enabled())} enabled, loader {mgr.loader}")

    # -- E.2: bootstrap -> device ------------------------------------

    config_dir = os.path.dirname(os.path.abspath(tweaks_json))
    files = mgr.bootstrap_files(config_dir=config_dir)
    blob = pack_bootstrap(files)
    print(f"[*] E: bootstrap: {len(files)} file(s), {len(blob)} bytes -> {BOOTSTRAP_DIR}")

    for off in range(0, len(blob), TWEAK_CHUNK):
        part = blob[off:off + TWEAK_CHUNK]
        req = SPTMRequest(SPTM_TWEAK_WRITE, arg1=off, arg2=len(part), data=part)
        status = channel.call_sptm(req)
        if status != SPTM_SUCCESS:
            raise RuntimeError(f"bootstrap write failed @ {off:#x}: {status:#x}")
    status = channel.call_sptm(SPTMRequest(SPTM_BOOTSTRAP_INSTALL, arg1=len(blob)))
    if status != SPTM_SUCCESS:
        raise RuntimeError(f"bootstrap install failed: {status:#x}")
    print(f"[+] E: bootstrap installed under {BOOTSTRAP_DIR}")

    # -- E.3: kernel patches -----------------------------------------

    if channel.app_host:
        print("[*] E: app mode — kernel patches (code-signing, launchd env)")
        print("    wait for the exploit core; bootstrap + status are real")
    else:
        offsets = offsets or {}

        cs_addr = offsets.get("cs_page_validate_addr")
        if not cs_addr:
            print("[!] E: no cs_page_validate_addr in offsets json")
            print("    resolve the page-validation call site from the 27.0.1")
            print("    kernelcache; tweaks will not load unsigned without it")
        else:
            patch = build_cs_return_success_patch()
            print(f"[*] E: patching code-signing validation @ {cs_addr:#x} "
                  f"({len(patch)} bytes -> KERN_SUCCESS) ...")
            for i in range(0, len(patch), 8):
                word = int.from_bytes(patch[i:i + 8], "little")
                status = bypass.kwrite64(cs_addr + i, word)
                if status != SPTM_SUCCESS:
                    raise RuntimeError(
                        f"code-signing patch failed @ {cs_addr + i:#x}: {status:#x}")
            print("[+] E: code-signing validation neutralised")

        env_addr = offsets.get("launchd_env_addr")
        if not env_addr:
            print("[!] E: no launchd_env_addr in offsets json")
            print("    resolve launchd's environment area from the 27.0.1")
            print("    kernelcache; the loader is not injected without it")
        else:
            env = build_launchd_env_patch(LOADER_PATH)
            print(f"[*] E: writing {ENV_VAR_NAME} ({len(env)} bytes) into launchd "
                  f"env @ {env_addr:#x} ...")
            for i in range(0, len(env), 8):
                word = int.from_bytes(env[i:i + 8], "little")
                status = bypass.kwrite64(env_addr + i, word)
                if status != SPTM_SUCCESS:
                    raise RuntimeError(
                        f"launchd env patch failed @ {env_addr + i:#x}: {status:#x}")
            print("[+] E: loader registered with launchd — new processes "
                  "load it from now on")

    # -- E.4: status ---------------------------------------------------

    n = channel.call_sptm(SPTMRequest(SPTM_TWEAK_STATUS, arg1=1))
    print(f"[*] E: tweak loader status: {n}")
    return n


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="sptm_tweak.py — validate a stage E tweak config (no device needed)")
    ap.add_argument("tweaks_json", help="tweaks.json to validate")
    args = ap.parse_args()

    try:
        mgr = TweakManager.from_file(args.tweaks_json)
    except (OSError, ValueError) as e:
        print(f"[!] {e}")
        return 1
    errors = mgr.validate()
    if errors:
        print(f"[!] {args.tweaks_json} is NOT valid:")
        for e in errors:
            print(f"    - {e}")
        return 1
    print(f"[+] {args.tweaks_json} OK — {len(mgr.tweaks)} tweak(s), "
          f"{len(mgr.enabled())} enabled, loader {mgr.loader}")
    for t in mgr.tweaks:
        print(f"    [{'on' if t.enabled else 'off':>3}] {t.name} "
              f"({t.bundle_id}) -> {t.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

