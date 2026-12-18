#!/usr/bin/env python3
"""funcattr.py — exact function attribution for a kernelcache fileset.

[INPUT]: one kernelcache fileset (a path, or its already-read bytes), via
         funcstarts.decode (LC_FUNCTION_STARTS per kext), kcfileset.fileset_entries
         + Kext (kext and __TEXT/__TEXT_EXEC ranges) and kcimage (identity guard).
         Bytes only; never executes an input.
[OUTPUT]: FuncAttr(data=None, image=None) with starts_for(kext),
          kext_for_va(va), fn_containing(va) -> FnHit(entry_va, kext, size)
          carrying .certain/.source, fn_bounds(va), legacy_backward_scan(va)
          (the old prologue scan, for contrast) and disagree(va); module-level
          wrappers over a default image; a CLI that prints the exact
          attribution next to the legacy scan for one VA.
[POS]: the single function-attribution helper for lab/kc. Replaces the backward
       `bti c`/`pacibsp` scan the tools used to bound a function: `bti c` is
       also an in-body branch-target landing pad, so the nearest preceding
       `bti c` is often NOT an entry, and a `pacibsp`-only start has no `bti c`
       at all, so a call inside it is blamed on the previous `bti c` function.
       The authoritative source is LC_FUNCTION_STARTS (funcstarts.py). A VA the
       decoder cannot place is reported CERTAIN=False; the prologue scan is used
       only when a caller opts in with allow_scan=True, and is always marked
       uncertain. This module owns no analysis; it only answers "which function".

The known-wrong case this exists for: the copyin at image VA 0xfffffff00a7377ac
is inside the `pacibsp`-only start 0xfffffff00a73718c, but the old scan blamed
0xfffffff00a735778 (the nearest preceding `bti c`) and analysed another
function's instructions. Measured on lab/kc/kernel-24A446.decompressed, whose
identity is T8110/iPhone14,6 (256 kexts), not the T8140/iPhone17,5 build the
file name suggests (see kcimage.py).
"""
from __future__ import annotations

import bisect
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import funcstarts  # noqa: E402
import kcfileset as KF  # noqa: E402

# AArch64 HINT opcodes the old tools scanned for.
BTI_C = 0xD503245F           # `bti c`  — prologue OR in-body landing pad
PACIBSP = 0xD503237F         # `pacibsp` — arm64e prologue, no `bti c`
PROLOGUES = (BTI_C, PACIBSP)
# The original defect: several tools scanned for `bti c` ALONE, which both lands
# on an in-body pad and walks PAST a `pacibsp`-only entry. This is the contrast
# method; `legacy_backward_scan` defaults to it.
LEGACY_BTI_ONLY = (BTI_C,)

# Default image for the module-level wrappers and the CLI. Override with
# $KC_IMAGE. This is the T8140/iPhone17,5 16e 24A446 fileset, NOT the
# kernel-*.decompressed symlinks (those are T8110/iPhone14,6).
DEFAULT_IMAGE = os.environ.get("KC_IMAGE") or os.path.join(
    HERE, "27.0.1", "24A446__iPhone17,5", "kernelcache.release.iPhone17,5")


class FnHit(tuple):
    """Attribution result. Unpacks as (entry_va, kext, size).

    `entry_va` is the function entry, `size` the distance to the next entry (or
    to the end of the kext __TEXT_EXEC for the last function), both None when
    unresolved. `certain` is True only when LC_FUNCTION_STARTS placed the VA;
    `source` is "function-starts", "bti-scan" (fallback, uncertain) or
    "unresolved"; `reason` explains an unresolved/uncertain result.
    """

    def __new__(cls, entry, kext, size, certain, source, reason=None):
        self = tuple.__new__(cls, (entry, kext, size))
        self.entry = entry
        self.kext = kext
        self.size = size
        self.certain = certain
        self.source = source
        self.reason = reason
        return self

    def __repr__(self):
        e = "?" if self.entry is None else "0x%x" % self.entry
        s = "?" if self.size is None else "0x%x" % self.size
        return ("FnHit(entry=%s, kext=%r, size=%s, certain=%s, source=%s)"
                % (e, self.kext, s, self.certain, self.source))


