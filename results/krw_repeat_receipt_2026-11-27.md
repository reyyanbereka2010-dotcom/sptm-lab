# krw repeat receipt — decmpfs read-back on MiPhone 24A446

<!--
[INPUT]: depends on the `krw` command installed in com.sptm-lab.SPBYHelper2, the
         decmpfs `chunked-produce0-one` vector already in the app container,
         and the USB iproxy tunnel driven by lab/krw_repeat.py.
[OUTPUT]: records five repeat invocations, the classifier correction that
          separates fill sentinels and sign-extended data from kernel pointers,
          and the resulting verdict: no stable offset, no kread, no kwrite.
[POS]: device receipt for the repeatable-R/W harness. It is the evidence behind
       kern rw/KRW_REPEAT_HARNESS.md and the CLAUDE.md fact bullet.
-->

Date: 2026-11-27  
Device: MiPhone, iPhone SE (3rd generation) `iPhone14,6`, A15 / `t8110`  
OS: iOS 27.0.1, build `24A446` (`kern.osversion`, gate MATCH)  
Helper: `com.sptm-lab.SPBYHelper2` (VTDraw), uid/euid/gid `501/501/501`  
Transport: USB `iproxy 2224:2224` → `127.0.0.1:2224`  
Vector: `chunked-produce0-one` (already present in the app container)  
Harness: `JBApp/KRWRepeat.swift` + `lab/krw_repeat.py` (24 host tests green)

## 1. What was measured

Each `krw repeat <n> <gap_ms>` call:

1. checks `kern.osversion == 24A446` and refuses to grade otherwise,
2. runs `n` independent decmpfs read-backs of the same vector with the gap,
3. stores each capture as `Documents/decmpfs_reads/chunked-produce0-one_s<k>.bin`,
4. computes within-run stable offsets and adjacent-set Jaccard per sample pair,
5. appends one record to `Documents/krw/repeat_ledger.jsonl`,
6. emits a `KRW_JSON` line.

The host driver then pulls every reported sample, recomputes all statistics from
the same bytes in Python, and requires exact agreement. `parity: OK` below means
the two independent implementations produced identical numbers.

## 2. Five invocations, all `NO_STABLE_OFFSET`

Ledger as read back from the device (`krw ledger 10`):

```text
#0 build=24A446 samples=3 stable=0 NO_STABLE_OFFSET
#1 build=24A446 samples=4 stable=0 NO_STABLE_OFFSET
#2 build=24A446 samples=6 stable=0 NO_STABLE_OFFSET
#3 build=24A446 samples=6 stable=0 NO_STABLE_OFFSET
#4 build=24A446 samples=6 stable=0 NO_STABLE_OFFSET
```

Per-run detail, with two classifiers (see §3):

| run | samples | kernel-shaped words | sentinel `0xffff…ff` | canonical pointer shape | distinct offsets | stable offsets | Jaccard min / avg | verdict |
|---|---|---|---|---|---|---|---|---|
| A | 4 | 1102 | 9 | 1093 (loose rule, see §3) | 1099 | 0 | 0.00 / 0.33 | NO_STABLE_OFFSET |
| B | 6 | 150 | 30 | 59 (loose rule) | 150 | 0 | 0.00 / 0.20 | NO_STABLE_OFFSET |
| C | 6 | 581 | 578 | 0 | 581 | 0 | 0.00 / 0.60 | NO_STABLE_OFFSET |
| D | 6 | 56 | 1 | 2 | 56 | 0 | 0.00 / 0.00 | NO_STABLE_OFFSET |

Run D is the final measurement on the installed build (hex receipt):

```text
krw repeat — samples=6 gap=400ms vector=chunked-produce0-one
  run 1..6: read=131072B
pointer values (top 2): 0xfffffff000000742 x1 0xfffffff06626f936 x1
samples=6 words/sample=16384 kernel-shaped=56 (sentinel=1 pointer-like=2 high-fill=11)
unique-kernel-offsets=56
within-run stable-same-offset=0 jaccard min=0.000 avg=0.000
cross-run (vs previous ledger record) matching pairs=0
verdict: NO_STABLE_OFFSET
kread promotion: REFUSED — bounded disclosure has no address selector
```

`parity: OK` on every run: host and device agreed on samples, kernel words,
sentinels, pointer-shaped words, distinct offsets and stable count.

## 3. Classifier correction (the useful new result)

The historical rule — "kernel-shaped = value ≥ `0xffff000000000000`" — mixes
three different things. This run separated them:

- **fill sentinel** `0xffffffffffffffff`: free-memory fill, carries no address.
- **sign-extended data**: top word `0xffffffff`, e.g. `0xffffffff91c43290`,
  `0xfffffffffffffbfd`. Direct inspection of capture `s1` from run B showed all
  3 of its kernel-shaped words had top word `0xffffffff` and nothing else.
- **canonical kernel address shape**: top word `0xfffffff0` (kernel text and
  kexts) or `0xffffffe0` (kernel heap), i.e. the ranges this same kernelcache is
  mapped into (`0xfffffff007004000` base; reviewed kext VAs up to `0xfffffff00a…`).

Under the corrected rule, runs A and B contain **no** kernel address at all: their
"1093" and "59" pointer counts were sign-extended data. Run D produced exactly two
pointer-shaped words in 98,304 words sampled:

```text
0xfffffff000000742   once
0xfffffff06626f936   once
```

Both are outside the mapped image: `0xfffffff000000742` sits `0x07004000` *below*
the text base, and `0xfffffff06626f936` sits `0x5f26b936` above it, far past the
kext bodies in this cache (highest reviewed VA `0xfffffff00aa8…`). They are
data words that happen to have the pointer prefix, not addresses — and neither
repeats at its offset in any other sample, so neither can serve as an oracle.

