# AppleCLCD2/DCP map-helper caller scan — 2026-11-22

## Scope

This is a static follow-up to the live selector-27 valid-range recheck. It
checks whether `map_memory_dart` has an alternate caller with a different task
source, return path, or error path that could turn the known assertion DoS into
a disclosure or kernel read/write primitive.

Artifacts:

- iOS 27.0.1 / `24A446`: `lab/kc/kernel-24A446.decompressed`
- iOS 27.3 beta / `24C5037i`:
  `/path/to/sptm-resources/lab/kc/kernel-24C5037i.decompressed`

## 24A446 result

The selector-27 handler is `0xfffffff009ac9bf4`. Its input-size guard is
`0x10`. On the accepted path it loads the DCP-client vtable from
`[client+0xd8]` and loads the task from `[client+0xe8]` before the indirect
call. The direct instruction sequence is:

```text
0xfffffff009ac9c28  ldr x0, [x0, #0xd8]
0xfffffff009ac9c2c  ldr x1, [x2, #0xe8]
...
0xfffffff009ac9c54  blraa ...
```

The DCP map veneer is `0xfffffff009ab1130`. Branch-reference enumeration found
four references to it:

```text
0xfffffff009aaaa00  bl    0xfffffff009ab1130
0xfffffff009aaac38  bl    0xfffffff009ab1130
0xfffffff009aab188  bl    0xfffffff009ab1130
0xfffffff009ab7cc4  b     0xfffffff009ab1130
```

The first three are descriptor-wrapper paths. The last is the tail path from
`DCPLink::allocateDescWithAddressRange`. The allocator has four direct callers
at `0x9a9a9b0`, `0x9a9abac`, `0x9a9adcc`, and `0x9aa6f44`; they all pass a task
argument into the same caller-task descriptor construction.

The common `map_memory_dart` body is `0xfffffff009acdac8`. Its four failure
branches at `0x9acdca8`, `0x9acdcd0`, `0x9acdcf8`, and `0x9acdd20` call the
panic routine. The disassembly contains no error return from those branches.

## 24C5037i result

The selector-27 handler is `0xfffffff009bd01dc`; its exact accepted-path
instruction sequence is anchored at `0xfffffff009bd01f8` and still loads
`[client+0xe8]` as the task before the indirect call.

The common `map_memory_dart` body is `0xfffffff009bd40cc`. It retains the same
four fatal failure branches. The corresponding panic calls are at
`0x9bd42ac`, `0x9bd42d4`, `0x9bd42fc`, and `0x9bd4324`, followed by the same
panic routine. The success path still returns only after the normal descriptor
and DMA setup sequence.

The 27.3 beta DCP map veneer is `0xfffffff009bb7640`. Branch-reference
enumeration again found exactly four references:

```text
0xfffffff009bb0e78  bl    0xfffffff009bb7640
0xfffffff009bb10b0  bl    0xfffffff009bb7640
0xfffffff009bb1600  bl    0xfffffff009bb7640
0xfffffff009bbe200  b     0xfffffff009bb7640
```

The veneer itself still loads the DART mapper from the descriptor wrapper and
does not introduce a second task or a cross-task mapping source.

## Classification

**Static bounded negative for an alternate app-reachable map-helper caller.**
The two kernelcaches preserve the same caller topology: selector-27 supplies
the AppleCLCD2 client-bound task, the DCP wrappers feed the common map helper,
and all map-helper failures terminate in `panic()` rather than returning a
partially initialized descriptor.

The privileged or non-app task branch remains untested. The ordinary uid-501
AppleCLCD2 connection has no second caller path in
these artifacts that would justify a kread/kwrite escalation attempt.

The live valid-range negative remains the device-side authority:
`results/clcd2_valid_caller_range_recheck_2026-11-22.md`.

