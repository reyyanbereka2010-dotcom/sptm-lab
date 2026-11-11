# angr diagnostic report

Generated: 2026-11-10T20:23:37

## Environment

- interpreter: `/Users/USER/angr-lab/.venv/bin/python`
- python: 3.15.2 (main, Oct 25 2026, 16:57:51) [Clang 21.0.0 (clang-2100.3.34.2)]
- versions: `{"angr": "10.0.6", "archinfo": "10.0.6", "pyvex": "10.0.6", "capstone": "5.0.9", "cle": "10.0.6", "claripy": null}`
- capabilities: `{"unicorn_concrete_exec": false}`
- import OK: True

## Notes / limitations

- Read-only: no angr state is executed; no target file is modified.
- unicorn is unavailable in this interpreter -> concrete/symbolic execution is disabled; only static lifting/disassembly is used.

## blob `prologue_ret` (base 0x1000, 16 bytes)

- cross-check verdict: **AGREE**
- capstone=4 pyvex=4  (pyvex jumpkind=Ijk_Ret)

## blob `adrp_ldr_ret` (base 0x1000, 12 bytes)

- cross-check verdict: **AGREE**
- capstone=3 pyvex=3  (pyvex jumpkind=Ijk_Ret)

## blob `stp_ldp_ret` (base 0x1000, 16 bytes)

- cross-check verdict: **AGREE**
- capstone=4 pyvex=4  (pyvex jumpkind=Ijk_Ret)

## blob `movz_movk_ret` (base 0x1000, 12 bytes)

- cross-check verdict: **AGREE**
- capstone=3 pyvex=3  (pyvex jumpkind=Ijk_Ret)

## blob `alu_straightline` (base 0x1000, 40 bytes)

- cross-check verdict: **AGREE**
- capstone=10 pyvex=10  (pyvex jumpkind=Ijk_Ret)

## blob `call_then_nop` (base 0x1000, 8 bytes)

- cross-check verdict: **PARTIAL_PREFIX**
- capstone=2 pyvex=1  (pyvex jumpkind=Ijk_Call)
- capstone-only tail (beyond pyvex block end): 1 insn

## macho — `/path/to/sptm-lab/results/angr_demo_src/hello_arm64`

- loaded: arch=AARCH64 bits=64 entry=0x100000328 backend=MachO PIE=True
- sniff: kind=macho64 filetype=MH_EXECUTE cpu=arm64
- sections: __text@0x100000328, __unwind_info@0x1000003a8
- named symbols: `{"_main": 4294968104}`
- text cross-check (__text @ 0x100000328): **AGREE** (cap=32 vex=32, 8 VEX blocks, 128 bytes)
- CLE loader notes: INFO: Found LC_BUILD_VERSION @ 0x258; INFO: Found minimum version 27.2.0; WARNING: LC_SOURCE_VERSION is not handled yet; WARNING: LC_CODE_SIGNATURE is not handled yet; INFO: Parsing exports; INFO: Parsing 3 symbols; INFO: Parsing module init/term function pointers; INFO: Parsing dyld bound symbols and fixup chains (ios15 and above); INFO: Linking /path/to/sptm-lab/results/angr_demo_src/hello_arm64; INFO: Mapping /path/to/sptm-lab/results/angr_demo_src/hello_arm64 at 0x100000000; INFO: Linking cle##externs; INFO: Mapping cle##externs at 0x100100000

## unsupported_demo — `/path/to/sptm-lab/results/angr_demo_src/not_a_macho.bin`

- **did NOT load** (CLECompatibilityError at angr.Project): Unable to find a loader backend for /path/to/sptm-lab/results/angr_demo_src/not_a_macho.bin.  Perhaps try the 'blob' loader?
- classification: no loader backend recognized the file (not a supported Mach-O/ELF)
- sniff: kind=unknown filetype=None cputype=None note=not a Mach-O magic (treated as raw blob)

## truncated_demo — `/path/to/sptm-lab/results/angr_demo_src/truncated.macho`

- **did NOT load** (struct.error at angr.Project): unpack requires a buffer of 8 bytes
- classification: malformed or truncated binary header
- sniff: kind=macho64 filetype=MH_EXECUTE cputype=0x0100000c note=None
