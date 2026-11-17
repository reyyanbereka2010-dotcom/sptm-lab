# `vnode_spec_revokewait` indirect-table recheck — 2026-11-10

## Scope

This is a static-only follow-up to the small A446→B119 core-kernel delta in
`vnode_spec_revokewait` (`0xfffffff00a44e78c` →
`0xfffffff00a48f810`). The question was whether the two indirect dispatches
hide an attacker-controlled callback, destination, or value path that would
justify a bounded MiPhone check.

## Exact dispatch logic

In A446 the function loads `x22` from the authenticated object reached through
`x21+0x78`, then computes `x22 >> 24`:

- `0xfffffff00a44e904`..`0xfffffff00a44e930`: stride `0x38`, table base
  `0xfffffff00ad44150`, callback at row offset `+0x18`, six rows.
- `0xfffffff00a44e96c`..`0xfffffff00a44e99c`: stride `0x70`, table base
  `0xfffffff00ad44690`, callback at row offset `+0x20`, seven rows.

The function does not contain a local explicit comparison proving that
`x22 >> 24` is below six or seven. That is the only residual memory-safety
question in this dispatch shape.

## Table contents

The A446 table slots are in the kernel `__DATA` segment. Decoding the
arm64e chained-fixup words with the image link base shows that every callback
slot resolves into `__TEXT_EXEC`:

| table | rows | decoded callback targets |
|---|---:|---|
| `0xfffffff00ad44150` | 6 | all six rows → `0xfffffff00a78e614` |
| `0xfffffff00ad44690` | 7 | `0xfffffff00a8b124c`, `0xfffffff00a78e614`, `0xfffffff00a7a5de4`, `0xfffffff00a3dd9dc`, `0xfffffff00a7a2a88` (rows 4 and 5), `0xfffffff00a78b92c` |

The corresponding B119 tables at `0xfffffff00ad88160` and
`0xfffffff00ad886a0` likewise contain only `__TEXT_EXEC` targets. B119 also
adds the authenticated/null/state-bit check on the vnode-side object at
`+0xd8` before reaching the dispatch logic; it does not change the table into
an external or user-provided callback mechanism.

## Reachability and sink assessment

The direct branch scan found no code callers for the A446 function. The two
observed references are indirect table roots, and the existing workstream
classification conservatively labels them with broad `EXT`/`IOCTL`/`MACH`/
`SYS`/`SYSCTL` tags. Those tags are root categories, not proof that a
sandboxed app controls the `x21` object or its `+0x18` field.

The table entries themselves do not provide an arbitrary destination or value:
they resolve to fixed kernel text. No copyin/copyout, user-pointer store, or
attacker-selected kernel address appears in the reviewed dispatch slice.

## Verdict

- **Confirmed:** B119 adds lifecycle/revoke hardening; the callback tables are
  fixed in-image function-pointer tables whose decoded entries point to kernel
  text.
- **Unresolved hypothesis:** an invalid internal object field could make
  `x22 >> 24` select outside the six/seven-row table. The present evidence
  does not show that a sandboxed process can construct or corrupt that object.
- **Not shown:** UAF, arbitrary callback control, kernel read, kernel write,
  credential modification, or a crash trigger.

No MiPhone run was performed: there is no concrete app-controlled input for
this internal vnode object, and manufacturing one would add crash pressure
without resolving reachability. KRW status remains `target proof: CLOSED`,
`kread backend: NONE`, and `kwrite backend: NONE`.
