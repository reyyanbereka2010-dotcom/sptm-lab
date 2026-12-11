/**
 * [INPUT]: flat target `kernelcache.release.iPhone17,5` (build 23E254, iPhone17,5 /
 *          t8140 / arm64e); the two prior JPEG pages
 *          `applejpegdriver_selector_audit_2026-12-03.md` and
 *          `jpeg_oob_read_no_leak_channel_and_agx_pool_closure_2026-12-03.md`;
 *          tooling `lab/kc/jpeg_lib.py` (capstone, `skipdata=True`), `kext_callers.py`.
 * [OUTPUT]: an adversarial end-to-end re-test of the "selector-5/7 OOB read has no
 *           disclosure channel" rejection: the full data flow of the OOB vector
 *           `work+0x3d8` (fill -> bitstream descriptor -> hardware/consumer), the
 *           exact structureOutput write sites and their branch, the fixed source/length
 *           (no address steering), and the absence of a second copy site. Rejection
 *           holds.
 * [POS]: detail page for `leads.md` row 18. Supersedes / hardens §1 of
 *        `jpeg_oob_read_no_leak_channel_and_agx_pool_closure_2026-12-03.md`. Claims no
 *        primitive; every address is a KASLR-slide-relative static VA in `23E254`.
 */

# Wave 1 — AppleJPEGDriver selector-5/7 OOB read: adversarial leak-channel re-test, `23E254`

Target: `kernelcache.release.iPhone17,5`, build `23E254` (iOS 26.4.1), iPhone17,5 /
t8140 / arm64e. Method: host-only capstone disassembly of the full
`com.apple.driver.AppleJPEGDriver` `__text` with `skipdata=True`. `[O]` = observed
in the named build; `[I]` = inferred. No device operation; no trigger sent.

The earlier closure reasoned from the final write instruction only. This pass walks
the whole live path of the OOB bytes — from the `memmove` that fills the vector to
the last consumer — and actively tries to break the negative. It does not.

---

## 1. The three questions

### Q1 — Does any caller-visible sink carry bytes from the OOB vector `work+0x3d8`?

**No `[O]`.** The vector's byte content (not its pointer/count) is written by exactly
one instruction per handler, the OOB `memmove`, and is read back by **no** code that
targets a caller buffer. The complete set of `work+0x3d8` / `+0x3e0` / `+0x3e8`
accesses in the JPEG kext is six sites:

```text
sel5 0x8d3689c  ldr x23,[x21,#0x3d8]   ; dst = vector.begin   (memmove)
sel5 0x8d368a0  ldr x25,[x21,#0x3e8]   ; cap (post-copy assert only)
sel7 0x8d377f0  ldr x23,[x21,#0x3d8]
sel7 0x8d377f4  ldr x28,[x21,#0x3e8]
prep 0x8d55e70  ldr x9, [x19,#0x3d8]   ; {ptr,count} -> work+0xe8 (descriptor)
prep 0x8d55e74  ldr x10,[x19,#0x3e0]   ;   count = (end-begin)>>2
prep 0x8d55e80  stp x9, x10,[x19,#0xe8]
```

plus the generic `std::vector<uint32_t>` resize helper `0x8d36c44` (world `[base]`,
`[base+8]`, `[base+0x10]`). No `memcpy`/`str qN` from the vector to
`structureOutput`, an `IODMACommand`, or an `IOMemoryDescriptor` exists. The pointer
value (not the bytes) is passed on only as the decode bitstream descriptor at
`work+0xe8` (the "prep" site above), whose consumers are the hardware decode submit
and a gated kernel-log metrics dumper (§3).

**`structureOutput` writes — both selectors `[O]`.** Each handler writes the output
pointer `x20` on exactly one branch, the branch that does **not** run the OOB copy.

```text
; selector 5 — startDecoderExt 0x8d3671c  (x19=in, x20=out, x21=work)
0x8d36a94  ldr  x8,[x19,#0x30]
0x8d36a98  cbz  x8, 0x8d36ad8        ; in[0x30]==0  -> the ONLY out-writing branch
0x8d36a9c  cbz  w23, 0x8d36b4c       ; in[0x30]!=0 and rc==0 -> kdebug + return
0x8d36ad8  cbz  x20, 0x8d36ae4
0x8d36adc  ldr  d0,[x21,#0x330]
0x8d36ae0  stur d0,[x20,#0x4c]       ; 8 bytes: a decode result field
```

