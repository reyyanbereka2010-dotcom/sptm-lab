# jsc27/macos — JavaScriptCore and kernel surface on macOS 27.2.1 (26B131), arm64e

Started 2026-12-09. This is the macOS counterpart of the iOS lane in
`../README.md`. It reuses `../diff_jsc.py` and `../jsc_refs.py` unchanged, pins
the host JavaScriptCore, measures the host executable-memory rights, and
cross-checks one kernel claim that already exists in this repo
(`au_research/appleusbserial_sel1_output_record_oobwrite_26A5421a`).

Host-only work. No iPhone was touched, no `sudo`, no USB provider was opened.

## Target pin

| Fact | Value | Source |
|---|---|---|
| Host OS | macOS 27.2.1, build `26B131`, Darwin 27.2.0 | `sw_vers` **`[O]`** |
| Host model | `Mac17,2`, arm64e capable (`hw.optional.arm64` = 1) | `sysctl -n hw.model` **`[O]`** |
| Shared cache | `/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e` | `ipsw dyld info` **`[O]`** |
| Cache shape | 753,664 B main file; 84 files in the directory, 2.4 GB total; `ipsw dyld info` reports 81 subcaches and 4,115 images, platform macOS, OS 27.2 | same **`[O]`** |
| Image in cache | `/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/JavaScriptCore` | `ipsw dyld extract` **`[O]`** |
| Extracted image | `/tmp/jscMac26B131/JavaScriptCore`, 51,728,768 B | `ls -l` **`[O]`** |
| JavaScriptCore `LC_UUID` | `C083204E-71DA-3BC5-AFF4-524B5EAFF741` | `otool -l`, `diff_jsc.py` **`[O]`** |
| WebKit version | `625.2.8.11.9` | `ipsw dyld webkit` **`[O]`** |
| `__TEXT,__text` base | `0x1a0405450` | `diff_jsc.py` **`[O]`** |
| Defined text symbols | 33,583 (42 duplicate names) | same **`[O]`** |
| Kernel | xnu-13432.41.4~25, `LC_UUID` `BC96942D-D62B-C461-96A4-CF0441A1641A` | `ipsw kernel version`, `otool -l` **`[O]`** |
| Kernelcache | `/System/Volumes/Preboot/75B84E82-.../boot/D4CD8EA6.../System/Library/Caches/com.apple.kernelcaches/kernelcache`, 33,986,859 B | `ls -lh` **`[O]`** |

`/System/Library/dyld/` does not exist on this host — `ls` returns *No such file
or directory* **`[O]`**. The live cache is the Preboot copy above. Its outer
container is an extra DER SEQUENCE around the usual IMG4, so `ipsw kernel
version` on the raw file fails with *invalid magic number in record at byte
0x0*; `ipsw kernel dec` reads it correctly and yields a 122 MB Mach-O **`[O]`**.

The iOS images used for comparison are the ones the parent lane already
extracted: `24A446` (`491B0C39-BD9E-38D5-8E0B-99717AC3531B`, text base
`0x19a43f3b0`, 34,044 symbols) and `24B156`
(`55C01032-FF55-34C8-84B0-9C44C130EE62`, text base `0x19a5e13b0`, 34,278
symbols) **`[O]`**.

## Cross-platform diff

Three runs of `diff_jsc.py`, each over the same hash method (function extent,
name as the key):

| Pair | Common | Changed | Added | Removed |
|---|---:|---:|---:|---:|
| macOS `26B131` vs iOS `24A446` | 32,516 | 7,276 | 1,484 | 1,025 |
| macOS `26B131` vs iOS `24B156` | 33,004 | **6,454** | 1,230 | 537 |
| iOS `24A446` vs iOS `24B156` (control) | 33,580 | **3,343** | 654 | 420 |

All counts in the table are `[O]`; they are printed by the three summaries
under `out/`.

