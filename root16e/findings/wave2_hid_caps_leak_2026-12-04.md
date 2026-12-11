/**
 * [INPUT]: flat target `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`
 *          (build 24A446, iPhone17,5 / t8140 / arm64e); fix oracles
 *          `lab/kc/kernel-24B119.decompressed` (27.2) and
 *          `lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5`;
 *          the T8110 decompressed twin `lab/kc/kernel-24A446.decompressed`;
 *          tooling `lab/kc/iohid_caps_enum_v2.py`, `lab/kc/wave2_hid_caps/{probe,blscan,blscan2}.py`;
 *          prior closures `results/b1_hid_descriptor_container_verdict_2026-11-16.md`
 *          and `root16e/findings/wave1_hid_spu_2026-12-04.md`.
 * [OUTPUT]: the two caps-table OOB-read functions re-measured on the target
 *           24A446 (exact VAs, indexed read, copyout, missing count bound); the
 *           bound that fixes them and the two builds it lands in (24B119 / 24B156,
 *           exact `cmp`/`b.ge`); the uid-501 descriptor-delivery verdict re-checked
 *           against 24A446; RUNG and the next step.
 * [POS]: wave-2 host-only re-measurement of row 20 of `root16e/leads.md` on the
 *        authoritative flat T8140 image (wave 1 was authored on 23E254, the
 *        decompressed-diff on T8110 24A446). No device interaction; no trigger
 *        sent. Every address is a KASLR-slide-relative static VA in the named build.
 */

# Wave 2 — IOHIDFamily caps-table OOB read re-measured on `24A446` (flat T8140)

Target: `kernelcache.release.iPhone17,5`, build `24A446` (iOS 27.0.1), iPhone17,5 /
t8140 / arm64e — SHA-256 `15bf13577c6e8c3d4f10b95d93a8315a8a80027fd9b25a94951570b719bace25`.
This is the authoritative target: it is the flat T8140 prelinked kernelcache, not the
`kernel-24A446.decompressed` twin (SHA-256 `786677a1…`, T8110 — a different SoC).
Fix oracles: `kernel-24B119.decompressed` (27.2, `61b0a7e7…`) and the flat
`24B156` (27.2.1, `de8b6ffd…`).

`IOHIDFamily` `__TEXT_EXEC.__text` base is per-image: flat `24A446` = `0xfffffff00a0ceb60`
(0x7c610 bytes); `24A446` T8110 decompressed = `0xfffffff0099f1560` (0x7c610);
`24B119` = `0xfffffff009a2e3d0`; flat `24B156` = `0xfffffff00a1116d0`. The T8110
24A446 twin maps onto the flat T8140 twin at a uniform `+0x6dd600` for `__TEXT_EXEC`
and `+0x2a2578` for `__DATA_CONST` (measured, §3), which is how the prior B1 closure is
carried over.

---

## 1. The two read sites on `24A446` (flat T8140) `[O]`

`iohid_caps_enum_v2.py` on the flat target reports the caps family
`{'WRAP-ONLY': 8, 'NO-GUARD': 1}` across 9 sites — the defect is present. The two
surviving fixed-index readers are the same functions wave 1 pinned on 23E254, rebased.
Both take the "hid " element-container in `x20` and the output struct in `x19`.

**Reader A — `0xfffffff00a0e4eec`** (0x264 bytes; container field layout below is read
from `x20`):

