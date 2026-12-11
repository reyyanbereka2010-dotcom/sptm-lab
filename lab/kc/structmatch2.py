"""
structmatch2.py — Phases 3-5 of structural function matching, loading the
cached binary fingerprints from structmatch.py Phase 1-2.

Phase 3 v2: linear depth-pass source parser (no unbounded brace scans);
            per-file early-out: files with no binary-string hits are skipped
            after one regex pass.
Phase 4: string-overlap matching (score = shared / min(|src|, |bin|)).
Phase 5: validation on named probes + delta-cstring attribution.
"""
import json, os, re, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TREE = '/path/to/sptm-resources/lab/tmp_work/xnu-12377.121.6'
BIN_CACHE = '/tmp/structmatch_binary.json'
OUT = '/tmp/structmatch_result.json'
MAX_FILE_BYTES = 300_000

# ---------- load cached binary side ----------
blob = json.load(open(BIN_CACHE))
bin_fn_strs = {int(k, 16): set(v) for k, v in blob['fn_strs'].items()}
bin_fn_info = {int(k, 16): v for k, v in blob['fn_info'].items()}
print(f"binary side: {len(bin_fn_strs)} functions with string refs")

# ---------- helpers ----------

SUFFIX_RE = re.compile(r' ?@%s:%d$')

def match_key(s):
    """Panic/assert macros concatenate ' @%s:%d' onto the literal, so the
    binary string is the source literal plus that suffix. Strip it on both
    sides so the two forms compare equal."""
    return SUFFIX_RE.sub('', s)

bin_strings = set()
for s in bin_fn_strs.values():
    bin_strings.update(s)
bin_keys = set()
for s in bin_strings:
    k = match_key(s)
    if len(k) >= 6:
        bin_keys.add(k)
print(f"binary string set: {len(bin_strings)} -> {len(bin_keys)} match keys")

def decode_source_literal(s):
    """Source literal body -> printable string comparable with binary cstrings.
    Binary cstrings are maximal printable runs, so truncate at the first
    control byte after applying C escapes."""
    try:
        dec = s.encode('ascii', 'replace').decode('unicode_escape', 'ignore')
    except Exception:
        return None
    out = []
    for ch in dec:
        if ord(ch) < 0x20 or ord(ch) == 0x7f:
            break
        out.append(ch)
    r = ''.join(out)
    return r if len(r) >= 6 else None

LIT_RE = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
BLOCK_RE = re.compile(r'/\*.*?\*/', re.S)
LINE_RE = re.compile(r'//[^\n]*')
NAME_RE = re.compile(r'(\w+)\s*\([^;{}]*$')

def function_spans(lines):
    """Yield (start, end, name) for top-level brace blocks. Single linear pass."""
    depth = 0
    start = None
    for idx, ln in enumerate(lines):
        d = ln.count('{') - ln.count('}')
        if depth == 0 and d > 0:
            start = idx
            # name: last identifier( in the header lines before the brace
            name = None
            for back in range(idx, max(idx - 8, -1), -1):
                m = NAME_RE.search(lines[back])
                if m:
                    name = m.group(1)
                    break
        depth += d
        if depth == 0 and start is not None:
            yield (start, idx, name or f'?@{start+1}')
            start = None

# ---------- Phase 3 ----------
print("=== Phase 3: source string-literal extraction ===")
src_files = []
for root, dirs, files in os.walk(TREE):
    dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('tests', 'tools', 'cmake', 'BUILD')]
    for f in files:
        if f.endswith('.c'):
            src_files.append(os.path.join(root, f))
print(f"source .c files: {len(src_files)}")

src_fn_strs = {}
src_fn_info = {}
src_file_strs = {}   # rel file -> set of match keys (all literals, for delta attribution)
n_skip = 0
t_files = 0
for si, sf in enumerate(src_files):
    if si % 400 == 0:
        print(f"  src {si}/{len(src_files)} fns={len(src_fn_strs)} skipped={n_skip}")
    rel = os.path.relpath(sf, TREE)
    try:
        if os.path.getsize(sf) > MAX_FILE_BYTES:
            n_skip += 1
            continue
        raw = open(sf, errors='replace').read()
    except Exception:
        n_skip += 1
        continue
    code = LINE_RE.sub(' ', BLOCK_RE.sub(' ', raw))
    fkeys = set()
    for m in LIT_RE.finditer(code):
        s = decode_source_literal(m.group(1))
        if s:
            fkeys.add(match_key(s))
    if not fkeys:
        n_skip += 1
        continue
    src_file_strs[rel] = fkeys
    if not (fkeys & bin_keys):
        n_skip += 1
        continue
    t_files += 1
    lines = code.split('\n')
    for (a, b, name) in function_spans(lines):
        body = '\n'.join(lines[a:b + 1])
        strs = set()
        for m in LIT_RE.finditer(body):
            s = decode_source_literal(m.group(1))
            if s:
                k = match_key(s)
                if k in bin_keys:
                    strs.add(k)
        if strs and name and not name.startswith('?'):
            src_fn_strs[name] = strs
            src_fn_info[name] = dict(file=rel, line=a + 1, nlines=b - a + 1)

print(f"files with binary-string hits: {t_files} (skipped {n_skip})")
print(f"source functions with strings: {len(src_fn_strs)}")

# ---------- Phase 4 ----------
print("=== Phase 4: string-overlap matching ===")
bin_str_to_fns = collections.defaultdict(set)
for fva, strs in bin_fn_strs.items():
    for s in strs:
        bin_str_to_fns[match_key(s)].add(fva)