**A macOS-vs-iOS count is not a patch list `[O]`.** The control run holds the
platform constant and moves one iOS build; it changes 3,343 names. The
cross-platform run moves the platform and keeps WebKit one minor release apart
(`625.2.8.11.9` on macOS, `625.2.8.10.7` on iOS `24B156`), and changes 6,454.
The extra count is not evidence of extra fixes.

`set_overlap.py` measures the floor. Of the 32,411 names present in all three
images, 29,082 hash identically in both iOS builds — no 27.2 source change
touched them — and 4,372 of those 29,082 (15.0%) still hash differently on
macOS **`[O]`**. That 4,372 is 67.7% of the 6,454-name cross-platform count, so
at most a third of that count can even in principle be a patch. Of the 3,329
names that really did change between the iOS builds, macOS differs on 2,889
(86.8%) when compared with the old build and 1,945 (58.4%) when compared with
the new one **`[O]`**.

The churn is dominated by platform compilation, not by security work: the same
functions, same names, different code. The parent lane's own finding — that the
`WTF::PtrTag` enum is renumbered between builds and drags every tag-bearing
symbol with it — applies inside the macOS count as well `[I]`.

## The seven invariant strings, cross-checked

`string_crosscheck.py` tests every string in `invariant_strings.txt` against
three images. The iOS lane calls seven of the 1,218 new strings invariant
assertions; `../out/strings_added.tsv` holds ten strings in those families —
seven that resolve into `B3::Air::validate` (`&arg >= …`, `&arg <= …`,
the two `elementByteSize(…simdInfo().lane)` bounds, `inst.args()[2].isImm()`,
`inst.args()[2].asTrustedImm32().m_value < 64`, `… < 32`), two that resolve into
`DFG::Validate::validate`, and the `WTF::Vector<…TupleData…>::growImpl` template
name the iOS lane kept as a control. All ten were tested, which covers the seven
under either grouping. The parent README's table lists five rows and
`strings_added.tsv` holds seven Air-family strings, so the exact membership of
its five is not recoverable from the parent text **`[O]`**; the verdict below
does not depend on it. Results
(`out/invariant_strings_crosscheck.tsv`):

| Image | Present | Absent |
|---|---:|---:|
| macOS `26B131` | 10 | 0 |
| iOS `24A446` | 0 | 10 |
| iOS `24B156` | 10 | 0 |

All ten are `[O]`. On macOS they resolve into exactly the same functions as on
iOS `24B156`:

| String group | macOS `26B131` | iOS `24B156` |
|---|---|---|
| seven `B3::Air::validate` assertions | `JSC::B3::Air::validate` @ `0x1a1759104` | @ `0x19ba46968` |
| `&arg >= …` / `&arg <= …` | same, plus its `ScopedLambdaRefFunctor` @ `0x1a175b408` | same shape @ `0x19ba48c6c` |
| two `tupleOffset` assertions | `JSC::DFG::(anonymous namespace)::Validate::validate` @ `0x1a26f3308` | @ `0x19c8c4328` |
| `Vector<TupleData>::growImpl` (control) | `JSC::DFG::Graph::allocateTupleSlots` @ `0x1a19626b8` | @ `0x19bb6d5dc` |

**Verdict: the iOS negative result is not a platform artefact `[O]` for the
presence part, `[I]` for the reachability part.** The macOS 27.2.1 image
already contains all ten strings of those families, including the seven that are
new in iOS 27.2.1, in the same two validators, with the same control string in
the same allocator.
The additions are platform-independent trunk work that landed before the macOS
cut. That the two validators are gated by `Options::validateGraphs()` is carried
over from the iOS lane and stays `[I]`: `jsc_refs.py` finds no `adrp`+`add`
reference to either function, so the call site cannot be resolved with this
tool, and no macOS caller was read.

## Executable-memory surface (macOS counterpart of `JBApp/JitProbe.swift`)

`jit_probe.c`, built twice from one source: once linker-signed (the default for
any arm64 binary; a truly unsigned binary cannot run on Apple silicon), once
with `codesign --options runtime`. Page size is 16,384 B and
`pthread_jit_write_protect_supported_np()` returns **1** in both runs `[O]`.

