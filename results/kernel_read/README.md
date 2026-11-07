# Kernel read bundle — userspace-triggered

What kernel memory can actually be read from a uid-501 app on iOS 27.0.1 /
24A446, with the evidence for each claim and its limits.

Device: iPhone14,6 (iPhone SE 3), 27.0.1 / 24A446, uid 501 (mobile), app
`com.sptm-lab.SPBYHelper2` (product `VTDraw.app`). Collected 2026-11-07 from
`/path/to/sptm-lab`.

## Verdict

There is **no arbitrary kernel read** and **no stable kernel pointer leak**.
The one real, app-reachable kernel-memory disclosure is CVE-2026-113910
(decmpfs chunked-zlib under-production): `read()` returns an unwritten 64 KiB
kernel chunk slot, so the app receives stale kernel heap. It is read-only,
confined to one slot, and its contents are unstable residue — 0 offsets held
the same nonzero qword in ≥6 of 50 runs. The SPTM `:5350` "kread" is a stub
(`0xff`), and the DART/AGX stale-mapping attempt produced 0 structured kernel
PTE reads. No KASLR base, no `ucred`, no write.

## The five things called "kernel read" here

| # | Claim | Status | Evidence |
|---|---|---|---|
| 1 | Offline read of the kernel image (static RE) | **Works, file-level only** | Decrypted/decompressed kernelcaches in `lab/kc/` (`kernel-24A446.decompressed` 64 MB et al.); base `0xfffffff007004000`. Not a runtime primitive and not copied into this bundle (size). |
| 2 | App-triggered read of kernel heap (decmpfs) | **Proven, bounded, read-only** | `decmpfs repeat 50 chunked-produce0-one` + 70-bin pull; see §1 below and `evidence/decmpfs_disposition_2026-11-05.md`. |
| 3 | SPTM `kread64` over `:5350` | **Not real — stub** | `kread64(0xfffffff007004000) -> 0xff`; `getProc -> 0x0`; stage B magic `0x53504259` is written to in-app scratch, not kernel memory. |
| 4 | DART/AGX stale-mapping TOCTOU read of kernel memory | **Not demonstrated** | `madvprobe` matrix: only `munmap` releases a frame; campaign: 0 structured PTE hits; scaler `pte_structured=false`. |
| 5 | KASLR / `ucred` address leak | **None** | 0 stable offsets in 50 decmpfs runs; pointer-shaped qwords are mask/float residue or one-off draws. |

## §1 decmpfs CVE-2026-113910 — the only real userspace kernel read

Mechanism (host RE, `evidence/decmpfs_disposition_2026-11-05.md`):

- Kext: `com.apple.AppleFSCompression.AppleFSCompressionTypeZlib`
  (in `lab/kc/kernel-24A446.decompressed`), 576 instructions of `__text`.
- Trigger: type-4 chunked decmpfs where chunk 0 is a valid zlib stream that
  inflates to **0 bytes**. 24A446 accepts the short output and never writes the
  rest of the 64 KiB chunk slot; `read()` returns the slot's prior contents.
- 24B119 (27.2) adds the check and the string
  `chunk %u produced %lld of %lld expected bytes`. The bug is a missing check,
  not a bound violation — hence **read-only**.

Measured on device:

- 70 pull runs (50 × `chunked-produce0-one`, 20 × `groom-ports`).
- In all 50 produce-0 runs, slot `[0x00000,0x10000)` holds nonzero residue and
  slot `[0x10000,0x20000)` (valid chunk 1) is **entirely zero**.
- `groom-ports` records 2048–4096 sprayed `pattern_hits` inside the leaked slot
  — attacker-controlled data reaches the disclosed region.
- Stability: **0 offsets** with the same nonzero qword in ≥6/50 runs. Frequent
  "kernel" qwords are `0xfffffffe00000000` ×43 and `0xffffffff00000000` ×13
  (mask/float residue). The lone structured draw is `r40`: a coherent monotonic
  run of 99 kernel pointers at `+0x0d220…+0x0d530` (105 kernel qwords total),
  present once at a non-repeating offset.
- Consequence: not a KASLR oracle and not a channel to a chosen kernel object.

## §2 SPTM `:5350` kread — stub, not a primitive

`tools/kread_probe.py` implements `kread64` as `SPTM_UPDATE_PTE` read-back over
the app's SPTM channel. On 24A446 with no exploit core installed:

```
[+] B: kernel execution validated — magic readback 0x53504259
[*] getProc (msg 0x0) -> 0x0
[!] no ucred VA — kernel read chain cannot proceed (expected in app-sim mode)
[*] kread64(probe @ 0xfffffff007004000) -> 0x00000000000000ff
[O] read-back is stub/unimplemented — not a hardware kernel dump
```

Stage B's RX `mmap` lives in the app (`JBApp/PayloadExecutor.swift`); the magic
is scratch, not a kernel read. `JBApp/Agent.swift` (~line 401) prints
"no kernel read primitive yet". Do not label this path as a kernel dump.

