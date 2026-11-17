# decmpfs pointer-shaped readback audit — 2026-11-09

## Scope

This is an offline analysis of the existing A446 readbacks. It does not add
device runs, crash pressure, dereferences, or kernel writes. The samples are:

- `results/decmpfs_pull_2026-11-05/chunked-produce0-one_r1..r50.bin`
- `results/decmpfs_pull_2026-11-05/groom_ports_r1..r20.bin`
- `results/decmpfs_pull_2026-11-09/chunked-produce0-one_r1..r3.bin`
- the earlier 90-bin archive under `results/decmpfs_reads/`

Each file was decoded as little-endian qwords at 8-byte offsets. A value was
treated as a verified image pointer only if it fell inside a known A446
kernelcache segment. The comparison ranges are the previously decoded image
ranges, from `0xfffffff007004000` through `0xfffffff00b04c000`, including
`__TEXT`, `__PRELINK_TEXT`, `__DATA_CONST`, `__DATA_SPTM`, `__TEXT_EXEC`,
`__TEXT_BOOT_EXEC`, `__PRELINK_INFO`, `__DATA`, and `__LINKEDIT`.

## Result

**No captured qword is a verified pointer into the A446 kernelcache.** Image
range matches were zero in all three sample groups:

| sample | files | qwords | known-image matches | same nonzero qword at one offset |
|---|---:|---:|---:|---:|
| hostile `produce0` | 50 | 819,200 | 0 | 0 offsets stable in >=6 runs |
| fresh `produce0` | 3 | 49,152 | 0 | 0 offsets stable in >=2 runs |
| `groom_ports` | 20 | 327,680 | 0 | pattern/data matches, no image match |

The fresh three-run sample therefore does not strengthen the pointer-leak
claim. Its only high qwords were `0xffffffffffffffff` and
`0xffffffff00000001`, one occurrence each.

The earlier 90-bin archive adds no image hit. Its high-looking values are
mostly field-boundary or content patterns: `0xffffffff04000020`,
`0xffffef3304000020`, and `0xffffffbb04000020` straddle four-byte metadata
fields in the `chunked-zlib` output, while the repeated
`0xfffffef3b05041c8` family occurs inside the captured Safari/history record
around the byte sequence `b0 f3 fe ff`. Those values are not stable kernel
addresses.

## What the apparent pointers are

### Repeated `0xff949ead` words

The 50-run hostile set contains 6,734 qwords whose high 32 bits are
`0xff949ead`, spread over 41 files. The dominant values include:

- `0xff949eadff949ead` — 2,075 occurrences
- `0xff949ead2917191b` — 500 occurrences
- `0xff949ead5c35393e` — 346 occurrences

The raw bytes show the repeated four-byte sequence `ad 9e 94 ff` embedded in
otherwise structured data. It also appears in the lone r40 monotonic region.
This is a byte-pattern artifact, not a kernelcache address. The value family
does not match the A446 image ranges and does not recur at a stable offset.

### `groom_ports` values

The groomed captures contain known fill values such as
`0x4242424242424242` (6,144 occurrences),
`0x4343434343434343` (6,144), and `0x4747474747474747` (2,048). They also
contain the same `0xff949ead` byte-pattern family. These are consistent with
the documented spray and structured Mach-message residue; the pointer-shaped
classification does not establish that an `ipc_port` pointer survived.

### The r40 monotonic run

`chunked-produce0-one_r40.bin` contains 99 qwords at `+0xd220..+0xd530`
whose high 32 bits are all `0xffffffff`. The low 32-bit values form a
monotonic numeric sequence with 19 recurring deltas, but all 99 values are
outside the A446 image ranges and the sequence appears in only one of 50
runs. The exact `0xffffffff` high word and the 32-bit monotonic structure are
strongly consistent with sign-extended or otherwise structured 32-bit data,
not evidence of an array of kernel pointers. It remains residue of unknown
provenance, not a KASLR oracle.

### Mask and sentinel-like values

Values such as `0xfffffffe00000000`, `0xffffffff00000000`,
`0xffffffffffffffff`, and bit-cleared forms in the groomed set are sentinel,
mask, or residue candidates. They have no image-range membership, and their
repetition is not pointer validation.

### Highest-priority unresolved family

`chunked-produce0-one_r19.bin` contains four nearby aligned values:

```text
+0xcb18  0xffffff84af361640
+0xcb20  0xffffff84af3625d0
+0xcb70  0xffffff84af361638
+0xcb78  0xffffff84af3625c8
```

Their paired `-8` relationship makes this the most pointer-like residue in
the archive. It appears in one run only, has no exact match in the other
readbacks, and is outside the known A446 image; none of the four byte strings
occurs in the static kernelcache either. Without a live kernel address map or
a second independent capture, it is impossible to distinguish a kernel-heap
pointer tuple from a structured foreign-data artifact. It remains an
unresolved hypothesis, not a verified kernel pointer or KASLR leak.

## Tooling finding

The device-side classifier in `JBApp/DecmpfsSweep.swift` labels every value at
or above `0xfffffff000000000` as `kernel-text?` or `kernel-data/other?`. The
Python scorer in `lab/decmpfs_pull_score.py` similarly calls broad high-half
values `kernel-high`. Neither classifier checks image-range membership, page or
object alignment, pointer authentication, fixed-offset recurrence, or
structured-data provenance. Their labels should be read as **high-bit shape
only**, not as kernel-pointer findings.

## Conclusion

The decmpfs issue remains a confirmed, read-only disclosure of unstable
kernel-side residue. The pointer-shaped values do not establish a kernel
address leak, a usable KASLR oracle, kernel read/write, or a path to uid 0.
The `0xffffff84af...` tuple is the only remaining targeted follow-up, and its
single-run status is insufficient to promote it.
The strongest next step is a tooling-only classifier correction against exact
build-specific image ranges; repeating the device campaign is not justified by
these samples.
