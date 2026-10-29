#!/usr/bin/env python3
"""Standard-library Mach-O metadata / symbol inventory (README §2).

For every input image this tool records, without executing anything:

  * Mach-O magic, CPU type/subtype, file type, flags, ncmds/sizeofcmds;
  * every segment's name, VM address range, file range and permissions;
  * every section's name, address, size and file offset;
  * the UUID load command;
  * symbol-table and string-table counts (nsyms/strsize from LC_SYMTAB)
    plus the symbol names, bounds-checked against strsize;
  * "candidate" symbols — names matching the review vocabulary — and
    embedded strings matching that vocabulary.

A symbol-name match is only a LOCATOR HINT: it does not establish that a
matching function is reached on any particular path (METHODOLOGY §1).

Usage:
    python3 lab/macho_metadata.py <mach-o> [<mach-o> ...] \
        --output results/macho-metadata.json \
        --markdown results/macho-metadata.md
"""
import argparse
import hashlib
import json
import re
import struct
import sys
import time
from pathlib import Path

REVIEW_VOCABULARY = ("dart", "gmmu", "retype", "retyping", "drain",
                    "bypass", "t8110")

LC_SEGMENT_64 = 0x19
LC_SYMTAB = 0x2
LC_UUID = 0x1b
MAGIC_LE64 = 0xFEEDFACF            # MH_MAGIC_64


def scan_strings(data, min_len, max_len):
    """Yield printable ASCII strings of length min_len..max_len."""
    for m in re.finditer(rb"[\x20-\x7e]{%d,%d}" % (min_len, max_len), data):
        yield m.start(), m.group().decode("ascii")


