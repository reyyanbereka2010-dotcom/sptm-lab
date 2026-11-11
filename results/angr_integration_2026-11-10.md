# angr integration — results, errors, limitations (2026-11-10)

Integration of angr 10.0.6 as an **optional** static-analysis tool, in the sense
that nothing in the repo requires it and the project venv was not modified.

- Wrapper: `tools/angr_diag.py` (read-only)
- Usage/limitations: `tools/README_angr_diag.md`
- Raw transcript: `results/angr_diag_validation_20261110_201633.txt`
- Self-test report: `results/angr_diag_selftest_20261110_202337.{json,md}`
- Mach-O reports: `results/angr_diag_macho_20261110_202336.{json,md}` (sptm),
  `results/angr_diag_macho_20261110_202336_1.{json,md}` (kext)

## 1. Environment

| | angr venv | project venv |
|---|---|---|
| interpreter | `/Users/USER/angr-lab/.venv/bin/python` | `./venv/bin/python` |
| python | 3.15.2 | 3.9.6 |
| angr / archinfo / pyvex / cle | 10.0.6 | **absent** |
| capstone | 5.0.9 | 5.0.9 |
| claripy | not installed as a distribution | absent |
| unicorn (`capabilities.unicorn_concrete_exec`) | **false** | n/a |

`import angr` / `import archinfo` both succeed in the angr venv; angr logs
`failed loading "unicornlib.dylib", unicorn support disabled`, so **concrete and
symbolic execution are unavailable** and the integration is static-only.

The project venv is unchanged: `verify` there reports `ok: false` with
`ModuleNotFoundError` for angr/archinfo/pyvex and exits 1. No install was
attempted in either venv.

## 2. Why pyvex rather than `angr.Project.factory.block()`

`p.factory.block(...)` is Capstone-backed, so comparing it to Capstone is
circular. The independent arm is **pyvex**, angr's own VEX lifter, which decodes
ARM64 through a separate front-end. Every verdict in this integration compares
those two.

## 3. Self-test (harmless ARM64)

`angr_diag.py selftest` compiles

```c
static int add(int a,int b){return a+b;}
int main(void){int s=0;for(int i=0;i<3;i++)s=add(s,i);return s;}
```

with `clang -arch arm64 -O0` into `results/angr_demo_src/hello_arm64`
(SHA-256 `de7322a4…`) and analyses it, plus built-in hand-encoded blobs.

Built-in blobs (base `0x1000`):

| sample | bytes | Capstone | pyvex | verdict |
|---|---|---|---|---|
| `prologue_ret` | 16 | 4 | 4 | AGREE |
| `adrp_ldr_ret` | 12 | 3 | 3 | AGREE |
| `stp_ldp_ret` | 16 | 4 | 4 | AGREE |
| `movz_movk_ret` | 12 | 3 | 3 | AGREE |
| `alu_straightline` | 40 | 10 | 10 | AGREE |
| `call_then_nop` | 8 | 2 | 1 | PARTIAL_PREFIX (VEX stops at `bl`, `Ijk_Call`) |

Harmless Mach-O:

- loads as `AARCH64`, entry `0x100000328` (= `_main`), backend `MachO`, `PIE=True`
- sections `__text@0x100000328`, `__unwind_info@0x1000003a8`
- `__text` cross-check: **AGREE**, 32/32 instructions, 8 VEX blocks, 128 bytes

## 4. Real target: `sptm_27.0.1.bin`

- loads as `AARCH64`, entry `0xfffffff0270a0388`, 8 segments, `MH_EXECUTE`
- sniff: `cputype=0x0100000c`, `cpusubtype=0xc0000002` → **arm64e**, with the
  recorded caveat that pointer-authentication semantics are not modelled
- `__text @ 0xfffffff027098000`: **AGREE**, 64/64 instructions, 4 VEX blocks,
  256 bytes

This is the case that caught the duplicate-IMark defect (§7.1). Before the fix
the same section reported 56/64 and `PARTIAL_PREFIX`, purely from angr-side
bookkeeping — a false alarm that would have looked like a Capstone problem.

## 5. Graceful failure on unsupported input

| input | result | classification |
|---|---|---|
| `lab/kc/com.apple.driver.AppleT8110DART.kext` (real arm64e kext) | `CLECompatibilityError: Unsupported Mach-O file type: 11` | sniffed `MH_KEXT_BUNDLE`, exit 3 |
| truncated Mach-O (400 B of a real one) | `struct.error: unpack requires a buffer of 8 bytes` | "malformed or truncated binary header" |
| non-Mach-O bytes | `CLECompatibilityError: Unable to find a loader backend` | "not a supported Mach-O/ELF" |