```
0xa0e4f1c  ldr   w8, [x20]                 ; container tag
0xa0e4f20  mov   w9, #0x6420
0xa0e4f24  movk  w9, #0x6869, lsl #16      ; w9 = "hid " (0x68696420)
0xa0e4f28  cmp   w8, w9
0xa0e4f2c  b.ne  #0xa0e4fe4                ; not a "hid " container -> bail
0xa0e4f30  ldr   x8, [x20, #8]             ; records base
0xa0e4f34  ldp   w9, w8, [x8, #0x2c]       ; w8 = records[1]+8  == records+0x30 (fixed)
0xa0e4f38  sxtw  x8, w8
0xa0e4f3c  mov   w10, #0x14
0xa0e4f40  smull x8, w8, w10               ; index * 0x14
0xa0e4f44  ldr   x10, [x20, #0x38]         ; caps base
0xa0e4f48  add   x8, x8, #8
0xa0e4f4c  cmp   x8, w8, sxtw              ; ONLY the 32-bit wrap check
0xa0e4f50  add   x11, x10, w8, sxtw
0xa0e4f54  add   x16, x10, x8
0xa0e4f58  movk  x16, #0x2bad, lsl #48      ; wrap poison
0xa0e4f5c  csel  x11, x11, x16, eq
0xa0e4f60  ldr   w8, [x11]                 ; *** OOB READ: caps_base + index*0x14 + 8 ***
0xa0e4f64  stp   w8, w9, [x19]             ; value + records[1]+4 -> caller output struct
```

**Reader B — `0xfffffff00a0e5150`** (0x264 bytes) is instruction-for-instruction identical:
read `0xa0e51c4 ldr w8,[x11]`, copyout `0xa0e51c8 stp w8,w9,[x19]`.

Index provenance `[O]`: `records+0x30` is `record[1]+8`. There is **no** compare of `w8`
against the caps-entry count before the `ldr`; the only guard is the 32-bit multiply
wrap poison (`cmp x8,w8,sxtw` + `movk #0x2bad,lsl #48` + `csel`). With fewer than two
Feature records the field is the first word of the `+0x18` array (descriptor-derived,
not a caps index), so a 16-bit value reaches `0xffff*0x14+8 = 0x13fff4` (≈1.31 MB) past
the caps base; a 4-byte payload reaches index `2^32−1`. The read word is copied out by
the `stp`, so the shape is a disclosure shape, not only a fault shape (`[I]` on the
descriptor field width; `[O]` on the missing bound and the read→output store).

Call graph of the two readers on the flat target `[O]`:
- Reader A (`0xa0e4eec`): **0** `bl` callers (dead within IOHIDFamily; retained in the family).
- Reader B (`0xa0e5150`): **1** `bl` caller — `0xa1373c8`, inside the caps funnel
  `0xa137388`, which is reached from the EC/DEC wrapper `0xa1371cc` (§3).

---

## 2. The missing bound, and the build it lands in `[O]`

Neither reader exists in fixed form on `24A446`: at `0xa0e4f3c` / `0xa0e51a0` the code
goes `mov w10,#0x14; smull …` with **no** preceding `ldr w9,[x20,#0x40]; cmp; b.ge`.
The fix appears first in `24B119` (27.2) and is identical in `24B156` (27.2.1). It is a
**signed** bound `cmp w8,w9 ; b.ge <skip>` (not the `b.hs` the work order hypothesised).

**`24B119` reader 1 — `0xfffffff009a4475c`:**
```
0x9a447a4  ldp   w9, w8, [x8, #0x2c]       ; w8 = records+0x30
0x9a447a8  sxtw  x8, w8
0x9a447ac  str   w9, [x19, #4]
0x9a447b0  ldr   w9, [x20, #0x40]          ; caps-entry count (field absent from the read on 24A446)
0x9a447b4  cmp   w8, w9                    ; <-- the fix
0x9a447b8  b.ge  #0xfffffff009a447f0       ; index >= count -> skip the read
0x9a447bc  ldr   x9, [x20, #0x38]
0x9a447c0  mov   w10, #0x14
0x9a447c4  smull x8, w8, w10
...
0x9a447e0  ldr   w8, [x10]                 ; in-range read
0x9a447e4  b     #0xfffffff009a447f4
0x9a447f0  mov   w8, #0                   ; out-of-range -> 0
0x9a447f4  str   w8, [x19]                 ; uniform copyout
```

**`24B119` reader 2 — `0xfffffff009a449d8`:** `ldr@0x9a44a2c`, `cmp@0x9a44a30`,
`b.ge 0xfffffff009a44a6c`.

**`24B156` reader 1 — `0xfffffff00a127a5c`:** `ldr w9,[x20,#0x40]@0xa127ab0`,
`cmp w8,w9@0xa127ab4`, `b.ge 0xfffffff00a127af0`, out-of-range `mov w8,#0 @0xa127af0`.

