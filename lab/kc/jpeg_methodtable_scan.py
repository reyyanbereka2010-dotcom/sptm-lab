#!/usr/bin/env python3
"""Scan the decompressed 27.0.1 kernelcache for static user-client method
tables in three shapes (xnu IOUserClient.h):
  legacy IOExternalMethod        stride 32: obj, func, flags, c0, c1
  IOExternalMethodDispatch       stride 24: func, c0, c1s, c2s, c3s
  IOExternalMethodDispatch2022   stride 40: func, 4 counts, allowAsync, ent*
Reports runs near the AppleJPEGDriver* kext text (route (c) ABI)."""
import struct, json, bisect

KC = "/Users/USER/sptm-lab/lab/kc/kernel-24A446.decompressed"
SYM = "/Users/USER/sptm-lab/lab/kc/kernel-24A446.decompressed.symbols.json"
f = open(KC, "rb").read()
ncmds = struct.unpack_from("<I", f, 16)[0]
segs = []
off = 32
for _ in range(ncmds):
    cmd, cmdsize = struct.unpack_from("<II", f, off)
    if cmd == 0x19:
        name = f[off+8:off+24].rstrip(b"\0").decode()
        vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<QQQQ", f, off+24)
        segs.append((name, vmaddr, vmsize, fileoff, filesize))
    off += cmdsize

def f2v(fo):
    for name, va, vs, f0, fs in segs:
        if f0 <= fo < f0 + fs:
            return va + (fo - f0)
    return None

syms = {int(k): v for k, v in json.load(open(SYM)).items()}
saddrs = sorted(syms)
def nearest(v):
    i = bisect.bisect(saddrs, v)
    if i and 0 <= v - saddrs[i-1] < 0x2000:
        return syms[saddrs[i-1]]
    return None

exec_seg = [s for s in segs if s[0] == "__TEXT_EXEC"][0]
prelink_seg = [s for s in segs if s[0] == "__PRELINK_TEXT"][0]
text_lo = exec_seg[1]
text_hi = exec_seg[1] + exec_seg[2]
str_lo = prelink_seg[1]
str_hi = prelink_seg[1] + prelink_seg[2]
BASE = segs[0][1]  # image base (first segment vmaddr) for chained-fixup targets
print("image base", hex(BASE))

def decode(word):
    """Decode a data word as a pointer. 0 -> NULL. Data is not rebased:
    chained-fixup rebase entries carry the target as image-relative offset
    in the low 32 bits."""
    if word == 0:
        return 0
    t = word & 0xFFFFFFFF
    return BASE + t

jpeg_ctors = [18446744005137351256, 18446744005137381892, 18446744005137399708]
print("jpeg ctor anchors:", [hex(a) for a in jpeg_ctors])


VARSZ = 0xFFFFFFFF
def cnt_ok(c):
    return c == VARSZ or c <= 0x10000

def check_legacy(buf):
    obj, func, flags, c0, c1 = struct.unpack_from("<QQQII", buf)
    if func == 0 and obj == 0:
        return ("hole", 0)
    func = decode(func)
    if not (text_lo <= func < text_hi):
        return None
    if flags > 0x7F or (flags & 0xF) > 4:
        return None
    if not (cnt_ok(c0) and cnt_ok(c1)):
        return None
    return (obj, func, flags, c0, c1)

def check_dispatch(buf):
    func = struct.unpack_from("<Q", buf)[0]
    if func == 0:
        return ("hole", 0)
    func = decode(func)
    if not (text_lo <= func < text_hi):
        return None
    counts = struct.unpack_from("<IIII", buf, 8)
    if not all(cnt_ok(c) for c in counts):
        return None
    return (func,) + counts

def check_dispatch2022(buf):
    func, c0, c1, c2, c3, allow = struct.unpack_from("<QIIIII", buf[:40])
    if func == 0:
        return ("hole", 0)
    func = decode(func)
    if not (text_lo <= func < text_hi):
        return None
    if not all(cnt_ok(c) for c in (c0, c1, c2, c3)):
        return None
    if allow > 1:
        return None
    ent = decode(struct.unpack_from("<Q", buf, 32)[0])
    if ent != 0 and not (str_lo <= ent < str_hi):
        return None
    return (func, c0, c1, c2, c3, allow, ent)

SHAPES = [("legacy32", 32, check_legacy),
          ("dispatch24", 24, check_dispatch),
          ("dispatch2022_40", 40, check_dispatch2022)]

MAX_HOLE = 4
def scan(shape, stride, check):
    runs = []
    for name, va, vs, fo, fs in segs:
        if name not in ("__DATA_CONST", "__DATA", "__TEXT"):
            continue
        n = fs - stride
        i = 0
        while i < n:
            if check(f[fo+i:fo+i+stride]):
                j = i
                ents = []
                holes = 0
                while j < n:
                    r = check(f[fo+j:fo+j+stride])
                    if r is None:
                        break
                    if r[0] == "hole":
                        holes += 1
                        if holes > MAX_HOLE:
                            break
                        ents.append((f2v(fo+j), None))
                    else:
                        ents.append((f2v(fo+j), r))
                    j += stride
                real = [e for e in ents if e[1] is not None]
                if len(real) >= 3:
                    runs.append((real, ents))
                i = j + stride
            else:
                i += 8
    return runs

def near_jpeg(ents):
    funcs = [e[1][0] for e in ents]
    lo, hi = min(funcs), max(funcs)
    return any(abs(lo - c) < 0x80000 and abs(hi - c) < 0x80000 for c in jpeg_ctors)

allruns = {}
for sname, stride, check in SHAPES:
    runs = scan(sname, stride, check)
    big = [r for r in runs if len(r[0]) >= 6]
    print(sname, "runs:", len(runs), ">=6 entries:", len(big))
    allruns[sname] = (stride, runs)
    jr = [r for r in runs if near_jpeg(r[0])]
    print(sname, "jpeg-near runs:", len(jr))
    for real, ents in jr:
        print(" === %s array @ %s entries(real=%d)" % (sname, hex(real[0][0]), len(real)))
        k = 0
        for va, r in ents:
            if r is None:
                print("   s%-2d <hole>" % k)
            elif sname == "legacy32":
                obj, func, flags, c0, c1 = r
                print("   s%-2d obj=%s func=%s(%s) flags=0x%x c0=%s c1=%s"
                      % (k, hex(obj), hex(func), nearest(func) or "?", flags, hex(c0), hex(c1)))
            elif sname == "dispatch24":
                func, c0, c1, c2, c3 = r
                print("   s%-2d func=%s(%s) in-scalar=%s in-struct=%s out-scalar=%s out-struct=%s"
                      % (k, hex(func), nearest(func) or "?", c0, hex(c1), c2, hex(c3)))
            else:
                func, c0, c1, c2, c3, allow, ent = r
                print("   s%-2d func=%s(%s) in-scalar=%s in-struct=%s out-scalar=%s out-struct=%s async=%d ent=%s"
                      % (k, hex(func), nearest(func) or "?", c0, hex(c1), c2, hex(c3), allow,
                         hex(ent) if ent else "0"))
            k += 1
