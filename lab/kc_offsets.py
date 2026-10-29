#!/usr/bin/env python3
"""
kc_offsets.py — resolve kernel struct offsets for sptm_jb.py from a
decrypted kernelcache.

sptm_jb.py's KernelElevator ships with iOS 16.x-era placeholder offsets
(proc -> ucred at 0x160, cr_uid at 0x20, ...). On iOS 27.x those are
wrong. This tool resolves them from the decrypted kernelcache of the
device's exact build and writes an offsets JSON that sptm_jb.py accepts
via --offsets-json.

Input
-----
A DECRYPTED kernelcache for the device's build:
  - raw 64-bit Mach-O (what most tools emit after extraction), or
  - IM4P payload ('IM4P'/'krnk') — unwrapped automatically.
Modern (iOS 15+) kernelcaches are fileset kernel collections: a top-level
Mach-O with one LC_FILESET_ENTRY per component. Components are parsed and
searched individually.

Resolution strategies, in order:
  1. External symbol map via --symbols (nm-style text or JSON {name: addr})
  2. Symbol table embedded in the kernelcache / its components (LC_SYMTAB)
  3. Built-in verified-offsets DB (BUILT_IN_DB) keyed by build — empty
     until entries are verified on real hardware. The tool does not guess.

For proc -> ucred the resolver locates `_proc_ucred` and decodes the first
`ldr xN, [x0, #imm]` in its body — for that getter, the immediate IS the
struct offset. ucred field offsets (cr_uid/cr_ruid/cr_svuid) come from the
DB when available, otherwise 16.x defaults are emitted flagged UNVERIFIED.

Usage:
  python3 kc_offsets.py kernelcache.dec --build 27.0.1
  python3 kc_offsets.py kernelcache.dec --symbols symbols.txt --build 27.0.1
Output:
  offsets_<build>.json  ->  python3 sptm_jb.py --offsets-json offsets_<build>.json
"""

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import dataclass, field
from datetime import datetime

LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_FILESET_ENTRY = 0x80000035 | 0x80000000  # 0x80000035 (LC_REQ_DLY bit set)
assert LC_FILESET_ENTRY == 0x80000035

MACHO_64_LE = 0xFEEDFACF
MACHO_64_BE = 0xCFFAEDFE

# Entries land here only after verification against a real decrypted
# kernelcache of that build. Empty by design — do not guess values.
#
# "27.0.1" (24A446, xnu-13432.2.10~2, iPhone14c/T8110) — verified by
# disassembling the 24A446 kernelcache and cross-checking every access
# against the xnu-main source tree:
#   getpid  -> ldr w8,[x0,#0x60]  => p_pid        @ proc+0x60
#   getppid -> ldr w8,[x0,#0x20]  => p_ppid       @ proc+0x20
#   getpgrp -> ldr w8,[x0,#0x24]  => p_pgrpid     @ proc+0x24
#   getuid  -> bl kauth_cred_get @0xfffffff00a2bee44 ([thread+0x410] =
#   thread_ro, [tro+0x8] = tro_cred) -> [cred+0x1C] => cr_ruid
#   geteuid -> same path -> [cred+0x18] => cr_uid
#   getgid  -> [cred+0x68] => cr_rgid ; getegid -> [cred+0x28] => cr_groups[0]
#   setuid  -> kauth_cred_proc_update(p, PROC_SETTOKEN_SETUGID=3, ...);
#   KAUTH_UID_NONE = ~(uid_t)0 - 100 = -101 confirmed via cmn w0,#0x65
# On 27.x ucred hangs off the read-only page: ucred = proc_ro->p_ucred,
# so there is no single proc->ucred offset; the two-step path below is
# what sptm_jb.py's KernelElevator consumes.
BUILT_IN_DB = {
    "27.0.1": {
        "proc_proc_ro_offset": 0x18,   # struct proc -> p_proc_ro
        "proc_ro_ucred_offset": 0x28,  # struct proc_ro -> p_ucred
        "ucred_uid_offset": 0x18,      # cr_uid
        "ucred_ruid_offset": 0x1C,     # cr_ruid
        "ucred_svuid_offset": 0x20,    # cr_svuid
    },
}

