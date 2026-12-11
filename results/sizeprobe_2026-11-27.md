# Systematic size-honouring sweep across syscalls (sizeprobe)

Date: 2026-11-27
Device: iPhone14,6 (A15), iOS 27.0.1 build 24A446, Darwin 27.0.0 / xnu-13432.2.10~2
Tool: `sizeprobe` (source in `JBApp/NECPProbe.swift`, raw syscall bridge in `JBApp/KFuzz.c`)
Status: **no second instance of the proc_info callnum-9 bug class found; one apparent hit ruled out as a probe artifact**

## Method

This is the systematic generalisation of the single test that found the `proc_info` callnum-9 bug:
does every syscall that takes an output buffer *plus* a declared size actually honour that size?

Candidates were enumerated from the compiled sysent table (`JBApp/KFuzzSyscalls.h`, auto-generated
from `syscalls.master`): **89 syscalls take both a `PTR` and a `SIZE` argument**; after dropping
mutating and process-killing names (and anything flagged `KFZ_F_SKIP`), **71 remained**, of which
**35 read-style targets** were swept.

Per target: own a 4096-byte buffer filled with a `0xAA` canary, declare it as **16 bytes**, issue the
syscall raw with real descriptors (an `AF_UNIX` socketpair end, a scratch file, `/dev/null`, a
kqueue), then apply two oracles:

1. **over-write** — was anything written past the declared 16 bytes?
2. **provenance** — is what landed there *uninitialised kernel memory*? A unique 16-byte marker was
   sprayed into kernel heap via xattr and freed beforehand, so a marker occurrence proves a
   disclosure of stale kernel memory rather than our own data.

All 35 target handlers were first resolved against the **live kernel's** sy_call table to confirm the
syscall numbers mean what the table claims (syscall 105 → `0xfffffff00a7d2f04`, matching the lab's
independently recorded `SYS_setsockopt`).

### Controls (both run in every batch)

- **POSITIVE** — `proc_info(callnum 9)`, the known-bad path, must fire:
  `wrote 448 B past declared=16` ✅ fired in every batch, so the detector demonstrably works.
- **NEGATIVE** — `getentropy(ptr, 16)`, which writes exactly 16 bytes, must stay clean:
  `negative control OK (getentropy wrote exactly 16, no false positive)` ✅ in every batch.

## Results

```
positive control OK (detector works):
  !!! POSITIVE-CONTROL proc_info(callnum=9) ret=0: wrote 448 B past declared=16  marker-in-tail=no
negative control OK (getentropy wrote exactly 16, no false positive)
```

Across the sweep, exactly one target appeared to over-write:

```
!!! necp_match_policy(syscall 460) ret=0: wrote 672 B past declared=16  marker-in-tail=no
      beyond=0400000001000000c7110000d823d89f1efd4407a4228142c842905cd3c308cf
```

**That hit is a false positive of this probe's model, and it is ruled out.** `sizeprobe` assumes any
`(PTR, SIZE)` pair is output-buffer + its size. For `necp_match_policy` that assumption is wrong —
XNU `syscalls.master` line 711:

```
460 AUE_NECP ALL { int necp_match_policy(uint8_t *parameters, size_t parameters_size,
                                         struct necp_aggregate_result *returned_result); }
```

`parameters_size` bounds the **input** (arg0); the output is a *separate* fixed-size struct (arg2)
that has **no size argument at all**, so writing the whole struct is correct behaviour and the caller
must supply an adequately sized result buffer by contract. (The same construction artifact is
documented in `KFuzz.c`'s own note about `necp_match_policy`.) The probe pointed every `PTR` at the
same buffer, so the correct output struct landed "past" the input's declared size and was flagged.

**No target leaked the kernel-heap marker** — including the 672-byte `necp_match_policy` write. So no
uninitialised kernel memory was disclosed anywhere in this sweep.

## Coverage caveat — several targets were never exercised

A clean line is only meaningful if the call actually reached its success path. Several targets
returned `-1` (e.g. `__channel_get_info`, `kqueue_workloop_ctl`, `proc_info_extended_id`,
`freadlink`), meaning their real paths were **not** reached and they remain **UNTESTED, not
"clean"** — the same `ok > 0` precondition that disqualifies the fuzzer's `one`/`rand` reports.

That is the honest split: **0 targets over-wrote a genuinely-bounded output buffer, and 0 leaked
kernel memory — among those that executed.**

## Verdict

The systematic version of the test that found the `proc_info` callnum-9 bug found **no second
instance of that class** across the read-style syscalls whose size argument genuinely bounds the
buffer that gets written. `proc_info` callnum 9 remains the only size-contract violation demonstrated
(and, per `results/proc_info_callnum9_oversize_2026-11-27.md`, it is still unfixed in 27.2.0 and
27.3.0).

**No kernel read, no kernel write.** This sweep closes the "maybe other syscalls ignore their size
argument" hypothesis for the surface tested, with a validated detector and an explicitly-flawed
single hit corrected rather than reported.

## Instrumentation lessons (both cost a run)

- `sizeprobe` initially had **no journal**, so when a run dropped its connection the whole sweep was
  lost with no way to know how far it got. Fixed: the journal is flushed **before** each call, so a
  fatal syscall is named by the last `BEFORE` line. That is why the sweep now runs in batches.
- The per-batch summary line prints the *total* target count rather than the batch's count, which
  reads as "35 swept" even for an 8-target batch. Cosmetic, but it made the first read of the log
  misleading; the per-batch `AFTER`/`done over=/ok=` journal lines are the reliable record.
