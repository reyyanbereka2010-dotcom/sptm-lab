# ImageIO `_APPx::writeToStream` — 27.0.1 over-read: mechanism, reachability, fix

**Date:** 2026-11-18
**Builds:** A = 24A446 (iOS 27.0.1), B = 24B119 (27.2), C = 24C5037i (27.3)
**Binaries:** `ImageIO` extracted from each DSC with `ipsw dyld extract … --slide`
(A `__text` @ `0x1878b4f58`, size `0x5035b4`; B/C slide-shifted but symbol-relative
addresses below are as extracted)
**Tags:** `[O]` observed in the extracted dylib · `[S]` static interpretation ·
`[D]` device-confirmed · `[I]` inference

---

## Verdict

The write is **genuinely unclamped in 27.0.1** `[O]`: `_APPx::writeToStream` passes
`[this+0x3c]` straight to `CFWriteStreamWrite` as the byte count, with no comparison
against the backing buffer's length `[this+0x30]`. For an `_APPx` built from a
truncated APP10/APP14 segment, the write reads up to `65539 − N` bytes past an
`N`-byte source buffer and copies them into the output file.

But the **surface stated in the 2026-11-17 report is wrong** `[O]`. The public
`CGImageDestination` JPEG path never hands caller-supplied JPEG bytes to
`_JPEGFile::processData`; it re-encodes the `CGImage` and parses the encoder's own
output. Reaching the vulnerable parser requires an ImageIO SPI that accepts a
caller `CFData`, of which `CGImageWriteEXIFJPEGToPath` is the shortest wrapper.
Those symbols are exported (`T`) and entitlement-free, but they are private API:
an app must opt in with `dlsym`.

The 27.0.1 parser also has to be complicit, and it is `[O]`: the "declared segment
does not fit in the buffer" check only logs (`bl 0x187965b34`) and falls through,
and the `len − 10` bound underflows for `len < 10`. A well-formed parser would
never construct the marker that `writeToStream` later emits.

27.2 and 27.3 close both halves `[O]`: the parser bails, and the writer clamps to
`min(length − offset, declared)`.

Device confirmation is **pending** — the phone was offline for the whole session
(see §6). The probe is built and wired; one SSH command produces the `[D]` row.

---

## 1. `_APPx` object and the 27.0.1 parser

### 1.1 Constructor / field map

`_APPx::C1 0x187b2a410` is a tail call to `_APPx::C2 0x187969de8`. The constructor
takes `(this, uint8_t *data, size_t len, uint64_t markerOffset, uint16_t type,
uint32_t declaredLen, uint8_t flag)` and stores `[O]`:

| offset | store | meaning |
|---|---|---|
| `+0x00` | `pacda`’d vtable `0x1e9529ca0` | vtable |
| `+0x10` | `stp x3,x3,[x0,#0x10]` | marker byte offset (duplicated at `+0x18`) |
| `+0x20` | `strb wzr` | |
| `+0x28` | `stp x1,x2,[x0,#0x28]` | backing data pointer |
| `+0x30` | (same store) | backing data length — the CFData length |
| `+0x38` | `strh w4,[x0,#0x38]` | marker type (`0xffee`, …) |
| `+0x3c` | `str w5,[x0,#0x3c]` | **declared write length** |
| `+0x40`,`+0x49`,`+0x4c` | zeroed | |

`markerLength` `0x187970e90` is `ldr w0,[x0,#0x3c]; ret` — the same field.

### 1.2 `_JPEGFile::processData` (A `0x18796a824`)

```
ldur x8,[x20,#-8]        ; x8 = [x19+0x20] = data length
...
ldrh w10,[x9]            ; first two bytes
cmp  w10,#0xffd8         ; SOI
...
ldrh w9,[x9,#4]          ; declared segment length (big-endian)
rev16 w22,w9
str  x9=6,[x19+0x28]     ; scan offset
cmp  w22,#1
b.ls 0x18796ae50         ; declared ≤ 1 → abort
sub  x8,x8,#0xa          ; (len - 10)  ← underflows when len < 10
cmp  x8,w22,uxtw
b.gt 0x18796a920         ; fits → continue
... log via 0x187965b34  ; does NOT branch away
0x18796a920:             ; ← falls through to here either way
```