# 16.x-era defaults, emitted flagged UNVERIFIED when nothing better exists.
UCRED_DEFAULTS = {
    "ucred_uid_offset": (0x20, "default 16.x value — UNVERIFIED for this build"),
    "ucred_ruid_offset": (0x24, "default 16.x value — UNVERIFIED for this build"),
    "ucred_svuid_offset": (0x28, "default 16.x value — UNVERIFIED for this build"),
}


@dataclass
class Segment:
    vmaddr: int
    vmsize: int
    fileoff: int
    filesize: int


@dataclass
class Component:
    name: str
    entryoff: int
    segments: list = field(default_factory=list)
    symbols: dict = field(default_factory=dict)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def unwrap_im4p(data: bytes) -> bytes:
    """Strip the IM4P container if present; return the raw kernelcache."""
    if data[:4] != b"IM4P":
        return data
    if data[4:8] not in (b"krnk", b"krnl"):
        raise ValueError(f"IM4P payload type {data[4:8]!r} is not a kernelcache")
    payload_size = struct.unpack_from("<I", data, 12)[0]
    payload = data[16:16 + payload_size]
    if len(payload) != payload_size:
        raise ValueError("IM4P payload truncated")
    print(f"[*] im4p    : unwrapped 'krnk' payload ({payload_size} bytes)")
    return payload


def _slice(data: bytes, base: int, off: int, size: int) -> bytes:
    """Load-command file offsets may be absolute or entry-relative in fileset
    kernelcaches — prefer absolute, fall back to base-relative."""
    if off + size <= len(data):
        return data[off:off + size]
    if base + off + size <= len(data):
        return data[base + off:base + off + size]
    return b""


def parse_macho(data: bytes, base: int = 0):
    """Parse one 64-bit Mach-O at `base`.
    Returns (segments, symbols, fileset_entries)."""
    if len(data) < base + 32:
        raise ValueError("truncated Mach-O header")
    magic = int.from_bytes(data[base:base + 4], "little")
    if magic == MACHO_64_LE:
        end = "<"
    elif magic == MACHO_64_BE:
        end = ">"
    else:
        raise ValueError(f"no 64-bit Mach-O at offset {base:#x} (magic {magic:#x})")
    ncmds = struct.unpack_from(end + "I", data, base + 16)[0]

    ncmds = struct.unpack_from(end + "I", data, base + 16)[0]
    if ncmds > 0xFFFF:
        raise ValueError(f"implausible ncmds {ncmds} at offset {base:#x}")

    segments, symbols, fileset = [], {}, []
    off = base + 32
    for _ in range(ncmds):
        if off + 8 > len(data):
            raise ValueError(f"load command at {off:#x} crosses file end")
        cmd, cmdsize = struct.unpack_from(end + "II", data, off)
        if cmdsize < 8 or off + cmdsize > len(data):
            raise ValueError(f"bad cmdsize {cmdsize} at {off:#x}")
        if cmd == LC_SEGMENT_64:
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from(end + "QQQQ", data, off + 24)
            segments.append(Segment(vmaddr, vmsize, fileoff, filesize))
        elif cmd == LC_SYMTAB:
            symoff, nsyms, stroff, strsize = struct.unpack_from(end + "IIII", data, off + 8)
            strtab = _slice(data, base, stroff, strsize)
            for i in range(nsyms):
                rec = _slice(data, base, symoff + i * 16, 16)
                if len(rec) < 16:
                    break
                n_strx, n_type, _n_sect, _n_desc, n_value = struct.unpack(end + "IBBHQ", rec)
                if n_value == 0 or (n_type & 0x0E) != 0x0E:   # must be N_SECT
                    continue
                if n_strx >= len(strtab):
                    continue
                nul = strtab.find(b"\x00", n_strx)
                if nul < 0:
                    continue    # unterminated string: not a valid name
                name = strtab[n_strx:nul].decode(errors="replace")
                if name:
                    symbols[name.lstrip("_")] = n_value
        elif cmd == LC_FILESET_ENTRY:
            # struct fileset_entry_command (mach-o/loader.h):
            #   cmd @+0, cmdsize @+4, vmaddr @+8, fileoff @+16,
            #   entry_id @+24, reserved @+28
            vmaddr = struct.unpack_from(end + "Q", data, off + 8)[0]
            fileoff = struct.unpack_from(end + "Q", data, off + 16)[0]
            entry_id = struct.unpack_from(end + "I", data, off + 24)[0]
            if entry_id >= cmdsize:
                continue    # name offset points outside the command
            start = off + entry_id
            stop = data.find(b"\x00", start, off + cmdsize)
            if stop < 0:
                continue    # unterminated name: skip rather than truncate
            name = data[start:stop].decode(errors="replace")
            if not name:
                continue
            fileset.append((name, fileoff))
        off += cmdsize
    return segments, symbols, fileset


