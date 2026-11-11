# NECP resolver option recheck — MiPhone / 24A446

## Result

The bounded `necpfuzz` probe reached the public socket option machinery from
the uid-501 helper, including the private `TCP_MULTIPATH` mode and the local
loopback connection used as the subflow prerequisite. It did not produce a
kernel crash, pointer disclosure, controlled kernel state change, or privilege
transition.

Observed results for option `0x1120` were ordinary validation/error returns:

- new/all-zero form: `EINVAL` in the ordinary socket path and `EINVAL` in the
  MPTCP-shaped path;
- update/all-zero form: `ENOENT` in the `SOL_SOCKET` path;
- `IPPROTO_TCP`/`IPPROTO_IP` forms: `ENOPROTOOPT` or `EINVAL`;
- PF_SYSTEM control socket: opened, but option `0x1120` returned `EINVAL`.

The same run also showed unrelated accepted baseline options in the bounded
`0x1001..0x1030` scan. Those successes are not evidence that the resolver TLV
parser accepted attacker-controlled state.

## Post-run oracle

- uid/euid/gid: `501/501/501`.
- `krwprep`: target proof `CLOSED`; kread `NONE`; kwrite `NONE`.
- sandbox remained intact: `/var/root` and `/private/var/root` denied.
- no new helper crash was observed during the recheck.

## Verdict

This confirms an app-reachable socket-option surface, not the vulnerable
resolver-parser store or a kernel write primitive. The 112507 lead remains a
static candidate until a resolver-session/TLV state is shown to reach the
rewritten parser and an independent kernel-memory oracle changes.
