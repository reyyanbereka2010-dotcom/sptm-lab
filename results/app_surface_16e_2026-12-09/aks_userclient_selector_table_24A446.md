<!--
[INPUT]: depends on lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5
         — the FLAT t8140 / iPhone17,5 image (300 fileset entries, marker
         com.apple.driver.AppleT8140) — together with lab/kc/kcinline_tables.py
         (the recovery pass), lab/kc/kccase_strings.py (per-case string
         resolution), lab/kc/kctriage.py (the data-section census), and
         results/app_surface_16e_2026-12-09/fuzzcov_AppleKeyStore.txt (the
         measured per-selector return codes from the 16e). The symlinked
         lab/kc/kernel-24A446.decompressed is NOT this device: it is the t8110 /
         iPhone14,6 image (256 entries, marker com.apple.driver.AppleH11ANEInterface).
[OUTPUT]: the complete static selector map of the AppleKeyStore user client on
          the t8140 24A446 build: dispatcher, 169-entry jump table, 126 case
          blocks, 20 dead selectors, per-selector entitlement strings, and the
          arithmetic that makes the static table and the measured sweep agree
          exactly (147 accepted selectors).
[POS]: closes the gap the sweep opened. The runtime surface of AppleKeyStore had
       no static backing because kctriage.py finds 0 tables for
       com.apple.driver.AppleSEPKeyStore: its dispatch table is a switch, not an
       IOExternalMethodDispatch array. The flat-image VAs here are NOT
       interchangeable with the t8110 `kernel-24A446.decompressed` VAs quoted by
       the 2026-12-09 first edition of this note. Evidence note only; it grants
       nothing.
-->

# AppleKeyStore user client — 169-selector table recovered statically (t8140 `24A446`)

Target: iPhone 16e `iPhone17,5`, iOS 27.0.1 `24A446`, app uid 501.
Kernel image: `lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5`
(the **flat t8140 fileset**, 300 entries; non-KASLR image base
`0xfffffff007004000`). Every VA below is an **image VA in this file**.

## ⚠ CORRECTION (2026-12-11)

The first edition of this note declared "Target: iPhone 16e iPhone17,5" but
recovered every VA from `lab/kc/kernel-24A446.decompressed`, which is the
**t8110 / iPhone14,6 (A15) image**, not the 16e. `24A446` is a build number
shared by both devices, so it is not a discriminator; the device comes from the
fileset entry names alone (`lab/kc/kcimage.py`).

Measured proof of the mix-up (`~/pwnenv/bin/python lab/kc/kcimage.py …`, and
`kcimage.containing_kext`):

| VA from the 1st edition | t8110 `kernel-24A446.decompressed` | flat t8140 `24A446` |
|---|---|---|
| `0xfffffff00916c778` (dispatcher) | `com.apple.driver.AppleSEPKeyStore` | **`com.apple.driver.AppleM2ScalerCSCDriver`** |
| `0xfffffff009174d30` (jump table) | `com.apple.driver.AppleSEPKeyStore` | `com.apple.driver.AppleM2ScalerCSCDriver` |
| `0xfffffff00917287c` (dead stub) | `com.apple.driver.AppleSEPKeyStore` | `com.apple.driver.AppleM2ScalerCSCDriver` |
| its `kctriage_A.txt` ("fileset entries scanned: 256") | 256 entries (t8110) | 300 entries (t8140) |

The real AKS `externalMethod` on t8140 is **`0xfffffff0095c44dc`**, exactly the
raw-fileset value already recorded by
`results/inline_switch_census_closure_2026-12-09.md` §4. A t8110 VA decoded
against the t8140 flat file silently lands in another kext (here
`AppleM2ScalerCSCDriver`); the guard in `kcimage.assert_device` exists to stop
this and was not applied to the first edition.

Everything below is the **flat t8140 re-run** (2026-12-11) `[O]`. The structural
result is unchanged — 169 entries, 126 case blocks, 20 dead selectors, 147
accepted `[O]`; only the VAs and the table/string addresses differ `[O]`.
`[I]` the explanation: t8140 and t8110 compile the same AKS source.

## 1. Why this note exists