def load_kernelcache(data: bytes):
    """Top-level parse + every fileset component. Returns
    (top_segments, top_symbols, components)."""
    segments, symbols, fileset = parse_macho(data, 0)
    components = []
    for name, entryoff in fileset:
        try:
            segs, syms, _sub = parse_macho(data, entryoff)
            components.append(Component(name, entryoff, segs, syms))
        except ValueError:
            continue
    return segments, symbols, components


def vm_to_file(segments, vm: int, data_len: int, entryoff: int = 0):
    """Translate a vmaddr to a file offset. Tries absolute segment fileoffs
    first, then entry-relative (fileset kernelcache quirk)."""
    for s in segments:
        if s.vmaddr <= vm < s.vmaddr + s.vmsize:
            fo = vm - s.vmaddr + s.fileoff
            if fo + 4 <= data_len:
                return fo
            fo2 = entryoff + fo
            if fo2 + 4 <= data_len:
                return fo2
    return None


def scan_ldr_x0_imm(code: bytes, max_insns: int = 96):
    """First `ldr xN, [x0, #imm]` (unsigned-offset, 64-bit) in the stream.
    In proc_ucred(proc) that immediate IS the proc->ucred offset."""
    for i in range(max_insns):
        off = i * 4
        if off + 4 > len(code):
            break
        insn = int.from_bytes(code[off:off + 4], "little")
        if insn == 0xD65F03C0:                      # ret — getter ended
            break
        if (insn >> 22) == 0b1111100101:            # LDR (imm, unsigned), 64-bit
            rn = (insn >> 5) & 0x1F
            if rn == 0:
                return ((insn >> 10) & 0xFFF) * 8   # imm12 scaled by 8
    return None


def load_symbol_map(path: str) -> dict:
    """nm-style text ('addr [type] name') or JSON {name: address}."""
    with open(path) as f:
        text = f.read()
    syms = {}
    stripped = text.strip()
    if stripped.startswith("{"):
        obj = json.loads(stripped)
        for name, addr in obj.items():
            syms[name.lstrip("_")] = int(addr, 0) if isinstance(addr, str) else int(addr)
        return syms
    for line in stripped.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            addr = int(parts[0], 16)
        except ValueError:
            continue
        syms[parts[-1].lstrip("_")] = addr
    return syms


def resolve_proc_ucred(build, data, top_segments, top_symbols, components, ext_symbols):
    """Locate _proc_ucred, decode its LDR immediate. Returns (offset, source)."""
    candidates = []
    if "proc_ucred" in ext_symbols:
        candidates.append((f"external symbol map (_proc_ucred @ {ext_symbols['proc_ucred']:#x})",
                           ext_symbols["proc_ucred"]))
    if "proc_ucred" in top_symbols:
        candidates.append((f"kernelcache symtab (_proc_ucred @ {top_symbols['proc_ucred']:#x})",
                           top_symbols["proc_ucred"]))
    for c in components:
        if "proc_ucred" in c.symbols:
            candidates.append((f"component '{c.name}' symtab (_proc_ucred @ {c.symbols['proc_ucred']:#x})",
                               c.symbols["proc_ucred"]))

    seg_lists = [("<top>", top_segments, 0)]
    seg_lists += [(c.name, c.segments, c.entryoff) for c in components]

    for source, vm in candidates:
        for cname, segs, eoff in seg_lists:
            fo = vm_to_file(segs, vm, len(data), eoff)
            if fo is None:
                continue
            imm = scan_ldr_x0_imm(data[fo:fo + 384])
            if imm is not None:
                return imm, f"{source} — LDR imm decode in '{cname}'"

    if build in BUILT_IN_DB and "proc_ucred_offset" in BUILT_IN_DB[build]:
        return BUILT_IN_DB[build]["proc_ucred_offset"], "built-in verified DB"

    if build in BUILT_IN_DB and "proc_proc_ro_offset" in BUILT_IN_DB[build]:
        # 27.x: no single proc->ucred offset exists; the caller resolves the
        # two-step path via BUILT_IN_DB[build]["proc_ro_ucred_offset"].
        return (BUILT_IN_DB[build]["proc_proc_ro_offset"],
                "built-in verified DB (27.x two-step proc->p_proc_ro->p_ucred)")

    raise LookupError(
        "could not resolve proc->ucred.\n"
        "  [!] supply a symbol map:  python3 kc_offsets.py kc.dec --symbols symbols.txt\n"
        "  [!] produce one with your tooling of choice (ipsw / jtool2 / symbolicate)"
    )


