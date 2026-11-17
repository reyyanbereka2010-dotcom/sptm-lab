# AGX/IOGPU indirect-store recheck — 24A446

Date: 2026-11-09  
Target: MiPhone, iPhone14,6 / t8110 / iOS 27.0.1 build 24A446  
Scope: the remaining Workstream-A AGX/IOGPU indirect-dispatch candidates in
`results/wsA_indirect.json`.

## Result

The three highest-signal indexed-store targets are bounded initialization or
construction paths. They do not provide an attacker-controlled kernel read or
write primitive, and there is no evidence here of a uid/credential mutation.

## Candidate 1 — AGX `0xfffffff0081fb41c`

The inventory reports:

```asm
0xfffffff0081fbc60  str x23, [x15, x10, lsl #3]
```

The destination at `x15` is the allocation stored in `[x19+0x78]`. Earlier in
the same function, that allocation is requested with a byte size derived from
`[x19+0x50] << 3`. The loop reloads the same count from `[x19+0x50]`, starts
`x10` at zero, increments it once per iteration, and exits when the byte
offset reaches `count << 3`:

```asm
ldr  w12, [x19, #0x50]
...
ldr  x15, [x19, #0x78]
str  x23, [x15, x10, lsl #3]
add  x10, x10, #1
add  x9,  x9,  #8
cmp  x12, x9
b.ne ...
```

The index is therefore the constructor's own loop counter and the allocation
size is count times eight. The same function also contains pointer-range and
overflow checks around its other computed stores. This is not an OOB write
shape from a user-controlled index.

## Candidate 2 — AGX `0xfffffff0081b8b28`

The inventory reports the store at `0xfffffff0081b9024`. The function first
checks an initialization flag and then builds four fixed-size records. The
record index starts at zero and the loop terminates after four iterations:

```asm
mov  x21, #0
...
add  x21, x21, #1
add  x22, x22, #0x60
cmp  x22, #0x1d8
b.ne ...
```

The destination is `[x19+0x810] + (3*i << 5)` for `i = 0..3`, followed by
additional fixed offsets within each record. No selector, structure-input
length, or user index controls this loop. It is object initialization, not a
general write sink.

## Candidate 3 — IOGPU `0xfffffff009970b0c`

The inventory reports:

```asm
0xfffffff009970ba4  str x8, [x9, x20, lsl #3]
```

This function stores the input pointer at `[x19+0x18]`, loads the signed
element count from `[x19+0x28]`, and uses that same count for the allocation
size (`count << 3`) and the loop bound. Negative counts select the allocator's
failure sentinel; counts below one return before the loop. For positive counts,
the loop is:

```asm
ldrsw x9, [x8, #0x10]     ; x9 == count at object+0x28
lsl   x8, x9, #3
...
ldr   w8, [x19, #0x28]
cmp   w8, #1
b.lt  ...
mov   x20, #0
...
str   x8, [x9, x20, lsl #3]
add   x20, x20, #1
ldrsw x8, [x19, #0x28]
cmp   x20, x8
b.lt  ...
```

The allocation and iteration count are the same field. The returned value is
added to a kernel-owned base and stored into the correspondingly allocated
array; this is not an arbitrary user-address write.

## Reachability note

`wsA_indirect.json` over-approximates several AGX vtable candidates as
`EXT`/user-argument paths. The already-recorded app-surface audit identifies
the sandbox-reachable type-1 client as `IOGPUDeviceUserClient`, whose table-B
handlers and transitive stores were closed negative in `STATUS.md` item 134.
The AGX-specific candidate set is therefore not a demonstrated MiPhone entry
point. The live helper was unavailable during this recheck, so no claim is
made that these functions were executed on-device.

## Device state

Read-only USB inspection still identifies MiPhone as 24A446/t8110 and shows
`VTDraw` and `AstraSaw` processes. The existing `iproxy` remains running, but
SSH connections to port 2224 reset. `devicectl device process launch` fails
with CoreDevice error 4016 and an empty `CurrentlyAssertableStates`, so a new
SPBY live probe could not be started from this host. No install, payload, or
privilege-changing action was performed.

## Later-firmware cross-check

The local corrected metadata for the 24B119 to 24B156 comparison reports zero
indexed-store candidates in the high-signal families:

| kext | functions in both builds | paired candidates |
|---|---:|---:|
| `com.apple.AGXG14P` | 2,809 / 2,809 | 0 |
| `com.apple.iokit.IOGPUFamily` | 2,004 / 2,004 | 0 |
| `com.apple.iokit.IOSurface` | 1,330 / 1,330 | 0 |
| `com.apple.driver.AppleAVE2` | 2,998 / 2,998 | 0 |
| `com.apple.driver.AppleM2ScalerCSCDriver` | 10,276 / 10,276 | 0 |

This is a local artifact cross-check, not a claim that every function in every
IPSW was semantically proven safe. It does show that the reviewed AGX/IOGPU
store candidates were not newly introduced between those two later builds.

## Verdict

**Closed negative for kernel R/W.** These three small AGX/IOGPU indexed stores
are bounded construction paths or exact-size array population. They do not
explain the reported `KERNEL_SUCCESS` histogram and do not advance a uid 0
chain. The next device-side step requires restoring the app's SSH/helper
availability; repeating the same host-side launch attempt is not informative.