The 2026-12-09 surface sweep fuzzed the `AppleKeyStore` service over selectors
0..255 with 40 shapes each and recorded, per selector, the exact `kern_return_t`
of `IOConnectCallMethod` (`JBApp/SSHServer.swift`, the `fuzzcoverage` handler).
The lab's static census (`lab/kc/kctriage.py`) reports **0 dispatch tables** for
`com.apple.driver.AppleSEPKeyStore` `[O]` — reconfirmed on the flat t8140 image
(`kctriage_A.txt`: candidate tables 198, `AppleSEPKeyStore` absent). So a surface
with 147 responding selectors had no static map at all.

The reason: `AppleKeyStoreUserClient` overrides `externalMethod` with a C++
`switch`. Its jump table is emitted **inline in `__text`**, and `kctriage.py`
scans only data sections for `{fn, scalarIn, structIn, scalarOut, structOut}`
arrays. Nothing in the data sections matches.

## 2. The dispatcher

| item | value (t8140 `24A446`) |
|---|---|
| dispatcher entry | `0xfffffff0095c44dc` (`pacibsp`) |
| selector saved | `x25 = x1` at `0xfffffff0095c452c` |
| args saved | `x19 = x2` at `0xfffffff0095c4528` |
| model/error constant | `w20 = 0xe00002c2` at `0xfffffff0095c4514` |
| index | `w28 = w1 - 1` at `0xfffffff0095c4534`; bound `cmp w28, #0xa8` (168) at `0xfffffff0095c4598`; `b.hi 0xfffffff0095ca5dc` at `0xfffffff0095c459c` |
| pre-dispatch gate | `bl 0xfffffff0095f49cc` at `0xfffffff0095c4540`; on failure `w24 = w20 + 0x17`, `b 0xfffffff0095cbe90`. Selectors ≠ 1 pass through it. |
| jump table | `0xfffffff0095cca90`, 169 × `s32` |
| offset base | `adr x17, .` at `0xfffffff0095c45c8` (each entry is relative to this instruction) |
| dispatch tail | `ldrsw x16,[x17,x16,lsl #2]` @`0x…c45c4`; `adr x17,.` @`0x…c45c8`; `add x16,x17,x16`; `br x16` @`0x…c45d0` |
| selector 0 | not in the table; special path at `0xfffffff0095c46d8` (`cbz w25` at `0xfffffff0095c4554`) |
| selector 1 | `b.eq` (after `subs w28,w1,#1`) to `0xfffffff0095c4558`, then cases[0] |
| selectors 2..169 | `cases[selector - 1]` |
| selectors ≥170 | `0xfffffff0095ca5dc` |

`0xfffffff0095ca5dc` is a 4-instruction stub `[O]`:

```text
bti j ; mov w24,#0x2c2 ; movk w24,#0xe000,lsl #16 ; b 0xfffffff0095cbe90
```

`0xfffffff0095cbe90` is the epilogue that returns `w24`. So an out-of-range
selector and a dead in-range selector both return `0xe00002c2`
(`kIOReturnBadArgument`) — the same value, by the same block.

Recovery tool: `lab/kc/kcinline_tables.py` (scans the whole image for
`adr xD, .` (`(word & 0xFFFFFFE0) == 0x10000000`), requires `add xD2, xD, xIdx` +
`br xD2` in the next two instructions, then walks back to the `ldrsw` and its
`adrp/add` table base). Reproduce on the **flat device image**:

```text
~/pwnenv/bin/python lab/kc/kcinline_tables.py \
        lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 \
        --json /tmp/kcinline_t8140_24A446.json
~/pwnenv/bin/python lab/kc/kccase_strings.py \
        lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 \
        /tmp/kcinline_t8140_24A446.json --kext com.apple.driver.AppleSEPKeyStore \
        --n 169 --json results/app_surface_16e_2026-12-09/aks_selector_map.json
```

Guard before either command:
`~/pwnenv/bin/python lab/kc/kcimage.py <img>` must print `iPhone17,5 (t8140)`.

## 3. Static result

- 169 table entries, 169/169 decode to a `__text` address of the same kext.
- 126 distinct case blocks; the most-shared block is the bad-argument stub
  (`0xfffffff0095ca5dc`, **20 selectors**).
- 20 dead selectors `[O]`: **25, 28, 29, 47, 59, 60, 61, 62, 99, 102, 103, 134,
  136, 158, 163, 164, 165, 166, 167, 168** (the same set the t8110 scan found).

## 4. Cross-check against the measured sweep

`results/app_surface_16e_2026-12-09/fuzzcov_AppleKeyStore.txt` records 256
selectors × 40 shapes = 10 240 calls; `accepted` in that output means "the call
returned anything other than `0xe00002c2`" `[O]` (SSHServer.swift line 5147).

