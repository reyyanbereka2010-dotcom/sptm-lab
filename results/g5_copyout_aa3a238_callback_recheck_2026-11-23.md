<!--
[INPUT]: depends on the pinned 24A446 kernelcache, the G5 `copyout` row at
        `aa3a238`, the `aa3a104` caller chain, and the bounded MiPhone
        receipts in `krw_device_session_2026-11-23.md`.
[OUTPUT]: records the callback, allocation, and final-length proof for the
          `aa3a238` row and keeps the device result separate from the proof.
[POS]: host-only continuation record for the final allocator-resolved G5
       `copyout` row. It distinguishes bounded label output from arbitrary
       kernel read and write primitives.
-->

# G5 `aa3a238` callback-contract recheck — 24A446 — 2026-11-23

## 1. Core implementation

The pinned 24A446 table maps syscall 386 to `aa3a4b0`. The entry wrapper
loads the first word of the nested user `struct mac`, then calls `aa3a104`.
The relevant chain is:

```text
bsd_syscall_table[386].sy_call
  -> aa3a4b0
  -> aa3a104
  -> aa3a238 (copyout)
```

`aa3a104` accepts only `1 <= m_buflen <= 0x2000`. It allocates the input and
output buffers with the same `m_buflen` through `a244988`. The output callback
receives the output allocation, the input allocation, and the same bounded
length. The callback reached by the direct syscall wrapper is `aa3a4c4`, which
passes selector `0x78` to the common label-output routine `aa39750`.

`aa39750` initializes an output-buffer structure with:

```text
data pointer = aa3a104's x23 allocation
capacity     = min(m_buflen, INT32_MAX)
used         = 0
flags        = no growth requested
```

The provider callback receives a pointer to this structure, not the raw
output allocation. The append helpers are `a78e180` and `a78e2e0`:

- `a78e180` rejects an append when `requested > capacity - used`.
- `a78e2e0` obtains the source string length, calls `a78e180`, copies only
  after the capacity check, and increments `used` by the accepted length.
- The growth branch allocates a replacement buffer and updates the structure
  only after the requested size passes the checked arithmetic. This branch is
  not selected by the `aa3a104` callback's initialized flags.

The final instructions in `aa3a104` force a NUL at `x23 + m_buflen - 1`,
then calculate `strlen(x23) + 1` and pass that result to `copyout`. The forced
NUL is within the allocation, and the callback's checked append contract
ensures:

```text
strlen(x23) + 1 <= m_buflen <= 0x2000
```

The allocation is freed with the same `m_buflen` after the copyout. The
current upstream XNU implementation expresses the same contract in
`mac_do_get`: it copies in `m_buflen`, allocates an output buffer of that
length, invokes the getter, forces the final byte to NUL, and copies out
`strlen(output) + 1`. Its label externalization uses a fixed-length sbuf
whose capacity is the same bounded output length. See
[Apple's XNU `security/mac_base.c`](https://github.com/apple-oss-distributions/xnu/blob/main/security/mac_base.c).

### Verdict

`aa3a238` is a clean static negative for an undersized allocator source,
caller-selected kernel-source selection, and arbitrary kernel read/write.
The row is bounded label serialization. The device schedule remains a
separate clean negative: the installed helper's flat-pointer corpus produced
only `EFAULT`/`EINVAL` and did not reach a successful provider result. That
device limitation does not reopen the static size proof.

The 37 allocator-resolved G5 `copyout` rows now classify as 37 converged
size relations and 0 concrete suspects. The other 513 `copyout` sites remain
open because allocator provenance was not recovered for them.

## 2. Taste self-check

- The proof uses the exact `aa3a104` bound and allocation size.
- The provider callback is separated from the raw output pointer.
- The final `strlen + 1` bound is derived from the forced terminator and the
  checked append helpers.
- The current XNU source is used as a corroborating contract, not as a claim
  that the 24A446 binary is byte-identical to current upstream.
- This row is not promoted to arbitrary `kread` or `kwrite`.

## 3. Suggestions for improvement

1. Keep the remaining 513 G5 `copyout` sites open until their source and
   allocator provenance are recovered independently.
2. Do not repeat the flat syscall corpus. A future device harness needs a
   real nested `struct mac` with a bounded user string and canary region.