class FuncAttr:
    """Function attribution for one kernelcache fileset.

    Pass the bytes a tool already holds (`data=`) so no second read and no path
    binding is needed; pass `image=` (with or without data) to enable the
    kcimage identity guard on that path.
    """

    def __init__(self, data=None, image=None):
        self.image = image
        if data is None:
            image = image or DEFAULT_IMAGE
            self.image = image
            with open(image, "rb") as fh:
                data = fh.read()
            self._guard(image)
        elif image is not None:
            self._guard(image)
        self.data = data
        self._starts = {}
        self._ranges = None
        self._range_starts = None
        self._exec_end = {}

    @staticmethod
    def _guard(path):
        try:
            import kcimage
            kcimage.guard_once(path)
        except SystemExit:
            raise
        except Exception:
            pass

    # -- kext map ---------------------------------------------------------
    def _build_ranges(self):
        """[(va_start, va_end, kext, seg)] for __TEXT/__TEXT_EXEC, sorted."""
        if self._ranges is not None:
            return self._ranges, self._range_starts
        out = []
        exec_end = {}
        try:
            for fo, vm, nm in KF.fileset_entries(self.data):
                try:
                    k = KF.Kext(self.data, fo, vm, nm)
                except Exception:
                    continue
                for seg, va, vs, _fo, _fs in k.segments:
                    if not vs:
                        continue
                    if seg == "__TEXT_EXEC":
                        exec_end[nm] = max(exec_end.get(nm, 0), va + vs)
                    if seg in ("__TEXT", "__TEXT_EXEC"):
                        out.append((va, va + vs, nm, seg))
        except Exception:
            out = []
        out.sort()
        self._ranges = out
        self._range_starts = [r[0] for r in out]
        self._exec_end = exec_end
        return self._ranges, self._range_starts

    def kext_for_va(self, va):
        """Kext name whose __TEXT/__TEXT_EXEC contains `va`, or None."""
        rs, starts = self._build_ranges()
        i = bisect.bisect_right(starts, va) - 1
        if i >= 0:
            a, b, nm, _seg = rs[i]
            if a <= va < b:
                return nm
        return None

    # -- function starts --------------------------------------------------
    def starts_for(self, kext_name):
        """Sorted LC_FUNCTION_STARTS entries for `kext_name`, or None.

        None means the decoder could not answer for that kext (no fileset
        entry, no LC_FUNCTION_STARTS, or a malformed chain). Callers must treat
        None as "unknown", never as "no functions".
        """
        if kext_name in self._starts:
            return self._starts[kext_name]
        try:
            _nm, _base, starts = funcstarts.decode(self.data, kext_name)
            s = sorted(starts) or None
        except (SystemExit, Exception):
            s = None
        self._starts[kext_name] = s
        return s

    def _exec_end_for(self, kext):
        self._build_ranges()
        return self._exec_end.get(kext)

    # -- attribution ------------------------------------------------------
    def fn_containing(self, va, allow_scan=False):
        """FnHit for the function containing image VA `va`.

        Exact from LC_FUNCTION_STARTS when possible (certain=True). When the
        decoder cannot place the VA: if `allow_scan`, run the legacy prologue
        scan and return it with certain=False; otherwise return an unresolved
        FnHit (entry_va None) and never guess.
        """
        kext = self.kext_for_va(va)
        if kext is None:
            if allow_scan:
                return self._scan_hit(va, None,
                                      "VA 0x%x is in no kext __TEXT/__TEXT_EXEC"
                                      % va)
            return FnHit(None, None, None, False, "unresolved",
                         "VA 0x%x is in no kext __TEXT/__TEXT_EXEC" % va)
        starts = self.starts_for(kext)
        if starts:
            i = bisect.bisect_right(starts, va) - 1
            if i >= 0:
                entry = starts[i]
                if i + 1 < len(starts):
                    size = starts[i + 1] - entry
                else:
                    end = self._exec_end_for(kext)
                    size = (end - entry) if end and end > entry else None
                return FnHit(entry, kext, size, True, "function-starts")
        if allow_scan:
            return self._scan_hit(va, kext,
                                  "LC_FUNCTION_STARTS did not place 0x%x" % va)
        return FnHit(None, kext, None, False, "unresolved",
                     "LC_FUNCTION_STARTS unavailable for %s" % kext)

    def fn_bounds(self, va, allow_scan=False):
        """(entry_va, end_va, kext) for the function containing `va`.

        end_va is None for an unresolved hit or when the function is the last
        one and the kext has no __TEXT_EXEC (only the function starts exist).
        """
        h = self.fn_containing(va, allow_scan=allow_scan)
        if h.entry is None or h.size is None:
            return (h.entry, None, h.kext)
        return (h.entry, h.entry + h.size, h.kext)

    # -- legacy heuristic, for contrast and refusal -----------------------
    def _text_exec_bytes(self, kext):
        """(file_offset, va, byte_len) of `kext`'s __TEXT_EXEC, or None."""
        if kext is None:
            return None
        try:
            entries = KF.fileset_entries(self.data)
        except Exception:
            return None
        for fo, vm, nm in entries:
            if nm != kext:
                continue
            try:
                k = KF.Kext(self.data, fo, vm, nm)
            except Exception:
                return None
            for seg, va, vs, sfo, _fs in k.segments:
                if seg == "__TEXT_EXEC" and vs:
                    off = k.va_to_off(va)
                    if off is None:
                        off = sfo
                    return off, va, vs
        return None

    def legacy_backward_scan(self, va, prologues=LEGACY_BTI_ONLY):
        """Nearest preceding prologue VA, exactly as the old tools found it.

        Scans backwards for a `bti c`/`pacibsp` word match inside the kext's
        __TEXT_EXEC. Default `prologues` is `bti c` alone — the ORIGINAL defect
        (it misses a `pacibsp`-only start); pass `PROLOGUES` for the tools that
        accepted both. The result is not necessarily a function entry, so keep
        this only for contrast or refusal.
        """
        kext = self.kext_for_va(va)
        rng = self._text_exec_bytes(kext)
        if rng is None:
            return None
        off, base, ln = rng
        if not (base <= va < base + ln):
            return None
        f = off + (va - base)
        start = max(off, f - 0x20000)
        f &= ~3
        while f >= start:
            w = int.from_bytes(self.data[f:f + 4], "little")
            if w in prologues:
                return base + (f - off)
            f -= 4
        return None

    def _scan_hit(self, va, kext, reason):
        entry = self.legacy_backward_scan(va)
        if entry is None:
            return FnHit(None, kext, None, False, "unresolved", reason)
        starts = self.starts_for(kext) if kext else None
        is_entry = bool(starts) and entry in starts
        return FnHit(entry, kext, None, False, "bti-scan",
                     reason + ("; scanned entry 0x%x is %s"
                               % (entry, "an entry" if is_entry
                                  else "NOT an LC_FUNCTION_STARTS entry")))

    def disagree(self, va):
        """(exact, legacy, agrees) — does the old scan land on the real entry?"""
        h = self.fn_containing(va)
        legacy = self.legacy_backward_scan(va)
        return h, legacy, (h.entry is not None and legacy == h.entry)


