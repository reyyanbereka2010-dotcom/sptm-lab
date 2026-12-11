#!/usr/bin/env python3
"""
[INPUT]: depends on kext_sections/get_section from lab/kc/kext_func_diff, on
         decode() from lab/kc/funcstarts (LC_FUNCTION_STARTS), on capstone,
         and on host-side read-only mmap for targeted comparisons.
[OUTPUT]: exports load_kext(), loose(), align(), main(); prints the functions of
           one kext whose instructions changed between two kernelcaches, with an
           instruction-level delta for each. Targeted mode accepts selected
           function addresses or half-open VA ranges and can print counts only.
[POS]: semantic kext diff. kext_fixdiff.py pairs functions by index, which
       breaks as soon as one function is inserted (measured on
       com.apple.security.sandbox, where a 0x68-byte insertion at index 632
       shifted all 19 later functions). This tool aligns by body hash first, so
       insertions, deletions, and reorderings cannot corrupt the pairing.

Normalisation. Two levels:
  strict  — every hex literal folded, register names kept. A function differs at
            this level when a data reference moved (adrp, [x8,#disp]).
  loose   — every immediate and every memory displacement folded. A function
            differs at this level only when the instruction *sequence* changed,
            which is what a security fix looks like.

A fix that adds a bounds check changes the sequence. A recompile that moved
__const changes only displacements. Reporting both separates the two.

Usage:
  kext_semdiff.py <old> <new> <kext> [--show N] [--loose-only]
                  [--address VA ...] [--range START:END ...]
                  [--summary|--compact]

Targeted options are repeatable. An address selects the function containing it.
Ranges are half-open and select every function whose body overlaps the range.
The targeted path maps the input files read-only and does not write to them.
"""
import difflib
import mmap
import os
import re
import sys

import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from funcstarts import decode as decode_funcstarts  # noqa: E402
from kext_func_diff import get_section, kext_sections  # noqa: E402

BTI_C = 0xD503245F
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True

IMM = re.compile(r"#-?0x[0-9a-f]+")
DISP = re.compile(r", #-?0x[0-9a-f]+\]")


try:  # device-identity guard: prints the image id, refuses $KC_EXPECT
    import kcimage
except ImportError:  # a bare copy still runs, without the guard
    kcimage = None

def load_kext(path, name):
    data = open(path, "rb").read()
    _n, sections, _rng = kext_sections(data, name)
    va, text = get_section(data, sections, "__TEXT_EXEC", "__text")
    if not text:
        va, text = get_section(data, sections, "__TEXT", "__text")
    if not text:
        raise SystemExit(f"{name}: no __text")
    starts = None
    try:
        _nm, text_base, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    offs = None
    if starts and text_base is not None:
        offs = sorted({s - va for s in starts if va <= s < va + len(text)})
    if not offs:
        offs = [i for i in range(0, max(0, len(text) - 3), 4)
                if int.from_bytes(text[i:i + 4], "little") == BTI_C]
    if offs and offs[0] != 0:
        offs.insert(0, 0)
    return va, text, offs


def bodies(text, offs):
    out = []
    for k, i in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(text)
        if end > i:
            out.append((i, text[i:end]))
    return out


def strict(body, base):
    return [f"{x.mnemonic} {IMM.sub('#N', x.op_str)}"
            for x in MD.disasm(body, base)]


def loose(body, base):
    out = []
    for x in MD.disasm(body, base):
        op = IMM.sub("#N", x.op_str)
        op = DISP.sub(", #N]", op)
        # fold ldr/str scaling forms such as [x8, w9, uxtw #3]
        op = re.sub(r"uxtw #\d", "uxtw #N", op)
        op = re.sub(r"sxtw #\d", "sxtw #N", op)
        out.append(f"{x.mnemonic} {op}")
    return out


def align(bo, bn, kf):
    """Hash-align two body lists; return list of ('pair'|'del'|'ins', i, j)."""
    ho = [hash(tuple(kf(b, 0))) for _o, b in bo]
    hn = [hash(tuple(kf(b, 0))) for _o, b in bn]
    return list(_iter_alignment(ho, hn))


