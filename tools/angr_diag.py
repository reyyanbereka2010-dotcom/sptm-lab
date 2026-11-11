#!/usr/bin/env python3
"""angr diagnostic wrapper — optional, read-only static analysis.

This is a *diagnostic* front-end around angr (10.0.6).  It answers three
questions for the rest of the tooling:

  1. Is angr / archinfo (and the optional bits: pyvex, capstone, unicorn)
     importable from the interpreter that is running this file?
  2. What does angr/CLE see in a given binary or raw code blob — architecture,
     entry, segments/sections — and does it load at all, or does it fail?
  3. Does angr's VEX decoder (pyvex, an ARM64 decoder independent of Capstone)
     agree with Capstone on where instruction boundaries are?

Guarantees
----------
* **Read-only.**  Target files are opened ``"rb"`` and never written.  No angr
  state is ever executed: there is no ``simgr``, no ``Project.factory.call``,
  no concrete/unicorn emulation.  ``auto_load_libs=False`` keeps CLE from
  pulling in dylibs.
* **Optional.**  If angr is not importable, every command still runs and reports
  the import error instead of raising (``verify`` exits non-zero so callers can
  branch on it).
* **Never assumes a binary loaded.**  ``angr.Project(...)`` is wrapped; a
  malformed or unsupported Mach-O yields a structured error record, not a crash
  and not a silent success.

Run it with the interpreter that has angr installed, e.g.::

    /Users/USER/angr-lab/.venv/bin/python tools/angr_diag.py verify
    /Users/USER/angr-lab/.venv/bin/python tools/angr_diag.py selftest

The project's own virtualenv is intentionally left untouched.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import io
import json
import logging
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RESULTS = os.path.join(REPO, "results")

# ---------------------------------------------------------------------------
# Optional imports (never fatal at module import time)
# ---------------------------------------------------------------------------
_IMPORT_ERR = {}

try:
    import angr  # noqa: F401
except Exception as e:                                    # pragma: no cover
    angr = None
    _IMPORT_ERR["angr"] = "%s: %s" % (type(e).__name__, e)

try:
    import archinfo
except Exception as e:                                    # pragma: no cover
    archinfo = None
    _IMPORT_ERR["archinfo"] = "%s: %s" % (type(e).__name__, e)

try:
    import pyvex
except Exception as e:                                    # pragma: no cover
    pyvex = None
    _IMPORT_ERR["pyvex"] = "%s: %s" % (type(e).__name__, e)

try:
    import capstone
except Exception as e:                                    # pragma: no cover
    capstone = None
    _IMPORT_ERR["capstone"] = "%s: %s" % (type(e).__name__, e)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ARCH_CHOICES = ("aarch64", "arm64")
MH_MAGIC_32 = 0xFEEDFACE
MH_MAGIC_64 = 0xFEEDFACF
MH_CIGAM_32 = 0xCEFAEDFE
MH_CIGAM_64 = 0xCFFAEDFE
FAT_MAGIC = 0xCAFEBABE
FAT_CIGAM = 0xBEBAFECA
MH_EXECUTE = 0x2
MH_CPU_ARM64 = 0x0C
ARM64E_SUBTYPE = 0x02
MACHO_FILETYPES = {
    0x1: "MH_OBJECT", 0x2: "MH_EXECUTE", 0x3: "MH_FVMLIB", 0x4: "MH_CORE",
    0x5: "MH_PRELOAD", 0x6: "MH_DYLIB", 0x7: "MH_DYLINKER", 0x8: "MH_BUNDLE",
    0x9: "MH_DYLIB_STUB", 0xa: "MH_DSYM", 0xb: "MH_KEXT_BUNDLE",
    0xc: "MH_FILESET", 0xd: "MH_GPU_EXECUTE", 0xe: "MH_GPU_DYLIB",
}

# Small, self-contained ARM64 encodings used by ``selftest`` (no toolchain
# needed).  Everything is straight-line so VEX does not stop on a control-flow
# instruction before the sample ends.
SELFTEST_SAMPLES = {
    "prologue_ret": bytes.fromhex("fd7bbfa9fd030091ff4301d1c0035fd6"),
    "adrp_ldr_ret": bytes.fromhex("28000090080040f9c0035fd6"),
    "stp_ldp_ret": bytes.fromhex("fd7bbfa9fd030091fd7bc1a8c0035fd6"),
    "movz_movk_ret": bytes.fromhex("200080d28046a2f2c0035fd6"),
    "alu_straightline": bytes.fromhex(
        "00040091" * 8 + "e10300aac0035fd6"),
    # documents the pyvex limitation: it ends the block at a call, while
    # Capstone keeps decoding the fall-through.
    "call_then_nop": bytes.fromhex("00000094" + "1f2003d5"),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _versions():
    """Installed distribution versions, falling back to module ``__version__``."""
    try:
        import importlib.metadata as _md
    except Exception:                                     # pragma: no cover
        _md = None
    out = {}
    for name in ("angr", "archinfo", "pyvex", "capstone", "cle", "claripy"):
        ver = None
        if _md is not None:
            try:
                ver = _md.version(name)
            except Exception:
                ver = None
        if ver is None:
            try:
                mod = __import__(name)
                ver = getattr(mod, "__version__", None)
            except Exception:
                ver = None
        out[name] = ver
    return out


def check_env():
    """Import/availability report + capability flags."""
    caps = {"unicorn_concrete_exec": None}
    # angr prints an ERROR line when unicorn is unavailable; detect it quietly.
    if angr is not None:
        try:
            from angr.state_plugins import unicorn_engine  # noqa: F401
            caps["unicorn_concrete_exec"] = unicorn_engine.unicorn_py3 is not None
        except Exception:
            caps["unicorn_concrete_exec"] = False
    report = {
        "python": sys.version.replace("\n", " "),
        "executable": sys.executable,
        "import_errors": dict(_IMPORT_ERR),
        "versions": _versions(),
        "capabilities": caps,
        "ok": angr is not None and archinfo is not None,
    }
    return report


class _ArchShim:
    """Minimal stand-in for an archinfo Arch (name + bits only).

    Used so the Capstone-only path keeps working in an interpreter that has
    Capstone but no angr/archinfo.  Nothing here touches angr.
    """

    def __init__(self, name, bits):
        self.name = name
        self.bits = bits

    def __repr__(self):
        return "<ArchShim %s/%d>" % (self.name, self.bits)


_ARCH_SHIMS = {
    "aarch64": _ArchShim("AARCH64", 64),
    "arm64": _ArchShim("AARCH64", 64),
    "arm": _ArchShim("ARM", 32),
    "amd64": _ArchShim("AMD64", 64),
    "x86": _ArchShim("X86", 32),
    "i386": _ArchShim("X86", 32),
}


def _arch(name, require_archinfo=False):
    """Map a CLI arch name to an archinfo Arch.

    If archinfo is not importable this returns an :class:`_ArchShim` so that
    Capstone-only disassembly still works; pass ``require_archinfo=True`` to
    raise instead (used where a real archinfo Arch is mandatory).
    """
    key = (name or "aarch64").lower()
    if archinfo is None:
        if require_archinfo:
            raise RuntimeError("archinfo not importable: %s"
                               % _IMPORT_ERR.get("archinfo"))
        return _ARCH_SHIMS.get(key, _ARCH_SHIMS["aarch64"])
    for k in ARCH_CHOICES:
        if key == k:
            return archinfo.arch_from_id("aarch64")
    return archinfo.arch_from_id(key)


def _capstone_arch(arch):
    endian = capstone.CS_MODE_LITTLE_ENDIAN
    if arch.name.startswith("AARCH64") or arch.bits == 64 and arch.name.startswith("ARM"):
        return capstone.CS_ARCH_ARM64, endian
    if arch.name.startswith("ARM"):
        return capstone.CS_ARCH_ARM, endian
    if arch.name.startswith("AMD64") or arch.name.startswith("X86"):
        return capstone.CS_ARCH_X86, capstone.CS_MODE_64 if arch.bits == 64 else capstone.CS_MODE_32
    raise RuntimeError("capstone mapping not implemented for arch %s" % arch.name)


# ---------------------------------------------------------------------------
# Disassembly: Capstone  vs  pyvex (independent decoder)
# ---------------------------------------------------------------------------
def capstone_disasm(code, base, arch=None, limit=None):
    """Return {'rows':[(addr,size,mnem,op)], 'error':...}."""
    if capstone is None:
        return {"rows": [], "error": "capstone not importable"}
    arch = arch or _arch("aarch64")
    cs_arch, cs_mode = _capstone_arch(arch)
    md = capstone.Cs(cs_arch, cs_mode)
    md.detail = False
    rows = []
    try:
        for i in md.disasm(code, base):
            rows.append((i.address, i.size, i.mnemonic, i.op_str))
            if limit and len(rows) >= limit:
                break
    except Exception as e:
        return {"rows": rows, "error": "%s: %s" % (type(e).__name__, e)}
    return {"rows": rows, "error": None}


def _imark_addrs(irsb):
    """Unique instruction addresses from the VEX IMark stream, in order.

    pyvex emits more than one IMark for some ARM64 instructions (it splits e.g.
    `msr`/`mrs` across VEX "instructions") and ``irsb.instruction_addresses``
    under-reports; the unique IMark addresses are the real instruction
    boundaries.
    """
    seen = set()
    out = []
    for s in irsb.statements:
        if type(s).__name__ == "IMark" and s.addr not in seen:
            seen.add(s.addr)
            out.append(s.addr)
    return out


def pyvex_disasm(code, base, arch=None, max_bytes=None, max_inst=None):
    """Lift `code` with pyvex (angr's VEX decoder) and report instruction
    boundaries.  pyvex stops at the first control-flow instruction or on an
    instruction it cannot decode, so this is a *prefix* decoder."""
    if pyvex is None:
        return {"addrs": [], "insns": 0, "size": 0, "jumpkind": None,
                "error": "pyvex not importable"}
    arch = arch or _arch("aarch64")
    kwargs = {}
    if max_bytes:
        kwargs["max_bytes"] = max_bytes
    if max_inst:
        kwargs["max_inst"] = max_inst
    try:
        irsb = pyvex.lift(code, base, arch, **kwargs)
        addrs = _imark_addrs(irsb)
        imarks = sum(1 for s in irsb.statements if type(s).__name__ == "IMark")
        return {"addrs": addrs, "insns": len(addrs), "size": irsb.size,
                "jumpkind": irsb.jumpkind, "imark_total": imarks, "error": None}
    except Exception as e:
        return {"addrs": [], "insns": 0, "size": 0, "jumpkind": None,
                "error": "%s: %s" % (type(e).__name__, e)}


def cross_check(code, base, arch=None, limit=None):
    """Compare Capstone boundaries with pyvex boundaries over a code sample.

    Verdict:
      AGREE          — the decodable prefix matches and pyvex consumed all of it
      PARTIAL_PREFIX — the prefix matches but pyvex stopped early (control flow
                       or an instruction VEX cannot decode); tail is Capstone-only
      MISMATCH       — a boundary differs where both decoders produced one
      VEX_UNAVAILABLE— pyvex could not lift the sample at all
      NO_CAPSTONE    — Capstone produced nothing
    """
    cs = capstone_disasm(code, base, arch, limit=limit)
    vx = pyvex_disasm(code, base, arch)
    crows = cs["rows"]
    vaddrs = vx["addrs"]

    res = {
        "base": base,
        "code_len": len(code),
        "capstone_count": len(crows),
        "capstone_error": cs["error"],
        "pyvex_count": len(vaddrs),
        "pyvex_size": vx["size"],
        "pyvex_jumpkind": vx["jumpkind"],
        "pyvex_error": vx["error"],
        "first_mismatch": None,
        "capstone_only_tail": 0,
        "verdict": None,
    }

    if cs["error"] or not crows:
        res["verdict"] = "NO_CAPSTONE"
        return res
    if vx["error"] or not vaddrs:
        res["verdict"] = "VEX_UNAVAILABLE"
        return res

    n = min(len(crows), len(vaddrs))
    for k in range(n):
        if crows[k][0] != vaddrs[k]:
            res["first_mismatch"] = {
                "index": k,
                "capstone_addr": crows[k][0],
                "pyvex_addr": vaddrs[k],
                "capstone_mnem": crows[k][2],
            }
            res["verdict"] = "MISMATCH"
            return res

    res["capstone_only_tail"] = len(crows) - n
    if len(vaddrs) == len(crows):
        res["verdict"] = "AGREE"
    else:
        res["verdict"] = "PARTIAL_PREFIX"
    # internal consistency: VEX IMark count vs the unique-boundary count
    res["vex_imark_total"] = vx.get("imark_total")
    return res


def cross_check_stream(code, base, arch=None, max_blocks=512, limit=None):
    """Whole-sample boundary validation.

    pyvex stops at every control-flow instruction, so the text is walked block
    by block: lift from the current address, compare that block's instruction
    boundaries with Capstone, then advance by the lifted size and repeat.  This
    validates *all* of `code`, not just the first basic block.
    """
    cs = capstone_disasm(code, base, arch, limit=limit)
    crows = cs["rows"]
    cs_starts = {r[0] for r in crows}
    end = base + len(code)
    out = {
        "base": base, "code_len": len(code),
        "capstone_count": len(crows), "capstone_error": cs["error"],
        "vex_blocks": 0, "vex_instructions": 0, "covered_bytes": 0,
        "verdict": None, "first_mismatch": None, "stopped_at": None,
        "capstone_only_tail": 0,
    }
    if cs["error"] or not crows:
        out["verdict"] = "NO_CAPSTONE"
        return out

    pos = base
    vex_addrs = []
    while pos < end and out["vex_blocks"] < max_blocks:
        sub = code[pos - base:]
        vx = pyvex_disasm(sub, pos, arch)
        if vx["error"] or not vx["addrs"]:
            out["stopped_at"] = {"addr": pos, "reason": vx["error"] or "no instruction decoded",
                                 "jumpkind": vx["jumpkind"]}
            break
        out["vex_blocks"] += 1
        for a in vx["addrs"]:
            if a >= end:
                break
            if a not in cs_starts and out["first_mismatch"] is None:
                out["first_mismatch"] = {
                    "pyvex_addr": a,
                    "note": "pyvex instruction boundary is not a Capstone instruction start",
                }
            vex_addrs.append(a)
        step = vx["size"] or 4
        if step <= 0:
            out["stopped_at"] = {"addr": pos, "reason": "zero-size VEX block"}
            break
        out["covered_bytes"] += min(step, end - pos)
        pos += step

    out["vex_instructions"] = len(vex_addrs)
    out["capstone_only_tail"] = len(crows) - len(vex_addrs)
    if out["first_mismatch"] is not None:
        out["verdict"] = "MISMATCH"
    elif pos >= end and len(vex_addrs) == len(crows):
        out["verdict"] = "AGREE"
    elif out["first_mismatch"] is None:
        out["verdict"] = "PARTIAL_PREFIX"
    return out


# ---------------------------------------------------------------------------
# Mach-O handling (graceful)
# ---------------------------------------------------------------------------
def _read_magic(path):
    try:
        with open(path, "rb") as f:
            head = f.read(4)
    except OSError as e:
        return None, "%s: %s" % (type(e).__name__, e)
    if len(head) < 4:
        return None, "file shorter than 4 bytes"
    return struct.unpack("<I", head)[0], None


def classify_macho(path):
    """Cheap header sniff *before* handing anything to angr/CLE."""
    magic, err = _read_magic(path)
    info = {"magic": None, "kind": "unknown", "cputype": None, "cpusubtype": None,
            "filetype": None, "filetype_name": None, "cpu": None,
            "n_slices": None, "note": None}
    if magic is None:
        info["note"] = err
        return info
    info["magic"] = "0x%08x" % magic
    if magic == FAT_MAGIC or magic == FAT_CIGAM:
        order = ">" if magic == FAT_CIGAM else "<"
        try:
            with open(path, "rb") as f:
                n = struct.unpack(order + "I", f.read(8)[4:8])[0]
            info.update(kind="fat/universal", n_slices=n,
                        note="universal binary; CLE loads a single slice")
        except Exception as e:
            info.update(kind="fat/universal", note="fat header parse: %r" % e)
        return info
    if magic in (MH_MAGIC_64, MH_CIGAM_64, MH_MAGIC_32, MH_CIGAM_32):
        order = ">" if magic in (MH_CIGAM_64, MH_CIGAM_32) else "<"
        is64 = magic in (MH_MAGIC_64, MH_CIGAM_64)
        try:
            with open(path, "rb") as f:
                hdr = f.read(32)
            cputype, cpusub, ftype = struct.unpack(order + "iiI", hdr[4:16])
            info.update(kind="macho64" if is64 else "macho32",
                        cputype="0x%08x" % (cputype & 0xFFFFFFFF),
                        cpusubtype="0x%08x" % (cpusub & 0xFFFFFFFF),
                        filetype=ftype,
                        filetype_name=MACHO_FILETYPES.get(ftype, "unknown(%d)" % ftype))
            if cputype & 0xFFFFFFFF in (MH_CPU_ARM64, 0x0100000C):
                info["cpu"] = "arm64"
                if cpusub & 0x00FFFFFF == ARM64E_SUBTYPE:
                    info["cpu"] = "arm64e"
                    info["note"] = ("arm64e: pointer-authentication semantics are "
                                    "not modelled; angr/CLE will treat it as aarch64")
        except Exception as e:
            info["note"] = "mach header parse: %r" % e
        return info
    info["normalized"] = "0x%08x" % (magic & 0xFFFFFFFF)
    info["note"] = "not a Mach-O magic (treated as raw blob)"
    return info


class _LogCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        try:
            self.messages.append("%s: %s" % (record.levelname, record.getMessage()))
        except Exception:
            pass


def load_with_angr(path, base=None, arch=None, capture_logs=True):
    """Try to load `path` with angr.  Never raises; returns (info, error).

    `info` is populated only on success.  `error` is a structured dict on
    failure and always includes the exception type so callers can distinguish a
    CLE rejection from a malformed header from a missing angr.
    """
    error = None
    info = {"loaded": False}
    if angr is None:
        return info, {"stage": "import", "type": "ImportError",
                      "message": _IMPORT_ERR.get("angr", "angr not importable")}

    sniff = classify_macho(path)
    info["sniff"] = sniff

    cap = _LogCapture()
    cle_log = logging.getLogger("cle")
    prev_level = cle_log.level
    if capture_logs:
        cle_log.addHandler(cap)
        cle_log.setLevel(max(cle_log.level, logging.INFO))

    main_opts = {}
    if base is not None:
        main_opts["base_addr"] = base
    if arch is not None and sniff["kind"] == "unknown":
        # raw blob fallback path
        main_opts.update(backend="blob", arch=arch, base_addr=base or 0)

    try:
        proj = angr.Project(path, auto_load_libs=False, main_opts=main_opts)
    except Exception as e:
        cls = type(e).__name__
        if isinstance(e, struct.error):
            cls = "struct.error"
        error = {"stage": "angr.Project", "type": cls, "message": str(e)}
        msg = str(e)
        if cls == "CLECompatibilityError" and "Unsupported Mach-O file type" in msg:
            error["cause"] = ("CLE does not support this Mach-O file type; the "
                              "sniffed type is reported in `sniff.filetype_name`")
        elif cls == "CLECompatibilityError":
            error["cause"] = "no loader backend recognized the file (not a supported Mach-O/ELF)"
        elif cls == "struct.error":
            error["cause"] = "malformed or truncated binary header"
        else:
            error["cause"] = "unexpected loader failure"
        if capture_logs:
            cle_log.removeHandler(cap)
            cle_log.setLevel(prev_level)
        error["cle_logs"] = cap.messages[-12:]
        return info, error

    if capture_logs:
        cle_log.removeHandler(cap)
        cle_log.setLevel(prev_level)

    obj = proj.loader.main_object
    info.update(
        loaded=True,
        angr_arch=proj.arch.name,
        angr_bits=proj.arch.bits,
        entry=proj.entry,
        pic=getattr(obj, "pic", None),
        backend=type(obj).__name__,
        segments=len(obj.segments),
        sections=[{"name": s.name, "vaddr": s.vaddr, "memsize": s.memsize,
                   "executable": bool(s.is_executable)} for s in obj.sections],
        cle_notes=cap.messages[-12:],
    )
    # Best-effort symbol scan without executing anything.
    try:
        names = list(proj.loader.symbols)
        info["symbol_count"] = len(names)
        for want in ("_main", "main", "_start"):
            sym = next((s for s in names if s.name == want), None)
            if sym is not None:
                info.setdefault("named_symbols", {})[want] = sym.rebased_addr
    except Exception as e:
        info["symbol_scan_error"] = "%s: %s" % (type(e).__name__, e)
    return info, None


def _text_section(proj):
    obj = proj.loader.main_object
    for s in obj.sections:
        if s.is_executable and s.name in ("__text", ".text"):
            return s
    for s in obj.sections:
        if s.is_executable:
            return s
    return None


def extract_macho_text(proj, max_bytes):
    """Return (code, base, section_name) for the primary executable section."""
    s = _text_section(proj)
    if s is None:
        return None, None, None
    try:
        content = proj.loader.memory.load(s.vaddr, min(s.memsize, max_bytes))
    except Exception:
        with open(proj.loader.main_object.binary, "rb") as f:
            f.seek(s.offset)
            content = f.read(min(s.memsize, max_bytes))
    return bytes(content), s.vaddr, s.name


# ---------------------------------------------------------------------------
# High-level analyses
# ---------------------------------------------------------------------------
def analyze_blob(data, base, arch="aarch64", label=None, max_bytes=256):
    """Analyse raw code bytes.  Works with Capstone alone; the VEX half of the
    cross-check degrades to ``VEX_UNAVAILABLE`` when pyvex is not importable."""
    code = data[:max_bytes]
    rec = {
        "kind": "blob",
        "when": _dt.datetime.now().isoformat(timespec="seconds"),
        "label": label,
        "base": base,
        "length_bytes": len(code),
        "sha256": hashlib.sha256(code).hexdigest(),
        "arch_requested": arch,
        "angr_available": angr is not None,
        "archinfo_available": archinfo is not None,
    }
    a = _arch(arch)
    rec["capstone"] = capstone_disasm(code, base, a)
    rec["pyvex"] = pyvex_disasm(code, base, a)
    rec["cross_check"] = cross_check(code, base, a)
    if archinfo is None or pyvex is None:
        rec["notes"] = [
            "angr/archinfo/pyvex are not importable in this interpreter: this is "
            "a Capstone-only result and the cross-check is unavailable.",
        ]
    return rec


def analyze_macho(path, arch=None, base=None, max_text_bytes=256, do_cross=True):
    rec = {"kind": "macho", "when": _dt.datetime.now().isoformat(timespec="seconds"),
           "path": os.path.abspath(path),
           "exists": os.path.exists(path)}
    if not os.path.exists(path):
        rec["error"] = "no such file"
        return rec
    rec["size_bytes"] = os.path.getsize(path)
    rec["sha256"] = sha256_file(path)

    info, error = load_with_angr(path, base=base, arch=arch)
    rec["load"] = info
    if error:
        rec["error"] = error
        # Do NOT fabricate a successful analysis; report and stop here.
        return rec

    proj_cache = info  # structural info already captured
    rec["entry"] = proj_cache.get("entry")
    if do_cross:
        # Re-open only to extract the text section bytes; still read-only.
        if angr is not None:
            try:
                proj = angr.Project(path, auto_load_libs=False,
                                    main_opts={"base_addr": base} if base else {})
                code, tbase, tname = extract_macho_text(proj, max_text_bytes)
                if code:
                    rec["text_section"] = {"name": tname, "base": tbase,
                                           "bytes_analyzed": len(code)}
                    rec["text_cross_check"] = cross_check_stream(code, tbase, proj.arch)
                else:
                    rec["text_section"] = {"error": "no executable section found"}
            except Exception as e:
                rec["text_section"] = {"error": "%s: %s" % (type(e).__name__, e)}
    return rec


def run_selftest(out_dir, max_text_bytes=256):
    """Demonstrate the wrapper: built-in blob samples + a compiled Mach-O."""
    report = {"when": _dt.datetime.now().isoformat(timespec="seconds"),
              "env": check_env(), "blobs": [], "macho": None, "notes": []}
    report["notes"].append(
        "Read-only: no angr state is executed; no target file is modified.")
    if report["env"]["capabilities"].get("unicorn_concrete_exec") is False:
        report["notes"].append(
            "unicorn is unavailable in this interpreter -> concrete/symbolic "
            "execution is disabled; only static lifting/disassembly is used.")

    for name, code in SELFTEST_SAMPLES.items():
        report["blobs"].append(analyze_blob(code, 0x1000, "aarch64", label=name))

    # Compile a harmless ARM64 program if a toolchain is present.
    clang = shutil.which("clang")
    if clang is None:
        report["notes"].append("clang not found -> skipped the Mach-O demonstration")
        return report

    work = os.path.join(out_dir, "angr_demo_src")
    os.makedirs(work, exist_ok=True)
    csrc = os.path.join(work, "hello_arm64.c")
    with open(csrc, "w") as f:
        f.write(
            "/* harmless ARM64 test program */\n"
            "static int add(int a, int b){return a+b;}\n"
            "int main(void){int s=0;for(int i=0;i<3;i++)s=add(s,i);return s;}\n")
    exe = os.path.join(work, "hello_arm64")
    try:
        subprocess.run([clang, "-arch", "arm64", "-O0", "-o", exe, csrc],
                       check=True, capture_output=True)
    except Exception as e:
        report["notes"].append("clang build failed: %s: %s" % (type(e).__name__, e))
        return report

    report["macho"] = analyze_macho(exe, max_text_bytes=max_text_bytes)
    report["macho"]["source"] = csrc
    # An intentionally unsupported input, to show graceful failure.
    bad = os.path.join(work, "not_a_macho.bin")
    with open(bad, "wb") as f:
        f.write(b"NOT-A-MACHO\x00\x01\x02\x03")
    report["unsupported_demo"] = analyze_macho(bad)
    trunc = os.path.join(work, "truncated.macho")
    with open(exe, "rb") as f:
        head = f.read(400)
    with open(trunc, "wb") as f:
        f.write(head)
    report["truncated_demo"] = analyze_macho(trunc)
    return report


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------
def _unique_path(path):
    """Return `path`, or `path` with a numeric suffix if it already exists."""
    if not os.path.exists(path):
        return path
    root, ext = os.path.splitext(path)
    n = 1
    while True:
        cand = "%s_%d%s" % (root, n, ext)
        if not os.path.exists(cand):
            return cand
        n += 1


def _write_reports(report, out_dir, tag):
    """Write JSON + Markdown reports.  Never overwrites an existing report: a
    numeric suffix is appended until a free name is found."""
    os.makedirs(out_dir, exist_ok=True)
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = "angr_diag_%s%s" % (tag + "_" if tag else "", ts)
    jpath = os.path.join(out_dir, stem + ".json")
    mpath = os.path.join(out_dir, stem + ".md")
    n = 1
    while os.path.exists(jpath) or os.path.exists(mpath):
        jpath = os.path.join(out_dir, "%s_%d.json" % (stem, n))
        mpath = os.path.join(out_dir, "%s_%d.md" % (stem, n))
        n += 1
    with open(jpath, "w") as f:
        json.dump(report, f, indent=1, default=str)
    with open(mpath, "w") as f:
        f.write(render_markdown(report))
    return jpath, mpath


def render_markdown(report):
    # A single Mach-O/blob record is not wrapped in the aggregate report shape;
    # normalise it so it renders instead of producing an empty document.
    if report.get("kind") == "macho":
        report = {"when": report.get("when", ""), "macho": report}
    elif report.get("kind") == "blob":
        report = {"when": report.get("when", ""), "blobs": [report]}
    L = []
    L.append("# angr diagnostic report")
    L.append("")
    L.append("Generated: %s" % report.get("when", ""))
    env = report.get("env")
    if env:
        L.append("")
        L.append("## Environment")
        L.append("")
        L.append("- interpreter: `%s`" % env.get("executable"))
        L.append("- python: %s" % env.get("python"))
        L.append("- versions: `%s`" % json.dumps(env.get("versions")))
        L.append("- capabilities: `%s`" % json.dumps(env.get("capabilities")))
        L.append("- import OK: %s" % env.get("ok"))
        if env.get("import_errors"):
            L.append("- import errors: `%s`" % json.dumps(env["import_errors"]))
    if report.get("notes"):
        L.append("")
        L.append("## Notes / limitations")
        L.append("")
        for n in report["notes"]:
            L.append("- %s" % n)

    for key in ("blobs",):
        for b in report.get(key, []) or []:
            L.append("")
            L.append("## blob `%s` (base %#x, %d bytes)"
                     % (b.get("label"), b.get("base", 0), b.get("length_bytes", 0)))
            L.append("")
            cc = b.get("cross_check", {})
            L.append("- cross-check verdict: **%s**" % cc.get("verdict"))
            L.append("- capstone=%s pyvex=%s  (pyvex jumpkind=%s)"
                     % (cc.get("capstone_count"), cc.get("pyvex_count"),
                        cc.get("pyvex_jumpkind")))
            if cc.get("first_mismatch"):
                L.append("- first mismatch: `%s`" % json.dumps(cc["first_mismatch"]))
            if cc.get("capstone_only_tail"):
                L.append("- capstone-only tail (beyond pyvex block end): %d insn"
                         % cc["capstone_only_tail"])
            if b.get("notes"):
                for n in b["notes"]:
                    L.append("- note: %s" % n)
    for key in ("macho", "unsupported_demo", "truncated_demo"):
        m = report.get(key)
        if not m:
            continue
        L.append("")
        L.append("## %s — `%s`" % (key, m.get("path")))
        L.append("")
        if m.get("error"):
            e = m["error"]
            sniff = (m.get("load") or {}).get("sniff") or {}
            L.append("- **did NOT load** (%s at %s): %s"
                     % (e.get("type"), e.get("stage"), e.get("message")))
            if e.get("cause"):
                L.append("- classification: %s" % e["cause"])
            if sniff:
                L.append("- sniff: kind=%s filetype=%s cputype=%s note=%s"
                         % (sniff.get("kind"), sniff.get("filetype_name"),
                            sniff.get("cputype"), sniff.get("note")))
        else:
            li = m.get("load", {})
            entry = li.get("entry")
            entry_s = ("%#x" % entry) if isinstance(entry, int) else entry
            L.append("- loaded: arch=%s bits=%s entry=%s backend=%s PIE=%s"
                     % (li.get("angr_arch"), li.get("angr_bits"),
                        entry_s, li.get("backend"), li.get("pic")))
            sn = li.get("sniff") or {}
            if sn:
                L.append("- sniff: kind=%s filetype=%s cpu=%s"
                         % (sn.get("kind"), sn.get("filetype_name"), sn.get("cpu")))
                if sn.get("note"):
                    L.append("- note: %s" % sn["note"])
            L.append("- sections: %s" % ", ".join(
                "%s@%#x" % (s["name"], s["vaddr"]) for s in li.get("sections", [])))
            if li.get("named_symbols"):
                L.append("- named symbols: `%s`" % json.dumps(li["named_symbols"]))
            tc = m.get("text_cross_check")
            if tc:
                vex_n = tc.get("vex_instructions", tc.get("pyvex_count"))
                L.append("- text cross-check (%s @ %#x): **%s** (cap=%s vex=%s%s)"
                         % (m.get("text_section", {}).get("name"),
                            m.get("text_section", {}).get("base"),
                            tc.get("verdict"), tc.get("capstone_count"), vex_n,
                            "" if "vex_blocks" not in tc else ", %d VEX blocks, %d bytes"
                            % (tc["vex_blocks"], tc["covered_bytes"])))
                if tc.get("first_mismatch"):
                    L.append("- MISMATCH: `%s`" % json.dumps(tc["first_mismatch"]))
                if tc.get("stopped_at"):
                    L.append("- VEX walk stopped at `%s`" % json.dumps(tc["stopped_at"]))
            if li.get("cle_notes"):
                L.append("- CLE loader notes: %s" % "; ".join(li["cle_notes"]))
    L.append("")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _cmd_verify(args):
    env = check_env()
    print(json.dumps(env, indent=1))
    if args.json:
        with open(args.json, "w") as f:
            json.dump(env, f, indent=1)
    return 0 if env["ok"] else 1


def _cmd_bytes(args):
    code = bytes.fromhex(args.hex.replace(" ", "").replace(":", ""))
    rec = analyze_blob(code, args.base, args.arch, label="cli-bytes")
    path = args.json or _unique_path(os.path.join(
        RESULTS, "angr_diag_cli_bytes_%s.json"
        % _dt.datetime.now().strftime("%Y%m%d_%H%M%S")))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(rec, f, indent=1, default=str)
    _print_blob(rec)
    print("\n[json %s]" % path)
    return 0


def _cmd_blob(args):
    with open(args.path, "rb") as f:
        data = f.read(args.size or 256)
    rec = analyze_blob(data, args.base, args.arch, label=os.path.basename(args.path))
    _emit(rec, args, tag="blob")
    _print_blob(rec)
    return 0


def _cmd_macho(args):
    rec = analyze_macho(args.path, arch=args.arch, base=args.base,
                        max_text_bytes=args.text_bytes)
    _emit(rec, args, tag="macho")
    _print_macho(rec)
    return 0 if not rec.get("error") else 3


def _cmd_selftest(args):
    out_dir = args.out or os.path.join(RESULTS)
    report = run_selftest(out_dir, max_text_bytes=args.text_bytes)
    jpath, mpath = _write_reports(report, out_dir, tag="selftest")
    report["_json"] = jpath
    report["_md"] = mpath
    print(json.dumps({"ok": report["env"]["ok"],
                      "blobs": [(b["label"], b["cross_check"]["verdict"])
                                for b in report["blobs"]],
                      "macho": (report.get("macho") or {}).get("load", {}).get("angr_arch"),
                      "unsupported": (report.get("unsupported_demo") or {}).get("error", {}).get("type"),
                      "truncated": (report.get("truncated_demo") or {}).get("error", {}).get("type"),
                      "json": jpath, "md": mpath}, indent=1))
    return 0


def _emit(rec, args, tag):
    if getattr(args, "no_report", False):
        return
    jpath, mpath = _write_reports(rec, args.out or RESULTS, tag=tag)
    print("[report %s ; %s]" % (jpath, mpath))


def _print_blob(rec):
    print("base=%#x  len=%d  sha256=%s" % (rec["base"], rec["length_bytes"], rec["sha256"][:16]))
    cc = rec["cross_check"]
    print("cross-check: %s  capstone=%d  pyvex=%d  jumpkind=%s"
          % (cc["verdict"], cc["capstone_count"], cc["pyvex_count"], cc["pyvex_jumpkind"]))
    if cc.get("first_mismatch"):
        print("  first mismatch:", json.dumps(cc["first_mismatch"]))
    for a, s, m, o in rec["capstone"]["rows"][:12]:
        print("  %#x  %-6s %s %s" % (a, m, o, "" if s == 4 else "(%d B)" % s))


def _print_macho(rec):
    if rec.get("error"):
        e = rec["error"]
        print("DID NOT LOAD: %s at %s: %s" % (e.get("type"), e.get("stage"), e.get("message")))
        if e.get("cause"):
            print("  classification:", e["cause"])
        sniff = (rec.get("load") or {}).get("sniff") or {}
        if sniff:
            print("  sniff: kind=%s filetype=%s cputype=%s"
                  % (sniff.get("kind"), sniff.get("filetype_name"), sniff.get("cputype")))
            if sniff.get("note"):
                print("  note:", sniff["note"])
        return
    li = rec["load"]
    print("loaded arch=%s entry=%#x backend=%s segments=%d"
          % (li["angr_arch"], li["entry"], li["backend"], li["segments"]))
    print("sniff:", json.dumps(li.get("sniff")))
    ts = rec.get("text_section", {})
    tc = rec.get("text_cross_check")
    if tc:
        print("text %s @ %#x: cross-check=%s cap=%d vex=%d blocks=%s covered=%sB"
              % (ts.get("name"), ts.get("base", 0), tc["verdict"],
                 tc["capstone_count"], tc.get("vex_instructions", tc.get("pyvex_count", 0)),
                 tc.get("vex_blocks"), tc.get("covered_bytes")))
        if tc.get("first_mismatch"):
            print("  MISMATCH:", json.dumps(tc["first_mismatch"]))
        if tc.get("stopped_at"):
            print("  VEX walk stopped:", json.dumps(tc["stopped_at"]))


def build_parser():
    p = argparse.ArgumentParser(
        prog="angr_diag.py",
        description="Read-only angr diagnostic wrapper (optional tool). "
                    "Run with an interpreter that has angr 10.x installed.")
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("verify", help="report angr/archinfo imports and versions")
    v.add_argument("--json")
    v.set_defaults(func=_cmd_verify)

    m = sub.add_parser("macho", help="load a Mach-O (or other binary) and report")
    m.add_argument("path")
    m.add_argument("--arch", default=None)
    m.add_argument("--base", type=lambda s: int(s, 0), default=None)
    m.add_argument("--text-bytes", type=int, default=256)
    m.add_argument("--out", default=None)
    m.add_argument("--no-report", action="store_true")
    m.set_defaults(func=_cmd_macho)

    b = sub.add_parser("blob", help="analyse a raw ARM64 code blob")
    b.add_argument("path")
    b.add_argument("--base", type=lambda s: int(s, 0), default=0x1000)
    b.add_argument("--size", type=int, default=256)
    b.add_argument("--arch", default="aarch64")
    b.add_argument("--out", default=None)
    b.add_argument("--no-report", action="store_true")
    b.set_defaults(func=_cmd_blob)

    y = sub.add_parser("bytes", help="analyse inline hex ARM64 bytes")
    y.add_argument("hex")
    y.add_argument("--base", type=lambda s: int(s, 0), default=0x1000)
    y.add_argument("--arch", default="aarch64")
    y.add_argument("--json", default=None)
    y.set_defaults(func=_cmd_bytes)

    s = sub.add_parser("selftest", help="built-in ARM64 samples + harmless Mach-O demo")
    s.add_argument("--out", default=None)
    s.add_argument("--text-bytes", type=int, default=256)
    s.set_defaults(func=_cmd_selftest)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
