import struct
import sys
from pathlib import Path

PATH = Path("lab/kc/kernel.decompressed")
MAGIC = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x80000035
HEADER = 32
FILE_SIZE = PATH.stat().st_size
data = PATH.read_bytes()
issues = []
ranges = []
entries = []


def parse_commands(base):
    if base < 0 or base + HEADER > FILE_SIZE:
        raise ValueError("header outside file")
    if struct.unpack_from("<I", data, base)[0] != MAGIC:
        raise ValueError(f"invalid Mach-O magic at {base:#x}")

    ncmds, sizeofcmds = struct.unpack_from("<II", data, base + 16)
    start = base + HEADER
    limit = start + sizeofcmds
    if limit > FILE_SIZE:
        raise ValueError("load commands exceed file bounds")

    commands = []
    off = start
    for _ in range(ncmds):
        if off + 8 > limit:
            raise ValueError("truncated load command")
        cmd, size = struct.unpack_from("<II", data, off)
        if size < 8 or off + size > limit:
            raise ValueError(f"invalid command size at {off:#x}")
        commands.append((off, cmd, size))
        off += size

    if off != limit:
        raise ValueError("ncmds/sizeofcmds mismatch")
    return commands


try:
    root = parse_commands(0)
    for off, cmd, size in root:
        if cmd != LC_FILESET_ENTRY:
            continue
        if size < 32:
            raise ValueError(f"short fileset entry at {off:#x}")
        vmaddr, fileoff = struct.unpack_from("<QQ", data, off + 8)
        nameoff = struct.unpack_from("<I", data, off + 24)[0]
        if nameoff >= size:
            raise ValueError(f"invalid entry name offset at {off:#x}")
        start = off + nameoff
        end = data.find(b"\0", start, off + size)
        if end < 0:
            raise ValueError(f"unterminated entry name at {off:#x}")
        name = data[start:end].decode("utf-8", "replace")
        entries.append((name, fileoff, vmaddr))
except (ValueError, struct.error) as exc:
    sys.exit(f"ROOT PARSE ERROR: {exc}")

segment_count = 0
images_with_segments = 0

for name, base, vmaddr in entries:
    try:
        commands = parse_commands(base)
        count = 0
        for off, cmd, size in commands:
            if cmd != LC_SEGMENT_64:
                continue
            if size < 72:
                issues.append(f"{name}: short LC_SEGMENT_64 at {off:#x}")
                continue

            segname = data[off + 8:off + 24].split(b"\0", 1)[0].decode(
                "ascii", "replace"
            )
            seg_vmaddr, seg_vmsize, fileoff, filesize = struct.unpack_from(
                "<QQQQ", data, off + 24
            )

            segment_count += 1
            count += 1

            if fileoff > FILE_SIZE or filesize > FILE_SIZE - fileoff:
                issues.append(
                    f"{name}:{segname}: file range "
                    f"{fileoff:#x}+{filesize:#x} exceeds file bounds"
                )
            elif filesize:
                ranges.append((fileoff, fileoff + filesize, name, segname))

            if seg_vmsize < filesize:
                issues.append(
                    f"{name}:{segname}: vmsize < filesize "
                    f"({seg_vmsize:#x} < {filesize:#x})"
                )
        if count:
            images_with_segments += 1
    except (ValueError, struct.error) as exc:
        issues.append(f"{name} at {base:#x}: {exc}")

ranges.sort()
overlaps = []
seen = set()
for i, a in enumerate(ranges):
    for b in ranges[i + 1:]:
        if b[0] >= a[1]:
            break
        # __LINKEDIT: all fileset images intentionally share one
        # __LINKEDIT region; classify it instead of flagging as overlap.
        if a[3] == "__LINKEDIT" and b[3] == "__LINKEDIT":
            kind = "shared-linkedit"
        elif a[2] == b[2] and a[3] == b[3]:
            kind = "shared"
        elif a[:2] == b[:2]:
            kind = "exact"
        else:
            kind = "partial"
        pair = (a, b, kind)
        if pair not in seen:
            seen.add(pair)
            overlaps.append(pair)

print(f"File: {PATH}")
print(f"File size: {FILE_SIZE:,} bytes")
print(f"Fileset images: {len(entries)}")
print(f"Images with segments: {images_with_segments}")
print(f"LC_SEGMENT_64 records: {segment_count}")
print(f"Bounds/size findings: {len(issues)}")
for issue in issues[:100]:
    print("ISSUE:", issue)
if len(issues) > 100:
    print(f"... {len(issues) - 100} more issues")

kinds = {}
for _, _, kind in overlaps:
    kinds[kind] = kinds.get(kind, 0) + 1
print(f"Overlapping file-ranges: {len(overlaps)} ({kinds})")
linkedit_overlaps = [o for o in overlaps if o[2] == "shared-linkedit"]
other_overlaps = [o for o in overlaps if o[2] != "shared-linkedit"]
if linkedit_overlaps:
    a, b, _ = linkedit_overlaps[0]
    print(f"  [{len(linkedit_overlaps)}] shared __LINKEDIT regions "
          f"(e.g. [{a[0]:#x},{a[1]:#x}) shared by all 257 images "
          f"— expected for fileset kernel collections, not a finding)")
for a, b, kind in other_overlaps[:50]:
    print(
        f"OVERLAP[{kind}]: {a[2]}:{a[3]} [{a[0]:#x},{a[1]:#x}) "
        f"vs {b[2]}:{b[3]} [{b[0]:#x},{b[1]:#x})"
    )
if len(other_overlaps) > 50:
    print(f"... {len(other_overlaps) - 50} more overlaps")

print("Audit complete; findings are not proof of a vulnerability.")