| Case | linker-signed | hardened runtime |
|---|---|---|
| `mmap RWX`, no `MAP_JIT` | fail, `EACCES` (13) | fail, `EACCES` (13) |
| `mmap RW`, `MAP_JIT` | ok | fail, `EINVAL` (22) |
| `mmap RWX`, `MAP_JIT` | ok | fail, `EINVAL` (22) |
| `mmap RW` then `mprotect` RX | ok | ok |
| `mmap RW` then `mprotect` RWX | fail, `EACCES` (13) | fail, `EACCES` (13) |
| `mmap RW`, `MAP_JIT\|MAP_NORESERVE` | ok | fail, `EINVAL` (22) |
| `mprotect` RX then **call** the page | returned 7 | **SIGKILL** (status 137) |

Every cell is `[O]`. Reading:

- The `EINVAL` on `MAP_JIT` under `--options runtime` is the entitlement gate:
  the hardened runtime refuses `MAP_JIT` without
  `com.apple.security.cs.allow-jit` **`[I]`**, consistent with the observed
  errno and with the entitlements that WebContent carries (below).
- W^X is enforced for the plain case at the mapping level: RWX without
  `MAP_JIT` is denied, and an RW mapping cannot be re-protected RWX. It is not
  enforced at the `mprotect RW→RX` step, which succeeds in both builds.
- Under the hardened runtime the protection change still succeeds but the first
  fetch is fatal: the process dies with SIGKILL, and
  `~/Library/Logs/DiagnosticReports/jit_hardened-2026-12-09-154911.ips` records
  `EXC_BAD_ACCESS`, `"signal":"SIGKILL (Code Signature Invalid)"`,
  `"namespace":"CODESIGNING"`, `"indicator":"Invalid Page"`, faulting address
  `0x1028dc000` — the page that had just been made RX **`[O]`**. So on this host
  the hardened runtime blocks the fetch, not the `mprotect`.
- This differs from the iOS question the device probe asks. On iOS an
  unentitled app is expected to be refused at the mapping step; that is the
  behaviour `JBApp/JitProbe.swift` measures, and it is **not** measured here.

Entitlements, item by item:

- JavaScriptCore itself has no on-disk binary to sign-check. `Versions/A`
  contains only `Helpers`, `Resources` and `_CodeSignature` **`[O]`**, so
  `codesign -d --entitlements :- …/Versions/A/JavaScriptCore` answers *No such
  file or directory* **`[O]`**. Its entitlements are not observable from the
  cache image, and none are claimed here.
- The process shape that does host JSC is observable. A
  `com.apple.WebKit.WebContent` instance is running (pids 26127, 36889 at
  measurement time) **`[O]`**, and its signed entitlements include
  `com.apple.security.cs.allow-jit`, `com.apple.security.cs.jit-write-allowlist`,
  `com.apple.security.cs.single-jit`, `com.apple.private.verified-jit`,
  `com.apple.developer.hardened-process` and
  `com.apple.security.fatal-exceptions = [jit]` **`[O]`**. That is exactly the
  entitlement set a JIT needs, and it is what an unentitled binary lacks.
- SIP: `csrutil status` reports *unknown (Custom Configuration)* with
  `Debugging Restrictions: disabled`, `Kext Signing: enabled`,
  `Filesystem Protections: enabled` **`[O]`**. `kern.secure_kernel` is `0`
  **`[O]`**. No conclusion is drawn from either value; they are recorded
  because a later run must not assume stock SIP.

## Kernel survey (reduced per the operator addendum)

The original brief asked for a broad kext sweep. The addendum replaced it with
the AppleUSBSerial question, so only the identifiers needed to answer "does this
kernel contain SPTM, and what is the macOS analogue of the DART/GMMU work" were
collected.

