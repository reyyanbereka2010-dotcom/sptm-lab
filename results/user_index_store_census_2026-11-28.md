# User-index store census — 0 sites in the kernel's copyin callers (control-verified)

<!--
[INPUT]: copyin/copyinstr anchors; lab/kc/double_fetch.py --index / --control;
         the closed AppleARMPMU lead 0xfffffff0082f2888 as the positive control.
[OUTPUT]: lab/tmp_work/double_fetch_24A446.json (index_stores), this receipt.
[POS]: round-19 — closes the last uncensused write-side class (user-fetched index
       driving a scaled store into a kernel array), the shape of the closed lead.
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`. No device operation.

## 1. Class and method

A value loaded from a `copyin` destination (user-fetched) later drives the address of a
store through a kernel base: `add xA, xBase, xIdx, sxtw|sxtx|lsl` then `str xV, [xA]`, or
`str xV, [xBase, xIdx, …]`. Scope: the 286 kernel functions that call `copyin`/`copyinstr`
directly. `validated` = a conditional branch tested the loaded register after the load.

The tracker was not trusted on its first zero. A positive control
(`--control 0xfffffff0082f2888`, arguments seeded as user-fetched on the known AppleARMPMU
function) first reported 0 — two defects, both fixed before quoting anything:

| defect | effect | fix |
|---|---|---|
| `csel xA, xA, x16, eq` treated as a kill | the kept tainted address was dropped | `csel/csinc/csinv` propagate when the first source is tracked |
| scaled add has four operands (`add x8, x21, w9, sxtw`) but only `len == 3` was accepted | no address was ever marked | `len(parts) >= 3` |

After the fixes the control flags `0xfffffff0082f2888 str x23, [x8]` and the 11 sibling index
stores in the same function (exit 0).

## 2. Result [O]

```text
kernel functions with copyin/copyinstr: 286
USER-INDEX stores: 0     UNVALIDATED: 0
```

No kernel function that fetches user memory through `copyin`/`copyinstr` uses a fetched
value as a scaled store index through a kernel base.

## 3. Boundary

- `validated` over-approximates safety: the control's sites are tagged validated only
  because of the 32-bit overflow `cmp x9, w9, sxtw`, which does not bound the index. The
  census result is "no such store exists", so the tag does not matter here; it would for
  any future hit.
- Indexes fetched through helpers (`copyin_word`, `fuword*`, `sysctl_*`) rather than a
  direct `bl copyin` are out of scope, as are kexts (their user data arrives through
  `structureInput`, covered by `store_taint.py`).
- `str [xBase, xIdx]` with the index in a register scaled by `lsl #k` inside the memory
  operand is covered; pre-scaled indexes materialised by `mul`/`madd` are not.
- Nothing registered: `address_select_implemented` stays `[]`.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/double_fetch.py --control 0xfffffff0082f2888
~/pwnenv/bin/python lab/kc/double_fetch.py --index --json lab/tmp_work/double_fetch_24A446.json
```
