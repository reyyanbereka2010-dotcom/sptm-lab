<!--
[INPUT]: depends on results/kc265/sysent.pkl, lab/kc/sysent_read.py, and the
         iPhone17,5 23E254 device kernelcache.
[OUTPUT]: records the sysent record-layout correction, the reusable corrected
          handler map, and the sysent reachability re-verification for the
          Exclaves bounds-fix functions.
[POS]: closes Next-Move item "fix the results/kc265/sysent.pkl reader" and
       re-derives every sysent reachability claim on the device build from the
       corrected field.
-->

# sysent reader correction + Exclaves sysent reachability (device 23E254)

Date: 2026-12-01
Scope: host-only static analysis. Device not restored, updated, or flashed.
Device: iPhone 16e (`iPhone17,5`), iOS `26.4.1` / `23E254`.

## 1. The record-layout bug

`results/kc265/sysent.pkl` holds `(tableA, tableB)`, each a list of 558 4-tuples.
The prior reader took `rec[0]` as `sy_call`, producing `BASE+{0,1,2}` — i.e. the
syscall **number** cast to a VA.

Measured layout (validated on every record):

```
rec = (num, sy_call_va, const, narg)
 field 0: dense syscall number 0 .. 557           (== list index)
 field 1: absolute 64-bit handler VA               (all 558 in __text)
 field 2: constant 0x801xxxxx pair (2148580525 / 2150677677)
 field 3: narg 0 .. 8
```

Proof the layout is right (narg matches the known ABI):

```
sys1 exit   -> 0xfffffff00aba0364  narg=1
sys3 read   -> 0xfffffff00abf5e2c  narg=3
sys4 write  -> 0xfffffff00abf6c00  narg=3
sys5 open   -> 0xfffffff00a8a6034  narg=3
sys26       -> 0xfffffff00abef164  narg=4
```

The correct reader is `lab/kc/sysent_read.py` (asserts field 0 == index, field 1
is a VA, field 3 is 0..8). Corrected map written to
`results/kc265/sysent_handlers_corrected.json`.

## 2. Device sysent census (corrected)

```
table A (23E254): 558 records, 433 unique handlers
table B (23F77): 558 records, 433 unique handlers
```

433 unique handlers over 558 records; exactly two handler VAs are shared by many
entries (`0xfffffff00abf55d4` x112, `0xfffffff00abf55a4` x15) — the `nosys` /
`unimplemented` stubs. All 433 land inside `com.apple.kernel.__text`
(va `0xfffffff00a659000`, size `0x8878d0`).

## 3. Exclaves reachability re-verification (corrected reader)

Byte-scan call graph over device `__text`; handler set from the corrected reader.

| target | fn | is syscall handler | direct callers | handler direct-callers |
|---|---|---|---|---|
| `exclaves_inspection.c` SCID lookup | `0xfffffff00a6a8e58` | no | 0 | none |
| `exclaves_resource.c` `idx < page_count` body | `0xfffffff00a6ae9ac` | no | 0 | none |
| `exclaves_inspection.c` stackshot writer | `0xfffffff00a6a8eb8` | no | 0 | none |
| `exclaves_inspection.c` boot init | `0xfffffff00a6a7f24` | no | 0 | none |
| `exclaves_resource.c` append caller | `0xfffffff00a6ae5fc` | no | 4 | **none** |

Reverse 1-hop query: **no syscall handler has any direct callee inside the
Exclaves function set.** This confirms, from the corrected sysent field, the
negative already argued structurally in
`reports/exclaves_bounds_fixes_2026-11-30.md` §4.1: the Exclaves bounds bugs are
not reachable from any syscall entry point.

## 4. Verdict

- The sysent reader is fixed and the corrected handler map is saved.
- No syscall handler on the device is, or directly calls, any Exclaves bounds-fix
  function. The Exclaves lead stays **shape-only / not syscall-reachable**.
- Standing boundary unchanged: `kread backend: NONE`, `kwrite backend: NONE`.

## 5. Reproduce

```
python3 lab/kc/sysent_read.py            # prints table A/B handler counts
```
