# Control-message surface (sendmsg/recvmsg ancillary data) — on-device probe

Date: 2026-11-27
Device: **MiPhone** — iPhone14,6 (A15), iOS 27.0.1 build 24A446, `Darwin 27.0.0 / xnu-13432.2.10~2 / RELEASE_ARM64_T8110`
Tool: new `cmsgsweep` command (source in `JBApp/NECPProbe.swift`)
Status: **negative — no over-write, no leak, no crash**

## Why this surface

Adjacent to the socket-option surface (see `results/socksweep_2026-11-27.md`) and explicitly
left untested by it. Control-message parsing is reachable from any sandboxed app with **no
entitlement**, and `SCM_RIGHTS` / `cmsg_len` handling is a historically bug-rich area. The
direction that matters for us is **kernel → user**: if the kernel writes more ancillary data
than the caller's `msg_control` buffer, that is a kernel over-write and, on a read path, a
disclosure primitive.

## Method

Three parts, all from the app:

1. **`SCM_RIGHTS` recvmsg canary sweep** — send a message carrying one fd over an `AF_UNIX`
   socketpair, then call `recvmsg` with `msg_control` pointing at a 512-byte buffer whose
   tail is `0xAA`, declaring `msg_controllen = L` for L in 20 values (0, 1, 4, 8, 11, 12, 13,
   15, 16, 17, 20, 23, 24, 25, 31, 32, 48, 64, 128, 256). A write past `L` changes the canary.
2. **`IP_PKTINFO` / `IPV6_RECVPKTINFO` recvmsg canary sweep** — enable the ctl-option on a
   loopback UDP socket (`AF_INET` and `AF_INET6`), self-send, then the same canary test at 15
   sizes each.
3. **Hostile `cmsg_len` sendmsg sweep** — 19 lengths (0, 1, 4, 8, 11, 12, 13, 15, 16, 17, 20,
   24, 32, 64, 128, 4096, 65535, **0xFFFF_FFF0**, **0xFFFF_FFFF**) × 4 level/type pairs
   (`SOL_SOCKET`/`SCM_RIGHTS`, `SOL_SOCKET`/`SCM_CREDS`, `IPPROTO_IP`/`IP_PKTINFO`,
   `IPPROTO_IPV6`/`IPV6_PKTINFO`), each **journaled and fsynced before the call** so a panic
   would name the culprit.

## Results

```
cmsgsweep: SCM_RIGHTS sendmsg -> 32 (ctl 16 B)
  SCM_RIGHTS recvmsg canary: clean on 20 sizes
  inet PKTINFO recvmsg canary:  clean on 15 sizes
  inet6 PKTINFO recvmsg canary: clean on 15 sizes
cmsgsweep: hostile cmsg_len sweep done (19 lengths x 4 level/type pairs)
cmsgsweep: done
```

- **50 recvmsg canary tests** across three independent control-data paths: **zero canary
  violations** — the kernel never wrote past the `msg_controllen` the caller declared.
- **76 hostile `cmsg_len` sendmsg calls**, including `0xFFFFFFF0` and `0xFFFFFFFF`: no panic,
  no crash, device healthy afterwards (`uname` verified). Journal tail confirms the extreme
  values were actually executed:
  `sendmsg lvl=0xffff typ=1 cmsg_len=4294967295` … `sendmsg lvl=0x29 typ=61 cmsg_len=4294967295`
- **Test validity check:** the `SCM_RIGHTS` send returned 32 with a 16-byte control message,
  which means the Darwin `cmsghdr` layout used (12-byte header, `CMSG_DATA` at +12,
  `CMSG_ALIGN` = 4 — note `cmsg_len` is `socklen_t` here, unlike Linux's `size_t`) was correct
  and the kernel genuinely accepted and processed the message. The probe was exercising the
  real path, not failing early.

## CORRECTION (2026-11-27, after the tooling audit): this result is largely VACUOUS — do not cite it

**The "clean on 50 tests" figure above does not mean what it says.** Verified in the source: the
SCM_RIGHTS loop re-armed the socket with

```swift
if got <= 0 { _ = send(a, data, 32, 0) }      // plain data — NO control message
```

and only when the previous `recvmsg` had *failed*. So after the first successful rung the socket held
no control message, every later `recvmsg` parsed nothing, and the canary had nothing to check. The
validation quoted above ("the send returned 32 with a 16-byte control") proves the **first**
iteration only.

The PKTINFO loops have the same defect in a different form: the re-arm was
`sendto(fd, [0x55], 1, 0, nil, 0)` — a **NULL destination** on an unconnected UDP socket, which fails
with `EDESTADDRREQ`, so only the initial self-send ever put a packet in front of the checker.

**Effective coverage was therefore ~1 of 50 rungs per path (~3 of 63), not 50.**

Fixed in the same session: every rung now arms a **fresh** message before its `recvmsg` (a real
`sendmsg` with `SCM_RIGHTS`; a `sendto` to the socket's own bound address), and a **failed re-arm is
counted as VACUOUS rather than silently reported as clean**, so this failure mode cannot recur
unnoticed. The corrected probe is built but **not yet run** — the device was lost to a developer-trust
reset before it could be exercised, so the control-message surface remains **UNTESTED**.

## Verdict

**Nothing established.** The original claim below — a tested negative on the control-message surface —
is withdrawn: the instrument did not test what it reported. The socket-option result (`socksweep`)
stands, but it too is conditional: its discovery phase discards options returning `EINVAL`/`EFAULT`,
so options needing a specific buffer shape were never canary-tested, and it has no positive control
either (tooling audit, 2026-11-27).



## Remaining adjacent surface (not covered here)

- `sendmsg` **over-read** direction (kernel reading past the user's control buffer) is not
  userland-observable without guard-page placement, and would not by itself yield a primitive.
- Raw-socket-only options (`IPV6_RTHDR`, `IP_HDRINCL` paths) need entitlement and were not
  reachable in this model.
- The `com.apple.kernel` delta rows remain unattributed (stripped kernel, `nsyms=0`) — the
  standing blocker for CVE localisation, unchanged by this work.
