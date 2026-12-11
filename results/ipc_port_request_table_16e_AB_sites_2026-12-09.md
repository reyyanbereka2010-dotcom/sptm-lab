# ipc_port request-table validation wave — all 5 sites verified on the 16e pair

<!--
[INPUT]: lab/kc/27.0.1/24A446__iPhone17,5/kernelcache.release.iPhone17,5 (A, vulnerable);
         lab/kc/27.2.1/24B156__iPhone17,5/kernelcache.release.iPhone17,5 (B, fixed);
         fileset entry com.apple.kernel; lab/kc/{kcfileset,funcstarts,va_disasm}.py;
         XNU source /path/to/sptm-resources/lab/tmp_work/xnu-main (VULNERABLE rev);
         reference Ping-2o/duper-cves 09_kernel_uaf/FINDINGS.md (untrusted, re-verified here).
[OUTPUT]: this receipt; per-site A/B disasm, root cause, app-reachable trap mapping, primitive.
[POS]: supersedes/extends results/ipc_port_request_table_16e_24A446_to_24B156_2026-12-09.md.
       It closes "Next Move #2" (verify sites 1,3,4,5) with first-hand disasm on OUR pair.
       Does NOT claim a working exploit; the trigger window is stated as [I].
-->

Date: 2026-12-09. Target: iPhone 16e, iPhone17,5, A18/T8140, iOS 27.0.1 `24A446`, uid 501.

## 0. Result

The `ipc_port` request-table validation wave (CVE-2026-112507 write / 112476 read) is
**present in `24A446` and fixed in `24B156`** — measured on our pair, all five consumer
functions, both sides. The table is `port->ip_requests` (`ipc_port.h:186`), a PAC-armed
pointer at `port+0x68` (diversity `0xb9dc`), 16-byte entry stride, whose decoded words
carry both base and size (bit-sliced; the decode is `ubfiz/and/orr/csel` against
`x16 = authda([port+0x68])`).

## 1. The five sites (A → B)

| # | role | A `24A446` | B `24B156` | A defect |
|---|---|---|---|---|
| 1 | type query | `0xab86c64` | `0xabcace0` | OOB read, no bound |
| 2 | cancel/free | `0xab86cd0` | `0xabcada0` | OOB read + write, bound computed then discarded |
| 3 | send-path mark | `0xab86b2c` | `0xabcab54` | OOB read + conditional bit-set write, no bound |
| 4 | alloc-from-freelist | `0xab863dc` | `0xabca3dc` | unchecked `str` (mixed checked/unchecked) |
| 5 | alloc-from-freelist | `0xab864ac` | `0xabca4c4` | unchecked slot pointer |

Caller set (index consumers), measured on A: site 2 has 13 `bl` callers incl.
`0xab8d4c0` (`0xab8d604`), `0xab8e634` (`0xab8e8f8/0xab8ead0/0xab8ec6c`), `0xab8f5e8`
(three); site 1 has 6 callers from 4 functions; site 3 has exactly one caller, the
ipc_kmsg send path `0xab7d408` (`bl` at `0xab7df1c`). Sites 4-5 one caller each.

## 2. Verbatim A vs B (our pair)

### Site 2 — the discarded-bounds OOB write (strongest shape)

A `0xab86cd0`:
```
0xab86d3c  ubfiz x11,x2,#4,#0x20     ; idx*16
0xab86d40  add   x11,x11,#0x10       ; idx*16+0x10
0xab86d44  add   x12,x8,x10,lsl#4    ; x12 = base + idx*16      <<< UNCHECKED
0xab86d58  cmp   x11,x9              ; bound computed vs size
0xab86d5c  csel  x10,xzr,x12,hi      ; x10 = (oob ? 0 : x12)    <<< DISCARDED (only used for a later equality compare)
0xab86d60  ldr   x9,[x12]            ; OOB READ
0xab86d68  str   w11,[x12,#8]        ; OOB WRITE
0xab86d6c  str   xzr,[x12]           ; OOB WRITE
```
B `0xabcada0`:
```
0xabcadf4  ubfiz x9,x2,#4,#0x20
0xabcadf8  add   x9,x9,#0x10
0xabcadfc  cmp   x9,x10
0xabcae00  b.hi  #0xabcae5c          ; -> mov x9,#0; cbnz; never-taken; brk #0xbffc
0xabcae20  ldr   x10,[x9]            ; all accesses via CHECKED x9
0xabcae28  str   w11,[x9,#8]
0xabcae2c  str   xzr,[x9]
```

### Site 1 — unchecked OOB read (first-hand this session)

