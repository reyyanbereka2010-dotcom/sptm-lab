<!--
[INPUT]: 24A446 and 24B156 decompressed kernelcaches, the existing
        AppleKeyStore size-flow report, and the AppleSEPKeyStore kext
        dispatch and size-field scans.
[OUTPUT]: build-pinned selector-0/1/16 handler provenance, the
          structureInput/structureInputSize dataflow, and a bounded verdict.
[POS]: host-only follow-up to the AppleKeyStore variable-size lead. It closes
       the selector-0/1/16 argument-marshalling question and leaves deeper
       SEP-command parsing outside this report.
-->

# AppleKeyStore selector 0/1/16 recheck — 24A446 vs 24B156

Date: 2026-11-27  
Scope: host-only static audit. No device I/O, installation, recovery, or
firmware operation was performed in this pass.

## Build identity

| Image | Path | SHA-256 |
|---|---|---|
| 24A446 (iOS 27.0.1) | `lab/kc/kernel-24A446.decompressed` | `786677a1a0b88923ecb509052f84ead50771cb6c653c59ebccc2562cf2409e71` |
| 24B156 (iOS 27.2.1) | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | `7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4` |

The target kext is `com.apple.driver.AppleSEPKeyStore`. All addresses below
are unslid static kernelcache VAs.

## Dispatch resolution

The external-method dispatcher is a relative-offset switch with 169 selector
entries. Both images validate `selector - 1 <= 0xa8` before the table branch.

| Build | Dispatcher | Selector-zero handler | Jump-table base | Jump table |
|---|---:|---:|---:|---:|
| 24A446 | `0xfffffff00916c778` | `0xfffffff00916c978` | `0xfffffff00916c868` | `0xfffffff009174d30` |
| 24B156 | `0xfffffff0091a596c` | `0xfffffff0091a5b6c` | `0xfffffff0091a5a5c` | `0xfffffff0091adf28` |

The selector targets are:

| Selector | 24A446 target | 24B156 target |
|---:|---:|---:|
| 0 | `0xfffffff00916c978` | `0xfffffff0091a5b6c` |
| 1 | `0xfffffff00916eae8` | `0xfffffff0091a7cdc` |
| 16 | `0xfffffff00916e558` | `0xfffffff0091a774c` |

The relative table offsets for selectors 1 and 16 are unchanged between the
two builds. The build-specific VA movement is relocation and kext layout
churn, not a new selector path.

## `structureInput` dataflow

The dispatcher preserves the `IOExternalMethodArguments *` in `x19` but the
three requested handlers do not consume it.

### Selector 0

The 24A446 handler reads the AppleKeyStore user-client object through `x22`,
then returns through the common tail at `0xfffffff009174130`. The 24B156
handler has the same shape and returns through `0xfffffff0091ad328`.

Neither handler reads `x19`, `args+0x30`, `args+0x38`, or `args+0x40`.

### Selector 1

The 24A446 handler reads `x22+0xf3`, calls the internal selector-1 state
routine, and uses `x22+0xf8`. The 24B156 handler has the same dataflow with
build-specific internal call targets. Neither handler reads the external
argument structure.

### Selector 16

The 24A446 target reads `x22+0xf0`, tests bit 4, and calls the internal object
through `x23`. The 24B156 target has the same sequence with relocated call
targets. Neither target reads `x19` or any `IOExternalMethodArguments` field.

Therefore, a caller-controlled `structureInputSize` cannot reach an
allocation, copy, indexed access, or store in selectors 0, 1, or 16.

## Generic blob helper boundary

The kext contains a separate generic blob helper:

| Build | Helper | Size read | Pointer read |
|---|---:|---:|---:|
| 24A446 | `0xfffffff00915c5a8` | `ldr w1, [x8, #0x38]` at `0xfffffff00915c670` | `ldr x0, [x8, #0x30]` at `0xfffffff00915c678` |
| 24B156 | `0xfffffff009195798` | `ldr w1, [x8, #0x38]` at `0xfffffff009195860` | `ldr x0, [x8, #0x30]` at `0xfffffff009195868` |

The inline path forwards the caller pointer and length to the OSData factory.
The destination is allocated from that same length before the copy. The
reviewed helper has no fixed-size destination or caller-length-to-fixed-buffer
conversion.

The helper is not called by selectors 0, 1, or 16. Its downstream SEP-command
parsers and the other selectors remain outside this bounded negative.

## Tooling check

The installed reverse-engineering readiness check was run before and after the
static pass:

`python3 /Users/USER/.codex/plugins/cache/claude-cowork/reverse-engineering/2.2.3/skills/reverse-engineering/scripts/check_tools.py --task ios`

Both checks reported `4/5` iOS tools present. `plutil`, `codesign`, `otool`,
and `lipo` were available. `class-dump` was absent. `class-dump` is not needed
for this kernelcache-only ARM64 disassembly, so the missing tool did not affect
the reviewed paths.

## Verdict

| Surface | 24A446 | 24B156 | Bounded conclusion |
|---|---|---|---|
| Selector 0 structure-length path | CLEAN_NEGATIVE | CLEAN_NEGATIVE | Handler does not read the external argument structure. |
| Selector 1 structure-length path | CLEAN_NEGATIVE | CLEAN_NEGATIVE | Handler uses internal user-client state only. |
| Selector 16 structure-length path | CLEAN_NEGATIVE | CLEAN_NEGATIVE | Handler uses internal object state only. |
| Stable address-selected `kread` from these handlers | CLEAN_NEGATIVE | CLEAN_NEGATIVE | No caller-selected source address reaches a read. |
| `kwrite` from these handlers | CLEAN_NEGATIVE | CLEAN_NEGATIVE | No caller-selected destination or value reaches a store. |
| Deeper SEP-command parsing through other selectors | OPEN | OPEN | Not adjudicated by this selector-specific pass. |

This closes the app-reachable selector-0/1/16 variable-size lead as a clean
negative for kernel R/W-shaped memory safety. It does not close every
AppleKeyStore selector or the deeper parser reached by blob-consuming
selectors. Any follow-up on that residual must use a separate build-pinned
static audit and a separately documented benign runtime receipt.

