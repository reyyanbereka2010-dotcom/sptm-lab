<!--
[INPUT]: depends on the same-model `23E254` and `23F77` kernelcaches, the
         selector map decoded in `m2scaler_selector10_bound_recheck.md`, and one
         live non-destructive `scalerleak sweep` + `scalermode 0` device run.
[OUTPUT]: records a downstream consumer of the selector-10 field at `+0x158`
          that uses it as a **trip count** for an indexed access, re-opening the
          earlier "not used as an index" close. Linkage to the selector-10
          receiver is unproven.
[POS]: corrects the scope of `m2scaler_selector10_bound_recheck.md`, which
       reviewed only the handler and not its consumers. Host-only conclusion plus
       one non-destructive device receipt; no destructive trigger fired.
-->

# M2Scaler selector 10 — downstream trip-count re-open (2026-12-03)

## Result

The earlier close (`m2scaler_selector10_bound_recheck.md`) inspected only the
selector-10 **handler** `0xfffffff008db04f8` and concluded the field written at
`receiver+0x158` "is not used as a kernel address, array index, or copy length."
That conclusion was drawn from the handler alone.

A **downstream consumer in the same kext** uses a `[obj + 0x158]` word as the
trip count of an indexed loop. On both builds the loop is byte-identical; the
only change between `23E254` and `23F77` is the upstream `cmp w8,#4; b.lo` guard
in the selector-10 handler. So if the consumer's object is the selector-10
receiver, the word the 26.5 fix clamps *is* a loop count — i.e. a length/index —
and the prior close does not hold.

This is a candidate for an app-reachable **kernel heap over-read driven by a
logic (missing bounds) bug**. It is **not yet a proven primitive**: the identity
of the consumer's object is not established.

## Evidence

### The consumer loop (identical on `23E254` and `23F77`)

Function containing the loop: `23E254` `0xfffffff008df6a38`, `23F77`
`0xfffffff008dfaf38` (both start with `pacibsp`; `0x8dfaf38` in 23F77). The
indexed block, marked `---`, is the only `mov wN,#0x2fa` + `lsl #2` site in each
of the seven `AppleM2ScalerCSCDriver` instances.

```text
ldr  w8,  [x22, #0x158]      ; trip count  (x22 = [x20, #0x18])
cbz  w8,  skip
mov  w21, #0x3014            ; register destination (grows by 4)
mov  w23, #0x2fa             ; base index (grows by 1)
loop:                        ; ---
  add  x8, x19, x23, lsl #2  ;   x19 = arg1 (per-submit config block)
  ldr  w8, [x8]              ;   indexed kernel read
  ubfx w6, w8, #4, #0xc      ;   take bits [15:4]
  bl   <setter>              ;   setter(w1=x19, w5=w21, x6=bits)
  ldr  w8, [x22, #0x158]     ;   reload trip count
  add  w21, w21, #4
  sub  x9, x23, #0x2f9       ;   iteration count (starts 1)
  add  x23, x23, #1
  cmp  x9, x8
  b.lo loop                  ; --- loop while iteration < [x22,#0x158]
```

The setter `0xfffffff008d858e0` reads a device field `[dev + 0xc]` and tail-calls
a hardware-write method with `w3 = (w5 - 0x3000) + [dev + 0xc]`. So each
iteration:
- **reads** `[x19 + (0x2fa + i)*4]` — a kernel heap address, contiguous from
  `x19 + 0xbe8`, length `4 * [x22,#0x158]`; and
- **writes** an MMIO register at a growing offset (`0x3014 + 4*i`).

The kernel-memory access is therefore the **read**; the writes go to the device's
MMIO window, not to kernel heap. Net primitive shape: **kernel heap over-read of
app-influenced length**, value forwarded into scaler registers.

### The 26.5 guard

The selector-10 handler on `23F77` adds, before the store to `[x0,#0x158]`:

```text
ldr  w8, [x1]
cmp  w8, #4
b.lo <accept>                 ; accept 0..3
<reject 0xe00002c2 + log "schedulingPriority (%u) out of range [0, %u)">
```

`23E254` stores `input[0]` to `[x0,#0x158]` with no upper bound. A `[0,4)` clamp
on a *state field* would be surprising unless a consumer sizes something by it;
the loop above is a consumer that does.

### Device receipts (non-destructive)

Channel: `python3 lab/spby_remote.py --host 127.0.0.1 run "<cmd>"`, uid 501.

`scalerleak sweep` — selector-10 accepts an out-of-range mode on `23E254`:

```text
mode 0    sel10=0x00000000 sel11=0x00000000 sum=ffdd92bfcc848d82 head=16000000010000000101010101010101
mode 4    sel10=0x00000000 sel11=0x00000000 sum=ffdd92bfcc848d82 head=16000000010000000101010101010101
mode 256  sel10=0x00000000 sel11=0x00000000 sum=ffdd92bfcc848d82 head=16000000010000000101010101010101
```

- `sel10=0` for mode `0x100`: the missing clamp is confirmed on the device.
- `sel11` image is **unchanged** across modes: the selector-11 leak source
  (`[provider->slot[i] + 0xb0]`) is *not* indexed by the selector-10 field. This
  neither confirms nor refutes the loop linkage; it only rules out the
  selector-11 source as the consumer.

`scalermode 0` — the submit harness runs clean (in-range mode):

```text
sel10 kr=0x00000000 / sel1 kr=0x00000000
poll src-bytes=16384 canary=0 / final src-bytes=16384 canary=0/16384
```

## Not established

- The consumer loop's `x22` is `[x20, #0x18]`, **not** the handler receiver.
  Whether `[receiver, #0x18]` is the object the handler wrote, or a different
  object that happens to share field offset `0x158`, is **unproven**. Both the
  selector-10 handler and the loop consumer are reached only through PAC-signed
  virtual dispatch; no static dispatch pointer or `bl` resolves them, so object
  identity could not be fixed from the image.
- The loop's trigger. It is a register-programming routine reached from the
  scaler submit path, not from selector 10 directly (mode set then submit).
- Whether the over-read is *exfiltrated*. The values are forwarded into scaler
  registers; whether a caller can read those registers back is not shown.

## Disposition

| Question | Result |
| --- | --- |
| Field written by selector 10 on `23E254` | **Unvalidated** (device: mode `0x100` accepted) |
| A consumer treats a `+0x158` word as a loop count | **Observed** (static, both builds) |
| Consumer object == selector-10 receiver | **Not established** |
| Kernel heap over-read (length = field) | **Plausible if linked**; not proven |
| Selector-11 read source indexed by mode | **No** (device: image unchanged) |
| Address-selectable `kread`/`kwrite` | **Not demonstrated** |

Destructive trigger **held**: the only hard oracle for a large count is a
kernel panic (=> reboot), which the campaign forbids without operator go.

## Next actions

1. Resolve `x22` in `0xfffffff008dfaf38`: trace the caller that supplies `x20`
   and confirm whether `[x20, #0x18]` is the selector-10 receiver. If yes, the
   field is a loop count and lead 9/11 re-opens.
2. If linked, run the confirming test (held): `scalermode <large>` after setting
   an out-of-range mode, watching for a scaler-path panic. Bound first with a
   small out-of-range mode to see whether the loop even engages.
