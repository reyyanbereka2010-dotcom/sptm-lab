#!/usr/bin/env python3
"""Locate macOS KDK kernels and dSYMs without pinning one checkout layout.

The naming tools compare an iOS kernel against the macOS KDK of the same XNU
train.  The kernels used to live at a hardcoded path
(`lab/tmp_work/kdk_2672/full/KDK.pkg/Payload/System/Library/Kernels/...`), and
the dSYM path was spelled out a second time, so overriding one of them left the
other pointing at the old kernel.  Everything now goes through this module.

Environment overrides:

    KDK_DIR         directory holding kernel.release.* (any version)
    KDK_KERNEL      kernel basename, default kernel.release.t8142
    KDK_DIR_2672    per-version overrides, as used by the A/B naming passes
    KDK_DIR_270
    KDK_DIR_272

Resolution order for a version: KDK_DIR_<ver> -> lab/tmp_work/kdk_<ver>/...
-> lab/tmp_work/kdk_<nearest>/... -> /System/Library/Kernels.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG_REL = os.path.join("full", "KDK.pkg", "Payload", "System/Library/Kernels")
SYSTEM_KERNELS = "/System/Library/Kernels"
KNOWN_VERSIONS = ("2672", "270", "272")
DEFAULT_KERNEL = "kernel.release.t8142"

DSYM_REL = os.path.join("Contents", "Resources", "DWARF")


def _env(name):
    value = os.environ.get(name)
    return value.strip() if value and value.strip() else None


def kernel_name(name=None):
    return name or _env("KDK_KERNEL") or DEFAULT_KERNEL


def kdk_dir(version=None):
    """Return a directory that actually contains the requested kernel."""
    name = kernel_name()
    if version:
        override = _env("KDK_DIR_%s" % version)
        if override:
            return override
        candidates = [os.path.join(ROOT, "lab", "tmp_work", "kdk_%s" % version, PKG_REL)]
    else:
        override = _env("KDK_DIR")
        if override:
            return override
        candidates = [os.path.join(ROOT, "lab", "tmp_work", "kdk_%s" % v, PKG_REL)
                      for v in KNOWN_VERSIONS]
    candidates.append(SYSTEM_KERNELS)
    for cand in candidates:
        if os.path.exists(os.path.join(cand, name)):
            return cand
    return candidates[0]


def kernel(version=None, name=None):
    """Absolute path to the KDK kernel binary."""
    return os.path.join(kdk_dir(version), kernel_name(name))


def dsym(version=None, name=None):
    """Absolute path to the matching dSYM binary (same basename as kernel())."""
    kpath = kernel(version, name)
    return os.path.join(kpath + ".dSYM", DSYM_REL, os.path.basename(kpath))


def paths(version=None, name=None):
    return kernel(version, name), dsym(version, name)