So for a first marker at offset 2:

- the fit test is `len − 10 > declared`, not `len ≥ declared + 4`;
- failure is **log-only** — execution continues into marker construction (`[O]`);
- `len < 10` makes `len − 10` a huge unsigned value, so the test passes `[O]`.

The loop guard at `0x18796abe0` has the same shape (`sub x8,x8,x9; sub x8,x8,#4` →
`b.gt 0x18796ac0c`, else log at `0x187965b34` and fall through).

Dispatch on `w27 & 0xffff` (`0x18796a950`):

| code | handler |
|---|---|
| `0xe0` | APP0 (`_APP0`) |
| `0xe1` | APP1 (`_APP1*`, own length checks) |
| `0xe2` | APP2 ICC |
| `0xed` | APP13 |
| `0xc0–0xc7`, `0xdb` | `_APPData` |
| **default** | **`_APPx` base** — this includes APP10 `0xffea` and APP14 `0xffee` |

Default path `0x18796a9a0`:

```
add w24,w22,#2           ; declared + 2 (marker bytes included)
mov w0,#0x50 ; alloc
ldp x1,x2,[x19,#0x18]    ; data ptr, len
mov w3,w23               ; marker start offset (2 for the first marker)
and w4,w27,#0xffff       ; type
mov x5,x24               ; declared
bl  _APPxC1
```

At this point `[+0x10] = 2`, `[+0x3c] = declared + 2`.

### 1.3 The write

`_APPx::writeToStream 0x187b2a488` (`[O]`):

```
ldrh w8,[x0,#0x38]
... (1 << (type-0xffe1)) & 0x2203, reject if out of range or zero
ldr  x9,[x0,#0x28]       ; data
ldr  x10,[x0,#0x10]      ; marker offset
add  x8,x9,x10
ldr  w2,[x0,#0x3c]       ; declared — no clamp
mov  x1,x8
b    CFWriteStreamWrite
```

`0x2203` = bits 0, 1, 9, 13 ⇒ writable types are **APP1, APP2, APP10, APP14**.
APP1/APP2/APP13/APP0/APP3 have their own `writeToStream` bodies; the plain `_APPx`
body is reached by **APP10 and APP14** (the only default-dispatched codes that pass
the mask).

`_JPEGFile::writeToStream 0x18796ecc4` walks the marker vector at `[+0x48]` and for
each entry calls vtable `+0x18` = `markerLength`, then, if nonzero, vtable `+0x20` =
`writeToStream` (`0x18796ee20–0x18796ee68`). It does not consult the parser's error
byte `[+0x30]`, so a marker constructed before the abort is still emitted `[O]`.

### 1.4 Write chain

```
_CGImageWriteEXIFJPEGToPath           0x18797de08
  _JPEGWriter::C2                     0x187969fec  (+0x10 = srcData, +0x50 = file)
  _JPEGWriter::processInput           0x18796ba98
    _JPEGFile::C2  (srcData)          0x18796a0c4
    vtable[+0x10] = processData       0x18796a824
  _JPEGWriter::writeToPath            0x18797efb4
    CFWriteStreamCreateWithFile / Open
    _JPEGWriter::writePropertiesAndData 0x18796ec30
      CFWriteStreamWrite(SOI, 2)
      _JPEGFile::writeToStream        0x18796ecc4
        per marker: markerLength → writeToStream
```

`writePropertiesAndData` verifies only that the source begins `FF D8` (`0x18796ec70`)
and returns 1 unconditionally after the write (`0x18796ecbc`).

---

## 2. Reachability

### 2.1 One-call SPI

`_CGImageWriteEXIFJPEGToPath` is exported `T` and takes
`(CGImageRef, CFDataRef srcData, CFDataRef thumbData, CFStringRef path,
CFDictionaryRef props)` `[O]`:

