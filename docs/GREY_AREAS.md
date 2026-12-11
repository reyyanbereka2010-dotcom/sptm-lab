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

## G1 — Kernel read/write primitive (master fork) — INCONCLUSIVE; residuals reopened [O]

**Anchor:** `docs/OPERATIONAL_TRUTH.md` ("Path to uid 0"),
`results/SPTM_PATH_REQUIRES_KERN_RW.md`, `results/kernel_read/README.md`.

**Why grey:** the docs state the SPTM device path *requires* kern rw and that
no primitive exists yet, while several tracks remain "under test" — the
outcome of those tests forks everything downstream.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a real kread/kwrite is established `[O]` | ucred patch becomes reachable | stage C / §4E elevator → `uid=0`; the decmpfs CVE-2026-113910 read sidecar (`results/kernel_read/README.md` §1) becomes the read half of a two-primitive chain |
| **CLOSED** — no primitive, all app-reachable surfaces exhausted `[O]` | SPTM device path is permanently analysis-only | stop device spend on this fork; the package stands as a negative result (kread/kwrite `NONE`, uid 501); only new surface classes (e.g. a future G2 OPEN) can re-open it |

**Decisive tests (now executed):** §323 `clcd2 strsweep` / `clcd2 bringup` and
the binary lock-discipline verification of `ipc_entry_grow_table` on 24A446 —
both have run (see §325/§326 and G2 below); neither flips G1.
**Status today:** the earlier **CLOSED** label is superseded. The bounded CLCD2
and IPC tests remain negative, but G7's observer/lifetime branch and G14's
device disclosure complement still have named continuation tests. The helper's
`kread backend: NONE` / `kwrite backend: NONE` fields are bookkeeping, not
proof that no kernel primitive exists. No structured PTE read, arbitrary kernel
read, or arbitrary kernel write has yet been independently demonstrated. Both
§323 device tests have now run: `clcd2 bringup` closed negative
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
data-slot reads). No app-reachable surface remains open on 24A446. The
2026-11-15 §332 device session re-confirmed the grade: the ipc producer did not
fire across **120 fresh grow windows** (`portcount` 68266/143, no panic),
`krwprep leak 3` → `stable-same-offset=0` (kread gate still CLOSED), and the
KASLR-leak surface is exhausted (§320).

**Historical resolution 2026-11-15 — superseded [O].** The former CLOSED
paragraph recorded the then-current CLCD2, IPC, AGX, KASLR, and parser results.
Subsequent G7/G14 work reopened residual device tests, so that paragraph is
retained as history and is not the current master-fork verdict. The current
package remains inconclusive for G1: uid 501, no demonstrated arbitrary kread
or kwrite, and open continuation tests. Do not convert the bookkeeping fields
into an absence proof.

**Selector-27 escalation recheck 2026-11-22 [O].** A corrected disposable
probe ran the documented bring-up on AppleCLCD2 client types 0–3, then tested
anonymous and IOSurface-backed caller ranges. All returned `0xe00002c2`; no
output or canary changed and the device stayed booted. This is a clean bounded
negative for the valid caller-range escalation branch. It does not reclassify
the historical zero-range assertion DoS, and it does not close privileged or
non-app DCP callers. Receipt:
`results/clcd2_valid_caller_range_recheck_2026-11-22.md`.

The follow-up 24A446 and 24C5037i caller scan found the same four-reference
DCP veneer topology and the same four fatal `map_memory_dart` error branches.
It found no alternate ordinary-app task source or error-return path. The
privileged or non-app task branch remains open. Receipt:
`results/clcd2_map_helper_caller_scan_2026-11-22.md`.

**Independent R/W grading and selector-17 reclaim follow-up 2026-11-22 [O].**
The readiness fields were not treated as an absence proof. A direct
`decmpfs repeat 20 chunked-produce0-one` run returned twenty 131072-byte
buffers. Raw buffers pulled from the device contain kernel-shaped qwords at
changing offsets, confirming the existing bounded kernel-heap disclosure on
24A446. The disclosure is read-only and does not select an arbitrary kernel
address, so it does not flip G1 to arbitrary-kread OPEN.

The selector-17 reclaimer produced two independent null-UAF panics. The
no-spray staged baseline and a 144-live-client same-type spray both reported
`x0=0`, `far=8` at the IOSurface/IOGPU/AGX site. A 992-client run exhausted
the connection path and wedged the process, so it remains inconclusive. The
same-zone replacement branch stays open as a schedule/allocator question;
the two bounded null results do not close it. Receipt:
`results/iosurface_krw_independent_recheck_2026-11-22.md`.

**Saturated same-zone falsifier 2026-11-22 [O].** A bounded 512-client
`IOSurfaceRootUserClient` ring completed 55 staged fills. The first live walk
and all 54 walks after draining the prior 512-client set returned `st=4`; the
process reached its summary and exit marker without a panic or wedge. This is
a clean negative for the saturated ring schedule and removes the earlier
client-cap confound. It does not prove that every allocator schedule fails,
so the broader same-zone branch remains a named schedule question rather than
an arbitrary R/W result. Receipt:
`results/iosurface_samezone_512_ring_release_2026-11-22.md`.

**32-client in-flight same-zone ring 2026-11-23 [O].** The installed v16
harness kept selector-17 workers in flight while it opened a 32-client
`IOSurfaceRootUserClient` ring. It completed 130 victim rounds with
`got=32,pool=32` on every fill, 130 controlled walks, and 129 ring-release
walks. All 259 status values were `st=4`; the process reached its summary and
exit marker, and no new panic appeared. This is a clean negative for the
32-client, 20-ms-gap, 1,000-unit-pre-gap schedule. It does not close the
broader in-flight allocator question or establish arbitrary kernel R/W.
Receipt: `results/iosurface_ios32_inflight_ring_recheck_2026-11-23.md`.

**IPC1 full-arm device recheck 2026-11-23 [O].** The exact
`ipc1race 45 4` arm did not emit its kernel-oracle receipt. The installed
helper was killed by iOS's CPU resource limit after 48 seconds of CPU time in
58 seconds; CoreDevice copied a `VTDraw.cpu_resource_fatal` report, not a new
`panic-full` kernel report. The helper was relaunched without reinstalling or
changing iOS. This is inconclusive for IPC1 reachability and remains listed
for a lower-duty later run; it is not a clean IPC1 negative and does not
demonstrate arbitrary kernel R/W. Receipt:
`results/ipc1race_resource_fatal_recheck_2026-11-23.md`.

The lower-duty continuation then ran `ipc1race 10 1` and `dnnotify 10 1`.
IPC1 completed 60 table-growth rounds and 7,052,444 notify calls with normal
`kr=0`; dnnotify completed 2,739,392 owner loops and 8,218,176 registrations
with only its expected `kr=0`/`kr=0xf` results. Both survived without a panic
or reboot. These are clean negatives for the exact one-thread cells only; the
broader IPC reachability question remains open. Receipt:
`results/ipc_lifetime_low_duty_recheck_2026-11-23.md`.

The same lower-duty shape ran the H2 `iokmap 10 1` arm. It survived, but all
362,179 mapping attempts failed (`map ok=0`, `unmap=0`, `head_reachable=0`),
so the `IOSKMapper::free` teardown path was not exercised. This is
inconclusive for H2, not a clean negative. Receipt:
`results/iokmap_low_duty_recheck_2026-11-23.md`.

**AUC replacement candidate recheck 2026-11-23 [O].** The AUC service matched
on MiPhone but `IOServiceOpen` failed with `0xe00002e2` for every client type
0–7. This is a clean negative for AUC as an app-driven same-zone reclaimer in
the selector-17 replacement branch. It does not close the broader in-flight
allocator question. Receipt:
`results/iosurface_auc_reachability_recheck_2026-11-23.md`.

**Remaining 24B156 DCP delta audit 2026-11-23 [O].** The nine changed
`IOMobileGraphicsFamily-DCP` bodies and the new `AppleDCP` response and
telemetry paths were re-decompiled from the shipped 24A446 and 24B156 kexts.
The delta adds bounded response-size checks, fixed-size copies to fixed
expert-object fields, a twelve-entry notification-list bound, a `0xbc`
argument guard before one unresolved virtual slot, and fixed 20-entry
telemetry arrays. No direct arbitrary destination, arbitrary value,
unbounded copy length, or copyout path was observed. This is a clean negative
for direct arbitrary R/W in this delta. The unresolved virtual implementations,
EPI transport provenance, and privileged/non-app caller branch remain later
investigation. Receipt:
`results/dcp_remaining_delta_audit_2026-11-23.md`.

**27.3 beta DCP delta audit 2026-11-23 [O].** The host-only three-way
comparison of 24A446, 24B119, and 24C5037i produced 23 27.3-only DCP
candidate bodies. The new `_task_lock` path is initialization. The PBL/SCL
capture property is capped at 1,000 before bounded internal allocations, the
SCL worker uses fixed internal tables, and the async-remap path logs a fixed
status after an internal callback. The sole explicit new index guard tightens
an internal table access. No reviewed body has a caller-selected destination,
caller-selected value, unbounded copy, direct copyout, or user-data-as-address
operation. This is a clean static negative for direct arbitrary R/W in the
reviewed beta delta. Indirect virtual providers, privileged/non-app callers,
and the known CLCD2 DoS remain open. Receipt:
`results/dcp_27_3_beta_delta_audit_2026-11-23.md`.

**Git branches:** `kern-read-open` and `kern-read-closed` carry the per-branch
decision docs (`docs/paths/`).

## G2 — CVE-2026-112507 producer pin (`ipc_port_request` OOB write)

