# IPC request-table index consumers — corrected enumeration + bounded device race (2026-11-10d)

Step requested: extend the index-consumer scan with a predicate that also accepts
`add Xd, Xn, Wm, uxtw #4` / `add Xd, Xn, Xm, lsl #4` (not only `ubfiz`),
re-enumerate every core-kernel `base + idx*16` request-table consumer,
cross-reference each against its callers for an attacker-controlled index, then run the
highest-value path on-device and re-check the kread/kwrite gates.

Result: the corrected scan surfaces **no consumer the earlier §143 characterisation had not
already enumerated**; the on-device `ipc1race` producer race (45 s, fresh grow window) survived
with no fault; all gates remain closed. Null; standing verdict unchanged.

## Target

MiPhone over USB (`iproxy 2224 2224` → `127.0.0.1:2224`; `iproxy 5350 5350` → SPTM agent). App
`com.sptm-lab.SPBYHelper2`, uid `501(mobile)`, `RELEASE_ARM64_T8110`, 27.0.1 / 24A446.

## 1. Corrected enumeration

**Tool:** `lab/kc/ipc_idx_consumers.py` (new; the shipped scanner is left untouched).

Widening the stride predicate alone is not sufficient. The shipped
`ipc_port_request_table_scan.py` keys its whole score on a bare `movk #0xb9dc` "fingerprint",
which is **not unique** to the request-table code — a widened stride test then produces false
positives. The unambiguous marker is the writeback load of `ipc_port.ip_requests`:

```text
ldr  xN, [xM, #0x68]!        ; the request table pointer, authenticated
movk xK, #0xb9dc, lsl #48
autda xN, xK
```

Anchoring on that load finds exactly **10** request-table functions (`ipc_idx_consumers_ground_truth.txt`):

| function | VA | stride-16 index | role |
|---|---|---|---|
| Site-4 `..._alloc` | `0xfffffff00a21475c` | `add-lsl` | index consumer |
| Site-2b | `0xfffffff00a21482c` | `add-lsl` (chained via `add x13,x8,#0x10`) | index consumer |
| `ipc_port_request_grow` | `0xfffffff00a21493c` | `add-lsl` | index consumer (bounds-checked) |
| Site-3 `..._sparm` | `0xfffffff00a214eac` | **`add-uxtw`** | index consumer (unguarded) |
| Site-1 `..._type` (read) | `0xfffffff00a214fe4` | `ubfiz` | index consumer (unguarded read) |
| Site-2 `..._cancel` | `0xfffffff00a215050` | `add-lsl` + `ubfiz` | index consumer |
| `_ipc_port_dnnotify` | `0xfffffff00a215e24` | — | linear walk (84495 band) |
| teardown | `0xfffffff00a218f00` | — | clears the table pointer |
| walk | `0xfffffff00a22323c` | — | full-table walk |
| `...` | `0xfffffff00a227478` | — | table-size consumer |

**5 direct index consumers + 1 chained** — exactly the §143 `Site-1..4` + `grow` set. The four
stride-less functions walk or tear down the table; none derives `base + idx*16` from an
attacker value. **No new attacker-indexed consumer exists.**

## 2. Both scanners are incomplete — measured

Against this 10-function ground truth (`--diff` in the tool output):

**Shipped `ipc_port_request_table_scan.py`** (threshold `score >= 3`; display capped at 12, so its
full candidate list is 48):

- **False negatives (3):** `0xa21493c` (`grow`, `add-lsl`), `0xa214eac` (Site-3, `add-uxtw`),
  `0xa214fe4` (Site-1 read, `ubfiz`).
  - Site-3 and `grow` score **2** because both predicates hard-require `ubfiz`.
  - Site-1 read scores 3 (`movk` + `ubfiz`) but has no `csel → ldr/str x12`, so the *site2*
    predicate never fires and its deref is not recognised.
- **Detected but not index consumers (2):** `0xa21482c`, `0xa22323c` (the `site2` `csel`+`ldr x12`
  shape also matches table *walks*).
- **Pure false positives (8 of 12 shown):** `0xa2008f0`, `0xa225370`, `0xa22a9d0`, `0xa261884`,
  `0xa262e00`, `0xa264dc4`, `0xa29097c`, `0xa94629c` — none contains the request-table fingerprint
  load.

