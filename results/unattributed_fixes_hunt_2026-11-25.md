# Unattributed iOS 27.2 kernel-CVE fix hunt — lifetime-fix-shaped deltas, 24A446 → 24B119

Date: 2026-11-25 · A = `lab/kc/kernel-24A446.decompressed` (iOS 27.0.1, iPhone14,6/A15),
B = `lab/kc/kernel-24B119.decompressed` (27.2). Method: patch diffing of the whole
fileset (core kernel + 256 kexts), hunting the *shape* of a lifetime fix, not a
surface. Every promoted site is disassembled on **both** builds (quotes below).
Read-only; no device run, no exploit built.

Standing record unchanged: `kread backend: NONE`, `kwrite backend: NONE`, `target proof: CLOSED`.
No primitive is claimed.

Advisory of record: `results/kernel_cve_list_authoritative_2026-11-24.json`
(13 Kernel entries carrying **17** CVE IDs — the tasking brief's "15" is the
pre-correction snapshot count; the two dropped IDs are **113987** and **112522**).

## 0. What "lifetime-fix shape" means here

Four shapes were hunted across the whole A→B delta:
1. B adds a store of a closed/done/freed **state flag** that A lacks (AppleM2Scaler shape).
2. B adds an **os_ref/lock acquire** around a pointer load that A dereferences plain (`_fill_procworkqueue` shape).
3. B moves an unlink/free **inside** a critical section.
4. B **nulls a pointer at teardown** that A leaves dangling.

Shape 1 was swept exhaustively (state-store detector + `nB>nA` filter, over the
core kernel and all kexts). Shape 2 was swept by added-atomic detection
(`ldadd/ldadda/casa/casl/swp/ldxr/ldaxr/ldapr/stlr`). Shapes 3/4 are only
partially reachable without symbols (no localizable "unlink" signature in a
stripped image) and are reported as caveats.

**Shared tooling note (a real trap this hunt re-confirmed).** The store-shape
detector fires heavily on *register/struct-offset churn* — functions whose
skeleton is byte-identical and whose only real change is a field offset moving
(e.g. AGXG14P `0x8179de4`: `ldrb w8,[x19,#0x558]` → `[x19,#0x560]`, `ldr x0,[x19,#0x550]` → `[x19,#0x558]`
— skeleton equal, **not** a lifetime fix; likewise both SEPKeyStore "store"
candidates). Requiring `nB>nA ∧ ratio≥0.9` collapses 691 raw store candidates to
**4** genuine added-store fixes, all quoted below.

## 1. Ranked list of lifetime-fix-shaped deltas (verified both builds)

### D1 — `com.apple.iokit.IOSurface` client **NotReady** flag — app-openable. **RANK 1**
```
A 0xfffffff009c5c434   ...   bl <get-client>            ; no store to +0xf1
B 0xfffffff009c98614   ...   bl <get-client>
                             mov w8, #1
                             strb w8, [x20, #0xf1]      ; <-- ADDED closed-state flag
```
Companion purge path in the same kext:
```
A 0xfffffff009c613ac   sturb wzr, [x21, #-8]           ; clear at [obj-8]
B 0xfffffff009c9d594   strb wzr, [x20, #0xf0]          ; <-- clear +0xf0 ...
                       ldr x0, [x20, #0xe8]
                       mov x1, x20
                       bl 0xfffffff009c98614            ; <-- NEW call into D1
```
- Object/zone: `IOSurfaceClient` (typed `kalloc_type` per-call-site).
- Primitive: **UAF** — stale-client notification node: a `purge`/teardown racing
  an in-flight notify; B gates the notify on a raw `+0xf1` "not-ready" flag and
  clears `+0xf0` at purge before re-entering setup.
- Reachability gate: `IOSurfaceRoot` userclient, **app-openable from uid 501 [0]**
  (results/svcscan_openable_24A446.txt). c.f. on-device `lck_mtx_lock` panic
  with the IOSurface stale-client path (results/crash_delta_correlation_2026-11-11.md).
- Attribution: **CVE-2026-112477** (IOSurface kext entry — *not* in the Kernel bucket).

### D2 — `com.apple.driver.AppleM2ScalerCSCDriver` client-**closed** flag — app-openable. **RANK 2**
```
A 0xfffffff008d0203c   mov x19, x0
                       ldr x0, [x0, #0x100]              ; bare load, no state flag
B 0xfffffff008d38bc8   mov x19, x0
                       mov w8, #1
                       strb w8, [x0, #0x138]             ; <-- ADDED client-closed flag
                       ldr x0, [x0, #0x100]              ; scheduler ptr relocated 0x138->0x140
```
- Object/zone: M2Scaler client object.
- Primitive: **UAF** — client `close` vs the async scheduler path.
- Gate: AppleM2ScalerCSCDriver userclient, **app-openable [0-7]**; the only consuming
  async path returns `kIOReturnUnsupported` and the stale-op release is PAC-closed
  → **DoS-shaped** (skill: two routes already closed on 24A446).