- SPTM is present in the binary. The decompressed kernel has a `__DATA_SPTM`
  segment at `0xfffffe0008ad8000`, vmsize `0x74000` **`[O]`**, and carries
  `SPTM (Secure Page Table Monitor)`, `SPTM load address: %p`,
  `SPTM version: %.256s`, `sptm_get_paddr_type`, `sptm_paddr_is_last_mapping`
  and 47 other lines (52 distinct `SPTM`/`sptm` strings in total) **`[O]`**.
- SPTM ran on this boot. `sysctl -a` exposes
  `kern.sptm.boot_timestamps.{sptm_init, sk_bootstrap, sk_complete,
  txm_bootstrap, txm_complete, xnu_bootstrap}` with non-zero values
  (`sptm_init` = 146410905, `xnu_bootstrap` = 156126751) **`[O]`**. The
  ordering places the monitor's init before XNU's bootstrap **`[I]`**.
- `com.apple.driver.AppleT8110DART` (1) is in the kernel and **loaded** on this
  Mac: `kmutil showloaded` reports it at `0xfffffe000779b080`, UUID
  `8CBBC3AA-A0DD-328E-B3F9-1C888FB4B59C` **`[O]`**. `IODARTFamily`,
  `AudioSharedDARTMapperProxy`, `AppleJPEGDriver` 8.1.8 and `IOSurface` 403.1
  are present and loaded as well **`[O]`**. The DART kext identifier is the same
  one the iOS DART page-retyping work in the parent `README.md` names; this
  sweep establishes presence, not shared code and not a shared defect.
- `GMMU` appears only as `GM_GMMU_GIF`, `GM_GMMU_NTLB`, `GM_GMMU_TWC` **`[O]`**
  — GPU firmware identifiers, not a kernel class. No `GMMU` class exists in
  this kernel as far as a string survey can tell **`[I]`**.
- 397 kexts are in the kernelcache **`[O]`** (`ipsw kernel kexts | wc -l`).

No vulnerability claim is made or implied by any of this.

## AppleUSBSerial one-byte over-run (cross-check)

Scope: reconcile the operator's statement that the write is one byte with the
lane's own draft, and check whether the missing clamp survives into `26B131`.
Nothing under `au_research/` was modified, no probe was built or run, and no USB
provider exists on this host (`ioreg` reports `AppleUSBACMData`=0 and
`AppleUSBSerial`=0 instances **`[O]`**).

### A. Write length: what the code permits

`[O]`, from the draft's inline disassembly of `26A5421a` (lines 62–104) and from
the same instructions re-read on `26B131` (section B). The chain is:

1. `submit_length` is `scalarInput[1]`, loaded into `w27` with no masking:
   `ldr x8,[x20,#0x20]` / `ldr w27,[x8,#0x8]` (draft lines 67–68; host
   `0xfffffe000a323408`).
2. The only upper bound is free space in the transmit ring:
   `sub w9,w8,w9` / `bic w9,w25,w9` / `cmp w9,w27` / `b.lo fail` (draft lines
   74–78; host `0xfffffe000a32346c`–`0xfffffe000a32347c`). With a `0x10000`
   ring and mask `w25` = `0xffff`, that bound is `0xffff`, not `0x4000`.
3. The first chunk is reduced only for ring wrap:
   `and w22,w8,w25` / `sub w8,w28,w22` / `cmp w27,w8` / `csel w21,w27,w8,lo`
   (draft lines 84–87; host `0xfffffe000a323480`–`0xfffffe000a32348c`).
4. `mov x2,x21` / `bl _memmove` (draft lines 102–103; host
   `0xfffffe000a323504`/`0xfffffe000a323508`).

So the length is user-controlled, is clamped only to the ring, and the copy
length is `min(submit_length, distance_to_ring_end)`. With the `0x10000` ring the
draft's probe mapped, the largest copy the code can produce is `0xffff` bytes
into a `0x4000` record, i.e. **at most `0xbfff` bytes past the record `[I]`**
(bounded by the `bic`-computed free space; the arithmetic is mine, the
instructions are `[O]`).