**Anchor:** STATUS §143 ("either a real primitive or a hardening-only fix"),
§142.6, §144.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a producer fires under the race | lead graded *primitive-real* | feeds G1-OPEN: OOB write → controlled target → arbitrary kernel r/w |
| **CLOSED** — every producer provably converges under the space lock | lead regrades to *prophylactic hardening* | 27.2's bounds check is defence-in-depth only; §4B-style campaign time stops |

**Decisive tests:** binary lock-discipline verification of
`ipc_entry_grow_table` (24A446) + on-device `necpfuzz` (the §142.6 reachability
half) + the free→live interleave measurement (`ipc1race`, both harness modes).

**Resolved 2026-11-15 — CLOSED, app-reachable branch [O].** Every designed
falsifier has now run, and each came back negative:

* **Lock discipline [O]** — `results/g2_ipc_grow_table_lock_verdict_2026-11-15.md`
  (host verdict: CLOSED; "DEVICE_HALF: not-required") plus STATUS §324/§331.
  The unlocked rescan window is real (`is_low_mod = ocount` armed pre-unlock;
  reloop unless a clean pass), but every `ie_request` writer participates in
  the `is_low_mod`/`is_high_mod` protocol, so a torn snapshot is never the
  published table. Layout re-confirmed independently in §331 (16-byte entry
  stride; `ie_bits` `+0x8`; `ie_request` `+0xc` aliasing the freelist link;
  `ipc_entry_dealloc` orders the gen/type store before the link store; every
  live/teardown branch of the iterator zeroes `+0xc`; the grow rescan copies
  the old index range at one stride). **No non-converging producer exists in
  the 24A446 binary.**
* **`necpfuzz` reachability [O]** — STATUS §145.1: `opt=0x1120` from
  `SOL_SOCKET` is uid-501 reachable, but the write/allocation path needs
  `necp_open()` (a NECP session), which `setsockopt` cannot reach; the §142.6
  OOB-store claim is retracted/CLOSED (read-only, no write). §291.63: no
  `necpfuzz` battery arm is needed.
* **Free→live interleave [O]** — the device oracle ran across both modes and
  the cold-grow configuration:
  `ipc1race 40 6 site2` (157 560 carrier rounds, 2 679 844 slot cancels),
  `ipc1race 60 8 site2` (1 006 752 carrier arms, 4 714 010 slot
  cancellations), and the §332 cold session (**120 fresh grow windows**;
  `ipc1race 20 4` + `ipc1race 180 8`, 6.0 M notify calls, 141 k sparm arms) —
  all `survived=yes`, no panic PC in
  `0xfffffff00a214000`–`0xfffffff00a216000`, no `brk` at
  `0xc7bddc`/`0xc7bdc8`. Post-run `portcount`: `table_size=68266 in_use=143`.

**Verdict:** the OOB index must arrive from a **prior** corruption primitive
that 27.0.1/24A446 does not supply under any designed falsifier; 27.2's
consumer `b.hi`→`brk` regrades to **prophylactic hardening / second stage**.
Residual (scoped, *not* "under test"): A's consumers still dereference the raw
index, so a *separate* `ie_request`-corrupting bug would turn this into an OOB
r/w — it stays on the board only as a post-corruption amplifier, never as an
entry point.

**Device note:** the §332 session also fixed an oracle-validity trap — the IPC
entry table **only grows** (`ipc_entry_grow_table` has no shrink path), so a
long run on a warm process can report `grows completed = 0`, i.e. **no race
window entered** and a valueless "clean" result. Any 27.0.1 run must show
`grows completed > 0`; obtain a cold space with
`devicectl device process launch --terminate-existing`.

**External cross-check (2026-11-15) [O] — no change.** The external repo
`Kimi-2011/ios27-iosurface-uaf` (A19) presents the same family as its "only
surviving lead": its 27.0.1 `0xab6b660` (208 B, CVE-2026-112507) is
byte-for-byte our `ipc_port_request_alloc` `0xa21475c` (identical prologue
`ldrb w8,[x0,#1]; tst w8,#7` / `ldr x16,[x17,#0x68]!` / `movk #0xb9dc` /
`lsl #4` / `csel …hi` / `str x9,[x12]`). It also fails reachability, as we do.
No new site, no new producer → G2 stays CLOSED. Full note:
`results/external_kimi_ios27_iosurface_uaf_crosscheck_2026-11-15.md`, STATUS §334.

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

## G4 — amfid / coresymbolicationd delivered-parse framing (pkd: grey; coresymbolicationd: CLOSED)

**Anchor:** STATUS §amfid-input-path (2026-11-02): "a real, reachable root
parser, with the framing TBD"; "also a genuine delivered surface, also TBD".

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — the parse surface reaches a memory-safety-relevant consumer | new fuzz campaign target | pkd request-type dispatch / coresymbolicationd dictionary path fuzzing |
| **CLOSED** — parser is a clean acceptance map only | no follow-up campaign | stays as measured acceptance evidence |

**Decisive test:** a structure-aware fuzz driver against the request-type
dispatch (the `pkd` acceptance map names the grammar).
**Status today (2026-11-15):** the *framing* is no longer the blocker — it is
recovered (`results/pkd_protocol_recheck_2026-11-08.md`: keys
`request`/`version`/`uuids`/`rules`/`flags`, request values `add|remove|bulk|
match|ready|access|annotate|bulk-annotate|find`), and live probes already
reached request-specific validation (`annotate` → "bad annotations dictionary",
`match` → a `matches` object). So the decisive *fuzz* is buildable but
**unrun**, and the reachable surface is unpromising: the only mutating op
(`add`) is **entitlement-gated before request data is consumed**; the read-only
ops return public catalog metadata (`match`'s 7.9 MB object is the
`AlchemistInferenceProvider` Info.plist, directly readable —
`results/pkd_match_recheck_2026-11-09.md`); and the sibling amfid SuperBlob
path took **6 000** mutations with 0 unusual outcomes (§199). Stays grey (the
decisive test is named, not silently promoted) — but it is a low-prospect
target, not a hidden win.

**Typed matrix update 2026-11-21 [O].** An isolated uid-501 iOS probe sent 36
messages with real UUIDs, UUID arrays, nested dictionaries, large arrays, data,
wrong types, and protocol-version variants across all nine recovered request
names. Every case returned a normal request-specific reply. This is a clean
negative for the exercised typed shapes only. Receipt:
`results/g4_pkd_typed_matrix_2026-11-21.md`.

**Exact annotation matrix update 2026-11-21 [O].** The 24A446 framework and
device exports resolved the exact keys: `annotations`, `election`, `bootuuid`,
`timestamp`, and `extension`. A corrected probe sent four protocol-v3 schema
variants to both `annotate` and `bulk-annotate`, with the required single
request UUID array and an unknown UUID in the bulk map. All eight calls
returned synchronously. The normal empty or unknown-plugin replies, a live
pkd process, zero pkd crash reports, and the unchanged helper identity/R-W
oracle are a **clean negative for this exact-schema, unknown-UUID matrix**.
Receipt: `results/g4_pkd_exact_annotation_matrix_2026-11-21.md`.

**Real plug-in UUID callback recheck 2026-11-22 [O].** A separate uid-501
probe repeated the exact `annotate` and `bulk-annotate` shapes with the
recovered `AlchemistInferenceProvider` UUID
`B0A3B2D5-92C6-51CC-A486-2AC341D34B62`. Three corrected launches produced a
reply callback for both requests, with no timeout, `pkd` crash, device panic,
or privilege change. This is a clean bounded negative for exact real-UUID
request/reply liveness. The probe did not decode reply semantics, so it does
not prove a successful annotation mutation or close G4. Receipt:
`results/g4_pkd_real_plugin_annotation_recheck_2026-11-22.md`.

G4 remains later investigation. The run did not exercise a successful
annotation mutation on an existing plug-in. Several empty replies do not prove
semantic consumption of every field. The `add` path remains entitlement-gated
before payload parsing.

**coresymbolicationd branch — CLOSED [O] (2026-11-15).** The second delivered
surface under G4 is now resolved. The daemon binary was extracted from the
24A446 IPSW (`ipsw extract --files --pattern '.*coresymbolicationd.*'`), its
protocol fully recovered (peer handler `0x100000e54`; `cmd` 0/1 empty, 2/3
`filters`, 4/10 `entry`, 5 `archive`|`archive_shmem`+`entry` ingest, 6 status,
7 is_valid, 8 **root-only**, 9 `free_capacity`), and the `cmd=5` archive-ingest
path was driven from **uid 501**: a uid-501 process can upload a `TMMapArchive`
into the root daemon's store and read it back (`write_errno=0`, daemon `count`
21→22; `results/coresymbolicationd_re_2026-11-15/`). The surface is **reachable
but uniformly validated** — typed XPC accessors, a 64-bit handler size-chain
(`umaddl`) that bounds every count before `are_offsets_in_bounds` (whose 32-bit
arithmetic is therefore unreachable), checksum, `fstat` bounds, stored-entry
overwrite on box (no size/offset inflation), and uid-scoped `matches()`. A
7-blob malformed sweep including valid-checksum table-walk cases produced no
fault and **no respawn** (uptime unchanged). No memory-safety or
privilege-transition bug → **CLOSED**. Decisive test = binary RE
(`ArchiveEntry` `0x1000044e8` / `validate` `0x100003120`) + on-device `cmd=5`
reachability + malformed sweep. Residual: hand audit, not exhaustive symbolic
fuzz; the root-only `cmd=8` compact path is unreachable from uid 501.

## G5 — kalloc reach in the undersized-allocation write hunt — CLOSED (negative-with-caveat) [O]

