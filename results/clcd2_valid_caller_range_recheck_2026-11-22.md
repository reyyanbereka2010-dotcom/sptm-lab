# AppleCLCD2 selector-27 valid-range escalation recheck — 2026-11-22

Target: MiPhone, `iPhone14,6`, A15, iOS `27.0.1` / `24A446`, uid 501.
Bundle: `com.example.clcd2-valid-map.miphone.20261122`.

## Scope

This probe tests the only non-destructive escalation branch left by the
selector-27 analysis: a valid caller-owned `{address,length}` range reaching
the DCP mapping path after the documented display bring-up sequence. It uses
anonymous VM and one IOSurface-backed range. It does not send a null address,
a kernel-looking address, or a range outside the caller task.

The source is [the disposable probe](/path/to/sptm-lab/results/clcd2_valid_map_probe_2026-11-22.m).
It records return codes, the scalar output, and a canary digest before and
after each call.

## Device results

The probe ran after the bring-up sequence for client types 0, 1, 2, and 3.
Every bring-up run had the same state:

```text
sel 4  -> 0x00000000
sel 7  -> 0x00000000
sel 8  -> 0x00000000, dimensions 0x2ee x 0x536
sel 5  -> 0x00000000
sel 18 -> 0x00000000, scalar 0x1
sel 25 -> 0x00000000, scalar 0x1
sel 16 -> 0xe00002c7
sel 19 -> 0x00000000
sel 24 -> 0xe00002c7
sel 27 with 0xc0c-byte output -> 0xe00002c7
sel 17 -> 0xe00002c7
```

For each type, the three anonymous caller ranges returned the same result:

```text
range=0x1000  kr=0xe00002c2  scalar=0x0  canary unchanged
range=0x4000  kr=0xe00002c2  scalar=0x0  canary unchanged
range=0x10000 kr=0xe00002c2  scalar=0x0  canary unchanged
```

The IOSurface-backed type-0 range also returned:

```text
range=0x1000  kr=0xe00002c2  scalar=0x0  canary unchanged
```

All four launches exited 0, the device stayed booted on `24A446`, and no new
`panic-full` file appeared. The one earlier `CLCD2ValidMap` crash was the
probe's missing scene-lifecycle declaration before the corrected build; it
did not reach IOKit and is excluded from the device result.

## Classification

**Clean bounded negative [O] for this escalation branch.** No tested
caller-owned range reached a successful DCP map or returned a DVA/value. No
caller buffer changed. No kernel read, kernel write, arbitrary address/value
control, KASLR disclosure, panic, reset, or privilege change occurred.

This does not erase the historical zero-range assertion DoS. That path is
still the known `genIOVMSegments` failure into `DCPUtils.cpp:57` and remains a
DoS-only result. It also does not claim that an untested privileged task or a
different DCP caller is safe. The ordinary uid-501 AppleCLCD2 client types
and the documented bring-up state were tested here; the kernel-bound
`task==0` alternative is not supplied by an ordinary app-facing connection.

Standing primitive verdict remains `kread: NONE`, `kwrite: NONE`, uid 501.
