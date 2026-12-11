"""
structmatch.py — structural function matching between com.apple.kernel binary
and the xnu-12377.121.6 source tree.

Phase 1: cstring table (regex, 16868 strings)
Phase 2: reference scanner (adrp+add/ldr, full function bodies, 20878 functions)
Phase 3: source string-literal extraction
Phase 4: string-overlap matching
Phase 5: validation + delta-row attribution
"""
import json, os, re, struct, sys, collections, bisect
import capstone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ioctl_audit as ia

TREE = '/path/to/sptm-resources/lab/tmp_work/xnu-12377.121.6'
KC = os.path.abspath('kernel-24A446.decompressed')

print("=== Phase 1: cstring table ===")
img = ia.Img(KC)
data = img.data
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
starts = img.starts
print(f"functions: {len(starts)}")

pattern = re.compile(rb'([\x20-\x7e]{6,256})\x00')
cstr_table = {}
for name, vm, vsz, fo, fsz in img.segs:
    if fsz == 0: continue
    seg_data = data[fo:fo+fsz]
    for m in pattern.finditer(seg_data):
        cstr_table[vm + m.start()] = m.group(1).decode('ascii')
print(f"cstring table: {len(cstr_table)} strings")

# fast lookup: va -> string, string -> vas
cstr_va_set = set(cstr_table.keys())

print("=== Phase 2: reference scanner ===")
fn_strs = {}
fn_info = {}
count = 0
for si in range(len(starts)):
    lo = starts[si]
    hi = starts[si+1] if si+1 < len(starts) else lo + 0x8000
    fo = img.fo(lo)
    if fo is None: continue
    code = data[fo:fo + (hi - lo)]
    insns = list(MD.disasm(code, lo))
    ncalls = sum(1 for i2 in insns if i2.mnemonic in ('bl', 'blr', 'braa', 'blraa'))
    strs = set()
    pages = {}
    for ins in insns:
        m = ins.mnemonic
        if m == 'adrp':
            try:
                reg = ins.reg_name(ins.operands[0].reg)
                pages[reg] = ins.operands[1].imm & 0xFFFFFFFFFFFFFFFF
            except: pass
        elif m in ('add', 'ldr', 'ldur', 'ldrsw', 'ldrb'):
            # check adrp+add: add xDst, xSrc, #imm
            if m == 'add' and len(ins.operands) >= 3:
                try:
                    src = ins.reg_name(ins.operands[1].reg)
                    imm = ins.operands[2].imm
                    addr = pages.get(src)
                    if addr is not None:
                        tgt = addr + imm
                        if tgt in cstr_va_set:
                            strs.add(cstr_table[tgt])
                except: pass
            # check adrp+ldr: ldr xDst, [xSrc, #imm]
            elif m in ('ldr', 'ldur', 'ldrsw', 'ldrb') and ins.operands:
                try:
                    o = ins.operands[0]
                    if o.type == capstone.arm64.ARM64_OP_MEM and o.mem.base:
                        b = ins.reg_name(o.mem.base)
                        addr = pages.get(b)
                        if addr is not None:
                            tgt = (addr + o.mem.disp) & 0xFFFFFFFFFFFFFFFF
                            if tgt in cstr_va_set:
                                strs.add(cstr_table[tgt])
                except: pass
    if strs:
        fn_strs[lo] = strs
    fn_info[lo] = dict(size=hi-lo, ncalls=ncalls, ninsn=len(insns))
    count += 1
    if count % 5000 == 0:
        print(f"  {count}/{len(starts)} scanned, {len(fn_strs)} with strings")

print(f"functions with string refs: {len(fn_strs)}")

# save binary fingerprints
json.dump(dict(
    fn_strs={hex(k): sorted(v) for k, v in fn_strs.items()},
    fn_info={hex(k): v for k, v in fn_info.items()},
), open('/tmp/structmatch_binary.json', 'w'))
print("saved binary side")

