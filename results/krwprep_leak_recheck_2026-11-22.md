# Kernel-R/W leak-readiness recheck on 24A446

<!--
[INPUT]: uses the already-installed SPBY Helper decmpfs readiness command on
         iPhone14,6 running iOS 27.0.1 / build 24A446.
[OUTPUT]: records three repeated bounded readbacks and the stability gate.
[POS]: evidence for the G1 read-side gate. It distinguishes bounded
       disclosure-shaped bytes from an address-controlled kernel read.
-->

## Scope

Command:

```text
krwprep leak 3
```

The command ran through the existing installed bundle
`com.sptm-lab.SPBYHelper2`. The phone remained on iOS 27.0.1 / 24A446. No
app installation, firmware flash, restore, iOS update, or reboot was done.

## Observed output

The decmpfs xattr gate passed. Each of the three runs returned a 131,072-byte
buffer. The helper classified 43 kernel-shaped qwords across the three
samples, but found no offset with a stable value across the repeats:

```text
=== decmpfs repeat start (x3) ===
r1 stat=131072 read=131072B kernel-data/other?=11 kernel-text?=1
r2 stat=131072 read=131072B kernel-data/other?=5 kernel-text?=1
r3 stat=131072 read=131072B kernel-data/other?=2
=== decmpfs repeat end ===
leak samples=3 kernel-shaped-qwords=43 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

The per-run `KR` offsets and values moved between samples. No stable kernel
address or repeatable target value was established.

## Classification

**Clean negative for a stable address-controlled read from this readiness
oracle.** The run reproduced disclosure-shaped residue, but it did not produce
a stable offset, an attacker-selected kernel address, an arbitrary readback,
or a write primitive. This result is consistent with the existing bounded
decmpfs disclosure positive and does not upgrade it into kread.

Standing state remains:

```text
kread backend: NONE
kwrite backend: NONE
uid: 501
```

The broader G14 dynamic complement remains open because this three-sample
readiness check is not an exhaustive classification of every copyout path.

