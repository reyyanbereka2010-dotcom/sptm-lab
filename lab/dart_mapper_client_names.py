#!/usr/bin/env python3
"""docs/design/BYPASS_DESIGN.md §10 step 4 (d), phase 2: name IODARTMapperClient's handlers.

Resolves, from kernelcache bytes only:
  * the __TEXT.__cstring strings referenced by each selector handler of
    IODARTMapperClient::externalMethod (adrp+add constants), and
  * the symbol names of every direct call target in the same handlers,
    so the per-selector behavior can be named without running a thing.

Usage: dart_mapper_client_names.py [kernel.decompressed]
"""
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from dart_kext_analyze import find_fileset_entries  # noqa: E402

KC = sys.argv[1] if len(sys.argv) > 1 else "lab/kc/kernel-24A446.decompressed"
SYMPATH = KC + ".symbols.json"
data = open(KC, "rb").read()
syms = {int(k): v for k, v in json.load(open(SYMPATH)).items()}

fo, kvm, nm = next(e for e in find_fileset_entries(data)
                   if "iodartfamily" in e[2].lower())
print(f"{nm}: fileoff={fo:#x} vmaddr={kvm:#x}")


def vm2off(vm):
    return fo + (vm - kvm)


def cstring_at(vm):
    o = vm2off(vm)
    end = data.find(b"\0", o)
    if end < 0 or end - o > 256:
        return None
    try:
        return data[o:end].decode("ascii")
    except UnicodeDecodeError:
        return None


print("\n--- cstrings referenced by selector handlers ---")
for a in [0xfffffff00781d406, 0xfffffff00781e791, 0xfffffff00781d4b8,
          0xfffffff00781e7a0]:
    print(f"  {a:#x}: {cstring_at(a)!r}")

print("\n--- call targets ---")
targets = {
    0xfffffff009909158: "start of externalMethod gate",
    0xfffffff0099093d8: "sel 0xb path",
    0xfffffff0099090a8: "sel 0xb log path",
    0xfffffff009909398: "sel 0xb alt log path",
    0xfffffff009909108: "sel 0xb loop A",
    0xfffffff009909118: "sel 0xb loop B",
    0xfffffff009906cd0: "input copy helper",
    0xfffffff0098fbaf8: "common error path",
    0xfffffff009901ec0: "sel 0xd handler",
    0xfffffff009901db4: "sel 0xf handler",
    0xfffffff0099019f4: "sel 0xa handler",
    0xfffffff009901b60: "sel 0xc handler",
    0xfffffff009901c3c: "sel 0xe handler",
    0xfffffff009906e58: "externalMethod itself",
    0xfffffff0099092d8: "sel 0x10 string helper",
}
for t in sorted(targets):
    print(f"  {t:#x}: {syms.get(t, '<unnamed>')!r}   [{targets[t]}]")

print("\n--- nearest symbols below each target (demangled) ---")


def nearest(addr):
    best = max((a for a in syms if a <= addr), default=None)
    return best


for t in sorted(targets):
    a = nearest(t)
    if a is not None:
        off = t - a
        print(f"  {t:#x}: {syms[a]!r}+{off:#x}")