**Anchor:** STATUS (2026-11-02) item 104: trace reaches allocator+size for
11/416 `copyin` sites — "inconclusive rather than negative".

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — KDK symbol table resolves `kalloc_type`/`kheap_alloc` | full-census rerun possible | either the first true alloc/copy mismatch or a genuine CLOSED |
| **CLOSED** — resolvable sites confirm convergence | hunt closes as negative-with-caveat | record the low-recall limit in the audit trail |

**Decisive test (original, refuted 2026-11-15):** rerun the trace with a
KDK-supplied symbol table instead of the offline table. The KDK 27.0.1
(`26A434`) core kernels that carry `t`/`T` symbols are **x86_64**; its arm64e
SoC cores carry **0** function symbols, and a macOS↔iOS mnemonic transfer
matched **0** functions. OPEN is **refuted**; detail:
`results/kdk_kext_symbols_2026-11-15.md` §6, STATUS §337.

**Re-scoped decisive test (ran 2026-11-15) [O]: identify the allocator
*structurally*, then rerun the undersized-alloc `copyin` trace.**
`lab/kc/alloc_undersize.py` locates the allocator by its own anchor strings
(the `ADRP` decode must `<<12` **and** sign-extend the immediate — either miss
yields 0 refs), yielding `0x…a244988` (`kalloc_type_impl`; `x1` = size) and its
sibling `0x…a24541c`, both calling the zone core `0x…a2b6a18`. The trace now
reaches allocator+size for **49/420** sites (item 104: 11/416); of those, the
**23** that are decidable converge exactly (alloc size == copy length, same
register; all 23 confirmed by disassembly, several also carry a `brk`/`b.hi`
bounds guard), **0** show `copy_len > alloc_size`, and the other 26 lose the
size to `ldr`/opaque. Decidability rose from canonicalising `wN`≡`xN` and
modelling `csel`/`neg`/`mvn`; soundness has three parts — tagging every untracked
value with its producing instruction address (two symbols equal only when they
are the same tracked value), **and reporting at the requested `copyin` call site
rather than the first one in the function** (85 functions contain several
`copyin` calls; the earlier first-return behaviour fabricated a converge for
every later site). The unresolved 340 are a real property, not a tracker failure
(sampled: x1 from `ldr`/computed pointer, x2 a computed length — the common
`copyin(<user src>, <pre-existing buf>, len)` shape). Result:
**CLOSED — negative-with-caveat.** Residual: recall is 11.7%, so the negative is
*sampled*, not a proof over all 420 sites. Detail:
`results/g5_alloc_undersize_2026-11-15/README.md`, STATUS §345.
The sibling **read** half (`copyout`, kernel→user) is G13 below.

## G6 — §144 NECP opt-0x1120 function reachability — RESOLVED [O]

