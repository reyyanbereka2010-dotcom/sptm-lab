# DRAFT — Negative result: no app-reachable kernel read/write on 24A446

**Status:** DRAFT — analysis-only close-out skeleton. **Not final.** Device legs are still `PENDING`; this file does **not** declare the `kern-read-closed` fork finally CLOSED `[C]`.

**Scope [D]:** Host-only draft under `results/`. Does not edit `docs/OPERATIONAL_TRUTH.md`, `docs/GREY_AREAS.md`, or `STATUS.md`.

**Standing pin (unchanged):** `kread` backend `NONE`, `kwrite` backend `NONE`, uid **501** — no uid-0 claim. Canonical: `docs/OPERATIONAL_TRUTH.md`, `results/SPTM_PATH_REQUIRES_KERN_RW.md`, `results/kernel_read/README.md`.

**Path docs:** `kern-read-closed:docs/paths/kern-read-CLOSED.md` (five decisive tests); `kern-read-open:docs/paths/kern-read-OPEN.md` (re-open / OPEN entry criteria).

---

## Five decisive tests (from kern-read-CLOSED)

| # | Grey id | Decisive test | Host evidence status | Device evidence status | Grade-if-any |
|---|---|---|---|---|---|
| 1 | **G1** — last app-reachable sweeps | §323 `clcd2 strsweep` + `clcd2 bringup` | **Built [O]** — commands compiled into `VTDraw.debug.dylib`; strings confirmed (STATUS §323). No host grade of the sweep outcomes. | **PENDING** — not run; awaits device reconnect / install | *(none — device pending)* |
| 2 | **G2** — CVE-2026-112507 producer | Binary lock-discipline verification of `ipc_entry_grow_table` (24A446) | **Done [O]** — `results/verdict_ipc_port_request_24A446_2026-11-05.md`: every `ie_request` producer space+port locked and in-range; unlocked rescan path converges via `ipc_entry_modified`. Not a uid-0 path from static proof alone. | **PENDING** — on-device producer fire / `ipc1race` oracle not a verified OPEN window | Host leans **CLOSED** (hardening / no pinnable producer) — **not final** until device half is recorded |
| 3 | **G3** — 27.3-beta TLBI-verify DT knobs (H4) | DeviceTree 24C5037i vs 24B119 sgx/dart property diff | **Done [O]** — `reports/DT_knob_state_27.2_24B119_vs_27.3_beta_24C5037i.md`: on `/arm-io/sgx`, `verify-gmmu-tlbis-at-sync` / `-reg` / `-bit` present in 27.2, **absent** in 27.3 beta parse; 19 `dart-*` nodes both builds. Trees under `lab/dt/`. | **PENDING** — live IODeviceTree property confirm on a 27.3-beta device not run | Host: knobs **absent** in beta DT [O]; OPEN vs renamed/relocated still **unconfirmed [I]** pending device |
| 4 | **G5** — undersized-alloc / `copyin` reach | Rerun `copyin` allocator+size trace with a KDK-supplied symbol table | **Partial [O]** — offline reach **11/416** sites (STATUS item 104 / GREY_AREAS G5); later destination recheck `results/copyin_destination_recheck_2026-11-10.md` (420 sites, no caller-controlled kdst among MEM/UNKNOWN). **KDK-symbol full-census rerun not landed** (`/tmp/kovf.py` named, not a graded KDK pass). | **PENDING** (N/A for pure host census; no device grade) | *(none — decisive KDK rerun pending)* |
| 5 | **G6** — §144 NECP opt-0x1120 reachability `[I-unverified]` | On-device `necpfuzz` | Host/static only: option surface named; no substitute for the device oracle. | **PENDING** — prior bounded `necpfuzz` notes exist (`results/necp_112507_miphone_recheck_2026-11-09.md`: socket-option machinery reachable, no KRW / uid still 501) but GREY_AREAS keeps G6 grey until the named decisive run is graded into STATUS | *(none — device decisive grade pending)* |

---

## Standing evidence already on disk (not a close-out)

These support the CLOSED-leaning posture but **do not** replace the five rows above:

| Claim | Grade | Anchor |
|---|---|---|
| No arbitrary kread / no stable KASLR from uid 501 | **[O]** | `results/kernel_read/README.md` (decmpfs read-only, 0 stable offsets / 50; SPTM `:5350` kread stub `0xff`) |
| No demonstrated kwrite / SPTM path blocked | **[O]** | `results/SPTM_PATH_REQUIRES_KERN_RW.md`; stage C → `errNoKernelPrimitive` |
| Stage B magic `0x53504259` ≠ kernel exec | **[O]** | OPERATIONAL_TRUTH; kernel_read README §2 |
| uid 0 | **Not claimed** | uid **501** after campaigns |

---

## Re-open criteria (fork is DRAFT-closed, not dead)

Flip back toward `kern-read-open` / mark path working only on `[O]` evidence matching `results/SPTM_PATH_REQUIRES_KERN_RW.md` and `docs/paths/kern-read-OPEN.md`:

1. **Stable-offset kread:** ≥2 consecutive identical kernel qwords at a fixed offset, **n≥20** (decmpfs sidecar today: 0 stable offsets in 50 runs), **or** a verified arbitrary kernel read; **and/or**
2. **Verified kwrite:** attacker-chosen bytes at a chosen kernel address (not in-app scratch / stage B magic); **and/or**
3. **G2 producer OPEN:** a producer window fires under the `ipc1race` (or equivalent) oracle after lock-discipline re-check.

Then: controlled target → arbitrary kernel r/w → ucred patch (stage C / §4E) → **`getuid()==0`**, or structured PTE hit + successful §4E write + **`getuid()==0`**.

Anything else (connectivity, stub magic, sim rates) is **not** a re-open.

---

## Close-out checklist (when all five rows leave PENDING)

1. Promote this DRAFT to a final negative-result writeup (drop DRAFT; cite STATUS `[O]`/`[C]` grades).
2. Freeze SPTM device path as analysis-only; keep re-open criteria in `results/SPTM_PATH_REQUIRES_KERN_RW.md` authoritative.
3. Fold closed grades into `docs/OPERATIONAL_TRUTH.md` and the README kern-r/w track — **only then**, not in this DRAFT.

---

*Draft authored 2026-11-15 — host evidence only; device columns PENDING by design.*