def _iter_alignment(ho, hn):
    """Yield hash alignment rows without retaining function bodies."""
    sm = difflib.SequenceMatcher(a=ho, b=hn, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for d in range(i2 - i1):
                yield ("pair", i1 + d, j1 + d)
        elif op == "delete":
            for i in range(i1, i2):
                yield ("del", i, None)
        elif op == "insert":
            for j in range(j1, j2):
                yield ("ins", None, j)
        else:
            n = max(i2 - i1, j2 - j1)
            for d in range(n):
                i = i1 + d if i1 + d < i2 else None
                j = j1 + d if j1 + d < j2 else None
                yield ("pair" if i is not None and j is not None
                       else ("del" if i is not None else "ins"), i, j)


def _parse_range(value):
    """Parse a half-open ``START:END`` or ``START-END`` VA range."""
    for sep in (":", "-"):
        if sep in value:
            left, right = value.split(sep, 1)
            break
    else:
        raise SystemExit(f"invalid --range {value!r}; use START:END")
    try:
        start, end = int(left, 0), int(right, 0)
    except ValueError as exc:
        raise SystemExit(f"invalid --range {value!r}; use START:END") from exc
    if end <= start:
        raise SystemExit(f"invalid --range {value!r}; END must be greater than START")
    return start, end


def _parse_target_options(argv):
    """Return (addresses, ranges, summary, has_target_option)."""
    addresses = []
    ranges = []
    summary = False
    has_target_option = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("--summary", "--compact"):
            summary = True
            has_target_option = True
            i += 1
            continue
        if arg in ("--address", "--function"):
            if i + 1 >= len(argv):
                raise SystemExit(f"{arg} requires a VA")
            try:
                addresses.append(int(argv[i + 1], 0))
            except ValueError as exc:
                raise SystemExit(f"invalid {arg} {argv[i + 1]!r}") from exc
            has_target_option = True
            i += 2
            continue
        if arg.startswith("--address=") or arg.startswith("--function="):
            value = arg.split("=", 1)[1]
            try:
                addresses.append(int(value, 0))
            except ValueError as exc:
                raise SystemExit(f"invalid --address {value!r}") from exc
            has_target_option = True
            i += 1
            continue
        if arg == "--range":
            if i + 1 >= len(argv):
                raise SystemExit("--range requires START:END")
            ranges.append(_parse_range(argv[i + 1]))
            has_target_option = True
            i += 2
            continue
        if arg.startswith("--range="):
            ranges.append(_parse_range(arg.split("=", 1)[1]))
            has_target_option = True
            i += 1
            continue
        i += 1
    return addresses, ranges, summary, has_target_option


def _text_bounds(data, sections):
    """Return (VA, file offset, file end) for the kext's __text section."""
    candidates = []
    for section in sections:
        if len(section) == 5:
            segment_name, section_name, va, size, file_start = section
            file_end = file_start + size
        else:
            _kn, segment_name, section_name, file_start, file_end, va = section
        if section_name == "__text":
            candidates.append(
                (segment_name, va, file_start, file_end))
    for segment_name, va, file_start, file_end in candidates:
        if segment_name == "__TEXT_EXEC":
            return va, file_start, file_end
    if candidates:
        _segment_name, va, file_start, file_end = candidates[0]
        return va, file_start, file_end
    raise SystemExit("no __text")


def _function_offsets(data, name, text_va, text_start, text_end):
    """Decode function offsets without copying the whole __text section."""
    starts = None
    try:
        _nm, text_base, starts = decode_funcstarts(data, name)
    except SystemExit:
        starts = None
    if starts and text_base is not None:
        offs = sorted({s - text_va for s in starts
                       if text_va <= s < text_va + text_end - text_start})
    else:
        offs = [
            i for i in range(0, max(0, text_end - text_start - 3), 4)
            if int.from_bytes(data[text_start + i:text_start + i + 4], "little")
            == BTI_C
        ]
    if offs and offs[0] != 0:
        offs.insert(0, 0)
    return offs


class _MappedKext:
    """Read-only, body-on-demand view used only by targeted CLI modes."""

    def __init__(self, path, name):
        self.path = path
        self.name = name
        self._file = None
        self.data = None
        try:
            self._file = open(path, "rb")
            self.data = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
            resolved, sections, _rng = kext_sections(self.data, name)
            self.name = resolved
            self.va, self.text_start, self.text_end = _text_bounds(
                self.data, sections)
            offs = _function_offsets(
                self.data, resolved, self.va, self.text_start, self.text_end)
            self.spans = [
                (off, next_off)
                for off, next_off in zip(
                    offs, offs[1:] + [self.text_end - self.text_start])
                if next_off > off
            ]
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.data is not None:
            self.data.close()
            self.data = None
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        self.close()

    def body(self, index):
        start, end = self.spans[index]
        return self.data[self.text_start + start:self.text_start + end]

    def function_va(self, index):
        return self.va + self.spans[index][0]


def _function_hashes(view):
    """Hash loose instruction sequences while retaining only integer hashes."""
    return [hash(tuple(loose(view.body(i), view.function_va(i))))
            for i in range(len(view.spans))]


def _selected_indices(view, addresses, ranges):
    """Select functions containing an address or overlapping a VA range."""
    if not addresses and not ranges:
        return set(range(len(view.spans)))
    selected = set()
    for i, (start, end) in enumerate(view.spans):
        function_start = view.va + start
        function_end = view.va + end
        if any(function_start <= address < function_end
               for address in addresses):
            selected.add(i)
            continue
        if any(function_start < range_end and range_start < function_end
               for range_start, range_end in ranges):
            selected.add(i)
    return selected


def _targeted_rows(old_view, new_view, old_selected, new_selected):
    """Yield only changed alignment rows touching the selected functions."""
    old_hashes = _function_hashes(old_view)
    new_hashes = _function_hashes(new_view)
    for kind, i, j in _iter_alignment(old_hashes, new_hashes):
        if kind == "del":
            if i not in old_selected:
                continue
            yield kind, i, j, None, None
            continue
        if kind == "ins":
            if j not in new_selected:
                continue
            yield kind, i, j, None, None
            continue
        if i not in old_selected and j not in new_selected:
            continue
        old_loose = loose(old_view.body(i), old_view.function_va(i))
        new_loose = loose(new_view.body(j), new_view.function_va(j))
        if old_loose != new_loose:
            yield kind, i, j, old_loose, new_loose


def _row_counts(rows):
    counts = {"pair": 0, "del": 0, "ins": 0}
    for kind, _i, _j, _old_loose, _new_loose in rows:
        counts[kind] += 1
    return counts


def _print_rows(rows, old_view, new_view, show):
    """Print the legacy detail format for a bounded targeted row stream."""
    for kind, i, j, old_loose, new_loose in rows:
        old_va = old_view.function_va(i) if i is not None else 0
        new_va = new_view.function_va(j) if j is not None else 0
        if kind == "del":
            print(f"  REMOVED  {old_va:#x}  len {len(old_view.body(i)):#x}")
            continue
        if kind == "ins":
            print(f"  ADDED    {new_va:#x}  len {len(new_view.body(j)):#x}")
            continue
        delta = len(new_loose) - len(old_loose)
        ncmp = sum(1 for x in new_loose if x.split()[0] in
                   ("cmp", "cmn", "tst", "ccmp", "ccmn"))
        print(f"  {old_va:#x} -> {new_va:#x}  ins {len(old_loose)} -> "
              f"{len(new_loose)} ({delta:+d})  cmp {ncmp}")
        if show <= 0:
            show_local = 0
        else:
            show_local = 1
            show -= 1
        if not show_local:
            continue
        sm = difflib.SequenceMatcher(
            a=old_loose, b=new_loose, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            print(f"    [{op}] old#{i1}:{i2} new#{j1}:{j2}")
            for k in range(max(0, i1 - 4), min(len(old_loose), i2 + 4)):
                mark = "> " if i1 <= k < i2 else "  "
                print(f"     O{mark}{k:4d} {old_loose[k]}")
            for k in range(max(0, j1 - 4), min(len(new_loose), j2 + 4)):
                mark = "> " if j1 <= k < j2 else "  "
                print(f"     N{mark}{k:4d} {new_loose[k]}")


def _targeted_main(po, pn, name, addresses, ranges, show, summary):
    with _MappedKext(po, name) as old_view, _MappedKext(pn, name) as new_view:
        old_selected = _selected_indices(old_view, addresses, ranges)
        new_selected = _selected_indices(new_view, addresses, ranges)
        old_text_size = old_view.text_end - old_view.text_start
        new_text_size = new_view.text_end - new_view.text_start
        print(f"{name}: funcs {len(old_view.spans)} -> {len(new_view.spans)}, "
              f"__text {old_text_size:#x} -> {new_text_size:#x} "
              f"({new_text_size - old_text_size:+#x})")
        print(f"targeted functions: old {len(old_selected)} "
              f"new {len(new_selected)}")

        # A summary consumes one bounded stream. Detail mode makes a second
        # pass so it never retains all normalized instruction lists.
        rows = _targeted_rows(
            old_view, new_view, old_selected, new_selected)
        counts = _row_counts(rows)
        print(f"sequence-changed functions: {counts['pair']} paired, "
              f"{counts['del']} removed, {counts['ins']} added")
        if summary:
            return 0
        rows = _targeted_rows(
            old_view, new_view, old_selected, new_selected)
        _print_rows(rows, old_view, new_view, show)
    return 0


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    po, pn, name = argv[0], argv[1], argv[2]
    if kcimage is not None:
        kcimage.guard_pair(po, pn)
    show = 3
    loose_only = "--loose-only" in argv
    if "--show" in argv:
        show = int(argv[argv.index("--show") + 1])
    addresses, ranges, summary, targeted = _parse_target_options(argv)
    if targeted:
        return _targeted_main(
            po, pn, name, addresses, ranges, show, summary)
    vo, to, oo = load_kext(po, name)
    vn, tn, on = load_kext(pn, name)
    bo, bn = bodies(to, oo), bodies(tn, on)
    print(f"{name}: funcs {len(bo)} -> {len(bn)}, "
          f"__text {len(to):#x} -> {len(tn):#x} ({len(tn) - len(to):+#x})")
    rows = []
    for kind, i, j in align(bo, bn, loose):
        if kind != "pair":
            rows.append((kind, i, j, None, None))
            continue
        lo = loose(bo[i][1], vo + bo[i][0])
        ln = loose(bn[j][1], vn + bn[j][0])
        if lo == ln:
            continue
        rows.append((kind, i, j, lo, ln))
    print(f"sequence-changed functions: "
          f"{sum(1 for r in rows if r[0] == 'pair')} paired, "
          f"{sum(1 for r in rows if r[0] == 'del')} removed, "
          f"{sum(1 for r in rows if r[0] == 'ins')} added")
    for kind, i, j, lo, ln in rows:
        vo_i = vo + bo[i][0] if i is not None else 0
        vn_j = vn + bn[j][0] if j is not None else 0
        if kind == "del":
            print(f"  REMOVED  {vo_i:#x}  len {len(bo[i][1]):#x}")
            continue
        if kind == "ins":
            print(f"  ADDED    {vn_j:#x}  len {len(bn[j][1]):#x}")
            continue
        d = len(ln) - len(lo)
        ncmp = sum(1 for x in ln if x.split()[0] in
                   ("cmp", "cmn", "tst", "ccmp", "ccmn"))
        print(f"  {vo_i:#x} -> {vn_j:#x}  ins {len(lo)} -> {len(ln)} "
              f"({d:+d})  cmp {ncmp}")
        if show <= 0:
            show_local = 0
        else:
            show_local = 1
            show -= 1
        if not show_local:
            continue
        sm = difflib.SequenceMatcher(a=lo, b=ln, autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                continue
            print(f"    [{op}] old#{i1}:{i2} new#{j1}:{j2}")
            for k in range(max(0, i1 - 4), min(len(lo), i2 + 4)):
                m = "> " if i1 <= k < i2 else "  "
                print(f"     O{m}{k:4d} {lo[k]}")
            for k in range(max(0, j1 - 4), min(len(ln), j2 + 4)):
                m = "> " if j1 <= k < j2 else "  "
                print(f"     N{m}{k:4d} {ln[k]}")


if __name__ == "__main__":
    main(sys.argv[1:])