**`24B156` reader 2 — `0xfffffff00a127cd8`:** `ldr@0xa127d2c`, `cmp@0xa127d30`,
`b.ge 0xfffffff00a127d6c`.

Fix status enum: `24A446` flat `{'WRAP-ONLY': 8, 'NO-GUARD': 1}` → `24B119`
`{'WRAP-ONLY': 4, 'BOUND': 4, 'NO-GUARD': 1}` → `24B156`
`{'WRAP-ONLY': 4, 'BOUND': 4, 'NO-GUARD': 1}`. The 4 newly `BOUND` readers are the two
fixed-index readers above plus two loop-range readers (`24B119` `0x9a49ac8`/`0x9a49bcc`,
`24B156` `0xa12cdc8`/`0xa12cecc`). The fix reads a caps count from `container+0x40`, a
field the `24A446` reader never consults (the `24A446` container's range loop uses
`container+0x30`); the bound therefore arrives with a companion count field, not by an
in-place clamp.

An identical-shape defect is present on the T8110 twin `kernel-24A446.decompressed`
(`{'WRAP-ONLY': 8, 'NO-GUARD': 1}`; readers `0x9a078ec`/`0x9a07b50`), so the persistence
into 27.0.1 is not a T8140-only artefact. Wave 1's 23E254 sites were
`0xfffffff009ca0004`/`0xfffffff009ca0258`.

---

## 3. uid-501 descriptor delivery — B1 closure re-checked against `24A446` `[O]`

The prior B1 closure (`results/b1_hid_descriptor_container_verdict_2026-11-16.md`) was
computed on the T8110 decompressed twin. It is carried to the authoritative flat target
by the measured segment deltas and then re-verified function-by-function. Loose-normalised
disassembly of the whole construction chain matches 99–100% across the rebase:

| function | T8110 24A446 | flat 24A446 | match |
| --- | --- | --- | --- |
| device slot84 parse fn | `0xfffffff0099ff210` | `0xfffffff00a0dc810` | 644/646 |
| device-access gate (F5) | `0xfffffff0099f8d40` | `0xfffffff00a0d6340` | 595/596 |
| user-device gate (F6) | `0xfffffff009a43c20` | `0xfffffff00a121220` | 138/138 |
| unreferenced slot84 wrapper 1 | `0xfffffff009a06448` | `0xfffffff00a0e3a48` | 43/43 |
| unreferenced slot84 wrapper 2 | `0xfffffff009a2a3f8` | `0xfffffff00a1079f8` | 43/43 |
| DEC-with-parse factory | `0xfffffff009a475a0` | `0xfffffff00a124ba0` | 55/55 |
| EC/DEC wrapper (+0x78 cell) | `0xfffffff009a59bcc` | `0xfffffff00a1371cc` | 111/111 |
| caps funnel | `0xfffffff009a59d88` | `0xfffffff00a137388` | 220/220 |
| reader A | `0xfffffff009a078ec` | `0xfffffff00a0e4eec` | 153/153 |
| reader B | `0xfffffff009a07b50` | `0xfffffff00a0e5150` | 153/153 |

Chain on the flat target (all `bl`-verified):
`_HIDOpenReportDescriptor` `0xa0f4510` — sole caller the EC/DEC wrapper `0xa1371cc`
(`bl @0xa13723c`) — the wrapper is vtable slot `+0x78` of the EC/DEC vtables (2 chained
cells `0x82bd688`/`0x82c5310`, salt `0x19997`) and has **0** `bl` callers.
`container-builder` `0xa0dd43c` — sole caller the parse fn `0xa0dcbc4`.
`DEC factory` `0xa124ba0` — sole caller the container-builder `0xa0dd4d4`.
`caps funnel` `0xa137388` — called from the wrapper `0xa13724c`, calls reader B at `0xa1373c8`.

Descriptor origin `[O]`: in the parse fn `0xa0dc810` the descriptor is produced by the
provider virtuals — `mov x17,#0x540` (`0xa0dcac8`) then `mov x17,#0x5a0`
(`0xa0dcaf0`) — copied defensively and stored via `setProperty("ReportDescriptor", …)`
before the container-builder call. It is never a client-open argument.

