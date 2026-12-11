#!/usr/bin/env python3
"""zone_map.py - reimplement XNU kalloc_type zone assignment on a kernelcache.

Sources of truth (apple-oss-distributions/xnu, osfmk/kern/kalloc.c):
  kalloc_type_cmp_fixed        : sort by (size-class idx, kt_signature, zv_name)
  kalloc_type_create_iterators_fixed : per-idx unique-signature count (prefix collapse)
  kalloc_type_apply_policy     : sig budget = 7/10 * kt_fixed_zones, min 2/size
  kalloc_type_distribute_budget: proportional split of the remaining budget
  kalloc_type_create_zones_fixed: zone for signature j = j % n_zones_sig
  kalloc_type_distribute_zone_for_type : same-signature type split into type-zones

Output: for the size class of a chosen size, the number of signature zones, and
which other signatures/types share the client's zone (the reclaim co-tenants).

Usage: zone_map.py <kernelcache> [target_size]
"""
import sys, os, struct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
from kext_callers import kext_regions

# osfmk/kern/kalloc.c kt_zone_cfg (__arm64__ includes the last two)
KT_ZONE_CFG = [16, 32, 48, 64, 80, 96, 128, 160, 192, 224, 256, 288, 368, 400,
               512, 576, 768, 1024, 1152, 1280, 1664, 2048, 4096, 6144, 8192,
               12288, 16384, 24576, 32768]
KT_VM        = 0x0010
KT_DATA_ONLY = 0x0008
KT_ZONES_FOR_SIZE_SIZE = 32
KT_FIXED_ZONES = 260          # ZSECURITY_CONFIG_KT_BUDGET, read from 24A446 @file 0xbc31b2
BASE = 0xfffffff007004000


def size_class_idx(size):
    for i, b in enumerate(KT_ZONE_CFG):
        if b >= size:
            return i
    return len(KT_ZONE_CFG) - 1


def enumerate_views(data, regions):
    def off_of(va):
        for f0, f1, v, kn, sn in regions:
            if v <= va < v + (f1 - f0):
                return f0 + (va - v)
        return None

    def cstr(off):
        if off is None:
            return None
        return data[off:off + 128].split(b"\0")[0].decode("ascii", "replace")

    def fix(w):
        return BASE + (int.from_bytes(w, "little") & 0xFFFFFFFF)

    views = []
    for f0, f1, v, kn, sn in regions:
        if sn != "__kalloc_type":
            continue
        for off in range(f0, f1 - 0x40 + 1, 0x40):
            name = cstr(off_of(fix(data[off + 0x10:off + 0x18])))
            sig = cstr(off_of(fix(data[off + 0x20:off + 0x28]))) or ""
            flags = int.from_bytes(data[off + 0x28:off + 0x2c], "little")
            size = int.from_bytes(data[off + 0x2c:off + 0x30], "little")
            if not name or not name.startswith(("site.", "_")) and "." not in name:
                # still keep: some names are bare type names
                pass
            if size == 0 or size > 32768:
                continue
            if flags & KT_VM:
                continue
            if flags & KT_DATA_ONLY:
                continue
            views.append((size, size_class_idx(size), sig, name, kn, flags))
    return views


def prize_views(views):
    """kalloc_type_cmp_fixed: (idx, signature, name)."""
    return sorted(views, key=lambda t: (t[1], t[2], t[3]))


def build_freq(views_sorted):
    """kalloc_type_create_iterators_fixed: per-idx unique/total signature counts."""
    n = len(KT_ZONE_CFG)
    freq = [0] * n          # unique signatures
    freq_total = [0] * n    # total distinct type names
    starts = []             # (idx, start_index, signature)
    p_idx = None
    p_sig = None
    p_name = None
    uniq = 0
    tot = 0
    for i, (size, idx, sig, name, kn, flags) in enumerate(views_sorted):
        if p_idx is None or idx != p_idx:
            if p_idx is not None:
                freq[p_idx] = uniq
                freq_total[p_idx] = tot
            uniq, tot = 1, 1
            p_idx, p_sig, p_name = idx, sig, name
            starts.append((idx, i, sig))
            continue
        # prefix-collapse: signatures are equivalent if one is a prefix of the other
        if not sig.startswith(p_sig):
            uniq += 1
            tot += 1
            starts.append((idx, i, sig))
            p_sig, p_name = sig, name
            continue
        p_sig = sig
        if name != p_name:
            tot += 1
            p_name = name
    if p_idx is not None:
        freq[p_idx] = uniq
        freq_total[p_idx] = tot
    return freq, freq_total, starts


