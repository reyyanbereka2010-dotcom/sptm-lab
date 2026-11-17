# Sandbox registration-store lead — 24A446 / 24B119

## Scope

This is the remaining same-version lead from
`results/kext_idxstore_delta_2026-11-06.txt`: a registration-pointer array in
`com.apple.security.sandbox` indexed by a global atomic counter.

## Static trace

The candidate exists in both builds:

| build | function | counter | pointer array | indexed store |
|---|---:|---:|---:|---:|
| 24A446 | `0xfffffff009fa99b0` | `0xfffffff0080e7aa0` | `0xfffffff0080e7aa8` | `0xfffffff009fa9e50` |
| 24B119 | `0xfffffff009fe5894` | `0xfffffff0080f51c8` | `0xfffffff0080f51d0` | `0xfffffff009fe5d4c` |

The store sequence is:

```text
ldaddal w20, w8, [counter]
adrp/add x9, fixed-kernel-global
str    x9, [array, w8, uxtw #3]
```

The next registration uses a fixed `w8 = 1` increment and another fixed
kernel-global pointer. There is no user-sized index or user-supplied pointer in
the store sequence. The consumer at `0xfffffff009f9d750` iterates the current
counter and reduces the result to a 16-bit mask.

## Reachability check

- The candidate function has no direct `BL` callers in the 24A446 call index.
- Its only decoded pointer reference is
  `com.apple.security.sandbox __DATA_CONST.__const + 0x488`, consistent with an
  internal callback/function-pointer table.
- The apparent three-entry 2022 method table at `0xfffffff0080e70f8` is not a
  valid app dispatch table: the 40-byte records contain function pointers at
  offsets 0 and 32 with zero fields between them. The repository’s
  reference-checked `method_table.py` reports `tables found: 0` for this kext.
- The exhaustive openable indexed-store scan found 46 reachable indexed stores,
  all in `com.apple.driver.AppleH11ANEInterface`; none were in the sandbox
  kext. The sandbox registration store therefore has no app-openable path in
  the current evidence.

## Device result

The installed repo build remains an ordinary mobile process:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

The built-in userspace/Mach probes also returned `EPERM` for `setuid(0)`,
`seteuid(0)`, and `setreuid(0,0)`, with no privileged task ports. No kernel write
or ucred patch was attempted from this lead.

## Verdict

This candidate is a kernel-internal registration array, not a demonstrated
user-controlled kernel write. It does not produce uid 0 on 24A446, and the
stage-C ucred patch remains unimplemented because no write primitive has been
demonstrated.
