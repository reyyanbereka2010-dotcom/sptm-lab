# decmpfs descriptor-array pointer groom — three-arm campaign, UNSTABLE verdict (2026-11-27)

**Date:** 2026-11-27
**Device:** MiPhone, iPhone14,6 (A15), iOS 27.0.1 / `24A446`, helper `com.sptm-lab.SPBYHelper2`,
uid/euid/gid `501/501/501`. Transport: USB `iproxy 2224 2224` + `lab.spby_remote`.
**Goal:** turn the proven decmpfs `chunked-produce0-one` disclosure channel
(100 % reliable as a channel — every read returns a 131072-byte buffer whose first
64 KiB carries stale kernel-side content) into a *stable* kernel-pointer leak by
steering which pages the read path recycles.

## 0. Tooling corrections made en route [O]

1. **The LP64 OOL descriptor layout was wrong in the existing `buildOolMsg`**
   (and would have been in the new code without this check). Per
   `xnu-12377.121.6/osfmk/mach/message.h` (`mach_msg_ool_descriptor_t`,
   `__LP64__`, 16 bytes):

   ```
   +0x00  address (void*, 8 B)
   +0x08  flags u32: byte8 = deallocate, byte9 = copy, byte10 = pad1, byte11 = type
   +0x0C  size (mach_msg_size_t, 4 B)
   ```

   The old builder wrote `size` at +8 and flags at +12 — swapped. Every send
   failed with `0x1000000f` = `MACH_SEND_INVALID_TYPE`
   (`message.h:1388`). With the layout fixed, sends succeed 24/24 and 256/256.
   **Consequence: the `groom-ool` mode in the previously installed helper never
   sent a single message successfully — its prior "results" (if any were read)
   measured nothing.** This is the fourth premise failure recorded in this
   campaign's history (MADV_DONTNEED, NumberOfTemporalLayers, connectx x0,
   ool-descriptor layout).

   The port-descriptor layout (`name`, `pad1`, `pad2:16 | disposition:8 | type:8`,
   used by `buildPortMsg` with `19 << 16`) is CONFIRMED WORKING on this build —
   16/16 and 256/256 kmsgs queued.

2. **Classifier scope limitation:** `lab/kc/leak_classify.py` flags kernel VAs at
   `>= 0xfffffff000000000`. Real kheap pointers observed this session sit at
   `0xfffffffc0150c007`, `0xfffffffd640179c0`, `0xfffffffe00480000` — BELOW the
   threshold, bucketed as `other`. The classifier under-reports kernel-range
   disclosures on this build. Next classifier revision needs the T8110 iOS 27
   heap/physmap windows (`0xfffffffc…0xfffffffe…`) added as kernel buckets.

3. **Source-tree drift:** the repo `JBApp` tree does not compile (`SSHServer.swift`
   references `DnnotifyRace`, `PtmxKqueueRace`, `IokMapperProbe`, `AVEHEVCProbe`,
   `spby_shading_112611`, `groomPipeSweep`, `groomOolSweep` — none present in the
   repo copies; the socksweep/cmsgsweep sources of 2026-11-27 are absent entirely).
   The live tree is `~/sptm-resources/JBApp` (+ its own `SPBYHelper.xcodeproj`);
   the working build/install loop used this session:
   `xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper -configuration
   Release -destination 'id=<UDID>' -derivedDataPath build/dd_ool build` →
   `ideviceinstaller -u <UDID> install …/VTDraw.app` →
   `devicectl device process launch --device <UDID> com.sptm-lab.SPBYHelper2`.

## 1. Arms run (all journaled, no flash/update/restore, no reboot)

| arm | mechanism | rounds | sends | kernel-range qwords/run | verdict |
|---|---|---:|---|---|---|
| `groom-ports 8` (existing helper) | 16 × 5440-port-descriptor kmsgs (kernel-pointer-dense kmsg bodies) + 12 × 64 KiB xattr fill spray | 8 | 16/16 ×8 | 1, 0, 8, 2, 4, 0, 4, 0 | UNSTABLE |
| `groom-ooldesc 8` (v1: 24 holders, 2600 × 256 B physical-copy descs, 41.6 KB kmsg) | in-flight kmsg descriptor array = kernel-rewritten kernel VAs at 16-byte stride | 8 | 24/24 ×8 | 0, 7, 0, 603, 0, 0, 2, 0 | UNSTABLE |
| `groom-ooldesc 6` (v2: 256 holders ≈ 10.6 MB kmsg pages/round, 16 B payloads) | same, with the free-list burst raised 10× | 6 | 256/256 ×6 | 0, 0, 73, 1, 0, 0 | UNSTABLE |

