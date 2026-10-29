# IODARTFamily user-client audit — no userspace map/unmap (24A446)

**Status:** BYPASS_DESIGN §10 step 4 (d), phases 1–4 complete [O]. All claims
below derive from `lab/kc/kernel-24A446.decompressed` (kernelcache bytes
only, no device execution of these paths) via
`lab/dart_mapper_client_surface.py`, `lab/dart_mapper_client_names.py`,
`lab/dart_mapper_client_disasm.py` and `lab/dart_mapper_client_stubs.py`.

## Headline result

**§3.1's open question is closed.** IODARTFamily's two user clients expose
an **introspection-only** selector surface: neither offers a userspace
map/unmap. The hypothetical "trivial §4A" (direct DART mapping client under
developer-mode entitlements) does **not exist**. The §4C fire path therefore
must ride a real DMA driver stack (dart-usb primary; dart-avd / dart-ane
secondary) — exactly §3.1's original plan.

## IODARTMapperClient::externalMethod (9 selectors)

externalMethod @ `0xfffffff009906e58` (vtable slot [168], 189 slots):

| sel | identified behavior [O] |
|---|---|
| 0x0a | dump 0xa0 B of allocator state (reads this+0x110/0x120/0x140/0x16c/0x1e0/0x210/0x218/0x638; umulh-based rate calc → *stats snapshot*; on REQUIRE failure logs `(%s) %s:%u: REQUIRE failed` / `/IODARTMapper.cpp` with `0x111a`) |
| 0x0b | **GetAllocations** — input bounds-checked against the mapper range (page-aligned start/end checks at `0x9906fb4..0x9906fe8`); error string `(%s) %s::%s: GetAllocations: no structure or descriptor` |
| 0x0c | lookup **by string key** (x1) against two objects (`this+0xf0`, `this+0xf8`) via vtable call at +0xc0; 0x14-B checked input, 2 output fields |
| 0x0d | copies a `0x378`-B snapshot at `this+0x6f8` into the output |
| 0x0e | iterates/aggregates over two 0x100-entry tables at `this+0x228` / `this+0x428` (16-B stride) |
| 0x0f | paginates N × 0x48-B records from `this+0x680` array (count at this+0x678), index-bounded |
| 0x10 | **retrieveVMLimits** — string constant `'retrieveVMLimits'` @ `0xfffffff00781d406`; virtual call via `this->[0xd8]` vtable +0x3a8; 0x10-B in/2×u64 out |
| 0x6f | pass-through virtual call (vtable +0x3a8) on `this+0xe8`, all-zero args — second *retrieve*-style op |
| 0xde | 0x4-B in / 0x48-B out; passes (0, 0, …) through `this->[0xd8]` vtable +0xb0/+0xd0 slot pair |

Two selectors are named by their own strings: **GetAllocations** (0x0b) and
**retrieveVMLimits** (0x10). Everything else is shape-inferred from
disassembly (field walks, bounded copies, table loops); no naming claim is
made beyond what the bytes show.

## IODARTClient::externalMethod (1 selector)

@ `0xfffffff0098f8b80` (vtable slot [168]): exactly one selector, **0x136**
(310) — `structureOutputSize == 0xa8` — which dumps 4 × 4 u64 fields from
the per-instance object at `this->[0xd8]` (+0x8c0/0x900/0x920/0x940) plus a
u32 at +0x99c. Any other selector returns `0xe00002c2 | 5`
(`kIOReturnUnsupported` + subcode). **No map/unmap, no SID control.**

## Common entry gate (unresolved name)

Both externalMethods and the IODARTClient vtable slots [7]/[171] begin with

```
mov x0, #0
bl  #0xfffffff009909158   ; auth-stub -> slot 0xfffffff007fe4590
                          ;  -> 0xfffffff00aa367a0 (IOKit core, unnamed)
cbz w0, <error -0x1fffffff>
```

— a single shared bool gate on every userspace entry point. The callee is
in IOKit core and carries no kernelcache symbol (nearest below:
`IORootParent::IORootParent+0x11110`). Its exact predicate (entitlement?
process check? global config?) is the one open item of this audit; until
it is named, treat client reachability from an arbitrary app as unproven.

## Tooling (new)

- `lab/dart_mapper_client_names.py` — resolves referenced __cstring
  constants and call targets for every selector handler.
- `lab/dart_mapper_client_disasm.py` — annotated per-handler disassembly.
- `lab/dart_mapper_client_stubs.py` — resolves IODARTFamily arm64e
  auth-stub call sites to their IOKit-core targets (disassembles each stub
  body; note: capstone adrp imms are sign-extended at this address range).

## Consequence for the campaign (§4C fire path)

1. **4A mapping acquisition must come from a real driver stack.** Primary
   remains dart-usb (0x04) via IOUSBHostFamily; secondary dart-avd (0x0d) /
   dart-ane (0x0f) via their user clients (VideoToolbox / ANE stacks).
2. IODARTMapperClient's GetAllocations/retrieveVMLimits are still useful
   as a *supporting* observation channel (allocator geometry, allocation
   state) — candidates for the address-disclosure primitive, but they do
   not control mappings.
3. The USB-side entitlement audit (IOUSBHostFamily user-client surface,
   24A446) is now the critical-path item for a real §4C fire path.
