<!--
[INPUT]: on-device own-task pointer scans, direct Mach/IOKit probes, the openable-service leak
        sweep, and bounded candidate-filled selector-17 runs on MiPhone.
[OUTPUT]: classifies the stable high-address scan hit and records whether it supplied a usable
          KASLR leak or a controlled IOSurface UAF write target.
[POS]: read-side continuation report for the kernel-R/W investigation; it does not claim an
       arbitrary kernel read or write.
-->

# Kernel-pointer scan and target-marker recheck — iOS 27.0.1 / 24A446

Date: 2026-11-22  
Device: MiPhone, iPhone SE (3rd generation), A15  
OS: iOS 27.0.1, build 24A446  
OS operation: no flash, restore, update, or firmware change

Installed source SHA-256: `584abba11f2278d489aa8d4b577631b4c40a3f3a8d0cf5869f53d4595ffdd5ce`  
Installed bundle: `com.example.iosurface-reclaim.miphone`

## 1. Own-task writable-region scan

The read-only `kptrscan` mode scans only the app's own readable/writable
regions. It does not dereference or write any candidate kernel address.

### Scan before the target run

Run: `kptrscan3_2026-11-22`

- Regions: 89
- RW regions: 28
- Qwords scanned: 14,149,632
- High-address hits: 3
- Unique values: 1
- Candidate:
  `0xfffffff000700018`
- User mapping: start `0x2774b8000`, size `0x19e0000`, protection 3
- Candidate offset: `0x1799888`
- Neighboring words:
  - previous: `0x400000010`
  - next: `0x400000074`

### Scan after the target run and reboot

Run: `kptrscan4_2026-11-22`

- User mapping relocated to `0x27ddbc000`.
- Mapping size remained `0x19e0000`.
- Candidate offset remained `0x1799888`.
- Candidate value remained `0xfffffff000700018`.
- Neighboring words remained `0x400000010` and `0x400000074`.
- Counts were 86 regions, 27 RW regions, 17,022,976 qwords, 3 hits, and 1
  unique value.

The same value and same offset survived a reboot while the user mapping moved.
That is the shape of a fixed shared-mapping constant, not a per-boot KASLR
slide. The value also lies below the current boot's reported SPTM load address
and kernel-cache base:

```text
candidate:       0xfffffff000700018
SPTM load:       0xfffffff021608000
KernelCache base:0xfffffff041608000
```

Verdict: **CLEAN NEGATIVE for a usable KASLR leak.** The scanner found a
repeatable high-address constant, but no evidence ties it to the current
kernel image or to an address-selection primitive.

Evidence: [pre-reboot scan](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/kptrscan3_2026-11-22/console.log>), [post-reboot scan](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/kptrscan4_2026-11-22/console.log>)

## 2. Direct Mach/IOKit pointer probe

Run: `kptr_direct_2026-11-22`

`mach_port_kobject` returned success status but zero object addresses for the
task, thread, and host ports. The description call returned an empty string.
The thread, task, and host information structures produced no kernel-range
words.

Verdict: **CLEAN NEGATIVE for the direct stock-API pointer leak path.**

Evidence: [direct probe console](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/kptr_direct_2026-11-22/console.log>)

## 3. Openable-service output scan

Run: `leak_current_2026-11-22`

- Registry nodes walked: 1,077
- Openable clients: 70
- Selectors tested: 0 through 23 for each opened client
- Scalar and struct outputs scanned for kernel-range words
- Kernel-range hits: 0
- Mapped-memory outputs scanned: yes

Verdict: **CLEAN NEGATIVE for the current app-openable selector/map leak
surface.** This does not erase the separate bounded decmpfs residue disclosure,
which still lacks arbitrary address selection.

Evidence: [openable leak sweep](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/leak_current_2026-11-22/console.log>)

## 4. Candidate-filled UAF target runs

The stable scan value was supplied as the qword marker to the victim-owned
selector-17 input. The target was not considered successful merely because
the value was present in user-space input.

### 4 KiB input variant

Run: `struct_target_ring_2026-11-22`

- 125 staged rounds completed.
- Eight same-type reclaimers were rotated per round.
- Every async selector-17 input returned `ok=0`; the enlarged input was
  rejected by the selector path.
- No panic occurred during the full oracle window.

Verdict: **INVALID INPUT SHAPE / NOT A UAF GRADE.** This run only shows that a
4 KiB struct input does not preserve the valid victim traffic path.

### 24-byte input variant

Run: `struct24_target_ring_2026-11-22`

- 29 staged rounds completed before the oracle panic.
- Every completed round had `ok=1` and `got=8, pool=8`.
- The candidate marker was `0xfffffff000700018`.
- Panic: `panic-full-2026-11-22-231239.0002.ips`.
- Oracle remained `x0=0`, `far=0x8`, `esr=0x96000005`.

Verdict: **CLEAN NEGATIVE for 24-byte victim-input content control.** The
candidate did not reach `client+0xd8`, and the run produced no kernel pointer,
read primitive, or write primitive.

Evidence: [4 KiB run](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/struct_target_ring_2026-11-22/console.log>), [24-byte run](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/struct24_target_ring_2026-11-22/console.log>), [24-byte panic](</path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/struct24_target_ring_2026-11-22/panic-full-2026-11-22-231239.0002.ips>)

## Current read/write grade

- Repeatable fixed high-address mapping constant: **observed, not a KASLR leak**.
- Direct Mach/IOKit kernel-object address leak: **clean negative**.
- App-openable selector/map kernel-pointer leak: **clean negative**.
- Victim-input delivery with 4 KiB struct: **invalid shape**.
- Victim-input delivery with valid 24-byte struct: **clean content-control
  negative**.
- Bounded decmpfs kernel-heap residue disclosure: **real but not arbitrary**.
- Arbitrary kread: **not demonstrated**.
- Arbitrary kwrite: **not demonstrated**.

The remaining IOSurface lead is the historical nonzero user-pointer/page-reuse
branch. The stable scan constant does not currently provide the missing target
selection needed to turn that branch into an arbitrary write.