In each case the record contains `loaded: false`, the sniffer's independent
classification, and the captured CLE log lines. No analysis is fabricated after
a failed load, and `macho` exits 3 so callers can branch on it.

## 6. Graceful degradation under the project venv

| command | behaviour |
|---|---|
| `verify` | reports both import errors, `ok:false`, **exit 1** |
| `bytes fd7bbfa9fd030091c0035fd6` | 3 Capstone instructions, `VEX_UNAVAILABLE`, exit 0 |
| `blob <real __text> --base 0x100000328` | 8 Capstone instructions, `VEX_UNAVAILABLE`, exit 0 |
| `macho sptm_27.0.1.bin` | `ImportError at import: No module named 'angr'`, **exit 3** |

The Capstone-only path uses a small internal arch shim (`name`/`bits` only) so it
needs no archinfo; the cross-check half honestly reports itself unavailable
rather than silently reporting agreement.

## 7. Defects found and fixed during integration

1. **Duplicate IMarks / unreliable `instruction_addresses`.** pyvex emits
   multiple `IMark`s for some ARM64 instructions (`msr`/`mrs` are split across
   VEX instructions) and `irsb.instruction_addresses` under-reports
   (9 addresses for a 100-byte, 29-IMark block). Boundaries are now the *unique*
   IMark addresses. Without this: 56/64 instead of 64/64 on real `__text`.
2. **`angr.Project(..., default_opts={})` raises `TypeError`** — `Loader.__init__`
   does not accept it. Removed; `main_opts` only.
3. **`pyvex.lift(..., max_inst=0)` is rejected** by VEX
   (`invalid opt_level (1) or max_insns (0)`); the argument is now omitted
   unless a positive limit is given. Symptom was every sample reporting
   `VEX_UNAVAILABLE`.
4. **arm64e detection missed the ABI64 flag.** `cputype` is `0x0100000c`, not
   `0x0C`, so the arm64e note never fired on real binaries. Fixed; the note now
   appears on `sptm_27.0.1.bin` and the kext.
5. **Report filename collision.** Two `macho` runs in the same second overwrote
   each other. Reports now uniquify (`_1`, `_2`, …).
6. **Hand-written `stp/ldp` selftest sample was malformed** — it decoded as
   `stp / stp / ldr d8` instead of `stp / stp / ldp`. Corrected; the sample had
   been "validating" a decoder against bad input.
7. **Single-record reports rendered an empty Markdown file.** `macho`/`blob`
   reports are a bare record, not the aggregate `{env, blobs, macho}` shape the
   renderer expects, so `.md` contained only a header. The renderer now
   normalises a lone record; both report types were regenerated and inspected.
   Related: report filenames collided when two runs landed in the same second
   (§7.5).

## 8. Limitations that remain

- No concrete/symbolic execution (unicorn unavailable); static only.
- pyvex is a basic-block/prefix decoder: `PARTIAL_PREFIX` on any sample with
  control flow is expected, and VEX cannot lift some ARM64 (observed
  `Ijk_NoDecode` on `casl`-class atomics in probe runs).
- arm64e PAC not modelled; `MH_KEXT_BUNDLE` and `MH_FILESET` unsupported by CLE.
- CLE ignores several load commands (`LC_UUID`, `LC_SOURCE_VERSION`,
  `LC_CODE_SIGNATURE`) and warns about `MH_TWOLEVEL` namespacing; its symbol and
  binding view is therefore partial.
- Universal binaries: one slice only.
- Agreement between decoders is a statement about instruction boundaries, not
  about what the code does.

## 9. Reproduce

```bash
PY=/Users/USER/angr-lab/.venv/bin/python

$PY tools/angr_diag.py verify
$PY tools/angr_diag.py selftest
$PY tools/angr_diag.py macho sptm_27.0.1.bin --text-bytes 256
$PY tools/angr_diag.py macho lab/kc/com.apple.driver.AppleT8110DART.kext
$PY tools/angr_diag.py bytes fd7bbfa9fd030091c0035fd6

# no-angr degradation
./venv/bin/python tools/angr_diag.py verify; echo "exit=$?"
./venv/bin/python tools/angr_diag.py bytes fd7bbfa9fd030091c0035fd6
```

## 10. Status impact

None. The wrapper validates disassembly boundaries and reports loader structure.
It produces no exploitability, hit-rate, or privilege claim, and does not change
the standing result: **no kernel read/write, no `uid=0`.**
