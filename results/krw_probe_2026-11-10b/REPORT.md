# Kernel R/W push — tooling audit + live MiPhone battery (2026-11-10b)

Two halves: (1) an audit of the tooling that *gates* a kernel read/write
conclusion (looking for false negatives that could hide a primitive), and
(2) a fresh, bounded on-device battery that includes the newest never-tested
oracles. Null result throughout; standing verdict unchanged.

## Target

| Field | Value |
|---|---|
| Device (USB) | `DeviceName MiPhone`, `ProductType iPhone16,1`, `HardwareModel D49AP`, `HardwarePlatform t8110`, `BoardId 16`, `arm64e` |
| Build / OS | `24A446` / `27.0.1` |
| Kernel (app `uname`) | `Darwin 27.0.0 … xnu-13432.2.10~2/RELEASE_ARM64_T8110 iPhone14,6` |
| App | `com.sptm-lab.SPBYHelper2`, uid `501(mobile)` |
| Transport | `iproxy 2224 2224 -u <DEVICE_UDID_14_6>` → `127.0.0.1:2224`; `iproxy 5350 5350` → SPTM agent |

The `ProductType` string reads `iPhone16,1` while the app's `uname` reports
`iPhone14,6`/`T8110`; `HardwarePlatform=t8110` and the running kernel string are
authoritative, so the `kernel-24A446.decompressed` (T8110) offsets apply.

## 1. Host tooling audit

**Fail-closed KRW contract is tested.** `test_kernel_rw_boundary.py` proves an
unattached `SPTMBypass` raises `KernelRWUnavailable` on both `kread64` and
`kwrite32`, that a `KernelRWBackend` receives the data operations, and that
`KernelElevator` refuses to touch the wire with no backend (`channel.calls == []`).
So the `kread backend: NONE` / `kwrite backend: NONE` the device reports is a real
gate, not an unexercised branch.

**Full host suite: 8/8 PASS.**
`test_exploit_core`, `test_kernel_rw_boundary`, `test_sptm_core`,
`test_sptm_payload`, `test_payload_guards`, `test_decmpfs_tooling`,
`test_dapf_parity`, `test_staging_mock`.

**No raw `Cs.disasm` remains in `lab/kc`** (the function-extent truncation class
that silently drops everything after the first undecodable word). Only the demo
tools (`truncation_example.py`, `disasm_truncation_census.py`) and
`lab/arm64_sweep.py` itself reference it.

**Store-predicate audit (`ipc_port_plus0xc_trace.py`).** This scanner gates the
IPC `ie_request` producer question — it enumerates every store to `[obj,#0xc]` in
the 8 unique Site2-caller functions. It tests stores with
`mnemonic.startswith("str")`, which excludes `stur`/`stp`/`stnp`/`stxr` and the
ARM atomic RMW family (`ldadd`/`cas`/`swp`/`stadd`). Re-ran it and recomputed the
`+0xc` store set with the full predicate (`st*` **plus** the atomRMW prefixes):

| predicate | `+0xc` stores in Site2 callers | missed |
|---|---|---|
| `startswith("str")` (shipped) | 18 | — |
| full `st*` + atomRMW | 18 | **0** |

The omission is **inert for this target** — every real `+0xc` store in the caller
set is a plain `str` (`str w8,[x20,#0xc]`, `str wzr,[x28,#0xc]`, …). Same class
§278 recorded as real-but-inert when centralized on `isa_mnem.is_store`; here it
is confirmed non-load-bearing for the IPC index-producer read.

**Absolute reachability vs delta scanners.** The A/B delta family (scored in
`results/scanner_eval_2026-11-10/`) answers "did this function change, and how";
the absolute reachability scanners (`svcscan`/`openable_audit`/`uc_paths`/…) answer
"can an app reach this code at all." They are different claims: a reachable
selector that performs only per-type fixed-offset stores (e.g. `CLCD2 sel 6`,
STATUS §277) is coverage without a sink, and a changed function with no reachable
caller is a sink without coverage. Neither family alone establishes a primitive;
a KRW conclusion needs a reachable, attacker-indexed/lengthed write, which is the
link every lead so far lacks.

## 2. On-device battery (raw logs in this directory)

### Gates

| probe | result |
|---|---|
| `id` | `uid=501(mobile) euid=501 gid=501` |
| `uid0` | `setuid(0)` → `EPERM` (errno 1); still uid 501 |
| `krwprep status` | target proof **CLOSED**, kread **NONE**, kwrite **NONE**; `/var/root` & `/private/var/root` denied errno 1; only ent `get-task-allow` |
| `krwprep leak 3` | 3 samples, `kernel-shaped-qwords=6`, **`stable-same-offset=0`** → kread gate **CLOSED** |
| `krwprep race ipc 8 4` | 17480 calls, 17478 `KERN_SUCCESS` / 2 `KERN_INVALID_NAME`, `survived=yes` — no abort |
| SPTM `kread_probe.py` (:5350) | TXM handoff gate → **`0xe0000002`** "not a kernel stub"; kread backend unavailable |

### Newest / never-tested oracles (0 prior results-dir hits)

| command | result |
|---|---|
| `csymfuzz phase1` | 26 protocol shapes → all baseline `count = 0`; `service still responding — no crash` |
| `csymfuzz phase3` | 8 real-address shapes (own slide `0x2c30000`) → all `count = 0`; no crash |
| `spawnprobe` | `spawned=0`, `spawnErrors=[1: 1]` — `posix_spawn` EPERM |
| `anemapio` | `sel0 kr=0x0`; `IOConnectMapMemory64` types 0..20 all `0xe00002c2`; **no type mapped** |
| `aveuc` | AppleAVE2Driver node found; open types 0..7 all `0xe00002bd`/`0xe00002e2` (denied) |
| `scalerprops` | bounded accelerator props; only return codes + canary counts, no kernel-memory claim |
| `aneoob type=1 lc=1` | `sel0 kr=0x0` (136 B); `sel2` → `0xe00002c2` — registration-blocked (STATUS §146) |
| `dirace 2 1 8` | `no AppleDiskImageDevice instance (no disk image mounted)` — unreachable |
| `ios17observe` | `INCONCLUSIVE_NO_POST_CLOSE_MESSAGE` (bounded wait is not a negative) |

### Lifetime races (CVE-2026-84495 H1/H2)

| command | result |
|---|---|
| `dnnotify 6 3` | owner loops 945,055; cancel ok=197,224 fail=62,633; register_ok=2,835,165; `survived=yes` |
| `iokmap 6 3` | 6 conns types 0..15; map ok=0 fail=369,852; closes=156,481; `survived=yes` |

No panic PC in either oracle band (`0xa215e24`–`0xa215f18`, `0xaa064c4`–`0xaa065fc`).

## 3. Verdict

No kernel read, no kernel write, no `uid=0`, no panic. `uid=501` throughout. The
audit found the KRW gates to be honestly fail-closed (tested) and the one
store-predicate omission to be inert for its target; the newest oracles are either
registration/entitlement-blocked (`aneoob`, `aveuc`, `dirace`) or return baseline
replies with no fault (`csymfuzz`, `anemapio`, `scalerprops`, `ios17observe`). The
strongest write-shapes from the static frontier (IPC request-table family,
IOSurface 112477) remain reachable-but-not-usable: every known producer keeps the
index/lifetime in range, and the 112477 node is freed only inside the unlink
critical section with TAILQ `brk` guards.

Nothing in this pass is evidence of a memory primitive.
