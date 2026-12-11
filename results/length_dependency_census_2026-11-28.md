# Length-field dependency census — 1 dependency, validated; 0 unvalidated

<!--
[INPUT]: copyin/copyinstr anchors (re-verified 2026-11-28); lab/kc/double_fetch.py --length;
         lab/kc/va_disasm.py for the instruction-level read.
[OUTPUT]: lab/tmp_work/double_fetch_24A446.json (length_deps), this receipt.
[POS]: round-11 — the last uncensused adjacent write surface named in round 10
       (a user-fetched length reused as a later copy length).
-->

Date: 2026-11-28
Target: `iPhone14,6`, iOS 27.0.1 `24A446`. No device operation.

## 1. Method (`lab/kc/double_fetch.py --length`)

Each `copyin` destination (`x1 = sp/x29/xN + off`, `x2` immediate) becomes a user-tainted
region. A register loaded from it is a user length. A later `copyin`/`copyout`/`copyinstr`
whose `x2` derives from that register is a dependency, tagged with whether a conditional
branch (`cmp/tst/cmn/subs/adds`, `cbz/tbz`) tested the loaded register after the load, and
whether another copy site hit the same region before the use.

Two tracker defects were found by reading its first output and fixed before quoting:
`sp`/`x29` were never seeded as address bases (0 dependencies by construction), and the
length register set as `w2` was looked up as `x2` (three false positives in one function).

## 2. Result [O]

```text
LENGTH dependencies: 1        validated: 1        UNVALIDATED: 0        re-fetched: 0
```

The one dependency — function `0xfffffff00a41d1b4`:

```asm
0xfffffff00a41d448  add  x1, sp, #0x40
0xfffffff00a41d44c  mov  w2, #0x10
0xfffffff00a41d450  bl   copyin            ; {ptr x24, len x28} from user
0xfffffff00a41d458  ldp  x28, x24, [sp, #0x40]
0xfffffff00a41d460  mov  x8, #-0x2001
0xfffffff00a41d464  add  x8, x28, x8
0xfffffff00a41d468  cmn  x8, #0x2, lsl #12 ; carry iff x28 in [1, 0x2000]
0xfffffff00a41d46c  b.hi 0xfffffff00a41d4b4 ; else w27 = 0x16 (EINVAL)
0xfffffff00a41d4bc  mov  x1, x28
0xfffffff00a41d4c8  bl   0xfffffff00a244988  ; allocate exactly len bytes
0xfffffff00a41d4dc  mov  x2, x28
0xfffffff00a41d4e0  bl   copyinstr           ; maxlen = the validated len
```

The fetched length is range-checked to `[2, 0x2000]`, the destination is allocated with the
same validated value, and that value bounds `copyinstr`. The second `copyin` into the same
stack slot (`0xfffffff00a41d498`, 0xc bytes) is on a different path, not a re-fetch of the
same bytes. Benign.

## 3. Boundary

- Only `x2` of the copy sites is tracked; a fetched length that sizes a `memcpy`/loop
  instead of a copy wrapper is out of scope.
- Validation performed inside a called helper is not recognised and would appear as
  `UNVALIDATED`; none did.
- `ldp w8, w9` spacing is computed as 8 bytes (w/x normalisation) — over-approximates the
  tainted region, never under.
- Openable kexts: 0 `copyin` sites, so nothing to track there.
- Nothing registered: `address_select_implemented` stays `[]`.

## 4. Reproduce

```sh
~/pwnenv/bin/python lab/kc/double_fetch.py --length --json lab/tmp_work/double_fetch_24A446.json
```