A `0xab86c64`: `0xab86ca0 ubfiz x9,x2,#4,#0x20` → `0xab86ca4 ldr x8,[x8,x9]`; the loaded
word's low bits (`tst x8,#1`, `tst w8,#2`, `cmp x8,#4`) classify the notification type
returned to the caller — a read oracle into table-adjacent heap.
B `0xabcace0`: `0xabcacfc ubfiz x8,x2,#4,#0x20` → `0xabcad00 add x8,x8,#0x10` →
`0xabcad30 cmp x8,x11` → `0xabcad34 b.hi #0xabcad80` (trap) → `0xabcad3c add x8,x9,x10,lsl#4`
(checked slot, with the `eor/movk #0xc8a2` watermark check) → `0xabcad54 ldr x8,[x8]`.

### Site 3 — send-path mark, one caller

A `0xab86b2c` (caller `0xab7d408`, index in `x2` from the destination entry):
```
0xab86b84  add x8,x8,w2,uxtw#4       ; base + idx*16, NO bound at all
0xab86b88  ldr x9,[x8]               ; OOB READ
0xab86b90  orr x9,x9,#1
0xab86b94  str x9,[x8]               ; conditional OOB WRITE (bit-set)
```
B `0xabcab54`: `0xabcab8c ubfiz x8,x2,#4,#0x20; 0xabcab90 add x8,x8,#0x10` →
`0xabcabc0 cmp x8,x11; 0xabcabc4 b.hi #0xabcacbc` (trap) → `0xabcabcc add x8,x9,x10,lsl#4`
(checked) → `0xabcabe4 ldr x9,[x8]; orr; 0xabcabf0 str x9,[x8]`.

### Sites 4-5 — alloc-from-freelist (index = internal `ipr_next`, not a caller arg)

A site 4 `0xab863dc` computes the bound (`cmp x11,x10; csel x10,xzr,x12,hi`) and uses the
checked x10 for `ldr w11,[x10,#8]`/`str w1,[x10,#8]`, but **still stores through the
unchecked x12** at `0xab8646c str x9,[x12]`. A site 5 `0xab864ac` forms the slot at
`0xab86538 add x8,x11,x10,lsl#4` before any bound check. B site 4 `0xabca3dc` adds
`cmp x11,x10; b.hi #0xabca4a0` and uses the checked x10 for every access
(`0xabca470 str x9,[x10]`); B site 5 `0xabca4c4` adds `cmp x12,x8; b.hi #0xabca5c0`.
The index at sites 4-5 is `[base+8]` (`ipr_next`, the free-list head ≤ count), so these are
internal-consistency crashes, not app-indexed.

## 3. Root cause (source, XNU rev matching A)

`struct ipc_entry` (`ipc_entry.h`) **unions** two meanings at offset `+0xc`:
```
union { mach_port_index_t ie_next;      /* space free-list link */
        ipc_table_index_t ie_request; } /* dead-name / send-possible request index */
```
`ie_request` is set by `ipc_right_dnrequest` from `ipc_port_request_alloc` on the entry's
port, and cleared on every transition. The three request-table consumers
`ipc_port_request_{type,cancel,sparm}` (`ipc_port.c`) do
`ipr = ipc_port_request_table_get(table, index)` with **no bound against the table count**.
`ipc_port_request_table_get` is macro-generated (`KALLOC_ARRAY_TYPE_DECL`) as
`base + index` (the `_get` form carries only a debug assert; release keeps the OOB).

An out-of-range `index` at sites 1-3 therefore requires `entry->ie_request != 0` **while it
is not a valid index into that entry's port's current table**. The only producer of that
state is a **non-atomic 3-field snapshot** in `ipc_entry_grow_table` (`ipc_entry.c`, the
`rescan:` loop):
```
osnap_object  = obase[i].ie_object;   // load 1
osnap_bits    = obase[i].ie_bits;     // load 2
osnap_request = obase[i].ie_request;  // load 3   (may be ie_next if the entry is free)
os_compiler_barrier();
...
entry->ie_object = osnap_object; entry->ie_bits = osnap_bits;
entry->ie_request = osnap_request;    /* source comment: "or ie_next" */
```
This loop runs with the space **unlocked** (the table alloc drops the lock; the rescan is
re-entered after `is_write_unlock`). A concurrent free+realloc of entry `i` between loads 1
and 3 pairs a newer `ie_object` (port P2) with an older `ie_request` (index for port P1) or a
free-list link. The `is_low_mod/is_high_mod` follow-up rescan is Apple's mitigation, but the
fix in 27.2 is a **bound at the consumer**, which is the behavior you add when the producer
is not provably consistent. [I] on the exact interleaving; [O] on the code shapes.

