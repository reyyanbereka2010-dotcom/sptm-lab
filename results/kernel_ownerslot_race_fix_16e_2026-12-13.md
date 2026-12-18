<!--
[INPUT]: depends on the two iPhone17,5 (T8140 / 16e) kernelcaches under
         lab/kc/27.0.1/24A446__iPhone17,5/ and lab/kc/27.2.1/24B156__iPhone17,5/,
         read through lab/kc/va_disasm.py (VA->instruction, device guard) and
         lab/kc/funcattr.py (LC_FUNCTION_STARTS attribution); and on the held
         receipt results/cve_2026_112474_2026-11-11.md (which localized the same
         fix on the older T8110 image via VAs 0xa6f754c -> 0xa73a95c).
[OUTPUT]: the T8140/16e image VAs for the ALREADY-HELD `_workq_exit` workqueue
          UAF fix: 24A446 0xfffffff00b0a5cd0 vs 24B156 0xfffffff00b0ef4d8, the
          added object+0x58 owner-slot protocol, the two direct callers per
          build, and an explicit HELD verdict (this is NOT a new bug).
[POS]: a cross-device re-localization note for the kR/W track. The lab held the
       bug on T8110 but had no 16e VA; this supplies it. It claims no new bug,
       no primitive and no trigger.
-->

# `_workq_exit` workqueue UAF fix on the 16e (T8140): 24A446 -> 24B156 VAs

Date: 2026-12-13
Target: iPhone17,5 (T8140 / "16e"). 24A446 (27.0.1, vulnerable) vs 24B156 (27.2.1).
Base: 0xfffffff007004000. All VAs are image VAs, measured with `--expect t8140`.

**Verdict: HELD, not new.** This is the same defect already recorded in
`results/cve_2026_112474_2026-11-11.md` (`_workq_exit`, CVE-2026-112474 family)
and `results/BUG_INVENTORY_2026-11-27.md` row 2. That receipt used the older
T8110/iPhone14,6 image (24A446 `0xa6f754c` -> 24B119 `0xa73a95c`). This note only
supplies the **T8140/16e VAs**, which the lab did not have.

## 1. How it was reached (and the false start)

A third-party repo (`Kimi-2011/ios27-iosurface-uaf`, target iPhone18,2 / T8150)
publishes a device-independent fingerprint
(`out/KERNEL-STRONG27.md` section 4): `mrs xT,tpidr_el1; ldr wV,[xT,#~0x4f0];
add xS,xO,#0x58; casa xA,xV,[xS]; ...; casl wC,wzr,[xS]` around a
`#0x638` clear. Searching the 16e images for it gives one hit per build:
`_workq_exit`. **The repo's own VAs do not map here** (different SoC); and the
site is **not new** -- it is the already-held workqueue UAF. Only the T8140 VAs
are added below.

## 2. The site on the 16e image (observed, [O])

| build | function entry | size | `swp xzr,[obj+0x638]` | `+0x58` owner protocol |
|---|---|---|---|---|
| 24A446 | `0xfffffff00b0a5cd0` | `0x18c` (396 B), `LC_FUNCTION_STARTS` certain | `0xfffffff00b0a5cec` | absent |
| 24B156 | `0xfffffff00b0ef4d8` (`pacibsp` entry) | `LC_FUNCTION_STARTS` reports the enclosing range `0xfffffff00b0ef41c` size `0xc04` (B outlined a cold block; the `pacibsp` entry itself is not listed) | `0xfffffff00b0ef510` | present, `0xfffffff00b0ef4f0`..`0xfffffff00b0ef524` |

Kext: `com.apple.kernel` (stripped, `nsyms=0`) in both builds.

### 24A446 -- `0xfffffff00b0a5cd0` (head)

```asm
0xfffffff00b0a5ce4  add      x29, sp, #0x30
0xfffffff00b0a5ce8  add      x8, x0, #0x638
0xfffffff00b0a5cec  swp      xzr, x19, [x8]     ; clear p_wqptr, NO lock/owner
0xfffffff00b0a5cf0  cbz      x19, #0xfffffff00b0a5d94
0xfffffff00b0a5cf4  mrs      x20, tpidr_el1
...
```

The body then calls `0xfffffff00ac44054` and `0xfffffff00ac435e0` on `[x19]`,
`[x19+8]`, `[x19+0x10]`, walks the list at `[x19+0xe0]` (record `x21-0x5d0`,
`+0x220` refcount via `ldaddl`, `0xfffffff00ac38ff8` at zero), and releases
`x19+0x38` -- i.e. the `workq_deallocate`-style teardown the held receipt
describes at `0xa6f754c`.

### 24B156 -- `0xfffffff00b0ef4d8` (added block)

```asm
0xfffffff00b0ef4f0  mov      x8, #0                 ; ADDED
0xfffffff00b0ef4f4  mrs      x20, tpidr_el1         ; ADDED
0xfffffff00b0ef4f8  ldr      w9, [x20, #0x4f0]      ; ADDED  current thread id (16e offset)
0xfffffff00b0ef4fc  add      x21, x0, #0x58         ; ADDED  p->p_wq_lock
0xfffffff00b0ef500  casa     x8, x9, [x21]          ; ADDED  try-lock, ownership
0xfffffff00b0ef504  cmp      x8, #0                 ; ADDED
0xfffffff00b0ef508  b.ne     #0xfffffff00b0ef5e4    ; ADDED  contended
0xfffffff00b0ef50c  add      x8, x0, #0x638
0xfffffff00b0ef510  swp      xzr, x19, [x8]         ; now under the lock
0xfffffff00b0ef514  ldr      w8, [x20, #0x4f0]      ; ADDED
0xfffffff00b0ef51c  casl     w2, wzr, [x21]         ; ADDED  unlock with ownership compare
0xfffffff00b0ef524  b.ne     #0xfffffff00b0ef600    ; ADDED  mismatch
```

Contended / mismatch edges call `(object+0x50, thread, 0)` via
`0xfffffff00ac323ac` / `0xfffffff00ac32ee0`.

**Note:** the thread-field offset differs from the held T8110 receipt
(`[x20,#0x4f0]` here vs `[x20,#0x4e8]` there). Whether that is the device or the
27.2->27.2.1 step is not resolved; the owner slot is the same `object+0x58`.

## 3. Callers (observed, [O])

| build | direct callers of the site |
|---|---|
| 24A446 | `0xfffffff00b0e8120` (fn `0xfffffff00b0e7f4c`), `0xfffffff00b189b8c` (fn `0xfffffff00b189574`) |
| 24B156 | `0xfffffff00b131ad0` (fn `0xfffffff00b1318fc`), `0xfffffff00b1d3b8c` (fn `0xfffffff00b1d3574`) |

## 4. What is added vs the held receipt

Only the T8140/16e addresses above. The bug, class, CVE family and the
already-recorded reachability analysis are unchanged. No new kernel UAF/OOB and
no new primitive is claimed here.

## 5. Provenance

* `results/cve_2026_112474_2026-11-11.md` -- the held T8110 analysis.
* `results/BUG_INVENTORY_2026-11-27.md` row 2.
* `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`,
  `lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5`.
* Tools: `lab/kc/va_disasm.py`, `lab/kc/funcattr.py`.