Device-visible kernel residue across the three arms (real kernel memory, none
stable):

- `groom-ports` r3: **eight identical `0xfffffffe00480000`** qwords (physmap-range
  value repeated at scattered offsets — a kernel object holding 8 refs to one
  address).
- `groom-ports` r5: `0xfffffff007d1801f` (KC-range pointer) plus
  `0xfffffffd640179c0` / `0xfffffffc24001ba0` / `0xfffffffc0150c007` (kheap-range).
- `groom-ooldesc` v1 r4: **603 consecutive `0xffffffffffffffff` qwords starting
  exactly at +0x8000** (8 KiB-aligned all-ones page structure).
- `groom-ooldesc` v2 r3: 73-qword cluster at +0x86c8..+0x8a18 — `-1` sentinels at
  0x40-byte stride plus `0xffffffff00000004` — a structured kernel table.

## 2. The intended payload never landed [O]

The v1/v2 payload is the in-flight kmsg descriptor array
(`{kernel VA, flags=0x01000000, size=0x100}` × 2600 at 16-byte stride). A landed
array is detectable by exact signature. A scan of all 14 buffers for runs of
≥ 4 consecutive `{any, 0x01000000, 0x00000100}` 16-byte records found **zero
descriptor-signature runs in every buffer**. The freed kmsg pages are not being
recycled into the disclosure slot even at a 10.6 MB/round burst.

## 3. Cross-run stability [O — the deciding metric]

```
groom-ports 8 : stable(offset,value) pairs = 1  (+0xb030 = 0xffffffff00000001, 2/8 runs)
                stable kernel offsets = []           VERDICT: UNSTABLE-DISCLOSURE
groom-ooldesc 8: stable kernel offsets = [], union 612, per-run [0,7,0,603,0,0,2,0]
                                                     VERDICT: UNSTABLE-DISCLOSURE
groom-ooldesc 6: stable kernel offsets = [], union 74,  per-run [0,0,73,1,0,0]
                                                     VERDICT: UNSTABLE-DISCLOSURE
```

Pulled buffers: `/tmp/gp8/`, `/tmp/god8/`, `/tmp/god6/` (host), and on device
`Documents/decmpfs_reads/groom_{ports,ooldesc}_r*.bin`.

## 4. Classification

```text
disclosure channel:            100 % reliable (every read returns 131072 B)
page-provenance control:       NONE — three independent groom designs, 22 rounds
                               today, zero stable (offset,value) pair beyond one
                               sentinel repeat, zero descriptor-array landings
stable kernel pointer:         NOT ACHIEVED
address-controlled kread:      NOT ACHIEVED
kwrite:                        NOT ACHIEVED (no write-side lead remains open —
                               see results/g5_copyin_connectx_zero_count_refutation_2026-11-27.md)
```

The KMA/large free-list sampling on this build is not LIFO-steerable from
userspace on the timescale between `mach_port_destroy` and the decompression
read: intervening VFS/pager allocations and address-ordered free-list behavior
defeat the burst. A ≤ 32 KiB zone (true per-CPU LIFO reuse) would be steerable,
but the decmpfs chunk window is 64 KiB and no app-reachable under-written
zone-sized read path is known.

## 5. Taste self-check

- Every kernel qword quoted is from a pulled buffer, not prose.
- The descriptor-signature negative is an exact-pattern scan, not absence-of-effort.
- The layout correction is pinned to the XNU header, with the failure code named.
- No pointer was followed, no address selected, no write attempted.
- The prior session's `pattern_hits=2048` event is now explained: it was xattr
  fill-page volume, not kmsg pointer pages.

## 6. What would change this verdict

1. An app-reachable under-written read path whose buffer is **zone-sized**
   (≤ 32 KiB) — zone reuse is per-CPU LIFO and therefore groomable to determinism.
2. A kernel-page-allocation hook that lets us order the free list (none exists
   for uid 501).
3. A new memory-safety bug (the write-side census is closed; see the refutation
   receipt).