## §3 DART/AGX stale-mapping read — negative

`evidence/madvprobe_reclaim_primitive_2026-10-28.txt`:

```
control-none         : own=INTACT   reuse=0/1024
MADV_DONTNEED(4)     : own=INTACT   reuse=0/1024
MADV_FREE(5)         : own=INTACT   reuse=0/1024
MADV_FREE_REUSABLE(7): own=INTACT   reuse=0/1024
MADV_PAGEOUT(10)     : own=INTACT   reuse=0/1024
MADV_ZERO(11)        : own=wiped     reuse=0/1024
munmap (control)     : own=<VA dropped> reuse=0/1024
```

Only `munmap` releases the frame; the madvise variants are no-ops. The
2026-11-04 campaign (`evidence/CAMPAIGN_20261104.md`) formed the stale mapping
(reclaim/empty/munmap all succeeded) but produced **0 structured 16K PTE-shaped
read-backs**; the scaler arm reported `pte_structured=false` with the same
content class every trial (classifier noise, not a PT leak).

## Contents

| Path | What it is |
|---|---|
| `evidence/decmpfs_disposition_2026-11-05.md` | Closing analysis: mechanism, device measurements, why no uid 0 |
| `evidence/decmpfs_stability_2026-11-05.md` | Per-offset stability, n=50/20 (0 stable offsets) |
| `evidence/decmpfs_kaslr_premise_and_app_2026-11-04.md` | Claim ledger: what does and does not exist |
| `evidence/decmpfs_leak_pair_2026-11-04.md` | Earlier pairing scorecard (read-only sidecar) |
| `evidence/decmpfs_results_2026-11-01.log` | On-device sweep journal, 8 vector configs |
| `evidence/madvprobe_reclaim_primitive_2026-10-28.txt` | Release-primitive matrix (only `munmap` releases) |
| `evidence/CAMPAIGN_20261104.md` | Stale-mapping campaign rollup (0 structured PT reads) |
| `evidence/vuln_verification_2026-11-04.txt` | D5 kread stub + D6 race measurement |
| `evidence/SPTM_PATH_REQUIRES_KERN_RW.md` | Why the SPTM path needs real kern rw |
| `tools/kread_probe.py` | SPTM `kread64` stub probe (`0xff` read-back) |
| `tools/sptm_jb.py` | SPTM channel/protocol implementation used by the probe |
| `tools/DecmpfsSweep.swift` | Device side: `repeatSweep` / `groomSweep` / `groomPortsSweep` |
| `tools/decmpfs_gen.py` | Vector generator (writes blobs; hostile vectors refused on macOS) |
| `tools/decmpfs_sweep.py` | Format spec + host-side build/verify |
| `tools/decmpfs_pull_score.py` | Pull + per-offset stability scorer |
| `tools/analyze_reads.py` | Read-back classifier |
| `tools/spby_remote.py` | SSH transport over `device.local:2224` |
| `vectors/` | All 8 configs with `manifest.json` (868 KB) |
| `leak_samples/` | r1 (typical), r36, r40 (structured), r42 read-backs + notes |
| `MANIFEST.sha256` | SHA-256 for every file in this bundle |

## Reproduce

The files under `tools/` are review copies of repo scripts. They resolve paths
relative to the repo, so run them from `/path/to/sptm-lab` as shown;
do not run them from inside this bundle.

Vectors (host; safe configs only):

```
python3 lab/decmpfs_gen.py gen --out results/decmpfs_vectors
```

Push one config (4 files) to the app's Documents, then run on device:

```
for f in decmpfs.hex rfork.bin original.bin original.sha256; do
  python3 lab/spby_remote.py push \
    results/decmpfs_vectors/chunked-produce0-one/$f \
    decmpfs_vectors/chunked-produce0-one/$f
done
python3 lab/spby_remote.py run 'decmpfs repeat 50 chunked-produce0-one'
python3 lab/spby_remote.py run 'decmpfs groom-ports 20'
```

Pull and score the 70 bins:

```
python3 lab/decmpfs_pull_score.py --host device.local \
  --vec chunked-produce0-one --runs 1..50 --gports 20
```

SPTM stub (the helper listens on the device's Wi-Fi at `:5350`; the output
above is the observed result):

```
python3 lab/kread_probe.py --host device.local --port 5350
```

## Claim boundary

- Proven: an app can read stale kernel heap through decmpfs (read-only,
  unstable, one slot) — CVE-2026-113910 on 24A446; fixed in 27.2 (24B119).
- Not proven, and not available here: arbitrary kernel read, stable kernel
  pointer, KASLR text/data slide, `ucred` address, kernel write, `uid=0`.
- The decmpfs leak is a **sidecar** at best. It cannot patch `ucred`; pairing it
  with a write bug needs a stable aim that 50 runs did not produce.
- Full 70-bin pull and the 64 MB kernelcaches remain in the repo
  (`results/decmpfs_pull_2026-11-05/`, `lab/kc/`); this bundle keeps the
  analyses, tools, vectors, and representative read-backs.
