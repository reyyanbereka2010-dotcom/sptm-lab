"""
structmatch_delta.py — attribute the 24B156 kernel delta cstrings to code.

For each cstring added in B156 (from the verified A446-vs-B156 kernel report):
  1. locate its VA in the B156 image cstrings
  2. find adrp+add references in B156 __TEXT_EXEC (single indexing pass
     bucketed by add imm12, then per-string page check)
  3. vote the referencing window's neighboring string references into A446
     functions via the cached structmatch binary fingerprints, giving the
     source-file attribution of the changed function

Output: /tmp/delta_attribution.json
"""
import json, os, re, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ioctl_audit as ia

B156 = ('/path/to/sptm-lab/.analysis/27.2.1_24B156/verified_extract/'
        '24B156__iPhone14,6/kernelcache.release.iPhone14,6')
DELTA_MD = ('/path/to/sptm-lab/.analysis/27.2.1_24B156/diff/'
            'a446_to_b156_verified_2026-11-22/iOS_27_0_1_24A446_vs_'
            'iOS_27_2_1_24B156_verified/KEXTS/com.apple.kernel.md')
A446 = '/path/to/sptm-lab/lab/kc/kernel-24A446.decompressed'
TREE = '/path/to/sptm-resources/lab/tmp_work/xnu-12377.121.6'

SUFFIX_RE = re.compile(r' ?@%s:%d$')
def match_key(s):
    return SUFFIX_RE.sub('', s)

# ---------- parse delta report ----------
dtxt = open(DELTA_MD).read()
dsec = dtxt.split('CStrings:')[-1]
added = [l[2:].strip('"') for l in dsec.splitlines() if l.startswith('+ "')]
print(f"delta cstrings added in B156: {len(added)}")

# ---------- B156 image ----------
img = ia.Img(B156)
data = img.data
pattern = re.compile(rb'([\x20-\x7e]{6,256})\x00')
b156_cstr = {}
for name, vm, vsz, fo, fsz in img.segs:
    if fsz == 0: continue
    seg = data[fo:fo + fsz]
    for m in pattern.finditer(seg):
        b156_cstr[vm + m.start()] = m.group(1).decode('ascii')
print(f"B156 cstrings: {len(b156_cstr)}")

tex = next((s for s in img.segs if s[0] == '__TEXT_EXEC'), None)
TEXVM, TEXFO, TEXSZ = tex[1], tex[3], tex[4]
print(f"B156 __TEXT_EXEC vm={hex(TEXVM)} fo={hex(TEXFO)} sz={hex(TEXSZ)}")

# ---------- index all add-immediates in __TEXT_EXEC (one pass) ----------
# add Xd, Xn, #imm  -> 0x91000000 | (imm12<<10) | (Rn<<5) | Rd
adds_by_imm = collections.defaultdict(list)
for o in range(TEXFO, TEXFO + TEXSZ, 4):
    w = int.from_bytes(data[o:o + 4], 'little')
    if (w & 0xFF000000) == 0x91000000:
        imm12 = (w >> 10) & 0xFFF
        adds_by_imm[imm12].append(o)
print(f"add-instruction index: {sum(len(v) for v in adds_by_imm.values())} adds, "
      f"{len(adds_by_imm)} distinct imm12")

def find_string_refs(va):
    """adrp+add pairs in __TEXT_EXEC computing va."""
    lo12 = va & 0xFFF
    page = va & ~0xFFF
    out = []
    for o in adds_by_imm.get(lo12, ()):
        w = int.from_bytes(data[o:o + 4], 'little')
        rn = (w >> 5) & 31
        pc = TEXVM + (o - TEXFO)
        for back in range(o - 4, max(o - 4096, TEXFO), -4):
            w2 = int.from_bytes(data[back:back + 4], 'little')
            if (w2 & 0x9F000000) == 0x90000000:
                rd = w2 & 31
                if rd != rn: continue
                immlo = (w2 >> 29) & 3
                immhi = (w2 >> 5) & 0x7FFFF
                imm = (immhi << 2) | immlo
                if imm & (1 << 20): imm -= 1 << 21
                adrp_page = (((TEXVM + (back - TEXFO)) & ~0xFFF) + (imm << 12)) & 0xFFFFFFFFFFFFFFFF
                if adrp_page == page:
                    out.append(pc)
                    break
    return out