## 4. App-reachable trap mapping

The three index-bearing sites take the index from an `ipc_entry` field, reached by standard
Mach traps (no entitlement):
- **site 1** — `ipc_right_info` (`mach_port_type`) and `mach_port_names_helper`
  (`mach_port_names`), and `ipc_right_check` during send copyin: `entry->ie_request`.
- **site 2** — `ipc_right_request_cancel` from `ipc_right_dnrequest` /
  `ipc_right_copyin` move-dead / `ipc_right_delta`: cancel of a dead-name or send-possible
  request (`mach_port_request_notification` with `MACH_PORT_NULL`, or right teardown).
- **site 3** — `ipc_kmsg_copyin_header_rights` (`ipc_kmsg.c:2018`
  `st->dest_request = dest_entry->ie_request`) → `ipc_kmsg.c:2154` →
  `ipc_port_request_sparm`, gated by `MACH64_SEND_NOTIFY` on a full destination port.

Note (correction to the reference): the site-3 index is read from the **destination entry
`+0xc` under the space write lock**, not `[x24,#0x10]` on the port. Under the lock the read
is consistent, so the corruption must already be baked into the entry by the grow snapshot of
§3; site 3 then consumes the stale value later.

## 5. Primitive (if the window is hit)

Pick a port P with a **small real** `ip_requests` table (so the base is a live heap pointer)
and an entry whose `ie_request` is a stale space index `idx`:
- site 2: 64-bit write `0` and 32-bit write at `P->ip_requests + idx*16` (+ 8) →
  heap OOB write at an offset `idx*16` the app influences by controlling which port-name
  indices it allocates (the free-list link value). Returned word is read back to the caller.
- site 3: bit-0 set at `P->ip_requests + idx*16`.
If instead `P->ip_requests == NULL` (port never had a request, or died and the table was
freed), the same sites dereference base 0 → `idx*16` → near-NULL fault (sites 4-5 null path).
Crash-grade, not corruption.

## 6. Trigger window and what the existing oracle misses

`JBApp/IpcRace1.swift` drove entry-table growth + notification register/cancel and was a
negative (43 growth windows, 9.7M allocs, uid stayed 501). For the §3 tear the required
ingredients are: a live per-space entry with a **dead-name request outstanding**, whose
entry index is **freed and reallocated to a different port** *during* a concurrent
`ipc_entry_grow_table` window, followed by a request-table consumer on that entry. The
harness must pin the grow on the same index range as the churn (the snapshot tears only for
`i` in `[low_mod, hi_mod]`), and drive site 1/2 (mach_port_type / request cancel) on the
churned names while a grow is in flight. Verify on 27.0 that the crash PC (if any) lies
inside `0xab86b2c..0xab86e07` or `0xab863dc..0xab865d0`.

## 7. Status

- Bug present in `24A446`, fixed in `24B156`, all 5 sites — measured, not quoted.
- Root cause pinned at source level (union + grow-snapshot); exact interleaving [I].
- Reachability: standard Mach traps, no entitlement [O from source callers].
- Blocker: no device oracle run yet on the 16e for this window; the A15 run is a negative.

## 8. Device oracle (K-IPC1) — harness patch and run path

The existing oracle `JBApp/IpcRace1.swift` drove grow + notify + sparm but its
notify worker churned **long-lived pool ports** and never freed the entry that
carries the request. This session added **worker 2b "request-bearing entry
churn"**: allocate a name, insert a SEND right, register a `DEAD_NAME` request
(sets `entry->ie_request`), then `mach_port_destroy` the port so the entry frees
with the request slot still at `+0xc` and the next allocate reuses the same low
index. That cycles a request-bearing entry through the rescan `[low_mod,hi_mod]`
range. New counters: `pinned: reg=<n> kill=<n>`. The stale A15 oracle PCs in the
header comment were replaced with the verified 16e PCs (§1).

Build (overlay on the last buildable commit, same recipe as `lab/krw_build.sh`):

```sh
bash lab/ipc1race_build.sh /tmp/ipc1race_build_out   # -> .../VTDraw.app
```

Run (needs the 16e connected+unlocked, or the helper already live):

```sh
bash lab/ipc1race_run.sh /tmp/ipc1race_build_out/dd/Build/Products/Release-iphoneos/VTDraw.app 60 6
```

Oracle: a panic (PC inside §1 sites) or `brk #0xbffc` on B; a surviving process
with normal kern_return codes means the producer was not hit.