| prediction from the table | measured (16e, same `24A446`) |
|---|---|
| selectors 0..169 respond (170 selectors) | 170 selectors with `calls=40` |
| selector 168 → dead stub | `0xe00002c2:40` |
| selector 169 → live case (last entry, `0xfffffff0095c5e18`) | `0xe00002c1:40` |
| selector 170 → out of range | `0xe00002c2:40` |
| 20 dead selectors | all 20 show `0xe00002c2:40` |
| always-`BadArgument` = 20 dead + 3 reject-all | 23 selectors with `accepted=0` (in range `[O]`) |
| `accepted` total = 170 − 23 | **147** measured |

**Selector count still matches exactly — no divergence.** The 3 reject-all
selectors that are *not* dead stubs are **2, 15, 112** (cases
`0xfffffff0095c6d3c` / `0xfffffff0095c5e80` / `0xfffffff0095c7fe0`, 17/14/16
instructions): live cases whose argument checks rejected every one of the 40
shapes. The 23-set and the 147 total match exactly `[O]`.

## 5. Per-selector entitlement gate

Resolved from direct `adrp+add` string references inside each case block
(`kccase_strings.py`) and joined to the measured codes. Two gate styles appear,
distinguished by the returned code:

| selector | case VA (t8140) | entitlement string in the case block | measured codes |
|---|---|---|---|
| 6 | `0xfffffff0095c66a8` | `com.apple.keystore.keybag.load` | `0xe00002c1:40` |
| 19 | `0xfffffff0095c6e14` | `com.apple.keystore.obliterate-d-key` | `0xe00002e2:40` |
| 24 | `0xfffffff0095c6ea4` | `com.apple.keystore.devicebackup` | `0xe00002c2:39, 0xe00002e2:1` |
| 30 | `0xfffffff0095c7460` | `com.apple.keystore.config.set` (+`bind_kek_to_kb`, `set.user_uuid`, `set.inactivity_reboot`, `set.escrow_period`) | `0xe00002c2:39, 0xe00002e2:1` |
| 38, 39 | `0xfffffff0095c6904`, `0xfffffff0095c5bd0` | `com.apple.keystore.auth-token` | `0xe00002c1:40` |
| 41 | `0xfffffff0095c5410` | `com.apple.keystore.fdr-access` | `0xe00002c1:40` |
| 44..52, 56, 64, 109, 116, 148, 161, 162 | `0xfffffff0095c61d8`, `0xfffffff0095c45d4`, `0xfffffff0095c7c80`, `0xfffffff0095c75c0`, `0xfffffff0095c8718` (14 selectors; 10 share `0xfffffff0095c45d4`) | `com.apple.keystore.device.remote-session` | `0xe00002c1:1, 0xe00002c2:39` |
| 53 | `0xfffffff0095c722c` | `com.apple.keystore.stash.persist` | `0xe00002c1:40` |
| 80, 81 | `0xfffffff0095c52e8`, `0xfffffff0095c5528` | `com.apple.keystore.absinthe` | `0xe00002c1:40` |
| 83 | `0xfffffff0095c5a98` | `com.apple.keystore.aux.auth` | `0xe00002c1:40` |
| 86 | `0xfffffff0095c7c34` | `com.apple.keystore.opts` | `0xe00002c1:40` |
| 104 | `0xfffffff0095c856c` | `com.apple.keystore.fairplay` | `0xe00002c1:40` |
| 128 | `0xfffffff0095c7920` | `com.apple.keystore.device` | `0xe00002c1:40` |
| 135 | `0xfffffff0095c8020` | `com.apple.keystore.bak` | `0xe00002c1:40` |
| 138, 139 | `0xfffffff0095c4c24`, `0xfffffff0095c7834` | `com.apple.keystore.memento` | `0xe00002c1:40` |
| 142 | `0xfffffff0095c4b34` | `com.apple.keystore.info` | `0xe00002c1:40` |
| 150 | `0xfffffff0095c8660` | `com.apple.keystore.dsme_access` | `0xe00002c1:40` |
| 159 | `0xfffffff0095c4c90` | `com.apple.keystore.icsc_srp` | `0xe00002c1:40` |
| 160 | `0xfffffff0095c6e40` | `com.apple.keystore.enable_cache_flow` | `0xe00002c1:40` |

Reading `[O]` for the code columns, `[I]` for the mechanism:

- Gate style A — the case tests the entitlement **before** decoding arguments,
  and the failure branch is `sub w24, w20, #1`, i.e. `0xe00002e2 - 0x21 =
  0xe00002c1` (`kIOReturnUnsupported`). All 40 shapes return `0x2c1`.
- Gate style B — the case decodes the shape first and only one shape reaches the
  entitlement test, which returns `0xe00002e2` (`kIOReturnNotPrivileged`).
  Selectors 19, 24, 30 use this style.

The model/error constant is shared: every case materializes `w20 = 0xe00002c2`
once in the prologue and the other codes are `add/sub` off it, which is why the
whole surface reports `0xe00002c2`-family values.

## 6. The five selectors that returned success

`[O]` in the sweep, all 40 shapes returning `0x00000000` unless noted:

| selector | case VA (t8140) | instruction count | code |
|---|---|---|---|
| 0 | `0xfffffff0095c46d8` (special path, no table entry) | — | `0x0` ×40 |
| 1 | `0xfffffff0095c6848` (`cases[0]`) | 32 | `0x0` ×40 |
| 16 | `0xfffffff0095c62b8` (`cases[15]`) | 6 | `0x0` ×40 |
| 7 | `0xfffffff0095c6acc` (`cases[6]`) | 41 | `0x0` ×3, `0x2c2` ×37 |
| 40 | `0xfffffff0095c6590` (`cases[39]`) | 41 | `0x0` ×3, `0x2c2` ×37 |

None of the five references a `com.apple.*` entitlement string directly, and
none has a dead-stub body.

### 6.1 What the five bodies do `[O]`

- **sel 16** (`0xfffffff0095c62b8`, 6 instructions) is
  `ldrh w8,[x22,#0xf0]; tbz w8,#4,0xfffffff0095c6e38`, and
  `0xfffffff0095c6e38` is `mov w24,#0; b 0xfffffff0095cbe90`. For every state
  with bit 4 of that field clear it returns success having executed nothing.
  That is the whole selector.
- **sel 7** (`0xfffffff0095c6acc`) and **sel 40** (`0xfffffff0095c6590`) gate on
  `[x19+0x28] == 1` (sel 40: `== 2`) and `[x19+0x50] == 1`; that gate is the
  source of the 37 `0xe00002c2` results. The 3 shapes that pass call the shared
  worker `0xfffffff0095c3a08(this, selector, w2, &out)`: sel 7 passes `w1 = 7`
  and sel 40 passes `w1 = 0x28`, i.e. the worker is keyed by the selector, not
  by a private constant.
- **sel 1** (`0xfffffff0095c6848`) reads `[x22+0xf3]`, and when the value is not
  5 calls `0xfffffff0095c4034(this, 1)`, then
  `0xfffffff0095b9008(this, this+0xf8)` and
  `0xfffffff0095c06e0(*(this+0xd8), [sp,#0xb0])`, then returns.
- **sel 0** (special path `0xfffffff0095c46d8`) calls `0xfffffff0095bb07c`, then
  `0xfffffff0095c435c(this)`, then makes a PAC-protected virtual call `blraa`
  through slot `+0x2c0` of the peer object with `(x1 = this, w2 = 0, x3 = 0)`.

Reading `[I]`: the two unconditional successes (0 and 16) execute no SEP key
operation — 16 is a flag test, 0 is a peer-object virtual call. Selectors 7 and
40 are argument-gated workers that returned success only on the shapes that
passed their size checks. None of the five is an unauthenticated keybag, key or
config operation.

## 7. What this does not say

- No kernel read, write, or privilege change is claimed.
- "Returns success" for selectors 0/1/16/7/40 is a statement about an
  unentitled uid-501 client reaching the top of the case block. It is not a
  statement that the SEP performed a key operation.
- The 20 dead selectors are dead **in this build and for this client type**. A
  different client type may pass a different table.

## 8. Tooling gap and the wider scan

`kctriage.py` (data-section census) and `kcinline_tables.py` (inline-switch
scan) find **disjoint** sets:

| tool | finds | AppleSEPKeyStore |
|---|---|---|
| `kctriage.py` | `IOExternalMethodDispatch(2022)` arrays in data sections | 0 tables |
| `kcinline_tables.py` | `adr xD, .` + `add` + `br` jump tables in `__text` | 169-entry table |