```
x21 = srcData (arg 1), x20 = thumb (arg 2), x19 = path (arg 3), x23 = props (arg 4)
cbz  x19, fail                    ; path required
_JPEGWriter::C2(this, image, srcData, thumb, props, 0, 1)   @0x18797df10
processInput                      @0x18797df18
writeToPath                       @0x18797df24
```

`image` may be null; only `srcData` matters to this bug.

Other exported (`T`) entry points that build the same writer from caller bytes `[O]`:

| symbol | address | note |
|---|---|---|
| `_CGImageCreateEXIFJPEGData` | `0x18797f440` | returns the bytes instead of writing a path |
| `_CGImageWriteEXIFJPEGWithMetadata` | `0x18796a648` | same, plus metadata |
| `_CGImageCopyFileWithParameters` | `0x187b25a74` | source *file* → writer at `0x187b25e1c` |

### 2.2 Public path is not affected

```
IIO_Writer_AppleJPEG::write        0x187969a6c
  writeAll                         0x187969bbc
    writeJpegWithHardwareEncoding  0x18797c160
      _CGImageWriteEXIFJPEGWithMetadata(
          x24 = AppleJPEGReadPlugin::CreateJPEGDataFromImage(...))
```

The "srcData" there is the encoder's own output `[O]`. `writeOneImage`/`writeOne`
never construct `_JPEGWriter` and never call `processData`. A normal
`CGImageDestinationCreateWithData(…, "public.jpeg", …)` + `CGImageDestinationAddImage`
+ `Finalize` therefore cannot reach the unclamped write, regardless of what the
caller puts in its own buffers.

**Corrected surface:** a process that calls the exported private SPI with a
caller-supplied `CFData`. That is an opt-in, in-process surface — it does not
widen the public attack surface of `ImageIO`, and it does not cross any privilege
boundary by itself `[S]`.

---

## 3. Fix in 27.2 / 27.3

**B — `_APPx::writeToStream 0x187a9bfe0`** `[O]`

```
ldr  x10,[x0,#0x30]      ; length
ldr  x9, [x0,#0x10]      ; offset
sub  x12,x10,x9          ; remaining = length - offset
ldr  w11,[x0,#0x3c]
cmp  x12,x11
csel x2,x12,x11,lt       ; min(remaining, declared)
cmp  x2,#0
b.le log/return
```

**B — `_JPEGFile::processData 0x1878d9d50`** `[O]`

```
cmp  w9,#1 ; b.ls 0x1878da334      ; declared ≤ 1 → log + return
sub  x11,x24,#4
cmp  x11,w9,uxtw
b.lo 0x1878da318                   ; log, then b 0x1878da310 → bl log → b 0x1878d9de8 (return)
```

The marker is never constructed: `b.lo` leaves the function.

**C (24C5037i)** is instruction-for-instruction equivalent in both places `[O]`:

- `_APPx::writeToStream 0x187b8f548`: `sub x12,x10,x9; cmp x12,x11; csel x2,x12,x11,lt;
  cmp x2,#0; b.le 0x187b8f5b0`.
- `_JPEGFile::processData 0x1879cca40`: `0x1879ccb10 sub x11,x24,#4; cmp x11,w9,uxtw;
  b.lo 0x1879cd008` → log → `0x1879cd000` → return.

Note the fix relabels the field semantics: `+0x30` is the **CFData length**, and the
remaining span is `length − offset` (the 2026-11-17 note called it an
"end-of-buffer pointer"; the arithmetic is the same only because `+0x10` is an
offset into the same buffer).

---

## 4. Over-read arithmetic

Write starts at `data + 2` and covers `declared + 2` bytes. With an `N`-byte
`CFData` and declared `L`:

```
bytes written from data+2   = L + 2
bytes in bounds from data+2 = N - 2
over-read                   = L + 4 - N        (positive only)
output file                 = 2 + L + 2 = L + 4 bytes
```

