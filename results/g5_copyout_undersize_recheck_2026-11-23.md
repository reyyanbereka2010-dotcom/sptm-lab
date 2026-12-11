# G5 copyout allocator-source recheck — scoped clean negative

<!--
[INPUT]: depends on the decompressed 24A446 kernelcache and the allocator
        tracing performed by lab/kc/alloc_undersize.py.
[OUTPUT]: records the copyout-direction allocator recall, size verdicts, and
          unresolved static sites for the kern-rw continuation.
[POS]: host-only static receipt for the G5 copyout direction. It does not
       establish a device-reachable kernel read or write primitive.
-->

Date: 2026-11-23
Target: iPhone SE (3rd generation) kernelcache `24A446`
Device action: none. MiPhone was not contacted, flashed, updated, restored,
rebooted, or moved into recovery.

## Question

Re-run the structural allocator trace in the `copyout` direction. The goal is
to determine whether any allocator-resolved call site has a copy length that
exceeds its allocated object size and therefore supplies a concrete
undersized-buffer lead for later reachability testing.

This is a host-only static pass. It does not convert a copyout site into
`kread64(address)` or `kwrite64(address, value)` without a caller-selected
destination, source, length, and device oracle.

## Exact command

```text
python3 lab/kc/alloc_undersize.py \
  --kernel lab/kc/kernel-24A446.decompressed \
  --prim copyout \
  --json /tmp/g5_copyout_20261123.json > /tmp/g5_copyout_20261123.txt
```

## Observed result

```text
kernel           : lab/kc/kernel-24A446.decompressed
copyout          : 0xfffffff00a3ada3c   (tracing x0, len x2)
allocators (structurally identified): 0xfffffff00a244988(x1), 0xfffffff00a24541c(x1)
copyout call sites: 550

recall (x0 traced to a structural allocator): 37/550
classification breakdown:
     380  x0=clobber/undef
      89  x0=mem
      37  alloc-resolved
      23  x0=def
      18  x0=callret
       3  x0=imm

size verdicts over resolved sites:
      32  unknown
       5  converge

SUSPECT sites (copy length not provably <= alloc size): 0
```

The 37 allocator-resolved sites contain five `converge` results and 32
`unknown` results. No resolved site was classified as a concrete size
violation. The remaining 513 call sites are not allocator-resolved by this
trace: 380 are `clobber/undef`, 89 are `mem`, 23 are `def`, 18 are
`callret`, and three are `imm`.

## Classification

This is a **scoped clean static negative for undersized copyout among the 37
allocator-resolved sites**. It is not a clean negative for all 550 sites,
because 513 sites do not have enough structural provenance for the tool to
compare the allocation and copy length. Those sites remain listed as an open
static residual rather than being treated as safe.

No reviewed result supplies all of the following: an app-reachable caller, a
caller-selected kernel address, a caller-selected value or source, a
caller-controlled length, and a reproducible device oracle. No device test is
justified by this pass alone.

```text
copyout backend: NONE
arbitrary kread: NOT DEMONSTRATED
arbitrary kwrite: NOT DEMONSTRATED
```

## Residual for later investigation

1. Improve allocator and copyout provenance for the 513 unresolved sites.
   Preserve the site address and classification when adding a stronger
   `x0`/length data-flow rule.
2. Re-rank only sites that become both allocator-resolved and length-resolved.
   Do not run the device harness for an unresolved static row.
3. Keep any later device test on the already-installed build. Do not install
   or flash a different iOS image for this branch.

