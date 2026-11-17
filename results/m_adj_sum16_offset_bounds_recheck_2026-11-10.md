# `m_adj_sum16` offset/length validation — A15 / 24A446 → 24B119

## Verdict

**Classification:** real kernel bounds-hardening change in the mbuf checksum
path. The old implementation used 32-bit endpoint arithmetic and compared
the resulting values separately; B119 adds 64-bit endpoint validation before
each checksum walk. This is a plausible integer-overflow / invalid-mbuf-range
fix, but the diff alone does not demonstrate an attacker-controlled
out-of-bounds read or write.

**Confidence:** high that the patch is intentional security hardening; medium
that the old condition is reachable with malformed network metadata; low that
it yields memory corruption, kread, or kwrite on MiPhone.

## Exact binary delta

The matched core-kernel functions are:

```text
24A446: 0xfffffff00a7b9148  (147 instructions)  m_adj_sum16
24B119: 0xfffffff00a7fcc04  (150 instructions)

24A446: 0xfffffff00a7b9394  (36 instructions)   m_sum16
24B119: 0xfffffff00a7fce5c  (37 instructions)
```

The A446 body accumulates the mbuf-chain length with 32-bit `w` arithmetic
and uses comparisons equivalent to:

```text
chain_length >= dataoff
chain_length >= start
chain_length >= packet_length
```

before invoking the checksum walker. B119 inserts three endpoint checks using
64-bit `x` arithmetic and unsigned-high branches:

```asm
add     x9, x1, w2, uxtw       // start + (dataoff - start)
cmp     x9, w8, uxtw
b.hi    invalid_mbuf_range

neg     w1, w1
add     x9, x1, w21, uxtw      // dataoff + (start - dataoff)
cmp     x9, w8, uxtw
b.hi    invalid_mbuf_range

add     x9, x22, w21, uxtw     // bytes + trailing length
cmp     x9, w8, uxtw
b.hi    invalid_mbuf_range
```

The B119 error paths carry the `m_adj_sum16` and `m_sum16` diagnostics,
including `invalid mbuf chain` and `mbuf ... len (...) < off+len (...)`.
The same diagnostic hardening is present in the A446→24B156 (iOS 27.2.1)
kernel diff; the older `%d` diagnostic form is replaced by `%u`.

The adjacent `m_sum16` pair makes the arithmetic change explicit. A446 does:

```asm
add     w10, w2, w8
cmp     w9, w10
b.lo    invalid_range
```

while B119 widens the endpoint before comparing it:

```asm
mov     w10, w2
add     x10, x10, w8, uxtw
cmp     x10, w9, uxtw
b.hi    invalid_range
```

Thus a wrapped 32-bit `off + len` can no longer appear smaller than the
actual chain length and pass the old check.

## Root cause and bug class

`m_adj_sum16` adjusts a checksum over selected portions of an mbuf chain, and
`m_sum16` validates the selected `[off, off + len)` range before calling the
checksum walker. Its inputs are `start`, `dataoff`, and `datalen`; the logical
ranges are derived from additions and subtractions such as `dataoff + datalen`
and `off + len`. In A446 those endpoint calculations can wrap in 32-bit
arithmetic or become inconsistent with the actual chain length before the
checksum walker is entered.

That is an **integer-overflow / range-validation defect**. In the most direct
bad state, `off + len` wraps to a small value, so the old `m_sum16` check can
accept an endpoint that is numerically inconsistent with the packet length.
The downstream walker then receives an invalid offset/length pair.
The available evidence does not show that this reaches attacker-controlled
bytes or an arbitrary kernel address: the walker follows mbuf metadata and
has its own null/length failure paths. Treating the change as a confirmed OOB
read or write would overstate the evidence.

The relevant upstream source shape is in
[`bsd/kern/uipc_mbuf2.c`](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/uipc_mbuf2.c),
where `m_adj_sum16` calls `m_sum16` for the leading and trailing ranges.

## Caller and privilege-boundary review

The A446 image contains 11 direct calls to the function. The callsites are in
the core networking image and include checksum adjustment from the IPv4 and
IPv6 input paths, TCP/UDP processing, IPv6 fragmentation, PF normalization,
and DLIL/Skywalk checksum handling. The corresponding source-family callers
include:

```text
bsd/netinet/ip_input.c
bsd/netinet6/ip6_input.c
bsd/netinet/tcp_input.c
bsd/netinet/udp_usrreq.c
bsd/netinet6/udp6_usrreq.c
bsd/netinet6/frag6.c
bsd/net/pf_norm.c
bsd/net/dlil_input.c
bsd/skywalk/nexus/flowswitch/flow/flow_agg.c
```

This proves that the component is present and linked into the A15 kernel. It
does not prove that a sandboxed app can choose the internal mbuf metadata.
An app can create ordinary sockets and generate traffic, but the most relevant
inputs here are packet headers, receive-side checksum state, fragmentation,
driver-provided checksum metadata, PF configuration, and kernel-created mbuf
layout. Raw packet injection and malformed-packet tests were not run.

## Impact boundary

The patch is consistent with preventing an invalid checksum range from
reaching a kernel mbuf walker and therefore may prevent a panic or a
memory-safety failure when upstream metadata is inconsistent. It does **not**
expose a copyout, user-controlled kernel destination, function-pointer write,
or paired arbitrary read/write. No credential modification, kernel pointer
leak, kread, or kwrite is demonstrated.

## MiPhone decision

No device trigger was justified. A safe uid-501 MiPhone census already
confirmed the target as iPhone14,6/A15 on 24A446, but a read-only census cannot
exercise this packet-parser condition. Deliberately malformed packets or
crash-pressure testing would not distinguish the endpoint arithmetic from the
many surrounding networking checks and would cross the current non-destructive
validation boundary.

## Next inspection targets

1. Confirm the exact 24A446 callsite/source mapping for the receive-side
   `ip_input`, `ip6_input`, `tcp_input`, and UDP callers.
2. Audit whether any app-reachable socket operation can cause kernel-created
   mbufs with inconsistent `m_pkthdr.len` or checksum offsets without raw
   packet privileges.
3. Check PF configuration only through read-only state inspection before
   considering the separate PF MSS candidate.
4. Keep any future device validation to ordinary valid traffic and diagnostic
   logging; do not send malformed packets or attempt to force a panic.

## Result

This is a credible, small kernel hardening lead and a useful explanation for
the A446→B119 delta. It remains a **bounds-validation issue, not a KRW
primitive**. Authoritative KRW state remains `target proof: CLOSED`, `kread
backend: NONE`, and `kwrite backend: NONE`.
