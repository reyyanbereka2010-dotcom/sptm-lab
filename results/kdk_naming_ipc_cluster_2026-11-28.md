# KDK naming of the ipc cluster — one function confirmed, one bounded, one still unnamed

<!--
[INPUT]: the recovered 27.0.1 KDK (kernel.release.t8142 dSYM + plain kernel),
         lab/kc/kdk_transfer_all.py, named-callee Jaccard against macOS.
[OUTPUT]: this receipt; the ipc lead's function identities at graded confidence.
[POS]: round-32 — turns "unnamed object" into "named call path", and states exactly which
       link stays unproven.
-->

Date: 2026-11-28
No device operation.

## 1. Bulk transfer coverage [O]

`lab/kc/kdk_transfer_all.py` keys every function on both sides by its mnemonic multiset
(names from the dSYM symbol-only Mach-O, instructions from the plain kernel):

```text
macOS functions keyed        24,849   (16,993 distinct keys)
iOS 24A446 functions         15,728
  named uniquely              3,183   (20%)
  ambiguous key               1,554
  unmatched                  10,991
```

Name map: `lab/tmp_work/kdk_names_24A446.json`.

## 2. The three targets [O/I]

| iOS VA | result | confidence |
|---|---|---|
| `0xa21d968` | **`_ipc_right_copyin`** — exact mnemonic multiset (1.000, 612 vs 604 insns) **and** 8 shared named callees (`_ipc_right_check`, `_ipc_port_make_sonce_locked`, `_ipc_port_copy_send_any_locked`, `_ipc_mqueue_changed`, `_mach_port_guard_exception…`) giving Jaccard 0.400 against `_ipc_right_copyin` | **[O] strong — two independent methods** |
| `0xa20b788` (1044 insns, the caller) | the **mach-message send copyin path** (`ipc_kmsg_copyin_from_user`-like): its named callees are exactly that function's signature in Apple's source — `_ipc_right_copyin`, `_ipc_right_copyin_check_reply`, `_ipc_right_copyin_cleanup_destroy`, `_ipc_kmsg_init_trailer_and_sign`, `_mach_port_guard_exception`, `_memmove` | **[I] bounded — not an exact name** |
| `0xa214eac` (156 insns, the free path) | **unnamed**: 8 callees, none in the transfer map; ipc-only ranking tops out at 0.899 on implausible neighbours | **unnamed — not claimed** |

Structural note on the caller: in macOS the only out-of-line caller of
`_ipc_right_copyin_cleanup_destroy` is the 48-insn `_ipc_object_copyin`, so the iOS
1044-insn function is the *inlined* kmsg-copyin path, which is why exact matching fails and
why a body/histogram name for it would be a guess.

## 3. What this does to the determinism question

The index path is now located in the **message-send copyin path**, not in a request-table
bookkeeping routine: `0xa20b788` copies rights out of a user message, calls
`ipc_right_copyin`, and then reaches the request-table free body with `x2 = [x27+0xc]` where
`x27` rides in as an argument of that copyin call. That makes "the +0xc value is a stored
request-table index" **less likely, not more** — an argument-threaded u32 in a copyin path is
more consistent with a rights/cleanup code than with a saved table index.

Consequence: the ipc lead's race hypothesis loses its best remaining support, and the
deterministic-trigger question is now **unanswered in the negative**: nothing in the named
structure suggests a path that pushes `idx ≥ table_entries` from user input.

## 4. State

`address_select_implemented` stays `[]`; no store has been driven; the device harness is
healthy and `ipcrace` remains available for any future, better-shaped stimulus.

## 5. Reproduce

```sh
~/pwnenv/bin/python lab/kc/kdk_transfer_all.py --json lab/tmp_work/kdk_names_24A446.json
~/pwnenv/bin/python lab/kc/name_from_kdk.py --dsym /tmp/kdk270full/…/DWARF/kernel.release.t8142 0xfffffff00a21d968
```
