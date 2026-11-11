# `tools/angr_diag.py` — optional angr static-analysis wrapper

Read-only diagnostic front-end around angr 10.0.6. It never executes analysand
code and never writes to a target file. Nothing else in the repo depends on it;
if angr is absent the rest of the tooling is unaffected.

## Why it exists

1. **Independent instruction-boundary oracle.** Cross-checks Capstone against
   pyvex (angr's VEX lifter — a separate ARM64 decoder). Boundary disagreement
   is a silent source of both false positives and false negatives in every
   Capstone-based scanner in `lab/kc/`.
2. **Mach-O loading that tells the truth.** `angr.Project` is wrapped so an
   unsupported or malformed Mach-O produces a classified error record instead of
   a traceback or a false success.
3. **Environment probe.** Reports exactly which pieces of angr are importable
   from the running interpreter.

## Interpreter

```
/Users/USER/angr-lab/.venv/bin/python tools/angr_diag.py <cmd>
```

The project venv (`./venv/bin/python`, 3.9) is deliberately untouched and has no
angr. Under it the wrapper still runs: `verify` reports the missing imports and
exits 1; `bytes`/`blob` degrade to Capstone-only (`VEX_UNAVAILABLE`); `macho`
reports `ImportError` and exits 3.

## Commands

| Command | Purpose |
|---|---|
| `verify [--json P]` | Import/version report + capability flags. Exit 1 if angr/archinfo missing. |
| `macho PATH [--arch A] [--base N] [--text-bytes N] [--out D] [--no-report]` | Load with angr/CLE, report arch/entry/sections/symbols, cross-check the primary executable section. Exit 3 if it did not load. |
| `blob PATH [--base N] [--size N] [--arch A]` | Cross-check a raw code blob. |
| `bytes HEX [--base N] [--arch A] [--json P]` | Cross-check inline hex. |
| `selftest [--out D] [--text-bytes N]` | Built-in ARM64 samples + compiles a harmless ARM64 Mach-O with `clang` and analyses it, plus an unsupported and a truncated input. |

`--arch` accepts `aarch64`/`arm64` (plus `arm`, `amd64`, `x86` where the backend
supports them).

## Cross-check verdicts

| Verdict | Meaning |
|---|---|
| `AGREE` | Every Capstone instruction start matches a VEX boundary, and the two decoders cover the same span. |
| `PARTIAL_PREFIX` | Boundaries agree over the prefix VEX decoded, but VEX stopped early (basic-block end at a branch, or an instruction VEX cannot lift) while Capstone continued. |
| `MISMATCH` | A boundary differs. **This is a real finding** — one of the two decoders is misaligned. |
| `VEX_UNAVAILABLE` | pyvex could not lift the sample (or is not importable). |
| `NO_CAPSTONE` | Capstone produced no instructions (not code, or Capstone missing). |

`cross_check_stream` walks the whole section block-by-block (VEX stops at every
branch), so a full `__text` is validated rather than just its first block.

## Reports

JSON + Markdown into `results/`, timestamped:

```
results/angr_diag_{selftest,macho,blob}_YYYYMMDD_HHMMSS.{json,md}
results/angr_diag_cli_bytes_YYYYMMDD_HHMMSS.json
```

Report names never overwrite: a `_1`, `_2`, … suffix is appended on collision.
Every Mach-O report records the file SHA-256.

## Limitations (measured, not assumed)

- **unicorn is unavailable in this interpreter** (`failed loading
  "unicornlib.dylib"`). Concrete and symbolic execution are therefore disabled;
  everything here is static lifting/disassembly. `verify` reports
  `capabilities.unicorn_concrete_exec: false`.
- **pyvex is a prefix/basic-block decoder.** It ends a block at a branch and
  bails (`Ijk_NoDecode`) on instructions it cannot lift, so `PARTIAL_PREFIX` is
  expected on samples containing control flow — it is not evidence of a
  Capstone error.
- **VEX duplicate IMarks.** pyvex emits more than one `IMark` for some ARM64
  instructions (e.g. `msr`/`mrs` split across VEX instructions) and
  `irsb.instruction_addresses` under-reports. The wrapper derives boundaries
  from the **unique** IMark addresses; without that, a real binary shows phantom
  mismatches (`sptm_27.0.1.bin` reported 56/64 until this was fixed).
- **arm64e is collapsed to AARCH64.** CLE sets `cputype=0x0100000c`
  (`CPU_ARCH_ABI64|CPU_TYPE_ARM64`), `cpusubtype=0xc0000002`. Pointer
  authentication is not modelled; the report says so explicitly.
- **`MH_KEXT_BUNDLE` (11) is unsupported** by CLE — real arm64e kexts in
  `lab/kc/` are rejected with `CLECompatibilityError`. Handled, not worked
  around.
- **Universal binaries** load a single slice; CLE's choice is reported, not
  controlled.
- **CLE Mach-O warnings** (`LC_UUID`, `LC_SOURCE_VERSION`, `LC_CODE_SIGNATURE`,
  `MH_TWOLEVEL` namespacing) are captured into the report; they mean CLE's
  load-command coverage is partial, not that the code is wrong.
- **No exploitability commentary.** The tool reports structure and boundaries.
  Agreement between two decoders says nothing about a binary's behaviour.
