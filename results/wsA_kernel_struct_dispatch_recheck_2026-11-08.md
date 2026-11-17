# Workstream-A kernel indexed dispatch recheck — 24A446

## Static candidate

The highest-ranked remaining generic-kernel site in `results/wsA_indirect.json`
was `0xfffffff00a79db24`, inside function
`0xfffffff00a79d3d8` in `com.apple.kernel`:

```text
ldrsw x8, [x19, #0xb8]
adrp  x9, 0xfffffff00ad43000
add   x9, x9, #0xf48              ; 0xfffffff00ad43f48
add   x10, x9, x8, lsl #6
ldr   x8, [x10, #0x28]
ldrb  w0, [x20]
blraa x8, x17
```

The table has 64-byte records and 64 entries. Its callback pointers are fixed
kernel-text targets in the 24A446 image; the table does not contain a
user-supplied pointer or value.

The surrounding command switch is the BSD `ioctl`/TTY family. It compares
against fixed TTY ioctl encodings including `TIOCSDRAINWAIT` (`0x80047457`)
and `TIOCSTI` (`0x80017472`). The index is the object field at `x19+0xb8`,
not an argument copied directly from user memory at the indirect call.

The matching XNU source path is the TTY line-discipline dispatch. Its
`TIOCSETD` handler validates the requested line number against `nlinesw` and
rejects negative values before assigning `tp->t_line`; the subsequent
line-discipline callback therefore consumes a validated internal index. This
closes the apparent unchecked indexed callback as a generic static false lead,
not as an arbitrary kernel write.

## Live syscall recheck

The repo's guarded on-device syscall harness ran:

```text
ksysfuzz one 499 64 5a17c0de
```

This is the 24A446 `work_interval_ctl` syscall. All 64 calls completed with
`ok=0`, `err=64`, `oob=0`, `weak_overrun=0`, and `userfault=0`. The errno
histogram was `EINVAL=14`, `other=50`; the helper remained alive.

The helper's ioctl descriptor census exposed sockets and `/dev/null`,
`/dev/zero`, `/dev/random`, `/dev/urandom`, and `/dev/aes_0`, but no TTY
descriptor, so the TTY callback path was not claimed as live-tested here.

## Result

No kernel read/write primitive, credential mutation, panic/reset, or uid-0
transition was demonstrated. The device identity after the run remained:

```text
uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

