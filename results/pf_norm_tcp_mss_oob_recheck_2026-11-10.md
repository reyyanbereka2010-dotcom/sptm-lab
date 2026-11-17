# XNU PF TCP MSS option delta — A15 / 24A446 → 24B119

## Verdict

**Classification:** real kernel memory-safety hardening candidate; likely
short-option out-of-bounds access in the TCP normalization path. It is not an
arbitrary kernel read/write primitive.

**Confidence:** medium-high for the old-build bug shape, low-to-medium for
sandbox or remote reachability on this iPhone because the required PF rule
configuration was not established.

## Exact binary delta

The full-kernel guard inventory identifies:

```text
24A446: 0xfffffff00a576664  (161 instructions)
24B119: 0xfffffff00a5b8430  (163 instructions)
```

The only substantive inserted validation at the option-handling site is:

```text
cmp     w12, #4
b.lo    reject_current_option
```

It appears after the existing checks that the option length is at least two
and no greater than the remaining option bytes, and before the code forms a
16-bit value at `option + 2`. The remainder of the A/B body preserves the
same MSS comparison and conditional rewrite.

## Root cause

The corresponding XNU source shape is the PF TCP option normalizer:

1. Copy TCP options into a fixed `MAX_TCPOPTLEN` local buffer.
2. Read `optlen = optp[1]`.
3. Accept `optlen >= 2 && optlen <= cnt`.
4. For `TCPOPT_MAXSEG`, read and possibly write a 16-bit MSS at `optp + 2`.

For an MSS option declaring length 2 or 3, `optp + 2` is not a complete
16-bit field. If the malformed option is at the end of the copied options,
the halfword load can read past the initialized option data and the
conditional halfword store can cross the local buffer boundary. The new
minimum-length-4 check is exactly the missing structural validation for the
MSS payload.

The old-build class is therefore a **malformed TCP-option OOB read with a
conditional OOB write / uninitialized-stack read**, not a user-selected
kernel-address write. The write is to the local option buffer or later packet
rewrite state derived from it.

## Reachability and privilege boundary

The normalizer is entered only when a matching PF scrub rule has a nonzero
`max_mss` setting. The official XNU implementation calls the option
normalizer under that condition. PF rule creation and modification go through
the PF device ioctl path, which requires a superuser credential in the
corresponding open-source implementation.

That means a uid-501 app cannot establish the enabling rule through the
ordinary PF control interface. Existing system or networking anchors could
still make the path process packets on a configured device, but the iPhone
SE 3's active PF configuration was not available from the sandbox. A bounded
read-only MiPhone check through the existing SPBY SSH endpoint confirmed the
target is still iPhone14,6 / Darwin 27.0.0 / uid 501; the endpoint has no
`/bin/sh`, its built-in interpreter does not expose `pfctl`, and
`sysctl net.pf` returned `unknown oid`. That is an observability limitation,
not evidence that PF is disabled. No malformed packet or crash-pressure test
was run.

## Impact boundary

The candidate can affect kernel packet-processing integrity if the PF scrub
path is enabled and a malformed TCP MSS option reaches it. The inspected
code does not materialize an attacker-controlled kernel destination, expose a
copyout source, or provide a paired arbitrary read/write. It therefore does
not establish kread, kwrite, a credential change, or uid 0.

## Next inspection targets

1. Confirm whether 24A446 enables PF and whether any active scrub rule sets
   `max_mss` on the SE 3.
2. Follow the exact callers from `pf_test`/`pf_test6` into the TCP normalizer
   and identify which interfaces or system anchors can select the rule.
3. Compare the B119 counterpart's full option-loop exit paths for any second
   short-option case.
4. Keep device validation read-only: configuration/state inspection only;
   do not send malformed MSS options or intentionally exercise the old
   memory-corruption condition.

## Result

This is the strongest newly surfaced small core-kernel delta in the current
pass, but it remains a configuration-dependent memory-safety candidate. It
does not change the authoritative KRW state: `target proof: CLOSED`, `kread
backend: NONE`, and `kwrite backend: NONE`.