Whole-image result of the scan on the **flat t8140** image `[O]`: **527 inline
jump tables in 81 kexts, 18 149 table slots**. (The first edition quoted
"527 in 83 kexts, 17 783 slots" — those are the **t8110** numbers, produced by
the same tool run against the t8110 symlink; they are not the t8140 image.)
That figure is *candidates*, not attack surface: the idiom is also used for
enum→string and enum→thunk switches. Example: the two 322-entry tables in
`com.apple.iokit.IOMobileGraphicsFamily` (inline at adr `0xfffffff00a1a8a04`
and `0xfffffff00a1a928c`) are **not** selector tables — the first has 4 shared
case thunks (322→4 blocks), the second loads a `__cstring` pointer per case and
returns it, i.e. a status-code→string lookup. Both must be excluded by
inspecting the case bodies, not by the table size.

Practical rule adopted: a jump table is a selector dispatcher only when its
switch input comes from the function's second argument and its cases do real
work (multiple calls, argument decoding). Classify before auditing.

## 9. Related discrepancy in the display stack — t8110 only, not re-derived here

The first edition's display-stack cross-check (`0xfffffff009ac9bf4` "selector
13", `0xfffffff0080332d0` "the 15-entry table", `0xfffffff009aca368`
"selector 27") was computed on the **t8110** image. Those VAs do **not** land in
`IOMobileGraphicsFamily` on t8140 (they land in `AppleUSBAudio` /
`AppleHIDTransport`). The display-owner kext also differs: t8110 ships
`AppleMobileDispH14P-DCP`, t8140 ships `AppleMobileDispH17P-DCP`, and no kext
named `AppleCLCD2` exists in the flat t8140 fileset.

Only the following display facts are **reconfirmed on the flat t8140** `[O]`:

- `com.apple.iokit.IOMobileGraphicsFamily` carries exactly five
  `IOExternalMethodDispatch2022` tables: **59, 4, 3, 5, 15** entries, at
  `0xfffffff0082d4ad8`, `0xfffffff0082d5528`, `0xfffffff0082d5618`,
  `0xfffffff0082d5758`, `0xfffffff0082d5848`.
- Its 15-entry table's selector 13 is `0xfffffff00a1a71f4`
  (`structIn = 0xffffffff = kIOUCVariableStructureSize`, `scalarOut = 1`).
- Its 59-entry table's selector 27 is `0xfffffff00a1a7968`
  (`structOut = 3084 = 0x0c0c`).
- No kext in the display stack (`IODisplayPortFamily`, `IOMobileGraphicsFamily`,
  `IOMobileGraphicsFamily-DCP`) has a data-section table with ≥99 entries; the
  largest is 59. The ≥99-entry tables in the image belong to
  `AppleH16CameraInterface` (117), `IOGPUFamily` (112) and `IOSurface` (120).

The measured "t0 responders at 59..98" versus the "sel 27" label stays an open
**measurement** question `[I]`: (a) the sweep's responder set may include a
different user client for that display service, or (b) the `fuzzcoverage`
"accepted" definition (anything ≠ `0xe00002c2`) admits a class of responses the
static map does not model. The cheap discriminator is one `fuzzcoverage` block
over selectors 50..110 with the output sizes kept, then match the size sets to a
table entry. **Requires a dedicated t8140 display pass; not derived here.**

**ABI cross-check `[O]`.** The two constants `kctriage.py` and this note depend
on are confirmed against Apple's own header, `iokit/IOKit/IOUserClient.h`:

```c
const ... kIOUCVariableStructureSize = 0xffffffff;
struct IOExternalMethodDispatch { IOExternalMethodAction function; uint32_t checkScalarInputCount;
  uint32_t checkStructureInputSize; uint32_t checkScalarOutputCount; uint32_t checkStructureOutputSize; };
```

The struct is a pointer plus four `u32` = **24 bytes** (the classic stride; the
2022 variant pads four more `u32` = 40). `kIOUCVariableStructureSize` is
`0xffffffff` = `4294967295`, exactly the `structIn` decoded for selector 13 of
the t8140 15-entry table above. So the decode and the header agree; the
display-stack discrepancy is a measurement question, not a struct-layout one.

## 10. Next

1. ~~Re-run the AKS recovery on the flat t8140 image~~ — done, §2–§6 (t8140 VAs).
2. Check the reject-all trio 2, 15, 112 for a shape that gets past the checks
   (their t8140 cases are 17/14/16 instructions).
3. Classify the remaining inline switches by case-body shape on the t8140 image,
   then audit only the selector dispatchers.
4. Resolve §9 with one measured pass on the t8140 display service.
