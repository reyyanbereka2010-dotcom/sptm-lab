# G14 decmpfs device complement — later investigation

Date: 2026-11-21

Target: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446.
Helper: com.sptm-lab.SPBYHelper2, uid 501.

## Run

The existing decmpfs sweep ran with its normal gate and all eight loaded
vectors. The gate passed: setxattr succeeded and the getxattr round-trip
matched.

The six hostile vectors all reached the filesystem setup, but each ended with
stat size 0 and readback 0 bytes. The two control vectors had the same result.
The helper reported that the kernel did not engage decompression.

The bounded repeat confirmed the same condition for
chunked-produce0-one: two repetitions, stat 0 and read 0 bytes on both.

The follow-up grooming attempts also failed to produce a readable file. Five
`groom-ports` iterations and five `groom` iterations each reported `read=0B`,
and fresh three- and five-sample repeats of `chunked-produce0-one` again
returned `stat=0 read=0B`. The existing journal contains older 131072-byte
captures, but those are not fresh samples from this invocation and are not
used to classify the current path.

The two historical grooming variants were also replayed. Five
`groom-ool` iterations and five `groom-pipe` iterations completed, but each
followed by a fresh three-sample repeat that again returned `stat=0 read=0B`.

## Grade

**LATER INVESTIGATION — not a G14 negative.**

The setup gate passed, but the read/decompression path did not execute. There
is no returned buffer to classify, so this run cannot decide whether any
non-constant-length copyout source leaks stack bytes. It also produced no
kernel read/write primitive.

## Required next condition

Re-establish a device input that causes the kernel to materialize the
compressed file and return bytes before applying the leak classifier. Do not
promote this run to CLOSED and do not use the empty readback as a disclosure
negative.