Chained slot84 bindings on the flat target: **14** cells point at the parse fn
`0xa0dc810` — `AppleCSEmbeddedAudio` ×6, `AppleGenericMultitouch` ×2,
`AppleMikeyBusAudio` ×1, `IOAccessoryManager` ×2, `IOHIDFamily` ×2 (`IOHIDDevice`
`0x82b95a8`, `IOHIDUserDevice` `0x82c3b78`), `IOMikeyBusFamily` ×1. Every binding is a
hardware / accessory HID device class. The only device-side slot84 dispatchers inside
IOHIDFamily are the two unreferenced wrappers (`0xa0e3a48`, `0xa1079f8`), each with
**0** `bl` callers and **0** pointer cells in the flat image (re-confirmed). The
client-open paths dispatch the *gate* (`IOHIDDevice::newUserClientInternal`), not the
parse; the gates require the entitlement allowlist (`com.apple.developer.hid.*`) or the
HID-manager canonical state a plain uid-501 task does not carry.

**Verdict: the B1 closure holds on `24A446` (flat T8140).** A uid-501 sandboxed app has
no static path that supplies an attacker-controlled report descriptor to
`_HIDOpenReportDescriptor` / the caps consumer; delivery stays device-start/attach-time
for hardware accessory/Mikey HID classes, or entitlement-gated for the virtual-device
path (which additionally has no in-KC slot84 dispatcher). The caps OOB read is **latent
on the target**: live code, hardware-triggered or entitlement-gated, with no
user-visible disclosure channel established. No change from wave 1.

---

## 4. RUNG and next step

**RUNG 1** — scoping record; below CRASH for a primitive. On the target the defect is
confirmed present (`24A446`), the fix is localised to `24B119` (a signed
`cmp w8,w9 ; b.ge` before the indexed read), and uid-501 delivery is gated — but no
kernel read channel is demonstrated: reader A is dead, reader B's value is folded into
the kernel-owned element-container object, and no caller output carries it to the sandbox.

Next step (host-only, non-destructive): for reader B's funnel `0xa137388`, trace whether
the container field written from the OOB word is ever surfaced to a user client (e.g.
`IOHIDLibUserClient` / `IOHIDEventServiceUserClient` element-copy or property path) — a
disclosure channel would promote the latent defect toward a `kread` scoping record; if
none exists, close row 20 as an OOB-record.

### Reproduction

```
# target and oracles
shasum -a 256 \
  "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5" \
  lab/kc/kernel-24A446.decompressed lab/kc/kernel-24B119.decompressed \
  "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5"

# caps family / guard classification (all four images)
venv/bin/python lab/kc/iohid_caps_enum_v2.py "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5"
venv/bin/python lab/kc/iohid_caps_enum_v2.py lab/kc/kernel-24B119.decompressed
venv/bin/python lab/kc/iohid_caps_enum_v2.py "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5"

# exact read / bound windows
venv/bin/python lab/kc/wave2_hid_caps/probe.py "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5" 0xfffffff00a0e4eec 40
venv/bin/python lab/kc/wave2_hid_caps/probe.py "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5" 0xfffffff00a0e5150 40
venv/bin/python lab/kc/wave2_hid_caps/probe.py lab/kc/kernel-24B119.decompressed 0xfffffff009a44798 24
venv/bin/python lab/kc/wave2_hid_caps/probe.py "lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5" 0xfffffff00a127a98 24

# caller / binding census (flat target)
venv/bin/python lab/kc/wave2_hid_caps/blscan2.py "lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5" \
  0xfffffff00a0dc810 0xfffffff00a0f4510 0xfffffff00a0dd43c 0xfffffff00a124ba0
```
```
# chained cell census: cells whose low32 = (target - 0xfffffff007004000) & 0xffffffff,
# over every kext __DATA_CONST/__DATA (script in the wave-2 session log;
# parse fn 0xa0dc810 -> 14 cells; EC wrapper 0xa1371cc -> 2 cells)
```