# === Phase 3: source string-literal extraction ===
print("=== Phase 3: source string-literal extraction ===")
src_files = []
for root, dirs, files in os.walk(TREE):
    for f in files:
        if f.endswith('.c'):
            src_files.append(os.path.join(root, f))
print(f"source .c files: {len(src_files)}")
for si_f, sf in enumerate(src_files):
    if si_f % 200 == 0: print(f'  src {si_f}/{len(src_files)}')

src_fn_strs = {}  # function name -> set of strings
src_fn_info = {}  # function name -> {file, line, nlines}
for si_f, sf in enumerate(src_files):
    rel = os.path.relpath(sf, TREE)
    try:
        content = open(sf, errors='replace').read()
    except: continue
    lines = content.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i]
        # function definition: name(args) at col 0, followed by '{'
        fname = None
        if re.match(r'^\w', line) and '(' in line and ';' not in line:
            if i + 1 < len(lines) and lines[i+1].strip() == '{':
                mm = re.search(r'(\w+)\s*\(', line)
                if mm: fname = mm.group(1)
            elif i > 0 and re.match(r'^[a-zA-Z_][\w *]*$', lines[i-1].strip()):
                mm = re.search(r'(\w+)\s*\(', line)
                if mm: fname = mm.group(1)
        if not fname: 
            i += 1; continue
        # find function body
        j = i; depth = 0; started = False
        while j < len(lines):
            depth += lines[j].count('{') - lines[j].count('}')
            if '{' in lines[j]: started = True
            if started and depth <= 0: break
            j += 1
        body = '\n'.join(lines[i:j+1])
        # extract string literals
        strs = set()
        for sm in re.finditer(r'"((?:[^"\\]|\\.)*)"', body):
            s = sm.group(1)
            if len(s) > 5:  # skip trivial strings
                strs.add(s)
        if strs:
            src_fn_strs[fname] = strs
            src_fn_info[fname] = dict(file=rel, line=i+1, nlines=j-i+1)
        i = j

print(f"source functions with strings: {len(src_fn_strs)}")

# === Phase 4: string-overlap matching ===
print("=== Phase 4: string-overlap matching ===")
# build reverse maps
bin_str_to_fns = collections.defaultdict(set)
for fva, strs in fn_strs.items():
    for s in strs:
        bin_str_to_fns[s].add(fva)
src_str_to_fns = collections.defaultdict(set)
for fname, strs in src_fn_strs.items():
    for s in strs:
        src_str_to_fns[s].add(fname)

# match: for each source function, find binary functions sharing strings
# score = |shared strings| / min(|src strings|, |bin strings|)
matches = []  # (source_fn, binary_fn, score, shared_strings)
for fname, src_strs in src_fn_strs.items():
    # find binary functions sharing any string
    candidates = collections.Counter()
    for s in src_strs:
        if s in bin_str_to_fns:
            for bfn in bin_str_to_fns[s]:
                candidates[bfn] += 1
    for bfn, shared in candidates.items():
        bin_strs = fn_strs.get(bfn, set())
        if not bin_strs: continue
        score = shared / min(len(src_strs), len(bin_strs))
        if score > 0.1:  # at least 10% overlap
            shared_strs = sorted(src_strs & bin_strs)
            matches.append(dict(src_fn=fname, bin_fn=hex(bfn), score=round(score, 3),
                                shared=shared, src_total=len(src_strs), bin_total=len(bin_strs),
                                shared_strs=shared_strs[:3]))

matches.sort(key=lambda m: -m['score'])
print(f"matches found: {len(matches)} (score > 0.1)")
for m in matches[:20]:
    print(f"  {m['src_fn']} <-> {m['bin_fn']}  score={m['score']} shared={m['shared']}/{m['src_total']},{m['bin_total']} strs={m['shared_strs']}")

json.dump(dict(
    matches=matches,
    fn_strs={hex(k): sorted(v) for k, v in fn_strs.items()},
    src_fn_strs={k: sorted(v) for k, v in src_fn_strs.items()},
    src_fn_info=src_fn_info,
), open('/tmp/structmatch_result.json', 'w'))
print("saved /tmp/structmatch_result.json")