# -- module-level wrappers over a lazily loaded default image -------------
_DEFAULT = None


def _default():
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = FuncAttr()
    return _DEFAULT


def starts_for(kext_name):
    return _default().starts_for(kext_name)


def kext_for_va(va):
    return _default().kext_for_va(va)


def fn_containing(va, allow_scan=False):
    return _default().fn_containing(va, allow_scan=allow_scan)


def fn_bounds(va, allow_scan=False):
    return _default().fn_bounds(va, allow_scan=allow_scan)


def legacy_backward_scan(va, prologues=LEGACY_BTI_ONLY):
    return _default().legacy_backward_scan(va, prologues=prologues)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    image = None
    expect = None
    kext = None
    pos = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--image":
            i += 1
            image = argv[i] if i < len(argv) else None
        elif a.startswith("--image="):
            image = a.split("=", 1)[1]
        elif a == "--expect":
            i += 1
            expect = argv[i] if i < len(argv) else None
        elif a.startswith("--expect="):
            expect = a.split("=", 1)[1]
        elif a == "--kext":
            i += 1
            kext = argv[i] if i < len(argv) else None
        elif a.startswith("--kext="):
            kext = a.split("=", 1)[1]
        else:
            pos.append(a)
        i += 1
    if expect:
        os.environ["KC_EXPECT"] = expect
    if image:
        os.environ["KC_IMAGE"] = image
    fa = FuncAttr(image=image) if image else _default()

    if kext is not None and not pos:
        starts = fa.starts_for(kext)
        print("kext  : %s" % kext)
        if starts is None:
            print("starts: UNRESOLVED (no LC_FUNCTION_STARTS)")
            return 1
        print("starts: %d   first %#x   last %#x"
              % (len(starts), starts[0], starts[-1]))
        return 0
    if not pos:
        print(__doc__.strip())
        return 2
    rc = 0
    for tok in pos:
        try:
            va = int(tok, 0)
        except ValueError:
            print("not a virtual address: %r" % tok)
            rc = 2
            continue
        h = fa.fn_containing(va)
        legacy = fa.legacy_backward_scan(va)
        print("va            : 0x%x" % va)
        print("kext          : %s" % (h.kext or "(none)"))
        if h.entry is None:
            print("function      : UNRESOLVED (%s)" % (h.reason or "?"))
        else:
            print("function      : 0x%x  size %s  offset +%#x"
                  % (h.entry, ("0x%x" % h.size) if h.size else "?",
                     va - h.entry))
        print("source        : %s  certain=%s" % (h.source, h.certain))
        print("legacy scan   : %s%s"
              % (("0x%x" % legacy) if legacy else "(none)",
                 "" if legacy is None or legacy == h.entry
                 else "   <-- DIFFERS from the exact entry"))
        if legacy is not None and h.entry is not None and legacy != h.entry:
            rc = 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