**The draft contradicts a one-byte claim, and the discrepancy is recorded here
rather than edited there.** `REPORT_DRAFT.md` line 11–14 reads: *"An
unprivileged uid 501 client can therefore submit `0x8000` bytes. The kernel
copies attacker-controlled bytes from the mapped transmit ring into a
`0x4000`-byte output record and continues for another `0x4000` bytes into the
following kernel allocation."* Its dynamic proof (lines 143–156) is a
`submit=0x8000` call that changed two quadwords of the adjacent record. A
one-byte write is the **minimal witness** of this bug (`submit_length` =
`0x4001`), not its maximum and not what the draft demonstrated. If the operator
means a different site, it is not this selector — every instruction between the
`csel` and the `_memmove` was read, and none of them writes a single byte.

### B. Host build `26B131`: the clamp is still absent

The kext is `com.apple.driver.usb.serial` 6.0.0, `LC_UUID`
`3F0A3F62-1968-3FA3-ABA4-D6337DBCDB51`, extracted from the host kernelcache and
confirmed **loaded** by `kmutil showloaded` at `0xfffffe00078b5250` — the same
address the extracted Mach-O's `__TEXT` segment carries **`[O]`**. So the code
below is the code this machine runs.

| Site | `26A5421a` (draft) | `26B131` (this host) |
|---|---|---|
| `externalMethod` | `0xfffffe000a20e304` | `0xfffffe000a323328` |
| submit length load | `0xfffffe000a20e3e0` | `0xfffffe000a323408` |
| ring-space check | `0xfffffe000a20e450` | `0xfffffe000a323478` |
| wrap `csel` | `0xfffffe000a20e464` | `0xfffffe000a32348c` |
| `_memmove` sink | `0xfffffe000a20e4e0` | `0xfffffe000a323508` |
| safe sibling clamp | `0xfffffe000a20f854` | `0xfffffe000a324898` |
| sibling `_memmove` | `0xfffffe000a20f8e4` | `0xfffffe000a324928` |
| `_PAGE_SHIFT_CONST` GOT | `0xfffffe00083acfd8` | `0xfffffe0008418ca0` |

All host addresses are kernel virtual addresses in build `26B131`, read from the
extracted kext; the `26A5421a` column is the draft's own table **`[O]`**.

Selector 1, host `26B131`, the four instructions that matter:

```text
fffffe000a323488  7f 03 08 6b   cmp  w27, w8        ; submit vs ring-wrap distance
fffffe000a32348c  75 33 88 1a   csel w21, w27, w8, lo
fffffe000a323504  e2 03 15 aa   mov  x2, x21        ; length
fffffe000a323508  7c 07 00 94   bl   0xfffffe000a3252f8 ; _memmove stub
```

Between `0xfffffe000a32348c` and `0xfffffe000a323508` the only work is a
refcount decrement on the record pool, the pool index bump, the virtual
`getBytesNoCopy` call, and the source pointer computation. **No instruction
compares `w21` with `0x4000`** `[O]` — every instruction in that window was
read.

The safe sibling still has the clamp, with the same shape and a different GOT
slot:

```text
fffffe000a324880  a8 07 ff 90   adrp x8, 0xfffffe0008418000
fffffe000a324884  08 51 46 f9   ldr  x8, [x8, #0xca0]   ; _PAGE_SHIFT_CONST
fffffe000a324894  28 21 c8 1a   lsl  w8, w9, w8          ; PAGE_SIZE
fffffe000a324898  df 02 08 6b   cmp  w22, w8             ; request vs capacity
fffffe000a32489c  da 32 88 1a   csel w26, w22, w8, lo    ; min
fffffe000a324924  e2 03 1a aa   mov  x2, x26
fffffe000a324928  74 02 00 94   bl   0xfffffe000a3252f8     ; _memmove stub
```

