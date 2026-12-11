#!/usr/bin/env python3
"""Minimal fileset-aware Mach-O reader for the decompressed kernelcache.

[INPUT]: a decompressed fileset kernelcache path or its bytes; no device access.
[OUTPUT]: fileset_entries(data); the Kext VA<->offset map; load_kernel(path)
           -> (data, {name: Kext}).
[POS]: the fileset/segment access layer every other lab/kc tool builds on.
       load_kernel is the single path-aware entry to the kext map, so it now
       prints the image identity once and refuses a `$KC_EXPECT` mismatch via
       kcimage.guard_once; every consumer of the kext map is therefore guarded.

Why this exists. Both kernel-24A446.decompressed and kernel-24B119.decompressed
are kext COLLECTIONS (LC_FILESET_ENTRY), not a single Mach-O image. Every kext
carries its own LC_SEGMENT_64/LC_SECTION_64 layout with its own vmaddr. An
address or file offset is therefore meaningless without naming the kext it
belongs to. This module gives exact kext -> (va, file offset) translation so
string xrefs and instruction sites can be located without guessing.
"""
import struct


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def u64(d, o):
    return struct.unpack_from("<Q", d, o)[0]


MH_MAGIC_64 = 0xFEEDFACF
LC_FILESET_ENTRY = 0x80000035
LC_SEGMENT_64 = 0x19


def fileset_entries(data):
    """Return list of (fileoff, vmaddr, name) for each fileset entry."""
    assert u32(data, 0) == MH_MAGIC_64, "not a 64-bit LE Mach-O"
    ncmds = u32(data, 16)
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, size = u32(data, off), u32(data, off + 4)
        if cmd == LC_FILESET_ENTRY:
            vmaddr, fileoff, entry_id = struct.unpack_from("<QQQ", data, off + 8)
            name = data[off + entry_id: off + size].split(b"\x00")[0].decode()
            out.append((fileoff, vmaddr, name))
        off += size
    return out


class Kext:
    """One kext inside a fileset. Maps its own VA space to file offsets."""

    def __init__(self, data, fileoff, vmaddr, name):
        self.data = data
        self.base_off = fileoff      # where this kext's Mach-O header lives
        self.base_va = vmaddr
        self.name = name
        self.sections = []           # (segname, sectname, addr, size, fileoff)
        self.segments = []           # (segname, vmaddr, vmsize, fileoff, filesize)
        self._parse()

    def _parse(self):
        d, base = self.data, self.base_off
        assert u32(d, base) == MH_MAGIC_64, f"{self.name}: bad magic"
        ncmds = u32(d, base + 16)
        off = base + 32
        for _ in range(ncmds):
            cmd, size = u32(d, off), u32(d, off + 4)
            if cmd == LC_SEGMENT_64:
                segname = d[off + 8: off + 24].rstrip(b"\x00").decode()
                vmaddr, vmsize = u64(d, off + 24), u64(d, off + 32)
                fileoff, filesize = u64(d, off + 40), u64(d, off + 48)
                nsects = u32(d, off + 64)
                self.segments.append((segname, vmaddr, vmsize, fileoff, filesize))
                so = off + 72
                for _ in range(nsects):
                    sn = d[so: so + 16].rstrip(b"\x00").decode()
                    addr, sz = u64(d, so + 32), u64(d, so + 40)
                    # section file offset field is u32 in segment_64 at +48
                    sfo = u32(d, so + 48)
                    self.sections.append((segname, sn, addr, sz, sfo))
                    so += 80
            off += size

    def section(self, seg, sect):
        for s in self.sections:
            if s[0] == seg and s[1] == sect:
                return s
        return None

    def va_to_off(self, va):
        """Map a VA inside this kext to an absolute file offset (or None)."""
        for seg, saddr, ssize, sfo, sfsize in self.segments:
            if saddr <= va < saddr + ssize:
                # In a fileset, segment fileoff can be relative to the kext
                # header. Detect and correct: try absolute first, then base.
                cand = sfo + (va - saddr)
                if 0 <= cand < len(self.data) and self.data[cand:cand + 4]:
                    return cand
                cand = self.base_off + sfo + (va - saddr)
                if 0 <= cand < len(self.data):
                    return cand
        return None

    def off_to_va(self, off):
        for seg, saddr, ssize, sfo, sfsize in self.segments:
            for c in (sfo, self.base_off + sfo):
                if c <= off < c + ssize:
                    return saddr + (off - c)
        return None

    def read(self, va, n):
        o = self.va_to_off(va)
        if o is None:
            return None
        return self.data[o:o + n]


def _guard(path):
    """Print the image identity once and refuse a `$KC_EXPECT` mismatch.

    The import is deferred so a bare copy of this file still runs and so
    kcimage's own top-level `import kcfileset` does not cycle.
    """
    try:
        import kcimage
    except ImportError:
        return
    try:
        kcimage.guard_once(path)
    except SystemExit:
        raise
    except Exception:
        pass


def load_kernel(path):
    _guard(path)
    data = open(path, "rb").read()
    kexts = [Kext(data, fo, vm, nm) for fo, vm, nm in fileset_entries(data)]
    return data, {k.name: k for k in kexts}


if __name__ == "__main__":
    import sys
    path = sys.argv[1]
    filt = sys.argv[2] if len(sys.argv) > 2 else "AVE"
    data, ks = load_kernel(path)
    print(f"{path}: {len(ks)} kexts")
    for nm, k in ks.items():
        if filt.lower() in nm.lower():
            print(f"\n{nm}: base_va={k.base_va:#x} base_off={k.base_off:#x}")
            for seg, vmaddr, vmsize, fo, fs in k.segments:
                print(f"  seg {seg:<12} va={vmaddr:#x} vsz={vmsize:#x} "
                      f"fo={fo:#x} fsz={fs:#x}")
            for seg, sn, addr, sz, fo in k.sections:
                if sn in ("__text", "__cstring", "__const"):
                    print(f"    sect {seg}.{sn:<10} va={addr:#x} sz={sz:#x} fo={fo:#x}")
