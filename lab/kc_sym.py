#!/usr/bin/env python3
"""Symbol resolution for the iOS 27.2 kernelcache (lab/kc/kernel.decompressed).

HONEST PARSER (fixes the previous version, which walked raw bytes at
LC_SYMTAB.symoff with a string-offset heuristic and happily 'parsed'
encoded data as nlist_64 entries — producing a garbage symbol table).

Observed kernelcache layout, verified against the file [O]:

  - All 257 LC_FILESET_ENTRY kexts share one identical LC_SYMTAB:
        symoff = 0x4044000, nsyms = 0, stroff = 0x40ab420, strsize = 1
  - __LINKEDIT [0x3ff8000, 0x40b0000) contains:
      [0x3ff8000,  0x4040de8)  bplist: KPI symbol sets (9 sets,
                                "WeakRefFallbackSymbol" = _gOSKextUnresolved)
      [0x4040de8, 0x4044000)   zero padding
      [0x4044000, 0x407f729]    non-nlist data (see
                                lab/kc_sym_decompress.py — format is not
                                zlib/deflate/LZFSE/LZ4/LZMA at any
                                alignment; region is *consistent with* an
                                encoded symbol format, per region analysis)
      [0x40ab420, 0x40ab421)   the 1-byte string table (strsize=1: just NUL)
      [0x40ac000, 0x40ac4c2)   LC_DYLD_CHAINED_FIXUPS data

Because nsyms == 0, the Mach-O declares NO symbol-table entries. NOTE:
nsyms == 0 by itself does not PROVE the data at symoff is an encoded
symbol table; that conclusion comes from the region analysis in
lab/kc_sym_decompress.py / lab/kc_sym_blob_stats.py and from successful
symbolication via `ipsw kernel symbolicate` (see lab/tmp_work/kcsym.json).
This tool only reports what the metadata says and never invents symbols.

Validation performed before anything is reported as a symbol:
  - Mach-O magic, header, ncmds, and every load command are bounds-checked
    against the file size;
  - LC_FILESET_ENTRY: entry-id offsets are validated, and entry names must
    be NUL-terminated inside the command (malformed or unterminated
    strings are rejected, not silently truncated);
  - LC_SYMTAB: symbol-table and string-table regions must lie inside the
    file; every nlist string offset must address a NUL-terminated,
    non-empty string inside the declared string table.

Usage:
    python3 lab/kc_sym.py                # verify + report symtab state
    python3 lab/kc_sym.py <vmaddr> ...    # symbolicate addresses

Address symbolication works only when a component (fileset entry)
declares nsyms > 0 and its symoff/stroff regions parse as real
nlist_64/str data; otherwise addresses are reported as unresolved.
"""
import argparse
import struct
import sys

KC_PATH = "lab/kc/kernel.decompressed"

LC_SYMTAB = 0x2
LC_FILESET_ENTRY = 0x80000035


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


def load(path=KC_PATH):
    return open(path, "rb").read()


def load_commands(data, header_off=0):
    """Yield (cmd, cmd_off) for the Mach-O at header_off.
    Bounds-checks the header and every load command against the file."""
    if header_off < 0 or header_off + 32 > len(data):
        raise ValueError(f"Mach-O header at {header_off:#x} outside file")
    magic = u32(data, header_off)
    if magic not in (0xFEEDFACF, 0xCFFAEDFE):
        raise ValueError(f"bad Mach-O magic {magic:#x} at {header_off:#x}")
    ncmds = u32(data, header_off + 16)
    if ncmds > 0xFFFF:
        raise ValueError(f"implausible ncmds {ncmds} at {header_off:#x}")
    off = header_off + 32
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if size < 8:
            raise ValueError(f"bad cmdsize {size} at {off}")
        if off + size > len(data):
            raise ValueError(
                f"load command at {off:#x} (cmd {cmd:#x}, size {size}) "
                f"crosses file end")
        yield cmd, off
        off += size


def fileset_entries(data):
    """Return [(fileoff, vmaddr, name)] for all LC_FILESET_ENTRYs."""
    out = []
    for cmd, off in load_commands(data, 0):
        if cmd != LC_FILESET_ENTRY:
            continue
        cmdsize = u32(data, off + 4)
        if cmdsize < 32:
            raise ValueError(f"short fileset entry at {off:#x}")
        vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
        if entry_id >= cmdsize:
            raise ValueError(
                f"fileset entry at {off:#x}: entry-id offset {entry_id:#x} "
                f"points outside the command")
        end = data.find(b"\x00", off + entry_id, off + cmdsize)
        if end < 0:
            raise ValueError(
                f"fileset entry at {off:#x}: unterminated entry name "
                f"(no NUL before command end)")
        name = data[off + entry_id: end].decode("utf-8", "strict")
        if not name:
            raise ValueError(f"fileset entry at {off:#x}: empty entry name")
        out.append((fileoff, vmaddr, name))
    return out


