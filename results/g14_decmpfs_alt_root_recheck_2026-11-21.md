# G14 decmpfs alternate output-root recheck — 2026-11-21

## Question

Test whether the current zero-byte decmpfs result is caused only by the
temporary-directory output root used by `DecmpfsSweep.repeatSweep`.

## Controlled change

Built a disposable signed helper from the last complete helper source tree at
git commit `2add4e811dc82c3503b8b0a61c48a6a5cb747cf9`. The only source change
was in `JBApp/DecmpfsSweep.swift`: `repeatSweep` used
`Documents/decmpfs_alt` as its temporary-file root. The vector inputs,
filesystem operations, readback code, and output directory were unchanged.

The disposable app was installed on MiPhone
(`iPhone14,6`, iOS `27.0.1`, build `24A446`) under the existing
`com.sptm-lab.SPBYHelper2` bundle identifier. The unsigned build passed
`xcodebuild` with `** BUILD SUCCEEDED **`; the signed disposable executable
SHA-256 was
`ef47e11cf791061cebb787e084705a001624c473a1e3bba019d757ec6021ce8f`.

## Device result

Command 1:

```text
decmpfs repeat 3 chunked-produce0-one
```

Fresh output:

```text
=== decmpfs repeat start (x3) ===
repeat root=Documents/decmpfs_alt
r1 chunked-produce0-one: stat=0 read=0B
r2 chunked-produce0-one: stat=0 read=0B
r3 chunked-produce0-one: stat=0 read=0B
=== decmpfs repeat end ===
```

No buffer was produced for `leak_classify.py`. The three repeats are a clean
negative for the hypothesis that the temporary-directory root alone causes the
current zero-byte result. They are not a clean negative for the decmpfs
read-side class: the historical full-size captures were not reproduced, and
the remaining state, grooming, and filesystem conditions were not exhausted.

The same disposable app was then run with the default hostile-vector sweep:

```text
decmpfs repeat 1
```

It exercised the six loaded hostile vectors
(`chunked-produce0-one`, `chunked-produce0-all`, `chunked-short`,
`chunked-zlib-error`, `chunked-oversize`, and `inline-truncated`). Every
vector returned `stat=0 read=0B`. The output began with
`repeat root=Documents/decmpfs_alt` and ended with `decmpfs repeat end`.
This extends the clean negative from one vector to the complete hostile-vector
set exposed by this repeat command.

The current helper was restored from
`build/SPBYHelper-27-helper-20261109.ipa`. Post-restore `krwprep status`
reported target proof `CLOSED`, kread `NONE`, kwrite `NONE`, and uid/euid/gid
`501/501/501`.

## Grade

**Narrow clean negative; G14 remains later investigation.** The alternate
output root does not restore the readback. Keep the broader decmpfs lead open
until a fresh read buffer is classified or the remaining decisive conditions
are exhausted.