`L` is a 16-bit field, max `0xffff` ⇒ ceiling `65539 − N`.

Probe cases (source = `FF D8 FF EE <L>` over a 256 KB mapping with a `0xAB` tail):

| case | N | L | output | first `0xAB` | over-read | 27.2/27.3 |
|---|---|---|---|---|---|---|
| A | 4096 | `0xffff` | 65539 | 4096 | 61443 | parser bails → 2-byte output |
| B (control) | 4096 | `0x0010` | 20 | — | 0 | same |
| C | 6 | `0xffff` | 65539 | 6 | 65533 | parser bails |

Case C also exercises the `len − 10` underflow: `6 − 10` wraps, so the 27.0.1 fit
test accepts a segment that cannot possibly fit.

---

## 5. Device probe

`appxtest` (new case in `SPBYHelper`’s SSH dispatcher; implementation in
`JBApp/DuperLeadsProbe.swift`, `DuperLeadsProbe.appxTest()`):

- builds each source over `mmap(0x40000)` filled with `0xAB`, with the first `N`
  bytes zeroed and the JPEG header written at 0;
- creates the `CFData` with `CFDataCreateWithBytesNoCopy(…, N, kCFAllocatorNull)`
  so the CFData is exactly `N` bytes and ImageIO sees no larger object;
- resolves `CGImageWriteEXIFJPEGToPath` with `dlsym` and calls it with a 1×1
  `CGImage`, `nil` thumbnail, `nil` properties, path in `NSTemporaryDirectory()`;
- reports file size, `0xAB` count, and first `0xAB` offset.

Because the mapping is 256 KB, the over-read stays mapped and the `0xAB` bytes are
the fingerprint of "read past the end of the CFData"; a 4096-byte heap copy would
show heap contents instead. The same probe on 27.2/27.3 should print a 2-byte file.

Build: `xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper
-destination generic/platform=iOS build` → **EXIT=0** (2026-11-18).

Run: `python3 lab/spby_remote.py run appxtest` — **not executed**: the device was
`unavailable` in `devicectl` for the entire session (last connection
2026-11-16 23:18) and `spby_remote.py discover` found no SSH endpoint. Results to
be appended when the phone is back.

---

## 6. Impact

- **Class:** userspace out-of-bounds read (write-side over-read) of up to
  `65539 − N` bytes, copied into a file the caller names.
- **Boundary:** same-process only. The bytes disclosed are ones the calling
  process can already read; there is no kernel memory, no sandbox escape, and no
  privilege change.
- **Failure mode:** if the over-read crosses an unmapped page, the caller takes a
  `SIGSEGV` inside `CFWriteStreamWrite` — a reliable crash primitive for a
  process that parses untrusted JPEG bytes with this SPI.
- **Latent cross-process shape `[I]`:** `_CGImageCopyFileWithParameters` accepts a
  source path and a destination path. Any service that exposes that operation on
  attacker-supplied files would write the over-read tail into the destination.
  Not verified; no such caller has been identified.

## 7. Status of the 2026-11-17 claim

- **Mechanism:** holds, with the field corrections above (`+0x30` is the length;
  the parser precondition is a *log-only* failure, not a missing check).
- **"Confirmed" surface:** does not hold. Public `CGImageDestination` JPEG writes
  never parse caller bytes; the reachable surface is exported private SPI.
- **Fix:** the B-side snippet in the earlier report is otherwise accurate; C is
  identical to B.

## Reproduction

```
# static
ipsw extract --dyld --dyld-arch arm64e -o b119 <27.2 ipsw>
ipsw dyld extract ./b119/24B119__iPhone14,6/dyld_shared_cache_arm64e ImageIO --slide -o imgio_b
python3 lab/kc/appx_audit.py imgio_b/ImageIO fn 0x187a9bfe0 0xa4

# device (27.0.1)
bash lab/install_spby.sh            # builds + installs SPBYHelper
python3 lab/spby_remote.py run appxtest
```
