# AppleAVD provenance recheck — 2026-11-10

Target: iPhone SE (3rd generation), `iPhone14,6` / A15 / iOS 27.0.1
(`24A446`). Comparison: `24A446` → `24B119`. This is a static,
non-destructive follow-up to the earlier `processFrameDone` guard report.

## 1. Verdict

The earlier AppleAVD item is downgraded from “strong kernel-memory-safety
candidate” to **unconfirmed internal hardening/queue-path change**.

Confidence is **medium-high** that the reviewed sandbox-facing path does not
provide a kernel read/write primitive. Confidence is **medium** about the
security motivation of the A→B rewrite: the exact old bug is not recoverable
from the stripped, substantially rewritten functions alone.

## 2. Old implementation: the visible path is already bounded

The A446 `processFrameDone` body at `0xfffffff0083a48b0`:

- masks the record selector with `w1 & 0xf` before forming
  `client+0x140+index*0xe58`;
- derives the local transfer offset with `ubfiz w8,w21,#3,#3`, limiting it to
  eight-byte slots 0–7;
- checks `offset+8` against the internal 0x40-byte span; and
- checks the pointer arithmetic for wrap before the two fixed-size stores.

The optional source-buffer branch is guarded by `cbz x23`; `x23` is the fifth
argument. In the app-facing `createAndSubmitDecodeCMD` call sites at
`0xfffffff0083a8268` and `0xfffffff0083a85c8`, the caller explicitly sets
`x5 = 0` immediately before calling `processFrameDone`. Thus the selector-2
submission path does not supply the old helper with a caller-chosen source
pointer.

This does not prove that the two internal callers (`dropDecodeCommand` and
`avdOutbox0ISR`) can never pass a non-null fifth argument, but those are
hardware/teardown paths, not the sandbox-openable selector path.

## 3. New implementation: a bounded internal ring consumer

The B119 body at `0xfffffff0083ccf50` adds a separate block before the old
copy/record handling:

1. computes a slot modulo nine from `w21` and addresses
   `client+0x3a0+slot*8`;
2. loads the internal buffer pointer and clears the slot;
3. rejects `offset+length` wrap with `adds`/`b.hs`;
4. compares the end against `[buffer+0x2c]`;
5. caps the consumer length at `0x40`; and
6. calls the internal consumer with `[buffer+8]+offset`.

The corresponding B119 `createAndSubmitDecodeCMD` callers at
`0xfffffff0083a2838`, `0xfffffff0083d090c`, and `0xfffffff0083d0c6c` also set
`x5 = 0`. The ring pointer is populated separately from an internal helper
result at `0xfffffff0083d0a64`; it is not copied from the external structure.

The B119 arithmetic therefore shows a real range-validation boundary for an
internal buffer, but not an attacker-controlled kernel destination or value.
The diff is compatible with a bug fix, a new completion path, or both; it does
not by itself establish an A446 OOB read/write.

## 4. Reachability and privilege boundary

The A446 method table still declares selector 2 as a 2,888-byte structured
input and 4-byte output method, but direct `AppleAVD` service opening on the
measured SE 3 returns `kIOReturnNotPrivileged`. VideoToolbox hardware decoding
is reachable through an out-of-process decoder, but the existing bounded
decoder evidence does not show that its fields reach this private user-client
selector or the new ring state.

Therefore the selector is a privileged IOKit entry point in the kernel image,
not a currently demonstrated uid-501 door. No MiPhone probe was justified by
this recheck: there is no new safe oracle that would distinguish the internal
ring path from ordinary decoder handling.

## 5. KRW assessment

| Question | Result |
|---|---|
| A446 OOB read/write proven? | No |
| B119 adds bounds on an internal buffer? | Yes |
| User-controlled kernel destination? | No evidence |
| User-controlled disclosure source/length? | No evidence |
| Sandbox reachability of selector 2? | No; direct open is not privileged |
| Kernel read/write primitive? | None |

The AppleAVD item should remain a memory-safety review note, not a KRW lead.
The overall frontier remains `target proof: CLOSED`, `kread backend: NONE`,
and `kwrite backend: NONE`.

## 6. Next inspection targets

Only if new firmware or symbols become available, inspect:

1. the two internal callers of `processFrameDone` and the provenance of their
   fifth argument;
2. the producer/consumer pair that fills and drains `client+0x3a0`;
3. the VideoToolbox-to-videocodecd command translation, looking for a proof
   that a public field controls the ring slot, offset, or length; and
4. the AppleAVD entitlement/open gate on the exact SE 3 build.

Do not treat decoder success, `KERN_SUCCESS`, or a surviving malformed-input
run as evidence of kernel memory access.
