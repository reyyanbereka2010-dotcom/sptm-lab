# G1 kernel read gate recheck — bounded disclosure, no arbitrary R/W

<!--
[INPUT]: depends on the already-installed SPBYHelper2 diagnostic helper,
         MiPhone iPhone14,6 running iOS 27.0.1 / 24A446, and the existing
         decmpfs disclosure classifier.
[OUTPUT]: records one fresh read-only device confirmation and its exact
          arbitrary-read/write boundary.
[POS]: current device-result note for G1. It separates a bounded disclosure
       from a controlled kernel address or value primitive.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
UID: `501/501/501`  
Device action: queried the installed helper over the existing USB tunnel. No
app install, IPSW flash, restore, update, reboot, or new iOS image was used.

## Commands

```text
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 90 run 'krwprep status'
python3 lab/spby_remote.py --host 127.0.0.1 --timeout 120 run 'krwprep leak 3'
```

The installed helper does not expose the newer `kernleak` command, so the
recheck used its existing `krwprep` path. This is a helper-version fact, not a
device failure.

## Observed output

```text
target proof: CLOSED until a controlled address change is observed
kread backend: NONE
kwrite backend: NONE
sandbox: uid=501 euid=501 gid=501

leak: decmpfs xattr gate=passed
r1 chunked-produce0-one: stat=131072 read=131072B other=541 small-int=42 user-range=82 zero=15719
r2 chunked-produce0-one: stat=131072 read=131072B kernel-data/other?=2 other=21 small-int=13 user-range=23 zero=16325
  KR: +0x6f90=0xffffffffffffffff +0x7030=0xffffffff00000001
r3 chunked-produce0-one: stat=131072 read=131072B other=63 small-int=23 user-range=45 zero=16253
leak samples=3 kernel-shaped-qwords=2 stable-same-offset=0
leak verdict: unstable/absent; kread gate remains CLOSED
```

## Classification

| Question | Result | Grade |
|---|---|---|
| Does the decmpfs path return bytes beyond the valid produced output? | Yes. All three calls returned the advertised 131,072 bytes. | Clean positive: bounded disclosure. |
| Did a kernel-shaped qword remain at a stable offset? | No. The three-sample count was `stable-same-offset=0`. | Clean negative for a stable address oracle. |
| Did the caller select a kernel address? | No selected address or address-to-read field was observed. | Not demonstrated. |
| Did the caller select a kernel value or observe a write effect? | No. `kwrite backend: NONE`; no mutation or credential transition. | Clean negative for this path. |
| Is arbitrary `kread64` available? | No. | Not observed; gate remains closed. |
| Is arbitrary `kwrite32/64` available? | No. | Not observed; gate remains closed. |

This is a clean positive for the existing bounded read disclosure and a clean
negative for arbitrary-address and write escalation in this exact device
cell. It does not close the wider G1 fork: the IOSurface same-zone replacement
question and the broader G14 dynamic complement remain listed for later
investigation. Repeating moving kernel-shaped qwords without a stable offset,
selected address, or controlled value would not change that grade.