**Anchor:** STATUS §144 ("Grade … `[I-unverified]` … Next decisive test:
on-device `necpfuzz`").

**Resolved 2026-11-15 — reachability OPEN, write-sink CLOSED [O].** The
decisive test ran: `necpfuzz` on MiPhone (24A446, uid 501, STATUS §145.1).
`opt=0x1120` from `SOL_SOCKET` on a TCP fd **is** reachable from the app
sandbox (Gate 3 at `0xa51f5e4` fires on an all-zero TLV → EINVAL;
`new_nonzero_key` passes the gate and reaches
`necp_set_socket_resolver_signature_from_parameters`, then ENOENT — expected
with no registered resolver). But the flags=0 **write/allocation** path
(`0xa6455fc`) requires `necp_open()` for a NECP session, which the
`setsockopt` surface cannot reach; the `+0x200`/`+0x208` stores and `cmp #0xcb`
are **absent** in 24A446 (27.2 additions, not fixed bugs). So the §142.6 OOB
claim is **retracted/CLOSED** (read-only, no write). The item is no longer
grey.

## G7 — §255 MiPhone PF reachability — inconclusive

**Anchor:** STATUS §255 ("remains inconclusive": `async=0`, `close=0`,
`post-close messages=0`).

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — post-close messages observed with async instrumentation | observer-class lead re-opens | new sink class for the MiPhone PF family |
| **CLOSED** — still zero | observer permanently inert for uid 501 | closes as measured-negative |

**Decisive test:** instrumented capture of post-`close` messages on the
observer port during a foreground/background toggle.

The current-source observer harness was retried with a 10-second receive
window. Its first UIKit entry variant produced no result, and its explicit
`UIApplicationMain` variant terminated with signal 5 before emitting selector,
close, or message data. This is a harness failure, not a kernel result.
G7 remains later investigation until a stable observer produces a definitive
clean negative or clean positive. Receipt:
`results/g7_current_observer_harness_recheck_2026-11-21.md`.

**Independent lifetime recheck 2026-11-22 [O].** The refreshed helper ran the
private-notify matrix (`iosnotify rounds=256 spray=128 workers=4 spraynotify`)
and completed with 512 stale-set successes, 256 stale-remove successes, and
zero ID reuse or process fault. The public `iosrace 8 30` matrix completed
861,689 create/drop operations and 10,431,768 lookups without a panic. A
current `ios17observe surfaces=256 wait=1000` run saw zero post-close messages,
but correctly stayed `INCONCLUSIVE_NO_POST_CLOSE_MESSAGE`. These are bounded
matrix results. They do not prove absence of the UAF, because the spray does
not expose a verified same-zone replacement of the freed client and the
observer window is bounded. Receipt:
`results/iosurface_krw_independent_recheck_2026-11-22.md`.

## G8 — METHODOLOGY prerequisites (the two additional primitives)

**Anchor:** `docs/design/METHODOLOGY.md` §1: real-world impact needs
(1) a physical-address / DART-handle disclosure and (2) a DMA-capable client.
Each is its own OPEN/CLOSED fork and neither is established `[O]`:

* (1) OPEN would require a stable-offset oracle; the measured decmpfs
  sidecar produced **0 stable offsets in 50 runs** (`results/kernel_read/`
  §1) — CLOSED as measured, re-openable only by a new stable-offset run. That
  run's tool now exists: **`lab/kc/leak_classify.py`** computes the stable-offset
  set (`STABLE-DISCLOSURE` verdict) over repeated read-backs; procedure in
  `results/device_test_plan_2026-11-15.md` §9.1.
* (2) OPEN requires an app-reachable DMA-capable client; the 27.2-vs-27.3
  DART diff found the hardening SPTM-side (`[I]`) — treat as unresolved
  inference until the two GOT helpers are symbolicated (remaining §10 step 4).
  *Update 2026-11-15 [O]:* kext GOT/vtable targets **are** now nameable from the
  KDK (`results/kdk_kext_symbols_2026-11-15.md`; 42,123 names), so the check is
  cheap — but the two `__auth_got` offsets named in
  `results/g9_dart_retype_inference_recheck_2026-11-15.md` (`0x…7f40580` /
  `0x…7f40588`) are **not** in `AppleT8110DART.__auth_got` on 24A446
  (that range is `0x7f2ef20..0x7f2f0b0`; the cited offsets fall in
  `com.apple.driver.AppleTriStar.__const`). Those are 27.2-KC addresses and must
  be re-derived per build before the promotion step can run.
  *Update 2026-11-16 [O]:* **re-derived and classified on the 27.2 image.** On
  27.2 (`kernel.decompressed`, base `0xfffffff007004000`) the two
  `AppleT8110DART` auth-stub trampolines load slots `0x7f40580`/`0x7f40588`,
  whose chained-fixup rebases resolve to kernel VAs `0xa29b1dc`/`0xa29bd14` — a
  **lock acquire/release pair** (atomic owner-word CAS on `obj+8`, owner =
  current-thread word at `tpidr_el1+0x4e8`; bodies byte-identical to pre-existing
  24A446 functions at `0xa24a000`/`0xa24ab38`; **0** TLBI/DSB/SYS). They are
  **not** retype/TLBI/refcnt drain, so the "unknown DART-side hardening"
  residual here is closed: the SPTM-side hardening stands, these deltas do not.
  See §G9 promotion, STATUS §362, `results/g9_dart_got_promotion_2026-11-16.md`.

## G9 — standing inference re-check

**Anchor:** `CLAUDE.md` DART-diff net reading ("no new DART-side retype
invariant — **[I]**"). Inferences used as load-bearing facts are grey by
definition until the named verification (GOT-helper symbolication) runs.

**Status today (2026-11-15) [O].** The symbolication *resource* now exists
(KDK kext transfer, 42,123 names; see §G5 update and
`results/kdk_kext_symbols_2026-11-15.md`), which removes "no symbol table" as
the blocker. Two concrete obstacles remain before the check runs: (a) the two
`AppleT8110DART` `__auth_got` offsets cited in
`results/g9_dart_retype_inference_recheck_2026-11-15.md` do not resolve to that
kext on 24A446 (they fall in `AppleTriStar.__const`) and must be re-derived on
the 27.2 build; (b) `IODARTFamily 0x…993f830` and the T8110DART stub targets
are still unnamed by the current pass. The G9 reading therefore stays **[I]**.
No promotion.

**Update 2026-11-16 — PROMOTED [I] → [O].** Both obstacles are resolved on the
27.2 image. (a) The two `AppleT8110DART` auth-got slots re-derive to
`0xa29b1dc`/`0xa29bd14` = a **lock acquire/release pair** (owner-word CAS on
`obj+8`; byte-identical to pre-existing 24A446 kernel functions; no TLBI/DSB/
SYS). (b) `IODARTFamily 0x993f830` is byte-identical to the named 24A446 symbol
`IODARTMapper::_setActiveWithRetry(bool, StateTransitionReason, bool)` — a DART
mapper **active-state transition with retry**, not a GMMU drain / mapping-
validity gate (body compares requested-active vs `[this+0x1e0]&1`; no
TLBI/DSB/SYS in 0x260 bytes). Both G9 §3 promotion paths are satisfied, so the
load-bearing reading *"the 27.2 DART deltas are config/predicate plumbing, not a
new retype-time invariant"* is now **[O]**. Residual: the two lock helpers' exact
symbol names are absent from the sparse 24A446 map (role is [O] from the body,
name stays [I]). STATUS §362, `results/g9_dart_got_promotion_2026-11-16.md`.

## G10 — AGXAcceleratorG14P type-1 selector surface (56 selectors) — CLOSED (measured)

**Anchor:** STATUS §335, `results/iogpufamily_dispatch_0x18_2026-11-15.md`.

**Resolution.** `IOExternalMethodDispatch` is 24 bytes (stride 0x18), not the
0x20/0x28 this repo decoded. At stride 0x18 the IOGPUFamily array at
`0xfffffff007ff8ca0` is a **56-entry** table (indices 0..55); the bytes from
index 56 onward are a second, **byte-identical** 56-entry array (verified period
56), which an earlier pass mistook for one 112-entry table. The device settles
the count: selectors **0..55 are all live** (sel `22`'s own handler returns
`kIOReturnUnsupported`; every other selector 0..55 returns a real handler
verdict), and selectors `≥ 56` return `kIOReturnUnsupported` from the framework,
so the client's declared method count is `0x38` = 56, not 0x70 = 112.

**How the count was measured [O, device].** `probe -methods AGXAcceleratorG14P
1` sweeps `0..<40` and reports the first shape past `BadArgument`; every
selector 0..39 responds (only sel 8 reacts to larger structs, `0xe00002be`).
A full `ioscall` sweep 0..95 gives: `0..54` → `0xe00002c2`, `55` →
`0xe00002c2` (at `sto=64`; the `sto=0` shape hangs), `56..95` → `0xe00002c7`
(framework `Unsupported`). That is exactly 56 in-range selectors.

**Direct consequence for prior negatives.** Any conclusion of the form "no
dispatch table found ⇒ this kext's selector surface is closed" is unsupported
until re-run at stride 0x18 with `--require-ref` off. This does not reopen the
in-window CVE set; it corrects the surface inventory.

**Census re-run at 0x18 — DONE [O] (2026-11-15).** The consequence above was
discharged: `lab/kc/kctriage.py` (which still carried `("classic", 32)`) was
fixed to 24, every new table validated for its real stride
(`lab/kc/table_stride_validate.py` — 183/183 stride-consistent, 0 artifacts),
and `openable_audit.py` / `openable_idxstore.py` re-run on the corrected JSON.
Controlled delta: 30→36 openable tables, 368→436 selectors, 8→10 selectors with
findings, and two kexts (`IONVMeFamily`, `AppleSPU`) newly appearing in the
indexed-store scan. Both new findings read as bounded (AppleSPU capacity-guarded;
IONVMe destination is `this` with `structureInputSize == 0x18`). No primitive —
the "clean app-openable surface" negative now holds under the corrected stride.
`results/kctriage_0x18_reaudit_2026-11-15.md`, STATUS §336.

**Census blind spot — the `getTargetAndMethodForIndex` family [O] (2026-11-15).**
The negative above is bounded by what the census *can* decode: `+0x00` handler,
stride `0x18`/`0x28`. `T-CENSUS-SELMAP` (§342,
`results/selmap_census_24A446_2026-11-15.md`) enumerates the **12**
`getTargetAndMethodForIndex`/`getTargetAndTrapForIndex` dispatchers: they return
**14 dispatch maps across 10 kexts**, with the handler at entry **`+0x08`** (entry
`+0x00` is zero, so the census's `+0x00` decode sees "padding" and starts no run).
Strides are `0x18` and `0x30`; one member (FairPlay) uses a stride-8 pointer array
into a `0x30`-stride struct pool. **`0/14` table VAs and `86/114` distinct handlers
are in the census.** The blind spot is the *field offset*, not only the stride — it
also hides the stride-`0x18` members `IOGPUDeviceUserClient` and
`IOSurfaceRootUserClient`. This **widens** the "openable surface is clean"
negative: the missing half is now enumerated with bases, strides, bounds and
handler addresses. It is not itself a defect (no `structureInput`-indexed store
was implicated); auditing the newly-named handlers is the named `T-ACCEL-VCALL`
follow-up.

**Unbounded-struct selectors read [O].** The only selectors where the caller
picks how many bytes cross the boundary are those declaring
`structureInputSize == -1` / `structureOutputSize == -1`: `6` (`0x996d6d4`),
`8` (`0x996da6c`), `22` (`0x996dd20`), `25` (`0x996ddfc`), `45` (`0x996eb0c`),
`52` (`0x996f1b8`), `53` (`0x996f348`). All are read (results doc §5.1–§5.5).
`22` is a `kIOReturnUnsupported` stub; `52` is audited benign (§4); `8`'s
`0x998c910` (596 insns) is read in full (every `structIn` read ≤ 0x50 within the
`>= 0x58` base check; `+0x3c` compared to a computed size with `panic()` on
violation); `6` pins `structInSize == device[0xf8]+0x270` and `>= 0x408`; `25`
pins `== scalarInput[2]*scalarInput[3]` with no overflow; `45` pins a `8+24k`
entry count whose header word must equal `k`; `53` pins `structInSize >=
count*8`. Every unbounded handler **fails closed**. No unchecked length.

**Scalar-index selectors read [O].** The remaining 49 selectors declare fixed
struct sizes (0/4/12/24 bytes), so the caller cannot choose a boundary-crossing
length; the only attacker input is a `u32` object index. Every such index is
resolved through the bounds-checked lookup `0xfffffff00996b22c` /
`0xfffffff00996b0a4` (and the wrappers `0x996b058`/`0x998dae4`/`0x998bce4`),
which test `cbz w1` (index 0 invalid) then `cmp w1,[obj+0x28]; b.hs` (fail or
`panic()`), and compute the element pointer with the compiler
`-fbounds-safety` poison-pointer idiom (`ubfiz x9,x1,#3,#0x20; …
movk x16,#0x2bad,lsl#48; csel …,eq`). No unchecked index reaches a load/store.

**Post-window candidate set: read in full — one is a real bound fix [O, static].**
`0x82014fc`, `0x8cb9948`, `0x998ee20`, `0x8d304d0`, `0x8d35a68`, `0x9987c58`,
`0x9a97e44` are not bound defects. `0x8d5bc2c` is not in that class: the 27.3
build clamps the trip count of a loop whose body writes through the counter into
`obj+0x200`, `obj+0x298` and `obj+0x2a4`, and the last two are provably 3-entry
(`0xC` apart, then scalar fields). The count is an IOSurface field (`+0x98`)
read via `0x9c48d2c`; 27.0.1 and 27.2 use it raw. 27.3 does `cmp w0,#2; b.hi`
→ `n = 3` (`min(n,3)` for `n>0`). That is a capacity clamp on an indexed kernel
write, not an enum gate; the earlier "merged blob / not a bound defect" reading
is refuted. **CLOSED [O, static] as a bound-defect fix; OPEN [D] as to
exploitability** — whether IOSurface allows `[+0x98] > 3` to reach this virtual.
Decisive test `T-M2S-PLANES`: a 4-plane `kIOSurfacePlaneInfo` surface installed
as the M2Scaler source → pass if 27.0.1/27.2 corrupt `array2[0]`/`obj+0x2b0`
while 27.3 clamps; fail if the surface is rejected before the method. STATUS
§335.6, `results/m2scaler_0x8d5bc2c_planeclamp_2026-11-15.md`.

**Update 2026-11-15 — symbolication done, surface side resolved, caller still
open.** The virtual is `AppleM2ScalerCSCHalMSR::setTransformFormat`, slot
`+0x140` of all 25 `vtable for AppleM2ScalerCSCHalMSR<N>` (STATUS §337). The
"does IOSurface cap at 3" half of the OPEN clause is now answered **no [O]**:
`IOSurfaceRoot`'s user-client path caps the plane count at **20** and allocates a
`count*0x38` heap plane array for `count > 3`, so `IOSurface+0x98 ∈ 1...20` is
user-reachable (§8.1–8.2 of the result doc). The remaining OPEN part is delivery
only: `setTransformFormat` has **no caller inside
`AppleM2ScalerCSCDriver/__text`** — 0 direct branches, and the 6 in-kext
`+0x140` virtual sites are calls on `IosaFirmwareControlMSR23` (proved via
macOS `safeMetaCast` + `IosaFirmwareControlMSR23::metaClass`),
`ApiodmaRegStream`, `BlockDescriptorRegStreamMSR23` and one static table (§8.3).
So `T-M2S-PLANES` is now gated on one bounded question — who dispatches slot
`+0x140` — and no longer on the surface-side invariant.

**Update 2026-11-15, later — the 27.3 clamp is contained [O].** A 24A446↔27.3
(`kernel-24C5037i`) A/B pass shows the clamp did not change any surrounding call
relationship: both images carry the same **25** vtable refs (24/25 vtable
high-32 slot windows byte-identical over 40 slots, 1 one-bit fixup artifact),
**0** direct callers, and the same **6** `vptr+0x140` in-kext sites in the same
six methods; a whole-image scan finds 76→78 sites with the only delta being two
new sites in the unrelated `ApplePPMCPMS`. §9 of the result doc, STATUS §339.
`T-M2S-PLANES` OPEN branch is unchanged.

**Update 2026-11-16 — caller resolved; no dispatcher exists [O, static].** The
last static clause of `T-M2S-PLANES` (who dispatches slot `+0x140`) is answered.
The function pointer `0x8d5bc2c` occurs in the whole image as exactly **25**
qwords, all at `vtable for AppleM2ScalerCSCHalMSR<N> + 0x140`, with **0** code
references; a Hal vtable address point is computed in exactly **one** kext
(`AppleM2ScalerCSCDriver`, 132 constructor sites), **0** elsewhere; and the
whole-image `ldr [, #0x140] → indirect` census (76 sites / 34 kexts) leaves the 6
AM2S sites — all with non-Hal receivers (`ApiodmaRegStream` `this`,
`IosaFirmwareControlMSR23` via `safeMetaCast`, a static non-Hal table whose slot
target is `IosaPolyphaseScalingPipeUnit::prepare`, `BlockDescriptorRegStreamMSR23`
`this`). So **no static dispatcher of `setTransformFormat` exists**; the OPEN
(delivery) premise fails. **CLOSED (negative) [O, static]**; residual is
empirical only (runtime-loaded non-fileset kext, cross-kext Hal-typed argument
passing, exotic computed-offset dispatch — none observed). §10 of the result
doc, STATUS §361, `results/m2s_caller_resolved_2026-11-16.md`.

**Decisive test — RUN and PASSED [O, device] (2026-11-15).**
`IOServiceOpen("AGXAcceleratorG14P", 1)` succeeds for uid 501 [O]; sel `0`
returns `0x0`; sel `8` with `scalarInput={0}`, `structIn` = 88 bytes,
`structOut` = 4184 bytes returns **`0xe00002c2`** (`kIOReturnBadArgument`), not
`0xe00002e2`. Selector 8 is therefore a real handler on the device and the 0x18
decode is validated end-to-end.

**Status today:** **CLOSED** — inventory measured on-device (56 selectors), all
7 unbounded-size handlers read (hardened), the scalar-index path shown to be
bounds-checked, and the 0x18 decode validated on-device. An output-selector
leak scan returned no kernel-shaped qword (no info leak). No primitive found;
the kern-rw fork stays closed at this surface.

## G11 — M2Scaler accelerator selector surface (`IOSurfaceAcceleratorClient`, 12 selectors, stride `0x30`)

**Anchor:** STATUS §340/§341, `results/m2scaler_accelclient_surface_2026-11-15.md`,
`results/m2scaler_accel_table_2026-11-15.md`.

**Why it exists.** Every app-openable census in this tree decodes only two
dispatch layouts — classic `IOExternalMethodDispatch` (24 B) and the 2022
variant (40 B). `IOSurfaceAcceleratorClient` returns its selector map from
`getTargetAndMethodForIndex` @ `0xfffffff008d01ffc` with entry stride **`0x30`**
(table `0xfffffff007e42e70`, 12 entries), so its whole method surface is
invisible to the census. `com.apple.driver.AppleM2ScalerCSCDriver` therefore has
**zero table rows** in `kctriage_all_24A446_0x18_validated.json` despite being
app-reachable (`results/wsB_memmap_inventory.md` §1 "service opens";
`results/scaler_spu_small_recheck_2026-11-09.md` "reachable but bounded client").

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a handler's callee closure has a store indexed/lengthed by `structureInput` with no dominating bound | a new *app-reachable* write-shaped candidate | feeds G1 with a reachable surface (unlike `T-M2S-PLANES`); rank against the closed set |
| **CLOSED** — every such store is capacity-checked or count-bounded | the surface closes negative, with handler names | extends the §336 "openable surface is clean" negative to the selector-map layout |

**Decisive test — `T-ACCEL-TABLE` (host).** In the 12 `IOSurfaceAcceleratorClient`
selectors' direct + virtual callee closure, is there a store whose index or
length derives from `structureInput` without a dominating bound? Start with
`user_transform_surface` (432 B `TransformSurfaceData`) and `user_kernel_tests`
(4008 B `IOSAKernelTestsArguments`). Session residue: AM2S `__text` carries
**1,023** register-indexed stores, never audited; `processSdTimingInfo` spot-check
is bounded (constant-`#5` loop).

**Related, not this item:** `T-M2S-PLANES` (`setTransformFormat` plane clamp) is
**downgraded**, not part of G11 — STATUS §340.3 closes the `configureStart`
`+0x140` receiver as `IosaFirmwareControlMSR23::enqueueFrame` and leaves
`setTransformFormat` with no static caller, so the 27.3 clamp reads as defensive.

**Status today:** **CLOSED (negative)** — `T-ACCEL-TABLE` run (§341,
`results/m2scaler_accel_table_2026-11-15.md`). The 12 handlers' **direct** callee
closure is **464 functions** with **2,183 stores**, **27 register-indexed**
collapsing to **15 unique sites**; every one is bounded by a constant trip count
(2–8) or a device-derived index, and **none is indexed/lengthed by
`structureInput`**. Both open flags resolved negative: the `user_get_*` import is
`IOMemoryDescriptor::withAddressRange(addr,len,dir,self->task)` (validated in the
**caller's own task**, so a kernel address returns NULL — not a primitive), and
`initPipeForTransform`'s bitset index is the Hal field `hal->0x68`, not
`structureInput`. The selector-map layout therefore inherits the same
"openable surface is clean" result as the `0x18`/`0x28` census.

**Named residual — `T-ACCEL-VCALL` — RUN, CLOSED (negative) [O] (2026-11-15).**
The closure follows direct `bl`/`b` only. Inside its 464 functions there are
**392 indirect dispatch sites** (`blraa`/`blr`/`braa`/`br`) across **109
functions**, plus every imported-stub callee (e.g. the resolved
`com.apple.iokit.IOSurface` methods), none of whose bodies were entered. This
was a *completeness* gap, not a candidate. The residual has now been discharged:
`lab/kc/selmap_vcall_audit.py` roots at **all 114 handlers of all 14 maps** and
follows direct **and** indirect edges (backward register trace → GOT/vtable slot
→ chained-fixup decode → enter if kext `__text`), yielding a **571-function
closure** (**512 indirect sites, 72 resolved**). Its **38 register-indexed
stores** are **all bounded** (constant trip count, `subs` counter, object-owned
count, `& 7` mask, or fixed offset); **none is indexed by `structureInput`**.
This includes the two stride-`0x18` members the census also missed
(`IOGPUDeviceUserClient` `group_add_resources_internal`/`set_resource_groups`,
both count-opened by `cmp #0x101`/`cmp #0x29`; `IOSurfaceRootUserClient`
fixed-offset / validated-slot). The residual therefore **closes negative** —
the whole selector-map family inherits the "app-openable surface is clean"
result. STATUS §343, `results/selmap_vcall_24A446_2026-11-15.md`.

## G12 — Device-harness readiness & census-map coverage — buildability RESOLVED [O]; coverage CLOSED (clean negative) [O]

**Anchor:** `results/device_test_plan_2026-11-15.md`, `STATUS.md` §344,
`lab/kc/device_surface_matrix.py`, `lab/kc/verify_app_build.sh`,
`results/device_surface_matrix_2026-11-15/matrix.json`.

**Buildability — RESOLVED [O] (2026-11-15).** The committed harness did **not**
build: `JBApp/WqPtrRace.swift` (added `620a9b11`, after the last successful
build 2026-11-09) calls `c_proc_pidinfo`, which `JBApp/SSHServer.swift` declares
`private`. One-line fix (`private func c_proc_pidinfo` → `func c_proc_pidinfo`)
makes `xcodebuild … CODE_SIGNING_ALLOWED=NO` **SUCCEED, 0 errors**, producing
`VTDraw.app` (arm64). Verified by `verify_app_build.sh HEAD` (`rc=0`). The
working-tree `SSHServer.swift` carries the same fix but is a newer WIP that
references `DnnotifyRace`/`PtmxKqueueRace`/`IokMapperProbe` and newer
`AVEKernelWriter` members defined nowhere — completing it needs the operator's
missing sources; the dirty paths were left untouched. So the buildable harness =
**HEAD + the one-line fix**.

**Coverage — CLOSED (clean negative) [O] (2026-11-21).** `device_surface_matrix.py` maps the 14 census selector maps
to the on-device dispatch (106 commands): **6/14 covered, 8/14 gaps** —
`FairPlayIOKit` (21 sels), `IOAudio2Family` ×2, `IOStreamFamily` ×2,
`AppleMultitouchDriver`, `AppleActuatorDriver`, `AppleSMC`. The IOGPU maps are
reached only indirectly (Metal/AGX).

* **OPEN branch:** ≥1 of the 8 uncovered maps backs an app-openable IOUserClient
  → sweep it on device (a genuinely new, un-swept device surface). *Mechanism
  correction [O] (2026-11-15):* the close-out is **not** the flat "add the kext
  to `CLASS2KEXTS`" — `gen_svc_sweep.py` sources shapes only from the classic
  `kctriage` inventory, and **6 of the 8 gap kexts have 0 tables there**, while
  their census maps are the C++ selector-map family (`getTargetAndTrapForIndex`
  stride `0x18` / `getTargetAndMethodForIndex` stride `0x30`), **not**
  `IOExternalMethodDispatch` records — so no declared `(si,st,so,sos)` exists to
  emit. Correct close-out: `--add CLASS=KEXT` for kexts with classic tables,
  `--generic CLASS` (size-ladder probe) for the selector-map family; the
  generator now takes `--svcscan <capture>` to report openable-vs-wired and both
  routing flags. Detail: `results/device_test_plan_2026-11-15.md` §3, STATUS §346.
* **CLOSED branch:** `svcscan all` reports none of those 8 kexts openable → the
  maps are host-only and the app-reachable surface is fully covered by the
  existing commands.
* **Bounded evidence toward CLOSED [O] (2026-11-16):** the existing whole-plane
  `svcscan all` capture (`results/svcscan_openable_24A446.txt`; MiPhone
  2026-11-07; 1649 nodes / 392 classes, attempts=1) has **0/6** gap kexts
  openable — 4/6 have their `*UserClient` class present as a node but not
  openable, and `IOStreamFamily` / `AppleActuatorDriver` are absent entirely
  (neither service nor client). attempts=1 and a single uid-501 sandboxed
  context, so this is evidence **toward** CLOSED, not the close-out. Detail:
  `results/device_test_plan_2026-11-15.md` §10.
* **Decisive test:** run **`svcscan all`** on the phone (the definitive
  app-openable census) — one command, already in the harness. (No numeric
  argument: a bare integer is parsed as the node cap, §10.1.)

**Historical device blocker (superseded 2026-11-21):** the original
2026-11-16 entry was written while both A15 units were unavailable. The
uncapped decisive run now has a device receipt and is graded below.

**Resolution 2026-11-21 [O].** The decisive, uncapped `svcscan all` run on
MiPhone scanned 1,081 nodes and 312 classes. It found 20 openable classes and
zero openable members of the six G12 gap families: FairPlayIOKit,
IOAudio2Family, IOStreamFamily, AppleMultitouchDriver, AppleActuatorDriver,
and AppleSMC. The helper remained responsive; the post-run identity was
uid/euid/gid 501/501/501 and `krwprep status` reported kread NONE and kwrite
NONE. This is a clean negative for G12 openability only. It does not establish
or close a kernel read/write primitive. Full receipt:
`results/g12_svcscan_negative_2026-11-21.md`.

## G13 — kernel→user copy (`copyout`) undersized-source / over-read — CLOSED (negative-with-caveat) [O]

**Anchor:** the sibling of G5's write hunt: the same tool now traces the *read*
half. `docs/GREY_AREAS.md` G5, STATUS §345/§349,
`results/copyout_undersize_2026-11-15/README.md`.

**Why grey:** G5 proved the undersized-allocation `copyin` (kernel *write*) hunt
negative, but the kernel→user `copyout` path — a kernel buffer read out to user
space for `len` bytes — is the natural read-shape (an undersized kernel source
read out = info-leak) and had never been traced.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a `copyout` site reads `len > alloc_size` | over-read of a kernel buffer | first real kread lead: user-controlled over-read of an adjacent kernel object |
| **CLOSED** — decidable sites converge | read half also negative-with-caveat | copy primitives are not the primitive; only the uninit-stack class remains open |

**Decisive test (ran 2026-11-15) [O]: identify `copyout` structurally, then rerun
the G5 taint with the kernel buffer as the traced register.** `copyout` =
`0x…a3ada3c` — user-range validation on `x1` (`cmp x21,[x8,#0x10]` /
`adds x10,x21,x19` wrap check / `cmp x10,[x8,#0x18]` → `0xe`), kernel-address
validation on `x0` via `0x…a3ad080`, engine `0x…a1f4bb4` doing `ldp [x0]` /
`stp [x1]`, PAN dance. `copyin`'s destination is `x1`; `copyout`'s source is `x0`
(len = `x2` in both). The trace reaches allocator+size for **37/550** sites; the
**5** decidable ones converge exactly (alloc size == copy length == same value;
all 5 confirmed by disassembly), **0** show `copy_len > alloc_size`, and 32 lose
the size to `ldr`/opaque. Result: **CLOSED — negative-with-caveat.** Residual:
recall is 6.7%, so the negative is *sampled*, not a proof over all 550 sites.
**Not covered:** `copyout(stack_buf, user, len)` uninitialised-stack leaks (a
write-tracking analysis, not an allocation-size one) — now analysed as **G14**
(static-subset negative; dynamic complement later investigation). Detail:
`results/copyout_undersize_2026-11-15/README.md`, STATUS §349.

## G14 — `copyout` uninitialised-stack leak (read class) — two bounded positives; static 75-site subset resolved; dynamic complement LATER INVESTIGATION [O]

**Anchor:** the class G13 explicitly does *not* cover
(`results/copyout_undersize_2026-11-15/README.md` §4). `docs/GREY_AREAS.md` G1
(master fork), G13.

**Why grey:** a `copyout(stack_buf, user, len)` that copies more bytes than were
written into `stack_buf` leaks kernel stack (adjacent locals, saved regs) to user
space — a genuine kread primitive. This is a *write-coverage* question, not an
allocation-size one, so neither G5 nor G13 decides it.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a probeable `copyout` leaks bytes never written to its stack source | real kernel-memory disclosure to a sandboxed app | first kread primitive; re-opens the G1 elevator |
| **CLOSED** — decidable sources are fully written (or bounded) before every copy | no stack-leak primitive in the decidable set | G1 stays CLOSED; residual is the non-constant-length class |

**Static handle (2026-11-15).** Of the 550 `copyout` sites, **307** pass a stack
buffer as the kernel source, and **0** have a compile-time-constant length at the
call — the length is always computed. But **262** of those constant-propagate to
an effective integer length, which is the tractable set.

**Decisive test (ran 2026-11-15) [O]: whole-buffer write-coverage of the stack
source.** `lab/kc/stack_leak.py` takes the *whole-function union* of bytes written
by direct stores whose destination resolves to a constant `sp+offset` (incl.
vector/FP regs; `stp q0,q0` = 32 B), plus conservative call-coverage (a call
receiving a stack pointer marks `[c, +∞)` possibly-written). A byte of
`[off, off+L)` in neither set is a candidate. Result: **251** decidable sites
(constant length, `sp` stable) — **159** provably written byte-for-byte by direct
stores, **17** filled by a helper call, **0 candidates**. **No uninitialised-stack
`copyout` leak in the decidable set.** One initial candidate (`0x…a725df0`) was a
tool bug — an `stp q0,q0` vector pair was modelled as 16 B not 32 B; fixed, and
the frame is fully zero-initialised. Spot checks (4 sites) confirm the written
intervals tightly cover each buffer. Result: **DECIDABLE SUBSET NEGATIVE ONLY.**
The follow-up static review reclassified **all 41** non-constant-length
sites as clean negatives: **35** by direct stores, **5** by exact helper
semantics, and **1** by a guarded-path proof.
The final site at `0xfffffff00aa46ba4` is also a clean negative.
Its callback output slots are zeroed, and the only later `copyout` branch is
guarded by a fresh staging-object bit that the allocator clears. Five fresh
MiPhone launches of the eligible `F_ADDFILESIGS_FOR_DYLD_SIM` caller returned
success with the initialized canary tail unchanged.

The SP-aware affine follow-up reached all **75** previously skipped sites. Its
final accounting is **41** path-sensitive direct-store clean negatives, **1**
path-length false candidate that is a clean negative, **7** manually resolved
CFG or jump-table clean negatives, **21** manually resolved helper or callback
clean negatives, **2** direct clean negatives, **1** `F_PREALLOCATE` clean
negative, and **2** clean positives. The two clean positives are:

* `csops` at `0xfffffff00a74bd7c`, operation 5: a fixed 0x14 copyout reads
  from `sp+0x90`, which the case does not initialize. Five MiPhone runs
  returned `rc=0` with deterministic non-canary bytes.
* `csops` at `0xfffffff00a74c010`, operation 0x12: a fixed 0x42 copyout
  follows a variable-length memcpy from `sp+0x90`. Five MiPhone runs returned
  `rc=0` with deterministic non-canary bytes.

The seven remaining CFG or jump-table cases are clean negatives. The 21
helper-only sites are also clean negatives after exact disassembly. The full
table, source ranges, and device receipt are in
`results/g14_jump_table_followup_2026-11-21.md`.

Do not promote G14 to CLOSED. The two `csops` results are clean positives for
bounded kernel stack-copyout disclosure behavior, not controlled arbitrary
kread. The broader dynamic complement remains later investigation. Standing remains
`kread: NONE` and `kwrite: NONE`.

Detail: `results/g14_nonconstant_length_followup_2026-11-21.md`,
`results/g14_sp_aware_followup_2026-11-21.md`,
`results/g14_jump_table_followup_2026-11-21.md`, STATUS §§351, 700–701.
The earlier filesystem-gate result remains a separate later-investigation
residual: `lab/kc/leak_classify.py` did not receive a buffer to classify.

A fresh MiPhone `ksysfuzz all 557 0 20261121` campaign is a separate clean
negative for the bounded write-direction oracle: 30,965 calls completed with
zero OOB, weak-overrun, or userfault hits. It does not classify all returned
bytes, so it does not close the G14 stack-read complement. Receipt:
`results/ksysfuzz_dynamic_battery_2026-11-21.md`.

The 2026-11-23 follow-up split the dynamic surface into four bounded modes:
`sysctl` 240 calls, `getattrlist` 384, `proc_info` 384, and fd `ioctl` 384.
All 1,392 journal records had `wrote=0`; OOB, weak-overrun, and userfault
counters stayed at zero. The separate Mach pointer API sweep reported zero
kernel-range hits, and IOSurface selector 6 returned 3,176 bytes with 12
non-zero qwords but zero kernel-range pointers. These are clean negatives for
the measured cells only. G14 remains open because the journals do not classify
all returned bytes and the bounded decmpfs/`csops` disclosure positives remain
separate. Receipt: `results/g14_kernel_surface_recheck_2026-11-23.md`.

A host-only recurrence pass then checked 30 archived decmpfs buffers for a
repeated high-half qword at moving offsets. It found 2,184 broad high-half
qwords and 19 values occurring in at least two files, but zero values inside
the exact 24A446 kernelcache image range. The repeated values are sentinel or
structured-data patterns, not a build-resolved kernel pointer. This is a clean
negative for that pointer-escalation step; the bounded disclosure remains a
read-side positive and G14 stays open. Receipt:
`results/g14_decmpfs_value_recurrence_recheck_2026-11-23.md`.

The path-only explanation for the decmpfs zero-byte result was also tested.
A disposable signed helper changed only the `repeatSweep` temporary root to
`Documents/decmpfs_alt`. Three fresh `chunked-produce0-one` repeats still
returned `stat=0 read=0B`. A subsequent default repeat exercised the six
loaded hostile vectors, and every vector also returned `stat=0 read=0B`. This
is a clean negative for the temporary-root hypothesis across that vector set,
not for the broader decmpfs read class: no buffer reached the leak classifier,
and the remaining state, grooming, and filesystem conditions stay later
investigation. Receipt:
`results/g14_decmpfs_alt_root_recheck_2026-11-21.md`.

The disclosure-to-R/W escalation was then rechecked against the A446/B119
AppleFSCompressionTypeZlib diff. B119 adds a bounded chunk-coverage check and
zero-fill before the later decode path. No direct arbitrary R/W sink appears
in the changed path. The full A446 and B119 kernelcaches resolve the `x3`
caller provenance to stack-local or internal allocation/state pointers for
the seven direct helper calls in each image. Keep this clean bounded negative
separate from the broader disclosure lead. Receipt:
`results/decmpfs_rw_escalation_recheck_2026-11-22.md`.

## G15 — `copyin` into a kernel stack buffer (write class) — CLOSED (negative-with-caveat) [O]

**Anchor:** the mirror of G14. G14 asked whether `copyout` *reads* uninitialised
stack (a read leak); G15 asks whether `copyin` *writes* attacker-controlled
bytes past a fixed stack buffer (a stack overflow). G5/G13 cover heap
allocations only; every earlier pass on the copy family looked at `copyout`, so
the `copyin`-into-stack destination class had never been traced.

**Why grey:** at a `copyin(user_src, kernel_dst, len)` site whose `x1` is a stack
address, a `len` larger than the destination slot overwrites adjacent locals,
saved registers, or the return area — a kernel stack buffer overflow reachable
from the syscall layer.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a probeable `copyin` can write past its stack destination | kernel stack corruption from a sandboxed app | write primitive; re-opens the G1 elevator |
| **CLOSED** — every stack destination is bounded by its frame, computed lengths included | no stack-overflow primitive in the decidable set | G1 stays CLOSED; residual is the intra-frame overlap caveat |

**Static handle (2026-11-16).** Of the 420 `copyin` sites, **225** pass a
constant stack offset as the kernel destination; **187** target a non-frame slot
(heap allocation, call return, dynamic frame, caller pointer); **8** are
undecidable by the tool and were hand-resolved.

**Decisive test (ran 2026-11-16) [O]: frame-bound check with CFG reaching
definitions.** `lab/kc/stack_copyin.py` resolves the destination with a CFG
(not a linear scan — `bl` defines `x0`–`x18`, so `mov xD, x0` after a call must
resolve to the return, never an earlier definition), folds every `sp` adjustment
into an **entry-sp coordinate** (so `add x29, sp, #k` before a later `sub sp` is
handled), and sets `safe_top` to the lowest callee-saved store in the prologue
(body `stp q0, q0` zero-init is a local, not a save). A copy must satisfy
`dst + len <= safe_top`. Any `sp` write other than `sub/add sp, sp, #imm` or a
pre-index store marks the displacement unknown. Result: **199** constant-length
sites all satisfy `dst+len <= safe_top` (**0 violations**); **26** computed-length
sites are each bounded by a guard/clamp whose bound equals the buffer (one exact
fit, `0xa9f16c4`: len ≤ 0x800 into 0x848). **0 candidates.** The third
variable-length primitive, `copyinstr` (`0xa3ad8b0`, 44 callers, identical
kernel-dest shape), was run through the same check: **19** constant stack
destinations all satisfy `dst + cap <= safe_top` (**0 violations**), four of them
with an 8-byte margin matched to their `memset`/zero-init by hand. Six tool
defects
found and fixed during the run (linear-mov-across-calls, `cmp`-as-definition,
landing-pad truncation, nearest-store-as-extent, `x29` against the wrong `sp`,
silently-ignored dynamic aligned frame). Detail:
`results/g15_stack_copyin_2026-11-16/README.md`, STATUS §353. Verdict: **CLOSED —
negative-with-caveat** (caveat: `safe_top` stops at the callee-saved boundary, so
intra-frame overlap with a neighbouring local is not auto-modelled; the 26
computed-length sites were matched to their buffer by hand). **Device-side
confirmation** (a write-direction oracle: pattern-fill user memory, lengths at
the guard boundary, watch for panic/corruption) remains queued, not run (device
blocked); procedure in `results/device_test_plan_2026-11-15.md` §9.2.

**Refinement (ran 2026-11-16) [O]: per-local extent — the intra-frame-overlap
caveat, closed as a negative.** `lab/kc/local_extent.py` supplies the size of the
destination's **own** buffer from the zero-initialisation region that contains it
(`bzero`/`memset` call, or the `movi v0.2d,#0`+`q0` idiom and scalar
`xzr`/`wzr`/`strh`/`strb` zero stores, with every base resolved through
`eval_reg`; contiguous spans merged). The zero-init region is a **lower bound**, so
the model never misses an overrun. Result: of the **199** constant-length
`copyin` sites, **189** have a resolvable local extent, **108** are narrower than
the frame, and **1** exceeds its zero-init lower bound — `0xa7983f0` in
`0xa7982ac`, a hand-verified **false positive**: the object continues past the
zero-init with a contiguous non-zero store `str w8,[sp,#0x168]`, making the local
`0x15c`; the two copy lengths are exactly the sub-extents `0x158` (string
sub-buffer, NUL-terminated) and `0x15c` (whole struct), both exact fits ending at
`sp+0x16c < safe_top sp+0x180`. **0 real intra-frame overlaps.** Iteration fixed
four model defects (per-store vs merged spans, missing scalar/`strb`/`strh` zero
stores, capstone `wzr`->`xzr` width, non-`sp` base registers); the candidate count
went 38 -> 16 -> 9 -> 2 -> 1 -> 0-real. Detail:
`results/g15_local_extent_2026-11-16/README.md`, STATUS §355. Static copy-family
surface (G13-G16) is therefore exhausted; the dynamic write-direction oracle
remains the queued device-side complement.

## G16 — in-kernel `memcpy`/`bzero` into a fixed stack buffer (write class) — CLOSED (negative-with-caveat) [O]

**Anchor:** G15 covers *user→kernel* writes (`copyin`). G16 covers the kernel
writing to its own buffers with the leaf helpers `memcpy` (`0x…aa84d30`, 1507
callers, `x0=dst x1=src x2=n`) and `bzero` (`0x…aa84ee0`, 777 callers — the leaf
does `mov x2,x1; eor x1,x1,x1`, so the call-site length is **x1**), where the
length comes from a structure field or computed count rather than a user copy.

**Why grey:** a constant stack destination whose length exceeds the frame is a
kernel stack overflow reachable from a parsable input — the same class as G15 but
without a user-copy site.

**Decisive test (ran 2026-11-16) [O]: the G15 frame-bound check applied to the
two helpers.** `lab/kc/mem_write_sweep.py`. Result: **108** machine-checked
constant-length stack destinations (`memcpy` 9, `bzero` 99) all satisfy
`dst + len <= safe_top` — **0 violations**. The bulk do not target fixed frame
slots (1401/1507 `memcpy`, 672/777 `bzero`). **0 candidates.** Five initial
`bzero` flags were **false positives** from reading the shifted-immediate frame
`sub sp, sp, #1, lsl #12` (~0x1000) as `-1` — a tool defect now fixed (also in
`stack_copyin.py`, which re-ran G15 **byte-identically**). The 83 symbolic
`memcpy` stack sites were then triaged by guard presence: the **33 sites with no
comparison on the length chain** — the highest-risk subset — were all
disassembled and hand-verified bounded (**0 violations**, min margin 4 bytes,
`nocomp33.json`); the bounds are four recurring idioms (`csel` strnlen-clamp,
`cmp`-guarded byte field, `cmp w,#8; ubfiz` counted array, `cmp; b.hi/b.hs`
gate). Verdict: **CLOSED — negative-with-caveat** (caveat: the `csel`/`ubfiz`
evaluator cannot fold a base that is itself a load or an argument, so the 50
remaining sites are resolved by hand, not automatically; the `bzero` side is
99/100 constant). Detail: `results/mem_write_sweep_2026-11-16/README.md`,
STATUS §354. Device-side dynamic complement queued (device blocked).

## G17 — IOKit property-deserialization path (`io_connect_set_properties`) — CLOSED (negative-with-caveat) [O]

**Anchor:** the last app-reachable input class distinct from the copy-from-user
family. `T-INPUT-BASE` (`results/input_base_deref_2026-11-16.md`) models the
method/trap ABIs whose taint source is the raw argument struct/scalars. The
property path instead feeds a **kernel-deserialized CF object** to a per-client
handler. Prior coverage was incidental only (`results/wsA_indirect_paths.md:284`).

**Why grey:** a `setProperties` override that extracts a scalar from the
deserialized object and treats it as a pointer/length, or indexes an array with
it unbounded, is a kernel read/write primitive. The taint source (user bytes)
and the sink (typed OSObject graph) are separated by the in-kernel deserializer,
so the copy-family sweeps do not decide it.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — an override derefs/indexes a deserialized value unbounded | user-data-as-address via the property path | first real static lead; re-opens the G1 elevator |
| **CLOSED** — statically visible indexed/address shapes are bounded | negative-with-caveat | G1 stays CLOSED; residual is the deserializer-internal type confusion |

**Decisive test (ran 2026-11-16) [O]: sweep the openable `setProperties`
overrides for register-indexed accesses, then bound each.** Entry is
`_Xio_connect_set_properties` (`0x…a375b14`); the property buffer is capped at
**4 MiB** (`cmp w20,#0x400,lsl#12`, `0x…a9cb964`). Of the **13** `setPropert*`
sites inside the 21 `OPENABLE_KEXTS`, **3** contain a register-indexed memory
access and **all 3 are bounded**: `AppleSPUInterface::_setPropertiesGated`
clamps (`cmp w8,#0x13; csel`), `AppleUserHIDDevice::setProperties` selects
between **constants** (2-way `csel`), `AppleEmbeddedNVMeController::setProperties`
is a **fixed 32-iteration loop**. **0** use a deserialized value as an address.
Verdict: **CLOSED — negative-with-caveat.** Caveat: (1) the vtable/C++ symbol
table is stale in this range, so the exact per-client virtual slot receiving the
object is **not pinned**; (2) taint through the deserializer is opaque to the
toolset, so a value-as-address bug *inside* a specific handler is not excluded —
only the statically visible indexed/address shapes. **Decisive device test
(gap):** fuzz `io_connect_set_properties` with adversarial CF payloads; no
command path exists in HEAD (the harness dispatch is in the forbidden dirty
`JBApp/SSHServer.swift`). Detail: `results/iokit_property_path_2026-11-16.md`,
STATUS §372.

## G18 — MIG `io_connect_*` scalar entry (direct-to-virtual dispatch) — CLOSED (negative-with-caveat) [O]

**Anchor:** the last entry class distinct from the `T-INPUT-BASE` method/trap
roots. `io_connect_*` routines arrive as mach messages on the `IOConnect` port
and dispatch straight to overridable virtual methods, **bypassing** the
`IOExternalMethodDispatch` selector maps that `T-INPUT-BASE`
(`results/input_base_deref_2026-11-16.md`) enumerates — so its root set does not
cover them. Prior coverage was incidental only.

**Why grey:** a MIG scalar (e.g. `registerNotificationPort(port, type, ref)`)
flowing unchecked into a client method that indexes an array or forms an address
is a kernel read/write primitive reached on an app-openable connection, without a
selector map to bound it.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — a dispatched scalar indexes an array / becomes an address unbounded | user-data-as-address via the MIG entry | first real static lead; re-opens the G1 elevator |
| **CLOSED** — the reachable indexed shapes are all bounded | negative-with-caveat | G1 stays CLOSED; residual is slot-identity ambiguity |

**Decisive test (ran 2026-11-16) [O]: enumerate the app-openable `*UserClient*`
vtable slots the `io_connect_*` routines dispatch to, and bound every
register-indexed access.** `set_notification_port` (32/64, `0x…a375f9c` /
`0x…a371dc8`) routes through metaclass-validated helpers (`0x…a9cd498` /
`0x…a9cd574`) to client vtable slot **`+0x548`**. Of the openable `*UserClient*`
vtables, the most common `+0x548` target (`0x…a9c1774`, 29 vtables) has no
indexed access, and **exactly three** targets index a kernel array —
AHSPowerInterfaceUserClient (`0x…a9349a8`), AppleSMCSensorDispatcherUserClient
(`0x…a934d5c`), IOHIDEventServiceUserClient (`0x…a935054`) — and **all three
bound the index**: negative via `tbnz wN,#0x1f`, upper via
`cmp wN,[this+0x78]; b.ge` against the array's own count, the loaded element
null-checked before the PAC call (base `[this+0x80]`, stride 16).
`add_client` (`0x…a375c50`) and `get_service` (`0x…a3760a4`) move ports only
(both descriptors port→object via `0x…a36f044`; `get_service` returns a port
through helper `0x…a9cd3ac` → vtable `+0x570`). The typed **method wrappers**
(`_Xio_connect_method{,_scalarI_scalarO,_scalarI_structureI,
_scalarI_structureO,_structureI_structureO,_var_output}`, `0x…a3721c8` …
`0x…a371470`) each cap the user count at **16** (`cmp wN,#0x10; b.hi`) and every
structure size at **0x1000** (`cmp wN,#1,lsl#12`) and cross-check `msgh_size ==
fixed + stride·count` before dispatch. **0 unbounded indexes; 0 unbounded counts;
0 user values used as addresses.** Verdict: **CLOSED — negative-with-caveat.**
Caveat: the vtable/C++ symbol table is stale here, so the C++ identity of the
`+0x548` slot per class is **not pinned** — §4-equivalent is a census of the
offset, not a proof about a named method. Detail:
`results/mig_scalar_dispatch_2026-11-16.md`, STATUS §373.

## G19 — `ApplePPMUserClient` external-method surface (F2 sel[30] 9984-byte out / F3 sel[24] 39912-byte in) — CLOSED (unreachable-with-caveat) [O]

**Anchor:** the two residual leads in
`docs/VULN_SCAN_24A446_IOUSERCLIENTS.md` (F2, F3) — an
`IOExternalMethodDispatch2022` surface whose handler delegates a large
kernel-written output buffer / parses a large user input, with no pre-zeroing /
no static size validation observed in the wrapper. Distinct entry class from G17
(property path) and G18 (MIG scalar): it goes through the `externalMethod`
selector-map dispatch, not `io_connect_set_properties` or the MIG routines.

**Why grey:** F2 was an `[I]` info-leak candidate (9984-byte `structureOutput`
filled by an unknown delegate, no zeroing observed); F3 an `[I]`
overflow/over-read candidate (39912-byte `structureInput` passed to an unknown
delegate). Both sat between OPEN and CLOSED — neither proven reachable nor
proven absent.

| Branch | Meaning | Consequences |
|---|---|---|
| **OPEN** — an app (uid 501) can open `ApplePPMCPMS` (or obtain the entitlement) | the large delegate-handled buffers are reachable | first real static lead; re-opens the G1 elevator |
| **CLOSED** — no uid-501 path instantiates `ApplePPMUserClient` | both leads are unreachable | G1 stays CLOSED; lead retracted |

**Decisive test (ran 2026-11-16) [O]: does any app-reachable path instantiate
`ApplePPMUserClient`?** Two `[O]` gates: (1) the class declares a **required
entitlement** — the pair `{"com.apple.private.ppm.superclient" @0x…767c075,
"com.apple.private.ppm.client" @0x…767c097}` stored at `[metaclass+0x100]`
(flag `0xa` at `[mc+0xe8]`) by the `ApplePPMUserClient` metaclass thunks
(`MetaClass::alloc` `0x…8fff440`; ctor thunks `0x…8fff2d0`/`0x…8fff320`/`0x…8fff444`;
class ctor `0x…8fff280` calls the `OSMetaClass` ctor `0x…9035458` with name
`"ApplePPMUserClient"`, instance size `0x110`), and `ApplePPMUserClient::initWithTask`
(`0x…9000f5c`) returns false unless the gate `[0x…7eafee8]+0x560` (→ `0x…a9c16f4`,
an `IOUserClient` vtable thunk forwarding to `this->vtable[+0x558]`) holds; and
(2) the provider `com.apple.driver.ApplePPMCPMS` is **not** in `OPENABLE_KEXTS`
(`lab/kc/openable_audit.py`), the on-device `ioscensus` uid-501 openable classes.
**No app-reachable instantiation → both leads unreachable.** Verdict: **CLOSED —
unreachable-with-caveat.** Caveats: (1) the entitlement→gate linkage is `[I]`
(the string declaration and the gate are each `[O]`, but the `+0x560` kernel
virtual is unnamed and generic); (2) the delegate object `UC+0xe0` is set in
`start` (`0x…9001044`) from a stub-veneered **imported** call (`0x…90355f8`), not a
statically-named kernel class. **Decisive device test (gap):** from the app,
`IOServiceGetMatchingService("ApplePPMCPMS")` → `IOServiceOpen`; expect *no match* /
`kIOReturnNotPermitted`; if a handle is obtained, call sel[30] and byte-count the
output. No command path exists in HEAD for the entitlement variant (the harness
dispatch is in the forbidden dirty `JBApp/SSHServer.swift`). Detail:
`docs/VULN_SCAN_24A446_IOUSERCLIENTS.md` F2/F3, STATUS §376.

## Copy-primitive family — fully enumerated [O] (2026-11-15)

Resolved fact (not a grey item): the kernel↔user copy family has exactly
**three variable-length members** — `copyin` (`0x…a1f49e0`), `copyout`
(`0x…a1f4bb4`), `copyinstr` (`0x…a1f4ca8`, NUL-bounded) — all traced by
G5/G13. The other five engines are **fixed 4/8-byte** single accesses
(`0x…a1f4ae8`/`0x…a1f4b48`/`0x…a1f4b10` = fuword read; `0x…a1f4b70`/`0x…a1f4b94`
= suword write) at a user-validated address, with no length parameter. So no
copy primitive was missed. The non-alloc kernel buffers (371 `copyin` / 513
`copyout` sites) are interior / per-CPU / global object pointers, not fresh
allocations (no size to check); the `xN=imm const=0xc8a2`-style labels are
top-byte tag constants (`movk xN,#…,lsl #48` pointer fixups), not literal
addresses. Detail: `results/copy_family_enumeration_2026-11-15.md`, STATUS §352.

## Where this leaves the tree

* `main` — the analysis + unresolved-result record (G1 inconclusive, documented evidence).
* `kern-read-open` — continuation plan if G1/G2 flip OPEN.
* `kern-read-closed` — continuation plan if G1/G2 stay CLOSED.