def window_string_votes(pc, radius=0x800):
    """Strings referenced in [pc-radius, pc+radius]; returns list of strings."""
    lo = max(pc - radius, TEXVM)
    hi = min(pc + radius, TEXVM + TEXSZ)
    pages = {}
    strs = []
    for o in range(TEXFO + (lo - TEXVM), TEXFO + (hi - TEXVM), 4):
        w = int.from_bytes(data[o:o + 4], 'little')
        if (w & 0x9F000000) == 0x90000000:  # adrp
            immlo = (w >> 29) & 3
            immhi = (w >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20): imm -= 1 << 21
            pages[w & 31] = (((TEXVM + (o - TEXFO)) & ~0xFFF) + (imm << 12)) & 0xFFFFFFFFFFFFFFFF
        elif (w & 0xFF000000) == 0x91000000:  # add imm
            imm12 = (w >> 10) & 0xFFF
            src = (w >> 5) & 31
            p = pages.get(src)
            if p is not None:
                tgt = (p + imm12) & 0xFFFFFFFFFFFFFFFF
                s = b156_cstr.get(tgt)
                if s: strs.append(s)
    return strs

# ---------- A446 side for voting ----------
blob = json.load(open('/tmp/structmatch_binary.json'))
bin_fn_strs = {int(k, 16): set(v) for k, v in blob['fn_strs'].items()}
a446_keys_to_fns = collections.defaultdict(set)
for fva, strs in bin_fn_strs.items():
    for s in strs:
        a446_keys_to_fns[match_key(s)].add(fva)
img_a = ia.Img(A446)
pattern_a = re.compile(rb'([\x20-\x7e]{6,256})\x00')
a446_cstr = {}
for name, vm, vsz, fo, fsz in img_a.segs:
    if fsz == 0: continue
    seg = img_a.data[fo:fo + fsz]
    for m in pattern_a.finditer(seg):
        a446_cstr[vm + m.start()] = m.group(1).decode('ascii')
a446_str_set = set(a446_cstr.values())
print(f"A446 cstrings: {len(a446_cstr)}")

def a446_votes(ref_window_strs):
    """Map B156 window strings (that also exist in A446) to A446 functions."""
    votes = collections.Counter()
    for s in ref_window_strs:
        if s not in a446_str_set:
            continue
        for f in a446_keys_to_fns.get(match_key(s), ()):
            votes[f] += 1
    return votes

# ---------- run attribution ----------
results = []
for s in added:
    vas = [va for va, v in b156_cstr.items() if v == s]
    refs = []
    votes = collections.Counter()
    for va in vas:
        r = find_string_refs(va)
        refs.extend(r)
        for pc in r:
            votes.update(a446_votes(window_string_votes(pc)))
    top = votes.most_common(3)
    entry = dict(string=s, n_vas=len(vas), n_refs=len(refs),
                 refs=[hex(x) for x in refs[:8]],
                 a446_votes=[(hex(f), n) for f, n in top])
    results.append(entry)

n_located = sum(1 for e in results if e['n_refs'])
n_voted = sum(1 for e in results if e['a446_votes'])
print(f"added strings located in B156 refs: {n_located}/{len(added)}")
print(f"added strings with A446 neighborhood votes: {n_voted}/{len(added)}")
for e in results:
    if e['n_refs'] or e['a446_votes']:
        print(f"  \"{e['string'][:56]}\" refs={e['refs'][:3]} votes={[f'{v}:{n}' for v, n in e['a446_votes']]}")

json.dump(results, open('/tmp/delta_attribution.json', 'w'))
print("saved /tmp/delta_attribution.json")
