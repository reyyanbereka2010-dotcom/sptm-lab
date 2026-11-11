# NECP resolver-signature static diff — A446 versus B119

## Scope

This is a read-only comparison of the NECP resolver-signature function that
was previously associated with CVE-2026-112507. It uses the A15/iPhone14,6
kernelcache pair:

- 24A446 / iOS 27.0.1: `0xfffffff00a51f4f4`, 248 instructions
- 24B119 / iOS 27.2: `0xfffffff00a5608e0`, 448 instructions

No malformed kernel state, crash pressure, credential change, or new MiPhone
input was used. The existing bounded MiPhone result is retained separately in
`results/necp_112507_miphone_recheck_2026-11-09.md`.

## Verdict

The apparent `+0x200/+0x208` write sink is **not present in 24A446**. Those
stores are B119-only instructions in an expanded implementation. Therefore
this pair does not establish an A446 OOB write, let alone an app-controlled
kernel write primitive. Confidence: **high** for the negative localization;
**medium** for attributing the whole function rewrite to a particular CVE
without an Apple symbol-level patch description.

## Exact code difference

The A446 body performs object lookup/allocation and list maintenance. Its
non-stack stores are to a freshly allocated `0x8004`-byte object and its
internal links:

```text
strh w8, [x0, #0x10]
str  x8, [x0, #0x18]
str  x8, [x0, #0x20]
str  x8, [x0]
str  x0, [x8, #8]
```

The same fixed-object/list pattern occurs on the second allocation path. The
remaining non-stack store is a state-field update at `[object+0x234]`.

B119 adds a TLV walker over a kernel-owned buffer whose base and length are
loaded from the resolver object (`[x27,#0x5a8]` and `[x27,#0x5a0]`). It adds
checks for:

- minimum input length before reading a tag or header;
- pointer-wrap on `base + offset` and `offset + 1`;
- `offset + 5` and value-length residual checks;
- value-end checks before advancing to the next record;
- the TLV tag `0xcb` and the length needed by the associated field;
- an invalid path that returns through the existing error/cleanup flow.

The B-only stores are:

```text
str x26, [x9, #0x208]
str x2,  [x9, #0x200]
```

Here `x9` is reloaded from the saved function argument (the socket/object
context), `x26` is a validated allocation/result from the parser helper, and
`x2` is the parser's bounded length/state value. These are fixed fields in the
socket-owned object, not a user-supplied destination. The B119 parser's copy
helper at `0xfffffff00aac9b10` also rejects a destination/source span that is
shorter than the requested length before copying.

## Reachability and impact

The 24A446 setsockopt dispatch for option `0x1120` is reachable from the
uid-501 helper. The observed inputs produced ordinary `EINVAL`, `ENOENT`, or
`ENOPROTOOPT` results. They did not create the resolver object state that the
B119-only TLV walker consumes, and no kernel state change, disclosure, crash,
or privilege transition was observed.

Thus the evidence supports only:

- **Confirmed:** public socket-option dispatch is reachable;
- **Confirmed:** B119 contains additional TLV parsing and explicit length/
  wrap validation;
- **Not confirmed:** an A446 TLV OOB write at this function;
- **Not confirmed:** an attacker-controlled destination or value;
- **Not confirmed:** kread, kwrite, pointer disclosure, or uid 0.

## Next static targets

If this lead is revisited, extract the producers and consumers of the
resolver object's fields rather than replaying the same socket option:

1. the A446 callers at the `0x1120` dispatch and the session path around
   `0xfffffff00a6455fc`;
2. all writers to the resolver-object fields at `+0x5a0`, `+0x5a8`, `+0x200`,
   and `+0x208`;
3. the allocation/free and lock ownership around the `0x8004`-byte object;
4. the resolver-session entitlement gate and any copyout of the stored fields.

No device test is justified by the current evidence: the missing prerequisite
is a concrete resolver-session/TLV state, not more malformed option values.

`target proof: CLOSED` · `kread backend: NONE` · `kwrite backend: NONE`
