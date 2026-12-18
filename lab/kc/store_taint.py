#!/usr/bin/env python3
"""store_taint.py — do any stores write through a pointer taken from user input?

The census (`store_sites.py`) stops at one level: destination register traced to
an argument. What matters for a write primitive is two levels:

    x2 -> IOExternalMethodArguments / scalar input
       -> [x2 + off] = structureInput (user buffer)
          -> [structureInput + off2] = a POINTER THE USER SUPPLIED
             -> str xN, [that pointer]        <-- primitive shape

This tool answers that per function. Provenance labels:

    argN        incoming argument register
    ins         register holding the external-method arguments struct
    in_field    value loaded out of that struct (attacker bytes)
    in_ptr      pointer taken from attacker bytes

A store whose base is `in_ptr` is reported, together with whether a conditional
branch sits between the pointer load and the store (a crude validation signal).

[INPUT]: one kernelcache fileset (indirect_calls.Image, default
         kernel-24A446.decompressed) and its exact function starts from
         LC_FUNCTION_STARTS via funcattr.
[OUTPUT]: per kext, the A_field_kernel / B_input_bytes store-site counts and
          the B sites with their guard flag; optional JSON.
[POS]: the store-provenance census of lab/kc. Provenance is reset at every EXACT
       function entry (funcattr / LC_FUNCTION_STARTS), not at a `pacibsp`
       prologue: the old reset missed a `bti c`-framed leaf function, so a label
       could leak in from the previous function. When the starts are
       unavailable the pass falls back to the `pacibsp` reset.

    ~/pwnenv/bin/python lab/kc/store_taint.py --kext com.apple.driver.AppleH11ANEInterface
"""
import argparse
import collections
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)

import capstone  # noqa: E402
import funcattr  # noqa: E402
import indirect_calls as IC  # noqa: E402

MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
MD.detail = False
ARGS = ["x%d" % i for i in range(8)]
STORES = ("str", "strb", "strh", "stur", "sturb", "sturh", "stp", "stnp")
LOADS = ("ldr", "ldur", "ldrb", "ldrh", "ldrsw")
FUNC_STARTS = 0x26


def uleb(buf, i):
    val, shift = 0, 0
    while True:
        b = buf[i]
        i += 1
        val |= (b & 0x7F) << shift
        if not b & 0x80:
            return val, i
        shift += 7


def func_starts(data, hdr, vm):
    off, size, out = None, None, []
    p = hdr + 32
    for _ in range(IC.u32(data, hdr + 16)):
        cmd, cs = IC.u32(data, p), IC.u32(data, p + 4)
        if cmd == FUNC_STARTS:
            off, size = IC.u32(data, p + 8), IC.u32(data, p + 12)
        p += cs
    if off is None:
        return []
    # Inside a fileset the load-command dataoff is relative to that fileset's
    # own Mach-O header, not to the kernelcache file.
    off = hdr + off
    i, addr = off, vm
    while i < off + size:
        d, i = uleb(data, i)
        if d == 0:
            break
        addr += d
        out.append(addr)
    return out


def analyse(body, vm, starts=None):
    """Linear pass; provenance resets at each EXACT function entry.

    `starts` is the LC_FUNCTION_STARTS set for the kext (funcattr). The old code
    reset only on a `pacibsp` prologue; that never reset at a `bti c`-framed
    leaf function, so a label could leak across the boundary. When `starts` is
    None the pass falls back to the `pacibsp` reset, unchanged from before.
    """
    reset_at = set(starts) if starts else None
    prov, when, branches = {}, {}, []
    hits = []
    for ins in MD.disasm(body, vm):
        m, ops = ins.mnemonic, ins.op_str
        if (ins.address in reset_at) if reset_at is not None else (m == "pacibsp"):
            # Seed the incoming argument registers; without this no register is
            # ever labelled and the scan reports zero by construction.
            prov = {a: "arg%d" % i for i, a in enumerate(ARGS)}
            when, branches = {}, []
        elif m in ("mov", "orr") and ops.count(",") == 1:
            d, s = [t.strip() for t in ops.split(",")]
            if s in prov:
                prov[d] = prov[s]
                when[d] = when.get(s, 0)
            else:
                prov.pop(d, None)
        elif m in LOADS and "[" in ops:
            d = ops.split(",")[0].strip()
            base = ops[ops.find("[") + 1:ops.find("]")].split(",")[0].strip()
            p = prov.get(base)
            if p == "arg2":
                prov[d] = "ins"
            elif p == "ins":
                prov[d] = "in_field"
            elif p == "in_field":
                prov[d] = "in_ptr"
            elif p == "in_ptr":
                prov[d] = "in_ptr2"
            else:
                prov.pop(d, None)
            when[d] = ins.address
        elif m in STORES and "[" in ops:
            base = ops[ops.find("[") + 1:ops.find("]")].split(",")[0].strip()
            p = prov.get(base)
            if p in ("in_field", "in_ptr"):
                # A = destination is a pointer stored in an arguments field
                #     (kernel-written: structureOutput and friends).
                # B = destination is a pointer read out of memory that an
                #     arguments field points to (attacker bytes when that field
                #     is structureInput).
                start = when.get(base, ins.address)
                guarded = any(start < b <= ins.address for b in branches)
                hits.append((ins.address,
                             "A_field_kernel" if p == "in_field" else "B_input_bytes",
                             guarded))
        elif m.startswith("b.") or m in ("cbz", "cbnz", "tbz", "tbnz"):
            branches.append(ins.address)
        elif m in ("add", "sub") and ops.count(",") == 2:
            d = ops.split(",")[0].strip()
            s2 = ops.split(",")[1].strip()
            if s2 in prov:
                prov[d] = prov[s2]
                when[d] = when.get(s2, ins.address)
            else:
                prov.pop(d, None)
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kext", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    img = IC.Image()
    fa = funcattr.FuncAttr(data=img.data)

    def full_name(nm):
        """Resolve a short OPENABLE component to the fileset's exact kext id."""
        for n, _h in img.fs:
            if nm == n:
                return n
        for n, _h in img.fs:
            if nm in n:
                return n
        return nm

    names = ([args.kext] if args.kext else
             sorted(n for n, _h in img.fs if any(k in n for k in IC.OPENABLE)))
    report = {}
    for name in names:
        hdr = img.kext(name)
        seg = next((s for s in IC.segments(img.data, hdr) if s[0] == "__TEXT_EXEC"), None)
        if not seg:
            print("%-44s no __TEXT_EXEC" % name)
            continue
        _n, vm, fo, fs, _s = seg
        starts = fa.starts_for(full_name(name))
        if starts:
            starts = [s for s in starts if vm <= s < vm + fs]
        hits = analyse(img.data[fo:fo + fs], vm, starts)
        b_sites = [h for h in hits if h[1] == "B_input_bytes"]
        unguarded = [h for h in b_sites if not h[2]]
        a_sites = [h for h in hits if h[1] == "A_field_kernel"]
        report[name] = {"A_field_kernel": len(a_sites),
                        "B_input_bytes": len(b_sites),
                        "B_unguarded": len(unguarded),
                        "sample": [[hex(a), cls, g] for a, cls, g in b_sites[:12]]}
        print("%-44s A(kernel field)=%-4d B(input bytes)=%-3d B unguarded=%d"
              % (name, len(a_sites), len(b_sites), len(unguarded)))
        for a, cls, g in b_sites[:6]:
            print("    0x%x  %s guarded_between=%s" % (a, cls, g))

    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w") as f:
            json.dump(report, f, indent=1)
        print("wrote %s" % args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
