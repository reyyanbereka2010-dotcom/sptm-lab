# Bench27 / AppleAVE2 panic and A15 DPB check — 2026-11-08

Device: iPhone14,6 / A15 / t8110 / iOS 27.0.1 / 24A446.

## Panic attribution

The pulled panic is a kernel data abort in `com.apple.driver.AppleAVE2(913.43.1)` while the panicked task is `videocodecd` (pid 260). The faulting instruction is the AppleAVE2 fixed-address store sequence at static PC `0xfffffff0083c7d48` after removing the kernel slide. At the fault, `x0 == 0x59`, `FAR == 0x59`, and `x19 == 1`; the caller forms `x0 = x19 + 0x58`. This is an invalid fixed/small object pointer, not an attacker-selected kernel destination.

Bench27 (pid 2159, uid 501) is present as the foreground process in the same panic snapshot. Its user-initiated thread 379944 is blocked on the panicked videocodecd thread 375985, and Bench27 is listed as a live priority donor. This establishes an active Bench27 → videocodecd relationship at panic time, but not arbitrary kernel memory access.

## A15 DPB candidate

Ghidra on `/tmp/ave2_kext_24a446/com.apple.driver.AppleAVE2` resolves the DPB initializer at `0xfffffff00853e7d0`. It initializes `0x15` (21) records at a stride of `0x258` before consuming the derived count. The A15 count helper at `0xfffffff00855719c` caps the count at `0x10` (16); its upstream calculator can produce 15 for the `session+0x227c == 1` and `session+0x2224 == 7` condition.

Therefore the external 12-record DPB overflow theory does not transfer to this A15 build: the observed A15 capacity (21) exceeds the observed maximum count (16). The initializer writes AVE-owned pointer values into its own record array; no arbitrary destination or arbitrary value primitive was established.

## Result

Bench27 did trigger/reach an AppleAVE2 kernel panic path, but this panic is a denial-of-service condition. No kernel read/write primitive, credential mutation, or uid transition was demonstrated.
