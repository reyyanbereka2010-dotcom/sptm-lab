# Brotli / CoreGraphics / IOSurface triage — 24A446 to 24B156

## Scope

This is a focused static review of three leads on the iPhone14,6/A15 lab
target. It distinguishes a userspace parser fix from a kernel-reachable path
and does not treat a successful IOKit return code as arbitrary kernel access.

## Verdict matrix

| Lead | Boundary | Verdict | Confidence |
|---|---|---|---|
| Brotli CVE-2026-111497 | libcompression/WebCore/userspace decoder | 24B156 contains the upstream-shaped fix: all three block-switch routines change, `BLOCK_SWITCH` is added, and JetEngine gains `_ERROR_FORMAT_BLOCK_SWITCH`. 24A446/24B119 retain the pre-fix behavior. | High for patch classification; Medium for exact app reachability |
| CoreGraphics Type-5 shading | CoreGraphics/userspace | Security-fix cluster. The 24A446 renderer accepted a Type-5 range/color-space dimension mismatch; 24B156 adds explicit rejection. | High |
| IOSurface selector `0x11` | IOSurface kernel user client | Genuine sandbox-reachable async object-list insertion path. 24B156 adds a teardown-state guard, consistent with UAF/lifecycle hardening. No arbitrary kernel read/write sink found. | High for path/fix; low for KRW |

## Brotli

The CVE is an out-of-bounds write caused by an invalid block switch being
reported as a temporary need for more input. The upstream fix changes the
decoder error propagation so the malformed stream terminates instead of
continuing into the internal buffer.

The 24B119→24B156 `libcompression.dylib` delta is the strongest evidence in
this set. It changes `_DecodeLiteralBlockSwitch`, `_DecodeCommandBlockSwitch`,
and `_DecodeDistanceBlockSwitch`, plus their safe variants, and adds the
`BLOCK_SWITCH` diagnostic. JetEngine changes the same three decoder callers
and adds `_ERROR_FORMAT_BLOCK_SWITCH`. This matches Google Brotli commit
`0ed4268`: an invalid block switch changes from an ambiguous boolean failure
to a distinct format error, and the processing loop propagates that error
instead of treating it as a need for more input.

The A446→B156 WebCore diff adds the JavaScript
`CompressionStream`/`DecompressionStream` builtins and accepts the format
string `"brotli"`. The same builtins are already present in the 24B119→24B156
comparison (no WebCore delta there), so that API was already present in B119.
The exact caller graph
from sandboxed WebKit/network input still needs binary-level confirmation, but
the decoder patch itself is now high-confidence. This is a userspace OOB-write
fix, not a kernel lead.

Apple’s iOS 27.2.1 security bulletin independently names Brotli and
CVE-2026-111497, describing malicious-input memory corruption and an OOB-write
fix. That matches the 24B119→24B156 binary delta.

## CoreGraphics Type-5 shading

The local CoreGraphics delta adds:

- `CG-SEC-187882049`: reject a Type-5 shading function when range dimension
  does not match the color space.
- `CG-SEC-187882136`: contain used-CMap codespace dimension mismatch and fall
  back to identity.

The independent Type-5 reproduction is a userspace CoreGraphics crash on the
24A446 family. It is relevant to sandboxed PDF/rendering input, but it does
not cross into the XNU kernel and cannot directly yield kernel R/W.

## IOSurface selector `0x11`

The 24A446 table identifies selector decimal 17 (`0x11`) as an async,
24-byte input path. Its handler is:

```text
0xfffffff009c5f9c4 -> 0xfffffff009c5c1c0
```

The handler requires a non-null async reference, extracts the caller's
24-byte structure, and enters the helper. The helper takes the context lock,
checks the existing list, allocates a new notification node, initializes the
node from the supplied fields, and links it into the context list. The stores
are to a newly allocated kernel node and list metadata; the supplied values do
not become an arbitrary kernel destination.

In 24B156 the corresponding handler is `0xfffffff009c9bbac` and the helper is
`0xfffffff009c98390`. The helper adds an early check of byte `x21+0xf1` while
holding the context lock and returns an error when the teardown/not-ready bit
is set. The removal/teardown helper (`0xfffffff009c98614`) sets that bit before
the sweep. This pairs the registration gate with teardown state and is a
strong UAF/lifecycle-hardening signal.

## Device evidence

Existing MiPhone runs reached selector 17 at high volume, including 4,994,982
async calls in a 15-second run and 9,411,819 calls in a 60-second run, without
a kernel panic and while remaining uid 501. The current replay could not be
started because the SSH endpoint was refused while the phone was on cellular
5G; CoreDevice still reported MiPhone connected and the SPBY process running.
That is an environment limitation, not a new selector result.

## Next inspection targets

1. Resolve the WebCore/network callers into `libcompression` and confirm which
   sandbox-controlled inputs reach its Brotli decoder on 24A446.
2. Resolve the IOSurface initializer/free helpers called by the selector-17
   insertion and teardown paths, then verify all references to the `+0xf1`
   lifecycle byte.
3. Re-run the bounded selector-17 replay after MiPhone is back on the same
   Wi-Fi network. Record only reachability, crash/panic, and uid state.

## Bottom line

Of the three leads, Brotli and CoreGraphics are high-confidence userspace
security-fix clusters. IOSurface selector `0x11` is the only one that is both
kernel-reachable and worth further lifecycle review. It is not a kread/kwrite
primitive in the reviewed code.
