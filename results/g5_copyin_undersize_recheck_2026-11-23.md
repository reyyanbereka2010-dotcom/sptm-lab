# G5 `copyin` allocator-size recheck — no allocator-resolved write suspect (2026-11-23)

<!--
[INPUT]: depends on the pinned 24A446 decompressed kernelcache and
        lab/kc/alloc_undersize.py structural allocator tracer.
[OUTPUT]: records the copy-in direction of the G5 undersized-allocation
          sweep and separates its scoped clean negative from unresolved sites.
[POS]: host-only continuation record for the kern-rw write-side census. It
       does not close copy-in sites whose allocator provenance is unresolved.
-->

Date: 2026-11-23  
Kernel: iOS 27.0.1 / `24A446`, `lab/kc/kernel-24A446.decompressed`  
Scope: host-only, read-only static analysis. No device action.

## Question

Does the allocator-resolved `copyin` subset contain a length greater than the
kernel allocation, creating a direct user-to-kernel overwrite candidate?

## Command and receipt

```text
python3 lab/kc/alloc_undersize.py \
  --kernel lab/kc/kernel-24A446.decompressed \
  --prim copyin \
  --json /tmp/g5_copyin_20261123.json
```

The tracer identifies the 24A446 `copyin` wrapper at
`0xfffffff00a3acec0`, traces the kernel destination in `x1`, and compares the
copy length in `x2` with the size argument passed to the two structural
`kalloc_type` entry points:

```text
copyin call sites: 420
allocator-resolved: 49/420
classification: 340 clobber/undef, 49 alloc-resolved,
                13 mem, 12 def, 5 imm, 1 callret
resolved size verdicts: 23 converge, 23 unknown, 3 no-size
SUSPECT sites (copy length not provably <= alloc size): 0
```

## Classification

The 49 rows for which the tracer recovered both an allocation identity and a
copy-length expression contain no `OVERFLOW` or `SUSPECT-stride` result. This
is a **scoped clean static negative** for those 49 allocator-resolved rows.

It is not a negative for the other 371 `copyin` sites. The tracer did not
recover allocator provenance or a complete size relation for those rows, so
they remain residual static coverage rather than evidence of safety.

The result does not establish an arbitrary `kwrite`. A `copyin` site would
still need an attacker-selected kernel destination in addition to an
undersized allocation. This pass found no allocator-resolved size violation
and performed no device test.

## Standing boundary

```text
allocator-resolved write suspect: NONE
arbitrary kwrite: NOT OBSERVED
device status: NOT CONTACTED; MiPhone unavailable
```

The existing 24A446 copy-in census remains the broader source for unresolved
destination-provenance work. This receipt only closes the allocator-resolved
subset and must not be promoted to a full 420-site negative.

