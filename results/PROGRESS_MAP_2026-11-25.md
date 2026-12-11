# Kernel hunt — progress map (2026-11-25)

Scope: iOS 27.0.1 (24A446) vs 27.2 (24B119) kernelcaches, plus the app-reachable
IOKit surface of MiPhone (iPhone14,6, uid 501). Numbers measured from the lab's
own artifacts, not estimated.

## 1. Coverage funnel

| Stage | Count | % of kext functions |
|---|---|---|
| Kexts enumerated | 255 | — |
| Functions in 27.0.1 (A) | 156,499 | 100% |
| Functions in 27.2 (B) | 156,696 | — |
| Functions paired A↔B | 156,305 | ~99.9% |
| Kexts with any candidate | 97 of 255 (38%) | — |
| Changed candidate functions | 1,818 | 1.16% |
| Flagged as bound/store-shaped | 315 (283 bound rows + 28 store deltas + 4 const rows) | 0.20% |
| Audited at instruction level on both builds | ~25–30 | ~0.02% |
| Proven real bugs | 7 | 0.004% |
| **Yielding kernel read/write** | **0** | **0%** |

The funnel is the honest picture: enumeration is essentially complete, but
instruction-level auditing covered roughly a tenth of the flagged candidates and
a rounding error of the kernel.

## 2. App-reachable surface

| Measure | Value |
|---|---|
| IOService nodes scanned on device | 1,649 |
| Unique classes | 392 |
| **Openable from uid 501** | **21 (5.4%)** |
| Handlers in the `+0x08` dispatch-map family | 114 (14 maps, 10 kexts) |
| Of those, invisible to the old census | 86 |
| Of those, on an app-openable class | 12 (10.5%) |

## 3. Bugs found (7)

| # | Site | Class | Verified how | Verdict |
|---|---|---|---|---|
| 1 | APFS `_remove_offline_purgeable_file` + `_collect_purgeable_files_cb` | OOB index (in-object) | Disassembled both builds — A guards index with `cbz` only, B clamps to `[1,12]` | **Bound is real, but demoted:** class byte is caller-supplied via APFS ioctl `0xc0184a4f` (type not validated, `>=13` only logged), so triggering needs an APFS-entitled actor. Write likely stays **inside** the 0xd38 object (array `+0x48`, max index 255 → `+0x840`), so in-object state corruption, not heap OOB. Not reachable from uid 501 |
| 2 | `_fill_procworkqueue` | UAF/race | A bare `ldr x20,[x0,#0x638]`; B adds `casa` + `ldadd` refcount | Real, DoS-shaped (self-only syscall) |
| 3 | ptmx kqueue knote detach | UAF | Both builds disassembled | Real, gate shut on device: 0/411,384 opens |
| 4 | IOSurface notify | UAF | Both builds; fix is a `strb w8,[x20,#0xf1]` NotReady flag — 0 occurrences in A, 1 in B | Real, DoS-only (all six gates close it) |
| 5 | AppleM2ScalerCSCDriver | UAF (CVE-2026-43655) | A close stores no state at `+0x138`; B adds it, scheduler → `+0x140` | Real, unreachable (async dispatch refused) **and** PAC-closed |
| 6 | AppleFSCompression codec 0xa18 | no-overlap (read) | `cmp w9,w15` added in B | Unreachable from decmpfs; codec 0x702 bound present in **both** builds (verified) |
| 7 | CoreGraphics Type-5 shading (CVE-2026-112611) | **Userspace** OOB write + arbitrary read | Arbitrary 8-byte read demonstrated on device and bit-verified against the binary | **Only demonstrated primitive** — and it is not kernel |

## 4. Areas closed

| Area | Passes | Result |
|---|---|---|
| Decompression (AppleFSCompression) | 3 | Closed — bound present in 27.0.1; codec 0x702 verified; 0xa18 unreachable |
| IOSurface | 2 | Closed — six gates; fix site identified |
| AppleM2Scaler | 3 | Closed — unreachable + PAC |
| procworkqueue / ptmx / IOSurface notify | — | DoS-only |
| 86-handler census blind spot | 1 | Closed — 74 not app-reachable, 12 bounded |
| 21 openable classes | 1 | Closed except AppleKeyStore (handler not located) |
| Kernel CVE attribution | 2 | 15 CVE IDs; 1 still unattributed (112516) |
| decmpfs leak theory | 2 | Refuted on device (byte-identical readback, 3/3 runs) |
| APFS purgeable | 2 | **Open** — reachability being tested |

## 5. Honest bottom line

Every bug found is real. **None yields a kernel read or write.** The distribution
is: 3 DoS-only UAFs, 1 unreachable+PAC-closed UAF, 1 unreachable codec, 1 verified
kernel OOB write with an unproven gate, and 1 demonstrated *userspace* read.

Two of my own write hypotheses died on inspection today (the decmpfs "OOB write",
which was a misread field; and the "slots 89–94 at 1.0" cause, which was a stale
frame calibration).

"Percentage closed on kernel RW" is therefore simple: **100% of what was examined
has failed to produce a kernel RW primitive.** The remaining live leads are the
APFS class-byte gate and the AppleKeyStore size flow — both start from real code.
