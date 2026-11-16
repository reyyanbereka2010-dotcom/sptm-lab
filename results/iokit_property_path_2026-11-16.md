# IOKit property-deserialization path — bounded classification (2026-11-16)

Host-only static analysis. No device run; no primitive claim. Standing gate
unchanged: `target proof: CLOSED`, kread `NONE`, kwrite `NONE`, uid 501.

**Verdict up front.** The IOKit property path (`io_connect_set_properties`) is a
genuinely distinct, app-reachable input class — it feeds a **kernel-deserialized
CF object** to a per-client handler, unlike the method/trap ABIs whose taint
source is the raw `IOExternalMethodArguments`/scalar arguments. Sweeping the
openable `setProperties` overrides for the statically-visible **user-data-as-
address / unbounded-index** shapes finds **none**: every dynamic index is
bounded (clamp / constant select / fixed loop). This is a **bounded negative
with an explicit limitation** (§4), not a proof over the whole deserialized
surface.

## 1. Entry point

`_Xio_connect_set_properties` (`0xfffffff00a375b14`) is the MIG server routine
on the `IOConnect` port. It validates the message (msgh id `0x40`, descriptor
count/type), converts the port to the client object (`bl 0xa36f044` →
`0xa375b80`), then:

- `bl 0xfffffff00a9cb8e4` — a wrapper around the property buffer. Inside it a
  virtual call is made on the client object (`ldr x16,[x0]; … ldr x8,[x16,#0x38]!;
  blraa x8,x16`) and the buffer length is capped: `cmp w20,#0x400,lsl#12`
  (**4 MiB** ceiling, `0xfffffff00a9cb964`).
- a PAC virtual call at the object's vtable before returning
  (`ldr x16,[x19]; … ldr x8,[x16,#0x28]!; blraa x8,x16`, `0xfffffff00a375bf0`).

So a user-supplied CF container is deserialized in-kernel and handed to an
overridable virtual method on the client.

## 2. The openable `setProperties` overrides

13 `setPropert*` symbols fall inside the 21 `OPENABLE_KEXTS` (mapped by VA, not
by name — the mangled names carry no bundle id because the kexts are linked into
the kernel image). Scanning each body for **register-indexed** memory accesses
(the `L_OFF` "object base + user index" shape) yields:

| override (openable kext) | dynamic-indexed access? | bound |
|---|---|---|
| `AppleSPUInterface::_setPropertiesGated` `0x92684bc` | yes — `ldr/str w10,[x9,w8,uxtw#2]` | `cmp w8,#0x13; csel w8,w8,w9,lo` → **clamped ≤0x13** |
| `AppleUserHIDDevice::setProperties` `0x99f4498` | yes — `ldr/str w10,[x8,x9]`, `str x0,[x8,x22]` | `x9`/`x22` are `csel` between **constants** (0x30/0x48, 0x40/0x58) keyed on `w21==1` |
| `AppleEmbeddedNVMeController::setProperties` `0x9ae7454` | yes — `ldr/str x0,[x20,x19,lsl#3]` | **fixed** 32-iteration loop (`w22=0x20; sub; b.ne`) |
| the other 10 sites | no | — |

**No override uses a deserialized value as a kernel address**, and every
register-indexed access is range-bounded before use (clamp / constant / fixed
count). This matches the T-INPUT-BASE `idxbase` conclusion.

## 3. Why this is not the same as the copy-from-user family

The closed copy-from-user family (G5/G13/G14/G15/G16) traces raw user bytes into
copies; the property path instead builds an **OSObject graph** from user bytes
and passes typed objects to handlers. The dangerous shape here is a handler that
extracts a scalar and treats it as a pointer/length — a per-override bug, not a
systemic copy bug. The 3 indexed sites above are the only statically visible
variants, and all are bounded.

## 4. Limitation (explicit)

1. **Symbol table is stale here.** The vtables and the `0xa8b7…/0xa9c40xx`
   range carry misaligned C++ names, so the *identity* of the exact virtual slot
   that receives the deserialized object could not be confirmed as
   `setProperties`. (The `+0x28` slot is a forward-thunk/`ret` at the base; the
   `+0x38` base returns a global accessor — neither is a dict-walking setter. The
   MIG's client-object slot mapping is therefore **not pinned**.)
2. **Taint through the deserializer is opaque.** There is no `OSUnserialize`/
   `OSSerialize` symbol in the map and no data-flow model for the object graph,
   so a value-as-address bug *inside* one specific handler is not excluded by
   this census — only the statically visible indexed/address shapes are.

Because of (1)+(2) this class is recorded **CLOSED negative-with-caveat**
(same discipline as the copy-from-user family), with the decisive test below.

## 5. Decisive test (device-gated — no command path yet)

Fuzz `io_connect_set_properties` on an openable client with malformed/deeply-
nested/adversarial CF payloads; a non-`kIOReturn` crash/panic or a leak-shaped
output byte count flips this OPEN. **No command path exists in HEAD** for this:
the harness token dispatch lives in `JBApp/SSHServer.swift`, which is a dirty
WIP file that must not be edited. So this test is recorded as a device-phase
**gap**, not runnable yet. (The existing campaign row 13 `ksysfuzz` covers
syscalls/mach-traps/ioctls, not MIG routines.)

## 6. Reproduce

Disassemble at exact file offsets (`fileoff = VA − 0xfffffff007004000`):
`0xa375b14` (MIG), `0xa9cb8e4` (buffer wrapper), `0xa92684bc` / `0xa99f4498` /
`0xa9ae7454` (the three indexed overrides). Kext membership by VA via
`lab/kc/openable_audit.py::OPENABLE_KEXTS` + `kext_callers.kext_regions`.