## 4. Groom experiment — controlled content and address incidence

`krw repeat <n> 0 groom` sprays twelve 4–64 KiB xattr buffers filled with a
per-run byte (`0x41`, `0x42`, …), frees half of them, allocates 64 Mach receive
ports, and then performs the same read-back. It grades two things: whether our
fill returns (`pattern_hits`), and whether any kernel pointer appears.

Two runs of five samples each (81,920 words per run):

| run | fill hits | kernel-shaped | sentinel | pointer-shaped | distinct offsets | stable | verdict |
|---|---|---|---|---|---|---|---|
| G1 | 0 | 402 | 6 | 101 | 400 | 0 | NO_CONTROLLED_FILL |
| G2 | 0 | 0 | 0 | 0 | 0 | 0 | NO_CONTROLLED_FILL |

- **Controlled content: negative.** 0 of 163,840 words matched the sprayed fill.
  The disclosed buffer is never one of our freed xattr allocations.
- **Address incidence: one sample in ten.** All 101 pointer-shaped words of G1
  came from a single sample (`groom_r4`), in one 24 KiB window at offsets
  `0x051f8`–`0x057xx` inside the 128 KiB read-back. The values are canonical and
  16 KiB-page-aligned:

  ```text
  +0x05320 = 0xfffffff0542b4000     +0x05328 = 0xfffffff054290000
  +0x053b0 = 0xfffffff05114d680     +0x05638 = 0xffffffe0d2344c40
  80 words with top word 0xfffffff0, 21 with 0xffffffe0
  ```

  That is a live kernel pointer table surfacing in the read-back. It appeared in
  1 of 10 groomed samples and 0 of 6 plain samples, at offsets that repeat in no
  other sample — an **address disclosure, not an address oracle**: the offset is
  neither selectable nor stable.

## 5. Verdict and gates

```text
within-run repeatable offset : 0 of 1,886 distinct kernel-shaped offsets (plain, four runs)
cross-invocation repeat      : 0 pairs (ledger #0..#4)
controlled fill returned     : 0 of 163,840 words (groom, two runs)
pointer disclosure            : 1 of 10 groomed samples, 0 of 6 plain samples
kread backend               : NONE
kwrite backend              : NONE
target proof                : CLOSED
```

The refusal path was exercised and is a measured result, not an error:

```text
$ python3 lab/krw_repeat.py read64 0xfffffff007004000
krw read64 0xfffffff007004000: REFUSED (E_NOSYS)
  reason: no address_select backend exists in this build
  effect: the address was not dereferenced and no memory was read
exit 3

$ python3 lab/krw_repeat.py write64 0xfffffff007004000 0x41414141
krw write64 0xfffffff007004000 0x0000000041414141: REFUSED (E_NOSYS)
  effect: no store was issued; kernel memory is unchanged
exit 3
```

Exit code 3 is reserved for "gate held"; 0 would mean a backend executed, which
this build cannot produce.

`krw selftest` (on device) validates the statistics core and the gate:

```text
PASS stable-pair-detected · stable-pair-identity · identical-jaccard
PASS drift-not-stable · moving-offset-not-stable · moving-offset-low-jaccard
PASS no-kernel-words · address-gate-closed · read64-refuses
selftest: PASS (0 failures)
```

## 6. Why this is the answer to "repeatable"

Repeatability is a property of an address oracle: the same address must yield the
same bytes on demand, across calls and across process lifetimes.

- The decmpfs read-back returns 128 KiB of kernel heap residue whose content
  changes on every read (Jaccard between consecutive samples is 0.00–0.60, and no
  offset ever repeats with the same value).
- It carries no address: 2 pointer-shaped words in the final run, both outside
  the kernel image and both single-occurrence.
- It accepts no address input: the harness has no backend with that capability,
  so `read64`/`write64` refuse instead of guessing.

A repeatable kernel read therefore remains **not implemented**, and the harness
now makes that statement mechanical rather than a matter of reading a log.

## 7. Reproduce

```sh
bash lab/krw_build.sh /tmp/krw_build_out
/opt/homebrew/bin/ideviceinstaller -u <DEVICE_UDID_14_6> install \
  /tmp/krw_build_out/dd/Build/Products/Release-iphoneos/VTDraw.app
xcrun devicectl device process launch --device <DEVICE_UDID_14_6> \
  com.sptm-lab.SPBYHelper2 -- -startHelper
/opt/homebrew/bin/iproxy -u <DEVICE_UDID_14_6> 2224:2224 &
python3 lab/krw_repeat.py status
python3 lab/krw_repeat.py run --samples 6 --gap-ms 400 --receipt
python3 lab/krw_repeat.py run --samples 5 --gap-ms 0 --mode groom --receipt
python3 lab/krw_repeat.py read64 0xfffffff007004000     # expect exit 3
```

## 8. Limits

- One vector, one file-path (`chunked-produce0-one`), one allocation history.
  Other vectors, other heap grooming, and other read paths are not covered.
- The pointer-shape rule is a range test, not a validation against a live symbol
  map; §3 resolves the two observed values by their position outside the mapped
  image, not by symbolication (`com.apple.kernel` is stripped).
- Five plain and two groom invocations, all in one app install. A reboot or reinstall changes the heap
  layout, and that is exactly what the ledger's cross-run comparison is for; it
  has not been exercised across a reboot.
- The pointer-table event is 1 in 10; that frequency has a wide interval and
  is not a rate estimate for other grooming strategies.
- No claim is made about builds other than `24A446`; the device-side gate refuses
  to grade any other build.