**First draft of the corrected tool** widened the stride predicate but kept the bare `movk`
fingerprint; it then **false-positived on `0xa215638`** — a kalloc-zone helper whose `movk #0xb9dc`
is unrelated and whose index `x21` is loop-bounded (`cmp x21, x26; b.hs`). Anchoring on the
`[x0,#0x68]!` load removed it. (The tool also cannot see `0xa21482c`'s index because it is
re-derived into `x13` — a documented local-window limitation, not a missed consumer.)

## 3. Per-consumer index provenance

| consumer | index source | bounded? |
|---|---|---|
| `grow` `0xa21493c` | `w27` (loop) | yes — `cmp w27, w11; b.hs` |
| Site-2 `..._cancel` `0xa215050` | `w2` = `entry->ie_request` | no at site: the `cmp/csel` clamp writes `x10`, but `ldr x9,[x12]` / `str [x12,#8]` use raw `x12` (§143) |
| Site-3 `..._sparm` `0xa214eac` | `w2` ← caller `0xa20b788` `mov x2, x26`; `w26 = [x0+0xc]` (`st->dest_request = dest_entry->ie_request`) | no at site: `add x8,x8,w2,uxtw #4; ldr x9,[x8]; str x9,[x8]`; §143 finds an upstream `ip_active(st.dest_port)` guard |
| Site-1 read `0xa214fe4` | `w2` | no: unguarded `ubfiz x9,x2,#4,#0x20; ldr x8,[x8,x9]` |
| Site-4 `..._alloc` `0xa21475c` | `w2` | deref via clamped `x10` but `str x9,[x12]` writes raw `x12` (§143) |
| Site-2b `0xa21482c` | chained | n/a |

The corrected scan therefore **confirms** §143.4: the request-table index is produced by
`ipc_kmsg` send state (`st->dest_request`), every writer of `ie_request` is a valid
`< count` value / `IE_REQ_NONE` / the rescan snapshot, and the table only grows — so no
app-reachable deterministic producer is pinned.

## 4. On-device bounded run

Fresh process (table reset to `table_size=170` via
`devicectl device process launch --terminate-existing com.sptm-lab.SPBYHelper2`), then the
producer race at a higher dose than the previous pass:

```text
ipc1race 45 6
table_size=256 in_use=217 headroom=39 → start burst=167 (ratcheted per round)
entry-table grows completed=44  rounds=553  final_size=34133
alloc: ok=13297048 fail=0
notify: register_ok=2123506 cancel_ok=2103506
sparm: arm_rounds=36674 {0x10000004:36674}
kern_return histogram (2160709 notify calls): kr=0 2160180, kr=0xf 529
survived=yes  (no kernel abort observed this run)
```

45 s / 6 threads doubled the Site-3 `sparm` arms to 36,674 (from 17,832 at 20 s / 4), but the
`ipc_entry_grow_table` rescan count stayed **44** — the entry table only grows
(170→…→34133), so the per-process rescan budget is saturated, exactly the §143.6 caveat.
No kernel abort in the oracle band `0xfffffff00a214000`–`0xfffffff00a216000`.

## 5. Gate re-check (post-run)

| gate | result |
|---|---|
| `id` | `uid=501(mobile)` |
| `uid0` | `setuid(0)` EPERM (errno 1) |
| `krwprep status` | target proof **CLOSED**, kread **NONE**, kwrite **NONE** |
| `krwprep leak 3` | 3 samples, `kernel-shaped-qwords=1`, **`stable-same-offset=0`** → kread gate **CLOSED** |
| SPTM `kread_probe.py` :5350 | handoff gate **`0xe0000002`** (not a kernel stub) |

`idevicecrashreport -k` has no `panic*`/`socd*`; process alive.

## Verdict

No kernel read, no kernel write, no `uid=0`, no panic; uid 501 throughout. The corrected,
fingerprint-anchored enumeration finds **no new index consumer** — the request-table family is
exactly the five sites §143 already characterised, and the stride-less functions only walk or
tear the table down. The shipped scanner has two encoding-blind false negatives (Site-3, `grow`)
and eight fingerprint-less false positives; the corrected tool's first draft had one false
positive (`0xa215638`). The on-device producer race, dosed 2× higher on a fresh table, survived
with no fault. The request-table family remains reachable-but-not-usable; the primitive still
needs a separate `ie_request` corruption, which no reachable path provides.
