# G14 decmpfs read disclosure — clean positive

**Date:** 2026-11-21  
**Device:** MiPhone, iPhone SE 3 / `iPhone14,6`, iOS 27.0.1 / `24A446`  
**App:** `com.sptm-lab.SPBYHelper2`, uid/euid/gid `501/501/501`  
**Transport:** USB `iproxy`, helper endpoint `127.0.0.1:2224`

## Result

This is a **clean positive for a bounded kernel-memory disclosure** through the
chunked `com.apple.decmpfs` zlib path. It is **not** arbitrary kernel read,
kernel write, kernel R/W, KASLR disclosure, or privilege escalation.

The hostile `chunked-produce0-one` vector has a valid zlib stream in chunk 0
that inflates to zero bytes. The file advertises two 64 KiB chunks. On all
three repeats, the device reported the advertised `stat=131072` and returned a
131072-byte buffer. The first 64 KiB contained changing residue. The second
64 KiB was zero-filled instead of the expected second chunk.

## Device procedure

The helper was reinstalled from the known-good signed Nov-09 IPA. Because the
install created a fresh app container, the complete vector was restored from
the archived `bae2882b` bundle, including `rfork.bin`, `original.bin`, and the
manifest. The device confirmed:

```
chunked-produce0-one: decmpfs=16B rfork=910B original=131072B baseline_valid=false
```

The run was:

```text
decmpfs repeat 3 chunked-produce0-one
```

Each run returned `stat=131072 read=131072B`.

The host pulled these device files:

```text
decmpfs_reads/chunked-produce0-one_r1.bin
decmpfs_reads/chunked-produce0-one_r2.bin
decmpfs_reads/chunked-produce0-one_r3.bin
```

The raw buffers and classifier output are stored in this directory:

- [run 1](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/chunked-produce0-one_r1.bin)
- [run 2](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/chunked-produce0-one_r2.bin)
- [run 3](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/chunked-produce0-one_r3.bin)
- [groomed run 6](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/groom_ports_r6.bin)
- [classifier output](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/classifier.txt)
- [machine-readable verdict](/path/to/sptm-lab/results/g14_decmpfs_read_positive_2026-11-21/verdict.json)

## Independent buffer checks

The expected original is 131072 bytes with SHA-256:

```text
15cfa58b3956aa3c0b306a3e8b4c7ce4fd15d7ee2567628bba5dda60f5264cbb
```

| Buffer | Length | Mismatches vs original | Non-zero bytes in chunk 0 | Non-zero bytes in chunk 1 |
|---|---:|---:|---:|---:|
| `r1` | 131072 | 130559 | 31376 | 0 |
| `r2` | 131072 | 130573 | 25925 | 0 |
| `r3` | 131072 | 130543 | 38801 | 0 |

The three buffers differ from one another. The classifier measured 47,618 and
46,108 byte differences from run 1 for runs 2 and 3. Kernel-range qwords were
found at 16, 0, and 17 offsets respectively, with no stable offset across the
three runs. The machine verdict is:

```text
UNSTABLE-DISCLOSURE
kernel-range qwords appear but move across runs -> uninitialised heap/stack leak candidate
```

This establishes disclosure of stale bytes from the unwritten chunk slot. The
moving offsets and lack of a repeated qword establish that this run does not
provide a stable pointer or arbitrary read address.

## Grooming follow-up

The same container then ran:

```text
decmpfs groom-ports 6
```

All six pointer-rich Mach-message rounds returned 131072 bytes. Round 6 used
fill byte `0x46` and reported `pattern_hits=2048`. The pulled
`groom_ports_r6.bin` contains 2048 exact `0x46` qwords in the first 64 KiB,
19140 nonzero bytes in that first chunk, and zero nonzero bytes in the second
chunk. Its SHA-256 is:

```text
bcd50fda66a75392fdf69ce24187f68d017258729d652dffde7db87578149320
```

The groomed result is additional evidence that attacker-influenced freed-data
content can reach the disclosure slot. It does not provide an address selector
or a write direction.

## Standing boundary

The helper remained at uid 501. `krwprep status` remained:

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

This closes the current decmpfs question as a clean **read-side positive**. It
does not close the broader `kern rw / w / r` campaign. The remaining leads must
still be run or recorded as their own clean negative, clean positive, or
explicitly harness-gated result.
