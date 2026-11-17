# Kernel-write re-rank — advisory 149230 applied to 24A446 vs 24B119

Date: 2026-11-05
Tool: `lab/kc/kext_fix_diff.py` (prologue-prefix paired vulnerable↔fixed diff,
bounds-guard detection: new `b.hi/lo/hs/ls/cc/cs`, `brk`, `cbz/cbnz`).
A = `lab/kc/kernel-24A446.decompressed` (iOS 27.0.1, target).
B = `lab/kc/kernel-24B119.decompressed` (iOS 27.2 RC, fixed).
Never pair by VA — B kext texts are VA-shifted; pairing is by content.

## 1. Why this pass

The Mach port-table family (CVE-2026-112507) was closed as latent
(`results/verdict_ipc_port_request_24A446_2026-11-05.md`). This pass re-ranks
**every** app-reachable kernel memory-corruption bug in advisory 149230 by
diffing the actual vulnerable↔fixed code, so the ranking rests on the fix, not
on impact text.

## 2. Candidate map (advisory 149230, kernel/subsystem memory corruption)

| CVE | Title | Impact wording | Credit | Kext |
|---|---|---|---|---|
| 112468/112469/112470 | AVEVideoEncoder | app → **corrupt kernel memory**, OOB write | Hcamael, 章鱼哥@aipy | `com.apple.driver.AppleAVE2` |
| 112689 | AVEVideoEncoder | app → corrupt kernel memory, **input validation** | Franco Belman (Blackwing) | AppleAVE2 |
| 112705 | AVEVideoEncoder | app → termination, OOB write | Marco Schmitt et al. | AppleAVE2 |
| **112696** | Apple Neural Engine | app → **corrupt kernel memory**, OOB write | Jaeyeong Lee | `com.apple.driver.AppleH11ANEInterface` |
| **84494** | Apple Neural Engine | app → **write kernel memory**, OOB write | Meta Red Team X (Nik Tsytsarkin) | AppleH11ANEInterface |
| 86969 | CoreAudio | app → corrupt kernel memory, OOB write | Meta Red Team X | (not IOAudio2Family — see §4) |
| 65385 | IOKit | buffer overflow → memory corruption | Meta Red Team X | (userspace-shaped; see §4) |
| 84495 | Kernel | app → **write kernel memory**, UAF | Wang Yu | com.apple.kernel |
| 112474 | Kernel | app → **write kernel memory**, UAF | Billy Jheng, Pan Zhenpeng | com.apple.kernel |
| 112517/112516/65350/112679 | Kernel | app/attacker → corrupt kernel memory, UAF | (various) | com.apple.kernel |
| 112514 | Kernel | **attacker** → corrupt kernel memory, UAF | Marc Newlin (SkySafe) | com.apple.kernel (wireless-shaped) |
| 112476 | Kernel | app → termination, OOB **read** | Arnold Cartagena, Matt Suiche | com.apple.kernel |
| 112665 | Kernel | app → determine kernel memory layout | Will Estes | com.apple.kernel |

## 3. kext diff results — guard-gaining function pairs

| Kext | pairs with new bounds guards |
|---|---|
| `com.apple.driver.AppleH11ANEInterface` | **11** |
| `com.apple.driver.AppleAVE2` | **6** |
| `com.apple.iokit.IOHIDFamily` | 2 (only `cbz x16` null checks — not bounds) |
| `com.apple.driver.AppleJPEGDriver` | 1 (`b.hs`, small) |
| `com.apple.driver.AppleM2ScalerCSCDriver` | 1 (`cbnz`, weak) |
| `com.apple.iokit.IOAudio2Family` | 0 |
| `com.apple.driver.AppleEmbeddedAudio` | 0 |
| `com.apple.iokit.AppleARMIISAudio` | 0 |
| `com.apple.driver.ExclavesAudioKext` | 0 |
| `com.apple.iokit.IOSurface` | 0 |

