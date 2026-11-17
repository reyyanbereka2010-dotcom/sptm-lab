# Kernel R/W hunt (no SPTM TOCTOU) — evidence cut 2026-11-14

**Ask:** find kernel read/write (especially anything still open after iOS 27.2).  
**Exclude:** SPTM / DART retype TOCTOU.  
**Method:** consolidate existing static + device receipts in this repo. No new
exploit procedure; no device run this pass.

**Standing gate (unchanged):**

```text
target proof: CLOSED
kread backend: NONE
kwrite backend: NONE
```

---

## Verdict in one line

There is **no demonstrated kernel R/W** on iPhone14,6 / 24A446 in this lab.
Every write-*shaped* lead that was localized either (a) **got a 27.2 bounds /
lifecycle fix**, (b) **never fired from uid 501**, or (c) is **not an arbitrary
destination write**. Nothing left is a usable `kwrite64`/`kread64`.

---

## Ranked write-shaped leads (non-SPTM)

| Rank | Lead | Write? | 27.2 | App reach (A15/501) | Why not KRW yet |
|-----:|------|--------|------|---------------------|-----------------|
| 1 | **ipc_port request-table** (`cancel`/`alloc`/`sparm` @ ~`0xa215050` family, CVE-2026-112507 shape) | Yes — `str` using pre-check pointer [O] | **Patched** — `b.hi`→`brk #0xbffc` [O] | Notify APIs reachable; **OOB index not produced** (`ipcfuzz`/`ipc1race` survived) [O] | Producer invariant holds; constrained even if fired |
| 2 | **IOSurface sel17 UAF** (CVE-2026-112477) | Stale-list unlink / lock on freed client — write-*shaped* UAF [O] | **Patched** — `NotReady` `+0xf1` + teardown reorder [O] | Reachable; heavy race survived; typed-zone reclaim blocks useful reuse [O] | Not attacker-chosen addr/value |
| 3 | **AppleAVE2 / `AVE_PSInfo_Make`** | Intra-object store; missing some 27.2 session bounds on A446 [O] | **Hardened** — CheckInfo / PS-count etc. [O] | VT path does not carry dangerous private fields (NTL stuck at 1) [O] | No controlled kernel destination |
| 4 | **AppleAVD `processFrameDone` ring** | Hardening signal for slot/length [O] | **Guard added** in B119 [O] | `AppleAVD` **NotPrivileged** from sandbox [O] | No uid-501 trigger |
| 5 | **ANE 112696 / 84494** | Advisory OOB write class | Bounds/refcount hardening [O] | Program/map state **not creatable** (map types BadArgument) [O] | Closed on this device path |
| 6 | **AppleFirmwareKit sel1** counted `client+0x108+i*8` overwrite | Genuine counted heap overwrite **shape** [O] | Shape localized; live fix not proven on A15 [O] | **Service absent** on SE3 registry — 0 calls [O] | Config-dependent static only |
| 7 | **IOHID caps secondary-table** (112515) | **OOB read** → copy into HID record (not arbitrary write) [O] | **Patched** — all 4 siblings gain count/null guard [O] | Fast-path UC open; `"hid "` container not delivered from app [O] | At best disclosure class; **corrects** earlier “no IOHID fix” note |
| 8 | **copyin / copyinstr census** | Would be write if uncapped | N/A | Syscall surface | **420/44 sites** capped or alloc-matched [O] — **no** |
| 9 | **NECP resolver TLV** | Suspected parser OOB | **Rewritten** + length strings in 27.2 [O] | Socket opts reachable; bounded probes = validation errors [O] | No demonstrated write |
| 10 | **CVE-2026-84495** exact UAF | Advisory kernel UAF/write class | Fix shipped; **exact iOS function unresolved** [O] | No attributable crash/write on MiPhone [O] | Cannot aim what you cannot name |

**Read-only helper (not write):** decmpfs **113910** — real kernel heap disclosure on device; 27.2 under-production check; `stable-same-offset=0` → **not** a kread backend [O].

---

## What is *not* “unpatched kern rw on 27.2”

| Claim | Reality |
|-------|---------|
| IOHID “4/6 still open on 27.2” (older crosswalk) | Superseded: exact A446→B119 pairs show **all four** get the secondary-table bounds fix (`results/iohid_caps_oob_exact_pair_2026-11-10.md`) [O] |
| WS-A `ldrsw [x19+0xb8]` identical in 27.2 | Identical **and** CLOSED as bounded enum — not OOB write [O] |
| JPEGDriver zero 27.2 delta | True, but openable JPEG tables also have **0** OOB-write candidates [O] |
| SPTM TOCTOU | Excluded by request; also **patched** in 27.2 |

---

## Closest remaining *static* write shapes without a proven 27.2 kill on A15

Only these survive as “might still matter on some config,” and **none** are SE3 KRW:

1. **AFK shared-memory sel1** — counted overwrite if the UC exists (not on this phone).
2. **USB networking / gadget paths** (`tiny_ub` USB candidates) — hardware/gadget principal, not sandboxed IOKit.
3. **Unresolved stripped core-kernel UAF rows** (84495 neighbourhood) — advisory class fixed; site unnamed → cannot claim open *or* closed at function granularity.

Everything else with a real write or UAF shape on 24A446 has a **localized 27.2 fix** in-repo.

---

## Sources (primary)

- `results/kwrite_search_24A446.md`
- `results/kern_write_places_2026-11-05.md`
- `results/kernel_candidate_ranked_review_2026-11-09.md`
- `results/cve_hypothesis_status_2026-11-11.md`
- `results/iohid_caps_oob_exact_pair_2026-11-10.md`
- `results/ghidra_delta_write_recheck_2026-11-08.md`
- `docs/OPERATIONAL_TRUTH.md`
