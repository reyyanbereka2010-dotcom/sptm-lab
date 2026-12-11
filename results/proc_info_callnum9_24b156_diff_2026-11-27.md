# `proc_info` call-number 9 cross-build status — 24A446 versus 24B156

<!--
[INPUT]: depends on the extracted 24A446 and 24B156 kernelcaches, the
existing 24A446 device receipt, and the local ARM64 disassembly helpers.
[OUTPUT]: records whether the call-number 9 fixed-size output path changed in
24B156 and separates the robustness finding from kernel-R/W impact.
[POS]: cross-build adjudication for the app-reachable proc_info lead. It
does not claim a 24B156 device result and does not provide an exploit path.
-->

## Scope

This is a host-only, no-flash comparison of the local iOS 27.0.1 / 24A446
kernelcache and the local iOS 27.2.1 / 24B156 kernelcache for BSD syscall 336,
`proc_info`, call number 9. The existing 24A446 device receipt records a
fixed-size output that exceeds the caller-declared buffer. This pass checks
whether the dispatcher or the call-number 9 helper contains a corresponding
24B156 size-validation change.

No device was contacted in this pass. No firmware was installed or flashed.

## Artifacts

| Build | Kernelcache | Role |
|---|---|---|
| 24A446 | `lab/kc/kernel-24A446.decompressed` | device-tested baseline |
| 24B156 | `.analysis/27.2.1_24B156/kernel-24B156.decompressed` | local 27.2.1 comparison |

The comparison used `funcstarts.py`, Capstone ARM64 disassembly, and the
existing `kernel_func_match.py` function-key check.

## Static result

### Syscall entry and dispatcher

The 24A446 syscall-table entry for syscall 336 resolves to the short wrapper at
`0xfffffff00a7ea2d4`. The corresponding 24B156 wrapper is at
`0xfffffff00a82deac`. Both wrappers are 0x44 bytes and have the same
instruction sequence.

Both wrappers load the syscall argument record, preserve the output pointer,
and branch to the larger dispatcher:

| Build | Wrapper | Dispatcher |
|---|---:|---:|
| 24A446 | `0xfffffff00a7ea2d4` | `0xfffffff00a7ea318` |
| 24B156 | `0xfffffff00a82deac` | `0xfffffff00a82def0` |

The dispatcher is 0x530 bytes and 332 instructions in both builds. The ordered
mnemonic sequence is identical. The differences are relocation and data-layout
references, not added checks or changed control-flow operations.

The dispatcher uses a 20-entry call-number jump table. The call-number 9
branch is:

| Build | Call-number 9 branch target | Forwarded operation |
|---|---:|---|
| 24A446 | `0xfffffff00a7ea720` | `b 0xfffffff00a7ec664` |
| 24B156 | `0xfffffff00a82e2f8` | `b 0xfffffff00a83023c` |

The branch bodies are instruction-for-instruction equivalent at the relevant
interface:

```text
mov x0, x1
mov x1, x4
mov x2, x6
restore frame
branch to the call-number 9 helper
```

No `buffersize` comparison or clamp was inserted in this dispatch branch in
24B156.

### Call-number 9 helper

The helper reached by that branch is 0xb0 bytes and 44 instructions in both
builds. It has the same mnemonic-key identity in the two kernelcaches.

| Build | Helper | Key downstream call |
|---|---:|---:|
| 24A446 | `0xfffffff00a7ec664` | passes `w1 = 9` at `0xfffffff00a7ec6ac` |
| 24B156 | `0xfffffff00a83023c` | passes `w1 = 9` at `0xfffffff00a830284` |

The helper obtains the process object, calls the call-number 9 operation, and
returns its status. Its control flow has no new declared-length check in
24B156. The downstream operation is relocated, but the helper’s structure and
argument roles remain the same.

## Device evidence boundary

The existing 24A446 receipt reports that call number 9 returns success while
writing a fixed record larger than the declared output size. The recorded
fixed output sizes are 144 bytes for flavors 0 and 1, 296 bytes for flavor 4,
and 464 bytes for flavor 6. With a declared size of 16, the largest recorded
tail is 448 bytes.

The receipt also records these boundaries:

- the output describes the queried process;
- the overrun lands in caller-owned memory;
- the recorded tail contained no canary bytes or kernel-looking pointers;
- no kernel address oracle, privilege transition, or arbitrary kernel R/W was
  observed.

Those observations are 24A446 device evidence. They are not a 24B156 runtime
receipt. Static equivalence makes a code-level fix unlikely, but it does not
replace a 24B156 device confirmation.

## Verdicts

```text
24A446 call-number 9 fixed-size output bug: CLEAN_POSITIVE
24B156 code-level size-validation fix: CLEAN_NEGATIVE within static scope
24B156 runtime behavior: OPEN; no device receipt in this pass
Kernel read/write primitive: CLEAN_NEGATIVE within examined path
```

This lead is a real bounded robustness/validation issue on the tested 24A446
build. It is not evidence of arbitrary kernel read or write. The unresolved
item is only whether Apple changed behavior outside the compared code or
whether the same static path behaves differently at runtime on 24B156.

## Safe follow-up

If a 24B156 device receipt is required, repeat the existing non-mutating
canary-based observation with the device build verified first. Do not flash or
update the device. Record the result as a separate runtime receipt rather than
changing this host-only verdict.

