/**
 * [INPUT]: A446 IOSurface read-twice disassembly, the A446 reachable-window
 *           census, the device selector matrix, and the pinned A446/B156
 *           kernelcaches.
 * [OUTPUT]: records the static IOSurface validate-then-re-read window and
 *           its measured reachability boundary.
 * [POS]: host-only COW/OOL triage receipt. It separates a real parser
 *        safety window from a demonstrated kernel read/write primitive.
 */

# IOSurface read-twice reachability recheck — 2026-11-28

## Core implementation

This receipt combines two existing evidence sets:

- `results/sub_read_twice_2026-11-29.md` identifies a static
  validate-then-re-read window in the A446 IOSurface mapped-blob handlers.
- `results/sub_reachable_window_2026-11-29.md` checks whether the same
  parser family is reachable from the measured app-openable services.

The review is host-only. It does not add a device call, an input corpus, a
race harness, or an exploit payload.

## Static window

The A446 selector-10 worker checks a terminator byte near the end of the
mapped string and then passes the same mapped region to an OSString copy
routine. The copy routine scans the string and copies it in separate passes.
Selectors 0 and 9 contain analogous binary/text parser paths. The reviewed
checks use a content-derived scan boundary after the initial check, so the
static contract does not prove that the later scan stays within the original
descriptor length if the mapping changes between the two reads.

This is a **static over-read / lifetime-contract lead**. The receipt does not
prove that the app can keep a live mapping during both reads, does not prove
that a kernel page fault skips the protective copy, and does not prove a
stable disclosure or write destination.

## Reachability adjudication

The measured device path rejects the IOSurfaceRoot calls before the relevant
handlers. The cited device sweep recorded the same dispatch refusal for the
tested selector shapes, with zero handler entries. The earlier selector-9
interpretation that a `0xe00002c2` result proved parser execution was
refuted by the dispatcher’s structure-output-size gate.

The reachable AppleKeyStore selector-112 path is different. Its OOL input is
mapped and then copied into fresh kernel-owned OSData before the downstream
parser receives bytes. The reachable-window census found no live-page
validate-then-re-read path in that service. The other measured reachable
services use fixed in-band input sizes for the reviewed selectors.

## Verdict

| Question | Result |
|---|---|
| Is there a static validate-then-re-read over-read window in the A446 IOSurface parser family? | **Yes, static lead.** |
| Did the current MiPhone run reach those IOSurface handlers? | **No.** The tested calls stopped at dispatch. |
| Does reachable AppleKeyStore selector 112 preserve the live OOL mapping through parsing? | **No.** The input is snapshot-copied first. |
| Is a kernel address read, kernel address write, or arbitrary R/W primitive demonstrated? | **No.** |

Classification: **OPEN-UNREACHABLE STATIC OVER-READ LEAD**. Keep the broader
CVE-2026-112576 COW state-transition question separate. Do not promote this
receipt to a device positive, a disclosure, `kread`, or `kwrite`.

No device operation was performed. MiPhone remained connected and untouched.

## Taste self-check

- The static window is not presented as a working race.
- The pre-handler dispatch refusal is not presented as parser execution.
- The AppleKeyStore snapshot path is kept separate from the IOSurface path.
- No arbitrary kernel read or write claim is made.

## Suggestions for improvement

Keep this lead open only until the IOSurface service reachability boundary or
the live-mapping contract changes. Any future receipt must prove handler
entry and content-sensitive behavior before it can change the verdict.