def analyze(path):
    data = Path(path).read_bytes()
    info = {"path": path, "size": len(data)}

    magic, cputype, cpusub, filetype, ncmds, sizeofcmds, flags = \
        struct.unpack_from("<7I", data, 0)
    if magic not in (MAGIC_LE64, 0xCFFAEDFE, 0xBEBAFECA):
        raise ValueError(f"{path}: not a little-endian 64-bit Mach-O "
                         f"(magic {magic:#x})")
    info.update({
        "magic": f"{magic:#x}",
        "cputype": cputype,
        "cpusubtype": cpusub,
        "arm64e": (cputype == 0x0100000C and (cpusub & 0x80000000)
                   and (cpusub & 0xFF) == 0x02),
        "filetype": f"{filetype}",
        "ncmds": ncmds,
        "sizeofcmds": sizeofcmds,
        "flags": f"{flags:#x}",
    })

    info["segments"] = []
    info["sections"] = []
    info["load_commands"] = []
    uuid = None
    symtab = None
    off = 32
    for idx in range(ncmds):
        if off + 8 > len(data):
            info["load_commands"].append({"index": idx, "offset": off,
                                           "error": "beyond EOF"})
            break
        cmd, size = struct.unpack_from("<II", data, off)
        entry = {"index": idx, "offset": off, "cmd": cmd, "cmdsize": size}
        if cmd == LC_SEGMENT_64:
            segname = data[off + 8: off + 24].rstrip(b"\x00").decode()
            vmaddr, vmsize = struct.unpack_from("<QQ", data, off + 24)
            fileoff, filesize = struct.unpack_from("<QQ", data, off + 40)
            maxprot, initprot = struct.unpack_from("<II", data, off + 56)
            nsects = struct.unpack_from("<I", data, off + 64)[0]
            entry["segment"] = segname
            info["segments"].append({
                "name": segname, "vmaddr": vmaddr, "vmsize": vmsize,
                "fileoff": fileoff, "filesize": filesize,
                "maxprot": maxprot, "initprot": initprot})
            soff = off + 72
            for _ in range(nsects):
                sname = data[soff: soff + 16].rstrip(b"\x00").decode(
                    "utf-8", "replace")
                if sname:
                    # Sections go to their own list: `segments` holds one
                    # record per LC_SEGMENT_64 (that segment's VM/file range
                    # and protections only). Mixing the two in one array
                    # conflated a segment's VM region with a section's
                    # offset, which the docstring promises to keep separate.
                    info["sections"].append({
                        "name": f"{segname}/{sname}",
                        "addr": struct.unpack_from("<Q", data, soff + 32)[0],
                        "size": struct.unpack_from("<Q", data, soff + 40)[0],
                        "offset": struct.unpack_from("<I", data,
                                                      soff + 48)[0]})
                soff += 80
        elif cmd == LC_UUID:
            uuid = data[off + 8: off + 24].hex()
            entry["uuid"] = uuid
        elif cmd == LC_SYMTAB:
            symoff, nsyms, stroff, strsize = struct.unpack_from(
                "<4I", data, off + 8)
            symtab = {"symoff": symoff, "nsyms": nsyms,
                      "stroff": stroff, "strsize": strsize}
            entry.update(symtab)
        info["load_commands"].append(entry)
        off += size
    info["uuid"] = uuid
    info["symbol_table"] = symtab

    # Symbol names, bounds-checked against strsize.  A name is only
    # accepted when its NUL terminator lies inside the string table.
    symbol_names = []
    if symtab and 0 < symtab["nsyms"] < 1_000_000:
        symoff = symtab["symoff"]
        nsyms = symtab["nsyms"]
        stroff = symtab["stroff"]
        strsize = symtab["strsize"]
        for i in range(nsyms):
            off_ = symoff + 16 * i
            if off_ + 16 > len(data):
                break
            strx = struct.unpack_from("<I", data, off_)[0]
            if strx >= strsize:
                symbol_names.append((strx, None))   # out of bounds
                continue
            end = data.find(b"\x00", stroff + strx,
                            stroff + strsize)
            if end < 0:
                symbol_names.append((strx, None))
                continue
            symbol_names.append((strx, data[stroff + strx:end]
                                 .decode("utf-8", "replace")))
    info["symbol_count"] = len(symbol_names)
    info["symbol_names"] = [n for _, n in symbol_names if n]

    # Candidate symbols: names matching the review vocabulary.
    vocab_re = re.compile("|".join(map(re.escape, REVIEW_VOCABULARY)),
                          re.IGNORECASE)
    info["candidate_symbols"] = [
        (off_, name) for off_, name in symbol_names
        if name and vocab_re.search(name)]

    # Embedded strings matching the vocabulary.
    info["candidate_strings"] = [
        {"offset": off_, "text": text}
        for off_, text in scan_strings(data, 6, 64)
        if vocab_re.search(text)]

    return info


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(
        description="Standard-library Mach-O metadata / symbol inventory")
    ap.add_argument("images", nargs="+", help="input Mach-O images")
    ap.add_argument("--output", help="path for the JSON output")
    ap.add_argument("--markdown", help="path for the Markdown report")
    ap.add_argument("--max-strings", type=int, default=200,
                    help="maximum candidate strings recorded per image")
    args = ap.parse_args(argv)

    out = None
    md = None
    reports = []
    for path in args.images:
        try:
            info = analyze(path)
        except (ValueError, OSError, struct.error) as exc:
            print(f"[!] {path}: {exc}", file=sys.stderr)
            continue
        info["candidate_strings"] = info["candidate_strings"][
            :args.max_strings]
        reports.append(info)
        print(f"[+] {path}: {info['symbol_count']} symbols, "
              f"{len(info['candidate_symbols'])} candidates")

    if not reports:
        print("[!] no images analysed", file=sys.stderr)
        return 1

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(reports, indent=2))
        print(f"[+] wrote {out}")
    if args.markdown:
        md = Path(args.markdown)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(render_markdown(reports))
        print(f"[+] wrote {md}")
    if not args.output and not args.markdown:
        print(json.dumps(reports, indent=2))
    return 0


def render_markdown(reports):
    """Render the per-image reports as Markdown."""
    lines = ["# Mach-O metadata report", "",
             f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')}", ""]
    for info in reports:
        lines += ["---", "", f"## {info['path']}", "",
                 f"- size: {info['size']} bytes",
                 f"- cputype: `{info['cputype']:#x}` "
                 f"(arm64e: {info['arm64e']})",
                 f"- ncmds: {info['ncmds']}",
                 f"- UUID: `{info.get('uuid', 'n/a')}`",
                 f"- symbols: {info['symbol_count']}"]
        symtab = info["symbol_table"]
        if symtab:
            lines.append(f"- symbol table: {symtab['nsyms']} symbols, "
                         f"strsize {symtab['strsize']} "
                         f"(fileoff {symtab['symoff']:#x})")
        if info["candidate_symbols"]:
            lines.append("")
            lines.append("### Candidate symbols "
                         "(locator hints only — METHODOLOGY §1)")
            lines += [f"- `{name}` (strx {off_})"
                      for off_, name in info["candidate_symbols"]]
        lines.append("")
    lines += ["", "---", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
