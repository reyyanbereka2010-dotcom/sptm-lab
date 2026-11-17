# decmpfs exact-image classifier recheck — 2026-11-10

## Scope

The previous decmpfs scorer treated broad high-half values as “kernel-high.”
That label was useful for triage but could create false positives: sentinels,
poison, and structured 32-bit residue can have the same high bits without
being pointers into the running kernel image. The scorer now uses the exact
file-backed segment ranges from `lab/kc/kernel-24A446.decompressed` and labels
other high-half values as `high-half-unverified`.

The scorer also gained an offline `--local-dir` mode so archived captures can
be replayed without another device run. This was a read-only host analysis;
no device pressure, dereference, kernel write, or crash trigger was added.

## Validation

```text
venv/bin/python -m unittest -q test_decmpfs_tooling.py
venv/bin/python -m py_compile lab/decmpfs_pull_score.py
```

Both passed. The regression test checks that an address inside the A446
kernelcache is classified as `kernelcache-24A446`, while a pointer-shaped
value outside the image is classified as `high-half-unverified`.

## Full archived replay

Input: `results/decmpfs_reads/*.bin` — 90 files and 1,085,440 aligned qwords.

| Capture family | Files | Exact A446 image matches | High-half-unverified | Stable nonzero offsets |
|---|---:|---:|---:|---:|
| `chunked-count-mismatch` | 8 | 0 | 0 | 0 |
| `chunked-produce0-all` | 8 | 0 | 0 | 0 |
| `chunked-produce0-one` | 8 | 0 | 3 | 0 |
| `chunked-short-last` | 8 | 0 | 0 | 0 |
| `chunked-valid` | 8 | 0 | 0 | 0 |
| `chunked-zlib-corrupt` | 8 | 0 | 8 | 0 |
| `groom` | 6 | 0 | 1 | 0 |
| `groom_ports` | 20 | 0 | 3 | 0 |
| `inline-size-mismatch` | 8 | 0 | 0 | 0 |
| `inline-valid` | 8 | 0 | 0 | 0 |
| **Total** | **90** | **0** | **15** | **0** |

The stability column uses the existing per-offset rule: a same nonzero qword
must recur at the same 8-byte offset in at least two runs. The three
`chunked-produce0-one` and three `groom_ports` high-half values are all
one-off values and none is in an A446 image segment. No captured value is a
verified A446 kernel text, data, or SPTM pointer.

## Verdict

The decmpfs disclosure remains a reproducible, bounded read of unstable
kernel-side residue. The classifier correction removes the unsupported
“kernel pointer” interpretation from the old high-half labels; it does not
remove the underlying disclosure. The archived evidence still provides no
KASLR oracle, no attacker-selected kernel address, and no kernel write. No
MiPhone rerun is justified by this result because the question was a false
positive in offline classification, not an unresolved device behavior.

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```
