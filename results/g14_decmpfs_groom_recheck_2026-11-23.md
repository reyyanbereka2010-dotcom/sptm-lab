# decmpfs groom recheck: bounded unstable kernel-heap disclosure

<!--
[INPUT]: depends on the existing SPBYHelper2 decmpfs command, the three
        pulled 131072-byte read buffers, and the host leak classifier used by
        the kern-rw evidence chain.
[OUTPUT]: records the fresh three-run decmpfs groom result and its bounded
          read-side classification.
[POS]: device receipt for the G14 decmpfs continuation. It preserves the
       distinction between kernel-data disclosure and address-selected kread.
-->

## Core implementation

MiPhone is an iPhone SE (3rd generation), `iPhone14,6`, running iOS 27.0.1,
build `24A446`. The test used the existing SPBYHelper2 over the local USB
channel. It did not build, sign, install, flash, restore, update, or enter
recovery. The command was:

```text
python3 ../lab/spby_remote.py --host 127.0.0.1 --timeout 180 run 'decmpfs groom 3'
```

The device returned three 131072-byte buffers. Each run sprayed 12 ports and
used a distinct fill byte:

```text
g r1: sprayed=12 ports=64 fill=0x41 pattern_hits=0
     read=131072B kernel-data/other?=43 other=3568 small-int=147
     user-range=323 zero=12303
g r2: sprayed=12 ports=64 fill=0x42 pattern_hits=0
     read=131072B kernel-data/other?=4 other=2260 small-int=76
     user-range=598 zero=13446
g r3: sprayed=12 ports=64 fill=0x43 pattern_hits=0
     read=131072B kernel-data/other?=6 other=2480 small-int=450
     user-range=779 zero=12669
```

The pulled buffers are:

- /tmp/decmpfs-groom.oQXoao/groom_r1.bin
- /tmp/decmpfs-groom.oQXoao/groom_r2.bin
- /tmp/decmpfs-groom.oQXoao/groom_r3.bin

The host classifier reported:

```text
runs: 3
buffer length: 131072 bytes
r1 kernel-range qwords=43
r2 kernel-range qwords=4
r3 kernel-range qwords=6
fingerprint: 0/2 identical
byte-diffs: [37646, 44694]
kernel-range stable offsets: []
kernel-range union size: 53
per-run: [43, 4, 6]
VERDICT: UNSTABLE-DISCLOSURE
```

The values are real kernel-shaped residue at changing locations. The
classifier found no stable kernel-range offset and no repeatable pointer/value
selection.

## Verdict

This is a clean positive for bounded unstable kernel-data disclosure.
It is a clean negative for a stable kernel address oracle, caller-selected
kread, and kwrite in this exact three-run groom. No address selector, value
selector, or write effect was present.

This remains a bounded, unstable kernel-heap disclosure. It is not an
arbitrary `kread64(address)` primitive and does not establish `kwrite`.

## Evidence

- Remote receipt: /path/to/sptm-lab/results/krw_device_session_2026-11-23.md
- Pulled buffers: /tmp/decmpfs-groom.oQXoao/
- Existing escalation boundary: /path/to/sptm-lab/results/g14_decmpfs_krwprep_device_recheck_2026-11-23.md

## Taste self-check

- The disclosure is labeled as bounded and unstable.
- No stable pointer is promoted to a KASLR oracle.
- No arbitrary read or write claim is made.
- The result is separated from the IOSurface panic.