When `in[0x30]!=0` — the only branch that executes the `memmove` at `0x8d368bc` —
control leaves through `0x8d36a9c`/`0x8d36b1c` without touching `x20`. Selector 7
(`0x8d37670`) is identical with the same guard at `0x8d37a08 cbz x8`: the extra fields
`out+0xc88..0xca8` (`0x8d37a58..0x8d37aac`) sit **inside** the `0x8d37a48 cbz x20`
block, i.e. also on the `in[0x30]==0` branch only.

**The 8-byte result is not a vector derivative `[O]`.** `work+0x330` has exactly one
writer in the kext, `0x8d55560 str w21,[x20,#0x330]`, where `w21` is a min() over
dimension/size fields `work+0x328/0x32c/0x338/0x33c/0x3b8/0x3bc/0x3c0/0x3c4`
(`0x8d55510..0x8d55534`). Those are copied from `in[0x5c..0x80]` in the handler; none
is read from the vector.

**Consequence for the "structureOutput tail".** On the OOB branch the handler writes
**zero** output bytes; on the non-OOB branch it writes 8 bytes (sel5), or the 8 bytes at
`out+0x4c` plus `out+0xc88..0xca8` (sel7), of dimension/status results. No code path can
place vector bytes in the tail. A
residual, **non-vector** question remains — the OOB branch under-writes the 0x1000
output and the framework's staging-buffer policy decides whether the returned tail is
caller memory or unrelated heap. That is a generic IOKit property, not a JPEG channel,
and it cannot disclose the OOB vector. Flagged, not promoted.

### Q2 — Can the caller steer the read address?

**No `[O]`.** The copy is `memmove(dst, x19+0x84, w8 & ~3)`:
source fixed (`0x8d368b0 add x1,x19,#0x84`), length `LEN = in[0x7c]` at `0x8d36860`,
unbounded. No field of the input selects the source pointer, and no descriptor-handle
or pointer field feeds it. The caller controls **length only**, over the fixed window
`[in+0x84, in+0x84+LEN)` of the MIG-copied input buffer plus whatever kernel heap
follows it. Not an address-selectable `kread`.

### Q3 — Is there a second copy site (e.g. `in+0x84` into a DMA descriptor mapped to user)?

**No `[O]`.** `in+0x84` appears in the whole JPEG `__text` at exactly four sites:

```text
0x8d368b0  add x1,x19,#0x84   sel5  memmove SOURCE (the OOB read)
0x8d36904  add x8,x19,#0x84   sel5  raw-pair path: str x8,[x21,#0x3c8]  (in[0x30]==0)
0x8d37804  add x1,x19,#0x84   sel7  memmove SOURCE
0x8d37858  add x8,x19,#0x84   sel7  raw-pair path: str x8,[x21,#0x3c8]  (in[0x30]==0)
```

The two non-copy sites are the branch that stores the raw input pointer into the work
with a **fixed** size (`0x8d3690c mov w8,#0x3df; str x8,[x21,#0x3d0]`) — no OOB. There
is no `IODMACommand`/`IOMemoryDescriptor`/`IOMemoryMap` creation whose address argument
is `in+0x84`. The only descriptor the OOB path builds is the in-kernel `{ptr,count}` at
`work+0xe8`, which is never mapped to the user task.

---

## 2. The OOB vector's live path (fill -> descriptor -> consumer)

`[O]` Handler trace, both selectors:

```text
LEN = in[0x7c]                              0x8d36860 / 0x8d377b4
vector.resize(LEN>>2) at work+0x3d8         0x8d36894 / 0x8d377e8  -> 0x8d36c44
memmove(vector.begin, in+0x84, LEN&~3)      0x8d368bc / 0x8d37810  (OOB when LEN>0xf7c)
dst-capacity assert (cap-begin >= LEN&~3)   0x8d368c8                 (never trips)
```

The handler then invokes the delegate virtual method `blraa x9,x17` at `0x8d36a8c`
(sel5) / `0x8d379fc` (sel7): `x0 = [[uc+0xe0]+0xb8]`, `x1 = pacia(0x8d35ef4)` (the
OSAction completion), `x2 = work`. The vector is handed to the delegate as part of
`work`; the handler never reads it back.

