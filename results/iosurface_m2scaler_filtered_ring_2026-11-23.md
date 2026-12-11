# IOSurface selector-17 cross-type M2Scaler reclaimer: null-UAF panic, no controlled replacement

<!--
[INPUT]: depends on the installed ReclaimA15 harness, the 24A446 MiPhone
        panic receipt, and the IOSurface selector-17 lifetime audit.
[OUTPUT]: records the filtered AppleM2ScalerCSCDriver device result.
[POS]: device receipt for the IOSurface selector-17 continuation.
-->

## Core implementation

MiPhone is an iPhone SE (3rd generation), `iPhone14,6`, running iOS 27.0.1,
build `24A446`. The test used the already-installed ReclaimA15 application.
It did not build, sign, install, flash, restore, update, or enter recovery.
The device rebooted because the kernel panic was the intentional end
condition of this harness run.

Command:

```text
./devrun.sh m2scaler_filtered_ring_2026-11-23 55 --mode staged --tag m2scaler_filtered_ring_2026-11-23 --dur 12 --staged-pregap 500 --staged-gap 0.001 --staged-inflight 1 --broadcast 1 --reclaim 1 --reclaim-ring 4 --reclaim-release-test --reclaim-kind cand --reclaim-class AppleM2ScalerCSCDriver --struct-in 24 --pat 0xfffffff000700018 --exit-after 35 --hammer 16 --hammer-win 2
```

The harness opened the filtered cross-type class. The console repeatedly
reported `got=1`, `pool=1`, and `cls=AppleM2ScalerCSCDriver`. It completed
94 staged fill/drain rounds before the CoreDevice connection was invalidated
by the panic. The GPU and release-walk records stayed at `st=4`; no
run-local controlled pattern, kernel-pointer hit, or non-null stale field was
reported.

The new panic receipt is:

`devruns/m2scaler_filtered_ring_2026-11-23/
  panic-full-2026-11-23-185615.0002.ips`

The receipt identifies:

```text
timestamp: 2026-11-23 18:56:15 -0600
os_version: iPhone OS 27.0.1 (24A446)
incident_id: D42318CD-FDDA-4A58-91A8-3D386DB193EE
pc:  0xfffffff049532014
lr:  0xfffffff048f4e060
x0:  0x0000000000000000
esr: 0x0000000096000005
far: 0x0000000000000008
```

The panic backtrace contains `com.apple.iokit.IOSurface`,
`com.apple.iokit.IOGPUFamily`, and `com.apple.AGXG14P`. The register state
matches the previously recorded selector-17 stale-client null dereference.
It does not show a reclaimed object containing the supplied pattern or a
caller-selected kernel address.

## Host-side PC re-pin

The receipt gives a `KernelCache slide` of `0x3f2e8000`. Subtracting that
slide from the runtime `pc` gives static VA `0xfffffff00a24a014` in the pinned
24A446 kernelcache. The instruction at that VA is:

```text
0xfffffff00a24a000:  bti      c
0xfffffff00a24a004:  mov      x8, #0
0xfffffff00a24a008:  mrs      x1, tpidr_el1
0xfffffff00a24a00c:  ldr      w9, [x1, #0x4e8]
0xfffffff00a24a010:  add      x10, x0, #8
0xfffffff00a24a014:  casa     x8, x9, [x10]
```

The static caller path in `com.apple.iokit.IOSurface` first loads
`[x0+0xd8]` and calls this lock helper at `0xfffffff009c6605c`. The saved
runtime `lr` unslides to `0xfffffff009c66060`, the instruction immediately
after that call. The receipt's `x0=0` therefore makes `x10=8`, which explains
`far=0x8` at the `casa`. This is an instruction-level confirmation of the
stale-client null-lock path, not a caller-selected store: the value written by
the lock helper is the per-CPU token, and the pointer is null in this run.

## Verdict

The selector-17 stale-client consumer is reachable through the filtered
M2Scaler class. This is a clean positive for the exact null-UAF/DoS schedule.
The stale field remained null: `x0` was zero and `far` was `0x8`.

This is a clean negative for a controlled replacement, a caller-selected
kernel address or value, arbitrary kread, and arbitrary kwrite in this exact
run. The wider selector-17 replacement branch remains open.

This is a real kernel denial-of-service/UAF execution result. It is not
arbitrary kernel R/W.

## Evidence

- Console and runner: /path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/m2scaler_filtered_ring_2026-11-23/console.log
- Runner log: /path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/m2scaler_filtered_ring_2026-11-23/devrun.log
- Panic receipt: /path/to/sptm-lab/results/iosurface_reclaim_miphone_2026-11-18/devruns/m2scaler_filtered_ring_2026-11-23/panic-full-2026-11-23-185615.0002.ips
- Static lifetime boundary: /path/to/sptm-lab/results/iosurface_notify_lifetime_verdict_2026-11-10.md

## Taste self-check

- The class-open result is separated from the stale-field value.
- The null panic is not called a controlled replacement.
- Device reboot from the panic is recorded.
- No firmware action was performed.

