# Small kernel hardening follow-up — VM-entry lock and route-socket bounds

Date: 2026-11-09  
Target: iPhone14,6 / A15 / iOS 27.0.1 (24A446), compared with 24B119

Scope was host-side disassembly and bounded call-graph analysis. No crash
trigger, lock-overflow pressure, kernel-memory corruption, credential change,
or KRW attempt was performed.

## 1. VM-entry shared-lock counter

### Evidence

The 24A446 helper at `0xfffffff00a369abc` performs the shared acquisition
without an explicit pre-wrap test. The corresponding 24B119 helper at
`0xfffffff00a3aa600` adds:

```text
ldr   w8, [x2]
and   w8, w8, #0x30000
cmp   w8, #0x10000
...
mov   w8, #0x40000
ldadd w8, w8, [x2]
ldapr wzr, [x2]
mvn   w9, w8
tst   x9, #0xfffc0000
b.eq  overflow_failure
```

The mask test is on the value returned by the atomic add: it detects the
packed shared-count field already at its all-ones state before the increment
would wrap. The adjacent helper at `0xfffffff00a3aa698` applies the same guard
to the dynamic-add path. The 24B119 failure branch calls the new
`0xfffffff00aabe6e0` routine, whose only visible stores are into its own stack
frame before the common assertion/logging path. It does not receive a
caller-controlled destination, length, or indirect call target.

### Reachability

The shared helper is called from the VM-entry cluster, including the call at
`0xfffffff00a3ac1b4` in the function beginning at `0xfffffff00a3abf10`.
That caller selects the shared versus exclusive path from an internal flag and
performs entry-range/state checks before the lock operation. The helper also
has two other direct callers in the same cluster (`0xfffffff00a3ac784` and
`0xfffffff00a3ae078`).

An upward graph walk through eight caller levels visited 6,204 kernel
functions. It did not resolve this helper to a named `mach_vm_*` wrapper in
the stripped A15 image; the two named paths encountered were
`_Xmach_port_assert_attributes` and `_Xmach_voucher_extract_attr_content`.
Therefore ordinary VM-map reachability is plausible from the function body
and source context, but a direct sandbox-to-helper path is not independently
proven by this graph. This is an important uncertainty, not evidence of
unreachability.

### Assessment

**Verdict: security hardening / panic containment, not a KRW primitive.**

The old behavior has a real counter-wrap correctness hazard in an internal
packed lock state. The new behavior detects the terminal count and enters an
assertion path. Even if a caller could accumulate the required roughly
16,384 shared-count increments, the observed failure path is a diagnostic
abort, not an attacker-selected kernel write or read. Deliberately reaching
that state on the 24A446 phone would be crash pressure and would not validate
KRW, so no MiPhone run was justified.

## 2. Route-socket `sockaddr_dl` length check

### Evidence

The 24A446 function at `0xfffffff00a4baeac` corresponds to the 24B119
function at `0xfffffff00a4fbe90`. The surviving `route.c` strings include:

```text
buf != NULL && buflen >= sizeof(*ss)
buflen >= sa->sa_len
size <= sdl->sdl_alen
```

The 24B119 body adds checks before the variable-length copy/parse path:

- compares the requested size against the `sockaddr_dl` length byte at
  `x19 + 6`;
- checks addition-derived endpoints against both the source and destination
  ranges;
- checks the subtraction used to derive the remaining length for underflow;
- rejects a wrapped `base + size` result; and
- routes invalid states to the existing assertion/error path.

The direct callers are in the kernel route-socket cluster. One nearby caller
contains the `rtsock.c` source reference and updates route-entry state. The
repository's existing ioctl inventory confirms that a sandboxed MiPhone app
can open `sock:route:raw`, but that inventory did not send a crafted route
message and therefore does not prove this parser is reached from the app.

### Assessment

**Verdict: likely malformed-`sockaddr_dl` OOB-read/copy hardening; no KRW.**

The old implementation lacks the explicit `sdl_alen` and wrapped-range
checks visible in 24B119. The changed values are still used as parser/copy
lengths; no store to a user-selected kernel address, kernel function pointer,
or arbitrary indexed slot was found. The correct next confirmation would be a
single well-formed route-message reachability probe that records only the
return code and response length. It is not warranted for KRW hunting unless
the route-message construction is already available and bounded.

## 3. Combined conclusion

| Candidate | A15 code evidence | App reachability | Memory-safety interpretation | KRW status |
|---|---|---|---|---|
| VM-entry shared-lock counter | 24B119 adds atomic-wrap detection and a new diagnostic helper | Internal path; named sandbox path unresolved | Real counter-wrap/panic-containment hardening | None |
| Route `sockaddr_dl` parser | 24B119 adds `sdl_alen`, underflow, and range checks | `PF_ROUTE` opens on MiPhone; parser reach not proven | Likely malformed-input OOB hardening | None |

These findings add kernel-side security context but do not change the current
frontier: `kread backend: NONE`, `kwrite backend: NONE`, and no independently
verified arbitrary kernel address/value control.
