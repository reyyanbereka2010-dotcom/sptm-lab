# Grey areas — explicit branch pin (2026-11-15) [D]

A **grey area** here is any claim or path that is neither **OPEN** (exists,
proven `[O]`) nor **CLOSED** (absent, proven `[C]`) — the places where the
docs say *unclear*, *inconclusive*, *TBD*, *under test*, *unverified*, or
*assumed*. Grey areas are resolved by **branching**, never by hedging: each
entry below states the OPEN branch, the CLOSED branch, and the single
**decisive test** that picks between them. When a decisive test runs, the
result is written into `STATUS.md` (append-only) as `[O]`/`[C]` and this table
is updated.

Resolution policy: no claim may remain between OPEN and CLOSED. A grey item
that cannot be decided this session stays here with its decisive test named —
it is never silently promoted to a fact.

## G1 — Kernel read/write primitive (master fork)

**Anchor:** `docs/OPERATIONAL_TRUTH.md` ("Path to uid 0"),
`results/SPTM_PATH_REQUIRES_KERN_RW.md`, `results/kernel_read/README.md`.

**Why grey:** the docs state the SPTM device path *requires* kern rw and that
no primitive exists yet, while several tracks remain "under test" — the
outcome of those tests forks everything downstream.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a real kread/kwrite is established `[O]` | ucred patch becomes reachable | stage C / §4E elevator → `uid=0`; the decmpfs CVE-2026-113910 read sidecar (`results/kernel_read/README.md` §1) becomes the read half of a two-primitive chain |
| **CLOSED** — no primitive, all app-reachable surfaces exhausted `[O]` | SPTM device path is permanently analysis-only | stop device spend on this fork; the package stands as a negative result (kread/kwrite `NONE`, uid 501); only new surface classes (e.g. a future G2 OPEN) can re-open it |

**Decisive tests (already staged):** §323 `clcd2 strsweep` / `clcd2 bringup`
(built, pending device reconnect) and the binary lock-discipline verification
of `ipc_entry_grow_table` on 24A446 (named in README's kern-r/w track).
**Status today:** CLOSED-leaning `[O]` (0 structured PTE reads, kread backend
`NONE`). Both §323 device tests have now run: `clcd2 bringup` closed negative
(§325.1) and `clcd2 strsweep` resolves to a **DoS invariant, not a primitive**
— the panic is the deliberate `panic()` in `map_memory_dart`, reached only by
AppleCLCD2/IOMobileFramebuffer UC selector 27 with a 16-byte struct input
(§326 `[O/C]`). Neither flips G1 to OPEN. The last live non-`ipc_port_request`
lead — the AGXG14P off-by-one (§328) — is now **closed as latent**: no code
branches to its ctor or its buggy method (0 `bl`/`b`, image-wide) and no code
computes `0x7ca1e00`, the sole data word that references the ctor, so nothing
ever constructs the class and slot 4 is never dispatched (§330 `[O]`). §331
re-ran this with truncation-free scanners and the verdict held; it corrected
only §330's *reasoning text* — the vtable block **is** referenced (21 `adrp`
chains + 1 `ldp`, all by AGXG14P itself for vtable stamping and sibling
data-slot reads). No app-reachable surface remains open on 24A446.

**Git branches:** `kern-read-open` and `kern-read-closed` carry the per-branch
decision docs (`docs/paths/`).

## G2 — CVE-2026-112507 producer pin (`ipc_port_request` OOB write)

**Anchor:** STATUS §143 ("either a real primitive or a hardening-only fix"),
§142.6, §144.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a producer fires under the race | lead graded *primitive-real* | feeds G1-OPEN: OOB write → controlled target → arbitrary kernel r/w |
| **CLOSED** — every producer provably converges under the space lock | lead regrades to *prophylactic hardening* | 27.2's bounds check is defence-in-depth only; §4B-style campaign time stops |

