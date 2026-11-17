#!/usr/bin/env python3
"""Resolve short kext names to unique fileset bundle ids.

Shared by CLI tools so import order cannot change matching rules.

Rules (in order):
  1. exact match against a known bundle id
  2. unique match on the last '.' component (e.g. AppleJPEGDriver)
  3. unique substring match (case-insensitive)
Ambiguous or empty results raise KextNameError. Callers must not fall through
to a silent zero — that is a false negative (missed table/handler).
"""
from __future__ import annotations


class KextNameError(ValueError):
    """No unique resolution for the requested kext name."""


def resolve_kext_name(name: str, known) -> str:
    """Return the unique bundle id matching `name` among `known` ids."""
    if not name:
        raise KextNameError("empty kext name")
    known = list(known)
    if name in known:
        return name

    last = [k for k in known if k.rsplit(".", 1)[-1] == name]
    if len(last) == 1:
        return last[0]
    if len(last) > 1:
        raise KextNameError(
            f"ambiguous last-component {name!r}: {sorted(last)}"
        )

    needle = name.lower()
    sub = [k for k in known if needle in k.lower()]
    if len(sub) == 1:
        return sub[0]
    if len(sub) > 1:
        raise KextNameError(
            f"ambiguous substring {name!r}: {sorted(sub)}"
        )
    raise KextNameError(f"no fileset entry matching {name!r}")