`[O]` Request-prepare `0x8d55d40` (inner `0x8d55d54`, entered from the completion
callback at `0x8d363c4`) converts the vector handle into the decode bitstream
descriptor at `work+0xe8`:

```text
0x8d55e60  ldr  w9,  [x19,#0x3a0]      ; LEN
0x8d55e64  str  w9,  [x19,#0xcc]
0x8d55e68  ldr  x9,  [x19,#0x10]       ; in[0x30]!=0 flag (vector path)
0x8d55e6c  cbz  x9, 0x8d55e88          ; flag==0 -> raw pair at +0x3c8
0x8d55e70  ldr  x9,  [x19,#0x3d8]      ; vec.begin
0x8d55e74  ldr  x10, [x19,#0x3e0]      ; vec.end
0x8d55e78  sub  x10, x10, x9
0x8d55e7c  asr  x10, x10, #2
0x8d55e80  stp  x9,  x10,[x19,#0xe8]   ; work+0xe8 = {bitstream, nwords}
```

It copies the **pointer and count only**; it never loads a vector element. The
descriptor is consumed downstream by the hardware decode (the output goes to the
`IOSurface` at `work+0x2c0`) and by the metrics dumper (§3). This is an input
descriptor; nothing here mirrors input to the caller.

---

## 3. The completion callback and the log dumper do not touch the vector

`[O]` The completion action `0x8d35ef4` (registered by the handler as `x1`) runs a
full `0x828`-byte body (`0x8d35ef4..0x8d3671c`). A scan of every instruction in that
body finds **zero** memory accesses at `+0x3d8`, `+0x3e0`, `+0x3e8`, `+0xe8`, `+0xf0`.
Its `add x9,x20,#0xe8` / `#0xf0` sites (`0x8d35fb0/0x8d35fc4/0x8d361e8`, `0x8d3657c`)
operate on `x20` = the callback's first argument (the registering controller), not on
`work` (`x19`).

`[O]` The metrics dumper `0x8d39e54` reads `work+0xe8` (`0x8d3a1c0`) and `work+0xf0`
(`0x8d3a1d4`) to format the **address and count values** into a kernel log
(`0x8d39cd8`), and is gated at `0x8d388f4..0x8d38904` by
`[[work+0x160]+0x290] >= 0x7d0`. It emits a pointer, never the pointed-to bytes, and
its sink is the kernel log, not the user client.

---

## 4. Verdict

The selector-5/7 OOB read reaches **no** caller-visible sink. The vector's bytes are
produced by the OOB `memmove` and consumed only by the hardware decode as an internal
bitstream descriptor; `structureOutput` receives dimension/status results on the
non-OOB branch and nothing on the OOB branch; no `IODMACommand`/`IOMemoryDescriptor` is
built from `in+0x84` or the vector; the completion callback and the debug dumper never
read the vector bytes. The source is fixed and only the length is caller-chosen.

Strongest remaining consequences, unchanged in rank:

- **Panic oracle `[O]`.** A `LEN` that walks past the mapped slab aborts on a read
  translation fault inside the JPEG caller — a hard kernel panic, no privilege gain.
- **In-heap OOB read `[O]`.** A `LEN` just past `0xf7c` copies adjacent kernel heap
  into the internal bitstream; the bytes influence decode input only, and are not
  returned to the app. Bounded and non-addressable.

This hardens `leads.md` row 18's `rejected` status; no primitive.

RUNG: NONE (below CRASH — no leak, write, or exec channel; panic/OOB-read oracle only)

## 5. Reproduce (host-only)

```text
tool    python3 + capstone (CS_ARCH_ARM64, MODE_LITTLE_ENDIAN, skipdata=True)
image   lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
helper  lab/kc/jpeg_lib.py            (fo/kname/dis/fstart/callers/dump)
table   AppleJPEGDriverUserClient dispatch2022 table 0xfffffff007efd530
sel5    startDecoderExt   0xfffffff008d3671c   OOB memmove 0xfffffff008d368bc
sel7    startDecoder2024  0xfffffff008d37670   OOB memmove 0xfffffff008d37810
prep    request-prepare   0xfffffff008d55d40 / inner 0xfffffff008d55d54
cb      OSAction completion 0xfffffff008d35ef4 (registered via vtable+0xe8)
dump    metrics dumper    0xfffffff008d39e54   (log-only, gated)
```