def distribute_budget(freq_list, budget, min_zones_per_size):
    """kalloc_type_distribute_budget - returns kt_zones[], and the wasted count."""
    n = len(freq_list)
    kt_zones = [0] * n
    total_sig = 0
    min_sig = 0
    assigned = 0
    remaining = budget
    modulo = 0
    for i in range(n):
        sig_freq = freq_list[i]
        mz = min(min_zones_per_size, sig_freq)
        total_sig += sig_freq
        kt_zones[i] = mz
        min_sig += mz
    if remaining > total_sig:
        remaining = total_sig
    assert remaining >= min_sig, "budget below minimum"
    remaining -= min_sig
    total_sig -= min_sig
    assigned += min_sig
    # total_sig may be <= 0 when every class has < min_zones signatures
    for i in range(n):
        f = freq_list[i]
        if f < min_zones_per_size:
            continue
        numer = (f - min_zones_per_size) * remaining
        nz = numer // total_sig if total_sig else 0
        modulo += numer % total_sig if total_sig else 0
        if total_sig and modulo >= total_sig:
            nz += 1
            modulo -= total_sig
        if (nz + min_zones_per_size) > f:
            extra = nz + min_zones_per_size - f
            if total_sig:
                modulo += extra * total_sig
            nz -= extra
        kt_zones[i] += nz
        assigned += nz
    return kt_zones, remaining + min_sig - assigned


def apply_policy(freq, freq_total, budget):
    zbudget_sig = (7 * budget) // 10
    zbudget_type = budget - zbudget_sig
    ks, w1 = distribute_budget(freq, zbudget_sig, 2)
    kt, w2 = distribute_budget(freq_total, zbudget_type, 0)
    return ks, kt, w1 + w2


def zones_for_type(zones_total_type, unique_types, total_types, last_sig, carry):
    if zones_total_type == 0:
        return 0, carry
    zft = (zones_total_type * unique_types) // total_types
    n_mod = (zones_total_type * unique_types) % total_types
    carry += n_mod
    if ((unique_types > 3 and carry > 0) or carry >= total_types or (last_sig and carry > 0)):
        carry -= total_types
        zft += 1
    return zft, carry


def main():
    kc = sys.argv[1] if len(sys.argv) > 1 else "kernel-24A446.decompressed"
    target = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x148
    data = open(kc, "rb").read()
    regions = kext_regions(data)
    views = enumerate_views(data, regions)
    vs = prize_views(views)
    freq, freq_total, starts = build_freq(vs)
    ks, kt, wasted = apply_policy(freq, freq_total, KT_FIXED_ZONES)

    tgt_idx = size_class_idx(target)
    print("kernelcache: %s   kt_fixed_zones=%d  (zbudget_sig=%d zbudget_type=%d, wasted=%d)"
          % (os.path.basename(kc), KT_FIXED_ZONES, (7 * KT_FIXED_ZONES) // 10,
             KT_FIXED_ZONES - (7 * KT_FIXED_ZONES) // 10, wasted))
    print("total fixed views parsed: %d" % len(views))
    print()
    print("idx  bucket  unique_sig  total_types  zones_sig  zones_type  +shared")
    for i in range(len(KT_ZONE_CFG)):
        if freq[i] == 0:
            continue
        mark = "  <== TARGET" if i == tgt_idx else ""
        print("%3d  %6d  %10d  %11d  %9d  %10d%s"
              % (i, KT_ZONE_CFG[i], freq[i], freq_total[i], ks[i], kt[i], mark))

    u = freq[tgt_idx]
    z = ks[tgt_idx]
    print()
    print("TARGET size 0x%x -> bucket %d, unique signatures=%d, signature zones=%d"
          % (target, KT_ZONE_CFG[tgt_idx], u, z))
    if z == 0:
        print("  => ALL signatures in this class share ONE zone (sig budget starved)")
    elif u <= z:
        print("  => 1 signature per zone: NO cross-signature co-tenant from the wrap")
    else:
        per = (u + z - 1) // z
        print("  => wrap: each zone holds up to %d signatures; ~%d co-tenant signature(s) per zone"
              % (per, per - 1))
    print()
    print("views in bucket %d (size %d..%d), grouped by signature:"
          % (tgt_idx, KT_ZONE_CFG[tgt_idx - 1] + 1 if tgt_idx else 0, KT_ZONE_CFG[tgt_idx]))
    groups = {}
    for (size, idx, sig, name, kn, flags) in vs:
        if idx != tgt_idx:
            continue
        groups.setdefault((sig, name), []).append((size, kn))
    for (sig, name), lst in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        sizes = sorted(set(s for s, k in lst))
        print("   size=%-5s sig=%-44s %s" % (",".join(hex(s) for s in sizes), sig, name))


if __name__ == "__main__":
    main()