- Attribution: **CVE-2026-43655**.

### D3 — `com.apple.driver.AppleM2ScalerCSCDriver` state-flag clear (second site) — app-openable. **RANK 2**
```
A 0xfffffff008cc6a30   ... (no store at +0x534) ...
B 0xfffffff008cfd168   ...  strb wzr, [x20, #0x534]     ; <-- INSERTED mid-function
```
- Same object family; a state/lifetime clear added on a path A leaves un-cleared.
- Attribution: same CVE-2026-43655 cluster (M2Scaler), downgraded (no direct UAF proof).

### D4 — `com.apple.kernel` procworkqueue **lock + saturated refcount** — syscall-reachable. **RANK 3**
```
A 0xfffffff00a6fa200   ldr x20, [x0, #0x638]           ; plain deref of p_workqueue, NO lock
                       add x8, x20, #1                    ; (the +1 != -1 "valid" test only)
B 0xfffffff00a73d66c   mrs x20, tpidr_el1
                       ldr w9, [x20, #0x4e8]              ; cpu id
                       add x10, x0, #0x58
                       casa x8, x9, [x10]                 ; <-- ticket-lock ACQUIRE on proc+0x58
                       ...
                       add x8, x19, #0x38
                       ldadd w9, w9, [x8]                 ; <-- workqueue refcount +1
                       mov w10, #-0xfffffff
                       add w9, w9, w10
                       cmp w9, w10                        ; saturation guard (ldadd -0xfffffff)
                       ...
                       add x8, x19, #0x28
                       ldadda w9, w8, [x8]                ; <-- LDADDA #0x1000000 refcount saturation
```
- Object/zone: `proc` + `workqueue` struct. Primitive: **UAF/race** (B adds a lock
  acquire and an os_ref retain around a pointer load A dereferences plain).
- Gate: `proc_pidinfo(PROC_PIDWORKQUEUEINFO)` (flavor 12) — a **syscall an app can
  drive**; on foreign pids it is sandbox-stubbed, on self it runs.
- Attribution: **CVE-2026-84495 (+112474)** block `[I]` (the `_fill_procworkqueue` shape).

### D5 — `com.apple.kernel` IGMP/MLD multicast **deferred-release** restructure — root/iface-detach. **RANK 4**
Spot-verified teardown (`igmp_domifdetach`, A `0xa5b2330` / B `0xa5f468c`) plus
~30 network input functions that gain a `lck_ticket` pair and per-multi refcounts:
```
B (<net input fn>)   casa x8, x9, [x10]     ; ticket-lock ACQUIRE
                     casl w2, wzr, [x9]     ; ticket-lock RELEASE (w2 = cpu)
                     ldadd x9, x8, [x8]     ; in_multi/in6_multi refcount
B igmp_domifdetach   casa x8, x9, [x10] ... casl w2, wzr, [x9]
```
- Object/zone: `in_multi` / `in6_multi` / `igmp_ifinfo` / `mld_ifinfo`. Primitive: **UAF/race** (deferred release moved under a lock; refcounts re-checked).
- Gate: multicast join/leave + **interface detach** — privileged; the app-reachable branch was already falsified (`[O]`, 4.7M-op negative).
- Attribution: **CVE-2026-112514** (and the sibling 112517) `[I]`.

### D6 — `com.apple.driver.AppleH11ANEInterface` refcount/lifetime overhaul — app-openable (H1xANELoadBalancer). **RANK 5 (unattributed candidate)**
Largest lifetime-shaped kext delta: **217** changed sites add acquire/release
loads and teardown null-stores, e.g.
```
B 0xfffffff0089ec5c8   ldr x19, [x0, #0x348]
                       cbz x19, +8 ; mov x0, x19 ; bl <obj-release?>
                       add x8, x20, #0x308
                       ldar w8, [x8]                  ; <-- ACQUIRE load of a state flag
```
other sites add `stlr xzr, [x8]` (null a pointer at teardown) and `ldaddal/ldapr`.
- Object/zone: ANE interface/client object. Primitive: **candidate UAF / refcount**.
- Gate: `H1xANELoadBalancer`, **app-openable [1,4]**; but the lab previously closed ANE
  reachability for the ANE kext CVE (112696/84494) via `uc_flow_audit` — the
  app-reachable branch is negative there.
- Attribution: **unresolved** — see §3. Pairing unreliable (large restructure; the
  auto-aligner mis-pairs several sites), so each site must be re-pinned by hand.
  This is the only *app-reachable* lifetime-shaped delta whose owning CVE is not
  already fixed to a closed entry.

### D7 — `com.apple.iokit.IOTimeSyncFamily` state store — **not** app-openable. **RANK 6**
```
A 0xfffffff009c8b8a8   cbz x1, +0x8c                    ; no store
B 0xfffffff009cc6d90   mov w9, #0xff
                       strb w9, [x8, #0x17]              ; <-- ADDED state byte
                       cbz x1, +0x94
```
Primitive: state/lifetime. Gate: PTP/time-sync, no userclient → **needs entitlement**.