**Decisive test:** binary lock-discipline verification of
`ipc_entry_grow_table` (24A446) + on-device `necpfuzz` for the §142.6
reachability half.
**Status today (2026-11-15):** the lock-discipline half is **executed and
verified [O]** (STATUS §324: one writer-marked lock scope contains every
`ie_request` write; live entries re-derived via PAC-auth'd rebind helpers).
§331 re-confirmed the layout independently (16-byte entry stride; `ie_bits`
`+0x8`; `ie_request` `+0xc` aliasing the freelist link; `ipc_entry_dealloc`
orders the gen/type store before the link store; every live/teardown branch of
the entry iterator zeroes `+0xc`; the grow rescan copies over the old index
range with one stride) and found **no new producer** — the OOB index still has
to arrive from a prior corruption primitive. Remaining halves: `necpfuzz`
reachability (§142.6) and the free→live interleave measurement (`ipc1race`),
both **blocked: device offline** (`idevice_id -l` empty; `192.0.2.50`/`.206`
down; `/24:2224` sweep empty). Still under test — no flip.

## G3 — 27.3-beta TLBI-verify DT knobs (H4)

**Anchor:** `reports/SPTM_vuln_hunt_27.0.1_to_27.3_beta_2026-11-04.md`
("behavior vs 27.2 unclear").

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — knobs genuinely removed in 27.3 beta | drain-verify moved/renamed in firmware | re-diff DT + firmware strings; new SPTM lever to hunt |
| **CLOSED** — knobs merely renamed/relocated | verification leg unchanged from 27.2 | no new lever; H4 closes as 27.2-equal |

**Resolved 2026-11-15 — CLOSED, branch "knobs removed" [O].** Decisive test
run on both artifacts (`lab/dt/27.3/dtree.dtree.json` + `sptm_24C5037i.bin`):
the 27.3 DT has **0** verify/tlbi properties anywhere (27.2: 3 on sgx), and
the 27.3 SPTM still parses the identical property names (error string intact)
— so the opt-in machinery is alive but cannot be enabled from the attacker's
side of the boot DT. H4 closes 27.2-equal for app attack surface. Residual
[D]: one IODeviceTree read on a 27.3-beta device to exclude packaging drift.
(STATUS §324.)

## G4 — amfid / coresymbolicationd delivered-parse framing (TBD)

**Anchor:** STATUS §amfid-input-path (2026-11-02): "a real, reachable root
parser, with the framing TBD"; "also a genuine delivered surface, also TBD".

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — the parse surface reaches a memory-safety-relevant consumer | new fuzz campaign target | pkd request-type dispatch / coresymbolicationd dictionary path fuzzing |
| **CLOSED** — parser is a clean acceptance map only | no follow-up campaign | stays as measured acceptance evidence |

**Decisive test:** a structure-aware fuzz driver against the request-type
dispatch (the `pkd` acceptance map names the grammar).
**Status today:** undecided — both sub-cases measured, framing not chosen.

## G5 — kalloc reach in the undersized-allocation write hunt `[D]`

**Anchor:** STATUS (2026-11-02) item 104: trace reaches allocator+size for
11/416 `copyin` sites — "inconclusive rather than negative".

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — KDK symbol table resolves `kalloc_type`/`kheap_alloc` | full-census rerun possible | either the first true alloc/copy mismatch or a genuine CLOSED |
| **CLOSED** — resolvable sites confirm convergence | hunt closes as negative-with-caveat | record the low-recall limit in the audit trail |

**Decisive test:** rerun `/tmp/kovf.py` trace with a KDK-supplied symbol
table instead of the offline symbol table.
**Status today:** grey by construction (11/416 reach).

## G6 — §144 NECP opt-0x1120 function reachability `[I-unverified]`

**Anchor:** STATUS §144 ("Grade … `[I-unverified]` … Next decisive test:
on-device `necpfuzz`"). The decisive test is already named there — the item
stays grey only until `necpfuzz` runs.

## G7 — §255 MiPhone PF reachability — inconclusive

**Anchor:** STATUS §255 ("remains inconclusive": `async=0`, `close=0`,
`post-close messages=0`).

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — post-close messages observed with async instrumentation | observer-class lead re-opens | new sink class for the MiPhone PF family |
| **CLOSED** — still zero | observer permanently inert for uid 501 | closes as measured-negative |

**Decisive test:** instrumented capture of post-`close` messages on the
observer port during a foreground/background toggle.

## G8 — METHODOLOGY prerequisites (the two additional primitives)

**Anchor:** `docs/design/METHODOLOGY.md` §1: real-world impact needs
(1) a physical-address / DART-handle disclosure and (2) a DMA-capable client.
Each is its own OPEN/CLOSED fork and neither is established `[O]`:

* (1) OPEN would require a stable-offset oracle; the measured decmpfs
  sidecar produced **0 stable offsets in 50 runs** (`results/kernel_read/`
  §1) — CLOSED as measured, re-openable only by a new stable-offset run.
* (2) OPEN requires an app-reachable DMA-capable client; the 27.2-vs-27.3
  DART diff found the hardening SPTM-side (`[I]`) — treat as unresolved
  inference until the two GOT helpers are symbolicated (remaining §10 step 4).

## G9 — standing inference re-check

**Anchor:** `CLAUDE.md` DART-diff net reading ("no new DART-side retype
invariant — **[I]**"). Inferences used as load-bearing facts are grey by
definition until the named verification (GOT-helper symbolication) runs.

## Where this leaves the tree

* `main` — the analysis + negative-result record (CLOSED-leaning G1).
* `kern-read-open` — continuation plan if G1/G2 flip OPEN.
* `kern-read-closed` — continuation plan if G1/G2 stay CLOSED.
