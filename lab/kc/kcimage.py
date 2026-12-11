#!/usr/bin/env python3
"""kcimage.py — device/build identity for a decompressed kernelcache fileset.

[INPUT]: reads a fileset's LC_FILESET_ENTRY entry names
         (kcfileset.fileset_entries). Bytes only; never executes an input.
[OUTPUT]: ImageId; identify(path); assert_device(path, expect);
          containing_kext(path, va); the wiring helpers guard / guard_once /
          refuse_cross_device / guard_pair; a CLI that prints the identity of
          one or more images and returns nonzero on an --expect mismatch.
[POS]: shared guard for lab/kc. Exists because lab/kc/kernel-*.decompressed are
       the iPhone14,6 (T8110, 256-kext) image, while root16e's addresses are the
       iPhone17,5 (T8140, 300-kext) 16e build. `va_disasm` and `kext_delta_scan`
       used to resolve a T8140 address against the T8110 image with no error:
       VA 0x8c26a0c lands in AppleH16ANEInterface on T8140 but in AppleImage4
       on T8110, so the caller silently disassembled another object's bytes.

Identity is taken ONLY from the fileset ENTRY names, never a whole-file
substring scan: both images embed the other device's string somewhere (the
T8110 image carries "AppleT8140ANEHAL" as blob bytes at file offset 0x44fb57),
so a substring hunt reports the wrong device. The discriminator is the
`com.apple.driver.AppleT8140*` family, not a bare `T8110` test: the T8140 image
still ships `AppleT8110DART`.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kcfileset as KF  # noqa: E402

DEVICE_OF_SOC = {"t8140": "iPhone17,5", "t8110": "iPhone14,6"}

# --expect aliases, lowercased, mapped to a soc tag.
EXPECT_ALIASES = {
    "t8140": "t8140", "a18": "t8140", "16e": "t8140",
    "24a446": "t8140", "24b156": "t8140", "24c5037i": "t8140",
    "24c5058a": "t8140", "iphone17,5": "t8140", "iphone17_5": "t8140",
    "t8110": "t8110", "a15": "t8110", "se3": "t8110",
    "iphone14,6": "t8110", "iphone14_6": "t8110",
}

_T8140_PREFIX = "com.apple.driver.AppleT8140"
_T8110_PREFIX = "com.apple.driver.AppleT8110"
_ANE_T8140 = "com.apple.driver.AppleH16ANEInterface"
_ANE_T8110 = "com.apple.driver.AppleH11ANEInterface"

_namecache = {}


def entry_names(path):
    """LC_FILESET_ENTRY names, or [] if the file is not a fileset Mach-O."""
    try:
        st = os.stat(path)
    except OSError:
        return []
    key = (os.path.abspath(path), st.st_size, st.st_mtime_ns)
    if key in _namecache:
        return _namecache[key]
    try:
        with open(path, "rb") as f:
            data = f.read()
        names = [nm for _fo, _vm, nm in KF.fileset_entries(data)]
    except (AssertionError, OSError, ValueError, UnicodeDecodeError):
        names = []
    _namecache[key] = names
    return names


def classify(names):
    """Return (soc, marker) from a list of fileset entry names."""
    s = set(names)
    fam = sorted(n for n in s if n.startswith(_T8140_PREFIX))
    if fam or _ANE_T8140 in s:
        return "t8140", (fam[0] if fam else _ANE_T8140)
    if _ANE_T8110 in s:
        return "t8110", _ANE_T8110
    fam = sorted(n for n in s if n.startswith(_T8110_PREFIX))
    if fam:
        return "t8110", fam[0]
    return "unknown", ""


class ImageId:
    def __init__(self, path, n_kexts, soc, marker):
        self.path = path
        self.n_kexts = n_kexts
        self.soc = soc
        self.marker = marker

    @property
    def device(self):
        return DEVICE_OF_SOC.get(self.soc, "unknown")

    def __str__(self):
        mk = f" marker={self.marker}" if self.marker else ""
        return (f"{self.path}: {self.device} ({self.soc}) "
                f"n_kexts={self.n_kexts}{mk}")


def identify(path):
    names = entry_names(path)
    if not names:
        return ImageId(path, 0, "unknown", "")
    soc, marker = classify(names)
    return ImageId(path, len(names), soc, marker)


def normalize_expect(expect):
    return EXPECT_ALIASES.get(expect.strip().lower(), expect.strip().lower())


def assert_device(path, expect):
    """SystemExit unless `path` is the expected soc; else return the ImageId."""
    img = identify(path)
    want = normalize_expect(expect)
    if want not in DEVICE_OF_SOC:
        raise SystemExit(
            f"kcimage: unknown --expect {expect!r}; use one of "
            f"t8140|iPhone17,5|16e|a18 or t8110|iPhone14,6|se3|a15")
    if img.soc != want:
        raise SystemExit(
            "kcimage: IMAGE/DEVICE MISMATCH — refusing to decode\n"
            f"  image    : {img}\n"
            f"  expected : {want} ({DEVICE_OF_SOC[want]})\n"
            f"  A {want} address decoded against this image returns another\n"
            "  object's bytes with no error (e.g. VA 0x8c26a0c: T8140 ->\n"
            "  AppleH16ANEInterface, T8110 -> AppleImage4).")
    return img


def containing_kext(path, va):
    """Name of the kext whose VA space contains `va`, or None."""
    try:
        _data, ks = KF.load_kernel(path)
    except (AssertionError, OSError, ValueError, UnicodeDecodeError):
        return None
    for nm, k in ks.items():
        if k.va_to_off(va) is not None:
            return nm
    return None


# Paths whose identity line has already been emitted this process, so the
# shared loaders below stay silent after the first call on one image.
_GUARDED = set()


def guard(path, expect=None, expect_env="KC_EXPECT", stream=None, quiet=False):
    """Print `path`'s identity to stderr, and refuse a wrong-device read.

    Always emits `# kcimage: <ImageId>` (once per realpath per process), so a
    read against the wrong image is visible. `expect` names a device or soc;
    when `expect` is None and `expect_env` is set, `$KC_EXPECT` is used
    instead. A mismatch raises SystemExit via assert_device. `quiet` suppresses
    the line but still records the path, so a caller that already printed the
    identity does not cause the shared loaders to print it twice.

    Returns the ImageId, or None if the path is unreadable.
    """
    stream = sys.stderr if stream is None else stream
    want = expect
    if want is None and expect_env:
        want = os.environ.get(expect_env)
    try:
        key = os.path.realpath(path)
    except (OSError, TypeError, ValueError):
        key = str(path)
    try:
        img = identify(path)
    except Exception:
        return None
    if key not in _GUARDED:
        _GUARDED.add(key)
        if not quiet:
            if img.soc == "unknown":
                print(f"# kcimage: {path}: UNKNOWN (not a kernelcache "
                      f"fileset?)", file=stream)
            else:
                print(f"# kcimage: {img}", file=stream)
    if want:
        assert_device(path, want)   # SystemExit on mismatch
    return img


def guard_once(path, expect_env="KC_EXPECT"):
    """Choke-point form for shared loaders: guard(path) under $expect_env."""
    return guard(path, None, expect_env)


def refuse_cross_device(pa, pb, expect=None, stream=None):
    """Guard two images and refuse an A/B diff across device models.

    Mirrors kext_delta_scan's guard: an A/B diff of two filesets from different
    devices compares unrelated objects, so every candidate is noise.
    """
    stream = sys.stderr if stream is None else stream
    ia = guard(pa, expect, expect_env=None, stream=stream)
    ib = guard(pb, expect, expect_env=None, stream=stream)
    if (ia is not None and ib is not None
            and ia.soc not in ("unknown",) and ib.soc not in ("unknown",)
            and ia.soc != ib.soc):
        raise SystemExit(
            "kcimage: A/B DEVICE MISMATCH — refusing to diff\n"
            f"  A: {ia}\n"
            f"  B: {ib}\n"
            "  A guard diff across device models compares unrelated objects; "
            "pass two filesets of the same device.")
    return ia, ib


def guard_pair(pa, pb, expect=None, expect_env="KC_EXPECT", stream=None):
    """A/B form: refuse a cross-device diff, and honour $KC_EXPECT when set."""
    want = expect
    if want is None and expect_env:
        want = os.environ.get(expect_env)
    return refuse_cross_device(pa, pb, expect=want, stream=stream)



def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    expect = None
    paths = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--expect":
            i += 1
            expect = argv[i] if i < len(argv) else None
        elif a.startswith("--expect="):
            expect = a.split("=", 1)[1]
        else:
            paths.append(a)
        i += 1
    if not paths:
        print(__doc__.strip())
        return 2
    rc = 0
    for p in paths:
        img = identify(p)
        if expect is not None:
            try:
                img = assert_device(p, expect)
            except SystemExit as exc:
                print(str(exc))
                rc = 1
                continue
        if img.soc == "unknown":
            print(f"{img.path}: UNKNOWN (not a kernelcache fileset?)")
            rc = 1
            continue
        print(str(img))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
