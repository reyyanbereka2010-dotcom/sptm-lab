<!--
[INPUT]: depends on the selector-10 handler decode and the downstream trip-count
         hypothesis in `m2scaler_selector10_tripcount_reopen.md`, and on the
         live `scalermode` harness in `JBApp/SSHServer.swift`.
[OUTPUT]: records an on-device falsification of the trip-count reopen: the
          unvalidated `schedulingPriority` does not drive a faulting indexed
          access on the sel-1 submit path, at any value, even with the hardware
          scaler engaged.
[POS]: device receipt that closes the trip-count reopen as an app-reachable OOB
       via the surface-copy path; leaves only a non-submit consumer unresolved.
-->

# M2Scaler selector 10 — on-device falsification of the trip-count reopen (2026-12-03)

## Result

The `schedulingPriority` field that selector 10 stores unvalidated to
`receiver+0x158` on `23E254` is **not** an app-reachable out-of-bounds index or
trip count on the selector-1 surface-copy path. Driving selector 10 with values
from `4` (one past the 26.5 `[0,4)` clamp) up to `0x7fffffff`, followed by a
real selector-1 submit, never faults: the driver accepts the store
(`sel10 kr=0`), the submit succeeds (`sel1 kr=0`), and the copy completes.

This falsifies the practical claim of `m2scaler_selector10_tripcount_reopen.md`
for this path. The reopen's static observation stands (a consumer reads a
`[obj+0x158]` word as a loop trip count), but the consumer object is **not** the
selector-10 receiver reached by an app submit, and the 26.5 clamp does not guard
this path.

## Device receipts (uid 501, `lab/spby_remote.py --host 127.0.0.1`)

All runs use `scalermode <mode> [fmt=.. sw=.. sh=.. dw=.. dh=..]`; a run is
`sel10(mode)` then `sel1` async submit then a poll of the destination surface.

```text
# 1:1 64x64 BGRA blit, out-of-range priority
scalermode 4               -> sel10 kr=0x0 sel1 kr=0x0 final src-bytes=16384/16384  (copy complete)
scalermode 0x100           -> sel10 kr=0x0 sel1 kr=0x0 final src-bytes=16384/16384  (copy complete)
scalermode 0x7fffffff      -> sel10 kr=0x0 sel1 kr=0x0 final src-bytes=16384/16384  (copy complete)

# real resampling (hardware scaler engaged)
scalermode 0x100 fmt=0x42475241 sw=64 sh=64 dw=32 dh=32 -> final src-bytes=4096/16384   (packed downscale)
scalermode 0x100 fmt=0x34323066 sw=64 sh=64 dw=32 dh=32 -> final src-bytes=1024/16384   (planar 420f downscale)

# after every run: id -> uid=501(mobile), no panic, no respawn
```

- A trip count of `0x7fffffff` would read ~`8 GiB` past `x19` and fault on the
  first page crossing. It did not. A bounded array index would fault once it left
  the client allocation. It did not.
- The 4096-byte (packed) and 1024-byte (planar) fills confirm the scaler
  pipeline ran; the out-of-range priority did not change the fill.

## Why the field is not an index here

The selector-1 op builder `0xfffffff008de2824` reads the field and copies it
into the new op object, not into an index:

```text
0xfffffff008de28dc  ldr   w8, [x22, #0x158]   ; x22 = receiver (client)
0xfffffff008de28e0  str   w8, [x19, #0xc94]   ; x19 = new op object; field -> op+0xc94
...
0xfffffff008de2b44  ldrsw x8, [x19, #0xc8c]
0xfffffff008de2b48  ldr   w9, [x19, #0xc94]
0xfffffff008de2b4c  orr   x3, x8, x9, lsl #32 ; packed with +0xc8c for a trace/emit call
0xfffffff008de2b5c  bl    0xfffffff008d7f580
```

So on this path the word becomes part of a packed argument to a trace/emit call
`0x8d7f580`, not a load index or copy length. The 26.5 `[0,4)` clamp therefore
guards some other consumer (a property or a different submit type) that the
app surface-copy path does not reach.

## Disposition

| Question | Result |
| --- | --- |
| Selector-10 store app-reachable | **Yes** (`scalermode`, `kr=0`) |
| Field used as an index/length on sel-1 submit | **No** (device-falsified) |
| OOB fault at `0x7fffffff` | **No** |
| App-reachable kernel R/W via this path | **Not demonstrated** |

```text
kread backend: NONE
kwrite backend: NONE
M2Scaler sel-10 trip-count reopen: CLOSED for the submit path
```
