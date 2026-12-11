# AppleM2ScalerCSCDriver — CVE-2026-43655 status and kernel-read receipt

Device: iPhone 16e (`iPhone17,5`, `t8140`), iOS `26.4.1` / `23E254`.
Vulnerable kernelcache SHA-256 `d9af6bcbbd3e00675f36899b7d92ebf87561bc32ebb38c1522279caa99a730a8`.
No flash, no restore; the device stayed on `23E254` for every receipt below.

## 1. Verified kernel read (bounded)

Selector 11 of `AppleM2ScalerCSCDriver` returns kernel memory to a sandboxed app
with no entitlement.

```
scalerleak — AppleM2ScalerCSCDriver sel 11 structOut=0x288 (kernel object read)
  open type 0
  ctrl 0x298 -> 0xe00002c2 (expect 0xe00002c2)
  sel11 pass1 kr=0x00000000 bytes=648
    0000  16 00 00 00 01 00 00 00 01 01 01 01 01 01 01 01
    0010  01 01 01 00 01 01 01 01 01 01 01 01 01 01 01 01
    0020  01 01 01 01 40 00 00 00 04 00 00 00 20 00 00 00
    0030  00 00 01 00 00 00 01 00 00 80 00 00 00 80 00 00
```

Source chain, from `0xfffffff008db0560`:

```
ldr x0, [x0, #0xf8]      ; provider = client->provider
mov w1, #8
bl  0xfffffff008ddd3e0   ; slot lookup
mov x1, x0
ldr x2, [x19]            ; 0x288
bl  memcpy
```

`0xfffffff008ddd3e0(provider, 8)` rejects index 8 (`cmp w1, #8; b.hs`) and falls
to `rbit/clz` on the bitmap at `provider+0x180`, i.e. it returns the **first
populated slot**, then dereferences `slot+0xb0`. So the read target is fixed by
provider state, not by any caller argument.

Observed properties:

- `kr = 0`, 648 bytes, reproducible across runs and processes.
- Byte-identical across mode 0/1/2/3/4/5/6/7/256 (`scalerleak sweep`).
- No `0xffff`-prefixed qwords: the object is a static capability/config
  descriptor, not pointer-bearing.
- Not an arbitrary read: neither the slot index nor the offset is controllable.

This is a real kernel memory disclosure from the app sandbox. It is not yet an
arbitrary read primitive.

## 2. CVE-2026-43655: confirmed, triggerable, consumer unreachable

Fix in `23F77` at `0xfffffff008db4824`: `cmp w8, #4` / `b.lo` before the store to
`[client+0x158]`. Live receipt on `23E254`: selector 10 accepts any u32 mode with
`kr=0`; `23F77` returns `0xe00002c2` for mode >= 4.

Default mode is **2**, set by the client ctor at `0xfffffff008daec8c`.

The mode-indexed read is in the plane helper `0xfffffff008d9b65c`:

```
add  x8, x0, #0x40
ubfiz x9, x1, #3, #0x20
ldr  x8, [x8 + mode*8]
ldr  x9, [x8, #0xe8]
ldr  x8, [x8, #0x18]
```

Its only caller is `0xfffffff008dbcd90` inside the ring builder
`0xfffffff008dbcb18`, which packs the two loaded qwords into a 42-bit address +
20-bit size DMA descriptor and stores it at `[ring slot + 0x50]`.

The array owner is now identified: `[sched+0x138]` is allocated by
`0xfffffff008ddab88`, whose metaclass constructor at `0xfffffff008ddb1ac`
registers name **`RingBuffer`** with size **`0xb8`**. That resolves the earlier
0x48-byte contradiction: `+0x40 + 4*8` is comfortably in bounds, which is why
modes 0–3 are the legitimate range and the fix gates exactly there. The
`RingBuffer` init (`0xfffffff008ddac24`) sets only `+0x10`, `+0x18`, `+0x20`,
`+0x28`, `+0x30`; `+0x40` onward is populated later by the ring setup.

Reachability results, all negative:

| Trigger | Result |
| --- | --- |
| async copy, packed BGRA 64x64 | completes, no fault |
| sync copy | completes, no fault |
| planar `420f`, 64x64 -> 128x128 | completes, no fault |
| modes 0,1,2,3,4,5,6,7,8 | identical behaviour |
| mode 0x20, 0x10000 | identical behaviour, no fault |
| `IOConnectSetNotificationPort` armed, mode 0x10000 | completes, no fault |

A wild mode (`0x10000`) would index `RingBuffer+0x80040`; the init leaves that
region zeroed, so the helper would null-deref at `[x8, #0xe8]` and panic. It does
not, therefore the ring builder is not executed by any selector path available
to the app.

Static corroboration: the ring builder has exactly one branch reference
(`b` veneer at `0xfffffff008dbd0d4`, after a PAC-check `tbz`) and no `adrp`/table
reference into its page. The veneer belongs to the function at
`0xfffffff008dbce10`, which is slot 0 of three hardware-variant vtables
(`0xfffffff007f0f8e8`, `0xfffffff007f10910`, `0xfffffff007f11240`). No selector
dispatches that slot.

## 3. Other selector results (this build)

- sel 7 / sel 9 build `IOMemoryDescriptor::withAddressRange(addr, len, 3, task)`
  with `task = [client+0x128]`, and `client+0x128` is the owning task stored at
  `0xfffffff008daf484` (`mov x23, x1` in the open handler). Kernel addresses are
  rejected by that task's map, so no arbitrary descriptor.
- sel 6 invokes four entries of the metaclass vtable at `0xfffffff007f1b130`
  on the first populated slot's `+0xb0` child. Entry 2 decodes to `getMetaClass`
  (`0xfffffff008ddb19c`, returns `0xfffffff00b3b4b50`); the rest are generic
  IOKit methods. Not a data handler.
- Scheduler insert `0xfffffff008de9840` reads `ldrb [sched+0x118+mode]` and
  `ldrb [sched+0x11c+mode]`, but indexes with the **existing** op's mode and only
  toggles requeue flags. Not a disclosure channel.

## 4. What would make it arbitrary

1. Find the real trigger for the `RingBuffer` commit path. Candidates: a
   perf-counter property, the provider open/close path, or an async completion
   with a mapped ring. Once it runs, mode >= 4 dereferences an uninitialized
   `RingBuffer` field as a plane object.
2. With that path live, groom so `RingBuffer+0x40+mode*8` lands on a controlled
   qword; the DMA descriptor then copies from `[obj+0xe8]` into the destination
   surface, giving a kernel read into an app-owned IOSurface.
3. Alternatively pivot to another of the 18 openable services; this driver's
   selector set is now fully mapped and offers no user-controlled pointer.

## 5. Reproduce

```
iproxy 2224 2224 -u <DEVICE_UDID_16E>
xcrun devicectl device process launch --device <DEVICE_UDID_16E> \
  --terminate-existing com.sptm-lab.SPBYHelper2 -- -startHelper
python3 lab/spby_remote.py --host 127.0.0.1 run "scalerleak"
python3 lab/spby_remote.py --host 127.0.0.1 run "scalermode 0x10000 notify"
```

## 6. Second consumer of the mode word (added 2026-11-30)

The dispatch record at file offset `0xf0a180` decodes to six encoded pointers
(`{u32 tag, u32 rel-to-0xfffffff007004000}`). Its first two entries are
`0xfffffff008db43cc` (action) and `0xfffffff008db45b4` (prepare); both read the
request fields `[req+0xbd0]` and `[req+0xbd4]`.

`0xfffffff008db43cc` is a second consumer of `[client+0x158]`, the word
selector 10 stores, and it uses that word as an iteration count:

```text
0xfffffff008db44d0  ldr  w8, [x19, #0xbd4]
0xfffffff008db44d4  cmp  w8, #2
0xfffffff008db44d8  ldr  w8, [x22, #0x158]      ; mode, unbounded on device
0xfffffff008db44e8  add  x8, x19, x23, lsl #2   ; x23 starts at 0x2fa
0xfffffff008db44ec  ldr  w8, [x8]               ; req + 0xbe8 + 4i
0xfffffff008db44f0  ubfx w4, w8, #4, #0xc
0xfffffff008db4508  bl   0xfffffff008dc5bec    ; (dev, req, 0x2500, 0xf014+4i, value)
0xfffffff008db451c  cmp  x9, x8
0xfffffff008db4520  b.lo 0xfffffff008db44e8
```

With `count = mode`, the kernel reads `count` dwords from `req+0xbe8` upward and
programs bits `[4:16)` of each into scaler register `0xf014 + 4i`. The 26.5 fix
caps `mode` at 4, so this loop is the same defect on the register path.

Verdict: an unbounded out-of-bounds read whose values land in scaler registers.
No output buffer carries them back, so this is not a disclosure channel. A large
count is a deterministic kernel fault (DoS) once the read leaves the mapping.

Live check: planar `420f` 64x64->128x128 with `mode=8` completed
(`final src-bytes=16384 canary=0/16384`), and selector 11 returned byte-identical
data before and after. The plain copy path does not set `[req+0xbd4]==2`.

## 7. Negative census, 2026-11-30

- `IOMobileFrameBuffer` is absent from the `t8140` kernelcache (297 kexts). The
  display path is `AppleMobileDispH17P-DCP` plus `IOMobileGraphicsFamily-DCP`, so
  CVE-2026-64736 has no matching image on this device.
- `IOSurface` 23E254->23F77: one changed function (`0xfffffff009f0cb74`,
  11 instructions, zero compares). No fix.
- `AppleMobileFileIntegrity` 23E254->23F77: eight paired plus two added
  functions. The only semantic delta is one extra `bl` in `0xfffffff008ecd320`
  that calls a new global-init helper (`0xfffffff008ec6974`, allocates `0x20`
  and stores to `[g+0xef8]`). No validation change.
- `apfs` (`+0x67c`) and `hfs` (`+0x5c`) 23E254->23F77 are dominated by
  recompiles and code motion. No single guard delta survived.
- `IOHIDFamily` `0xfffffff009cd25a0` -> `0xfffffff009cd7eb8`: the device uses
  `subs x8,x27,w22,uxtw; ccmp x8,#0x10,#0,hi; b.lo`; 26.5 uses
  `cmp x1,w23,uxtw; b.ls; sub x9,x1,x23; cmp x9,#0x10; b.lo`. The accepted set
  is the same: reject when `total <= offset` and reject when
  `total - offset < 0x10`. The dropped `0xfefffffff0000` bitmask only skips a
  minimum-length entry for masked report types; 26.5 applies it unconditionally,
  so 26.5 is the stricter build. This is a recompile, not a fix. The parser also
  consumes a HID report descriptor, which an app does not supply.

## 8. App-reachable surface on 23E254 (device census, 2026-11-30)

`svcscan` on the connected iPhone 16e reports 1157 nodes, 308 classes and 18
openable services:

```
AGXAcceleratorG17P [1]        AppleM2ScalerCSCDriver [0-7]
AHSTemperatureReporter [2]    AppleM68Buttons [2]
AOPTouchHIDDriver [2]         AppleProxHIDEventDriver [2]
AppleARMPMUPowerSensor [2]    AppleSPUHIDDriver [2]
AppleARMPMUTempSensor [2]     AppleSPUVD6287 [2]
AppleCLCD2 [0-7]              H11ANEIn [1,4]
AppleEmbeddedNVMeTemperatureSensor [2]  H1xANELoadBalancer [1]
AppleJPEGDriver [0-7]         IOHIDEventDriver [2]
AppleKeyStore [0-7]           IOSurfaceRoot [0]
```

Every row except `AGXAcceleratorG17P` and `AppleCLCD2` has a dedicated audit in
`results/`. Those two are the remaining unaudited app-openable surfaces.

Standing verdict is unchanged: `kread backend: NONE`, `kwrite backend: NONE`.