matches = []
for fname, src_strs in src_fn_strs.items():
    cand = collections.Counter()
    for s in src_strs:
        for bfn in bin_str_to_fns.get(s, ()):
            cand[bfn] += 1
    for bfn, shared in cand.items():
        bin_strs = bin_fn_strs[bfn]
        score = shared / min(len(src_strs), len(bin_strs))
        if score >= 0.1:
            matches.append(dict(src_fn=fname, src_file=src_fn_info[fname]['file'],
                                src_line=src_fn_info[fname]['line'],
                                bin_fn=hex(bfn), score=round(score, 3),
                                shared=shared, src_total=len(src_strs),
                                bin_total=len(bin_strs)))
matches.sort(key=lambda m: -m['score'])
print(f"matches found: {len(matches)} (score >= 0.1)")

# ---------- Phase 5: validation probes ----------
print("=== Phase 5: validation + attribution ===")
by_src = collections.defaultdict(list)
for m in matches:
    by_src[m['src_fn']].append(m)

for probe in ('knote_post', 'knote_lock_ctx_find', 'kalloc_type_create_zone_for_size',
              'bpf_release_d', 'igi_free', 'rtrequest_common_locked',
              'mac_policy_register', 'sched_edge_pset_cumulative_count_incr'):
    hits = by_src.get(probe)
    if hits:
        best = sorted(hits, key=lambda m: -m['score'])[:3]
        print(f"  PROBE {probe}: " +
              '; '.join(f"{h['bin_fn']} sc={h['score']} shared={h['shared']}/{h['src_total']},{h['bin_total']} {h['src_file']}:{h['src_line']}" for h in best))
    else:
        print(f"  PROBE {probe}: no match")

# top matches summary
for m in matches[:15]:
    print(f"  TOP {m['src_fn']} <-> {m['bin_fn']} sc={m['score']} shared={m['shared']}/{m['src_total']},{m['bin_total']} {m['src_file']}:{m['src_line']}")

# named taint candidates from the audit fronts (addresses are low-32 of the
# kernel VA; reconstitute the full pointer)
NAMED = {
    '0xa25a6d8': 'EVFILT_PROC/SIGNAL kevent registration candidate',
    '0xa262e00': 'flag-bitmap cluster candidate',
    '0xa4492e4': 'kalloc_type_impl zone-index candidate',
}
bin_by_va = {int(m['bin_fn'], 16): m for m in matches}
for addr, why in NAMED.items():
    v = 0xfffffff000000000 + int(addr, 16)
    m = bin_by_va.get(v)
    if m:
        print(f"  NAMED {addr} ({why}): {m['src_fn']} {m['src_file']}:{m['src_line']} sc={m['score']} shared={m['shared']}/{m['src_total']},{m['bin_total']}")
    else:
        strs = bin_fn_strs.get(v, set())
        if strs:
            best, bs = None, 0
            for fn, ss in src_fn_strs.items():
                ov = len({match_key(x) for x in strs} & ss)
                if ov > bs:
                    bs, best = ov, fn
            if best:
                print(f"  NAMED {addr} ({why}): fn has {len(strs)} strings; best src overlap {best} {src_fn_info[best]['file']}:{src_fn_info[best]['line']} ({bs} shared)")
            else:
                print(f"  NAMED {addr} ({why}): fn has {len(strs)} strings, no source overlap")
        else:
            print(f"  NAMED {addr} ({why}): function has no string refs (needs Phase-2 rescan or xref chain)")

# delta-cstring attribution: added cstrings from the 24B156 diff report identify
# changed functions; map each to the matching 24A446-area functions by name.
attr = {}
DELTA_MD = ('/path/to/sptm-lab/.analysis/27.2.1_24B156/diff/'
            'a446_to_b156_verified_2026-11-22/iOS_27_0_1_24A446_vs_'
            'iOS_27_2_1_24B156_verified/KEXTS/com.apple.kernel.md')
try:
    dtxt = open(DELTA_MD).read()
    dsec = dtxt.split('CStrings:')[-1]
    added = [l[2:].strip('"') for l in dsec.splitlines() if l.startswith('+ "')]
    removed = [l[2:].strip('"') for l in dsec.splitlines() if l.startswith('- "')]
    print(f"  delta cstrings added in B156: {len(added)}, removed: {len(removed)}")
    # locate each added string in the source tree (file -> enclosing function);
    # a hit names the subsystem where the B156 change landed
    attr = {}
    for s in added:
        k = match_key(decode_source_literal(s) or s)
        files = [f for f, ks in src_file_strs.items() if k in ks]
        if not files:
            continue
        entries = []
        for rel in files[:3]:
            fn = None
            try:
                code = LINE_RE.sub(' ', BLOCK_RE.sub(' ', open(os.path.join(TREE, rel), errors='replace').read()))
                lines = code.split('\n')
                for (a, b, name) in function_spans(lines):
                    body = '\n'.join(lines[a:b + 1])
                    for mm in LIT_RE.finditer(body):
                        ds = decode_source_literal(mm.group(1))
                        if ds and match_key(ds) == k:
                            fn = f"{name}:{a+1}"
                            break
                    if fn: break
            except Exception:
                pass
            entries.append(f"{rel}::{fn or '?'}")
        attr[k] = entries
    print(f"  delta cstrings attributed to source: {len(attr)}/{len(added)}")
    for k in list(attr)[:14]:
        print(f"    \"{k[:58]}\" -> {attr[k]}")
    missing = [a for a in added if match_key(decode_source_literal(a) or a) not in attr]
    if missing:
        print(f"  unattributed added strings ({len(missing)}): {[m[:48] for m in missing[:8]]}")
except FileNotFoundError:
    print("  delta report not found; skipping delta attribution")

json.dump(dict(matches=matches,
               src_fn_strs={k: sorted(v) for k, v in src_fn_strs.items()},
               src_fn_info=src_fn_info,
               delta_attr=attr),
          open(OUT, 'w'))
print(f"saved {OUT}")