**Conclusion:** the only kexts that gained *real* bounds/overflow checks are
**AppleH11ANEInterface** and **AppleAVE2**. The CoreAudio "86969" is not in any
audio kext in this KC (likely userspace `CoreAudio` / `AudioToolbox`), and
"IOKit 65385" is userspace-framework-shaped ("buffer overflow → app
termination"), so neither is a kernel write here.

### 3.1 ANE — `processInputBufferMappingInfo` (CVE 112696/84494 class)

Pair `A+0x94a68` (VA `0xfffffff0089cef88`, n277→358) → `B+0xa4a84`
(VA `0xfffffff008a0c454`, n434), ratio 0.482, **+8 guards**.
Function name recovered from its log format string
`0xfffffff00744c6a5 = "processInputBufferMappingInfo"`; it logs
`Input %d - Symbol:%s SymbolIndex:%u UsageType:%u SurfaceId:%u BufferIndex:%d`
(`0xfffffff007472885`) and
`Input IOSurface for surface-Id: %d is nullptr` (`0xfffffff007472903`).

The fix (B), immediately before the count is used as an array index:

```
B 0xfffffff008a0c4f8  ldr  w19, [x10]        ; count  = obj[.. +0x204]
B 0xfffffff008a0c4fc  ldr  w8,  [x22, #0x48] ; capacity
B 0xfffffff008a0c500  cmp  w19, w8
B 0xfffffff008a0c504  b.hs #error            ; <-- A446 LACKS this check
```
A446 (`0xfffffff0089cf050`) reads the same count as `w22` and immediately
indexes `[x21+0x40]` (`lsl x22,#9`, stride 0x200) and `[x21+0x20]`
(`lsl x22,#4`) with **no** capacity comparison. → OOB access steered by the
input-buffer count.

### 3.2 ANE — integer-overflow gap guarding a store (`A+0x60850`)

Pair `A+0x60850` (VA `0xfffffff00899ad70`, n282) → `B+0x44b54`
(VA `0xfffffff0089ac524`, n285), ratio 0.882, Δlen=3.

A446:
```
ldr  x11, [x19, #0x18]     ; offset
cmp  x11, x8 ;  b.hi error
mov  w12, w10
add  x12, x12, x8          ; size  = capacity + size  (NO overflow check)
ldr  x13, [x19, #0x28]     ; region base
add  x13, x13, x11         ; base + offset           (NO overflow check)
cmp  x12, x13 ;  b.ls store
stp  x8, x9, [x20, #0x70]  ; accept (size, buf)
```
B119 adds, before the store:
```
adds x12, x12, x8 ;  b.lo next     ; reject size add overflow
cmn  x11, x13     ;  b.hs error    ; reject base+offset overflow
add  x13, x13, x11
cmp  x12, x13     ;  b.hi error
stp  x8, x9, [x20, #0x70]
```
A446 accepts an overflowing `(size, offset)` pair, which a later consumer uses
to bound a buffer → OOB. Same *shape* as the AVE gap (validate then trust).

### 3.3 AVE — `AVE_Client_CheckInfo` (CVE 112468–112470/112689/112705)

Pair `A+0x706bc` (VA `0xfffffff00842a98c`) → `B+0x709c8`
(VA `0xfffffff008453338`), +10 guards. A446 already range-checks
`[pInfo+0x64]`/`[pInfo+0x68] ∈ [1,2]`; B adds further range checks on the
session-config structure. Reached via VideoToolbox (`mediatoolboxd`), **not** a
direct app userclient.

## 4. Reachability

- **ANE is directly app-openable:** `H1xANELoadBalancer` / `H11ANEIn` opens
  type 1 from uid 501 with no entitlement (prior device work, `tracks_abc`),
  dispatch table `0xfffffff007dcf878` (11 active selectors). This is the only
  advisory target that is a raw app-openable userclient.
- **But the guard-gaining ANE functions are internal:** BFS over the direct
  `bl` graph (`bl_callers_24A446.json`) from `A+0x94a68` and `A+0x60850` never
  reaches a dispatch handler (0xfffffff008a037a4..0x8a044a0) — the chain ends at
  indirect (vtable/workloop) calls. So the window is real, but the static path
  from a selector to it is not resolved; it almost certainly requires submitting
  a real ANE request (model + input buffers), not just a raw selector.
- **AVE** is reached through `VTCompressionSession` → the VideoToolbox daemon.

## 5. Ranked recommendation

1. **AppleH11ANEInterface** — best semantics (raw app-openable userclient,
   advisory explicitly "an app … write kernel memory", two concrete
   validation-gap fixes pinned). Blocker: reaching the request-submission path.
2. **AppleAVE2** — concrete validator gap, but behind the VT daemon.
3. **Kernel UAFs 84495 / 112474** ("an app … write kernel memory") — strongest
   *primitive class* (UAF→write) but not localizable by this guard-diff (UAF
   fixes are refcount/lifetime changes, not added branches).
4. Everything else: 0 real bounds checks (noise/userspace/DoS-only).

## 6. Reproduction

```sh
cd lab/kc
python3 kext_fix_diff.py com.apple.driver.AppleH11ANEInterface --top 30
python3 kext_fix_diff.py com.apple.driver.AppleAVE2 --top 40
```
Evidence: this file; `lab/kc/kext_fix_diff.py`;
`results/ane_selector_map_24A446.txt`.