`otool -Iv` resolves `0xfffffe0008418ca0` to `_PAGE_SHIFT_CONST` **`[O]`**, and
the host page size is `0x4000` **`[O]`**. The record pool is eight buffers
created with `options=2` and capacity `1 << _PAGE_SHIFT_CONST`
(`0xfffffe000a323f4c` `mov w21,#0x7`; `0xfffffe000a323f5c`–`0xfffffe000a323f64`
load and shift the page constant; `0xfffffe000a323f80` `mov w1,#0x2`), so each
record is `0x4000` bytes **`[I]`** from the page size, matching the draft's
DTrace observation on `26A5421a`.

**Answer: unfixed on `26B131` `[O]`.** The shipping build this machine runs
still checks the submit length against the ring only, and the sibling still
carries the destination clamp the selector path lacks. The code is not
byte-identical to `26A5421a` — the whole kext moved and the GOT offset changed
from `0xfd8` to `0xca0` — but the missing comparison is still missing.

One input is not verified: the ring size on `26B131`. The ring capacity is
`1 << (byte at ring+0x109)`, a value stored by `allocResources` from its caller
**`[O]`**; the draft's probe mapped `0x10000` on `26A5421a`, and the same value
on `26B131` is `[I]`. If the ring were `0x4000` the over-run would vanish, so a
provider-attached run is still the only way to close this.

### C. What a single byte past a `0x4000` record can reach

Mechanically `[I]`: the destination is the bytes pointer of an
`IOBufferMemoryDescriptor` whose backing is one page-sized allocation, and the
pool is eight such allocations. A one-byte linear over-run lands on the first
byte of whatever the allocator placed at the next address — with this driver's
own pool that is, in the draft's observed layout, the first byte of the next
output record's backing store. From that position a single byte can change the
low byte of the neighbour's first qword and nothing else: it cannot reach the
neighbour's second page, cannot cross into a different zone, and cannot touch
the record's own metadata, which sits before the bytes pointer. The draft's
demonstrated `0x8000` submit reaches `0x4000` bytes into that neighbour
instead, which is a different class of primitive — whole-qword control over a
live allocation rather than a one-byte low-byte change. The impact scoping in
the draft assumes the wide case.

## Reproduce

Run from the repo root.