### Non-lifetime deltas found alongside (for completeness, not lifetime fixes)
- Core-kernel bounds: `necp_set_socket_resolver_signature_from_parameters`
  (A `0xa51f4f4` → B `0xa5608e0`, adds "Invalid TLV length") and `rt_setgate`
  (A `0xa4bf3f0` → B `0xa5004e0`) — **bounds**, not lifetime; attributed (112507 / A7).
- Core-kernel VM/COW cluster (`vm_object_pl_req_begin` overflow guard, `vm_map_remap`
  JIT-downgrade) — attributed CVE-2026-112576.
- The ~130 core functions that each add exactly one `str` (0xa914… cluster) are a
  bulk logging/assert change, **not** lifetime fixes.

## 2. Reachability roll-up

| App-openable (uid 501) | Syscall-reachable | Root / entitlement / not-openable |
|---|---|---|
| IOSurface (D1), M2ScalerCSCDriver (D2/D3), H1xANELoadBalancer (D6) | proc_pidinfo workqueue (D4) | IGMP/MLD multicast (D5), IOTimeSync (D7) |

## 3. Attribution

- D1 → **CVE-2026-112477** (IOSurface kext). D2/D3 → **CVE-2026-43655** (M2ScalerCSCDriver kext).
  D4 → **CVE-2026-84495/112474** block `[I]`. D5 → **CVE-2026-112514/112517** `[I]`.
  D6 (ANE) → the ANE kext CVE (112696/84494) if that is the sole ANE fix; **otherwise unresolved**.
- **Best attribution for the unattributed UAF (112516, paired with 113987):**
  the only app-reachable lifetime-shaped delta in the whole A→B delta *not already
  fixed to a closed entry* is **D6 (AppleH11ANEInterface refcount/lifetime overhaul)**.
  Secondary candidate: **D5 (IGMP/MLD multicast)** — greenbynox is co-credited on
  **both 112514 and 112516**, which is most simply explained by a family of IGMP/MLD
  UAF reports landing in the same cluster; that cluster's app-reachable branch is
  negative (needs privileged interface detach), so it would be DoS-shaped.
  Both are `[I]`-grade. **Neither is proven.**

**I could NOT uniquely attribute:** CVE-2026-112516, CVE-2026-113987 (both UAF,
"unexpected system termination"), CVE-2026-112698 (STAR Labs/OpenAI, "improved
memory handling"), CVE-2026-112501 (race), CVE-2026-112624 (+112522, privacy),
and — as in the inherited matrix — 112576 (COW), 112606 (type confusion),
112665 (layout), 84495 (site unpinned). Reason: the iOS core kernel is stripped
(`nsyms=0`); no A→B delta carries a *unique* lifetime signature that maps 1:1 to a
single Credit/CVE, and the app-branch of every candidate either matches an
already-closed kext CVE or is not app-reachable.

## 4. Device-test plan (the deliverable that matters)

If the **D6 (ANE)** lead is taken as the app-reachable hypothesis for 112516, the
test is bounded and non-destructive:

1. On the Mac: `iproxy 2224 2224`; launch the helper
   (`xcrun devicectl device process launch --device <DEVICE_UDID_14_6> com.sptm-lab.SPBYHelper2 -- -startHelper`).
2. Open the app-openable service and drive the client-lifecycle race the same way
   the M2Scaler/IOSurface closures were driven:
   `~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "iosopen H1xANELoadBalancer"`
   then repeated open/close of the userclient while a second thread issues the
   request that consumes the ANE interface object — the shape a missing retain
   (D6) would fault on.
3. Read the crash pull into a **fresh empty dir** (`idevicecrashreport -u <udid> -k <dir>`),
   select the report by the timestamp **in the filename**, and confirm
   `EXC_BAD_ACCESS`/`KERN_INVALID_ADDRESS` with `far`/`pc` in the ANE kext text
   region (B-side VA ≈ `0xfffffff008_9xxxxx`). An absent fresh report is a blocker,
   not a result. **Control run:** the same open/close *without* the concurrent op —
   if the control also faults, the harness is at fault, not the bug.
4. Do **not** attribute a fault until the control is clean and the faulting frame
   resolves into the site B added.

Even if it fires, D6 (like D1/D2) is at best **DoS-shaped** pending the six UAF
gates; do not upgrade to a primitive on the strength of a crash alone.

## 5. Unverified / caveats

- D6's per-site pairing is unreliable (large restructure); the quoted B side is
  representative, not the exact A↔B pair for every listed change.
- Shapes 3/4 ("unlink moved under lock", "pointer nulled at teardown") could not be
  swept systematically: the stripped core kernel exposes no localizable unlink
  signature, so a fix of that shape in an unnamed core row would not be surfaced
  by this hunt.
- No symbols/DWARF/source for `com.apple.kernel` were available; every attribution
  above is `[I]`.
