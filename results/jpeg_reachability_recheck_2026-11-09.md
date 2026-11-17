# AppleJPEG selector reachability recheck — A15 / 24A446

## Scope

This was a bounded reachability check of the statically resolved
`AppleJPEGDriverUserClient` dispatch2022 table. It did not alter entitlements,
power state, buffer sizes, or selector arguments beyond the documented exact
shapes. The purpose was to determine whether the small AppleJPEG driver lead
could be promoted to a live kernel-memory candidate on MiPhone.

## Device result

Target: iPhone14,6 / iOS 27.0.1 / 24A446 / uid 501.

The live helper reached all ten table entries with the expected shapes:

```text
s0 ()              -> 0x00000000
s1 (88/88)         -> 0xe00002cc
s2 ()              -> 0x00000000
s3 (88/88)         -> 0xe00002cc
s4 (4096/4096)     -> 0xe00002bc
s5 (4096/4096)     -> 0xe00002cc
s6 (3488/3488)     -> 0xe00002bc
s7 (3488/3488)     -> 0xe00002cc
s8 (4/0)           -> 0xe00002bc
s9 ()              -> 0xe00002bc
s8 poweron(1)      -> 0xe00002bc
s1 (88/88) post    -> 0xe00002cc
s3 (88/88) post    -> 0xe00002cc
```

`0xe00002bc` is the delegate/not-open gate observed in the existing driver
audit; `0xe00002cc` is the ordinary `CannotLock` result. The power-on-gated
handlers did not become active. No crash, reset, stale data, pointer-shaped
kernel value, or controlled address change was observed.

## Post-run integrity

Independent post-run checks remained unchanged:

```text
uid/euid/gid = 501/501/501
krwprep: target proof CLOSED; kread NONE; kwrite NONE
selftest: 14/14 passed
```

## Verdict

AppleJPEG is **reachable but not a demonstrated kernel R/W lead** on this
device and build. The selector map is useful for future entitlement or
delegation research, but the current sandbox caller cannot pass the gate that
would make the potentially stateful handlers meaningful. No exploit or
privilege transition was attempted.