```sh
# 0. host facts
sw_vers; sysctl -n hw.model hw.optional.arm64 kern.osversion kern.secure_kernel
csrutil status
ls -lh /System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/
/opt/homebrew/bin/ipsw dyld info \
  /System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e | head -20
/opt/homebrew/bin/ipsw dyld webkit \
  /System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e

# 1. extract the host JavaScriptCore (the bare name is ambiguous: the cache also
#    holds the iOSSupport copy, so the full image path is required)
mkdir -p /tmp/jscMac26B131
/opt/homebrew/bin/ipsw dyld extract \
  /System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e \
  /System/Library/Frameworks/JavaScriptCore.framework/Versions/A/JavaScriptCore \
  -o /tmp/jscMac26B131 --force

# 2. cross-platform diffs
python3 jsc27/diff_jsc.py diff /tmp/jscMac26B131/JavaScriptCore /tmp/jsc24A446/JavaScriptCore \
  -o jsc27/macos/out/mac_vs_ios24A446
python3 jsc27/diff_jsc.py diff /tmp/jscMac26B131/JavaScriptCore /tmp/jsc24B156/JavaScriptCore \
  -o jsc27/macos/out/mac_vs_ios24B156
python3 jsc27/diff_jsc.py diff /tmp/jsc24A446/JavaScriptCore /tmp/jsc24B156/JavaScriptCore \
  -o jsc27/macos/out/ios_24A446_vs_24B156

# 3. churn floor and the invariant-string table
python3 jsc27/macos/set_overlap.py /tmp/jscMac26B131/JavaScriptCore \
  /tmp/jsc24A446/JavaScriptCore /tmp/jsc24B156/JavaScriptCore \
  -o jsc27/macos/out/set_overlap.txt
python3 jsc27/macos/string_crosscheck.py jsc27/macos/invariant_strings.txt \
  /tmp/jscMac26B131/JavaScriptCore /tmp/jsc24A446/JavaScriptCore /tmp/jsc24B156/JavaScriptCore \
  -o jsc27/macos/out/invariant_strings_crosscheck.tsv

# 4. executable-memory rights, plain and hardened
cc -O1 -Wall -o /tmp/jit_plain jsc27/macos/jit_probe.c
cp /tmp/jit_plain /tmp/jit_hardened
codesign -s - --options runtime --force /tmp/jit_hardened
/tmp/jit_plain --exec
/tmp/jit_hardened --exec    # dies with SIGKILL at the call, by design
codesign -d --entitlements :- \
  /System/Library/Frameworks/WebKit.framework/Versions/A/XPCServices/com.apple.WebKit.WebContent.xpc/Contents/MacOS/com.apple.WebKit.WebContent

# 5. kernel: decompress, list, extract, disassemble
KC=$(ls /System/Volumes/Preboot/*/boot/*/System/Library/Caches/com.apple.kernelcaches/kernelcache | head -1)
/opt/homebrew/bin/ipsw kernel dec "$KC" -o /tmp/kc26B131/kc.raw
K=/tmp/kc26B131/kc.raw/kernelcache.decompressed
/opt/homebrew/bin/ipsw kernel version "$K"
/opt/homebrew/bin/ipsw kernel kexts "$K" | grep -E 'usb.serial|T8110DART|JPEG|IOSurface'
/opt/homebrew/bin/ipsw kernel extract "$K" com.apple.driver.usb.serial -o /tmp/kc26B131/kext --force
X=/tmp/kc26B131/kext/com.apple.driver.usb.serial
kmutil showloaded | grep -E 'usb.serial|T8110DART'
otool -Iv "$X" | grep _PAGE_SHIFT_CONST
xcrun llvm-objdump -d --macho "$X" > /tmp/kc26B131/usb_serial.dis
#    then read externalMethod at 0xfffffe000a323328 .. 0xfffffe000a323a0c and
#    enqueueData at 0xfffffe000a324830, with
#    nm -n "$X" | grep -E 'externalMethod|enqueueData'
```

## What is proven, and what is not

Proven, `[O]`: the identity table; the three diff counts; the presence of all
ten strings of the assertion families in macOS `26B131` (the seven included)
and their absence in iOS `24A446`; every
errno and the SIGKILL in the rights table; the SPTM segment, strings and boot
timestamps; the loaded DART/JPEG/IOSurface kexts; the absent selector-1 clamp
and the present sibling clamp on `26B131`, down to instruction bytes.

Not proven, `[I]` or open:

- Reachability of the two validators, and the `Options::validateGraphs()` gate.
  No macOS call site was resolved.
- The ring size on `26B131`, and therefore the exact maximum over-run. No
  provider is attached, so no selector call was made.
- That the macOS kernel and the iOS kernel share DART page-retype code. Only
  the kext identifier and the loaded state were compared.
- Whether a one-byte write is a real second site. Nothing in this selector
  supports it; the draft's own evidence is a `0x4000`-byte over-run.

Blocked, with the blocker named:

- `au_research/.../evidence/enqueueData_current.dis` does not exist. The
  directory holds `dtrace.log`, `environment.txt`, `ioreg_AppleUSBACMData.txt`
  and `probe.log` only, although that lane's `README.md` lines 12–14 cite the
  file as the authoritative disassembly **`[O]`**. Section A therefore rests on
  `REPORT_DRAFT.md`'s inline listing plus the host re-read, not on that file.
- `au_research/.../persistence/` is empty, although `PERSISTENCE.md` says
  *"The attached `persistence/*.dis` files contain the complete relevant
  routines"* **`[O]`**. The `25G72` and `26A5378n` rows cannot be re-checked
  here.
- JSC's own entitlements are not extractable from the shared cache, and no
  entitlement dump of the running WebContent process was taken; its binary's
  signed entitlements are used instead.
- No iOS-side JIT measurement was made; this is host-only work.