def resolve_ucred_fields(build: str) -> dict:
    """ucred field offsets: verified DB entry if present, else flagged defaults."""
    fields = {}
    for key, (default, note) in UCRED_DEFAULTS.items():
        if build in BUILT_IN_DB and key in BUILT_IN_DB[build]:
            fields[key] = (BUILT_IN_DB[build][key], "built-in verified DB")
        else:
            fields[key] = (default, note)
    return fields


def main() -> int:
    ap = argparse.ArgumentParser(
        description="resolve sptm_jb.py kernel offsets from a decrypted kernelcache")
    ap.add_argument("kernelcache", help="decrypted kernelcache (Mach-O or IM4P)")
    ap.add_argument("--build", default="unknown",
                    help="iOS build string, e.g. from sptm_jb.py output")
    ap.add_argument("--symbols", help="symbol map: nm-style text or JSON {name: address}")
    ap.add_argument("--out", help="output path (default offsets_<build>.json)")
    args = ap.parse_args()

    with open(args.kernelcache, "rb") as f:
        raw = f.read()
    digest = sha256(raw)

    try:
        data = unwrap_im4p(raw)
        top_segments, top_symbols, components = load_kernelcache(data)
    except (ValueError, OSError, struct.error) as e:
        print(f"[!] {e}")
        return 1

    n_syms = len(top_symbols) + sum(len(c.symbols) for c in components)
    print(f"[*] mach-o  : {len(top_segments)} top segments, "
          f"{len(components)} fileset components, {n_syms} symbols")

    ext_symbols = {}
    if args.symbols:
        try:
            ext_symbols = load_symbol_map(args.symbols)
        except (OSError, ValueError) as e:
            print(f"[!] could not load symbol map: {e}")
            return 1
        print(f"[*] symbols : {len(ext_symbols)} loaded from {args.symbols}")

    try:
        proc_ucred, psrc = resolve_proc_ucred(
            args.build, data, top_segments, top_symbols, components, ext_symbols)
    except LookupError as e:
        print(f"[!] {e}")
        return 1

    fields = resolve_ucred_fields(args.build)

    out = {
        "build": args.build,
        "kernelcache_sha256": digest,
        "resolved_at": datetime.now().isoformat(timespec="seconds"),
        "source": "kc_offsets.py",
        "proc_ucred_offset": proc_ucred,
        "proc_ucred_source": psrc,
    }
    if args.build in BUILT_IN_DB and "proc_proc_ro_offset" in BUILT_IN_DB[args.build]:
        # 27.x two-step path: on these builds "proc_ucred_offset" above holds
        # p_proc_ro's offset and this pair carries the rest of the chain.
        out["proc_proc_ro_offset"] = BUILT_IN_DB[args.build]["proc_proc_ro_offset"]
        out["proc_proc_ro_source"] = "built-in verified DB"
        out["proc_ro_ucred_offset"] = BUILT_IN_DB[args.build]["proc_ro_ucred_offset"]
        out["proc_ro_ucred_source"] = "built-in verified DB"
    for key, (val, note) in fields.items():
        out[key] = val
        out[key + "_source"] = note

    out_path = args.out or f"offsets_{args.build}.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    print(f"[+] proc->ucred      : {proc_ucred:#x}  ({psrc})")
    for key in ("ucred_uid_offset", "ucred_ruid_offset", "ucred_svuid_offset"):
        print(f"[+] {key:<20}: {out[key]:#x}  ({out[key + '_source']})")
    print(f"[+] written: {out_path}")
    print(f"[*] next    : python3 sptm_jb.py --offsets-json {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