def read_symtab(data, header_off):
    """Parse one component's LC_SYMTAB into ({name: value}, meta).

    Honors nsyms/strsize exactly. Every nlist's string offset is
    bounds-checked against the string table before use. Returns None
    if the component has no LC_SYMTAB.
    """
    for cmd, off in load_commands(data, header_off):
        if cmd != LC_SYMTAB:
            continue
        symoff = u32(data, off + 8)
        nsyms = u32(data, off + 12)
        stroff = u32(data, off + 16)
        strsize = u32(data, off + 20)
        meta = {"symoff": symoff, "nsyms": nsyms,
                "stroff": stroff, "strsize": strsize}
        syms = {}
        if nsyms == 0:
            return {}, meta
        if strsize == 0:
            raise ValueError(
                f"symtab at {symoff:#x}: nsyms={nsyms} but strsize=0")
        if symoff + 16 * nsyms > len(data) or stroff + strsize > len(data):
            raise ValueError(
                f"symtab at {symoff:#x} (nsyms={nsyms}) is out of bounds")
        for i in range(nsyms):
            so = symoff + i * 16
            strx = u32(data, so)
            value = u64(data, so + 8)
            if strx >= strsize:
                raise ValueError(
                    f"symbol {i}: string offset {strx} >= strsize "
                    f"{strsize} — region is not a raw nlist array at "
                    f"{symoff:#x}")
            end = data.find(b"\x00", stroff + strx, stroff + strsize)
            if end < 0:
                raise ValueError(
                    f"symbol {i} at {so:#x}: string is not NUL-terminated "
                    f"inside the string table — region is not a raw nlist "
                    f"array at {symoff:#x}")
            name = data[stroff + strx: end].decode("utf-8", "strict")
            if not name:
                raise ValueError(
                    f"symbol {i} at {so:#x}: empty string in string table "
                    f"— region is not a raw nlist array at {symoff:#x}")
            syms[name] = value
        return syms, meta
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="KC symtab tool (see docstring)")
    ap.add_argument("vmaddr", nargs="*", help="VM addresses to symbolicate")
    ap.add_argument("--kc", default=KC_PATH)
    args = ap.parse_args()

    data = load(args.kc)
    print(f"kernelcache: {args.kc} ({len(data):#x} bytes)")

    # Verify every component's LC_SYMTAB and collect real symbols.
    components = {}
    totals = {"n_comps": 0, "n_syms": 0}
    for koff, _vm, name in fileset_entries(data):
        try:
            syms, meta = read_symtab(data, koff)
        except ValueError as e:
            print(f"[!] {name}: {e}")
        else:
            components[name] = (syms, meta)
            totals["n_comps"] += 1
            totals["n_syms"] += len(syms)
        if len(components) == 1 and not args.vmaddr:
            m = components.get(name)
            if m and m[1]["nsyms"] == 0:
                print(f"[i] {name}: nsyms=0, strsize={m[1]['strsize']} "
                      f"(shared LC_SYMTAB; symbol data at symoff is "
                      f"consistent with an encoded format)")
    if not args.vmaddr:
        print(f"[*] {totals['n_comps']} components, "
              f"{totals['n_syms']} raw nlist symbols")
        if totals["n_syms"] == 0:
            print("[i] no component declares raw nlist symbols; the data "
                  "at symoff is consistent with an encoded format "
                  "(hypothesis — see lab/kc_sym_decompress.py)")
        return 0

    # Symbolicate requested addresses across all components.
    any_resolved = False
    for want in args.vmaddr:
        want = int(want, 0)
        best = None
        for name, comp in components.items():
            syms, _ = comp
            candidates = [(v, n) for n, v in syms.items() if v <= want]
            if candidates:
                v, n = max(candidates)
                if best is None or v > best[0]:
                    best = (v, n, name)
        if best:
            any_resolved = True
            v, n, name = best
            print(f"{want:#x} = {n} + {want - v:#x} ({name})")
        else:
            print(f"{want:#x}: <unresolved — no raw symbols in this "
                  f"kernelcache; see lab/kc_sym_decompress.py>")
    return 0 if any_resolved else 1


if __name__ == "__main__":
    sys.exit(main())