Build verified (this session): `** BUILD SUCCEEDED **`, signed
`Identifier=com.sptm-lab.SPBYHelper2` / `TeamIdentifier=D74384M94C`,
`sha256 = 5eefba1d5fbb475a17af89db10958971e96efba7307fc7500b6b7f0dfcd3c16c`.
The patched worker is in the binary (strings `pinnedReg`, `pinnedKill`,
`(request-bearing entry churn)`).

## 9. Mechanism caveat (host-side, before spending a device run)

The §3 producer hypothesis — the grow-rescan `(ie_object,ie_request)` tear — is
**not confirmed and may be wrong**, because `ipc_entry_grow_table` is built to
converge:

- the copy pass runs with the space unlocked, but every entry mutation in that
  window calls `ipc_entry_modified`, which does
  `if (index < is_low_mod) is_low_mod = index; if (index > is_high_mod) is_high_mod = index;`
  (`ipc_entry.c:563`);
- after re-locking, `if (space->is_low_mod < ocount) { low_mod = is_low_mod;
  hi_mod = is_high_mod; ... goto rescan; }` (`ipc_entry.c:792`) re-copies exactly
  the modified range, overwriting a torn pair with a consistent one before
  `space->is_table` is published;
- `ipc_entry_alloc`/`ipc_entry_claim` carry the contract "the returned entry must
  be marked as modified before releasing the space lock" (`ipc_entry.c:246`), and
  every caller (`ipc_right.c` ×20, `ipc_object.c` ×3, `ipc_policy.c`) does.

So a sequential 3-load tear is repaired before publication. The documented A15
negative is consistent with this loop closing the tear. **Do not over-claim §3.**

If the K-IPC1 oracle is a clean negative on the 16e too, the silent OOB at sites
1-3 is not produced by the rescan. The next candidate is the **freed-port path**:
after `ipc_port_destroy` sets `port->ip_requests = NULL`, a send-right entry that
still carries `ie_request` (not yet converted to a dead name) makes sites 1-3
dereference base 0 (`ipc_port.c:3199-3211`). That is crash-grade unless a
same-size request table is reallocated at the same address; it is a read/write
near-NULL, not a controlled heap OOB.

**Run remains blocked:** the 16e is offline (`devicectl … unavailable`), LAN
discover empty, `127.0.0.1:2224` is a stale local `iproxy` (SSH reset).

## 9b. Unrecorded-mutation audit (this session) — §9 holds

Exhaustive scan of every direct write to an entry field
(`grep -E 'ie_(object|bits|request|next|index)[[:space:]]*=[^=]'` over
`osfmk/ipc/`), then each site checked for a following `ipc_entry_modified`:

- **Recorded** (window closed by the rescan): `ipc_right.c` 566/731-734/1034/
  1114/1154-1159/1339-1347/1472/1566-1581/1760-1763/1804-1811/2263/2414-2434/
  2548/2611/2654/2753; `ipc_object.c` 820/830/1205; `ipc_policy.c` 1114;
  `ipc_entry.c` 529-531 (dealloc) and 470-471 (name-make).
- **Not recorded, but space-teardown only:** `ipc_right.c:834-835`
  (`ipc_right_terminate`: `ie_object = IPC_OBJECT_NULL; ie_bits &= …`) — runs
  while the space is being destroyed, so no concurrent grow consumer.
- **Not recorded, but transient:** `ipc_entry_alloc_name` case #2 and
  `ipc_entry_claim` set `ie_request = IE_REQ_NONE` on the fresh entry and leave
  recording to the caller; every caller (`ipc_object_alloc_dead` →
  `ipc_entry_init`, `ipc_object_copyin*`) does call `ipc_entry_modified`/`init`
  before unlocking.
- `ipc_hash.c` writes `ie_index` on the *hash* table, not the entry.

No live-space mutation of `ie_request` escapes recording ⇒ a torn
`(ie_object,ie_request)` pair is always rescanned and repaired before
`space->is_table` is published. **§3's rescan producer is dead; the K-IPC1
oracle (§8) is expected negative** and only useful to falsify or date the lead.

Corroboration of the fix shape: the reference tree's `kalloc.h` `_get`
(`KALLOC_ARRAY_TYPE_DECL_`) already carries the bound —
`name##_get` calls `name##_contains` and returns `NULL` when
`i*e_sz + offs > size` — i.e. that tree is the **fixed** rev for the
request-table helper, and B's `idx*16+0x10 / b.hi` gate is exactly that
`_contains` (`e_sz=16`, header `0x10`). A's binary has the unchecked
`base + index` form. Confirms the consumer bound is the whole fix; no
producer-side change exists to find.

**Remaining lead for the ipc family:** the freed-port path (base `0`), not the
rescan. Still unverified; needs the device.

